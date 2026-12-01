"""Gate 2 of fast travel route A (docs/RESEARCH.md "Fast travel from the app (route A)"): is there a function of the
game's own that turns the per-frame call on UI screen 0x20's vtable slot 7 into `main+0x1fd1700(helper, &name)`?
Offline, reads only: nothing is written and the game need not be running.

Gate 1 settled the call: the screen manager's job main+0xea5ed0 calls `screen->vtable[7](screen, context)` every
frame for screen 0x20, and that slot is a bare `ret`. The app's copy of the vtable puts a forwarder there, so a
candidate is entered with x0 = screen 0x20 and x1 = the game's own per-frame context, and must end in a branch to a
target the app chose, with x0 still the screen and x1 an address whose first word the app wrote (`1fd1700` reads the
name with `ldr x2, [x1]`, so any holder of the app's own will do).

What the app can set at that moment:
  - every word of the copied vtable from offset 0x98 (slot 19) up. The 19 real slots stay as they are, because the
    game calls them. A word read from the free part is any value the app likes, and the free part's own address is
    memory the app wrote, so a name holder can sit there too.
  - the tail of the screen's name buffer. The buffer runs from +0x4c for 256 bytes (the constructor main+0xd15e54
    sets +0x40 to +0x4c and +0x48 to 0x100) and a travel name is about twenty bytes, so its tail is spare.
  - anything reached through one of those.
The screen's own fields are NOT the app's: the game owns them, and `1fd147c` writes +0x18..+0x3f during the travel.
A candidate needing one is listed apart, never chosen.

Every address the app writes as a code pointer must be a function start of the recomp's lift, or `rt_dispatch_lookup`
returns NULL and the game dies. The starts come from the recomp's own code (recomp/module.py `seeds`, the rule in
recomp/gen.py) plus the image's BL targets, so a candidate that passes here is a start in every recomp build of this
game.

The scan is only worth its zero if it finds what it should, so it begins with a self-test on sequences assembled
here: each shape it must accept, including the ones an earlier version missed (`ldp`, a thunk that adjusts and jumps
on, a null check on a word the app sets), and shapes it must refuse.

Needs the recomp folder (its `exefs/main` and `recomp/`) and the `lz4` module the recomp's own nso.py imports. The
app needs neither, so neither is in requirements.txt.

  travel_forwarder.py --recomp FOLDER [--limit N]   the self-test, then the candidates
  travel_forwarder.py --selftest                    the self-test alone
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import numpy as np                                                   # noqa: E402
from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs                  # noqa: E402
from capstone.arm64 import ARM64_OP_IMM, ARM64_OP_MEM, ARM64_OP_REG  # noqa: E402

import xref                                                          # noqa: E402

TRAVEL = 0x1fd1700         # the travel call, 1fd1700(helper, &name)
SCREEN20_VT = 0x36d8f38    # UI screen 0x20's vtable: 19 real slots, so 0x98 and up is the app's own space
VT_FREE = 19 * 8
NAME_TAIL = (0x8c, 0x144)  # the part of the screen's name buffer a travel name never reaches
MAX_INS = 24               # a forwarder is short; past this it is doing work of its own
MAX_HOPS = 4               # direct branches followed (a thunk that adjusts its arguments and jumps on)
DATA = (xref.META['data'][0], len(xref.IMG))   # .data, .data.rel.ro and .bss: the game's memory the app can write
RODATA = tuple(xref.META['rodata'])            # constants: neither the app's to set nor to point anywhere

UNKNOWN = ('?',)
IN_X0 = ('x0',)            # the screen itself
IN_X1 = ('x1',)            # the game's per-frame context: not the app's
VT = ('vt',)               # [x0]: the copied vtable, whose address the app knows
SP = ('sp',)
# ('page', a) an ADRP page; ('global', a) the address of a global; ('gval', a) the value a global holds. A global in
# the writable segments is one the app can write, exactly as it writes a stamp, so its value is the app's to set and
# its address is a place the app can put a name holder. Borrowing one is not free -- every code user of it has to be
# listed and its live value read -- so a hit says which global it needs.


def writable(a):
    return DATA[0] <= a < DATA[1]


def settable(v):
    """Can the app make the register hold exactly the value it wants? A word of the copied vtable at 0x98 or above
    is one, and so is anything read through such a word, because the app chose where that points."""
    if isinstance(v, tuple) and v[0] in ('free', 'deref'):
        return True
    return isinstance(v, tuple) and v[0] == 'gval' and writable(v[1])


def ours(v):
    """Is the register an address whose memory the app wrote? That is all x1 has to be."""
    if settable(v):
        return True
    if isinstance(v, tuple) and v[0] == 'global':
        return writable(v[1])
    if isinstance(v, tuple) and v[0] == 'add':
        base, off = v[1], v[2]
        if base == VT:
            return off >= VT_FREE
        if base == IN_X0:
            # +0x40 is the screen's own name holder, the pair `1fd1700` is meant to be given; past that, only the
            # tail of the name buffer, which a travel name never reaches, and a holder there needs eight bytes.
            return off == 0x40 or NAME_TAIL[0] <= off <= NAME_TAIL[1] - 8
        return settable(base)
    return False


def _start_regs():
    r = {i: UNKNOWN for i in range(32)}
    r[0], r[1], r[31] = IN_X0, IN_X1, SP
    return r


def _num(md, rid):
    """Capstone register id -> the number the scan tracks, or None for a register it does not follow."""
    n = md.reg_name(rid) or ''
    if n in ('xzr', 'wzr'):
        return 'zr'
    if n in ('sp', 'wsp'):
        return 31
    if n[:1] in ('x', 'w') and n[1:].isdigit():
        return int(n[1:])
    return None


def _wide(md, rid):
    return (md.reg_name(rid) or 'w')[:1] == 'x'


def _load(regs, base_num, off, wide):
    """What a load of 8 (wide) or 4 bytes from base+off leaves in a register."""
    if not wide:
        return UNKNOWN                     # 32 bits cannot carry an address
    return _through(regs.get(base_num, UNKNOWN), off)


def _through(base, off):
    """A load from `base` + `off`. An `add` is folded into the offset: an address in the screen's name-buffer tail
    is the app's own, but a load from it at some further offset lands wherever that offset points, which may well be
    a field of the game's -- an earlier version of this scan took it for the app's and reported six false hits."""
    if isinstance(base, tuple) and base[0] == 'add':
        return _through(base[1], off + base[2])
    if isinstance(base, tuple) and base[0] == 'gval' and not settable(base):
        return UNKNOWN                     # a constant pointer: what it points at is the game's
    if base == IN_X0:
        if off == 0:
            return VT
        # A word of the screen inside the spare tail of its name buffer is one the app wrote, so it is settable;
        # anywhere else is a field the game owns.
        if NAME_TAIL[0] <= off <= NAME_TAIL[1] - 8:
            return ('free', ('tail', off))
        return ('field', off)
    if base == VT:
        return ('free', off) if off >= VT_FREE else ('slot', off)
    if isinstance(base, tuple) and base[0] == 'page':
        return ('gval', base[1] + off)     # the global's own value
    if isinstance(base, tuple) and base[0] == 'global':
        return ('gval', base[1] + off)
    if settable(base):
        return ('deref', base, off)        # the app chose what that pointer points at
    return UNKNOWN


def _forget(md, regs, ops, how_many):
    for o in ops[:how_many]:
        if o.type == ARM64_OP_REG:
            d = _num(md, o.reg)
            if isinstance(d, int):
                regs[d] = UNKNOWN


def outcomes(start, md, img, cap=16):
    """Every (kind, target, x0, x1) the app can bring about by entering the function at `start` with x0 = the screen
    and x1 = the game's context. A branch on a word the app sets is taken both ways, because the app picks the value;
    a branch on anything else ends that path, as does a store anywhere but the stack."""
    out, seen = [], set()
    stack = [(start, _start_regs(), 0, 0)]
    while stack and len(out) < cap:
        pc, regs, n, hops = stack.pop()
        key = (pc, n)
        if key in seen or n >= MAX_INS or hops > MAX_HOPS or pc + 4 > xref.TEXT_END:
            continue
        seen.add(key)
        ins = list(md.disasm(img[pc:pc + 4], pc))
        if not ins:
            continue
        i = ins[0]
        m, ops = i.mnemonic, i.operands
        if m in ('b', 'br', 'bl', 'blr'):
            tgt = ('imm', ops[0].imm) if m in ('b', 'bl') else regs.get(_num(md, ops[0].reg), UNKNOWN)
            out.append((m, tgt, regs[0], regs[1]))
            if m == 'b':                   # a thunk that adjusts its arguments and jumps on: follow it
                stack.append((ops[0].imm, regs, n + 1, hops + 1))
            continue
        if m == 'ret' or m.startswith('b.'):
            continue                       # a return, or a test on the flags the scan does not model
        if m in ('cbz', 'cbnz', 'tbz', 'tbnz'):
            tested = regs.get(_num(md, ops[0].reg), UNKNOWN)
            if not settable(tested):
                continue                   # the app cannot choose which way this goes
            stack.append((ops[-1].imm, regs, n + 1, hops + 1))
            stack.append((pc + 4, regs, n + 1, hops))
            continue
        r = dict(regs)
        if m.startswith('st'):
            mem = next((o.mem for o in ops if o.type == ARM64_OP_MEM), None)
            if mem is None or regs.get(_num(md, mem.base), UNKNOWN) != SP:
                continue                   # it writes somewhere of the game's
        elif m in ('ldr', 'ldur') and len(ops) == 2 and ops[1].type == ARM64_OP_MEM:
            mem = ops[1].mem
            d = _num(md, ops[0].reg)
            if isinstance(d, int):
                r[d] = UNKNOWN if mem.index else _load(regs, _num(md, mem.base), mem.disp, _wide(md, ops[0].reg))
        elif m in ('ldp', 'ldnp') and len(ops) == 3 and ops[2].type == ARM64_OP_MEM:
            mem = ops[2].mem
            wide = _wide(md, ops[0].reg)
            for k in (0, 1):
                d = _num(md, ops[k].reg)
                if isinstance(d, int):
                    r[d] = UNKNOWN if mem.index else _load(
                        regs, _num(md, mem.base), mem.disp + k * (8 if wide else 4), wide)
        elif m == 'adrp' and len(ops) == 2 and ops[1].type == ARM64_OP_IMM:
            d = _num(md, ops[0].reg)
            if isinstance(d, int):
                r[d] = ('page', ops[1].imm)
        elif m == 'adr' and len(ops) == 2 and ops[1].type == ARM64_OP_IMM:
            d = _num(md, ops[0].reg)
            if isinstance(d, int):
                r[d] = ('global', ops[1].imm)
        elif m == 'add' and len(ops) == 3 and ops[2].type == ARM64_OP_IMM:
            base = regs.get(_num(md, ops[1].reg), UNKNOWN)
            d = _num(md, ops[0].reg)
            if isinstance(d, int):
                if isinstance(base, tuple) and base[0] in ('page', 'global'):
                    r[d] = ('global', base[1] + ops[2].imm)
                elif base in (IN_X0, VT) or settable(base):
                    r[d] = ('add', base, ops[2].imm)
                else:
                    r[d] = UNKNOWN
        elif m == 'mov' and len(ops) == 2 and ops[1].type == ARM64_OP_REG:
            d = _num(md, ops[0].reg)
            if isinstance(d, int):
                r[d] = regs.get(_num(md, ops[1].reg), UNKNOWN)
        elif m == 'nop':
            pass
        else:
            _forget(md, r, ops, 2 if m.startswith(('ldp', 'ldn')) else 1)
        r.pop('zr', None)
        stack.append((pc + 4, r, n + 1, hops))
    return out


def judge(got):
    """(fit, why) for one outcome. fit is 'yes' when the copied vtable alone drives it, 'field' when it would need a
    field of the screen written, None when x1 is no good; why is the reason, which the tally counts."""
    kind, tgt, x0, x1 = got
    if not settable(tgt):
        return None, None                  # the app cannot aim this call at all
    if not (x0 == IN_X0 or settable(x0)):
        return None, None
    if x1 == IN_X1:
        return None, 'x1 untouched (the game per-frame context)'
    if settable(x1) and x1 == tgt:
        return None, 'x1 is the call target itself'
    if ours(x1):
        return 'yes', 'x1 an address of the app own'
    if isinstance(x1, tuple) and x1[0] == 'field':
        return 'field', 'x1 from a screen field the game owns'
    if isinstance(x1, tuple) and x1[0] == 'add' and x1[1] == IN_X0:
        return 'field', 'x1 = screen + an offset outside the name buffer tail'
    return None, 'x1 something else'


# --- the self-test -----------------------------------------------------------------------------------------------
LDR_X8_X0 = 0xF9400008                                                   # ldr x8, [x0]
LDR_X9_X8_98 = 0xF9400000 | (0x13 << 10) | (8 << 5) | 9                  # ldr x9, [x8, #0x98]
LDR_X1_X8_A0 = 0xF9400000 | (0x14 << 10) | (8 << 5) | 1                  # ldr x1, [x8, #0xa0]
LDR_X1_X8_10 = 0xF9400000 | (0x02 << 10) | (8 << 5) | 1                  # ldr x1, [x8, #0x10]  (a real slot)
LDP_X9_X1_X8_98 = 0xA9400000 | (0x13 << 15) | (1 << 10) | (8 << 5) | 9   # ldp x9, x1, [x8, #0x98]
ADD_X1_X0_40 = 0x91000000 | (0x40 << 10) | 1                             # add x1, x0, #0x40
ADD_X1_X0_90 = 0x91000000 | (0x90 << 10) | 1                             # add x1, x0, #0x90
ADD_X1_X0_20 = 0x91000000 | (0x20 << 10) | 1                             # add x1, x0, #0x20 (a field, not the tail)
ADD_X1_X0_C8 = 0x91000000 | (0xc8 << 10) | 1                             # add x1, x0, #0xc8 (in the tail)
LDR_X0_X1_80 = 0xF9400000 | (0x10 << 10) | (1 << 5) | 0                  # ldr x0, [x1, #0x80]
LDR_X9_X0_C8 = 0xF9400000 | (0x19 << 10) | (0 << 5) | 9                  # ldr x9, [x0, #0xc8] (the tail)
LDR_X1_X0_D0 = 0xF9400000 | (0x1a << 10) | (0 << 5) | 1                  # ldr x1, [x0, #0xd0] (the tail)
BR_X9 = 0xD61F0120                                                       # br x9
BR_X1 = 0xD61F0020                                                       # br x1
B_PLUS_8 = 0x14000002                                                    # b .+8
CBZ_X9_PLUS_8 = 0xB4000000 | (2 << 5) | 9                                # cbz x9, .+8
RET = 0xD65F03C0
G_DATA = 0x3a75ce0        # a global in .bss, for the self-test: the app could write it
G_RODATA = 0x2c353f2      # a string constant, which it could not


def _adrp(rd, target, pc):
    d = ((target & ~0xFFF) - (pc & ~0xFFF)) >> 12
    return 0x90000000 | ((d & 3) << 29) | (((d >> 2) & 0x7FFFF) << 5) | rd


def _ldr(rt, rn, off):
    return 0xF9400000 | ((off // 8) << 10) | (rn << 5) | rt


def _addi(rd, rn, imm):
    return 0x91000000 | (imm << 10) | (rn << 5) | rd


def _ldp(rt, rt2, rn, off):
    return 0xA9400000 | (((off // 8) & 0x7F) << 15) | (rt2 << 10) | (rn << 5) | rt


def _global_pair(at):
    """adrp/ldr the call target out of a writable global, and take x1 as the address of the next one."""
    return [_adrp(8, G_DATA, at), _ldr(9, 8, G_DATA & 0xFFF), _adrp(1, G_DATA + 8, at + 8),
            _addi(1, 1, (G_DATA + 8) & 0xFFF), BR_X9]


def _global_ldp(at):
    """The pair loaded at once from a global the app can write."""
    return [_adrp(8, G_DATA, at), _addi(8, 8, G_DATA & 0xFFF), _ldp(9, 1, 8, 0x10), BR_X9]


def _rodata_arg(at):
    """x1 pointed at a constant of the game's: the app cannot write there, so this is no good."""
    return [LDR_X8_X0, LDR_X9_X8_98, _adrp(1, G_RODATA, at + 8), _addi(1, 1, G_RODATA & 0xFFF), BR_X9]


