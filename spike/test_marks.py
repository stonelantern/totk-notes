"""Checks the stamps, pins and Autobuild history read and written by their fields' names (gamedata.field_places,
livestamps.NamedMarks, autobuild.NamedLive, mapmarks.write_proof), on a made-up game: no game has to run.

The made-up game is a game data manager as game 1.2.1 has it (2026-11-12): one (count, entries, names) descriptor per
type, entries that begin with a vtable and hold (count, pointer) pairs to an array and its second copy (a
BinaryArray's entry four: per copy the records' (capacity, pointer) list and their sizes), and the arrays themselves.

  test_marks.py          runs every check; exit code 1 if one fails
"""
import contextlib
import os
import struct
import sys
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import numpy as np          # noqa: E402
import autobuild            # noqa: E402
import gamedata             # noqa: E402
import livestamps as ls     # noqa: E402
from testkit import check, done, patched     # noqa: E402
import appstate  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402
import savefields  # noqa: E402
from test_autolayout import FakeProc, BASE, HEAP     # noqa: E402

MGR, TABLES, ENTRIES, DATA = HEAP + 0x1000, HEAP + 0x3000, HEAP + 0x6000, HEAP + 0x10000
MGR_AT = 0x2038                         # the pointer to the manager, in the main program
LAYER, SYMBOL, POS, PIN, PIN_POS = 3523368596, 349697220, 4065313511, 459450946, 1603528463
LAYERS, SYMBOLS, PINS = [11, 12, 13], [20, 21, 22, 23], [30, 31, 32, 33]      # the enums' values, Invalid first
FIELDS = {'layer': LAYER, 'symbol': SYMBOL, 'pos': POS, 'pin': PIN, 'pin_pos': PIN_POS}
REC = autobuild.RECORD


class FakeSave:
    """A save as far as these read it: raw (the fields' names by type) and get."""

    def __init__(self):
        self.vals = {('EnumArray', LAYER): [12] * 300, ('EnumArray', SYMBOL): [20] * 300, ('Vector2Array', POS): [(0.0, 0.0)] * 300,
                     ('EnumArray', PIN): [30] * 6, ('Vector3Array', PIN_POS): [(0.0, 0.0, 0.0)] * 6,
                     ('IntArray', autobuild.ORDER): list(range(30)), ('BoolArray', autobuild.FAVOURITE): [False] * 30}
        for i, (x, z) in enumerate(((100.5, -200.25), (-3000.0, 1500.5))):
            self.vals[('EnumArray', SYMBOL)][i] = 22
            self.vals[('EnumArray', LAYER)][i] = 11
            self.vals[('Vector2Array', POS)][i] = (x, z)
        # 29 builds and an empty slot, which the menu has last; one build a favourite.
        self.vals[('BoolArray', autobuild.FAVOURITE)][5] = True
        self.history = [autobuild.MAGIC + bytes([k]) * (REC - 8) for k in range(29)] + [b'']
        # Other fields of each type, as a save has them (their names are what tells a type's descriptor).
        self.raw = {'EnumArray': {LAYER: 0, SYMBOL: 0, PIN: 0, 0x501: 0, 0x502: 0}, 'Vector2Array': {POS: 0},
                    'Vector3Array': {PIN_POS: 0, 0x601: 0, 0x602: 0}, 'IntArray': {autobuild.ORDER: 0, 0x701: 0, 0x702: 0},
                    'BoolArray': {autobuild.FAVOURITE: 0, 0x801: 0, 0x802: 0}, 'BinaryArray': {autobuild.HISTORY: 0, 0x901: 0, 0x902: 0},
                    'Int': {0x1000 + i: i for i in range(200)}}

    def get(self, typ, h):
        return self.vals.get((typ, h))


