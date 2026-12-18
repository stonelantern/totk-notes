"""Checks gamedata.GameData, which finds the running game's own copy of its save data by matching the player's save,
on a made-up game: a game data manager laid out as 1.4.3 has it (docs/RESEARCH.md "Game versions"; gamedata.py's docstring),
whose descriptors, entry sizes and value places the matching has to find again, with what makes a real game hard: a
descriptor before the real one that looks like one, fields that changed since the save, a save field the game does
not have, a byte that is the same in every Bool entry, and values caught between the game's two writes.

  test_gamedata.py          runs every check; exit code 1 if one fails
"""
import random
import struct
import types

from testkit import Memory, check, done, patched, save_bytes
import gamedata
import save as S

MGR = 0x2000_0000
# (descriptor's place in the manager, entry size, the value's place in an entry, its size, struct format)
LAYOUT = {'Bool': (0x10, 24, 22, 1, '<B'), 'Int': (0xD0, 0x28, 0x1C, 4, '<i'), 'Enum': (0x250, 56, 24, 4, '<I'),
          'Vector3Array': (0x430, 0x48, 0x28, 12, '<3f')}
FLAGS_AT = 0xC58
REGION = 0x40_0000
VTABLE = 0x7100_0000_1234


def region(i):
    return 0x3000_0000 + i * 0x100_0000


class Game:
    """A made-up game: Memory with a manager at MGR and one descriptor per type of `values` ({type: {hash: value}})."""

    def __init__(self, values, flags=None, flag_keys=None, bool_noise=True):
        self.m = Memory({MGR: 0x1000, **{region(i): REGION for i in range(14)}})
        self.where = {}
        # A descriptor before the real ones that reads like one (a count, a table and entries with a vtable, the Ints'
        # values in them at another place) but whose names table holds only 8 in 10 of the save's Ints: refused by the
        # 90% rule alone (were it gone, the Ints' value place would be found wrong).
        if 'Int' in values:
            iv = values['Int']
            hs = list(iv)
            self.m.put(MGR + 0x0, struct.pack('<I4xQQ', len(hs), region(12), region(13)))
            table = bytearray(len(hs) * 16)
            for k, h in enumerate(hs):
                struct.pack_into('<II', table, k * 8, h if k % 5 else h ^ 0x5A5A0000, k)
                e = region(12) + k * 0x28
                self.m.put(e, struct.pack('<Q', VTABLE + 99))
                self.m.put(e + 0x10, struct.pack('<ii', iv[h], iv[h]))
            self.m.put(region(13), bytes(table))
        for i, (typ, vals) in enumerate(values.items()):
            o, stride, at, size, fmt = LAYOUT[typ]
            entries, names, data = region(3 * i), region(3 * i + 1), region(3 * i + 2)
            hashes = list(vals)
            n = len(hashes)
            self.m.put(MGR + o, struct.pack('<I4xQQ', n, entries, names))
            table = bytearray(n * 16)
            slots = list(range(2 * n))
            random.Random(i).shuffle(slots)
            for k, h in enumerate(hashes):
                struct.pack_into('<II', table, slots[k] * 8, h, k)
            self.m.put(names, bytes(table))
            dp = data
            for k, h in enumerate(hashes):
                e = entries + k * stride
                self.m.put(e, struct.pack('<Q', VTABLE + i))
                if typ == 'Bool' and bool_noise:
                    self.m.put(e + 8, b'\1')        # the same in every entry: must not be taken for the flag
                v = vals[h]
                if typ.endswith('Array'):
                    raw = b''.join(struct.pack(fmt, *x) for x in v)
                    self.m.put(dp, raw)
                    self.m.put(dp + 0x1000, raw)
                    self.m.put(e + at, struct.pack('<I4xQI4xQ', len(v), dp, len(v), dp + 0x1000))
                    dp += 0x2000
                else:
                    raw = struct.pack(fmt, *(v if isinstance(v, tuple) else (v,)))
                    self.m.put(e + at, raw + raw)
                self.where[(typ, h)] = e + at
        if flag_keys is not None:
            # The per-object flags: every key the game knows, sorted, 16 bytes each; byte 12 is 1 where it is set.
            base = region(11)
            self.m.put(MGR + FLAGS_AT, struct.pack('<I4xQ', len(flag_keys), base))
            for k, key in enumerate(sorted(flag_keys)):
                self.m.put(base + 16 * k, struct.pack('<Q', key) + b'\x88\0\0\0' + bytes([1 if key in flags else 0]) + b'\0\0\0')

    def set(self, typ, h, v, copy=None):
        o, stride, at, size, fmt = LAYOUT[typ]
        raw = struct.pack(fmt, v)
        self.m.put(self.where[(typ, h)], raw + struct.pack(fmt, v if copy is None else copy))


