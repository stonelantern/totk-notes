"""Checks that nothing corrupts the player's data or setup (audit 2026-11-17, step 3): config.json written whole or not
at all, and one change at a time; a build that is stopped part way leaves data marked as not built; the dragons' step
failing or hanging keeps the build going; data that cannot be loaded is shown on the setup page; a build clears the
decoded tiles and its own leftovers. Everything in a temporary folder: no game has to run, and nothing is written
outside it.

  test_datasafety.py     runs every check; exit code 1 if one fails
"""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import totkfmt as t  # noqa: E402
import firstrun  # noqa: E402
import dragonmodel  # noqa: E402

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


def raises(fn, kind=Exception):
    try:
        fn()
    except kind as e:
        return e
    return None


def test_config(tmp):
    t.CONFIG = os.path.join(tmp, 'config.json')
    t.save_config({'recomp': 'C:/game'})
    before = open(t.CONFIG, 'rb').read()
    # A write that fails half way (a value json cannot write) leaves the old file, and no temporary file beside it.
    check('a write that fails part way: refused', raises(lambda: t.save_config({'recomp': 'C:/other', 'bad': object()}), TypeError) is not None)
    check('a write that fails part way: the old file is whole', open(t.CONFIG, 'rb').read() == before)
    check('a write that fails part way: no temporary file left', os.listdir(tmp) == ['config.json'], os.listdir(tmp))
    # An edit that raises writes nothing; an edit that changes nothing does not write.
    try:
        with t.editing_config() as cfg:
            cfg['recomp'] = 'C:/half'
            raise RuntimeError('stopped')
    except RuntimeError:
        pass
    check('an edit that stops with an error: nothing written', t.load_config() == {'recomp': 'C:/game'}, t.load_config())
    m = os.stat(t.CONFIG).st_mtime_ns
    time.sleep(0.02)
    with t.editing_config() as cfg:
        cfg['recomp'] = 'C:/game'
    check('an edit that changes nothing: the file is not written again', os.stat(t.CONFIG).st_mtime_ns == m)
    # Many changes at once from several threads: none is lost (before, each read the file, changed it and wrote it
    # back on its own, so one thread's change could write over another's).
    names = [f'Game{i:03}.exe' for i in range(120)]

    def add(part):
        for n in part:
            t.add_program(n)
    threads = [threading.Thread(target=add, args=(names[k::6],)) for k in range(6)]
    for th in threads:
        th.start()
    for th in threads:
        th.join()
    got = t.load_config().get('exes', [])
    check('120 program names added from 6 threads at once: every one kept', sorted(got) == names, len(got))
    check('... and the rest of the file with them', t.load_config().get('recomp') == 'C:/game')
    # A hand-edited file of another shape does not stop the Game setup's changes.
    t.save_config({'custom': ['not an entry', {'name': 'no root'}], 'exes': None})
    t._CUSTOM['mtime'] = None
    check('a "custom" list with entries of another shape: forget_custom still works',
          raises(lambda: t.forget_custom('C:/x')) is None and t.load_config()['custom'] == [], t.load_config())
    check('"exes" that is not a list: add_program still works', raises(lambda: t.add_program('A.exe')) is None)
    t.save_config(['a list, not an object'])
    check('a config.json that is not an object reads as empty', t.load_config() == {}, t.load_config())


def fake_step(log, name, fail=None, note=None):
    def step():
        # What a start that comes now (the app closed during this step) would find.
        log.append((name, firstrun.ready()))
        if fail:
            raise fail
        return note
    step.__name__ = name
    return step