def game(sv):
    """The made-up game with the save's stamps, pins and history in its memory; returns (proc, {field: (a, b)})."""
    p = FakeProc()
    p.mem[HEAP] = bytearray(0x400000)
    p.put(BASE + MGR_AT, struct.pack('<Q', MGR))
    cursor = {'entry': ENTRIES, 'data': DATA, 'table': TABLES, 'desc': 0x10}
    where = {}

    def alloc(data):
        a = cursor['data']
        p.put(a, data)
        cursor['data'] += (len(data) + 15) // 16 * 16 + 16
        return a

    def descriptor(typ, stride, fields):
        """fields: {name: [(count, bytes of one copy)] pairs to put in the entry from pair_at on}."""
        names = list(sv.raw[typ])
        entries, table = cursor['entry'], cursor['table']
        for i, h in enumerate(names):
            p.put(table + 16 * i, struct.pack('<II', h, i))
            e = entries + stride * i
            p.put(e, struct.pack('<QQQ', BASE + 0x100, 0x10, 1))          # the vtable, and what follows it
            pairs, at = fields.get(h, ([], 0x20))
            for k, (n, a) in enumerate(pairs):
                p.put(e + at + 16 * k, struct.pack('<IIQ', n, 0, a))
        p.put(MGR + cursor['desc'], struct.pack('<IIQQ', len(names), 0, entries, table))
        cursor['entry'] += stride * len(names) + 0x40
        cursor['table'] += 16 * len(names) + 0x40
        cursor['desc'] += 0x60

    def two(name, data, n):
        a, b = alloc(data), alloc(data)
        where[name] = (a, b)
        return [(n, a), (n, b)]

    arr = lambda typ, h, fmt: np.array(sv.get(typ, h), fmt).tobytes()
    descriptor('EnumArray', 0x50, {LAYER: (two('layer', arr('EnumArray', LAYER, '<u4'), 300), 0x20),
                                   SYMBOL: (two('symbol', arr('EnumArray', SYMBOL, '<u4'), 300), 0x20),
                                   PIN: (two('pin', arr('EnumArray', PIN, '<u4'), 6), 0x20)})
    descriptor('Vector2Array', 0x48, {POS: (two('pos', arr('Vector2Array', POS, '<f4'), 300), 0x28)})
    descriptor('Vector3Array', 0x48, {PIN_POS: (two('pin_pos', arr('Vector3Array', PIN_POS, '<f4'), 6), 0x28)})
    descriptor('IntArray', 0x40, {autobuild.ORDER: (two('order', arr('IntArray', autobuild.ORDER, '<i4'), 30), 0x20)})
    fav = struct.pack('<Q', sum(1 << i for i, v in enumerate(sv.get('BoolArray', autobuild.FAVOURITE)) if v))
    descriptor('BoolArray', 0x40, {autobuild.FAVOURITE: (two('favourite', fav, 30), 0x20)})
    # The history: each slot's two copies side by side, a (capacity, pointer) list per copy, then the sizes.
    recs = []
    for k in range(30):
        r = sv.history[k].ljust(REC, b'\0')
        recs.append((alloc(r), alloc(r)))
    sizes = struct.pack('<30I', *(len(r) for r in sv.history))
    lists = [alloc(b''.join(struct.pack('<QQ', REC, r[c]) for r in recs)) for c in (0, 1)]
    size_at = [alloc(sizes), alloc(sizes)]
    where['records'], where['sizes'] = recs, tuple(size_at)
    descriptor('BinaryArray', 0x60, {autobuild.HISTORY: ([(30, lists[0]), (30, size_at[0]), (30, lists[1]), (30, size_at[1])], 0x20)})
    return p, where


def test_places():
    sv = FakeSave()
    p, where = game(sv)
    gd = gamedata.GameData(p, MGR, sv)
    for what, (typ, n) in {'layer': ('EnumArray', 300), 'symbol': ('EnumArray', 300), 'pos': ('Vector2Array', 300),
                           'pin': ('EnumArray', 6), 'pin_pos': ('Vector3Array', 6)}.items():
        check(f'{what}: both copies found by name', tuple(gd.field_places(typ, FIELDS[what], n)) == where[what], gd.field_places(typ, FIELDS[what], n))
    check('the one-field type (the stamps\' places) is found', gd._table('Vector2Array') is not None)
    check('the history: its four lists', len(gd.field_places('BinaryArray', autobuild.HISTORY, 30)) == 4)
    check('a field the game does not have: nothing', gd.field_places('EnumArray', 0xDEAD, 300) == [])
    check('a wrong length: nothing', gd.field_places('EnumArray', LAYER, 299) == [])
    check('a type the save has no field of: nothing', gd.field_places('FloatArray', 1, 3) == [])
    return sv, p, where, gd


