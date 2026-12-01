"""Gate 2 of fast travel route A (docs/RESEARCH.md "Fast travel from the app (route A)"): find the game's own
forwarder that turns the per-frame call on UI screen 0x20's vtable slot 7 into `main+0x1fd1700(helper, &name)`.
Offline, reads only: nothing is written and the game need not be running.

Gate 1 settled the call: the screen manager's job main+0xea5ed0 calls `screen->vtable[7](screen, context)` every
frame for screen 0x20, and that slot is a bare `ret`. The app's copy of the vtable puts a forwarder there, so a
candidate is called with x0 = screen 0x20 and x1 = the game's own per-frame context, and must end in a branch to
`1fd1700` with x0 = the screen and x1 = a pointer to its name holder (screen+0x40, a {char*, capacity} pair, which
`1fd1700` reads with `ldr x2, [x1]`).

What the app can control at that moment, and so what the forwarder may read its values from:
  - `[x0]` is the copied vtable: the app writes every word of it. The 19 real slots must stay as they are (the game
    calls them), so only offset 0x98 and up is free. A word loaded from there is any value the app likes.
  - `x0 + imm` is a known address (the screen's own), so `add x1, x0, #0x40` is the name holder exactly.
  - a field of the screen itself is NOT used: the game owns those, and `1fd147c` writes +0x18..+0x3f during the
    travel. A candidate that needs one is reported apart, not chosen.
Every address the app writes as a code pointer must be a function start of the recomp's lift, or `rt_dispatch_lookup`
returns NULL and the game dies. The starts are computed by the recomp's own code (recomp/module.py seeds, the rule
in recomp/gen.py), so a candidate that passes here is a start in every recomp build of this game.

  travel_forwarder.py [--recomp FOLDER] [--limit N]    the candidates, best first
"""
import os
import pickle
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import numpy as np                                      # noqa: E402
from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs     # noqa: E402

import totkfmt as t                                     # noqa: E402
import xref                                             # noqa: E402

TRAVEL = 0x1fd1700      # the travel call, 1fd1700(helper, &name)
SCREEN20_VT = 0x36d8f38  # UI screen 0x20's vtable: 19 real slots, so 0x98 and up is the app's own space
VT_FREE = 19 * 8        # the first offset in the copied vtable the game never calls
NAME_HOLDER = 0x40      # screen+0x40: the {char*, capacity} pair 1fd1700 takes as x1
# The screen's own name buffer runs from +0x4c for 256 bytes (its constructor, main+0xd15e54, sets +0x40 to +0x4c and
# +0x48 to 0x100). The travel name is about twenty bytes, so the tail of that buffer is the app's to use: a holder of
# its own ({char*} pointing at the name) can sit there, which lets a forwarder take x1 from `add x1, x0, #imm` or
# from a word of the screen at such an offset. Below the start of the tail nothing may be written.
SPARE = (0x8c, 0x144)
MAX_INS = 24            # a forwarder is short; anything longer is doing work of its own

# What a register holds, as far as the app is concerned.
UNKNOWN = ('?',)
IN_X0 = ('x0',)         # the screen itself
IN_X1 = ('x1',)         # the game's per-frame context: not ours
VT = ('vt',)            # [x0], the copied vtable: its address, known to the app
# a word the app wrote into the copied vtable at 0x98 or above is ('free', offset): any value it likes,
# and two different offsets are two values, which is what lets one hold the call target and another x1.


def controlled(v):
    """Can the app make this register hold exactly what it wants? A word of the copied vtable at 0x98 or above is
    one; so is anything read through such a word, because the app chooses where it points (its own holder in the
    screen's name-buffer tail), and so on down the chain."""
    return isinstance(v, tuple) and v[0] in ('free', 'deref')


def known(v):
    """Is this a value the app knows without controlling it (so it can plan around it)?"""
    return v in (IN_X0, VT) or (isinstance(v, tuple) and v[0] == 'add')


def _regs():
    r = {'x%d' % i: UNKNOWN for i in range(31)}
    r.update({'w%d' % i: UNKNOWN for i in range(31)})
    r['x0'], r['w0'] = IN_X0, UNKNOWN
    r['x1'], r['w1'] = IN_X1, UNKNOWN
    r['xzr'] = r['wzr'] = ('imm', 0)
    r['sp'] = ('sp',)
    return r


