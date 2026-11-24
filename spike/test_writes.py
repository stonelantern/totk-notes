"""Checks that nothing unchecked is written into the game (2026-11-17): the stamps' and pins' values (livestamps,
mapmarks.marks_check), a removal that names a mark the game no longer has there, a share code held to what a build
record is (autobuild.check, decode), and the handle that may write (livestamps.open_writer). Every refusal writes
nothing. On a made-up game (test_marks.game), this test's own process and its parent for the handles; no game has to
run. Last, the real records of this PC's saves, when there are any, must all pass the share-code check.

  test_writes.py     runs every check; exit code 1 if one fails
"""
import base64
import contextlib
import os
import struct
import sys
import time
import types
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import autobuild as ab      # noqa: E402
import livestamps as ls     # noqa: E402
import gamedata             # noqa: E402
import memprobe as mp       # noqa: E402
from testkit import check, FAILED     # noqa: E402
from test_marks import FakeSave, game, FIELDS, LAYERS, SYMBOLS, PINS, MGR     # noqa: E402

REC, PART, NAME_AT = ab.RECORD, ab.PART, ab.NAME_AT


def refused(fn, *exc):
    try:
        fn()
    except exc or (ValueError,):
        return True
    return False


def marks_on(p, where):
    """NamedMarks on the made-up game, counting what it writes."""
    writes = []
    m = ls.NamedMarks(LAYERS, SYMBOLS, PINS, lambda: (p, 7, {k: where[k] for k in FIELDS}))
    m._writer = lambda: contextlib.nullcontext(lambda addr, data: (writes.append(addr), p.put(addr, data)))
    return m, writes


def test_marks_values():
    sv = FakeSave()
    p, where = game(sv)
    m, writes = marks_on(p, where)
    nan, inf = float('nan'), float('inf')
    for what, fn in (('a stamp at NaN', lambda: m.place_stamp(nan, 1.0, 0, 1)),
                     ('a stamp at infinity', lambda: m.place_stamp(1.0, inf, 0, 1)),
                     ('a stamp of symbol 0 (Invalid)', lambda: m.place_stamp(1.0, 1.0, 0, 0)),
                     ('a stamp of a symbol past the enum', lambda: m.place_stamp(1.0, 1.0, 0, len(SYMBOLS))),
                     ('a stamp of symbol -1 (numpy would take the last)', lambda: m.place_stamp(1.0, 1.0, 0, -1)),
                     ('a stamp of symbol True', lambda: m.place_stamp(1.0, 1.0, 0, True)),
                     ('a stamp of symbol 1.0', lambda: m.place_stamp(1.0, 1.0, 0, 1.0)),
                     ('a stamp on layer 3', lambda: m.place_stamp(1.0, 1.0, len(LAYERS), 1)),
                     ('a pin at NaN height', lambda: m.place_pin(1.0, nan, 1.0, 1)),
                     ('a pin of colour 0 (Invalid)', lambda: m.place_pin(1.0, 1.0, 1.0, 0)),
                     ('a pin of a colour past the enum', lambda: m.place_pin(1.0, 1.0, 1.0, len(PINS))),
                     ('a removal of a kind that is neither', lambda: m.remove('stmp', 0)),
                     ('a removal of slot 300', lambda: m.remove('stamp', 300)),
                     ('a removal of pin slot 6', lambda: m.remove('pin', 6)),
                     ('a removal of slot -1', lambda: m.remove('stamp', -1))):
        check(f'refused, nothing written: {what}', refused(fn) and not writes, writes)
    # A removal names the mark as read() gave it; a slot that holds another mark now is left alone.
    first = m.read()['stamps'][0]
    check('a removal naming another position: refused, nothing written',
          refused(lambda: m.remove('stamp', first['slot'], {'pos': [first['pos'][0] + 1, first['pos'][1]], 'symbol': first['symbol']}), ls.Changed) and not writes)
    check('a removal naming another symbol: refused, nothing written',
          refused(lambda: m.remove('stamp', first['slot'], {'pos': first['pos'], 'symbol': first['symbol'] + 1}), ls.Changed) and not writes)
    check('a removal of a free slot: refused (the mark is gone already)',
          refused(lambda: m.remove('stamp', 250, {'pos': [0.0, 0.0], 'symbol': 2}), ls.Changed) and not writes)
    check('a removal naming the mark as read() gave it: removed', m.remove('stamp', first['slot'], dict(first)) and len(writes) == 2
          and first['slot'] not in [s['slot'] for s in m.read()['stamps']], writes)
    writes.clear()
    slot = m.place_pin(10.25, 20.0, -30.75, 2)
    pin = m.read()['pins'][0]
    check('a pin, then removed by its position as read() rounds it', slot == 0 and m.remove('pin', 0, {'pos': pin['pos'], 'colour': 2}), pin)
    # The proof is asked before the first byte: refused, nothing written at all.
    writes.clear()
    m.may_write = lambda proc: False
    check('not proved: refused before anything is written', refused(lambda: m.place_stamp(1.0, 1.0, 0, 1), OSError) and not writes, writes)