def test_marks(sv, p, where, gd):
    m = ls.NamedMarks(LAYERS, SYMBOLS, PINS, lambda: (p, 7, {k: where[k] for k in FIELDS}))
    m._writer = lambda: contextlib.nullcontext(p.put)       # (the handle that may write: there is no process)
    r = m.read()
    check('the stamps read as the save has them', r and [(s['slot'], s['pos'], s['layer'], s['symbol']) for s in r['stamps']]
          == [(0, [100.5, -200.2], 0, 2), (1, [-3000.0, 1500.5], 0, 2)] and r['pins'] == [], r)
    check('equal to the save: the proof', ls.equals_save(m.raw(), sv, FIELDS))
    slot = m.place_stamp(10.0, 20.0, 1, 3)
    both = lambda what, n: p.read(where[what][0], n) == p.read(where[what][1], n)
    check('a stamp goes into the first free slot, in both copies', slot == 2 and len(m.read()['stamps']) == 3 and both('symbol', 1200) and both('pos', 2400) and both('layer', 1200))
    check('no longer the save: no proof', not ls.equals_save(m.raw(), sv, FIELDS))
    pin = m.place_pin(1.0, 2.0, 3.0, 1)
    check('a pin is set, in both copies', pin == 0 and m.read()['pins'] == [{'slot': 0, 'pos': [1.0, 2.0, 3.0], 'colour': 1}] and both('pin', 24) and both('pin_pos', 72))
    # (As in the game, a removed stamp's place stays in its slot: only its symbol goes back to Invalid.)
    check('removing frees the slots', m.remove('stamp', 2) and m.remove('pin', 0) and len(m.read()['stamps']) == 2 and m.read()['pins'] == []
          and both('symbol', 1200) and both('pin', 24))
    p.put(where['symbol'][1], struct.pack('<I', 21))
    check('the two copies differing: not read as a whole (caught between two writes)', m.raw() is None)
    p.put(where['symbol'][1], struct.pack('<I', 22))
    p.put(where['layer'][0] + 40, struct.pack('<I', 999))
    check('values that are not the enum\'s: not the arrays, nothing is read or written', m.read() is None and m.place_stamp(1.0, 1.0, 0, 1) is None)
    p.put(where['layer'][0] + 40, struct.pack('<I', 12))
    gone = ls.NamedMarks(LAYERS, SYMBOLS, PINS, lambda: None)
    check('no game: nothing', gone.read() is None and gone.raw() is None and gone.place_pin(0, 0, 0, 1) is None)


def test_autobuild(sv, p, where, gd):
    live = autobuild.NamedLive(p, gd)
    got = live.read()
    check('the history reads', got is not None and got[1] == list(range(30)) and got[2] == 1 << 5 and got[0][3][:8] == autobuild.MAGIC, got and got[1:])
    check('equal to the save: the proof', autobuild.equals_save(got, sv))
    writes = []

    def write(addr, data):
        writes.append(addr)
        p.put(addr, data)
    rec = autobuild.MAGIC + b'\x77' * (REC - 8)
    real_check, autobuild.check = autobuild.check, lambda rec, known=None: None     # (the made-up records are no builds)
    try:
        # A history that is not full: the menu lists the empty slot (29) last, and it is no favourite, but its
        # record size is 0. The build goes in place of the last listed build instead, slot 28.
        slot = live.put(rec, write)
        after = live.read()
        check('a build takes the place of the last build that is not a favourite, not an empty slot', slot == 28 and after[0][28] == rec
              and p.read(where['records'][28][1], REC) == rec and not any(p.read(where['records'][29][0], 16)), slot)
        check('first in the menu, the others one down, in both copies', after[1][28] == 0 and after[1][0] == 1 and after[1][29] == 29
              and p.read(where['order'][0], 120) == p.read(where['order'][1], 120), after[1])
        check('a favourite, in both copies', after[2] == (1 << 5 | 1 << 28) and p.read(where['favourite'][0], 8) == p.read(where['favourite'][1], 8))
        check('no longer the save: no proof', not autobuild.equals_save(after, sv))
        # Every build a favourite: only the empty slot is left, and nothing is put there.
        p.put(where['favourite'][0], struct.pack('<Q', (1 << 30) - 1 & ~(1 << 29)))
        n = len(writes)
        check('with every build a favourite nothing is put in (the empty slot is left alone)', live.put(rec, write) is None and len(writes) == n)
        # One copy of a slot's size 0: that slot is not taken either.
        p.put(where['favourite'][0], struct.pack('<Q', (1 << 30) - 1 & ~(1 << 27)))
        p.put(where['sizes'][1] + 4 * 27, struct.pack('<I', 0))
        check('a slot whose size is 0 in the second copy is left alone', live.put(rec, write) is None and len(writes) == n)
    finally:
        autobuild.check = real_check
    wrong = FakeProc()
    wrong.mem[HEAP] = bytearray(0x400000)
    check('no manager: nothing', autobuild.NamedLive(wrong, gamedata.GameData(wrong, MGR, sv)).read() is None)


