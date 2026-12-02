"""Checks that the fast-travel forwarder scan (spike/travel_forwarder.py) still finds the shapes it must find and
still refuses the ones it must refuse. The scan's whole worth is its answer when it finds nothing, and three times
that answer was wrong because the scan could not see a shape: `ldp`, a thunk that adjusts an argument and jumps on,
a word of the screen's own spare buffer, a load *through* such an address (which produced hits that were not), and
finally globals, whose absence hid every `if (g_fn) g_fn(this, g_arg)` in the game and nearly ended route A
(docs/RESEARCH.md "Fast travel from the app (route A)", gate 2).

The verdict each shape must get is written out here, from what the shape does, and not read from the scan's own case
list: an earlier version of this check only confirmed that the scan agreed with itself, so a flipped expectation in
the scan passed (audit, 2026-12-02). The scan's assembled sequences are used; its judgement of them is what is
checked.

The scan reads the decompressed main (cache/work/main.bin) at import; without it there is nothing to check and this
is skipped. No game has to run and nothing is written.

  test_travelscan.py     runs the check; exit code 1 if a shape is judged wrong
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

MAIN = os.path.join(HERE, '..', 'cache', 'work', 'main.bin')

if not os.path.exists(MAIN):
    print('SKIP  the decompressed main is not built (cache/work/main.bin)')
    raise SystemExit(0)

import struct                                          # noqa: E402

from capstone import CS_ARCH_ARM64, CS_MODE_ARM, Cs    # noqa: E402

import travel_forwarder as T                           # noqa: E402

# What each shape must be judged, and why, independently of the scan's own list.
#   yes    the copied vtable alone can drive it: a target the app sets and an x1 whose first word the app wrote
#   field  it would need a field of the screen the game owns
#   None   not usable
MUST = {
    'the target and x1 from two free words': 'yes',            # two different words the app writes
    'ldp gives the pair at once': 'yes',                       # the same, loaded as a pair (missed once)
    'x1 = the screen name holder': 'yes',                      # screen+0x40, the pair 1fd1700 takes
    'x1 in the name buffer tail': 'yes',                       # an address in the spare tail
    'a thunk that adjusts then jumps on': 'yes',               # missed once: the walk stopped at the jump
    'a null check on a word the app sets': 'yes',              # the app picks the branch; missed once
    'x1 = a screen field, not the tail': 'field',              # the game's own field
    'the target and x1 from two words of the name buffer tail': 'yes',
    'the target and x1 from a writable global': 'yes',         # missed once: no notion of a global
    'a global pair loaded at once': 'yes',
    'x1 pointed at a constant of the game': None,              # rodata: the app cannot write there
    'a load through the tail lands in a field': None,          # six false hits once came from this
    'x1 from a real slot: a method pointer of the game': None,
    'x1 left as the game context': None,                       # the game's own per-frame context
    'the target is a real slot': None,                         # a method of the game's, not the app's to aim
    'the target and x1 are the same word': None,               # the call would be handed its own address
}

md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
md.detail = True
bad = 0
seen = set()
for name, words, _ in T.CASES:
    seen.add(name)
    if name not in MUST:
        print('FAIL  a shape this check has no verdict for: %r (write down what it must be)' % name)
        bad += 1
        continue
    if callable(words):
        words = words(T.AT)
    code = b'\0' * T.AT + b''.join(struct.pack('<I', w) for w in words)
    fits = [T.judge(o)[0] for o in T.outcomes(T.AT, md, code)]
    got = 'yes' if 'yes' in fits else ('field' if 'field' in fits else None)
    ok = got == MUST[name]
    bad += not ok
    print('%-5s %-58s %s%s' % ('ok' if ok else 'FAIL', name, got, '' if ok else ' (must be %s)' % MUST[name]))
for name in sorted(set(MUST) - seen):
    # a case quietly dropped from the scan would let it go blind again while this still said ok
    print('FAIL  the scan has lost a shape it must be checked on: %r' % name)
    bad += 1
print('\n' + ('no problems' if not bad else '%d wrong' % bad))
raise SystemExit(1 if bad else 0)
