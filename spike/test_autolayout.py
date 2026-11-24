"""Checks app/autolayout.py and what livegame.Live does with it, on a made-up game: no game has to run.

The made-up game is a main program (a MOD0 header, a build id note, a few pointers in its data) and a heap with the
objects the search looks for, laid out as the measured builds have them (Link's object with his transform and copies
of his position, the camera's with his position and the camera's after it, the map's name, the dragons' table, the
game data manager), plus the things that fooled the search while it was written on game 1.2.1 (2026-11-12): unit
vectors, a 'transform' of 0s and -1s, and a copy of Link's position that only holds where he stood.

  test_autolayout.py     runs every check; exit code 1 if one fails
"""
import math
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

from testkit import check, done, patched, scratch     # noqa: E402
import appstate  # noqa: E402
import gameassets  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402
import autolayout as al      # noqa: E402

BASE, HEAP = 0x7000000000, 0x100000000
LINK, CAM, A, STALE, DECOY, B, TABLE, MGR, NAMES, ENTRIES = (HEAP + o for o in (
    0x1000, 0x8000, 0xA000, 0xB000, 0xC000, 0xE000, 0x20000, 0x30000, 0x32000, 0x34000))
G = {'link0': 0x2000, 'link': 0x2008, 'cam': 0x2010, 'a': 0x2018, 'stale': 0x2020, 'decoy': 0x2028, 'b': 0x2030,
     'mgr': 0x2038}
MATRIX = 0xB40          # in the object 'link0' points at; 'link' points 0x38 into it (as the game's own pointers do)
BUILD = bytes(range(20))
RAILS = [{'kind': k, 'name': k, 'line': [p]} for k, p in (
    ('Light', (-3500.0, 900.0, 1500.0)), ('Fire', (4400.0, 380.0, -2400.0)), ('Electric', (-830.0, -300.0, 3100.0)),
    ('Ice', (2000.0, 430.0, 880.0)))]


def rail_distance(pos, line):
    return min(math.dist(pos, p) for p in line)


class FakeSave:
    def __init__(self):
        self.raw = {'Int': {0x1000 + i: i for i in range(200)}}


class FakeProc:
    """Memory as two regions; read, u64 and regions as memprobe.Proc has them."""

    def __init__(self):
        self.mem = {BASE: bytearray(0x10000), HEAP: bytearray(0x40000)}

    def _at(self, addr, size):
        for base, buf in self.mem.items():
            if base <= addr and addr + size <= base + len(buf):
                return buf, addr - base
        return None, 0

    def read(self, addr, size):
        buf, o = self._at(addr, size)
        if buf is None:
            # (a read that runs off the end of a region fails as a whole, as ReadProcessMemory does)
            return None
        return bytes(buf[o:o + size])

    def u64(self, addr):
        b = self.read(addr, 8)
        return struct.unpack('<Q', b)[0] if b else None

    def regions(self, lo=0, hi=1 << 47, prot=None):
        for base, buf in self.mem.items():
            if lo <= base < hi:
                yield base, len(buf), 4

    def put(self, addr, data):
        buf, o = self._at(addr, len(data))
        buf[o:o + len(data)] = data

    def f3(self, addr, v):
        self.put(addr, struct.pack('<3f', *v))

    def matrix(self, addr, pos, angle=0.4):
        c, s = math.cos(angle), math.sin(angle)
        self.put(addr, struct.pack('<12f', c, 0, -s, pos[0], 0, 1, 0, pos[1], s, 0, c, pos[2]))


LINK_COPIES = (0x534, 0x8D8, 0x8E8, 0x904, MATRIX + 0x90, MATRIX + 0x9C)


def ride(p, rels, on):
    """Sets the riding words at rels as the games do: the flag, and the pointer (to what Link rides) whose upper
    half the second word is. A heap above 4 GiB, as the ports with the game's own addresses have: the upper half
    alone is then 1, which is what was first taken for a flag."""
    p.put(LINK + MATRIX + rels[0], struct.pack('<I', 1 if on else 0))
    p.put(LINK + MATRIX + rels[1] - 4, struct.pack('<Q', A if on else 0))


def place_camera(p, cam):
    """Puts the camera at cam: its own transform, and the copies of its position the games keep (7 on 1.2.1, 84 on
    1.1.0), one of them right after the copy of Link's position in the camera's object."""
    p.matrix(CAM + 0x128, cam, 1.1)
    for obj, o in ((CAM, 0x288), (CAM, 0x700), (CAM, 0x720), (A, 0x700), (B, 0x700), (STALE, 0x700)):
        p.f3(obj + o, cam)