CASES = [
    ('the target and x1 from two free words', [LDR_X8_X0, LDR_X9_X8_98, LDR_X1_X8_A0, BR_X9], 'yes'),
    ('ldp gives the pair at once', [LDR_X8_X0, LDP_X9_X1_X8_98, BR_X9], 'yes'),
    ('x1 = the screen name holder', [LDR_X8_X0, LDR_X9_X8_98, ADD_X1_X0_40, BR_X9], 'yes'),
    ('x1 in the name buffer tail', [LDR_X8_X0, LDR_X9_X8_98, ADD_X1_X0_90, BR_X9], 'yes'),
    ('a thunk that adjusts then jumps on', [ADD_X1_X0_40, B_PLUS_8, RET, LDR_X8_X0, LDR_X9_X8_98, BR_X9], 'yes'),
    ('a null check on a word the app sets', [LDR_X8_X0, LDR_X9_X8_98, CBZ_X9_PLUS_8, RET, LDR_X1_X8_A0, BR_X9],
     'yes'),
    ('x1 = a screen field, not the tail', [LDR_X8_X0, LDR_X9_X8_98, ADD_X1_X0_20, BR_X9], 'field'),
    ('the target and x1 from two words of the name buffer tail',
     [LDR_X9_X0_C8, LDR_X1_X0_D0, BR_X9], 'yes'),
    ('the target and x1 from a writable global', _global_pair, 'yes'),
    ('a global pair loaded at once', _global_ldp, 'yes'),
    ('x1 pointed at a constant of the game', _rodata_arg, None),
    ('a load through the tail lands in a field',
     [LDR_X8_X0, LDR_X9_X8_98, ADD_X1_X0_C8, LDR_X0_X1_80, BR_X9], None),
    ('x1 from a real slot: a method pointer of the game', [LDR_X8_X0, LDR_X9_X8_98, LDR_X1_X8_10, BR_X9], None),
    ('x1 left as the game context', [LDR_X8_X0, LDR_X9_X8_98, BR_X9], None),
    ('the target is a real slot', [LDR_X8_X0, LDR_X1_X8_10, BR_X1], None),
    ('the target and x1 are the same word', [LDR_X8_X0, LDR_X1_X8_A0, BR_X1], None),
]
AT = 0x1000