def test_measured():
    """The places measured on 1.4.3, which that build keeps: the Autobuild history through three offsets from the
    manager (autobuild.Live), the stamps and pins by their distances from the layers array (livestamps.LiveMarks)."""
    p = FakeProc()
    p.mem[HEAP] = bytearray(0x400000)
    mgr, rec_block, order_block = HEAP + 0x100000, HEAP + 0x200000, HEAP + 0x2D0000
    p.put(BASE + MGR_AT, struct.pack('<Q', mgr))
    p.put(mgr + autobuild.LIVE_RECORDS[0], struct.pack('<Q', rec_block))
    p.put(mgr + autobuild.LIVE_ORDER[0], struct.pack('<Q', order_block))
    rec_at, order_at, fav_at = rec_block + autobuild.LIVE_RECORDS[1], order_block + autobuild.LIVE_ORDER[1], mgr + autobuild.LIVE_FAVOURITE
    for k in range(29):                                     # 29 builds; slot 29 empty, which 1.4.3's put-in may use
        for c in (0, 1):
            p.put(rec_at + 2 * REC * k + REC * c, autobuild.MAGIC + bytes([k]) * (REC - 8))
    for c in (0, 1):
        p.put(order_at + 120 * c, struct.pack('<30i', *range(30)))
        p.put(fav_at + 8 * c, struct.pack('<Q', 1 << 5))
    live = autobuild.Live(p, BASE, MGR_AT)
    got = live.read()
    check('1.4.3: the history reads at its measured places', got is not None and got[1] == list(range(30)) and got[2] == 1 << 5 and got[0][28][8] == 28)
    writes = {}
    rec = autobuild.MAGIC + b'\x66' * (REC - 8)
    real_check, autobuild.check = autobuild.check, lambda rec, known=None: None
    try:
        slot = live.put(rec, lambda a, d: (writes.__setitem__(a, len(d)), p.put(a, d)))
    finally:
        autobuild.check = real_check
    order = struct.pack('<30i', *[0 if s == 29 else s + 1 for s in range(30)])
    check('1.4.3: a build is put in the last listed slot that is no favourite, as before (an empty one too)', slot == 29, slot)
    check('1.4.3: written where it was before this change, both copies of each', writes == {
        rec_at + 2 * REC * 29: REC, rec_at + 2 * REC * 29 + REC: REC, order_at: 120, order_at + 120: 120, fav_at: 8, fav_at + 8: 8}
        and p.read(order_at, 120) == order and p.read(fav_at + 8, 8) == struct.pack('<Q', 1 << 5 | 1 << 29), sorted(hex(a) for a in writes))

    # The stamps and pins: the layers array at a, everything else at its measured distance from it.
    a = HEAP + 0x3000
    m = ls.LiveMarks(LAYERS, SYMBOLS, PINS)
    m.proc, m.addr = p, a
    m._writer = lambda: contextlib.nullcontext(lambda addr, data: (writes.__setitem__(addr, len(data)), p.put(addr, data)))
    for c in (0, 1):
        p.put(a + 1200 * c, struct.pack('<300I', *[12] * 300))
        p.put(a + ls.LAYER_TO_SYMBOL + 1200 * c, struct.pack('<300I', *[22] + [20] * 299))
        p.put(a + ls.PIN_COLOUR + 24 * c, struct.pack('<6I', *[30] * 6))
    writes.clear()
    check('1.4.3: the stamps read at their measured places', [s['slot'] for s in m.read()['stamps']] == [0] and m.read()['pins'] == [])
    check('1.4.3: a stamp and a pin are placed', m.place_stamp(5.0, 6.0, 2, 1) == 1 and m.place_pin(1.0, 2.0, 3.0, 2) == 0)
    check('1.4.3: written where they were before this change, both copies of each', writes == {
        a + ls.LAYER_TO_POS + 8: 8, a + ls.LAYER_TO_POS + 2400 + 8: 8, a + 4: 4, a + 1200 + 4: 4,
        a + ls.LAYER_TO_SYMBOL + 4: 4, a + ls.LAYER_TO_SYMBOL + 1200 + 4: 4,
        a + ls.LAYER_TO_PIN_POS: 12, a + ls.LAYER_TO_PIN_POS + 72: 12, a + ls.PIN_COLOUR: 4, a + ls.PIN_COLOUR + 24: 4},
        sorted(hex(x - a) for x in writes))
    check('1.4.3: and read back', len(m.read()['stamps']) == 2 and m.read()['pins'] == [{'slot': 0, 'pos': [1.0, 2.0, 3.0], 'colour': 2}]
          and m.remove('stamp', 1) and m.remove('pin', 0) and len(m.read()['stamps']) == 1 and m.read()['pins'] == [])

    # The search for them (1.4.3): in pieces, the arrays across a piece's edge, in a thread of its own; the first reading
    # waits for it instead of saying the game is not there.
    chunk = ls.LiveMarks.FIND_CHUNK
    ls.LiveMarks.FIND_CHUNK = 0x1100            # (the layers array, at HEAP + 0x3000, crosses HEAP + 0x3300)
    try:
        m2 = ls.LiveMarks(LAYERS, SYMBOLS, PINS)
        m2.pid_source, m2._open = (lambda: 7), (lambda pid: p)
        got = m2.read()
        check('1.4.3: the search finds the arrays across a piece\'s edge, and the first reading waits for it',
              got is not None and m2.addr == a and len(got['stamps']) == 1, (got, m2.addr and hex(m2.addr - HEAP)))
        m3 = ls.LiveMarks(LAYERS, SYMBOLS, PINS)
        m3.pid_source, m3._open = (lambda: 7), (lambda pid: FakeProc())
        t0 = time.time()
        check('1.4.3: a game without them: no reading, after the search (not SEARCH_WAIT)', m3.read() is None and time.time() - t0 < 3)
    finally:
        ls.LiveMarks.FIND_CHUNK = chunk


