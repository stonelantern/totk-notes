"""The loading screen's own animation clock, read from the running game (docs/RESEARCH.md "When a fast travel shows").

A fast travel's loading screen (the game's UILoadingFadeScreen) is one of the screens the game's UI manager keeps in a
table, made when the travel starts and freed when it ends. Its animations each have a controller holding the frame it
is at, as a float that rises 30 a second, so the game's own count says exactly where the screen is: when the player's
icon on its map warps away (PaLoadingFadeMapIconPlayer_00's Warp), when the map changes (LoadingFade_00_MapChange),
when the screen closes (its Out). Nothing here is a delay measured on a recording: every number is the game's.

How it is found in any build, from the game's own code and data, not from fixed addresses:
- the UI manager's global: the sequence that waits for the screen (SeqExecuteOpenLoadingFade) asks the manager for the
  screen by its id (HASH) with a movz/movk pair, and loads the manager through the global just before it. The code is
  searched for that pair; a few other functions ask for the same screen through other globals, so each global found is
  tried until one is a manager (its table has HASH in it).
- the screen: the table's entry for HASH, null while no loading screen exists.
- its controllers: an object whose pointer at +0x18 points at an animation's `pai1` section, in the game's memory as it
  is in the game's file (UI/LayoutArchive/Common.Product.*.blarc.zs, read from the running game's own folder), so the
  three animations asked for are found by their exact bytes, among the objects reachable from the screen.
Measured on game 1.4.3 (the main recomp, 2026-11-13, four fast travels, a recorder reading every UI screen's pointer
and the controllers' frames every 3 ms). The class layouts (the constants below) are that build's; a build whose
layout differs is not read (it fails the checks below, and says so in the report) and the page times the travel from
Link's jump, as before.
"""
import struct
import threading
import time

import numpy as np

# The screen's id in the UI manager (the number the game's code asks for it with).
HASH = 0x012EA343
# The UI manager (from the code of SeqExecuteOpenLoadingFade, 0x1fdbcdc in 1.4.3): its count of screens, its table of
# them, and the object that maps an id to an index in it (an open-addressing table of (id, index) pairs).
MGR_COUNT, MGR_TABLE, MGR_LOOKUP = 0x8, 0x10, 0x28
LOOK_ENTRIES, LOOK_CAPACITY = 0x18, 0x24
# A controller: the animation's data, the frame (a float) and its state (1 while it plays).
CTL_ANIM, CTL_FRAME = 0x18, 0x20
# The panes looked for by the name each carries inline (a pane's name at +0xB0): the two that hold the screen's maps (the
# old and the new one), whose translation (x, y in layout units, +0x30) the game moves, 50 units and back, while the map
# changes (docs/RESEARCH.md "The loading screen's map pans"), and the layout's root, whose size (+0x50: width, height) is the
# unit's measure (1920 by 1080 on the 16:9 layouts of 1.4.3 and 1.1.0). A translation beyond PAN_MAX is not one (the
# layout is not this one).
NAMED = {'pan0': b'P_CaptureMap_00\0', 'pan1': b'P_CaptureMap_01\0', 'root': b'RootPane\0'}
PANES = ('pan0', 'pan1')
PANE_NAME, PANE_AT, PANE_SIZE = 0xB0, 0x30, 0x50
PAN_MAX = 100.0
SCREEN_STATE = 0x16E                  # the screen's own state byte: 1 opening, 2 open, 3 closing, 0 closed
# The animations asked for: key -> the file (without .bflan) in the layout archive, and what it is on screen.
ANIMS = {
    'warp': 'PaLoadingFadeMapIconPlayer_00_Warp',     # 45 frames: the player's icon warps away
    'change': 'LoadingFade_00_MapChange',             # 140 frames: the old map fades out, the new one in
    'out': 'LoadingFade_00_Out',                      # 30 frames: the screen goes
}
ARCHIVE = 'UI/LayoutArchive/Common.Product.140.Nin_NX_NVN.blarc.zs'
CRAWL_OBJECTS, CRAWL_DEPTH, OBJECT_BYTES = 12000, 5, 0x120
CRAWLS, CRAWL_EVERY = 8, 0.25         # a screen is searched at most this often, this many seconds apart
ABSENT_TRAVELS = 2                    # a thing not found in this many screens, after all their searches, is not waited for
RETRY = 2.0                           # seconds between looks for the manager while it is not there yet
KEEP_TRAVELS = 6                      # the last travels the report tells


