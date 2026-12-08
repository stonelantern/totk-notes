"""Checks where the first run puts the Room of Awakening's icon (app/importer.py Import.own_warp) on made-up actors laid
out as the game's files (docs/RESEARCH.md "The Room of Awakening's icon"): on the warp point standing on a start
position named for the place, not on another warp point nearby, nor on a start position with no warp point; None for a
place that is not drawn at its warp point, or when the files hold no such pair (the area is used then). Nothing is read
from the game.

  test_ownwarp.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done, patched  # noqa: E402
import importer  # noqa: E402

START = 'StartPos_StartIsland_WakeupAltar'


def actor(gy, pos, dyn=None, m='MainField', f='Sky/StartIslandMerge2_Static.bcett.byml.zs'):
    return (m, f, gy, 0, pos, dyn)


def main():
    imp = importer.Import.__new__(importer.Import)          # (no game: only what own_warp reads)
    imp.layer = lambda m, f, pos: 'sky' if pos[1] > 1000 else 'surface'
    room = (369.5, 2386.5, 1752.6)
    imp.actors = [
        # the place's area, over the whole island: not where the icon goes
        actor('LocationArea', (349.7, 1160.4, 1200.9), {'Location': 'StartPoint_WakeupAltar'}),
        # a shrine's warp point and its own unnamed start position, 100 units away
        actor('DgnObj_WarpPoint_Zonau_A_01', (388.8, 2404.5, 1661.0)),
        actor('StartPos', (388.8, 2404.6, 1661.0)),
        # the two start positions named for the room, one on its warp point
        actor('StartPos', (341.7, 2385.8, 1757.3), {'PosName': START}),
        actor('StartPos', (369.5, 2386.5, 1752.6), {'PosName': START}),
        actor('DgnObj_WarpPoint_Zonau_A_02', room),
    ]
    check('the room: on its warp point, in the sky', (r := imp.own_warp('StartPoint_WakeupAltar', 'MainField')) == (room, 'sky'), r)
    check('a place not drawn at a warp point: none', (r := imp.own_warp('HatenoLabo', 'MainField')) is None, r)
    check('another map: none', (r := imp.own_warp('StartPoint_WakeupAltar', 'MinusField')) is None, r)
    # The warp point a little off the start position (over a unit): not taken.
    off = [a if a[2] != 'DgnObj_WarpPoint_Zonau_A_02' else actor(a[2], (371.0, 2386.5, 1752.6)) for a in imp.actors]
    with patched(imp, actors=off):
        check('a warp point 1.5 units off: none', (r := imp.own_warp('StartPoint_WakeupAltar', 'MainField')) is None, r)
    # No start position of that name (another build): none, and the area is used.
    unnamed = [a if a[5] != {'PosName': START} else actor('StartPos', a[4]) for a in imp.actors]
    with patched(imp, actors=unnamed):
        check('no start position named for it: none', (r := imp.own_warp('StartPoint_WakeupAltar', 'MainField')) is None, r)
    start_icons()
    done()


def start_icons():
    """The Great Abandoned Central Mine's icon (Import.add_start_icons): the Room's icon on the warp point under its own
    warp name's landing spot in the start-position tables, shown by OpenWarpPoint_BlueprintShrine; its name label is
    left where it is."""
    import fasttravel
    import savefields
    h = savefields.h
    mine = (-821.8, -417.8, 1940.6)

    def run(starts, actors):
        imp = importer.Import.__new__(importer.Import)
        imp.romfs, imp.markers, imp.actors = None, [], actors
        imp.layer = lambda m, f, pos: 'depths' if m == 'MinusField' else 'surface'
        imp.structs = {h('IsVisitLocation'): {h('MinusField_BluePrintShrine'): 0x7151}}
        imp.loc = {'MinusField_BluePrintShrine': 'Great Abandoned Central Mine'}
        imp.loc_info = {'MinusField_BluePrintShrine': {'Category': 'SpotBigOther'}}
        with patched(fasttravel, starts=lambda romfs=None: starts):
            imp.add_start_icons()
        return imp.markers

    # a point under the same landing spot in the surface's files, listed first: not the Depths' point
    actors = [actor('DgnObj_WarpPoint_Zonau_A_02', (-821.8, -417.4, 1940.6), m='MainField'),
              actor('DgnObj_WarpPoint_Zonau_A_02', mine, m='MinusField', f='E-6_Static.bcett.byml.zs'),
              actor('DgnObj_WarpPoint_Zonau_A_02', (-700.0, -417.8, 1940.6), m='MinusField', f='E-6_Static.bcett.byml.zs')]
    got = run({'WarpPoint_BlueprintShrine': [[-821.8, -417.7, 1940.6]]}, actors)
    check('the Central Mine: one icon, on its warp point in the Depths', len(got) == 1 and tuple(got[0]['pos']) == mine
          and got[0]['layer'] == 'depths', got)
    one = got[0] if got else {}
    check('  the Room of Awakening\'s icon, with the mine\'s key and name',
          one.get('icon') == 'StartPoint' and one.get('key') == 'MinusField_BluePrintShrine'
          and one.get('name') == 'Great Abandoned Central Mine', one)
    check('  shown once the game opens that warp point, done once visited',
          one.get('show') == h('OpenWarpPoint_BlueprintShrine') and one.get('done') == {'bool': 0x7151}, one)
    got = run({'WarpPoint_BlueprintShrine': [[-821.8, -417.7, 1942.0]]}, actors)
    check('its landing spot 1.4 units off any warp point: no icon', got == [], got)
    got = run({}, actors)
    check('no such name in the tables (another build): no icon', got == [], got)


if __name__ == '__main__':
    main()
