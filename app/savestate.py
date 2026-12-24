"""The progress the page shows, from a slot's progress.sav (SaveState: done flags, icon states, stats,
quests, stamps, medallions, Hero's Path ...), re-read when the game writes the save again."""
import json
import os
import struct
import threading
import time
import totkfmt as t        # noqa: E402
import save as S           # noqa: E402
import boolexp                      # noqa: E402
import levelsensor  # noqa: E402
import appstate  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402
import savefields  # noqa: E402


# ---- which save the running game plays

# The Hero's Path points before a save's newest that match_slot compares with the game's own (a point every few seconds
# of play: 16 are about a minute of it).
PATH_CHECK = 16


def pick_slot(cands, play, load_age, named, started, now):
    """match_slot's decision, on its candidates ({'slot', 'mtime', 'off': the flags that differ, 'play': the saved play
    time, 'on': whether the game's Hero's Path goes on from the save's, None if not known, 'dist': for a save on it, how
    many points behind the game's newest the save's newest lies}): (candidate, how, why). play: the game's play time;
    load_age: seconds since a load the app saw, None at its first sight of the game; named: the slot the game names
    (savefields.SAVE_SLOT: its last load from its save list, -1 for none); started: when the game's process started (0 if
    not known); now: the clock. why, for a guess: 'later', 'further' or 'unnamed' (the status row's words: health.played_note).
    - A save the game's path does not go on from is another branch: left out (all kept if none is left).
    - A load seen: the named slot if its play time is the game's (within the seconds since), else the one save whose
      play time is (a death's reload is not made by the list, so it leaves the name as it was): 'loaded'.
    - Else the named slot, unless the game has saved since loading it: a save written in this run of the game whose play
      time is at or past the named one's (a save made after a load counts on from it) is the game as it is now, the
      newest of them. It is 'wrote' if written after the latest moment the load can have been (play time counts no
      faster than the clock, so the load came at most play - named's play seconds before now: 2 s more for whole seconds
      on both sides), else a guess ('later'): a save written in this run before the slot was loaded again can share its
      flags and, with Link standing still, its path. The named slot itself written in this run (a manual save into the
      slot loaded, an autosave onto it, or a save made before loading it again) is 'wrote': with no later save, it is the
      last the game made, and the game plays on from it either way.
    - A save the game's path goes on from further than from the named slot's makes the named slot uncertain: the game
      may have loaded it without the list (a death's reload, not checked on the game), or Link stood still where it was
      made after the named one (seen: the old slot 0 after loading slot 4). Its flags and path are the game's either way:
      it is shown, as a guess ('further').
    - Nothing named: the only save on the game's path ('path'); else the fewest differing flags, then the play time
      nearest at or below the game's, then the newest file (1.3.0's rule): a guess ('unnamed')."""
    on = [c for c in cands if c['on'] is not False] or cands
    mine = next((c for c in on if named is not None and named >= 0 and c['slot'] == named), None)
    if load_age is not None and play is not None:
        def at_load(c):
            return c['play'] is not None and 0 <= play - c['play'] <= load_age + 3
        if mine is not None and at_load(mine):
            return mine, 'loaded', None
        close = [c for c in on if at_load(c)]
        if len(close) == 1:
            return close[0], 'loaded', None
    if mine is not None:
        later = [c for c in on if c is not mine and started and c['mtime'] >= started and c['play'] is not None
                 and mine['play'] is not None and c['play'] >= mine['play']]
        if later:
            last = max(later, key=lambda c: c['mtime'])
            sure = play is not None and last['mtime'] > now - (play - mine['play']) + 2
            return (last, 'wrote', None) if sure else (last, 'guess', 'later')
        if mine.get('dist') is not None:
            further = [c for c in on if c is not mine and c.get('dist') is not None and c['dist'] < mine['dist']]
            if further:
                return min(further, key=lambda c: c['dist']), 'guess', 'further'
        return mine, ('wrote' if started and mine['mtime'] >= started else 'loaded'), None
    known = [c for c in on if c['on']]
    if len(known) == 1 and all(c['on'] is not None for c in cands):
        return known[0], 'path', None

    def gap(c):
        return play - c['play'] if play is not None and c['play'] is not None else float('inf')
    return min(on, key=lambda c: (c['off'], gap(c), -c['mtime'])), 'guess', 'unnamed'


# ---- save evaluation