def _x(name):
    return 'x' + name[1:] if name[0] == 'w' else name


def walk(start, md, img):
    """Run the function at `start` as far as its first branch, tracking what the app controls. Returns
    (kind, target, x0, x1) at that branch, or None if it does something the scan does not model."""
    r = _regs()
    code = img[start:start + 4 * MAX_INS]
    for i in md.disasm(code, start):
        m, ops = i.mnemonic, [o.strip() for o in i.op_str.split(',')]
        if m in ('b', 'br'):
            tgt = ('imm', int(ops[0].lstrip('#'), 16)) if m == 'b' else r.get(_x(ops[0]), UNKNOWN)
            return m, tgt, r['x0'], r['x1']
        if m in ('bl', 'blr'):
            tgt = ('imm', int(ops[0].lstrip('#'), 16)) if m == 'bl' else r.get(_x(ops[0]), UNKNOWN)
            return m, tgt, r['x0'], r['x1']
        if m == 'ret' or m.startswith('b.') or m in ('cbz', 'cbnz', 'tbz', 'tbnz'):
            return None           # a branch of its own: not a plain forwarder
        if m.startswith('st'):
            inside = i.op_str[i.op_str.index('[') + 1:i.op_str.rindex(']')] if '[' in i.op_str else ''
            if r.get(inside.split(',')[0].strip(), UNKNOWN) != ('sp',):
                return None       # it writes somewhere of the game's: the app will not have it do that
            continue              # a stack prologue is fine
        if m in ('msr', 'svc', 'brk'):
            return None
        if m == 'nop':
            continue
        if m == 'ldr' and '[' in i.op_str and ']' in i.op_str and not i.op_str.rstrip().endswith('!'):
            inside = i.op_str[i.op_str.index('[') + 1:i.op_str.rindex(']')]
            parts = [q.strip() for q in inside.split(',')]
            if len(parts) > 2 or (len(parts) == 2 and not parts[1].startswith('#')):
                r[_x(ops[0])] = UNKNOWN          # an indexed load: not modelled
                continue
            base = r.get(parts[0], UNKNOWN)
            off = int(parts[1].lstrip('#'), 16) if len(parts) == 2 else 0
            if ops[0][0] == 'w':
                r[_x(ops[0])] = UNKNOWN          # 32 bits: it cannot carry an address
            elif base == IN_X0 and off == 0:
                r[_x(ops[0])] = VT               # the copied vtable's address
            elif base == VT and off >= VT_FREE:
                r[_x(ops[0])] = ('free', off)    # a word the app wrote there
            elif base == VT:
                r[_x(ops[0])] = ('slot', off)    # a real slot: the game's own method, not the app's to set
            elif base == IN_X0:
                r[_x(ops[0])] = ('field', off)   # a field of the screen: the game owns it
            elif controlled(base):
                r[_x(ops[0])] = ('deref', base, off)   # the app chose what that pointer points at
            else:
                r[_x(ops[0])] = UNKNOWN
            continue
        if m == 'add' and len(ops) == 3 and ops[2].startswith('#'):
            base = r.get(ops[1], UNKNOWN)
            off = int(ops[2].lstrip('#'), 16)
            r[_x(ops[0])] = ('add', base, off) if base in (IN_X0, VT) or controlled(base) else UNKNOWN
            continue
        if m == 'mov' and len(ops) == 2:
            r[_x(ops[0])] = r.get(ops[1], UNKNOWN) if ops[1] in r else UNKNOWN
            continue
        if ops:
            r[_x(ops[0])] = UNKNOWN              # anything else: the register is no longer known
    return None


def starts(recomp):
    """Every function start of the recomp's lift, from the recomp's own code (recomp/module.py seeds), so that a
    candidate is a start in every build. BL targets are starts too (recomp/gen.py) and are added from the image."""
    sys.path.insert(0, os.path.join(recomp, 'recomp'))
    import module as M                                   # noqa: E402  (the recomp's own)
    mod = M.Module('main', os.path.join(recomp, 'exefs', 'main'), base=0)
    seeds = set(mod.seeds())
    w = xref.INS
    bl = np.nonzero((w & 0xFC000000) == 0x94000000)[0]
    imm = (w[bl] & 0x03FFFFFF).astype(np.int64)
    imm = np.where(imm >= 1 << 25, imm - (1 << 26), imm)
    bl_tgt = set(((bl.astype(np.int64) + imm) * 4).tolist())
    return seeds, bl_tgt


