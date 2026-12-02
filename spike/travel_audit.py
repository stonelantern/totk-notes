"""Re-runs the checks behind the fast-travel route A audit (docs/RESEARCH.md "Fast travel from the app (route A)",
"Audit"), game 1.4.3 (main recomp). Reads only: nothing is written to the game.

  travel_audit.py offline    which helper reaches main+0x1fd1700 in the map's Travel handler (jump tables decoded,
                             the last write of x20 before the call), and the handler's own vtable
  travel_audit.py live       the running game: UI screen 0x20 (the real helper: its name buffer and event names),
                             map screen 0x26 + 0x3e0 (the helper the first write-up took, which is not one), and the
                             sequence manager's state word
  travel_audit.py gate1      gate 1 of the plan: the per-frame call that reaches UI screen 0x20. Offline, the screen
                             manager's pass over every screen (vtable slot 6, main+0x1fd32ec) and the job that calls
                             each listed screen's own vtable slot 7 (main+0xea5ed0); live, the manager's "resident"
                             mask and the per-frame id lists, which must hold screen 0x20.
  travel_audit.py gate4      watches the running game through one fast travel made on the game's own map, and
                             prints the timeline: the sequence manager's state word +0xa8 (which bits come up, and
                             when bit 14 is set and cleared), screen 0x20's name buffer and the positions
                             1fd147c writes into it, and the two globals route A borrows. Reads only. Start it,
                             then open the map in the game and travel; it stops on its own.
  travel_audit.py hook       offline: why borrowing the allocator hook's two words is safe -- the stub's callers by
                             what guards them, and every store into the hook's page by where it lands
"""
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

HANDLER = (0x215b0c8, 0x215bf40)  # the map's Travel handler (slot 49 of the vtable at main+0x372b158)
CALL = 0x215be44                  # `mov x0, x20` right before `bl 0x1fd1700`
SCREEN_MGR_VT = 0x36d95e8         # the screen manager's vtable (the object at uimgr+0x1e8)
SCREEN20_VT = 0x36d8f38           # UI screen 0x20's vtable, 19 entries
JOB = 0xea5ed0                    # the per-frame job that calls each listed screen's slot 7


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


def gate1():
    """Gate 1: is screen 0x20 reached every frame while it is hidden? Offline half -- the two functions that make
    the per-frame call, read from the code, with the loads that matter printed from the disassembly so that a build
    with another layout shows up as a mismatch instead of passing quietly."""
    import xref
    from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
    img = xref.IMG
    u64 = lambda a: struct.unpack_from('<Q', img, a)[0]
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    def body(start, end):
        return ['%#x  %s %s' % (i.address, i.mnemonic, i.op_str) for i in md.disasm(img[start:end], start)]
    print('screen manager vtable main+%#x (the object at uimgr+0x1e8), slot 6 = main+%#x' % (
        SCREEN_MGR_VT, u64(SCREEN_MGR_VT + 6 * 8)))
    print('  its pass over the screens (the loop head, index == the screen id):')
    for line in body(0x1fd3398, 0x1fd33c4):
        print('   ', line)
    print('  a screen whose bit is clear in the mask at manager+0x70 is skipped (the test):')
    for line in body(0x1fd3514, 0x1fd3528):
        print('   ', line)
    print('  an id over 0x16 that is in neither special mask is pushed on the list at list+0x2e (count at +0x67):')
    for line in body(0x1fd3618, 0x1fd3644):
        print('   ', line)
    print('the job that works through that list, main+%#x: each id calls that screen own vtable slot 7' % JOB)
    for line in body(0xea5f74, 0xea5fa0):
        print('   ', line)
    print('screen 0x20 vtable main+%#x, slot 7 = main+%#x:' % (SCREEN20_VT, u64(SCREEN20_VT + 7 * 8)))
    for line in body(u64(SCREEN20_VT + 7 * 8), u64(SCREEN20_VT + 7 * 8) + 4):
        print('   ', line)
    print('  (map screen 0x26 slot 7 = main+%#x, a real one: only screen 0x20 has the stub there)'
          % u64(0x36d70f8 + 7 * 8))