def test_marks_check():
    import server
    import mapmarks  # noqa: E402
    good = {'stamp': {'action': 'stamp', 'pos': [100.0, -200.5], 'layer': 'surface', 'symbol': 3},
            'pin': {'action': 'pin', 'pos': [100.0, -200.5], 'layer': 'sky', 'colour': 5, 'y': 1500.0},
            'rm': {'action': 'remove', 'kind': 'stamp', 'slot': 4, 'pos': [1.5, 2.5], 'symbol': 0},
            'rmpin': {'action': 'remove', 'kind': 'pin', 'slot': 0, 'pos': [1.5, 2.0, 2.5], 'colour': 5}}
    for k, req in good.items():
        check(f'marks_check lets through a good {k}', mapmarks.marks_check(req, 10, 6) is None, mapmarks.marks_check(req, 10, 6))
    bad = [('no action', {}), ('an unknown action', {'action': 'move'}),
           ('a position of one number', {**good['stamp'], 'pos': [1.0]}), ('a position as text', {**good['stamp'], 'pos': ['1', '2']}),
           ('a position of NaN', {**good['stamp'], 'pos': [float('nan'), 0.0]}), ('a position of True', {**good['stamp'], 'pos': [True, 0.0]}),
           ('x past the map (6000)', {**good['stamp'], 'pos': [6000.0, 0.0]}), ('z before the map (-5000.5)', {**good['stamp'], 'pos': [0.0, -5000.5]}),
           ('an unknown layer', {**good['stamp'], 'layer': 'moon'}), ('symbol 10 of 10', {**good['stamp'], 'symbol': 10}),
           ('symbol -1', {**good['stamp'], 'symbol': -1}), ('symbol 1.0', {**good['stamp'], 'symbol': 1.0}),
           ('symbol True', {**good['stamp'], 'symbol': True}), ('colour 6 of 6', {**good['pin'], 'colour': 6}),
           ('a height of infinity', {**good['pin'], 'y': float('inf')}), ('a height as text', {**good['pin'], 'y': '3'}),
           ('a removal of an unknown kind', {**good['rm'], 'kind': 'stmp'}), ('a removal without a slot', {k: v for k, v in good['rm'].items() if k != 'slot'}),
           ('a removal without the mark', {k: v for k, v in good['rm'].items() if k != 'pos'}),
           ('a pin removal with a stamp\'s position', {**good['rmpin'], 'pos': [1.0, 2.0]}),
           ('a removal with the slot as text', {**good['rm'], 'slot': '4'})]
    for what, req in bad:
        check(f'marks_check refuses {what}', mapmarks.marks_check(req, 10, 6) is not None)


def record(names=('Obj_Fan', 'Obj_Wheel_A'), links=((0, 1),)):
    """A build record as the game makes one (autobuild.VERSION's measurements)."""
    r = bytearray(REC)
    r[:8], r[8], r[9], r[10] = ab.MAGIC, ab.VERSION, len(names), len(links)
    for k, n in enumerate(names):
        at = 12 + PART * k
        struct.pack_into('<38f', r, at, *([1.0, 0, 0, 0, 0, 1.0, 0, 0, 0, 0, 1.0, float(k)] + [0.0] * 24 + [1.0, 0.0]))
        r[at + NAME_AT:at + NAME_AT + len(n)] = n.encode()
    for i, (a, b) in enumerate(links):
        r[ab.LINKS_AT + ab.LINK * i + 8], r[ab.LINKS_AT + ab.LINK * i + 9] = a, b
    struct.pack_into('<6f', r, ab.LINKS_AT + 252, -1, -1, -1, 1, 1, 1)
    return bytes(r)


def changed(rec, at, data):
    return rec[:at] + data + rec[at + len(data):]


