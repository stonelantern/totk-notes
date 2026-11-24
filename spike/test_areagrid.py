"""Checks app/areagrid.py on a made-up grid: the layer by height, the lookup, what is not ready, and the ways loading
fails. No game has to run, and nothing is read from disk but the real app/areas.py module's import.

  test_areagrid.py     runs every check; exit code 1 if one fails
"""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

import areagrid  # noqa: E402

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


class FakeAreas:
    """A grid that names by layer and by the side of x = 0."""

    def at(self, layer, x, z):
        if not (-6000 <= x < 6000 and -5000 <= z < 5000):
            return None
        return f"{layer} {'east' if x >= 0 else 'west'}"


def ready(areas=None):
    g = areagrid.AreaGrid.__new__(areagrid.AreaGrid)
    g.status, g.why, g.areas, g.named = 'ready', '', areas or FakeAreas(), None
    return g


check('layer: ground', areagrid.layer_of([0, 126, 0]) == 'surface')
check('layer: just under the sky', areagrid.layer_of([0, 949.9, 0]) == 'surface')
check('layer: sky from 950', areagrid.layer_of([0, 950, 0]) == 'sky')
check('layer: just above the Depths', areagrid.layer_of([0, -149.9, 0]) == 'surface')
check('layer: Depths under -150', areagrid.layer_of([0, -150.1, 0]) == 'depths')

g = ready()
check('surface, east', g.at([10, 100, 20]) == 'surface east', g.at([10, 100, 20]))
check('sky, west', g.at([-10, 1500, 20]) == 'sky west')
check('depths', g.at([5, -400, 5]) == 'depths east')
check('outside the map is no name', g.at([7000, 100, 0]) is None)
check('the last name is kept for the report', g.named == 'depths east' or g.named == 'sky west', g.named)
check('no position, no name', g.at(None) is None)
g.status = 'preparing'
check('not ready, no name', g.at([10, 100, 20]) is None)
check('the report says the state', 'preparing' in g.report()[0], g.report())

# Loading: no folder is unsupported with a reason; a folder that fails says what failed.
g = areagrid.AreaGrid(None)
time.sleep(0.3)
check('no folder: unsupported with a reason', g.status == 'unsupported' and 'folder' in g.why, (g.status, g.why))
check('and says so in the report', 'unsupported' in g.report()[0])
g = areagrid.AreaGrid(os.path.join(HERE, 'no such folder'))
for _ in range(50):
    if g.status != 'preparing':
        break
    time.sleep(0.1)
check('a folder with no game files: unsupported with the error named', g.status == 'unsupported' and g.why, (g.status, g.why))
check('and gives no name', g.at([0, 100, 0]) is None)

print(f'\n{len(FAILED)} check(s) failed' if FAILED else '\nno problems')
sys.exit(1 if FAILED else 0)