def main():
    recomp, limit = None, 40
    args = sys.argv[1:]
    while args:
        a = args.pop(0)
        if a == '--recomp':
            recomp = args.pop(0)
        elif a == '--limit':
            limit = int(args.pop(0))
    if recomp is None:
        for e in t.game_exes() if hasattr(t, 'game_exes') else []:
            pass
        recomp = (t.load_config() or {}).get('game_root')
    if not recomp or not os.path.isfile(os.path.join(recomp, 'exefs', 'main')):
        raise SystemExit('give the recomp folder with --recomp FOLDER (it needs its exefs/main and recomp/)')
    seeds, bl_tgt = starts(recomp)
    print('function starts: %d seeds (recomp/module.py), %d BL targets' % (len(seeds), len(bl_tgt)))
    print('the travel call %#x: a seed %s, a BL target %s' % (TRAVEL, TRAVEL in seeds, TRAVEL in bl_tgt))
    img, md = xref.IMG, Cs(CS_ARCH_ARM64, CS_MODE_ARM)
    cands = sorted(seeds | bl_tgt)
    best, field, tally = [], [], {}
    for f in cands:
        if f + 4 * MAX_INS > xref.TEXT_END:
            continue
        got = walk(f, md, img)
        if not got:
            continue
        kind, tgt, x0, x1 = got
        if not controlled(tgt):
            continue                                   # the app must put 1fd1700 there itself
        if not (x0 == IN_X0 or controlled(x0)):
            continue                                   # x0 must be the helper
        # What such a forwarder leaves in x1 is the whole question, so count every answer it gives.
        if x1 == IN_X1:
            k = 'x1 untouched (the game per-frame context)'
        elif controlled(x1) and x1 == tgt:
            k = 'x1 is the call target itself'
        elif controlled(x1):
            k = 'x1 a word of the app own, apart from the target'
        elif isinstance(x1, tuple) and x1[0] == 'add' and x1[1] == IN_X0:
            k = 'x1 = screen + %#x' % x1[2]
        elif isinstance(x1, tuple) and x1[0] == 'field':
            k = 'x1 from the screen field +%#x' % x1[1]
        else:
            k = 'x1 something else'
        tally[k] = tally.get(k, 0) + 1
        if controlled(x0) and x0 == tgt:
            continue                                   # the same word cannot be both the target and the helper
        row = (f, kind, x0, x1, f in seeds, f in bl_tgt)
        spare = SPARE[0] <= (x1[-1] if isinstance(x1, tuple) and len(x1) > 1 else -1) < SPARE[1]
        if (controlled(x1) and x1 != tgt) or x1 == ('add', IN_X0, NAME_HOLDER):
            best.append(row)
        elif isinstance(x1, tuple) and x1[0] in ('add', 'field') and spare:
            field.append(row)     # x1 lands in the screen's own name-buffer tail, which the app may use
        elif isinstance(x1, tuple) and x1[0] == 'field':
            field.append(row)     # x1 comes from a field the game owns: listed only to be weighed
    print()
    print('%d function starts reach a branch the app can aim, with x0 the helper. What each leaves in x1:' % sum(tally.values()))
    for k, n in sorted(tally.items(), key=lambda kv: -kv[1]):
        print('  %6d  %s' % (n, k))
    print()
    print('%d forwarders the app can drive with the copied vtable alone:' % len(best))
    for f, kind, x0, x1, sd, bt in best[:limit]:
        print('  main+%#x  %s  x0=%s x1=%s  seed=%s bl=%s' % (f, kind, x0, x1, sd, bt))
        for i in md.disasm(img[f:f + 4 * MAX_INS], f):
            print('      %#x  %s %s' % (i.address, i.mnemonic, i.op_str))
            if i.mnemonic in ('b', 'br', 'bl', 'blr'):
                break
    print()
    print('%d more that would need a field of the screen written (not chosen; listed to be weighed)' % len(field))
    for f, kind, x0, x1, sd, bt in field[:10]:
        print('  main+%#x  %s  x0=%s x1=%s  seed=%s bl=%s' % (f, kind, x0, x1, sd, bt))


if __name__ == '__main__':
    main()