def gate1_live():
    """Gate 1, live half: the manager's resident mask and the id lists it rebuilds every frame, read twice so that a
    list that only holds the screen in one frame cannot pass."""
    import gamecode
    import memprobe as mp
    p = mp.Proc(mp.pid_of('totk.exe'))
    base = gamecode.main_base(p)
    u = lambda a: struct.unpack('<Q', p.read(a, 8))[0]
    i32 = lambda a: struct.unpack('<i', p.read(a, 4))[0]
    mgr = u(u(u(base + 0x395dc70)) + 0x1e8)
    print('screen manager %#x, vtable main+%#x, %d screens' % (mgr, u(mgr) - base, i32(mgr + 0x50)))
    for name, off in (('resident (manager+0x70)', 0x70), ('closing (manager+0x90)', 0x90)):
        v = int.from_bytes(p.read(mgr + off, 32), 'little')
        print('  %s: %s' % (name, ' '.join('%#x' % i for i in range(256) if v >> i & 1)))
        if off == 0x70:
            print('   screen 0x20 resident:', bool(v >> 0x20 & 1))
    lists = u(u(base + 0x396a928))
    for n in range(2):
        d = p.read(lists, 0x68)
        got = {}
        for name, at, cnt in (('A', 0x1c, 0x24), ('B', 0x25, 0x2d), ('C', 0x2e, 0x67)):
            got[name] = list(d[at:at + d[cnt]])
        print('  frame %d lists: %s' % (n, {k: [hex(i) for i in v] for k, v in got.items()}))
        print('   screen 0x20 on a list:', any(0x20 in v for v in got.values()))
        time.sleep(0.2)


# The sequence manager, through its global: the object main+0x1fd1648 passes to the queue main+0xcac4cc. It is
# main+0x395dff8, not the main+0x395dff0 that c8e32c reads (a different object, whose +0xa8 stays zero through a
# travel: the first run of this watcher pointed at that one and saw nothing).
SEQ_MGR = 0x395dff8
G_TARGET = 0x3a270e0              # the stub main+0x609848 reads its call target here (zero in play)
G_ARG = 0x3a270e8                 # and its second argument here (zero in play)


def gate4(seconds=90.0):
    """Gate 4: what one normal fast travel does to the state route A depends on. Reads only, at about 200 Hz, and
    prints every change rather than a sample, so that a bit that comes up for a few frames is not missed."""
    import gamecode
    import memprobe as mp
    p = mp.Proc(mp.pid_of('totk.exe'))
    base = gamecode.main_base(p)
    u = lambda a: struct.unpack('<Q', p.read(a, 8))[0]
    mgr = u(u(base + SEQ_MGR))
    screens = u(u(u(base + 0x395dc70)) + 0x1e8)
    s = u(u(screens + 0x58) + 0x20 * 8)
    print('sequence manager %#x, screen 0x20 %#x' % (mgr, s))
    print('globals: main+%#x = %#x, main+%#x = %#x (route A writes these)'
          % (G_TARGET, u(base + G_TARGET), G_ARG, u(base + G_ARG)))
    print('vtable of screen 0x20 now: main+%#x' % (u(s) - base))
    print()
    print('Open the map in the game and fast travel. Every change is printed; it stops after %g s.' % seconds)
    print('%8s  %-12s %-26s %s' % ('t', '+0xa8', 'screen 0x20 +0x18..+0x3f', 'name   (then the bits set)'))
    t0 = time.time()
    last = None
    while time.time() - t0 < seconds:
        try:
            word = struct.unpack('<I', p.read(mgr + 0xa8, 4))[0]
            head = p.read(s + 0x18, 0x28)
            name = p.read(u(s + 0x40), 64).split(b'\0')[0].decode('ascii', 'replace')
        except OSError:
            break
        now = (word, head, name)
        if now != last:
            bits = ' '.join(str(i) for i in range(32) if word >> i & 1)
            print('%8.3f  %#012x %-26s %-24r %s'
                  % (time.time() - t0, word, head[:13].hex(), name, bits))
            last = now
        time.sleep(0.005)
    print('done. bit 11 refuses a request in cac4cc, bit 0 refuses it in cac698, bit 14 is set after one is queued.')