def ints(n=300):
    rnd = random.Random(1)
    return {0x1000 + k: rnd.choice([0, -1, rnd.randrange(-50000, 50000)]) for k in range(n)}


def bools(n=300):
    return {0x9000 + k: k % 3 == 0 for k in range(n)}


def test_scalars():
    iv, bv = ints(), bools()
    ev = {0x5000 + k: 0x7777_0000 + k % 7 for k in range(60)}
    # The game has a field more than the save (its own, not saved), and the save one the game lacks (a save written
    # by a later version, played on an older one: looking it up stopped the whole search with a KeyError, 1.0.0
    # 2026-11-11).
    game = Game({'Bool': bv, 'Int': {**iv, 0xABC: 9}, 'Enum': ev})
    save_ints = {**iv, 0xDEF: 4}
    # Fields that changed since the save (Link's position, the time of day): half of those sampled.
    changed = [h for h, v in list(iv.items())[::2] if v not in (0, -1)][:40]
    for h in changed:
        game.set('Int', h, iv[h] + 1)
    sv = S.Save(save_bytes({'Bool': bv, 'Int': save_ints, 'Enum': ev}))
    gd = gamedata.GameData(game.m, MGR, sv)
    for typ in ('Bool', 'Int', 'Enum'):
        d = gd._find(typ)
        o, stride, at, size, fmt = LAYOUT[typ]
        check(f'{typ}: the descriptor, entry size and value place found', d and (d['stride'], d['value'], d['count'])
              == (stride, at, len(game_values(game, typ))), d and (d['stride'], d['value']))
    some = next(iter(iv))
    check('a value read by name', gd.get('Int', some) == (iv[some] + 1 if some in changed else iv[some]))
    check('a field changed since the save reads as the game has it', gd.get('Int', changed[0]) == iv[changed[0]] + 1)
    check('the game\'s own field (not in the save) reads', gd.get('Int', 0xABC) == 9)
    check('a field the game does not have is None', gd.get('Int', 0xDEF) is None)
    check('a Bool reads', gd.get('Bool', 0x9000) == 1 and gd.get('Bool', 0x9001) == 0)
    check('an Enum reads', gd.get('Enum', 0x5003) == 0x7777_0003)
    # A field the game does not save (GameDataList SaveFileIndex -1: PlayerStatus.Stamina, IsTired) has no second copy:
    # the word after its value holds its default (Stamina: 3000.0 then 1000.0 on the running game, 2026-12-18). get()
    # refuses it as caught between two writes; get_unsaved reads the value alone. (7, not the 1000 after it, nor 9.)
    game.set('Int', 0xABC, 7, copy=1000)
    check('an unsaved field (its default after it) is None to get()', gd.get('Int', 0xABC) is None)
    check('... and its value to get_unsaved()', gd.get_unsaved('Int', 0xABC) == 7, gd.get_unsaved('Int', 0xABC))
    check('get_unsaved: a field the game does not have is None', gd.get_unsaved('Int', 0xDEF) is None)
    game.set('Bool', 0x9001, 1, copy=0)
    check('get_unsaved: a Bool on while its next byte is not', gd.get_unsaved('Bool', 0x9001) == 1)
    game.set('Bool', 0x9001, 0, copy=0)
    game.set('Int', 0xABC, 9)
    game.set('Int', some, 5, copy=6)
    check('a value caught between the game\'s two writes is None', gd.get('Int', some) is None)
    many = gd.read_many('Int', [some, changed[1], 0xABC, 0xDEF])
    check('read_many: all at once, leaving out the one caught between writes and the one the game lacks',
          many == {changed[1]: iv[changed[1]] + 1, 0xABC: 9}, many)
    allb = gd.read_many('Bool', list(bv))
    check('read_many: every Bool', allb == {h: int(v) for h, v in bv.items()})


def game_values(game, typ):
    o = LAYOUT[typ][0]
    return range(struct.unpack('<I', game.m.read(MGR + o, 4))[0])