def test_pin_layer():
    """A pin's layer as the game's map shows it (mapmarks.pin_layer): below -65 the Depths by the game's own rule
    (main+0x401ad0, its -40 and 50 read on the running game, 2026-12-19), whatever ground lies nearest; above, the
    nearest of the surface's and the sky's ground. Seen on the game: a pin at -500 over a Depths black area is the
    Depths'."""
    grounds = {'surface': 115.0, 'sky': None, 'depths': None}           # (a Depths black area, open sky)
    with patched(mapmarks, map_height=lambda layer, x, z: grounds[layer]):
        check('-500 over a Depths black area: the Depths (the nearest ground is the surface)', mapmarks.pin_layer(-500.0, 1.0, 1.0) == 'depths')
        check('-66: the Depths', mapmarks.pin_layer(-66.0, 1.0, 1.0) == 'depths')
        check('-64: not the Depths', mapmarks.pin_layer(-64.0, 1.0, 1.0) == 'surface')
        grounds.update(sky=489.0, depths=-435.5)
        check('489 on a low sky island over ground at 115: the sky', mapmarks.pin_layer(489.0, 1.0, 1.0) == 'sky')
        check('120 there: the surface', mapmarks.pin_layer(120.0, 1.0, 1.0) == 'surface')
        check('-435.5 on Depths ground: the Depths', mapmarks.pin_layer(-435.5, 1.0, 1.0) == 'depths')
    check('no place given: by height', mapmarks.pin_layer(-100.0) == 'depths' and mapmarks.pin_layer(1000.0) == 'sky'
          and mapmarks.pin_layer(500.0) == 'surface')


