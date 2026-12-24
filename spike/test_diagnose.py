"""Checks that a player's report is enough to find a cause (audit 2026-11-17, step 5): the log catches what is printed,
errors and threads that stop; it stays small; its tail in the report carries no folder or login of the player's; an
error is said with its kind, message and line; a reading that keeps failing is logged once, not 250 times a second;
the report names the app's version, the data's and the setup's state. In a temporary folder; no game has to run.

  test_diagnose.py     runs every check; exit code 1 if one fails
"""
import os
import re
import shutil
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
from testkit import must_have, patched  # noqa: E402
import fasttravel  # noqa: E402

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'), file=sys.__stdout__, flush=True)
    if not ok:
        FAILED.append(name)


def main():
    tmp = tempfile.mkdtemp(prefix='totknotes-test-')
    real_out, real_err = sys.stdout, sys.stderr
    try:
        import applog
        path = applog.start(tmp)
        print('hello from a step')
        print('TotK Notes on http://127.0.0.1:8799/?key=Br0jYUW9_edjlyp5ZwNeRgSy9_PlJuBB3JfZceySWe0')
        print(f'a path: {os.path.expanduser("~")}\\Documents\\x.txt')
        try:
            {}['Struct']
        except KeyError as e:
            applog.note('a reading failed', e)
            described = applog.describe(e)
        th = threading.Thread(target=lambda: 1 / 0, name='worker')
        th.start()
        th.join()
        for h in applog._LOG.handlers:
            h.flush()
        text = open(path, encoding='utf-8').read()
        check('print() goes to the log', 'hello from a step' in text, text[-300:])
        check('a caught error is logged with its traceback', 'a reading failed' in text and 'Traceback' in text)
        check('a thread that stops on an error is logged', 'a thread (worker) stopped' in text and 'ZeroDivisionError' in text)
        check('an error is said with its kind, message and line', described.startswith("KeyError: 'Struct' at test_diagnose.py:"), described)
        tail = '\n'.join(applog.tail(40))
        home, login = os.path.expanduser('~'), os.environ.get('USERNAME', '')
        check('the tail for the report: no home folder', home not in tail and '%USERPROFILE%' in tail, tail[-400:])
        check('the tail for the report: no login name', not login or login not in tail)
        check('the tail for the report: no server key', 'Br0jYUW9' not in tail and 'key=<key>' in tail, tail[-400:])
        check('the app\'s own lines as the shipped program names them (relative): ours, the library\'s and packages\' not',
              [applog._ours(f) for f in ('server.py', 'adventure.py', 'json\\decoder.py', 'threading.py', 'numpy\\core\\x.py')]
              == [True, True, False, False, False])
        check('the log is kept small (1 MB a file, 2 older ones)', applog.LOG_BYTES == 1 << 20 and applog.LOG_KEEP == 2)

        # A reading that keeps failing: kept for the status list each time, logged once a minute at most.
        import server
        import appstate  # noqa: E402
        import gamereport  # noqa: E402
        import health  # noqa: E402
        for _ in range(500):
            health._try('test reading', lambda: [][1])
        for h in applog._LOG.handlers:
            h.flush()
        logged = open(path, encoding='utf-8').read().count("reading 'test reading' failed")
        check('a reading failing 500 times: logged once', logged == 1, logged)
        fail = health._FAILED.get('test reading')
        check('... and the status list says what and where', fail and fail[0].startswith('IndexError: list index out of range at test_diagnose.py:'), fail)

        # An error whose message has a file name as Python writes it (its repr: doubled backslashes), and a lower-case
        # drive letter with slashes.
        try:
            open(os.path.join(os.path.expanduser('~'), 'no such folder', 'x.json'))
        except OSError as e:
            health.note_failure('a file', e)
        health._FAILED['slashes'] = (os.path.expanduser('~').replace('\\', '/').lower() + '/AppData/x', 0.0)
        report = gamereport.game_report()
        check('the report: no home folder in an error\'s repr nor with slashes',
              home.lower() not in report.lower() and home.replace('\\', '\\\\').lower() not in report.lower()
              and home.replace('\\', '/').lower() not in report.lower()
              and (not login or login.lower() not in report.lower()), [ln for ln in report.splitlines() if 'a file' in ln or 'slashes' in ln])
        check('the report names the app\'s version and the data\'s', re.search(r'app version: source \(\d+\.\d+\.\d+\) \(data version', report) is not None, report[:300])
        check('the report carries the failed readings', 'test reading: IndexError' in report)
        check('the report carries the log\'s last lines', "the log's last" in report and 'hello from a step' in report)
        check('the report: no home folder', home not in report)
        must_have(appstate, 'SETUP')
        appstate.SETUP = type('P', (), {'error': "The Adventure Log: KeyError: 'x' at adventure.py:97", 'done': False, 'step': 6, 'name': 'The Adventure Log'})()
        report = gamereport.game_report()
        appstate.SETUP = None
        check('the report carries a setup that stopped', 'setup: step 6 of 9 (The Adventure Log); stopped: The Adventure Log: KeyError' in report)
        # A program without functions fast travel needs (fasttravel.report 'lacks'): each named; nothing said where none is missing.
        said = []
        for lacks in ({'Some Recomp.exe': [0x609848, 0x1FD1470]}, {}, None):
            with patched(fasttravel, report=lambda pid: {'why_not': 'x', 'names': 1, 'attempts': [], 'globals_why': 'y', 'lacks': lacks}):
                said.append([ln.strip() for ln in gamereport.game_report().splitlines() if 'lacks' in ln])
        check('the report names the functions a program lacks', len(said[0]) == 1
              and said[0][0].endswith("Some Recomp.exe's own table lacks: main+0x609848, main+0x1fd1470") and said[1:] == [[], []], said)
        # A travel whose page of the app's own stayed in the game says so, and no other does.
        tries = [{'at': 0.0, 'pid': 1, 'key': 'Dungeon133', 'name': 'x', 'ok': True, 'ms': 7.0, 'page': page} for page in ('freed', 'kept', None)]
        with patched(fasttravel, report=lambda pid: {'why_not': None, 'names': 1, 'attempts': tries, 'globals': [0, 0], 'way': 'w', 'lacks': {}}):
            said = [ln for ln in gamereport.game_report().splitlines() if 'Dungeon133' in ln]
        check('the report says of a travel that its page stays in the game', ['stays in the game' in ln for ln in said] == [False, True, False], said)
    finally:
        sys.stdout, sys.stderr = real_out, real_err
        import applog
        for h in list(applog._LOG.handlers):
            h.close()
            applog._LOG.removeHandler(h)
        applog.PATH = None
        sys.excepthook = sys.__excepthook__
        threading.excepthook = threading.__excepthook__
        shutil.rmtree(tmp, ignore_errors=True)
    print('all passed' if not FAILED else f'{len(FAILED)} failed')
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