def code_slots(ins):
    """The offsets (in the main module) of the globals the game's code loads the UI manager through, for each place that
    asks for the loading screen by its id: a movz/movk pair building HASH, the ADRP + LDR that loaded a global within 24
    instructions before it. Most often named first."""
    lo, hi = HASH & 0xFFFF, HASH >> 16
    is_movz = (ins & 0xFFE00000) == 0x52800000
    votes = {}
    for i in np.nonzero(is_movz & (((ins >> 5) & 0xFFFF) == lo))[0]:
        rd = int(ins[i]) & 31
        if not any((int(ins[k]) & 0xFFE0001F) == (0x72A00000 | rd) and (int(ins[k]) >> 5) & 0xFFFF == hi
                   for k in range(i + 1, min(i + 4, len(ins)))):
            continue
        slot = None
        for b in range(int(i) - 1, max(int(i) - 24, 0), -1):
            w = int(ins[b])
            if (w & 0xFFC00000) != 0xF9400000:          # LDR Xt, [Xn, #imm]
                continue
            rn = (w >> 5) & 31
            for a in range(b - 1, max(b - 12, 0), -1):
                v = int(ins[a])
                if (v & 0x9F000000) == 0x90000000 and (v & 31) == rn:      # the ADRP that made Xn
                    imm = (((v >> 5) & 0x7FFFF) << 2) | ((v >> 29) & 3)
                    if imm >= 1 << 20:
                        imm -= 1 << 21
                    slot = ((a * 4) & ~0xFFF) + (imm << 12) + ((w >> 10) & 0xFFF) * 8
                    break
            if slot is not None:
                break
        if slot is not None:
            votes[slot] = votes.get(slot, 0) + 1
    return [s for s, _ in sorted(votes.items(), key=lambda kv: -kv[1])]


def pai1_of(bflan):
    """The animation section (`pai1`) of a BFLAN file's bytes, or None."""
    if bflan[:4] != b'FLAN':
        return None
    hdr, count = struct.unpack_from('<H', bflan, 6)[0], struct.unpack_from('<H', bflan, 0x10)[0]
    off = hdr
    for _ in range(count):
        size = struct.unpack_from('<I', bflan, off + 4)[0]
        if bflan[off:off + 4] == b'pai1':
            return bytes(bflan[off:off + size])
        off += size
    return None


def sections_of(folder):
    """{key: the animation's pai1 section} from the game's own files in `folder` (the running game's), or raises
    OSError / KeyError / ValueError."""
    import totkfmt as t
    files = t.sarc_files(t.RomFS.shared(folder).read(ARCHIVE))
    out = {}
    for key, name in ANIMS.items():
        sec = pai1_of(files[f'anim/{name}.bflan'])
        if not sec:
            raise ValueError(f'no animation section in {name}')
        out[key] = sec
    return out


def lookup(read, entries, capacity, key):
    """What the manager's lookup (an open-addressing table of 8-byte (id, value) pairs, probing on from id % capacity,
    the game's own function at 0x3e9848) gives for an id; None if it has none."""
    raw = read(entries, capacity * 8)
    if not raw or len(raw) < capacity * 8 or not key:
        return None
    i = key % capacity
    for _ in range(capacity):
        k, v = struct.unpack_from('<II', raw, i * 8)
        if k == key:
            return v
        if k == 0:
            return None
        i = (i + 1) % capacity
    return None


