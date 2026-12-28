"""Builds what TotK Notes needs from the game's own files, the first time it runs (or after an update that changes
what it builds): the game data list, the placed actors, the markers, the map icons and fonts, and which tower each
map tile letter stands for. Takes a minute or two; the map tiles themselves are decoded later, as they are shown.

  firstrun.py            runs every step and prints its progress
"""
import json
import os
import pickle
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
import totkfmt as t      # noqa: E402

# Bumped to build everything again at the next start (a change to the build itself, or to what every step shares).
# A change to what one step writes bumps that step's version in STEP_VERSIONS instead: an update then builds only that
# step and the steps that read what it writes (STEP_NEEDS), not the whole minute.
VERSION = 51
STAMP = os.path.join(t.DATA, 'built.json')


def gdl():
    """The game's GameDataList (every save field: type, hash, default), for reading saves."""
    os.makedirs(t.WORK, exist_ok=True)
    data = t.byml(t.RomFS().read('GameData/GameDataList.Product.140.byml.zs'))['Data']
    with open(os.path.join(t.WORK, 'gdl.pkl'), 'wb') as f:
        pickle.dump(data, f)


def actors():
    import actors as a
    a.main()


def markers():
    import importer
    imp = importer.Import()
    imp.run()
    imp.write()


def dungeon_maps():
    # The pictures of the temples' and the Castle's maps (app/dungeonmaps.py), as the markers step found them: 27 of
    # 3000 x 3000, 30 MB, 10 s (2026-11-24). Optional as the dragons are: a picture another build's files do not have
    # or that does not decode leaves the app without the dungeon maps (markers.json written again without them; the
    # markers keep their floors, unused), noted in the stamp, instead of stopping the build.
    import dungeonmaps
    path = os.path.join(t.DATA, 'markers.json')
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    try:
        dungeonmaps.export(t.RomFS(), data.get('dungeons') or [], os.path.join(t.DATA, 'dungeons'))
    except Exception as ex:
        import traceback
        traceback.print_exc()
        import applog
        data['dungeons'] = []
        t.write_json(path, data, ensure_ascii=False, separators=(',', ':'))
        return f"the temples' maps are not shown: {applog.describe(ex)}"


def ui():
    import importer
    import iconparts
    importer.import_ui()
    iconparts.main(t.DATA)


def compendium():
    import compendium as c
    c.main()


def dragons():
    # The dragons' models for the map (app/dragonmodel.py). Needs the MeshCodec helper (tools/mc_decode); without
    # it the map shows the dragons as pictures. They are the one optional step: a failure here (the helper crashed or
    # hung, a model the reader cannot take) keeps the pictures and is noted in the stamp, instead of stopping the whole
    # build and sending the app back to the earlier game (export removes the old dragons.json before it starts).
    import dragonmodel
    if not dragonmodel.decoder():
        print('mc_decode not found: dragons stay pictures')
        return 'mc_decode not found: the dragons are shown as pictures'
    try:
        dragonmodel.export()
    except Exception as ex:
        import traceback
        traceback.print_exc()
        import applog
        return f'the dragons are shown as pictures: {applog.describe(ex)}'


def adventure():
    # The Adventure Log's quests and the Character Profiles (app/adventure.py).
    import adventure as a
    a.main()


def regions():
    # Which variant of each map tile the game shows when (app/tilerules.py).
    import tilerules
    tilerules.main()


STEPS = [('Reading the game data list', gdl), ('Collecting the map\'s actors', actors), ('Building the markers', markers),
         ("The temples' maps", dungeon_maps), ('Map icons and fonts', ui), ('The Hyrule Compendium', compendium),
         ('The Adventure Log and Character Profiles', adventure),
         ("The dragons' models", dragons), ('Tower regions of the map tiles', regions)]

# Each step's own version (by its function's name; a step not named here is at 1). Bump one when that step changes what
# it writes. The times are those of a whole build on 1.4.3 (2026-11-30, 64 s in all): gdl 1 s, actors 11 s, markers
# 12 s, dungeon_maps 10 s, ui 19 s, compendium 5 s, adventure 1 s, dragons 5 s, regions 0 s. (Since then dungeon_maps
# about 3.5 s, ui about 10 s: the PNG level and the fonts, docs/RESEARCH.md 'Map tiles'.)
STEP_VERSIONS = {'gdl': 1, 'actors': 1, 'markers': 7, 'dungeon_maps': 1, 'ui': 6, 'compendium': 1, 'adventure': 1,
                 'dragons': 1, 'regions': 1}