def place_link(p, pos, stale=False):
    """Puts Link at pos: his transform (twice, as the game has it), its copies in his object and in the others. The
    camera 5 units behind him and 2 up."""
    cam = (pos[0] + 2.0, pos[1] + 2.0, pos[2] - 5.0)
    p.matrix(LINK + MATRIX, pos)
    p.matrix(LINK + MATRIX + 0x60, pos)
    for o in LINK_COPIES:
        p.f3(LINK + o, pos)
    p.f3(CAM + 0x27C, pos)
    place_camera(p, cam)
    p.f3(A + 0x58, pos)
    p.f3(B + 0x42C, pos)
    if stale:
        p.f3(STALE + 0x40, pos)


def game(words='1.4.3', link=(1061.95, 151.44, -1278.87), unused=None):
    p = FakeProc()
    # The main program: MOD0 at + 8 (as the recomp's 1.2.1 has it), the read-only tables from 0x1000, bss to 0x8000.
    p.put(BASE + 4, struct.pack('<I', 8))
    p.put(BASE + 8, b'MOD0' + struct.pack('<6i', 0x1800, 0x3000, 0x8000 - 8, 0x1000 - 8, 0x1400, 0))
    p.put(BASE + 0x1F00, al.NOTE + BUILD)
    for name, target in (('link0', LINK), ('link', LINK + 0x38), ('cam', CAM), ('a', A), ('stale', STALE),
                         ('decoy', DECOY), ('b', B), ('mgr', MGR)):
        p.put(BASE + G[name], struct.pack('<Q', target))
    p.put(BASE + 0x2040, struct.pack('<Q', 0x123456780))        # a word that looks like a pointer and leads nowhere
    if link:
        place_link(p, link, stale=True)
    # What fooled the search: directions, and a 'transform' of whole numbers with hundreds of triples near it.
    for i in range(40):
        p.f3(DECOY + 0x100 + 12 * i, (1.0, 0.0, 0.0))
        p.f3(DECOY + 0x400 + 12 * i, (0.0, -1.0, 5.0))
    p.put(DECOY + 0x800, struct.pack('<12f', 0, -1, 0, 0, -1, 0, 0, -1, 0, 0, -1, 5))
    # The riding and fast-travel words: 0 where this version has them, something else where the other one does.
    here, other = (al.RIDING_REL[0], al.RIDING_REL[1]) if words == '1.4.3' else (al.RIDING_REL[1], al.RIDING_REL[0])
    for rel in other:
        p.put(LINK + MATRIX + rel, struct.pack('<I', 73413384))
    warp, other = (al.WARP_REL[0], al.WARP_REL[1]) if words == '1.4.3' else (al.WARP_REL[1], al.WARP_REL[0])
    p.put(LINK + MATRIX + other, struct.pack('<I', 3))
    for rel in here + (warp,):
        p.put(LINK + MATRIX + rel, struct.pack('<I', 0))
    if unused == 'zero':
        # As the real games have it: the other version's riding places hold 0 like any unused word (on 1.0.0 its
        # fast-travel place too; on the later versions that one holds a 3).
        for rel in (al.RIDING_REL[1] if words == '1.4.3' else al.RIDING_REL[0] + (al.WARP_REL[0],)):
            p.put(LINK + MATRIX + rel, struct.pack('<I', 0))
    # The map's name, and the dragons behind the pointer 0x10 into the camera's object and the map's.
    p.put(B + 0x364, b'MainField\0')
    p.put(B + 0x3B4, b'MinusField\0')
    for obj in (CAM, B):
        p.put(obj + 0x10, struct.pack('<Q', TABLE))
    for i, r in enumerate(RAILS):
        at = TABLE + 0x5CC - 0x24 + i * 0x68
        p.put(at, struct.pack('<13f', 1, 0, 0, 0, 1, 0, 0, 0, 1, *r['line'][0], 5.0))
    # The game data manager: the Int descriptor (count, entries, names) 0xD0 in, its table of (name, index) pairs.
    p.put(MGR + 0xD0, struct.pack('<IIQQ', 200, 0, ENTRIES, NAMES))
    for i in range(200):
        p.put(NAMES + 16 * i, struct.pack('<II', 0x1000 + i, i))
    return p