def test_proof():
    """mapmarks.write_proof: writing only once what the names lead to has equalled a save, with Link in the world."""
    import server
    import appstate  # noqa: E402
    import livegame  # noqa: E402
    import mapmarks  # noqa: E402
    import save as S  # noqa: E402
    sv = FakeSave()
    p, where = game(sv)
    lv = livegame.LIVE
    with contextlib.ExitStack() as stack:
        # Everything set here is put back after the checks (they replaced the server's for good before: audit T-4).
        stack.enter_context(patched(appstate, STATE=types.SimpleNamespace(
            enum_array={LAYER: {'Values': LAYERS}, SYMBOL: {'Values': SYMBOLS}, PIN: {'Values': PINS}},
            slots=lambda: [{'path': __file__, 'slot': 0, 'mtime': 0}])))
        stack.enter_context(patched(savefields, STAMP_LAYER=LAYER, STAMP_SYMBOL=SYMBOL, STAMP_POS=POS, PIN_ENUM=PIN, PIN_POS=PIN_POS,
            MARK_FIELDS={'layer': ('EnumArray', LAYER, 300), 'symbol': ('EnumArray', SYMBOL, 300), 'pos': ('Vector2Array', POS, 300),
                         'pin': ('EnumArray', PIN, 6), 'pin_pos': ('Vector3Array', PIN_POS, 6)}))
        stack.enter_context(patched(mapmarks, _MARKS=None, map_height=mapmarks.map_height))
        stack.enter_context(patched(server.t, save_files=lambda root: [__file__]))     # (a file that exists: the newest save is picked by its date)
        stack.enter_context(patched(S.Save, load=staticmethod(lambda path: sv)))
        stack.enter_context(patched(lv, proc=p, base=BASE, pid=7, found='profile', seen=None, gd=None, _alive=lambda: True,
                                    where={0x3AD66B0: MGR_AT}, prof={'marks': False, 'autobuild': False}, position=lambda: None))
        _test_proof(server, sv, p, where, lv)
    check('the server is put back', appstate.STATE is None and livegame.LIVE.proc is None and mapmarks._MARKS is None, appstate.STATE)


