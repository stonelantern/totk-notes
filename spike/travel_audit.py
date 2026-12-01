"""Re-runs the checks behind the fast-travel route A audit (docs/RESEARCH.md "Fast travel from the app (route A)",
"Audit"), game 1.4.3 (main recomp). Reads only: nothing is written to the game.

  travel_audit.py offline    which helper reaches main+0x1fd1700 in the map's Travel handler (jump tables decoded,
                             the last write of x20 before the call), and the handler's own vtable
  travel_audit.py live       the running game: UI screen 0x20 (the real helper: its name buffer and event names),
                             map screen 0x26 + 0x3e0 (the helper the first write-up took, which is not one), and the
                             sequence manager's state word
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

HANDLER = (0x215b0c8, 0x215bf40)  # the map's Travel handler (slot 49 of the vtable at main+0x372b158)
CALL = 0x215be44                  # `mov x0, x20` right before `bl 0x1fd1700`


def offline():
    import xref
    from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
    img = xref.IMG
    u16 = lambda a: struct.unpack_from('<H', img, a)[0]
    u64 = lambda a: struct.unpack_from('<Q', img, a)[0]
    # The two switches the handler branches through (`adr` base + u16 table << 2), read from their code.
    t1 = [hex(0x215b2cc + u16(0x2d170f4 + 2 * i) * 4) for i in range(8)]
    t2 = [hex(0x215b6e0 + u16(0x2d17104 + 2 * i) * 4) for i in range(12)]
    print('action switch ([[x19+0x258]+0x60], 0..7):', t1)
    print('point-kind switch ([x19+0x308] - 5, 0..11):', t2)
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    ins = {i.address: i for i in md.disasm(img[HANDLER[0]:HANDLER[1]], HANDLER[0])}
    preds = {a: [] for a in ins}
    for a, i in ins.items():
        m = i.mnemonic
        if m == 'b' or m.startswith('b.') or m in ('cbz', 'cbnz', 'tbz', 'tbnz'):
            t = int(i.op_str.split('#')[-1], 16)
            if t in preds:
                preds[t].append(a)
        if m not in ('b', 'br', 'ret') and a + 4 in preds:
            preds[a + 4].append(a)
    # The call's blocks are reached only through the point-kind switch, so walk back from its `br`.
    for a in (0x215b6e0, 0x215bdb4, 0x215be0c, 0x215be98, 0x215beb0):
        preds[a].append(0x215b6dc)
    seen, defs, todo = set(), set(), list(preds[CALL])
    while todo:
        a = todo.pop()
        if a in seen:
            continue
        seen.add(a)
        i = ins[a]
        ops = [o.strip() for o in i.op_str.split(',')]
        if i.mnemonic not in ('cmp', 'tst', 'fcmp', 'ret') and not i.mnemonic.startswith(('st', 'b', 'cb', 'tb')) \
                and (ops[0] == 'x20' or (i.mnemonic == 'ldp' and 'x20' in ops[:2])):
            defs.add('%#x: %s %s' % (a, i.mnemonic, i.op_str))
            continue
        todo += preds[a]
    print('x20 at the call comes from:', sorted(defs))
    print('  (0x215b674 is getScreen(0x20), 0x215b694 its vtable slot 0 with a type id: the screen itself)')
    print('handler slot main+0x372b2e0 ->', hex(u64(0x372b2e0)))


def live():
    import gamecode
    import memprobe as mp
    p = mp.Proc(mp.pid_of('totk.exe'))
    base = gamecode.main_base(p)
    u = lambda a: struct.unpack('<Q', p.read(a, 8))[0]
    i32 = lambda a: struct.unpack('<i', p.read(a, 4))[0]
    text = lambda a: p.read(a, 64).split(b'\0')[0].decode('ascii', 'replace')
    uimgr = u(u(base + 0x395dc70))
    arr = u(u(uimgr + 0x1e8) + 0x58)
    s = u(arr + 0x20 * 8)
    print('screen 0x20 %#x, vtable main+%#x' % (s, u(s) - base))
    for off in (0x40, 0x168, 0x208):
        ptr = u(s + off)
        print('  +%#x -> S+%#x, capacity %d, %r' % (off, ptr - s, i32(s + off + 8), text(ptr)))
    print('  +0x18..+0x40 (written by 1fd147c):', p.read(s + 0x18, 0x28).hex())
    m = u(arr + 0x26 * 8)
    h = m + 0x3e0
    print('map screen 0x26 %#x, vtable main+%#x; +0x3e0+0x40 -> main+%#x, capacity %d' % (
        m, u(m) - base, u(h + 0x40) - base, i32(h + 0x48)))
    seq = u(u(base + 0x395dff8))
    w = struct.unpack('<I', p.read(seq + 0xa8, 4))[0]
    print('sequence manager %#x, state word +0xa8 = %#x (bit 11 refuses a request; bit 14 is set after one is queued)'
          % (seq, w))


if __name__ == '__main__':
    {'offline': offline, 'live': live}[sys.argv[1] if len(sys.argv) > 1 else 'offline']()
