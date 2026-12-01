"""Checks that the fast-travel forwarder scan (spike/travel_forwarder.py) still finds the shapes it must find and
still refuses the ones it must refuse. The scan's whole worth is its answer when it finds nothing, and three times
now that answer was wrong because the scan could not see a shape: `ldp`, a thunk that adjusts an argument and jumps
on, a word of the screen's own spare buffer, a load *through* such an address (which produced hits that were not),
and finally globals, whose absence hid every `if (g_fn) g_fn(this, g_arg)` in the game and nearly ended route A
(docs/RESEARCH.md "Fast travel from the app (route A)", gate 2). Each of those is a case in the scan's own list, so
this check is what keeps them honest.

The scan reads the decompressed main (cache/work/main.bin) at import; without it there is nothing to check and this
is skipped. No game has to run and nothing is written.

  test_travelscan.py     runs the scan's self-test; exit code 1 if a case is wrong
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

import travel_forwarder  # noqa: E402

bad = travel_forwarder.selftest()
# Every case must be right, and the list must still hold the ones that were wrong before: a case quietly dropped
# would make this pass while the scan went blind again.
names = [c[0] for c in travel_forwarder.CASES]
want = ['ldp gives the pair at once',
        'a thunk that adjusts then jumps on',
        'the target and x1 from two words of the name buffer tail',
        'a load through the tail lands in a field',
        'the target and x1 from a writable global',
        'x1 pointed at a constant of the game']
missing = [n for n in want if n not in names]
if missing:
    print('FAIL  the self-test has lost cases: %s' % missing)
    bad += len(missing)
print('%s' % ('no problems' if not bad else '%d wrong' % bad))
raise SystemExit(1 if bad else 0)