def hook():
    """The safety argument for borrowing the allocator hook's two words, re-run from the image (offline, reads only):
    (1) every caller of the stub main+0x609848, by what guards the call -- none may test the hook itself, or arming
    would switch that caller on; (2) every store anywhere in the image into the hook's ADRP page, by the offset it
    lands on -- none may land on +0xe0 or +0xe8, or the game would be writing the words the app borrows; (3) every
    call that takes the page itself as x0, which an installer would. Until 2026-12-02 these were scratch scripts and
    could not be re-run (audit); the counts printed are the ones docs/RESEARCH.md quotes."""
    import numpy as np
    import xref
    from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs
    from capstone.arm64 import ARM64_OP_MEM, ARM64_OP_REG
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    img = xref.IMG
    PAGE, STUB, WORDS = 0x3A27000, 0x609848, (0x3A270E0, 0x3A270E8)

    # (1) the stub's callers
    callers = xref.callers(STUB)
    kinds, names_page = {}, 0
    for c in callers:
        body = list(md.disasm(img[max(0, c - 16):c + 4], max(0, c - 16)))
        guard = 'no guard'
        for i in body[:-1]:
            if i.mnemonic in ('cbz', 'cbnz'):
                guard = 'guards on %s (the pointer being freed)' % i.op_str.split(',')[0]
        kinds[guard] = kinds.get(guard, 0) + 1
        wide = list(md.disasm(img[max(0, c - 40):c + 4], max(0, c - 40)))
        if any('0x3a27' in i.op_str for i in wide):
            names_page += 1
    print('callers of main+%#x: %d' % (STUB, len(callers)))
    for k, n in sorted(kinds.items(), key=lambda kv: -kv[1]):
        print('  %4d  %s' % (n, k))
    print('  callers naming the hook page within ten instructions before the call: %d (must be 0)' % names_page)

    # (2) and (3): every ADRP to the page, what it stores and what it calls with the page as x0
    ins = xref.INS
    adrp = np.nonzero((ins & 0x9F000000) == 0x90000000)[0]
    sites = []
    for j in adrp:
        j = int(j)
        w = int(ins[j])
        imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 3)
        if imm >= 1 << 20:
            imm -= 1 << 21
        if ((j * 4) & ~0xFFF) + (imm << 12) == PAGE:
            sites.append((j * 4, w & 0x1F))
    stores, calls = {}, {}
    for a, rd in sites:
        reg = rd
        for i in list(md.disasm(img[a:a + 40], a))[1:6]:
            m = i.mnemonic
            if m in ('bl', 'blr') and reg == 0:
                tgt = i.op_str
                calls[tgt] = calls.get(tgt, 0) + 1
                break
            mem = next((o.mem for o in i.operands if o.type == ARM64_OP_MEM), None)
            if m.startswith('st') and mem is not None and mem.base and md.reg_name(mem.base) == 'x%d' % reg:
                at = PAGE + mem.disp if reg == rd else None
                stores[at] = stores.get(at, 0) + 1
                break
            if m == 'add' and len(i.operands) >= 2 and i.operands[1].type == ARM64_OP_REG \
                    and md.reg_name(i.operands[1].reg) == 'x%d' % reg:
                reg = int((md.reg_name(i.operands[0].reg) or 'x99')[1:])
    print()
    print('ADRP sites reaching page %#x: %d' % (PAGE, len(sites)))
    print('  stores into it: %d, landing on %s' % (sum(stores.values()),
                                                   ', '.join('+%#x' % (k - PAGE) if k else '?' for k in sorted(
                                                       stores, key=lambda v: v or 0))))
    hit = [k for k in stores if k in WORDS]
    print('  stores landing on +0xe0 or +0xe8: %d (must be 0)' % len(hit))
    print('  calls taking the page as x0: %s' % ', '.join('%s x%d' % kv for kv in sorted(calls.items())))


if __name__ == '__main__':
    {'offline': offline, 'live': live, 'gate1': gate1, 'gate1-live': gate1_live, 'gate4': gate4, 'hook': hook}[
        sys.argv[1] if len(sys.argv) > 1 else 'offline']()