class Screen:
    """The loading screen of one run of the game. poll() every reading; see the module's docstring."""

    def __init__(self, proc, base, folder):
        self.proc, self.base, self.folder = proc, base, folder
        self.status = 'preparing'       # 'preparing', 'looking' (the manager is not there yet), 'ready', 'unsupported'
        self.why = ''                   # what is wrong, while it is not ready
        self.slots, self.keys, self.heads = [], {}, {}
        self.var = None                 # where the manager's pointer is kept
        self.index = None               # the screen's place in the manager's table
        self.screen = 0                 # the screen as last seen (0: none)
        self.ctl = {}                   # key -> the controller's address, for this screen
        self.tried = 0.0
        self.confirmed = None           # when the frames were seen to rise: the reading is the game's
        self.unmatched = 0              # screens seen whose animations could not be matched in the game's memory
        self.pan_seen = None            # when the map panes' translation was last read
        self.lay = None                 # the layout's size, from its root pane
        self.heads_at = {}              # key -> the pointer to its animation's data, as found (to see a controller replaced)
        self.paths = {}                 # key -> the offsets from the screen to its object, as the last search found them
        self.absent = {}                # key -> screens whose searches all ended without finding it
        self.travels = []               # the last travels' timelines, for the report
        self.rec = None
        threading.Thread(target=self._prepare, daemon=True).start()

    # ---- finding it

    def _prepare(self):
        import gamecode
        try:
            ins = gamecode.text_of(self.proc, self.base)
            if ins is None or not len(ins):
                return self._give_up("the game's code could not be read")
            self.slots = code_slots(ins)
            if not self.slots:
                return self._give_up("the loading screen's id was not found in the game's code")
            del ins
            if not self.folder:
                return self._give_up("the game's folder is not known (its files give the animations' data)")
            self.keys = sections_of(self.folder)
        except Exception as e:      # (whatever it was: this thread must end with a reason, not silently)
            return self._give_up(f"the game's code or layout file could not be read ({e.__class__.__name__}: {e})")
        self.heads = {sec[:0x10]: key for key, sec in self.keys.items()}
        self.status, self.why = 'looking', 'the UI manager has not been found yet'

    def _give_up(self, why):
        self.status, self.why = 'unsupported', why

    def _manager(self):
        """Looks for the manager through each global found in the code; sets var and index, or says why not."""
        r = self.proc
        why = []
        for slot in self.slots:
            v = r.u64(self.base + slot)
            var = (v if v >= self.base else self.base + v) if v else None
            mgr = r.u64(var) if var else None
            if not mgr:
                why.append(f'{slot:#x}: no manager yet')
                continue
            look = r.u64(mgr + MGR_LOOKUP)
            entries = r.u64(look + LOOK_ENTRIES) if look else None
            cap = r.read(look + LOOK_CAPACITY, 4) if look else None
            count = r.read(mgr + MGR_COUNT, 4)
            cap, count = (struct.unpack('<I', cap)[0] if cap else 0), (struct.unpack('<I', count)[0] if count else 0)
            if not entries or not 0 < cap < 1 << 16 or not 0 < count < 1 << 12:
                why.append(f'{slot:#x}: not the UI manager (its layout differs or it is something else)')
                continue
            idx = lookup(r.read, entries, cap, HASH)
            if idx is None or idx >= count:
                why.append(f'{slot:#x}: its table has no loading screen')
                continue
            self.var, self.index = var, idx
            self.status, self.why = 'ready', ''
            return True
        self.status, self.why = 'looking', '; '.join(why) or 'no global'
        return False

    def _screen(self):
        """The screen's address (0 while none exists); None if unreadable."""
        r = self.proc
        mgr = r.u64(self.var)
        table = r.u64(mgr + MGR_TABLE) if mgr else None
        return r.u64(table + 8 * self.index) if table else None

    def _need(self):
        """The things still to find on this screen: its controllers and named panes, not those that screens searched to
        the end have not had (ABSENT_TRAVELS: a build whose screen lacks one is not made to wait for it every time)."""
        return {k for k in (*self.keys, *NAMED) if k not in self.ctl and self.absent.get(k, 0) < ABSENT_TRAVELS}

    def _is(self, key, a):
        """Whether the object at `a` is the one `key` names: a pane by its inline name, a controller by its animation's
        data, byte for byte as the game's file has it."""
        r = self.proc
        if key in NAMED:
            return r.read(a + PANE_NAME, len(NAMED[key])) == NAMED[key]
        q = r.u64(a + CTL_ANIM)
        sec = self.keys.get(key)
        return bool(sec and q and 0x10000 < q < 1 << 47 and r.read(q, len(sec)) == sec)

    def _follow(self, s, key):
        """The object `key` names, by the offsets the last search found it through (a few reads, where a search is some
        thousand); None where the chain does not lead to it (the screen is not made yet, or is not the same)."""
        a = s
        for off in self.paths.get(key, ()):
            a = self.proc.u64(a + off)
            if not a or not 0x10000 < a < 1 << 47:
                return None
        return a if self._is(key, a) else None

    def _crawl(self, s, want):
        """The objects of `want` (keys of the animations' controllers and of NAMED), among the objects reachable from the
        screen (not through the manager and the other screens it keeps), by a breadth-first search; where they were found
        is kept in `paths`, so that the next screen is read without one."""
        r = self.proc
        mgr = r.u64(self.var)
        table = r.u64(mgr + MGR_TABLE) if mgr else None
        raw = r.read(mgr + MGR_COUNT, 4) if mgr else None
        count = struct.unpack('<I', raw)[0] if raw else 0
        # The same bound as when the manager was found (_manager): read again here, as the game tears its UI down a
        # garbage count must not become a read of up to 32 GB (audit 2026-11-17, M-4).
        if not 0 < count < 1 << 12:
            count = 0
        raw = r.read(table, 8 * count) if table and count else None
        skip = set(struct.unpack(f'<{count}Q', raw)) if raw and len(raw) == 8 * count else set()
        skip.add(mgr)
        skip.discard(s)
        order, depth, parent, found = [s], {s: 0}, {}, {}
        i = 0
        while i < len(order) and len(order) < CRAWL_OBJECTS and len(found) < len(want):
            a = order[i]
            i += 1
            data = r.read(a, OBJECT_BYTES)
            if not data or len(data) < OBJECT_BYTES:
                continue
            for key in want:
                name = NAMED.get(key)
                if name and key not in found and data[PANE_NAME:PANE_NAME + len(name)] == name:
                    found[key] = a
            q = struct.unpack_from('<Q', data, CTL_ANIM)[0]
            if 0x10000 < q < 1 << 47:
                head = r.read(q, 0x10)
                key = self.heads.get(head) if head else None
                if key and key in want and key not in found and r.read(q, len(self.keys[key])) == self.keys[key]:
                    found[key] = a
            if depth[a] >= CRAWL_DEPTH:
                continue
            d = depth[a] + 1
            for q in struct.unpack_from(f'<{OBJECT_BYTES // 8}Q', data):
                if 0x10000 < q < 1 << 47 and not q & 7 and q not in depth and q not in skip:
                    depth[q] = d
                    parent[q] = a
                    order.append(q)
        for key, a in found.items():
            chain = []
            try:
                while a != s:
                    up = parent[a]
                    words = struct.unpack(f'<{OBJECT_BYTES // 8}Q', r.read(up, OBJECT_BYTES))
                    chain.append(8 * words.index(a))
                    a = up
                self.paths[key] = chain[::-1]
            except (struct.error, ValueError, TypeError):
                self.paths.pop(key, None)       # (the screen changed under the search: no path from it)
        return found

    # ---- reading it

    def poll(self):
        """None while the screen cannot be read (not found, or unsupported in this build); {'on': False} while the game
        has no loading screen; else {'on': True, 'st': the screen's state byte, and for each animation of ANIMS the frame
        it is at (a float, 30 a second), or None while it has not begun}."""
        if self.status == 'unsupported' or self.status == 'preparing':
            return None
        now = time.perf_counter()
        if self.status == 'looking':
            if now - self.tried < RETRY:
                return None
            self.tried = now
            if not self._manager():
                return None
        s = self._screen()
        if s is None:
            return None
        if not s:
            if self.screen:
                self._closed(now)
            self.screen = 0
            return {'on': False}
        if s != self.screen:
            self.screen, self.ctl = s, {}
            self.rec = {'at': now, 'found': None, 'events': {}}
        need = self._need()
        if need:
            n = len(self.ctl)
            if self.paths and now - self.rec.get('followed', -9) > 0.02:
                # (where an earlier screen's objects were found is tried first: a few reads, not a search)
                self.rec['followed'] = now
                for k in sorted(need & set(self.paths)):
                    a = self._follow(s, k)
                    if a:
                        self.ctl[k] = a
                need = self._need()
            if need and now - self.rec.get('crawled', -9) > CRAWL_EVERY and self.rec.get('crawls', 0) < CRAWLS:
                # (searched again until all are found, a quarter of a second apart and at most eight times: the screen's
                # objects are made as it opens, and one this build's screen has none of is not waited for)
                self.rec['crawled'] = now
                self.rec['crawls'] = self.rec.get('crawls', 0) + 1
                self.ctl.update(self._crawl(s, need))
                need = self._need()
            if len(self.ctl) != n:
                for k in self.ctl:
                    self.absent.pop(k, None)
                self.rec['found'] = sorted(self.ctl)
                self.heads_at = {k: self.proc.read(a + CTL_ANIM, 8) for k, a in self.ctl.items() if k in self.keys}
            if need and 'warp' in self.ctl and self.rec.get('crawls', 0) >= CRAWLS and not self.rec.get('counted'):
                # (only on a screen whose Warp was found, a fast travel's: a loading screen of another kind, a shrine's or
                # a save's, may lack the rest, and must not make the app stop looking for it on fast travels)
                self.rec['counted'] = True
                for k in need:
                    self.absent[k] = self.absent.get(k, 0) + 1
        if self.ctl and not need and (any(self.proc.read(a + CTL_ANIM, 8) != self.heads_at.get(k) for k, a in self.ctl.items() if k in self.keys)
                           or any(self.proc.read(a + PANE_NAME, len(NAMED[k])) != NAMED[k] for k, a in self.ctl.items() if k in NAMED)):
            # (a screen made again at the same place while nobody was reading: its objects are not the ones found)
            self.ctl, self.rec['crawls'] = {}, 0
            return {'on': True, 'st': None}
        if 'warp' not in self.ctl and self.rec.get('crawls', 0) >= CRAWLS:
            # The screen is there and its animations were not found in it: this build's layout is not the one read.
            if not self.rec.get('unmatched'):
                self.rec['unmatched'] = True
                self.unmatched += 1
                self.why = "a loading screen was found, but not its animations (the controllers' layout differs)"
            return None
        out = {'on': True}
        st = self.proc.read(s + SCREEN_STATE, 1)
        out['st'] = st[0] if st else None
        pans = {}
        for key, a in self.ctl.items():
            if key == 'root':
                b = self.proc.read(a + PANE_SIZE, 8)
                v = struct.unpack('<2f', b) if b and len(b) == 8 else None
                if v and 100 <= v[0] <= 20000 and 100 <= v[1] <= 20000:
                    out['lay'] = self.lay = [round(v[0], 1), round(v[1], 1)]
                continue
            if key in PANES:
                b = self.proc.read(a + PANE_AT, 8)
                v = struct.unpack('<2f', b) if b and len(b) == 8 else None
                pans[key] = v if v and all(abs(x) <= PAN_MAX for x in v) else None
                continue
            b = self.proc.read(a + CTL_FRAME, 4)
            if not b or len(b) < 4:
                out[key] = None
                continue
            f = struct.unpack('<f', b[:4])[0]
            # An animation has begun once its frame is above 0 and either began from about nothing or has moved since
            # it was first seen. Not by its state word (it reads 1 from the screen's making on Weeping of the Empire,
            # 2026-11-13: the page took the icon's Warp for begun at once and hid Link with no warp), and not by a
            # frame alone (a frame left at its end by the screen before, 140 on the map change, stays and is not a
            # begun animation).
            first = self.rec.setdefault('first', {}).setdefault(key, f)
            started = 0 < f < 1e5 and (f != first or first < 1.0)
            out[key] = round(f, 3) if started else None
            if started and key not in self.rec['events']:
                self.rec['events'][key] = now - self.rec['at']
            if started and f > 1 and not self.confirmed:
                self.confirmed = time.time()
            self.rec[key] = f
        if len(pans) == len(PANES) and None not in pans.values():
            # (the old map's pane, then the new one's: [[x, y], [x, y]])
            out['pan'] = [[round(v, 3) for v in pans[k]] for k in PANES]
            self.pan_seen = time.time()
        if out['st'] == 2 and 'open' not in self.rec['events']:
            self.rec['events']['open'] = now - self.rec['at']
        return out

    def _closed(self, now):
        rec, self.rec = self.rec, None
        if rec:
            rec['events']['closed'] = now - rec['at']
            self.travels = (self.travels + [rec])[-KEEP_TRAVELS:]

    # ---- telling it

    def report(self):
        """Lines for the problem report: how it was found, what it found, and the last travels' timelines."""
        lines = [f'loading screen clock: {self.status}' + (f' ({self.why})' if self.why else '')]
        if self.slots:
            lines.append(f"  globals the code asks the UI manager through: {', '.join(f'{s:#x}' for s in self.slots)}")
        if self.index is not None:
            lines.append(f'  manager found; the loading screen is entry {self.index} of its table; '
                         f"frames {'seen to rise' if self.confirmed else 'not seen to rise yet'}")
        lines.append("  the map's pan: " + ("its way read from the game's two map panes" if self.pan_seen else
                             "not read (the page takes its way from the move of Link)")
                     + f"; layout size {'%gx%g' % tuple(self.lay) + ' (the root pane)' if self.lay else 'not read (the page uses 1920)'}")
        if self.paths:
            lines.append('  found through (offsets from the screen): ' + '; '.join(
                f"{k} {'>'.join(f'{o:#x}' for o in p)}" for k, p in sorted(self.paths.items())))
        if any(self.absent.values()):
            lines.append('  searched to the end and not found on two screens, so not waited for: '
                         + ', '.join(k for k, n in sorted(self.absent.items()) if n >= ABSENT_TRAVELS))
        for rec in self.travels:
            ev = rec['events']
            parts = [f'{k} +{ev[k]:.2f}' for k in ('open', 'warp', 'change', 'out', 'closed') if k in ev]
            end = [f"{k} at close {rec[k]:.1f}" for k in ('warp', 'change', 'out') if k in rec]
            lines.append(f"  travel: found {','.join(rec['found'] or []) or 'none'}; seconds from the screen's making: "
                         + ', '.join(parts) + ('; ' + ', '.join(end) if end else ''))
        return lines