def shrine_name(p, name):
    """The game's own places for the shrine's name: twelve of them, three in each of four objects."""
    for obj in (A, STALE, DECOY, B):
        for o in (0x1200, 0x1240, 0x1280):
            p.put(obj + o, name.encode() + b'\0')


def ended(lv):
    """Waits for a search the app started by itself (a thread: livegame.Live._auto_tick) to end."""
    for _ in range(1000):
        if not lv.auto['busy']:
            return
        time.sleep(0.01)


def at(p, where):
    """The address a (global, offset) of a layout leads to."""
    return p.u64(BASE + where[0]) + where[1]


def test_discover():
    p = game()
    lay = al.discover(p, BASE, FakeSave(), RAILS, rail_distance)
    prof = lay['profile']
    check('build id found by its note', al.build_id(p, BASE) == BUILD.hex(), al.build_id(p, BASE))
    check('everything found', set(lay['found']) == {'data', 'pos', 'camera', 'riding', 'warp', 'map', 'dragons'}, lay['found'])
    check("Link's position is his transform's, not a decoy's", max(abs(a - b) for a, b in zip(lay['pos'], (1061.95, 151.44, -1278.87))) < 0.01, lay['pos'])
    check('his transform is the first of the two', at(p, prof['POS_MATRIX'][0]) == LINK + MATRIX, prof['POS_MATRIX'])
    check('reached through the nearest pointer', tuple(prof['POS_MATRIX'][0]) == (G['link'], MATRIX - 0x38), prof['POS_MATRIX'])
    chains = {p.u64(BASE + g) + o[0] for g, o in prof['CHAINS']}
    check('the copies are in other objects', chains == {CAM + 0x27C, A + 0x58, B + 0x42C, STALE + 0x40}, [hex(c) for c in chains])
    check('the camera follows a copy', at(p, prof['CAMERA']) == CAM + 0x288, prof['CAMERA'])
    # A search made as he walks: the camera's object holds his position a few frames behind his transform.
    walking = game()
    walking.f3(CAM + 0x27C, (1061.95 + 2.0, 151.44, -1278.87 + 1.0))
    lag = al.discover(walking, BASE, FakeSave(), RAILS, rail_distance)
    check('the camera is found while his copy in its object lags', lag['profile']['CAMERA'] is not None and at(walking, lag['profile']['CAMERA']) == CAM + 0x288,
          lag['profile']['CAMERA'])
    check('the riding words', [at(p, (prof['RIDING'][0], r)) for r in prof['RIDING'][1]] == [LINK + MATRIX + r for r in al.RIDING_REL[0]], prof['RIDING'])
    check('the fast-travel word', at(p, prof['WARP']) == LINK + MATRIX + al.WARP_REL[0], prof['WARP'])
    check("the map's name", at(p, prof['FIELD']) == B + 0x364, prof['FIELD'])
    check('the dragons', sorted((g, tuple(c)) for g, c in prof['DRAGONS']) == sorted([(G['cam'], (0x10, 0x5CC)), (G['b'], (0x10, 0x5CC))]), prof['DRAGONS'])
    check('the manager', prof['GAMEDATA_MGR'] == G['mgr'], prof['GAMEDATA_MGR'])
    check('nothing may be written', prof['marks'] is False and prof['autobuild'] is False and prof['ANCHOR'] is True)
    check('no 1.4.3 chains left in', prof['TRACKED'] is None and prof['HORSE'] is None and prof['HORSE_OUT'] is None and prof['HORSE_CALC'] is None)

    old = al.discover(game(words='1.0.0'), BASE, FakeSave(), RAILS, rail_distance)['profile']
    check("the other version's riding words", tuple(r - (MATRIX - 0x38) for r in old['RIDING'][1]) == al.RIDING_REL[1], old['RIDING'])
    check("the other version's fast-travel word", old['WARP'][1] - (MATRIX - 0x38) == al.WARP_REL[1], old['WARP'])

    for words in ('1.0.0', '1.4.3'):
        real = al.discover(game(words=words, unused='zero'), BASE, FakeSave(), RAILS, rail_distance)['profile']
        i = 1 if words == '1.0.0' else 0
        check(f"{words}'s own words where the other version's places hold 0",
              tuple(r - (MATRIX - 0x38) for r in real['RIDING'][1]) == al.RIDING_REL[i] and real['WARP'][1] - (MATRIX - 0x38) == al.WARP_REL[i],
              (real['RIDING'], real['WARP']))

    # The later versions with 1.0.0's fast-travel place holding what it holds there: a 3 above something, which as
    # a pointer may lead to memory the game has. Only "is it null" tells the sets apart.
    p = game(words='1.4.3', unused='zero')
    p.put(LINK + MATRIX + al.WARP_REL[1] - 4, struct.pack('<Q', A))
    real = al.discover(p, BASE, FakeSave(), RAILS, rail_distance)['profile']
    check("the later versions' words where 1.0.0's fast-travel place holds an address",
          tuple(r - (MATRIX - 0x38) for r in real['RIDING'][1]) == al.RIDING_REL[0] and real['WARP'][1] - (MATRIX - 0x38) == al.WARP_REL[0],
          (real['RIDING'], real['WARP']))
    # Link riding when the search runs: no set is off, so none is taken; the search after he gets off takes them.
    p = game(words='1.4.3', unused='zero')
    ride(p, al.RIDING_REL[0], True)
    mid = al.discover(p, BASE, FakeSave(), RAILS, rail_distance)
    ride(p, al.RIDING_REL[0], False)
    after = al.merged(mid, al.discover(p, BASE, FakeSave(), RAILS, rail_distance))
    check('no words taken while Link rides, and found by the next search',
          mid['profile']['RIDING'] is None and mid['profile']['WARP'] is None and 'riding' not in mid['found']
          and after['profile']['RIDING'] is not None and after['profile']['WARP'] is not None and 'riding' in after['found'],
          (mid['profile']['RIDING'], after['profile']['RIDING']))

    none = al.discover(game(link=None), BASE, FakeSave(), RAILS, rail_distance)
    check('no Link at the title screen, the rest still found', none['pos'] is None and 'pos' not in none['found'] and 'data' in none['found'], none['found'])
    check('and nothing read for him', none['profile']['CHAINS'] == [] and none['profile']['POS_MATRIX'] == [] and none['profile']['RIDING'] is None)

    spawn = al.discover(game(link=(-50.0, -4.5, -21.0)), BASE, FakeSave(), RAILS, rail_distance)
    check('Link where a shrine sets him down (two whole coordinates)', spawn['pos'] == (-50.0, -4.5, -21.0), spawn['pos'])

    # A title screen: no map name yet, and what the most places hold is something of the title's scene. Link is not
    # looked for there (game 1.1.0, 2026-11-13: such a thing was taken for him and kept).
    title = game()
    title.put(B + 0x364, bytes(10))
    title.put(B + 0x3B4, bytes(11))
    lay = al.discover(title, BASE, FakeSave(), RAILS, rail_distance)
    check('no map name (a title screen): Link is not looked for', lay['pos'] is None and 'pos' not in lay['found']
          and lay['profile']['POS_MATRIX'] == [] and lay['profile']['WARP'] is None and 'data' in lay['found'], lay['found'])
    lay = al.discover(title, BASE, FakeSave(), RAILS, rail_distance, need_world=False)
    check('unless asked to (a version whose map name cannot be found)', lay['pos'] is not None and 'pos' in lay['found'], lay['found'])
    # A save being loaded: the map's name is there, Link is not yet, and the camera's own transform is what the most
    # places hold (game 1.1.0, 2026-11-13: taken for Link for the two seconds it lasts). Nothing is taken.
    loading = game(link=None)
    place_camera(loading, (3.02, 5.08, 0.38))
    lay = al.discover(loading, BASE, FakeSave(), RAILS, rail_distance)
    check('the camera alone (a save loading) is not taken for Link', lay['pos'] is None and 'map' in lay['found'], (lay['pos'], lay['found']))
    lay = al.discover(loading, BASE, FakeSave(), RAILS, rail_distance, need_world=False)
    check('(with the name alone enough it is taken: what went wrong)', lay['pos'] is not None and abs(lay['pos'][0] - 3.02) < 0.01, lay['pos'])
    # The title screen: no name and the camera alone. Nothing is taken there however the search is asked.
    for o in (0x364, 0x3B4):
        loading.put(B + o, bytes(11))
    lay = al.discover(loading, BASE, FakeSave(), RAILS, rail_distance, need_world=False)
    check('no name and the camera alone (the title screen): never taken, also with one of the two enough', lay['pos'] is None, lay['pos'])
    # Link walking: his transform's first copy is a frame behind the second and the copies. The first is still the
    # one taken, so the words are counted from the same place as when he stands.
    still = al.discover(game(), BASE, FakeSave(), RAILS, rail_distance)['profile']
    walking = game()
    walking.matrix(LINK + MATRIX, (1061.75, 151.44, -1278.67))
    walk = al.discover(walking, BASE, FakeSave(), RAILS, rail_distance)['profile']
    check("walking: his transform's first copy, the words and the camera as when he stands", walk['POS_MATRIX'] == still['POS_MATRIX']
          and walk['WARP'] == still['WARP'] and walk['RIDING'] == still['RIDING'] and walk['CAMERA'] == still['CAMERA'],
          (walk['POS_MATRIX'], still['POS_MATRIX'], walk['WARP'], walk['CAMERA'], still['CAMERA']))

    no_header = FakeProc()
    check('a program with no MOD0 header gives no layout', al.discover(no_header, BASE) is None)