def selftest():
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    bad = 0
    for name, words, want in CASES:
        if callable(words):
            words = words(AT)
        code = b'\0' * AT + b''.join(struct.pack('<I', w) for w in words)
        fits = [judge(o)[0] for o in outcomes(AT, md, code)]
        fit = 'yes' if 'yes' in fits else ('field' if 'field' in fits else None)
        bad += fit != want
        print('  %-5s %-52s -> %s (wanted %s)' % ('ok' if fit == want else 'WRONG', name, fit, want))
    print('self-test: %s' % ('no problems' if not bad else '%d WRONG' % bad))
    return bad


def starts(recomp):
    """Every function start of the recomp's lift: its own seeds plus the image's BL targets."""
    sys.path.insert(0, os.path.join(recomp, 'recomp'))
    import module as M                                   # noqa: E402  (the recomp's own)
    mod = M.Module('main', os.path.join(recomp, 'exefs', 'main'), base=0)
    w = xref.INS
    bl = np.nonzero((w & 0xFC000000) == 0x94000000)[0]
    imm = (w[bl] & 0x03FFFFFF).astype(np.int64)
    imm = np.where(imm >= 1 << 25, imm - (1 << 26), imm)
    return set(mod.seeds()), set(((bl.astype(np.int64) + imm) * 4).tolist())


