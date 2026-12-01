"""The update in one click end to end, on two real builds of the program (a research check, not one of run_tests.py's:
it needs the builds, and the app's data to copy). Everything happens in a temporary folder; the program's windows are
hidden (TOTKNOTES_TEST_HIDDEN), so a player in the game is not disturbed.

  update_e2e.py OLD_FOLDER NEW_ZIP [--rollback]

OLD_FOLDER: a built program folder (dist/TotK Notes, copied away first), the version that runs. NEW_ZIP: the zip of a
build with a higher updates.RELEASE (build.py, with RELEASE raised for the test). What it does:
 1. copies the app's data (without its window storage and log) and OLD_FOLDER into the temporary folder, and starts
    the old program from there (its server up = the start marker in update/);
 2. serves NEW_ZIP as a made-up GitHub release on 127.0.0.1, and does the running version's half of the update with
    updates.py (latest, stage, the new program started with the contract's arguments), then ends the old program;
 3. waits for the new program's result.json and checks the swap: the new version in the folder, the old one gone,
    the new program running from it, the unzipped release removed after.
With --rollback, NEW_ZIP is a build made not to start (a deliberate hang or error near the top of totknotes.main,
after the --finish-update branch): the old version must be back in its folder, running, and the result say why.
Exit code 1 if a check fails. The checks of every case (bad downloads, a new version that does not start) are in
test_updates.py.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'), flush=True)
    if not ok:
        FAILED.append(name)


def wait(cond, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.25)
    return cond()


def running_from(folder):
    """Process ids of programs whose path is in folder."""
    out = subprocess.run(['powershell', '-NoProfile', '-Command',
                          'Get-Process | Where-Object { $_.Path } | ForEach-Object { "$($_.Id)`t$($_.Path)" }'],
                         capture_output=True, text=True).stdout
    f = os.path.normcase(folder) + os.sep
    return [int(line.split('\t')[0]) for line in out.splitlines() if '\t' in line and os.path.normcase(line.split('\t')[1]).startswith(f)]


def main():
    old_src, new_zip = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
    rollback = '--rollback' in sys.argv
    root = tempfile.mkdtemp(prefix='totknotes-e2e-')
    data, apps = os.path.join(root, 'data'), os.path.join(root, 'apps')
    prog = os.path.join(apps, 'TotK Notes')
    real = os.path.join(os.environ['LOCALAPPDATA'], 'TotK Notes')
    shutil.copytree(real, data, ignore=shutil.ignore_patterns('webview', 'browser-profile', 'log.txt*', 'update'))
    shutil.copytree(old_src, prog)
    # Set before updates.py and totkfmt are imported: they read them then, and the programs started get them.
    os.environ.update(TOTK_NOTES_DATA=data, TOTKNOTES_TEST_HIDDEN='1')
    with zipfile.ZipFile(new_zip) as z:
        new_release = z.read('TotK Notes/version.txt').decode().split()[0]
    body = open(new_zip, 'rb').read()
    site = {}

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            b = site.get(self.path)
            self.send_response(200 if b else 404)
            self.send_header('Content-Length', str(len(b or b'')))
            self.end_headers()
            self.wfile.write(b or b'')

        def log_message(self, *a):
            pass
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), Site)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{httpd.server_address[1]}'
    os.environ['TOTKNOTES_UPDATE_URL'] = f'{base}/latest'
    site['/latest'] = json.dumps({'tag_name': 'v' + new_release, 'draft': False, 'prerelease': False, 'body': 'test', 'assets': [
        {'name': 'TotK-Notes.zip', 'size': len(body), 'browser_download_url': f'{base}/dl/TotK-Notes.zip',
         'digest': 'sha256:' + hashlib.sha256(body).hexdigest()}]}).encode()
    site['/dl/TotK-Notes.zip'] = body
    sys.path.insert(0, os.path.join(HERE, '..', 'app'))
    import updates
    # The running version's half is done as the old program's version, not this checkout's (which may be the new one:
    # 1.0.0 to 1.1.0 was checked from the 1.1.0 checkout, 2026-11-30).
    updates.RELEASE = open(os.path.join(prog, 'version.txt')).read().split()[0]
    marker = os.path.join(data, 'update', 'started')
    old = None
    try:
        print(f'old program in {prog}, release {new_release} served on {base}', flush=True)
        old = subprocess.Popen([os.path.join(prog, 'TotK Notes.exe')], cwd=prog)
        check('the old program starts (its server up)', wait(lambda: os.path.exists(marker), 120))
        os.remove(marker)
        rel = updates.latest()
        check('the made-up release is found and newer', updates.newer(rel), rel)
        t0 = time.time()
        exe = updates.stage(rel)
        print(f'downloaded and unzipped {len(body) / 1e6:.1f} MB in {time.time() - t0:.1f} s', flush=True)
        check('the old folder can be written', updates.not_writable(prog) is None)
        updates.start(exe, '--finish-update', str(old.pid), prog)
        time.sleep(2)
        old.terminate()            # (the old program closing its windows; its hidden window cannot be closed)
        result = os.path.join(data, 'update', 'result.json')
        check('the new program writes its result', wait(lambda: os.path.exists(result), updates.WAIT_OLD + updates.WAIT_NEW + 10))
        r = json.load(open(result)) if os.path.exists(result) else {}
        got = open(os.path.join(prog, 'version.txt')).read().split()[0]
        if rollback:
            print(f'result: {r}', flush=True)
            check('the result says it did not work', r.get('ok') is False and r.get('error'), r)
            check('the program folder holds the old version again', got == updates.RELEASE, got)
            check('no .old or .new folder is left', not os.path.exists(prog + '.old') and not os.path.exists(prog + '.new'))
            check('the old program runs again from the program folder', wait(lambda: bool(running_from(prog)), 20))
        else:
            check('the result says it worked, as the new release', r.get('ok') is True and r.get('release') == new_release, r)
            check('the program folder holds the new version', got == new_release, got)
            check('the old folder is removed', not os.path.exists(prog + '.old'))
            check('the new program runs from the program folder', bool(running_from(prog)), running_from(prog))
            check('the unzipped release is removed once the finishing program has ended',
                  wait(lambda: not os.path.exists(os.path.join(data, 'update', new_release)), 30))
        log = open(os.path.join(data, 'log.txt'), encoding='utf-8', errors='replace').read()
        check('no error in the log', 'Traceback' not in log, log[-2000:])
    finally:
        for pid in running_from(apps) + running_from(os.path.join(data, 'update')):
            subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
        if old and old.poll() is None:
            old.kill()
        httpd.shutdown()
        time.sleep(1)
        shutil.rmtree(root, ignore_errors=True)
    print(f'\n{len(FAILED)} check(s) failed' if FAILED else '\nno problems')
    sys.exit(1 if FAILED else 0)


if __name__ == '__main__':
    main()