def test_share_codes():
    known = {'Obj_Fan', 'Obj_Wheel_A'}
    rec = record()
    check('a build as the game makes one: passes', ab.check(rec, known) is None, ab.check(rec, known))
    nan = struct.pack('<f', float('nan'))
    bad = [('version 3', changed(rec, 8, b'\x03')), ('no parts', changed(rec, 9, b'\x00')), ('22 parts', changed(rec, 9, bytes([22]))),
           ('22 glue links', changed(rec, 10, bytes([22]))), ('a link to part 2 of 2', changed(rec, ab.LINKS_AT + 9, b'\x02')),
           ('a placement of NaN', changed(rec, 12 + 4 * 11, nan)), ('a box of NaN', changed(rec, ab.LINKS_AT + 252, nan)),
           ('a name with -', changed(rec, 12 + NAME_AT, b'Obj-Fan')), ('a name that is empty', changed(rec, 12 + NAME_AT, b'\0')),
           ('a record one byte short', rec[:-1]), ('another magic', changed(rec, 0, b'CmbAcX'))]
    for what, r in bad:
        check(f'share code check refuses {what}', ab.check(r, known) is not None)
    why = ab.check(record(names=('Obj_Fan', 'Obj_FromAnotherGame')), known)
    check('a part this game does not have: refused, by its name', why is not None and 'Obj_FromAnotherGame' in why, why)
    # Codes: made by code(), read back by decode(), and every damaged or oversized one refused without unpacking it.
    eye = [0.0, 3.0, 30.0]
    good = ab.code(rec, eye, [0.0, 2.7, 27.0])
    got = ab.decode(good, known)
    check('a share code round trip', got[0] == rec and got[1] == eye, got[1:])
    pack = lambda raw: ab.CODE_PREFIX + base64.urlsafe_b64encode(raw).decode().rstrip('=')
    body = rec + struct.pack('<6f', *eye, *eye)
    for what, code in (('a code of another build version', pack(zlib.compress(changed(rec, 8, b'\x03') + struct.pack('<6f', *eye, *eye)))),
                       ('a code one byte short', pack(zlib.compress(body[:-1]))),
                       ('a code one byte long', pack(zlib.compress(body + b'\0'))),
                       ('a code with bytes after its stream', pack(zlib.compress(body) + b'junk')),
                       ('a code cut short', good[:-20]), ('not a code', 'hello'), ('nothing', None),
                       ('a camera of NaN', pack(zlib.compress(rec + struct.pack('<6f', float('nan'), 0, 0, 0, 0, 0)))),
                       ('a camera 1e30 away', pack(zlib.compress(rec + struct.pack('<6f', 0, 1e30, 0, 0, 1, 0)))),
                       ('a code that is not text', ['TOTKAB1:x']), ('a code that is a number', 7)):
        check(f'decode refuses {what}', refused(lambda: ab.decode(code, known)))
    bomb = pack(zlib.compress(b'\0' * (64 << 20), 9))
    start = time.perf_counter()
    check(f'decode refuses a code that unpacks to 64 MB ({len(bomb) // 1024} KB long), without unpacking it',
          refused(lambda: ab.decode(bomb, known)) and time.perf_counter() - start < 0.5, time.perf_counter() - start)
    # Put in: a record the check refuses is not written at all, even past the server.
    sv = FakeSave()
    p, where = game(sv)
    real_records, ab.records = ab.records, lambda save, field: save.history      # (the made-up save keeps them ready)
    try:
        live = ab.NamedLive(p, gamedata.GameData(p, MGR, sv))
        writes = []
        check('(the made-up game\'s history reads, so a refusal below is the check\'s)', live.read() is not None)
        check('Live.put of a record the check refuses: nothing written',
              live.put(changed(rec, 8, b'\x03'), lambda a, d: writes.append(a)) is None and not writes, writes)
        # A write that fails part way: what was written before it is put back. Each of the put-in's writes is made to
        # fail in turn (here, after half its bytes went in, as a short WriteProcessMemory would leave them).
        spans = []
        live.put(rec, lambda a, d: spans.append((a, len(d))))           # (where a put-in writes; nothing written)
        snapshot = lambda: [p.read(a, n) for a, n in spans]
        before = snapshot()
        restored = []
        for k in range(len(spans)):
            calls = []

            def failing(a, d):
                calls.append(a)
                if len(calls) == k + 1:
                    p.put(a, d[:len(d) // 2])
                    raise OSError('only part written')
                p.put(a, d)
            try:
                live.put(rec, failing)
                said = None
            except OSError as e:
                said = str(e)
            restored.append(snapshot() == before and 'was put back' in (said or ''))
        check(f'Live.put failing at each of its {len(spans)} writes: the history as it was each time, and it says so',
              len(spans) >= 6 and all(restored), restored)
        # A place that cannot be written at all (a page the game protects): its write and the write back both fail.
        # Every other place is still put back, and the error says one was not.
        restored = []
        for k in range(len(spans)):
            bad = spans[k][0]

            def stuck(a, d):
                if a == bad:
                    p.put(a, d[:len(d) // 2])
                    raise OSError('page not writable')
                p.put(a, d)
            try:
                live.put(rec, stuck)
                said = ''
            except OSError as e:
                said = str(e)
            others = [x for x, (a, _) in zip(snapshot(), spans) if a != bad]
            restored.append(others == [x for x, (a, _) in zip(before, spans) if a != bad] and '1 of the' in said)
            p.put(bad, before[k])                       # (the made-up game's place made whole again for the next round)
        check('Live.put with a place that refuses its write and the write back: every other place put back, and it says so',
              all(restored), restored)
        # A place the game changed after the put-in wrote it is the game's: it is not written back.
        changed_at = spans[0][0]

        def game_moves(a, d):
            p.put(a, d)
            if a == spans[-1][0]:
                p.put(changed_at, b'\x7f' * spans[0][1])      # the game writes the first place itself, then the last write fails
                raise OSError('game busy')
        try:
            live.put(rec, game_moves)
        except OSError:
            pass
        check('a place the game changed after the put-in wrote it: left as the game made it',
              p.read(changed_at, spans[0][1]) == b'\x7f' * spans[0][1])
        p.put(changed_at, before[0])
        check('Live.put of a good record: written (the same game, the same call)',
              live.put(rec, lambda a, d: (writes.append(a), p.put(a, d))) is not None and writes, writes)
    finally:
        ab.records = real_records


def test_open_writer():
    """The handle that may write is the very process that was read: a process id given out again is refused."""
    me = types.SimpleNamespace(h=mp.k32.OpenProcess(ls.PROCESS_QUERY_LIMITED_INFORMATION, False, os.getpid()))
    parent = types.SimpleNamespace(h=mp.k32.OpenProcess(ls.PROCESS_QUERY_LIMITED_INFORMATION, False, os.getppid()))
    try:
        check('(both processes opened for reading)', bool(me.h) and bool(parent.h))
        h = ls.open_writer(os.getpid(), me)
        check('the same process: a handle that may write', bool(h))
        mp.k32.CloseHandle(h)
        check('another process behind that id (one started at another time): refused', refused(lambda: ls.open_writer(os.getpid(), parent), OSError))
        check('no process id: refused', refused(lambda: ls.open_writer(None, me), OSError))
        check('a reader with no handle: refused', refused(lambda: ls.open_writer(os.getpid(), types.SimpleNamespace()), OSError))
    finally:
        for x in (me, parent):
            if x.h:
                mp.k32.CloseHandle(x.h)


def test_real_records():
    """The records of this PC's saves (when it has any): every real build passes the share-code check, so it refuses
    nothing the game makes. Read only."""
    import totkfmt as t
    import save as S
    try:
        files = t.save_files(t.RECOMP)
    except Exception as e:      # no game folder on this PC
        print(f'(no saves to check: {e})')
        return
    # The parts are held to the game's own actors (mapmarks.actor_names lists them the same way).
    known = {os.path.basename(f)[:-len('.pack.zs')] for f in t.RomFS().find('Pack/Actor/') if f.endswith('.pack.zs')}
    n, bad = 0, []
    for path in files:
        sv = S.Save.load(path)
        for field in (ab.HISTORY,) + ab.OTHERS:
            for r in ab.records(sv, field):
                if len(r) == REC and r[:8] == ab.MAGIC:
                    n += 1
                    why = ab.check(r, known)
                    if why:
                        bad.append(why)
    check(f'every build in this PC\'s saves passes the check, its parts among the game\'s {len(known)} actors ({n} records)', not bad, bad[:3])


def main():
    test_marks_values()
    test_marks_check()
    test_share_codes()
    test_open_writer()
    test_real_records()
    print(f'{len(FAILED)} failed' if FAILED else 'all passed')
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
