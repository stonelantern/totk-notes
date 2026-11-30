"""Checks which steps a build runs after an update (firstrun.plan, run; 2026-11-30): a step whose own version changed,
and every step that reads what it writes, but not the others; everything for another VERSION or another game folder;
the actors collected again for a step that reads them (a build removes their file) without that counting as a change;
the decoded map tiles kept unless the tile decoder's version changed; the notes of the steps not run kept. The
expected sets come from what each step reads (markers reads work/gdl.pkl and work/actors.pkl, the temples' maps and the
icons read markers.json (importer.import_ui: the chests' items, the Korok effects), the Compendium the actors, the
Adventure Log and the tile rules the game data list) and from the temples' maps emptying markers.json's dungeons when
they fail (so they never run without the markers), not from STEP_NEEDS. Made-up steps and folders: nothing is built, nothing written outside a scratch folder.

  test_rebuildplan.py     runs every check; exit code 1 if one fails
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

from testkit import check, done, must_have, patched, scratch  # noqa: E402
import totkfmt as t  # noqa: E402
import firstrun  # noqa: E402

ALL = {'gdl', 'actors', 'markers', 'dungeon_maps', 'ui', 'compendium', 'adventure', 'dragons', 'regions'}


def main():
    must_have(firstrun, 'plan', 'run', 'ready', 'STEP_VERSIONS', 'STEP_NEEDS', 'TILES_VERSION', 'step_versions')
    with scratch() as tmp, patched(t, DATA=tmp, WORK=os.path.join(tmp, 'work'), RECOMP=os.path.join(tmp, 'game')), \
            patched(firstrun, STAMP=os.path.join(tmp, 'built.json')):
        os.makedirs(t.WORK)
        open(os.path.join(t.WORK, 'gdl.pkl'), 'wb').write(b'x')
        check('the real steps are the ones this check knows', {fn.__name__ for _, fn in firstrun.STEPS} == ALL)
        built = {'version': firstrun.VERSION, 'recomp': t.RECOMP, 'steps': firstrun.step_versions(), 'tiles': firstrun.TILES_VERSION}
        check('all built and current: nothing to do, ready', firstrun.plan(built) == set())
        # (a stamp without step versions, written before they were kept, was built with every step at 1)
        with patched(firstrun, STEP_VERSIONS={k: 1 for k in ALL}):
            check('a stamp without step versions, every step still at 1: current', firstrun.plan({**built, 'steps': None}) == set())
        with patched(firstrun, STEP_VERSIONS={**{k: 1 for k in ALL}, 'dragons': 2}):
            got = firstrun.plan({**built, 'steps': None})
            check('...a step raised since: that step alone', got == {'dragons'}, got)
        check('another VERSION: everything', firstrun.plan({**built, 'version': firstrun.VERSION - 1}) == ALL)
        check('another game folder: everything', firstrun.plan({**built, 'recomp': 'elsewhere'}) == ALL)

        def bumped(step):
            return firstrun.plan({**built, 'steps': {**built['steps'], step: built['steps'][step] - 1}})
        got = bumped('markers')
        check('the markers changed: the markers, the temples\' maps and icons that read them, the actors; not the Compendium',
              got == {'markers', 'dungeon_maps', 'ui', 'actors'}, got)
        got = bumped('actors')
        check('the actors changed: what reads them (markers, Compendium) and what reads the markers',
              got == {'actors', 'markers', 'dungeon_maps', 'ui', 'compendium'}, got)
        got = bumped('gdl')
        check('the game data list changed: markers, Adventure Log, tile rules, what reads the markers, the actors',
              got == {'gdl', 'markers', 'dungeon_maps', 'ui', 'adventure', 'regions', 'actors'}, got)
        got = bumped('dungeon_maps')
        check('the temples\' maps changed: the markers first (a failed run emptied their list), and what reads those',
              got == {'dungeon_maps', 'markers', 'actors', 'ui'}, got)
        t.write_json(firstrun.STAMP, {k: v for k, v in built.items() if k != 'tiles'})
        with patched(firstrun, TILES_VERSION=1):
            check('a stamp written before the tiles\' version was kept counts as version 1: current at 1', firstrun.ready())
        with patched(firstrun, TILES_VERSION=2):
            check('...and not at 2 (its tiles are cleared)', not firstrun.ready())
        check('the icons changed: the icons alone', bumped('ui') == {'ui'}, bumped('ui'))
        check('the dragons changed: the dragons alone', bumped('dragons') == {'dragons'})
        os.remove(os.path.join(t.WORK, 'gdl.pkl'))
        check('the game data list\'s file is gone: made again with the step that runs', bumped('ui') == {'ui', 'gdl'}, bumped('ui'))
        check('...but alone it starts no build (the server reads it; nothing else asks)', firstrun.plan(built) == set())
        open(os.path.join(t.WORK, 'gdl.pkl'), 'wb').write(b'x')

        # ---- run: only what the plan says, the tiles kept, the other steps' notes kept
        ran = []
        def step(name):
            def fn():
                ran.append(name)
            fn.__name__ = name
            return (name, fn)
        steps = [step(n) for n in ('gdl', 'actors', 'markers', 'dungeon_maps', 'ui', 'compendium', 'adventure', 'dragons', 'regions')]
        tiles = os.path.join(tmp, 'vtiles')
        with patched(firstrun, STEPS=steps, STEP_VERSIONS={**firstrun.STEP_VERSIONS, 'ui': firstrun.STEP_VERSIONS.get('ui', 1) + 1}):
            t.write_json(firstrun.STAMP, {**built, 'notes': {'dragons': 'pictures'}})
            os.makedirs(tiles)
            check('(the icons\' version raised: not ready)', not firstrun.ready())
            p = firstrun.run()
            check('the icons alone are built', ran == ['ui'] and p.done, ran)
            check('the decoded tiles are kept', os.path.isdir(tiles))
            s = firstrun.stamp()
            check('the stamp: current, the dragons\' note kept', firstrun.ready() and s.get('notes') == {'dragons': 'pictures'}, s)
            ran.clear()
            with patched(firstrun, TILES_VERSION=firstrun.TILES_VERSION + 1):
                check('the tile decoder changed: not ready', not firstrun.ready())
                p = firstrun.run()
                check('...the tiles go, nothing else is built', ran == [] and p.done and firstrun.ready(), ran)
                check('...the tiles are gone', not os.path.isdir(tiles))
    done()


if __name__ == '__main__':
    main()