# (ui 2, 2026-11-30: the map pin's part, PaAppMapPinBtn_00, and its line's two textures)
# (ui 3, 2026-11-30: the fonts kept to the characters the app shows, importer.font_chars)
# (ui 4, 2026-12-18: the Stamp Box's button part, PaAppMapStampListBtn_00, iconparts.PARTS)
# (ui 5, 2026-12-18: the HUD's stamina wheel, PaStaminaGauge_00 with its curves and its rings' pictures Stamina_00 to 02)
# (ui 6, 2026-12-19: the stamina wheel's GaugeSpeed and GaugeFull, and the extra stamina's wheels, PaExtraStaminaGauge_00
# with its place in the HUD and its pictures StaminaiEx_00 and StaminaiExGlow_00)
# (markers 2, 2026-12-02: the Room of Awakening at its own fast-travel point, importer.Import.own_warp)
# (markers 3, 2026-12-07: each travel point's test, importer.Import.add_travel)
# (markers 4, 2026-12-07: the game's own Travel rule per icon, its destination name, and the Room, lab and Central
# Mine, importer.Import.add_travel)
# (markers 5, 2026-12-07: the Central Mine's icon, importer.Import.add_start_icons; no icon at the Akkala lab)
# (markers 6, 2026-12-07: the Travel Medallions' travel test, importer.Import.add_travel `medallion_travel`)
# (markers 7, 2026-12-25: each icon's area, the game's grid read at its right size, areas.X0)
# What each step reads of another's (work/gdl.pkl, work/actors.pkl, markers.json): built again with it. The actors'
# file is removed after a build (LEFTOVERS), so a step that reads it has the actors collected again first; the same
# actors, so that alone builds nothing else again.
STEP_NEEDS = {'markers': ('gdl', 'actors'), 'dungeon_maps': ('markers',), 'ui': ('markers',), 'compendium': ('actors',),
              'adventure': ('gdl',), 'regions': ('gdl',)}
# And the other way: a step that changes another's output can only run after that one has run again. The temples' maps
# write markers.json's dungeons empty when they fail (dungeon_maps), so running them again alone would read that empty
# list and export nothing (review 2026-11-30). (The icons, ui, read markers.json for the chests' items and the Korok
# effects, importer.import_ui.)
STEP_REDOES = {'dungeon_maps': ('markers',)}
# The decoded map tiles (cache/vtiles, clear_tiles) are kept across builds while the decoder (tiles.py, astc.dll) and the
# game folder stay the same: bump this when the decoder changes what it makes (a stamp without it was at 1; 2: the two
# closest zooms without their compression's squares, tiles.decode_clean).
TILES_VERSION = 2


def step_versions():
    """{step: version} for the steps of this app, as the stamp keeps them."""
    return {fn.__name__: STEP_VERSIONS.get(fn.__name__, 1) for _, fn in STEPS}


def plan(old):
    """The steps a build runs, by function name, from the stamp of the last one: all of them unless that build was
    whole, of this VERSION and for this game folder; else the steps whose version changed and those that read what
    they write (a stamp with no step versions, written before they were kept, was built with every step at 1), and the
    files those need that a build removes or that are missing."""
    names = [fn.__name__ for _, fn in STEPS]
    if old.get('version') != VERSION or old.get('recomp') != t.RECOMP:
        return set(names)
    have = old.get('steps') if isinstance(old.get('steps'), dict) else {}
    run = {k for k in names if have.get(k, 1) != STEP_VERSIONS.get(k, 1)}
    # (until nothing more is added: what reads a step that runs, and what a step that runs must have run again first)
    while True:
        more = {k for k in names if k not in run and (any(n in run for n in STEP_NEEDS.get(k, ()))
                                                      or any(k in STEP_REDOES.get(n, ()) for n in run))}
        if not more:
            break
        run |= more
    # (made again without counting as changed: the same game's files, so nothing that reads them is built again)
    if any('actors' in STEP_NEEDS.get(k, ()) for k in run) and 'actors' in names:
        run.add('actors')
    if run and not os.path.isfile(os.path.join(t.WORK, 'gdl.pkl')) and 'gdl' in names:
        run.add('gdl')
    return run


def ready():
    """Whether everything is built, for this version and this recomp folder."""
    s = stamp()
    return (s.get('version') == VERSION and s.get('recomp') == t.RECOMP and not plan(s)
            and s.get('tiles', 1) == TILES_VERSION)


class Progress:
    """The state of a run, for the setup page: step n of len(STEPS), its name, done, or an error (and, after one, the game
    the app goes back to at its next start: `back`, its folder)."""

    def __init__(self):
        self.step, self.name, self.done, self.error, self.back = 0, '', False, None, None
        self.again = False      # the data is built again at the next start (it was built, but could not be loaded)
        self.notes = {}         # what an optional step could not do ({step: why}), kept in the stamp too

    def as_dict(self):
        return {'step': self.step, 'steps': len(STEPS), 'names': [n for n, _ in STEPS], 'name': self.name,
                'done': self.done, 'error': self.error, 'back': self.back, 'again': self.again, 'notes': self.notes}


