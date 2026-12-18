"""Checks the pins read from a save (savestate.SaveState.pins), which the page shows while the game does not run (the
player's list of 2026-11-30, 11: no pin showed without the game): a made-up save with two of the six places holding a
pin (the others Invalid, with the leftover places a removed pin keeps, as real saves have them) gives those two, each
in the live reading's form (mapmarks.marks_sample: pos [x, z], y, layer, colour 0 Red ... 5 LightBlue) without a slot,
its layer worked out from its own height and place (mapmarks.pin_layer, called with y, x, z).

  test_savepins.py          runs every check; exit code 1 if one fails
"""
from testkit import check, done, patched, save_bytes
import server  # noqa: F401  (puts app/ on the path)
import mapmarks  # noqa: E402
import save as S  # noqa: E402
import savefields  # noqa: E402
import savestate  # noqa: E402

# The pin colours' enum, as the game's data list has it (EnumArray 459450946): its values are the hashes of these names.
NAMES = ['Invalid', 'Red', 'Blue', 'Yellow', 'Green', 'Purple', 'LightBlue']
VALUES = [savefields.h(n) for n in NAMES]


def main():
    check("'Invalid' hashes as the game's saves hold it (2117934662 in this PC's six slots, 2026-12-18)",
          VALUES[0] == 2117934662, VALUES[0])
    places = [(-251.0, 442.9, -1103.2), (1042.0, 151.4, -1278.7), (1407.0, 129.6, -924.3),
              (10.0, 20.0, 30.0), (1409.8, 129.4, -924.5), (243.0, 1548.1, 818.9)]
    colours = [VALUES[0], VALUES[1], VALUES[0], VALUES[6], VALUES[0], VALUES[0]]
    sv = S.Save(save_bytes({'EnumArray': {savefields.PIN_ENUM: colours}, 'Vector3Array': {savefields.PIN_POS: places}}))
    st = type('State', (), {'enum_array': {savefields.PIN_ENUM: {'Hash': savefields.PIN_ENUM, 'Values': VALUES,
                                                                 'RawValues': NAMES}}})()
    asked = []

    def layer(y, x=None, z=None):
        asked.append((y, x, z))
        return 'sky' if y >= 950 else 'surface'
    with patched(mapmarks, pin_layer=layer):
        got = savestate.SaveState.pins(st, sv)
    # (the made-up save's floats are 32-bit, as the game's: compared after rounding to the save's precision)
    want = [{'pos': [1042.0, -1278.7], 'y': 151.4, 'layer': 'surface', 'colour': 0},
            {'pos': [10.0, 30.0], 'y': 20.0, 'layer': 'surface', 'colour': 5}]
    rounded = [dict(p, pos=[round(c, 2) for c in p['pos']], y=round(p['y'], 2)) for p in got]
    check('the two pins placed, in their places\' order, Invalid ones left out', rounded == want, rounded)
    check('... with no slot (removed in the game, not in a save)', all('slot' not in p for p in got))
    check('... their layer asked with y, x and z', [tuple(round(c, 2) for c in a) for a in asked]
          == [(151.4, 1042.0, -1278.7), (20.0, 10.0, 30.0)], asked)
    check('a save with no pin arrays: none', savestate.SaveState.pins(st, S.Save(save_bytes({}))) == [])
    done()


if __name__ == '__main__':
    main()