class SaveState:
    """Loads markers.json once; evaluates a slot's progress.sav, re-reading it when the game writes it again."""

    def __init__(self):
        with open(os.path.join(appstate.CACHE, 'markers.json'), encoding='utf-8') as f:
            data = json.load(f)
        self.markers = data['markers']
        # The Depths mask's extra points (the importer's `depths`), for the page's reveal (web/mapgl.js).
        self.depths = data.get('depths') or {'extend': []}
        # The temples' and the Castle's own maps (dungeonmaps.py), for the page's dungeon view (web/dungeon.js).
        self.dungeons = data.get('dungeons') or []
        # The game's warp points, where fast travel lands Link (importer: web/main.js atTravelPoint).
        self.warps = data.get('warps') or []
        # The level sensor's tables (importer.sensor_tables): what a chest's weapon becomes for the save (chest_loot).
        self.sensor = data.get('levelsensor')
        self.upgrades = {i: m['upgrade'] for i, m in enumerate(self.markers) if m.get('upgrade')}
        # The icons the game's map can fast travel to, and the test that says it would now (importer.add_travel).
        self.travel_tests = {i: m['travel'] for i, m in enumerate(self.markers) if m.get('travel')}
        # A placed Travel Medallion's (importer.add_travel): reported as travel_open's 'medallion'.
        self.medallion_travel = data.get('medallion_travel')
        # What the page needs: no save tests; a place's category and type decide how the map names it.
        self.public = [{k: m[k] for k in ('type', 'name', 'layer', 'pos', 'cat', 'loctype', 'incity', 'icon', 'zpos', 'region',
                                          'contents', 'devices', 'glyph', 'key', 'ball', 'mask',
                                          # (a Korok's puzzle and the other end of its line: web/korok.js)
                                          'puzzle', 'link', 'from', 'obj', 'scene', 'fx', 'loot', 'items',
                                          # (the dungeon map it is on, and its floor: web/dungeon.js)
                                          'dungeon', 'floor') if k in m} for m in self.markers]
        import pickle
        with open(os.path.join(t.WORK, 'gdl.pkl'), 'rb') as f:
            gdl = pickle.load(f)
        visit = next(s for s in gdl['Struct'] if s['Hash'] == savefields.h('IsVisitLocation'))
        self.visit_fields = [m['Value'] for m in visit['DefaultValue']]
        self.enum_values = {e['Hash']: e['Values'] for e in gdl['Enum']}
        # The BoolExps the map tiles' variants depend on (app/tilerules.py).
        rules = os.path.join(appstate.CACHE, 'tile_rules.json')
        self.tile_exp = ({int(k): v for k, v in json.load(open(rules))['exp'].items()}
                         if os.path.exists(rules) else {})
        self.enum_array = {e['Hash']: e for e in gdl['EnumArray']}
        # What the game's map shows without "Show undiscovered" where it is not "once visited / once done" (web/markers.js
        # discovered): a place it marks with an icon of its own once the flag the location table names for it holds
        # (the importer's `show`, OverrideIconFlagHash, a Bool or a BoolExp), and a Device Dispenser once its
        # RecycleBoxData record's IsVisit is set (also `show`: the game sets it as Link comes near).
        # {marker index: flag hash}, with the BoolExp programs they need; evaluated into the strings' `shown`.
        self.show_tests = {i: m['show'] for i, m in enumerate(self.markers) if m.get('show') is not None}
        by_exp = {e['Hash']: e['Values'] for e in gdl['BoolExp']}
        self.show_exp, todo = {}, list(self.show_tests.values())
        while todo:
            x = todo.pop()
            if x in self.show_exp or x not in by_exp:
                continue
            self.show_exp[x] = [list(op) for op in by_exp[x]]
            todo += [op[1] for op in by_exp[x] if op[0] == 10]
        for i in self.show_tests:
            self.public[i]['gate'] = 1
        # The Compendium (app/compendium.py): each entry's PictureBookData.<actor>.State, Unopened / TakePhoto / Buy.
        path = os.path.join(appstate.CACHE, 'compendium.json')
        self.compendium = []
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                self.compendium = json.load(f)
        self.book_fields = [savefields.h(f'PictureBookData.{e["actor"]}.State') for e in self.compendium]
        # The dragons' Compendium entries, by the kind the live reading names them (the page shows a dragon without
        # "Show undiscovered" once its entry is registered).
        actors = {e['actor']: i for i, e in enumerate(self.compendium)}
        self.dragon_book = {k: actors[a] for k, a in (('Light', 'Enemy_Dragon_Light_001'), ('Fire', 'Enemy_Dragon_Fire'),
                                                      ('Ice', 'Enemy_Dragon_Ice'), ('Electric', 'Enemy_Dragon_Electric'))
                            if a in actors}
        # The Adventure Log and the Character Profiles (app/adventure.py): each quest's Step_<quest> Enum, each
        # profile's registered Bool.
        path = os.path.join(appstate.CACHE, 'adventure.json')
        self.adventure = {'quests': [], 'profiles': []}
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                self.adventure = json.load(f)
        self.quest_fields = [savefields.h(f'Step_{q["id"]}') for q in self.adventure['quests']]
        # The BoolExps behind the quest destinations' BlackOutFlags (adventure.py blackout_programs).
        self.quest_exp = {int(k): v for k, v in self.adventure.get('exp', {}).items()}
        self.quest_hashes = {savefields.h(q['id']): i for i, q in enumerate(self.adventure['quests'])}
        self.user_dir = None     # the save folder of the slot read last (album/, picturebook/)
        self.lock = threading.Lock()
        self.cache = {}     # slot path -> (mtime, result)
        self.base = None    # the save last evaluated: {'sv', 'flags', 'path'}
        self.bases = {}     # slot path -> its base, so a cached result puts its own save back as the base
        self.parsed = {}    # slot path -> (mtime, save.Save), for matching the running game (match_slot)
        self.tails = {}     # footprint.sav path -> (mtime, its Hero's Path's end), for match_slot's path check
        self.played = None  # the slot the running game is playing (played_check), None: the newest save
        self.played_how = None      # how that slot is known: match_slot's how, or 'wrote' for a save seen written
        self.match_info = None      # match_slot's last evidence (the status row, the report)

    def slots(self):
        out = []
        for p in t.save_files(appstate.game_root()):
            out.append({'slot': int(p.split(os.sep)[-2][-1]), 'path': p, 'mtime': os.path.getmtime(p)})
        return out

    def pick(self, slots, slot=None):
        """The slot asked for; else the one the game is playing; else the newest save."""
        if slot is None and self.played is not None:
            slot = self.played
            if not any(s['slot'] == slot for s in slots):
                slot = None
        if slot is None:
            return max(slots, key=lambda s: s['mtime']) if slots else None
        return next((s for s in slots if s['slot'] == slot), None)

    def progress(self, slot=None):
        slots = self.slots()
        if not slots:
            return {'error': 'no save found under ' + appstate.save_root()}
        pick = self.pick(slots, slot)
        if pick is None:
            return {'error': f'no slot {slot}'}
        played = slot is None and self.played == pick['slot']
        with self.lock:
            # (of the save shown, looked through again or not: another player's is a folder of its own, and its album too)
            self.user_dir = os.path.dirname(os.path.dirname(pick['path']))
            cached = self.cache.get(pick['path'])
            if cached and cached[0] == pick['mtime']:
                result = cached[1]
                self.base = self.bases.get(pick['path'], self.base)
            else:
                result = self.evaluate(pick['path'])
                if result is None:          # written while we read it: keep the previous result
                    return cached[1] if cached else {'error': 'save is being written, try again'}
                result.update(slot=pick['slot'], slots=[{'slot': s['slot'], 'mtime': s['mtime']} for s in slots])
                self.cache[pick['path']] = (pick['mtime'], result)
                self.bases[pick['path']] = self.base
            # Whether the game is playing it, and how that is known (a guess or the game's word: match_slot), are part of
            # the version, so the page hears of them.
            how = self.played_how if played else None
            return {**result, 'played': played, 'played_how': how,
                    'version': f'{pick["slot"]}:{pick["mtime"]}:{int(played)}:{how or ""}'}

    def match_slot(self, play=None, load_age=None):
        """Which slot's save the running game plays on from, and how that is known: (slot, how) or None, how being
        'loaded' (the game loaded it), 'wrote' (the game saved it since loading the slot it names), 'path' (the only
        save the game's own Hero's Path goes on from) or 'guess' (pick_slot decides). The evidence is kept in
        self.match_info, for the status row and the report.

        The candidates are the slots whose save the game's Bools and Enums match within LIVE_DONE_AGREE, and whose
        play time the game's has reached (play: the live PLAYTIME, which counts on from the loaded save's); each is
        marked with whether the game's Hero's Path goes on from it (_mark_path). load_age: the seconds since the app
        saw the game load a save (its play time jumping), None at the app's first sight of a game that had one loaded.
        Saves of one playthrough often share every flag (on the game, 2026-12-18: the save just loaded, play time
        395,964 s, tied with an autosave written later from an older one, 393,267 s, and the newer was taken), and the
        play time alone, the rule of 1.3.0, takes a later save of the same playthrough once the game has played past
        it (1.4.0 f): the game's own word for the slot it loaded (savefields.SAVE_SLOT) settles it."""
        gb, ge = livegame.LIVE._gamedata('Bool'), livegame.LIVE._gamedata('Enum')
        if not gb or not ge:
            return None
        saves = []
        for s in self.slots():
            got = self.parsed.get(s['path'])
            if not got or got[0] != s['mtime']:
                try:
                    with open(s['path'], 'rb') as f:
                        got = (s['mtime'], S.Save(f.read()))
                except (AssertionError, struct.error, IndexError, KeyError, OSError):
                    continue        # being written: the next check has it
                self.parsed[s['path']] = got
            saves.append((s, got[1]))
        if not saves:
            return None
        # Every slot has the same fields; the game's values are read once (about 35 ms) and checked against each.
        hs = list(saves[0][1].raw.get('Bool', {}))
        es = list(saves[0][1].raw.get('Enum', {}))
        allb, alle = gb.read_many('Bool', hs), ge.read_many('Enum', es)
        if not allb or not alle:
            return None
        cands = []
        for s, sv in saves:
            off = (sum(1 for f in hs if f in allb and allb[f] != int(bool(sv.get('Bool', f)))) +
                   sum(1 for f in es if f in alle and alle[f] != sv.get('Enum', f)))
            if off > (1 - livedata.LIVE_DONE_AGREE) * (len(hs) + len(es)):
                continue
            # (a save the game's play time has not reached yet cannot be the one loaded; 2 s for the moment between a
            # save being written and its play time being read)
            saved = sv.get('UInt', savefields.PLAYTIME)
            if play is not None and saved is not None and saved > play + 2:
                continue
            cands.append({'slot': s['slot'], 'path': s['path'], 'mtime': s['mtime'], 'off': off, 'play': saved})
        if not cands:
            return None
        named = livegame.LIVE.field_unsaved('Int', savefields.SAVE_SLOT)
        started = livedata.game_start_time()
        self._mark_path(cands)
        now = time.time()
        pick, how, why = pick_slot(cands, play, load_age, named, started, now)
        self.match_info = {'slot': pick['slot'], 'how': how, 'why': why, 'named': named, 'started': started,
                           'play': play, 'load_age': load_age, 'at': now,
                           'cands': [{k: c[k] for k in ('slot', 'off', 'play', 'mtime', 'on', 'dist')} for c in cands]}
        return pick['slot'], how

    def _mark_path(self, cands):
        """Sets each candidate's 'on': True where the game's own Hero's Path goes on from the save's (the save's last
        PATH_CHECK points before its newest, which the game rewrites as Link moves, equal the game's at the same places,
        and that newest is not past the game's), False where it does not (another branch of the playthrough: the game
        cannot be playing on from it), None where either cannot be read. A load gives the game the save's own path,
        and the game adds a point every few seconds of play even with Link standing still (on the game, 2026-12-21:
        slot 1 loaded at 80,318 points, 80,333 a minute later), so a save made after the loaded one with Link standing
        at the same spot can match too: the path rules saves out, it does not name the one loaded."""
        gd = livegame.LIVE._gamedata('UIntArray')
        last = livegame.LIVE.field('Int', savefields.FOOTPRINT_LAST)
        for c in cands:
            c['on'] = c['dist'] = None
            tail = self._footprint_tail(c['path']) if gd is not None and last is not None and last >= 0 else None
            if not tail or not tail[1]:
                continue
            end, window = tail
            got = gd.array_range('UIntArray', savefields.FOOTPRINT, end - len(window), len(window))
            if not got or not got[0]:
                continue
            # (a ring: the save's newest point is past the game's when it lies less than half the ring ahead of it)
            ahead = (end - last) % got[0]
            c['on'] = False if 0 < ahead < got[0] // 2 else got[1] == window
            if c['on']:
                c['dist'] = (last - end) % got[0]     # how far along the game has gone on from it (pick_slot's 'further')

    def _footprint_tail(self, progress_path):
        """(index of the newest point, the PATH_CHECK points before it) of the Hero's Path in the footprint.sav beside
        a slot's progress.sav, or None; kept until the file changes."""
        path = os.path.join(os.path.dirname(progress_path), 'footprint.sav')
        try:
            mtime = os.path.getmtime(path)
            got = self.tails.get(path)
            if got and got[0] == mtime:
                return got[1]
            with open(path, 'rb') as f:
                sv = S.Save(f.read())
            # (only the words wanted are unpacked, not the 153,600 of the array: an array is its length, then its
            # elements, where its table slot points: save.Save.get)
            end = sv.get('Int', savefields.FOOTPRINT_LAST)
            at = sv.raw['UIntArray'].get(savefields.FOOTPRINT)
            tail = None
            if end is not None and at is not None and 0 < end <= sv.u32(at):
                k = min(PATH_CHECK, end)
                tail = (end, list(struct.unpack_from(f'<{k}I', sv.d, at + 4 + 4 * (end - k))))
        except (AssertionError, struct.error, IndexError, KeyError, OSError):
            return None         # (being written: the next check has it)
        self.tails[path] = (mtime, tail)
        return tail

    def evaluate(self, path):
        try:
            with open(path, 'rb') as f:
                sv = S.Save(f.read())
        except (AssertionError, struct.error, IndexError, KeyError, OSError):
            return None
        (fv,) = sv.raw['Bool64bitKey'].values()
        flags = set()
        for off in range(fv, len(sv.d) - 7, 8):
            k = struct.unpack_from('<Q', sv.d, off)[0]
            if k:
                flags.add(k)

        def gb(f):
            return sv.get('Bool', f)

        def ge(f):
            return sv.get('Enum', f)

        def state(test):
            return self.test_state(test, gb, ge)

        bits = ''.join('1' if self.test_done(m['done'], gb, ge, flags) else '0' for m in self.markers)
        states = ''.join(state(m.get('state')) for m in self.markers)
        # What the live reading falls back on, and is checked against (live_done).
        self.base = {'sv': sv, 'flags': flags, 'path': path}
        # Device Dispensers: which of each one's items the game's map shows (the Int behind it is 1 or more) and which
        # it shows as a ?; see the importer's dispenser_seen_fields. One 0/1 string per dispenser, by marker index.
        seen = {i: ''.join('1' if (f is not None and (sv.get('Int', f) or 0) >= 1) else '0' for f in m['seen'])
                for i, m in enumerate(self.markers) if 'seen' in m}
        shown = self.shown(sv)
        travel = self.travel_open(gb, ge, flags)
        counts = {}
        for m, b in zip(self.markers, bits):
            n, d = counts.get(m['type'], (0, 0))
            counts[m['type']] = (n + 1, d + (b == '1'))
        k_n, k_d = counts.get('korok', (0, 0))
        c_n, c_d = counts.get('korok_carry', (0, 0))
        stats = {
            'places': [sum(bool(sv.get('Bool', f)) for f in self.visit_fields), len(self.visit_fields)],
            'playtime': sv.get('UInt', savefields.PLAYTIME),
            'playtime_total': sv.get('UInt', savefields.PLAYTIME_TOTAL),
            **savefields.story_counts(sv.get),
            'hearts': (sv.get('Int', savefields.h('PlayerStatus.Life')) or 0) / 4,
            'max_hearts': (sv.get('Int', savefields.h('PlayerStatus.MaxLife')) or 0) / 4,
            'stamina': (sv.get('Float', savefields.h('PlayerStatus.MaxStamina')) or 0) / 1000,
            'rupees': sv.get('Int', savefields.h('PlayerStatus.CurrentRupee')),
            'saved_pos': sv.get('Vector3', savefields.h('PlayerStatus.SavePos')),
            'korok_seeds': [k_d + 2 * c_d, k_n + 2 * c_n],
            'counts': counts,
        }
        level = levelsensor.weapon_level(self.sensor, lambda f: sv.get('Int', f)) if self.sensor else None
        stats['weapon_level'] = None if level is None else round(level, 2)
        # The Compendium: one digit per entry, its State's index (0 not registered, 1 photographed, 2 bought).
        book = ''.join(state({'enum': f}) for f in self.book_fields)
        stats['compendium'] = [sum(c != '0' for c in book), len(book)]
        # Which variant of each map tile the game shows for this save (towers opened, regions cleared): its flags are
        # Bools or BoolExps (tilestore.py, boolexp.py).
        def tile_flag(name):
            return boolexp.evaluate(savefields.h(name), self.tile_exp, sv, self.enum_values)

        tiles_ = appstate.TILES.choose(tile_flag) if appstate.TILES else None
        # Each quest's step, as the index of its Step_ Enum's value (0 NotReady, 1 Ready, ..., the last Complete);
        # each profile, 1 if registered.
        quests = [int(state({'enum': f})) for f in self.quest_fields]
        profiles = ''.join('1' if sv.get('Bool', p['registered']) else '0' for p in self.adventure['profiles'])
        # Which version of each profile the game shows: the first of its switch list whose flag holds (adventure.py),
        # as the index of that version; the last version where it has no list.
        def version(p):
            key = next((s['key'] for s in p.get('switch', ())
                        if not s['flag'] or boolexp.evaluate(savefields.h(s['flag']), self.quest_exp, sv, self.enum_values)), None)
            keys = [v['key'] for v in p['versions']]
            return keys.index(key) if key in keys else len(keys) - 1
        pver = [version(p) for p in self.adventure['profiles']]
        stats['quests'] = self.quests_done(quests)
        qoff = self.quest_off(quests, sv)
        tracked = sv.get('UInt', savefields.TRACKED_QUEST)
        tracked = next((i for i, q in enumerate(self.adventure['quests']) if savefields.h(q['id']) == tracked), -1)
        return {'loot': self.chest_loot(level), 'done': bits, 'states': states, 'seen': seen, 'shown': shown, 'travel': travel, 'stats': stats, 'tiles': tiles_, 'compendium': book, 'tracked': tracked,
                'quests': quests, 'qoff': qoff, 'profiles': profiles, 'pver': pver, 'dragon_book': self.dragon_book, 'stamps': self.stamps(sv), 'pins': self.pins(sv),
                'last_location': self.spot(sv.get('Vector3', savefields.FRONTIER_POS), path),
                'medallions': mapmarks.medallion_spots(sv.get('Vector3Array', savefields.MEDALLIONS), sv.get('IntArray', savefields.MEDALLION_SET)),
                'horse': {'out': (sv.get('Int', savefields.HORSE_OUT) if sv.get('Int', savefields.HORSE_OUT) is not None else -1) >= 0,
                          'pos': list(sv.get('Vector3', savefields.HORSE_POS) or ())},
                'rip': self.spot(self.footprint_value('Vector3', savefields.DEAD_POS, path), path)}

    def quests_done(self, quests):
        """[cleared, all] of the quests and adventures, from each one's step index (quests, as evaluate gives them): a
        quest is cleared at its last value (Complete). The Achievements' Quest Challenger counts these (book.js)."""
        return [sum(1 for q, i in zip(self.adventure['quests'], quests) if i == len(q['values']) - 1), len(quests)]

    def sensor_fields(self):
        """The GameData Ints the weapon level is summed from (levelsensor.points: each enemy's defeats and the four
        bonus counters), in a fixed order; [] without the level sensor's table."""
        if not self.sensor:
            return []
        if getattr(self, '_sensor_fields', None) is None:
            self._sensor_fields = sorted({h for row in self.sensor['points'] for h in row[:5]})
        return self._sensor_fields

    def chest_loot(self, level):
        """{marker index: [what it holds, its icons]} for each chest whose weapon the game turns into another, or gives
        a bonus, at this weapon level (app/levelsensor.py): the page shows these words in place of the placed weapon's
        (web/markers.js lootOf). Chests it leaves as placed are not listed."""
        out = {}
        if level is None:
            return out
        for i, up in self.upgrades.items():
            group = self.sensor['groups'][up['group']]
            got = levelsensor.pick([e[:3] for e in group], up['actor'], level)
            if not got:
                continue
            actor, plus = got
            step = next(e for e in group if e[0] == actor)
            text = step[3] + (' with a random bonus' if plus else '') + up['rest']
            icons = ([step[4]] if step[4] else []) + up.get('rest_items', [])
            out[i] = [text, icons]
        return out

    def quest_off(self, quests, sv):
        """{quest index: one digit per destination of its current step, 1 = taken off the map}: for the quests whose
        step points to several places, each with a BlackOutFlag (Regional Phenomena's four regions: a region goes once
        its sage is done). sv: anything with the save's get(type, hash)."""
        out = {}
        for i, (q, v) in enumerate(zip(self.adventure['quests'], quests)):
            name = q['values'][v] if 0 <= v < len(q['values']) else None
            step = next((s for s in q['steps'] if s['name'] == name), None)
            dests = (step or {}).get('dests') or []
            if any(d['off'] for d in dests):
                out[i] = ''.join('1' if d['off'] and boolexp.evaluate(savefields.h(d['off']), self.quest_exp, sv, self.enum_values)
                                 else '0' for d in dests)
        return out

    def shown(self, sv):
        """{marker index: '1' or '0'} for the markers whose place on the game's map follows a flag (show_tests); sv:
        anything with the save's get(type, hash)."""
        return {i: '1' if boolexp.evaluate(f, self.show_exp, sv, self.enum_values) else '0'
                for i, f in self.show_tests.items()}

    def travel_open(self, gb, ge, flags):
        """{marker index: '1' or '0'} for the icons the game's map can fast travel to: whether their travel test
        (importer.add_travel) holds, read as test_done reads a done test; and 'medallion', the same for a placed
        Travel Medallion (which ones are placed is the medallions' own list)."""
        out = {i: '1' if self.test_done(x, gb, ge, flags) else '0' for i, x in self.travel_tests.items()}
        if self.medallion_travel:
            out['medallion'] = '1' if self.test_done(self.medallion_travel, gb, ge, flags) else '0'
        return out

    def test_done(self, test, gb, ge, flags):
        """Whether a marker's done test holds, the Bools and Enums from gb(hash) and ge(hash) (the save's, or the
        game's own while it runs), the per-object flags (Bool64bitKey) from the set `flags`."""
        if 'bool' in test:
            return bool(gb(test['bool']))
        if 'enum' in test:
            return ge(test['enum']) == test['is']
        if 'flag' in test:
            return test['flag'] in flags
        if 'never' in test:
            return False
        if 'all' in test:
            return all(self.test_done(x, gb, ge, flags) for x in test['all'])
        return any(self.test_done(x, gb, ge, flags) for x in test['any'])

    def test_state(self, test, gb, ge):
        """One digit per marker, for icons the game draws by state (see the importer's add())."""
        if not test:
            return '0'
        if 'enum' in test:
            values = self.enum_values.get(test['enum'], [])
            v = ge(test['enum'])
            return str(values.index(v)) if v in values else '0'
        return str(sum(bool(gb(f)) for f in test['count']))

    def live_refs(self):
        """(Bool hashes, Enum hashes) the markers' done and state tests read."""
        if getattr(self, '_refs', None) is None:
            bools, enums = set(), set()

            def walk(test):
                if not test:
                    return
                if 'bool' in test:
                    bools.add(test['bool'])
                if 'enum' in test:
                    enums.add(test['enum'])
                bools.update(test.get('count', ()))
                for x in (*test.get('any', ()), *test.get('all', ())):
                    walk(x)

            for m in self.markers:
                walk(m['done'])
                walk(m.get('state'))
                walk(m.get('travel'))
            bools.update(self.visit_fields)          # the places visited
            # The flags behind what the game's map shows (show_tests): the plain Bools and the BoolExps' operands.
            bools.update(f for f in self.show_tests.values() if f not in self.show_exp)
            for ops in self.show_exp.values():
                bools.update(op[1] for op in ops if op[0] == 0)
                enums.update(op[1] for op in ops if op[0] in (1, 11, 12))
            enums.update(self.quest_fields)        # the Adventure Log's steps and the Compendium's states are Enums too
            enums.update(self.book_fields)
            # What the quest destinations' BlackOutFlags read: the plain Bools, and the BoolExps' operands.
            for q in self.adventure['quests']:
                for st in q['steps']:
                    bools.update(savefields.h(d['off']) for d in st.get('dests', ()) if d['off'] and savefields.h(d['off']) not in self.quest_exp)
            for ops in self.quest_exp.values():
                bools.update(op[1] for op in ops if op[0] == 0)
                enums.update(op[1] for op in ops if op[0] in (1, 11, 12))
            # What the map tiles' variants read (tilestore.py): each Skyview Tower's IsOpenCannon flag and the story-region
            # flags, which are Bools or BoolExps (whose operands are read too).
            names = {f'IsOpenCannon.{tw}' for r in (appstate.TILES.rules.values() if appstate.TILES else ()) for tw in r.get('towers', ())}
            names.update(f for r in (appstate.TILES.rules.values() if appstate.TILES else ()) for f, _ in r.get('flags', ()))

            def exp(hh, depth=0):
                ops = self.tile_exp.get(hh)
                if ops is None or depth > 16:
                    bools.add(hh)
                    return
                for op in ops:
                    if op[0] == 0:
                        bools.add(op[1])
                    elif op[0] == 10:
                        exp(op[1], depth + 1)
                    elif op[0] in (1, 11, 12):
                        enums.add(op[1])

            for n in names:
                exp(savefields.h(n))
            self._refs = (bools, enums)
        return self._refs

    def quest_index(self, name_hash):
        """The Adventure Log quest with this name hash (as the tracked quest's field holds it), -1 for none."""
        return self.quest_hashes.get(name_hash, -1)

    def footprint_value(self, type_name, h, progress_path):
        try:
            with open(os.path.join(os.path.dirname(progress_path), 'footprint.sav'), 'rb') as f:
                return S.Save(f.read()).get(type_name, h)
        except (OSError, AssertionError, struct.error):
            return None

    def spot(self, pos, progress_path):
        """{pos, layer} of a position the map marks; None if the save has none. Below -100 it is the Depths (the
        surface never goes that low); above, its layer is that of the nearest point of Hero's Path, as the height alone
        does not tell a low sky island from the surface. (The path was asked first before 2026-11-11, which put a
        flag in the Depths on the surface when Link had walked the surface above it: the path keeps no height.)"""
        if not pos or not any(abs(c) > 1e-3 for c in pos):
            return None
        if pos[1] < -100:
            return {'pos': [round(c, 1) for c in pos], 'layer': 'depths'}
        slot = int(os.path.basename(os.path.dirname(progress_path))[-1])
        trail = self.hero_path(slot)
        best, layer = 60.0 ** 2, None
        for i in range(0, len(trail), 3):
            d = (trail[i] - pos[0]) ** 2 + (trail[i + 1] - pos[2]) ** 2
            if d < best and trail[i + 2] & 3 != 2:
                best, layer = d, trail[i + 2] & 3
        if layer is None:
            layer = 2 if pos[1] < -100 else 0 if pos[1] >= 950 else 1
        return {'pos': [round(c, 1) for c in pos], 'layer': ('sky', 'surface', 'depths')[layer]}

    def autobuild(self, slot=None):
        """The Autobuild menu's builds (autobuild.py) and schematics, as the game lists them: from the running game
        while it can be read (its builds then are the menu's, and the pictures it has drawn are kept, see
        autobuild.store_pictures), else from the slot's progress.sav. Schematics: those the player has (IsOwned, from
        cache/schematics.json, the importer's), with their favourite and new marks, in the menu's order."""
        import autobuild
        if getattr(self, 'part_names', None) is None:
            self.part_names = autobuild.Names(appstate.TILES.r if appstate.TILES else t.RomFS())
        store = os.path.join(appstate.CACHE, 'autobuild')
        sch = self.schematics()
        hashes = [s[k] for s in sch['schematics'] for k in ('owned', 'favourite', 'new') if s[k]]
        out, flags = None, {}
        if slot is None and livegame.LIVE.proc is not None:
            with livegame.LIVE_LOCK:
                live = livedata.capture_build_pictures()
                cams = icons = None
                try:
                    gb = livegame.LIVE._gamedata('Bool') if live else None
                    flags = (gb.read_many('Bool', hashes) if gb and hashes else None) or {}
                    if live:
                        cams = livegame.LIVE.field_array('Vector3Array', autobuild.CAMERA)
                        icons = livegame.LIVE.field_array('Vector3Array', autobuild.ICON_CAMERA)
                except (OSError, struct.error, TypeError):
                    flags = {}
            if live:
                recs, order, fav = live
                out = autobuild.describe_records(recs, order, fav, self.part_names, store, cameras=cams, icons=icons)
                out['source'] = 'game'
        slots = self.slots()
        pick = self.pick(slots, slot)
        sv = None
        if pick is not None and (out is None or len(flags) < len(hashes)):
            with open(pick['path'], 'rb') as f:
                sv = S.Save(f.read())
        if out is None:
            if sv is None:
                return {'history': [], 'other': [[], []], 'schematics': [], 'labels': sch['labels'], 'source': None}
            out = autobuild.describe(sv, self.part_names, store)
            out['source'] = 'save'
        # A flag the running game's data did not give (just after attaching, or a read caught mid-write) is the save's.
        if sv is not None:
            for hsh in hashes:
                if hsh not in flags:
                    flags[hsh] = sv.get('Bool', hsh)
        out['schematics'] = [{'actor': s['actor'], 'name': s['name'], 'favourite': bool(flags.get(s['favourite'])),
                              'new': bool(flags.get(s['new']))}
                             for s in sch['schematics'] if s['owned'] and flags.get(s['owned'])]
        out['labels'] = sch['labels']
        return out

    def schematics(self):
        """cache/schematics.json (app/importer.py write_schematics), read once."""
        if getattr(self, '_schematics', None) is None:
            try:
                with open(os.path.join(appstate.CACHE, 'schematics.json'), encoding='utf-8') as f:
                    self._schematics = json.load(f)
            except (OSError, ValueError):
                return {'schematics': [], 'labels': {}}
        return self._schematics

    def schematic_picture(self, actor):
        """The game's own picture of a schematic (Game/BluePrint/Texture/<actor>.png, 320 x 180), or None."""
        if actor not in {s['actor'] for s in self.schematics()['schematics']}:
            return None
        try:
            return (appstate.TILES.r if appstate.TILES else t.RomFS()).read(f'Game/BluePrint/Texture/{actor}.png')
        except (KeyError, OSError):
            return None

    def hero_path(self, slot=None):
        """Hero's Path from the slot's footprint.sav (beside progress.sav, in the same format): the UIntArray
        FOOTPRINT, filled up to the Int FOOTPRINT_LAST. Each point is one u32, worked out against Link's position in
        the running game as he walked and in the game's code (main+0xc8e548): bits 20-31 |z| and bit 19 its sign,
        bits 6-18 |x| and bit 5 its sign (whole units), bits 3-4 the layer (0 sky, 1 surface, 2 Depths), bit 1 a death and bit 2 a warp (the game's code writes
        a point at once with that bit, where Link died or warped from; the next point is where he came back). A ring
        buffer: once the array is full the game starts again from its start, so the oldest point follows the last.
        Returns [x, z, layer | flags << 2, ...] (flags: 1 death, 2 warp), oldest first."""
        slots = self.slots()
        if not slots:
            return []
        pick = self.pick(slots, slot)
        if pick is None:
            return []
        path = os.path.join(os.path.dirname(pick['path']), 'footprint.sav')
        try:
            mtime = os.path.getmtime(path)
            cached = self.cache.get(path)
            if cached and cached[0] == mtime:
                return cached[1]
            with open(path, 'rb') as f:
                sv = S.Save(f.read())
        except (OSError, AssertionError, struct.error):
            return []
        arr = sv.get('UIntArray', savefields.FOOTPRINT) or []
        out = savefields.footprint_points(arr, sv.get('Int', savefields.FOOTPRINT_LAST) or 0)
        self.hero_capacity = len(arr)
        self.cache[path] = (mtime, out)
        return out

    def stamps(self, sv):
        """The stamps placed on the map: [{pos [x, z], layer, symbol (0 Sword ... 9 Ore, the stamp part's Pattern
        frame)}]."""
        pos = sv.get('Vector2Array', savefields.STAMP_POS)
        lay = sv.get('EnumArray', savefields.STAMP_LAYER)
        sym = sv.get('EnumArray', savefields.STAMP_SYMBOL)
        if not (isinstance(pos, list) and isinstance(lay, list) and isinstance(sym, list)):
            return []
        names = lambda h: self.enum_array[h].get('RawValues') or []
        hashes = lambda h: self.enum_array[h].get('Values') or []
        out = []
        for p, l, s in zip(pos, lay, sym):
            if s not in hashes(savefields.STAMP_SYMBOL):
                continue
            k = hashes(savefields.STAMP_SYMBOL).index(s)
            layer = names(savefields.STAMP_LAYER)[hashes(savefields.STAMP_LAYER).index(l)] if l in hashes(savefields.STAMP_LAYER) else ''
            if k > 0 and layer in savefields.STAMP_LAYERS:
                out.append({'pos': [round(p[0], 1), round(p[1], 1)], 'layer': savefields.STAMP_LAYERS[layer], 'symbol': k - 1})
        return out

    def pins(self, sv):
        """The six pins placed on the map, as mapmarks.marks_sample gives the game's own: [{pos [x, z], y, layer, colour
        (0 Red ... 5 LightBlue)}], with no slot (a pin is removed in the game, not in a save), the layer worked out as
        the live one's (mapmarks.pin_layer). Before 2026-12-18 no pin showed without the game (the player's list of
        2026-11-30, 11)."""
        pos = sv.get('Vector3Array', savefields.PIN_POS)
        col = sv.get('EnumArray', savefields.PIN_ENUM)
        if not (isinstance(pos, list) and isinstance(col, list)):
            return []
        values = (self.enum_array.get(savefields.PIN_ENUM) or {}).get('Values') or []
        out = []
        for p, c in zip(pos, col):
            k = values.index(c) if c in values else 0
            if k > 0:                       # (the first value is Invalid: no pin in that place)
                out.append({'pos': [p[0], p[2]], 'y': p[1], 'layer': mapmarks.pin_layer(p[1], p[0], p[2]), 'colour': k - 1})
        return out
