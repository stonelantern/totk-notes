"""Checks what the app does after a build that stopped (firstrun.fall_back): back to the game it was last built for, the stamp
cleared so that data half-written by the failed build is built again, a game pointed to by hand that failed forgotten.
Made-up folders in a temporary folder: no game has to run, and nothing is written outside it.

  test_fallback.py     runs every check; exit code 1 if one fails
"""
import contextlib
import io
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

from testkit import check, done, patched, scratch  # noqa: E402
import totkfmt as t  # noqa: E402
import firstrun  # noqa: E402

def romfs(folder):
    d = os.path.join(folder, 'romfs', 'Pack')
    os.makedirs(d)
    open(os.path.join(d, 'ZsDic.pack.zs'), 'wb').write(b'x')


def main():
    # Everything in a folder of its own, removed after; the real config.json, data folder, stamp and game folder put
    # back (audit T-4).
    with scratch() as tmp, patched(t, CONFIG=os.path.join(tmp, 'config.json'), RECOMP=t.RECOMP, DATA=tmp),             patched(firstrun, STAMP=os.path.join(tmp, 'built.json')):
        t._CUSTOM['mtime'] = None
        checks(tmp)
        run_checks(tmp)
    t._CUSTOM['mtime'] = None
    check('the real data folder is put back', firstrun.STAMP != os.path.join(tmp, 'built.json') and not os.path.exists(tmp))
    done()


def checks(tmp):
    good = os.path.join(tmp, 'good')
    other = os.path.join(tmp, 'other')            # a game pointed to by hand, with game files from somewhere else
    romfs(good)
    os.makedirs(other)
    elsewhere = os.path.join(tmp, 'elsewhere', 'romfs')
    os.makedirs(os.path.join(elsewhere, 'Pack'))
    open(os.path.join(elsewhere, 'Pack', 'ZsDic.pack.zs'), 'wb').write(b'x')
    t.add_custom({'root': other, 'name': 'Custom game (other)', 'exes': [], 'romfs': elsewhere})
    t.save_config(dict(t.load_config(), recomp=other, last_game=other))
    json.dump({'version': firstrun.VERSION, 'recomp': good, 'time': 1, 'steps': firstrun.step_versions(), 'tiles': firstrun.TILES_VERSION}, open(firstrun.STAMP, 'w'))

    check('before: the earlier game is the one built', firstrun.last_built() == good, firstrun.last_built())
    t.RECOMP = other
    check('before: the game by hand counts as a game', t.is_recomp(other) and (t.game_of(other) or {}).get('custom'))
    back = firstrun.fall_back(firstrun.last_built())
    cfg = t.load_config()
    check('fall back: says which game it goes back to', back == good, back)
    check('fall back: the remembered folder is that game', cfg.get('recomp') == good and cfg.get('last_game') == good, cfg)
    check('fall back: the game by hand that failed is forgotten', not cfg.get('custom'), cfg.get('custom'))
    stamp = json.load(open(firstrun.STAMP))
    t.RECOMP = good
    check('fall back: its data is built again at the next start', not firstrun.ready() and stamp['recomp'] == good, stamp)

    # the same game failing again (or a first run): nothing to go back to
    check('no earlier game: nothing to go back to', firstrun.fall_back(None) is None)
    check('the game that failed is the earlier game: nothing to go back to', firstrun.fall_back(good) is None)
    check('an earlier game that is gone: nothing to go back to', firstrun.fall_back(os.path.join(tmp, 'gone')) is None)


def run_checks(tmp):
    """firstrun.ready and a build whose step fails with an ordinary error (test_datasafety has the build stopped part
    way, a whole build and the dragons' optional step)."""
    first, second = os.path.join(tmp, 'first'), os.path.join(tmp, 'second')
    romfs(first)
    romfs(second)
    t.save_config({'recomp': first, 'last_game': first})
    t.RECOMP = first
    t.write_json(firstrun.STAMP, {'version': firstrun.VERSION, 'recomp': first, 'time': 1, 'steps': firstrun.step_versions(), 'tiles': firstrun.TILES_VERSION})
    check('ready: this version, built for this game', firstrun.ready())
    t.RECOMP = second
    check('not ready for another game folder', not firstrun.ready())
    t.RECOMP = first
    t.write_json(firstrun.STAMP, {'version': firstrun.VERSION - 1, 'recomp': first, 'time': 1})
    check('not ready for data an earlier version built', not firstrun.ready())
    t.write_json(firstrun.STAMP, {'version': firstrun.VERSION, 'recomp': first, 'time': 1, 'steps': firstrun.step_versions(), 'tiles': firstrun.TILES_VERSION})

    def fine():
        pass

    def broken():
        raise ValueError('no such file: Actor/Thing.pack')

    t.RECOMP = second
    # (the traceback firstrun prints for the log is not this check's output)
    with patched(firstrun, STEPS=[('Reading the game data list', fine), ('Building the markers', broken)]),             contextlib.redirect_stderr(io.StringIO()), contextlib.redirect_stdout(io.StringIO()):
        d = firstrun.run().as_dict()
    check('a step that fails: the setup page names the step and the error', d['error'] and d['error'].startswith('Building the markers: ValueError: no such file')
          and not d['done'] and d['step'] == 2 and d['steps'] == 2, d)
    check('a step that fails: the app goes back to the game it was built for', d['back'] == first and t.load_config().get('recomp') == first,
          (d['back'], t.load_config()))
    t.RECOMP = first
    check('a step that fails: that game\'s data is built again at the next start', not firstrun.ready() and firstrun.last_built() == first)


if __name__ == '__main__':
    sys.exit(main())