def stamp():
    """The stamp (built.json) as a dict ({} when there is none): version, recomp, time, notes (what an optional step
    could not do, which the report shows)."""
    try:
        with open(STAMP, encoding='utf-8') as f:
            s = json.load(f)
    except (OSError, ValueError):
        return {}
    return s if isinstance(s, dict) else {}


def last_built():
    """The folder of the game the data was last built for (the stamp's), or None."""
    return stamp().get('recomp')


def fall_back(prev):
    """After a build that stopped: the earlier steps have already replaced the files of the game the data was built for
    (the game data list, the actors), so that data is not good any more and the stamp says so (a version no build has: it is
    built again at the next start). The folder the app remembers is that earlier game's again, so that the next start is not
    the same failure again; a game the player pointed to by hand that failed is forgotten. Returns the earlier game's folder,
    or None when there was none (a first run: nothing to go back to)."""
    bad = t.RECOMP
    if not prev or os.path.normcase(os.path.abspath(prev)) == os.path.normcase(os.path.abspath(bad or '')) or not t.is_recomp(prev):
        return None
    g = t.game_of(bad)
    if g and g.get('custom'):
        t.forget_custom(bad)
    with t.editing_config() as cfg:
        cfg['recomp'] = cfg['last_game'] = prev
    invalidate(prev)
    return prev


def invalidate(recomp):
    """Marks the data as not built (a version no build has, so the next start builds it again), keeping recomp as the
    game it was last built for (last_built: where fall_back goes back to)."""
    t.write_json(STAMP, {'version': 0, 'recomp': recomp, 'time': time.time()})


# What a build leaves that nothing reads afterwards: the placed actors the markers and the Compendium were made from
# (58 MB; gdl.pkl stays, the server reads it), and files an earlier version of the app wrote (tile_regions.json, before
# tile_rules.json).
# (app.ico and app.png: the window's icon was made here from the game's Travel Medallion marker until 2026-11-24;
# the windows and the page now use the program's own icon, app/web/app.ico, the player's choice.)
LEFTOVERS = [os.path.join('work', 'actors.pkl'), os.path.join('work', 'links.pkl'), 'tile_regions.json', 'app.ico', 'app.png']


def clear_tiles():
    """Removes the decoded map tiles (cache/vtiles: tilestore.py decodes them again as they are shown). A build runs for a
    new version of the app or another game folder, and the tiles are named by the game's file names only: kept, the old
    game's or the old decoder's tiles would be served (audit 2026-11-17, M-6). A change to the tile decoder (tiles.py)
    therefore bumps TILES_VERSION; a build for the same game and decoder keeps them (run)."""
    import shutil
    shutil.rmtree(os.path.join(t.DATA, 'vtiles'), ignore_errors=True)


def run(progress=None):
    progress = progress or Progress()
    prev = last_built()
    try:
        old = stamp()
        # (a build asked for while the stamp says nothing changed is one asked for on purpose: all of it; but for the
        # tile decoder alone, which only clears the tiles)
        todo = plan(old)
        if not todo and old.get('tiles', 1) == TILES_VERSION:
            todo = {fn.__name__ for _, fn in STEPS}
        whole = todo == {fn.__name__ for _, fn in STEPS}
        # Before the first step replaces anything: closing the app mid-build must not leave the old stamp, which would
        # pass ready() with half the files of the new build (audit 2026-11-17); the next start then builds it all.
        invalidate(prev)
        if whole or old.get('tiles', 1) != TILES_VERSION:
            clear_tiles()
        # (the notes of the steps not run again stay: what an optional step could not do is still so)
        notes = {} if whole else {k: v for k, v in (old.get('notes') or {}).items() if k not in todo}
        for i, (name, fn) in enumerate(STEPS):
            progress.step, progress.name = i + 1, name
            if fn.__name__ not in todo:
                continue
            t0 = time.time()
            note = fn()
            if note:
                notes[fn.__name__] = note
            print(f'{name}: {time.time() - t0:.0f}s', flush=True)
        t.write_json(STAMP, {'version': VERSION, 'recomp': t.RECOMP, 'time': time.time(), 'notes': notes,
                             'steps': step_versions(), 'tiles': TILES_VERSION})
        progress.notes = notes
        progress.done = True
        for rel in LEFTOVERS:
            try:
                os.remove(os.path.join(t.DATA, rel))
            except OSError:
                pass
    except Exception as ex:          # shown on the setup page
        import traceback
        traceback.print_exc()
        import applog
        progress.error = f'{progress.name}: {applog.describe(ex)}'
        try:
            progress.back = fall_back(prev)
        except Exception:
            traceback.print_exc()
    return progress


def start():
    """Runs the steps in a background thread; returns its Progress."""
    p = Progress()
    threading.Thread(target=run, args=(p,), daemon=True).start()
    return p


if __name__ == '__main__':
    p = run()
    sys.exit(1 if p.error else 0)