def _test_proof(server, sv, p, where, lv):
    check('reading needs no proof', mapmarks.marks_sample().get('live') is True and len(mapmarks.marks_sample()['stamps']) == 2, mapmarks.marks_sample())
    ok, why = mapmarks.write_proof('marks')
    check('no writing before Link is in the world', not ok and 'load a save' in why, why)
    lv.seen = time.time()
    p.put(where['pos'][0], struct.pack('<f', 5.5))
    p.put(where['pos'][1], struct.pack('<f', 5.5))
    ok, why = mapmarks.write_proof('marks')
    check('no writing while the game differs from every save, and the reason says to save', not ok and 'Save your game' in why, why)
    p.put(where['pos'][0], struct.pack('<f', 100.5))
    p.put(where['pos'][1], struct.pack('<f', 100.5))
    check('writing once the game equals a save', mapmarks.write_proof('marks') == (True, ''))
    p.put(where['pos'][0], struct.pack('<f', 7.5))
    p.put(where['pos'][1], struct.pack('<f', 7.5))
    check('and from then on in this run of the game', mapmarks.write_proof('marks') == (True, ''))
    check('the Autobuild history has a proof of its own', mapmarks.write_proof('autobuild') == (True, '') and 'autobuild' in mapmarks._NAMED['proof'])
    named = mapmarks.marks()
    named._writer = lambda: contextlib.nullcontext(lambda addr, data: p.put(addr, data))   # (the proof is still asked: _write_all)
    check('a stamp is placed once proved', named.place_stamp(1.0, 2.0, 1, 1) is not None)
    # The game takes a pin away once Link is within 20 m of it (mapmarks.PIN_REACHED): such a pin is not written.
    mapmarks.map_height = lambda layer, x, z: 51.0
    lv.position = lambda: [100.0, 50.0, 100.0]
    r = mapmarks.marks_change({'action': 'pin', 'pos': [110.0, 100.0], 'layer': 'surface', 'colour': 0})
    check('a pin within 20 m of Link is not written, and the reason says so', not r['ok'] and '20 m' in r.get('error', '') and r['pins'] == [], r)
    r = mapmarks.marks_change({'action': 'pin', 'pos': [125.0, 100.0], 'layer': 'surface', 'colour': 0})
    check('a pin 25 m from him is', r['ok'] and len(r['pins']) == 1, r)
    # Its height counts too: a cylinder from 25 m below his feet to 30 m above (measured by bisection, 2026-11-14).
    for ground, written, what in ((79.0, False, 'a pin on a cliff 29 m above him is not written'),
                                  (81.0, True, 'a pin 31 m above him is'),
                                  (26.0, False, 'a pin on a ledge 24 m below him is not written'),
                                  (24.0, True, 'a pin 26 m below him is')):
        mapmarks.map_height = lambda layer, x, z, g=ground: g
        r = mapmarks.marks_change({'action': 'pin', 'pos': [110.0, 100.0], 'layer': 'surface', 'colour': 0})
        check(what, r['ok'] is written, r)
    # The game's map takes no pin where the shown layer has no ground under the spot (the Depths' black areas, the sky's
    # open air: its code, docs/RESEARCH.md "Where a pin can go"), whatever height a request carries; nor where the
    # game's own layer of that ground is another (below -65 the Depths, read from the game 2026-12-19).
    mapmarks.map_height = lambda layer, x, z: None
    for layer in ('depths', 'sky', 'surface'):
        r = mapmarks.marks_change({'action': 'pin', 'pos': [300.0, 300.0], 'layer': layer, 'colour': 1, 'y': 100.0})
        check(f'no ground under the spot ({layer}): no pin, and the reason says why',
              not r['ok'] and 'no ground' in r.get('error', '') and not [p for p in r['pins'] if p['colour'] == 1], r)
    for ground, layer, written, what in ((-64.0, 'depths', False, 'Depths ground at -64: the game counts it as the surface'),
                                         (-66.0, 'depths', True, 'Depths ground at -66 takes one'),
                                         (-66.0, 'surface', False, 'surface ground at -66: the game counts it as the Depths'),
                                         (-64.0, 'surface', True, 'surface ground at -64 takes one')):
        mapmarks.map_height = lambda l, x, z, g=ground: g
        r = mapmarks.marks_change({'action': 'pin', 'pos': [300.0, 300.0], 'layer': layer, 'colour': 1})
        check(what, r['ok'] is written and ('another layer' in r.get('error', '') or written), r)
        if written:
            mapmarks.marks_change({'action': 'remove', 'kind': 'pin', 'slot': r['pins'][-1]['slot'],
                                   'pos': [300.0, ground, 300.0], 'colour': 1})
    lv.position = lambda: None
    lv.proc = game(sv)[0]               # the game started again: what it is read through is another object
    check('another run of the game: proved again from nothing', mapmarks._named()['proof'] == set() and not mapmarks._proved('marks', lv.proc))
    try:
        named.place_stamp(3.0, 4.0, 1, 1)
        refused = False
    except OSError:
        refused = True
    check('and a write let through for the old run is refused in the new one', refused)
    lv.proc = None
    check('no game: no writing', mapmarks.write_proof('marks') == (False, 'The game is not running.'))
    lv.proc, lv.found = p, 'same'
    check('1.4.3 itself is written at its measured places, with no proof', mapmarks.write_proof('marks') == (True, ''))
    check('and read through the measured reader', mapmarks.marks() is mapmarks._MARKS['same'])


if __name__ == '__main__':
    # (the made-up save keeps the Autobuild history ready)
    with patched(autobuild, records=lambda save, field: save.history):
        args = test_places()
        test_marks(*args)
        test_autobuild(*args)
        test_measured()
        test_pin_layer()
        test_proof()
    done()
