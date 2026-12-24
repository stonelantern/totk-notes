"""Checks the experimental-version guide of app/server.py (official_game, guide_of) on made-up status rows: no game has to
run, and nothing is written outside a temporary folder.

  test_guide.py     runs every check; exit code 1 if one fails
"""
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)
from testkit import must_have  # noqa: E402

import server  # noqa: E402
import appstate  # noqa: E402
import health  # noqa: E402
import livegame  # noqa: E402

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


def rows(**states):
    return [{'key': k, 'label': k, 'state': s, 'note': f'note {k}'} for k, s in states.items()]


def states(guide):
    return {s['key']: s['state'] for s in guide}


def main():
    tmp = tempfile.mkdtemp(prefix='totknotes-test-')
    must_have(appstate, 'GUIDE_FILE')
    must_have(health, 'OFFICIAL_GAME', 'guide_of')
    must_have(server.t, 'game_of')
    appstate.GUIDE_FILE = os.path.join(tmp, 'guide.json')
    live = livegame.LIVE
    live.exe_name = 'totk.exe'
    folder = os.path.join(tmp, 'game')
    try:
        # the official version: the main recomp's 1.4.3 (found 'same', in the folder of the game named OFFICIAL_GAME)
        live.found, live.folder, live.auto, live.build = 'same', None, None, None
        real_game_of = server.t.game_of
        server.t.game_of = lambda f: {'name': health.OFFICIAL_GAME} if f == folder else real_game_of(f)
        check('no folder: not official', not health.is_official())
        live.folder = folder
        check('the code is 1.4.3 but the folder has not the recomp\'s installer: not official', not health.is_official())
        # what its setup leaves: unpacked into the game's folder (the early releases), its record of what it built, a copy of
        # itself in build-kit/ (since 0.5.0: all a game made by RecompLauncher has beside the record, 2026-12-23)
        for mark in ('installer/steps.py', 'TotK-Setup.exe', 'totk-install.json', 'build-kit/installer/steps.py'):
            p = os.path.join(folder, *mark.split('/'))
            os.makedirs(os.path.dirname(p), exist_ok=True)
            open(p, 'w').close()
            check('1.4.3 in the main recomp is official (no version file needed): ' + mark, health.is_official())
            shutil.rmtree(folder)
            check('... and not without it', not health.is_official())
        os.makedirs(os.path.join(folder, 'build-kit', 'python'))
        check('a build-kit that is not the setup\'s: not official', not health.is_official())
        os.makedirs(os.path.join(folder, 'installer'))
        check('no version file: none is read', health.recomp_version(folder) is None)
        with open(os.path.join(folder, 'VERSION'), 'w', encoding='utf8') as f:
            f.write('0.4.0+7a37fc3c\n')
        check('its version is read for the report', health.recomp_version(folder) == '0.4.0+7a37fc3c', health.recomp_version(folder))
        with open(os.path.join(folder, 'VERSION'), 'w', encoding='utf8') as f:
            f.write('0.5.1+abc1234\n')
        os.utime(os.path.join(folder, 'VERSION'), (2, 2))
        check('a later release (0.5.1+abc1234) with the same game code stays official', health.is_official())
        live.exe_name = 'skybound.exe'
        check('1.4.3 in a port with another program name is not official (loose files are named for the main recomp)', not health.is_official())
        live.exe_name = 'totk.exe'
        check('and has no guide', health.guide_of(rows(pos='ok')) is None)
        server.t.game_of = lambda f: {'name': 'UltraTears'}
        check('1.4.3 in another recomp (UltraTears) is experimental', not health.is_official())
        server.t.game_of = lambda f: {'name': health.OFFICIAL_GAME}
        live.found = 'auto'
        check('a game the app worked out itself is experimental', not health.is_official())
        live.found = 'profile'
        check('a measured row (1.0.0, 1.1.0, 1.2.1) is experimental too', not health.is_official())

        # a worked-out layout: every step, nothing confirmed yet
        live.found, live.auto = 'auto', {'build': 'abcdef0123456789'}
        r = rows(pos='wait', build='read', camera='read', map='read', riding='read', warp='read', load='read')
        g = health.guide_of(r)
        check('the steps are in order, walking included for a worked-out layout',
              [s['key'] for s in g] == ['pos', 'walk', 'camera', 'shrine', 'ride', 'travel'], [s['key'] for s in g])
        check('nothing done yet', all(s['state'] == 'todo' for s in g), states(g))
        check('riding is optional and the others are not', [s['key'] for s in g if s['optional']] == ['ride'])

        # one done, one that cannot be done
        r = rows(pos='ok', build='ok', camera='ok', map='off', riding='wait', warp='read', load='off')
        g = health.guide_of(r)
        st = states(g)
        check('a row that is ok is a step done', st['pos'] == 'ok' and st['walk'] == 'ok' and st['camera'] == 'ok', st)
        check('a row that is off is a step that cannot be done here, with its reason', st['shrine'] == 'off' and
              [s for s in g if s['key'] == 'shrine'][0]['note'] == 'note map', g)
        check('the others still wait', st['ride'] == 'todo' and st['travel'] == 'todo', st)

        # kept between sessions, by build
        r = rows(pos='wait', build='read', camera='read', map='read', riding='read', warp='read', load='read')
        g = health.guide_of(r)
        st = states(g)
        check('what was confirmed earlier on this build counts as done', st['pos'] == st['walk'] == st['camera'] == 'earlier'
              and st['shrine'] == 'todo', st)
        live.auto = {'build': 'ffffffffffffffff'}
        check('not on another build', all(s['state'] == 'todo' for s in health.guide_of(r)))
        live.auto = {'build': 'abcdef0123456789'}
        # the fast travel step says how the timing is read
        g = health.guide_of(rows(pos='ok', build='ok', camera='ok', map='ok', riding='ok', warp='ok', load='ok'))
        check("travel done: says the loading screen's timing is read",
              'loading screen' in [s for s in g if s['key'] == 'travel'][0]['note'], g)
        g = health.guide_of(rows(pos='ok', build='ok', camera='ok', map='ok', riding='ok', warp='ok', load='off'))
        check('travel done without it: says timed from the jump', 'approximate' in [s for s in g if s['key'] == 'travel'][0]['note'])
        # each step names the status row it confirms (the page shows it beside the step and tags the row), 2026-11-30
        want = {'pos': 'pos', 'walk': 'build', 'camera': 'camera', 'shrine': 'map', 'ride': 'riding', 'travel': 'warp'}
        check('each step names its status row and that row\'s label',
              all(s['row'] == want[s['key']] and s['rowLabel'] == want[s['key']] for s in g), g)
        check('only the horse step is not counted', [s['key'] for s in g if s['optional']] == ['ride'], g)
        # walking confirms only a worked-out layout
        live.found, live.auto, live.build = 'profile', None, 'TotK 1.0.0'
        g = health.guide_of(rows(pos='ok', build='ok', camera='read', map='read', riding='read', warp='read'))
        check('a measured build has no walking step', 'walk' not in states(g), states(g))
        # a version the app worked out until it got a measured row (1.1.0, on 2026-12-24): its steps, kept by the build id
        # till then, stay done, and those done since are kept with them
        live.found, live.auto, live.build = 'auto', {'build': 'd5ad6ac71ef53e3e52417c1b81dbc9b4142aa3b3'}, None
        health.guide_of(rows(pos='ok', build='ok', camera='ok', map='read', riding='read', warp='read'))
        live.found, live.auto, live.build = 'profile', None, 'TotK 1.1.0'
        still = rows(pos='wait', build='ok', camera='read', map='read', riding='read', warp='read')
        st = states(health.guide_of(still))
        check('the steps done before a version had a row stay done with it',
              st == {'pos': 'earlier', 'camera': 'earlier', 'shrine': 'todo', 'ride': 'todo', 'travel': 'todo'}, st)
        health.guide_of(rows(pos='wait', build='ok', camera='read', map='ok', riding='read', warp='read'))
        st = states(health.guide_of(still))
        check('... with those done since', st == {'pos': 'earlier', 'camera': 'earlier', 'shrine': 'earlier', 'ride': 'todo',
                                                  'travel': 'todo'}, st)
        live.build = 'TotK 1.2.1'
        st = states(health.guide_of(still))
        check('... and count for no other version', all(x == 'todo' for x in st.values()), st)
        # a step confirmed before whose row is not working now is not done
        live.found, live.auto, live.build = 'auto', {'build': 'abcdef0123456789'}, None
        g = health.guide_of(rows(pos='ok', build='ok', camera='bad', map='read', riding='read', warp='read'))
        check('a remembered step whose row is bad is shown as not working', states(g)['camera'] == 'off', states(g))
        # a build with no id and no row name is not kept
        live.found, live.auto, live.build = 'moved', None, None
        g = health.guide_of(rows(pos='ok', build='ok', camera='ok', map='read', riding='read', warp='read'))
        g2 = health.guide_of(rows(pos='wait', build='read', camera='read', map='read', riding='read', warp='read'))
        check('a build told by neither id nor name keeps nothing', all(x['state'] == 'todo' for x in g2), states(g2))
        live.found, live.auto, live.build = 'profile', None, 'TotK 1.0.0'
        # a damaged file is not an error
        with open(appstate.GUIDE_FILE, 'w') as f:
            f.write('{not json')
        check('a damaged file starts afresh', health.guide_of(rows(pos='wait', build='read', camera='read', map='read',
                                                                    riding='read', warp='read')) is not None)
        for odd in ('{"version": 1, "builds": []}', '{"version": 1, "builds": {"x": 5, "TotK 1.0.0": [1, "pos"]}}'):
            with open(appstate.GUIDE_FILE, 'w') as f:
                f.write(odd)
            check('a file of the wrong shape is read as far as it goes: ' + odd[:30], health.guide_of(rows(pos='wait', build='read', camera='read',
                  map='read', riding='read', warp='read')) is not None)
    finally:
        server.t.game_of = real_game_of
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{len(FAILED)} failed' if FAILED else 'all passed')
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