def test_live():
    import server
    import appstate  # noqa: E402
    import livedata  # noqa: E402
    import livegame  # noqa: E402
    import mapmarks  # noqa: E402
    import save as S  # noqa: E402
    # Its layouts file in a folder of its own, removed after (it was left in %TEMP% on every run: audit T-4), and the
    # server's functions put back.
    with scratch() as tmp, \
            patched(appstate, LAYOUTS_FILE=os.path.join(tmp, 'layouts.json')), \
            patched(gameassets, dragon_rails=lambda: RAILS, rail_distance=rail_distance), \
            patched(server.t, save_files=lambda root: ['save']), patched(S.Save, load=staticmethod(lambda path: FakeSave())):
        _test_live(server)
    check('the server is put back', appstate.LAYOUTS_FILE != os.path.join(tmp, 'layouts.json') and not os.path.exists(tmp))


def _test_live(server):

    def live(p):
        lv = livegame.Live()
        lv.proc, lv.base, lv.pid = p, BASE, 1
        lv._alive = lambda: True
        lv._auto_start(p, BASE)
        return lv

    p = game()
    lv = live(p)
    check('nothing is read before a search', lv.found == 'auto' and lv.auto['state'] == 'looking' and lv.position() is None and lv.warping() is None
          and lv.riding() is None and lv.map_name() is None and lv.dragons(RAILS) == [])
    lv._auto_search(p, BASE)
    pos = lv.position()
    check('Link is found', lv.auto['state'] == 'found' and pos and abs(pos[0] - 1061.95) < 0.01, (lv.auto['state'], pos))
    check('the map, the words and the dragons read', lv.map_name() == 'MainField' and lv.warping() is False and lv.riding() is False
          and len(lv.dragons(RAILS)) == 4, (lv.map_name(), lv.warping(), lv.riding(), len(lv.dragons(RAILS))))
    check('not kept before Link has moved', not os.path.exists(appstate.LAYOUTS_FILE))
    with patched(livegame, LIVE=lv):
        check('writing is refused on such a layout', not mapmarks.write_proof('marks')[0] and not mapmarks.write_proof('autobuild')[0])

    # The transform alone moving is not Link moving: no copy says the same.
    p.matrix(LINK + MATRIX, (1080.0, 151.0, -1270.0))
    check('no position while no copy agrees with the transform', lv.position() is None)
    # Moved by the game (a save loading from the title screen, a fast travel): that is not Link walking.
    place_link(p, (1561.95, 151.44, -1278.87))
    pos = lv.position()
    check('a jump does not confirm the layout', lv.auto['state'] == 'found' and not lv.auto['busy']
          and pos and abs(pos[0] - 1561.95) < 0.01, (lv.auto['state'], lv.auto['busy'], pos))
    check('still not kept', not os.path.exists(appstate.LAYOUTS_FILE))
    # Link walks 20 units: his copies go with him, the one that only held where he stood at first stays.
    place_link(p, (1575.5, 151.25, -1265.0))
    pos = lv.position()
    chains = {p.u64(BASE + g) + o[0] for g, o in lv.prof['CHAINS']}
    check('confirmed once he has walked', lv.auto['state'] == 'confirmed' and pos and abs(pos[0] - 1575.5) < 0.01, (lv.auto['state'], pos))
    check('the copy that stayed behind is dropped', STALE + 0x40 not in chains and len(chains) == 3, [hex(c) for c in chains])
    check('and the layout is kept for the build', al.load(appstate.LAYOUTS_FILE, BUILD.hex()) is not None)

    # A layout that stops reading before it is confirmed (read from a scene that did not last) is looked for again.
    g2 = game()
    lost = live(g2)
    os.remove(appstate.LAYOUTS_FILE)
    lost = live(g2)
    lost._auto_search(g2, BASE)
    first = lost._auto_matrix_at(lost.auto['layout'])
    g2.put(BASE + G['link'], struct.pack('<Q', LINK + 0x70))
    check('a layout whose transform is elsewhere now reads nothing', lost.auto['state'] == 'found' and lost.position() is None)
    ended(lost)
    lost.auto.update(since=time.time() - 100, seen=time.time() - 100, tried=time.time() - 100)
    lost.position()
    ended(lost)
    check('and is replaced by a new search after a while', lost.auto['state'] == 'found' and lost.position() is not None
          and lost._auto_matrix_at(lost.auto['layout']) == first, (lost.auto['state'], lost.position()))
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), {k: v for k, v in lv.auto['layout'].items() if k not in ('base', 'matrix_at', 'pos')})

    # A fast travel: the copy beside the map's name has where he is going seconds before he is moved there, and the
    # position follows it (as the vote does on 1.4.3), for as long as a loading screen may last.
    check('the copy beside the map name is found', lv.prof['AHEAD'] == (G['b'], 0x42C), lv.prof['AHEAD'])
    here = lv.position()
    p.f3(B + 0x42C, (-2530.5, 283.25, -1170.5))
    pos = lv.position()
    check('a travel under way: the position is where he is going', pos and abs(pos[0] + 2530.5) < 0.01 and lv.auto['state'] == 'confirmed', pos)
    lv.ahead_since -= livegame.Live.AHEAD_FOR + 1
    check('but not for longer than a loading screen', lv.position() == here, lv.position())
    place_link(p, (1575.5, 151.25, -1265.0))
    check('and from when they agree again it counts anew', lv.position() == here and lv.ahead_since is None)

    # The words not told by the search (it fell into a travel): asked for again, and found once he is at rest.
    w = game()
    w.put(LINK + MATRIX + al.WARP_REL[0] - 4, struct.pack('<Q', A))
    os.remove(appstate.LAYOUTS_FILE)
    wl = live(w)
    wl._auto_search(w, BASE)
    check('a search during a travel finds Link without the words', wl.auto['state'] == 'found' and wl.prof['WARP'] is None
          and wl.prof['RIDING'] is None and 'warp' not in wl.auto['layout']['found'], wl.auto['layout']['found'])
    wl.position()
    ended(wl)
    check('still none while it lasts', wl.prof['WARP'] is None and wl.warping() is None)
    w.put(LINK + MATRIX + al.WARP_REL[0] - 4, struct.pack('<Q', 0))
    wl.auto['words'] = 0.0
    wl.position()
    ended(wl)
    check('found the moment he is at rest, without a search', wl.prof['WARP'] == lv.prof['WARP'] and wl.prof['RIDING'] is not None
          and wl.warping() is False and wl.riding() is False and {'riding', 'warp'} <= set(wl.auto['layout']['found']),
          (wl.prof['WARP'], wl.auto['layout']['found']))
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), {k: v for k, v in lv.auto['layout'].items() if k not in ('base', 'matrix_at', 'pos')})

    # Riding: the words set; then the other known words taken when these never told a ride.
    ride(p, al.RIDING_REL[0], True)
    check('riding reads', lv.riding() is True)
    p.put(LINK + MATRIX + al.WARP_REL[0] - 4, struct.pack('<Q', A))
    check('fast travel reads (a pointer set)', lv.warping() is True)
    p.put(LINK + MATRIX + al.WARP_REL[0] - 4, struct.pack('<Q', 0))
    # A port with 32-bit pointers (SkyboundTOTK) leaves the upper half 0: the pointer is still set.
    p.put(LINK + MATRIX + al.RIDING_REL[0][1] - 4, struct.pack('<Q', 0x2683B340))
    check('riding reads where the upper half of the pointer is 0', lv.riding() is True)
    ride(p, al.RIDING_REL[0], False)
    check('and not riding once both are cleared', lv.riding() is False and lv.warping() is False)
    ride(p, al.RIDING_REL[1], True)
    took = lv.auto_other('RIDING')
    check('the other riding words are taken once', took and lv.riding() is True and not lv.auto_other('RIDING'), (took, lv.riding()))

    # A shrine: the map's name loses its first letter, the shrine's name is in three objects; found by the next search.
    p.put(B + 0x364, b'\0')
    for obj, o in ((A, 0x14C), (STALE, 0x35C), (DECOY, 0x36C)):
        p.put(obj + o, b'Dungeon031\0')
    check('in a shrine with no place for its name yet: no map', lv.map_name() is None)
    lv._auto_search(p, BASE)
    check('three copies of a name are not where the game keeps it (two or three are what is written as he goes in)',
          lv.map_name() is None and not lv.prof['SHRINE'], (lv.map_name(), lv.prof['SHRINE']))
    shrine_name(p, 'Dungeon031')
    lv._auto_search(p, BASE)
    check("the shrine's name is found while he is in it", lv.map_name() == 'Dungeon031', (lv.map_name(), lv.prof['SHRINE']))
    # Places that never update (two copies of the last shrine's name) must not outvote the game's: the layout's are
    # replaced by what the most places hold, while he is in a shrine, and left alone outside one.
    lv.prof = dict(lv.prof, SHRINE=[(G['a'], 0x14C), (G['stale'], 0x35C)])
    lv.auto['layout'] = dict(lv.auto['layout'], profile=lv.prof)
    shrine_name(p, 'Dungeon084')
    for obj, o in ((A, 0x14C), (STALE, 0x35C)):
        p.put(obj + o, b'Dungeon031\0')
    check('two stale places still say the old shrine', lv.map_name() == 'Dungeon031', lv.map_name())
    p.put(B + 0x364, b'MainField\0')
    lv._auto_search(p, BASE)
    check('outside a shrine nothing is judged', lv.prof['SHRINE'] == [(G['a'], 0x14C), (G['stale'], 0x35C)], lv.prof['SHRINE'])
    p.put(B + 0x364, b'\0')
    lv._auto_search(p, BASE)
    check('in one, the places the most hold replace them', lv.map_name() == 'Dungeon084' and len(lv.prof['SHRINE']) >= 4, (lv.map_name(), lv.prof['SHRINE']))
    # Once a visit, a few seconds in, the app searches by itself.
    lv.auto.update(tried=0.0, shrine_since=time.time() - lv.AUTO_SHRINE_WAIT - 1, shrine_checked=False)
    lv.position()
    check('a visit to a shrine is checked once, a few seconds in', lv.auto['shrine_checked'])
    ended(lv)
    lv.auto['tried'] = time.time() + 1e6

    # The game is run again: the kept layout is used at once, and holds against a fresh search.
    again = live(p)
    check('the kept layout is used at once', again.auto['state'] == 'kept' and again.position() is not None, again.auto['state'])
    again._auto_search(p, BASE)
    check('and checked against a fresh search', again.auto['checked'] and again.auto['state'] == 'kept')
    # A layout kept by an earlier version of the search whose camera place holds Link's own position and that has no
    # copy beside the map's name (game 1.1.0, 2026-11-13: no camera cone): the search's camera replaces it, the
    # copy is used only after Link has walked with it, and the file is rewritten.
    for other in (lv, again):       # (their own searches end before the file is written to: they write it too)
        ended(other)
        other.auto['tried'] = time.time() + 1e6
    good = {k: v for k, v in lv.auto['layout'].items() if k not in ('base', 'matrix_at', 'pos')}
    cg, co = good['profile']['CHAINS'][0][0], good['profile']['CHAINS'][0][1][0]
    old = dict(good, profile=dict(good['profile'], CAMERA=(cg, co), AHEAD=None))
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), old)
    place_link(p, (1575.5, 151.25, -1265.0))
    sk = live(p)
    sk.auto['tried'] = time.time()          # (no search of its own while this is looked at)
    check('a kept layout with a camera that reads Link: no camera', sk.auto['state'] == 'kept' and sk.camera(sk.position()) is None,
          (sk.auto['state'], sk.position(), sk.prof['CAMERA'], sk.camera(sk.position())))
    sk._auto_search(p, BASE)
    sk.auto['tried'] = time.time()
    check("the search's camera replaces it", sk.prof['CAMERA'] == good['profile']['CAMERA'] and sk.camera(sk.position()) is not None, sk.prof['CAMERA'])
    check('the new copy beside the map name waits to be proved', sk.auto['ahead_new'] and sk.prof['AHEAD'] == (G['b'], 0x42C))
    check('and is not kept before', not al.load(appstate.LAYOUTS_FILE, BUILD.hex())['profile']['AHEAD'])
    p.f3(B + 0x42C, (-2530.5, 283.25, -1170.5))
    check('and is not used before', abs(sk.position()[0] - 1575.5) < 0.01)
    place_link(p, (1575.5, 151.25, -1265.0))
    place_link(p, (1590.5, 151.25, -1255.0))
    sk.position()
    check('proved once he has walked with it, and kept', not sk.auto['ahead_new'] and sk.prof['AHEAD'] == (G['b'], 0x42C)
          and al.load(appstate.LAYOUTS_FILE, BUILD.hex())['profile']['AHEAD'] is not None,
          (sk.auto['ahead_new'], sk.prof['AHEAD'], sk.auto['state'], sk.position(), sk.auto['p0'], sk.auto['last']))
    # One that stayed behind is dropped.
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), dict(good, profile=dict(good['profile'], AHEAD=None)))
    place_link(p, (1590.5, 151.25, -1255.0))
    sl = live(p)
    sl.auto['tried'] = time.time()
    sl._auto_search(p, BASE)
    sl.auto['tried'] = time.time()
    sl.position()
    place_link(p, (1600.5, 151.25, -1250.0))
    p.f3(B + 0x42C, (1590.5, 151.25, -1255.0))
    sl.position()
    check('a copy that stayed behind is dropped', not sl.auto['ahead_new'] and sl.prof['AHEAD'] is None, sl.prof['AHEAD'])
    # A merge that brings the copy back (something else was new) is not used before it is proved either.
    sl._auto_apply(dict(good, profile=dict(good['profile'])), 'confirmed')
    check('a copy brought back by a later layout waits to be proved', sl.auto['ahead_new'] and sl.prof['AHEAD'] == (G['b'], 0x42C))
    # No camera found by the search and the kept one reads Link: dropped, and asked for again.
    sd = live(p)
    sd.auto['tried'] = time.time()
    seen = dict(good, profile=dict(good['profile'], CAMERA=None, AHEAD=None), pos=(1600.5, 151.25, -1250.0),
                found=[f for f in good['found'] if f != 'camera'])
    kept_bad = dict(good, profile=dict(good['profile'], CAMERA=(cg, co)))
    got = sd._auto_kept_with(kept_bad, seen)
    check('a kept camera that reads Link is dropped when none is found', got['profile']['CAMERA'] is None and 'camera' not in got['found'], got['profile']['CAMERA'])
    got = sd._auto_kept_with(good, seen)
    check('a kept camera that is one is not', got['profile']['CAMERA'] == good['profile']['CAMERA'] and 'camera' in got['found'])
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), good)
    # Another run where the game's objects sit elsewhere: the kept layout does not hold, the fresh one replaces it.
    q = game()
    q.put(BASE + G['link'], struct.pack('<Q', LINK + 0x70))
    moved = live(q)
    moved._auto_search(q, BASE)
    check('a kept layout that no longer holds is replaced', moved.auto['state'] == 'found' and moved.position() is not None, moved.auto['state'])

    # A version whose map name the search does not find: Link is looked for all the same after six searches, but
    # only with a save loaded by the game's own data (the title screen has no hearts).
    g3 = game()
    g3.put(B + 0x364, bytes(10))
    g3.put(B + 0x3B4, bytes(11))
    os.remove(appstate.LAYOUTS_FILE)
    nomap = live(g3)
    for _ in range(8):
        nomap._auto_search(g3, BASE)
    check('no map name and no save loaded: still looking after many searches', nomap.auto['state'] == 'looking' and nomap.position() is None)
    ended(nomap)                # (position() started a search of its own)
    livedata._VALS['v'] = {'hearts': 3.0, 'playtime': 100}
    for _ in range(livegame.Live.AUTO_NO_MAP):
        nomap._auto_search(g3, BASE)
    check('a save loaded: not at once either', nomap.auto['state'] == 'looking')
    nomap._auto_search(g3, BASE)
    livedata._VALS['v'] = None
    check('but after six searches with a save loaded his camera beside him is enough', nomap.auto['state'] == 'found' and nomap.position() is not None,
          nomap.auto['state'])
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), {k: v for k, v in lv.auto['layout'].items() if k not in ('base', 'matrix_at', 'pos')})

    # A file that is not a layout list, and one from another version of the search, are not used.
    with open(appstate.LAYOUTS_FILE, 'w') as f:
        f.write('not json')
    check('a broken layouts file is ignored', al.load(appstate.LAYOUTS_FILE, BUILD.hex()) is None and live(game()).auto['state'] == 'looking')
    al.keep(appstate.LAYOUTS_FILE, BUILD.hex(), dict(lv.auto['layout'], version=al.VERSION + 1))
    check('a layout of another version of the search is not used', al.load(appstate.LAYOUTS_FILE, BUILD.hex()) is None)


if __name__ == '__main__':
    test_discover()
    test_live()
    done()