def test_bool_rule():
    # A flag is one byte, so it must agree almost everywhere: one that agrees with 8 in 10 of the save's is not the
    # flag (four in ten is plenty for wider values, which collide far less).
    bv = bools()
    game = Game({'Bool': bv})
    flip = [h for h in list(bv)[:400]][::5]
    for h in flip:
        game.set('Bool', h, int(not bv[h]))
    sv = S.Save(save_bytes({'Bool': bv}))
    check('Bools agreeing 8 in 10: not taken', gamedata.GameData(game.m, MGR, sv)._find('Bool') is None)
    iv = ints()
    game = Game({'Int': iv})
    for h in [h for h, v in iv.items() if v not in (0, -1)][:int(0.55 * 120)]:
        game.set('Int', h, iv[h] + 1)
    sv = S.Save(save_bytes({'Int': iv}))
    d = gamedata.GameData(game.m, MGR, sv)._find('Int')
    check('Ints agreeing 4.5 in 10: found', d is not None and d['value'] == LAYOUT['Int'][2], d)
    few = S.Save(save_bytes({'Int': {1: 5, 2: 6}}))
    check('a save with fewer than three fields of a type: not searched', gamedata.GameData(game.m, MGR, few)._find('Int') is None)


def test_arrays():
    av = {0x6000 + k: [(float(k), float(j), 2.0) for j in range(1 + k % 4)] for k in range(20)}
    game = Game({'Vector3Array': av})
    sv = S.Save(save_bytes({'Vector3Array': av}))
    gd = gamedata.GameData(game.m, MGR, sv)
    d = gd._find('Vector3Array')
    check('an array type: its (length, pointer) place found', d and d.get('array') and d['value'] == LAYOUT['Vector3Array'][2], d)
    check('an array reads', gd.get_array('Vector3Array', 0x6003) == av[0x6003])
    n, ptr, ptr2 = gd.array_places('Vector3Array', 0x6003)
    check('its two copies\' places', n == 4 and game.m.read(ptr, 48) == game.m.read(ptr2, 48))
    check('a stretch of it', gd.array_range('Vector3Array', 0x6003, 1, 2) == (4, av[0x6003][1:3]))
    game.m.put(ptr2, struct.pack('<f', 99.0))
    check('copies that differ: not read', gd.get_array('Vector3Array', 0x6003) is None)


def test_object_flags():
    keys = [0x1000_0000_0000 + 7 * k for k in range(2000)]
    on = set(keys[::10])                       # 200 set in the game
    saved = set(list(on)[:150]) | {1, 2}       # the save's: most of them, and two the game does not know
    game = Game({'Int': ints()}, flags=on, flag_keys=keys)
    sv = S.Save(save_bytes({'Int': ints()}))
    gd = gamedata.GameData(game.m, MGR, sv)
    got = gd.object_flags(saved)
    check('the per-object flags: the table and its byte found, the set read', got == on, got and len(got))
    # A blood moon since the save cleared many of the save's flags in the game (30 of 106, 2026-11-17): still found.
    gd = gamedata.GameData(game.m, MGR, sv)
    check('found with a third of the save\'s flags cleared since', gd.object_flags(set(list(on)[:100]) | set(keys[1:301:3])) == on)

    # No table: searched again only after a wait that doubles, up to 10 minutes (it ran every second: audit M-5);
    # a save with another number of flags is searched at once.
    clock = [1000.0]
    gd = gamedata.GameData(Game({'Int': ints()}).m, MGR, sv)
    searches = []
    real = gd._find_object_flags
    gd._find_object_flags = lambda s: searches.append(clock[0]) or real(s)
    with patched(gamedata, time=types.SimpleNamespace(monotonic=lambda: clock[0])):
        waits = []
        for _ in range(9):
            gd.object_flags(saved)
            waits.append(gd._flags_retry[1])
            clock[0] = gd._flags_retry[0]
        check('no table: waits of 30 s, doubling to 10 minutes', waits == [30, 60, 120, 240, 480, 600, 600, 600, 600]
              and len(searches) == 9, (waits, len(searches)))
        gd.object_flags(saved)                  # (the search that is due)
        n = len(searches)
        clock[0] += 1
        gd.object_flags(saved)
        check('within the wait: not searched', len(searches) == n)
        gd.object_flags(saved | {3})
        check('a save with another count of flags: searched at once, from the first wait', len(searches) == n + 1
              and gd._flags_retry[1] == 30)
    check('time is put back', gamedata.time.monotonic is not None and gamedata.time.__name__ == 'time')


test_scalars()
test_bool_rule()
test_arrays()
test_object_flags()
done()