def main():
    recomp, limit, only = None, 40, False
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == '--recomp':
            recomp = args.pop(0)
        elif a == '--limit':
            limit = int(args.pop(0))
        elif a == '--selftest':
            only = True
        else:
            raise SystemExit('unknown argument %r' % a)
    print('self-test (shapes the scan must find, and shapes it must refuse):')
    if selftest() or only:
        return
    if not recomp or not os.path.isfile(os.path.join(recomp, 'exefs', 'main')):
        raise SystemExit('give the recomp folder with --recomp FOLDER (it needs its exefs/main and recomp/)')
    seeds, bl_tgt = starts(recomp)
    print()
    print('function starts: %d seeds (recomp/module.py), %d BL targets' % (len(seeds), len(bl_tgt)))
    print('the travel call %#x: a seed %s, a BL target %s' % (TRAVEL, TRAVEL in seeds, TRAVEL in bl_tgt))
    img = xref.IMG
    md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    md.detail = True
    best, field, tally = [], [], {}
    for f in sorted(seeds | bl_tgt):
        if f + 4 * MAX_INS > xref.TEXT_END:
            continue
        for got in outcomes(f, md, img):
            fit, why = judge(got)
            if why is None:
                continue
            tally[why] = tally.get(why, 0) + 1
            if fit == 'yes':
                best.append((f, got, why))
            elif fit == 'field':
                field.append((f, got, why))
    print()
    print('%d entries end in a branch the app can aim with x0 the helper. What each leaves in x1:' % sum(tally.values()))
    for k, n in sorted(tally.items(), key=lambda kv: -kv[1]):
        print('  %6d  %s' % (n, k))
    print()
    print('%d forwarders the copied vtable alone can drive:' % len(best))
    for f, got, why in best[:limit]:
        print('  main+%#x  %s  (%s)  seed=%s bl=%s' % (f, got[0], why, f in seeds, f in bl_tgt))
        for i in md.disasm(img[f:f + 4 * MAX_INS], f):
            print('      %#x  %s %s' % (i.address, i.mnemonic, i.op_str))
            if i.mnemonic in ('b', 'br', 'bl', 'blr', 'ret'):
                break
    print()
    print('%d that would need a field of the screen written (listed only to be weighed):' % len(field))
    for f, got, why in field[:limit]:
        print('  main+%#x  %s  (%s)  seed=%s bl=%s' % (f, got[0], why, f in seeds, f in bl_tgt))


if __name__ == '__main__':
    main()