def test_firstrun(tmp):
    t.DATA = tmp
    t.CONFIG = os.path.join(tmp, 'config.json')
    firstrun.STAMP = os.path.join(tmp, 'built.json')
    t.RECOMP = os.path.join(tmp, 'game')
    real_steps = firstrun.STEPS
    try:
        # A finished build for this game, its tiles decoded, and the build's leftovers.
        t.write_json(firstrun.STAMP, {'version': firstrun.VERSION, 'recomp': t.RECOMP, 'time': 1, 'steps': firstrun.step_versions(), 'tiles': firstrun.TILES_VERSION})
        check('(before: the data is built)', firstrun.ready())
        os.makedirs(os.path.join(tmp, 'vtiles'))
        open(os.path.join(tmp, 'vtiles', 'G_00-00_00_F.png'), 'wb').write(b'old')
        os.makedirs(os.path.join(tmp, 'work'))
        for rel in firstrun.LEFTOVERS + [os.path.join('work', 'gdl.pkl')]:
            open(os.path.join(tmp, rel), 'wb').write(b'x')

        # A build stopped in its second step (the window closed: here, an error that is not caught by the build).
        log = []
        firstrun.STEPS = [('one', fake_step(log, 'one')), ('two', fake_step(log, 'two', KeyboardInterrupt()))]
        check('a build stopped part way: the stop goes through', raises(lambda: firstrun.run(), KeyboardInterrupt) is not None)
        check('a build stopped part way: from its first step on, a start would build again', log == [('one', False), ('two', False)], log)
        check('a build stopped part way: the next start builds again', not firstrun.ready())
        check('a build stopped part way: the decoded tiles are gone (they may be another game\'s)',
              not os.path.exists(os.path.join(tmp, 'vtiles')))
        check('a build stopped part way: the game it was built for is still known (fall_back)', firstrun.last_built() == t.RECOMP, firstrun.last_built())

        # A whole build, one of whose optional steps could not do its part.
        log = []
        firstrun.STEPS = [('one', fake_step(log, 'one')), ('dragons', fake_step(log, 'dragons', note='pictures'))]
        p = firstrun.run()
        stamp = json.load(open(firstrun.STAMP))
        check('a whole build: done, no error', p.done and not p.error, p.as_dict())
        check('a whole build: ready', firstrun.ready())
        check('a whole build: what a step could not do is in the stamp', stamp.get('notes') == {'dragons': 'pictures'}, stamp)
        check('a whole build: its leftovers are removed', not any(os.path.exists(os.path.join(tmp, r)) for r in firstrun.LEFTOVERS))
        check('a whole build: gdl.pkl stays (the server reads it)', os.path.exists(os.path.join(tmp, 'work', 'gdl.pkl')))
        check('the setup page gets the steps\' names', p.as_dict()['names'] == ['one', 'dragons'], p.as_dict())
    finally:
        firstrun.STEPS = real_steps

    # The dragons' step: an export that fails keeps the build going, and leaves no dragons.json behind.
    out = os.path.join(tmp, 'dragons')
    os.makedirs(out)
    open(os.path.join(out, 'dragons.json'), 'w').write('{}')
    real = dragonmodel.decoder, dragonmodel.OUT, dragonmodel.unpack
    try:
        dragonmodel.decoder = lambda: 'mc_decode.exe'

        def bad(romfs, path):
            raise RuntimeError('mc_decode failed on Model/x (exit code 3)')
        dragonmodel.unpack = bad
        dragonmodel.export.__defaults__ = (types.SimpleNamespace(), out)
        with contextlib.redirect_stderr(io.StringIO()):         # (the traceback it prints is expected)
            note = firstrun.dragons()
        check('the dragons\' export failing: the step does not stop the build, and says why', note and 'exit code 3' in note, note)
        check('the dragons\' export failing: the old dragons.json is gone (the map shows pictures)',
              not os.path.exists(os.path.join(out, 'dragons.json')))
        dragonmodel.decoder = lambda: None
        check('no mc_decode: the step says the dragons are pictures', 'pictures' in (firstrun.dragons() or ''))
    finally:
        dragonmodel.decoder, dragonmodel.OUT, dragonmodel.unpack = real
        dragonmodel.export.__defaults__ = (None, dragonmodel.OUT)


def test_decoder(tmp):
    """unpack stops a helper that hangs, and says what a failing one said. The 'helper' here is Python itself, which
    runs the file it is given: the made-up model file is a script."""
    real = dragonmodel.decoder, dragonmodel.DECODE_TIMEOUT
    try:
        dragonmodel.decoder = lambda: sys.executable
        dragonmodel.DECODE_TIMEOUT = 1
        romfs = types.SimpleNamespace(read=lambda path: b'import time\ntime.sleep(30)\n')
        start = time.perf_counter()
        e = raises(lambda: dragonmodel.unpack(romfs, 'Model/hangs.bfres.mc'), RuntimeError)
        took = time.perf_counter() - start
        check('a helper that hangs: stopped after the timeout, with a reason', e and 'did not finish' in str(e) and took < 10, (e, took))
        romfs = types.SimpleNamespace(read=lambda path: b'import sys\nsys.stderr.write("bad model header")\nsys.exit(3)\n')
        e = raises(lambda: dragonmodel.unpack(romfs, 'Model/bad.bfres.mc'), RuntimeError)
        check('a helper that fails: its exit code and its own message', e and 'exit code 3' in str(e) and 'bad model header' in str(e), e)
    finally:
        dragonmodel.decoder, dragonmodel.DECODE_TIMEOUT = real


def test_load_failure(tmp):
    """Data that was built but cannot be loaded is shown on the setup page, and built again at the next start."""
    import server
    import appstate  # noqa: E402
    t.DATA = tmp
    firstrun.STAMP = os.path.join(tmp, 'built.json')
    t.RECOMP = os.path.join(tmp, 'game')
    t.write_json(firstrun.STAMP, {'version': firstrun.VERSION, 'recomp': t.RECOMP, 'time': 1, 'steps': firstrun.step_versions(), 'tiles': firstrun.TILES_VERSION})
    real = server.init_data, appstate.SETUP, appstate.STATE

    def broken():
        raise ValueError('markers.json is not JSON')
    try:
        server.init_data, appstate.SETUP, appstate.STATE = broken, None, None
        with contextlib.redirect_stderr(io.StringIO()):
            server.start_data()
        s = appstate.SETUP.as_dict() if appstate.SETUP else {}
        check('data that cannot be loaded: the setup page shows why', 'markers.json is not JSON' in (s.get('error') or ''), s)
        check('data that cannot be loaded: the page says it is built again at the next start', s.get('again') is True, s)
        check('data that cannot be loaded: the next start builds it again', not firstrun.ready())
        check('data that cannot be loaded: the server stays on the setup page', appstate.STATE is None)
    finally:
        server.init_data, appstate.SETUP, appstate.STATE = real


def main():
    saved = t.DATA, t.CONFIG, t.RECOMP, firstrun.STAMP
    for test in (test_config, test_firstrun, test_decoder, test_load_failure):
        tmp = tempfile.mkdtemp(prefix='totknotes-test-')
        try:
            test(tmp)
        finally:
            t.DATA, t.CONFIG, t.RECOMP, firstrun.STAMP = saved
            t._CUSTOM['mtime'] = None
            shutil.rmtree(tmp, ignore_errors=True)
    print('all passed' if not FAILED else f'{len(FAILED)} failed')
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
