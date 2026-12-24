"""Checks the update in one click (app/updates.py) on a made-up release served on this PC: the check, the download and
its checks (size, SHA-256, the zip's names), the running version's half (install) and the new program's half (finish:
the folders swapped, put back when anything goes wrong). Nothing goes to GitHub, no program is started, and nothing is
written outside a temporary folder.

  test_updates.py     runs every check; exit code 1 if one fails
"""
import hashlib
import io
import json
import os
import sys
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done, patched, scratch  # noqa: E402
import totkfmt as t  # noqa: E402
import updates  # noqa: E402

# The made-up release (what GitHub would answer, and its files), changed by each check.
SITE = {}


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        body = SITE.get(self.path)
        if body is None:
            self.send_response(404)
            self.end_headers()
            return
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        self.send_response(200)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


def make_zip(names):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for n, data in names.items():
            z.writestr(n, data)
    return out.getvalue()


GOOD = {'TotK Notes/TotK Notes.exe': b'new program', 'TotK Notes/web/app.js': b'new page'}


def release(base, data, tag='v1.0.1', digest=True, side=False, **extra):
    """Puts a release with this zip on the made-up site."""
    sha = hashlib.sha256(data).hexdigest()
    asset = {'name': 'TotK-Notes.zip', 'size': len(data), 'browser_download_url': f'{base}/dl/TotK-Notes.zip'}
    if digest:
        asset['digest'] = f'sha256:{sha}'
    assets = [asset]
    if side:
        assets.append({'name': 'TotK-Notes.zip.sha256', 'size': 81, 'browser_download_url': f'{base}/dl/TotK-Notes.zip.sha256'})
        SITE['/dl/TotK-Notes.zip.sha256'] = f'{sha}  TotK-Notes.zip\n'.encode()
    SITE['/latest'] = dict({'tag_name': tag, 'draft': False, 'prerelease': False, 'body': 'What is new', 'assets': assets}, **extra)
    SITE['/dl/TotK-Notes.zip'] = data
    return updates.latest()


def raises(fn, words):
    try:
        fn()
    except updates.UpdateError as e:
        return words in str(e)
    return False


def checks_release(base, tmp):
    check('the release number is three numbers', updates.parse(updates.RELEASE) is not None, updates.RELEASE)
    check('v1.0.10 is newer than v1.0.9 (numbers, not text)', updates.parse('v1.0.10') > updates.parse('v1.0.9'))
    check('a tag that is not three numbers is no release', updates.parse('v1.0') is None and updates.parse('nightly') is None)
    # (1.0.0's text had 3,969 characters: a longer one must not lose its end)
    text = '\n'.join(f'- **Thing {k}:** what changed about it.' for k in range(300))
    check('a long release text comes whole', len(text) > 10000 and release(base, make_zip(GOOD), body=text)['notes'] == text)

    SITE.clear()
    check('no release (or a private repository: GitHub says 404) is quietly none', updates.latest() is None)
    rel = release(base, make_zip(GOOD), draft=True)
    check('a draft is not taken', rel is None, rel)
    rel = release(base, make_zip(GOOD), prerelease=True)
    check('a prerelease is not taken', rel is None, rel)
    rel = release(base, make_zip(GOOD))
    check("the release's checksum is GitHub's digest", rel and rel['sha256'] == hashlib.sha256(make_zip(GOOD)).hexdigest(), rel)
    check('a higher release is newer', updates.newer(rel))
    with patched(updates, RELEASE='1.0.1'):
        check('the same release is not newer', not updates.newer(rel))
    with patched(updates, RELEASE='2.0.0'):
        check('a lower release is not newer', not updates.newer(rel))

    exe = updates.stage(rel)
    got = os.path.join(t.DATA, 'update', '1.0.1', 'TotK Notes')
    check('the release is unzipped into update/<release>', exe == os.path.join(got, 'TotK Notes.exe') and os.path.isfile(exe), exe)
    check('the download itself is removed', not os.path.exists(os.path.join(t.DATA, 'update', 'TotK-Notes.zip.part')))

    data = make_zip(GOOD)
    rel = release(base, data, digest=False, side=True)
    check('without a digest, the .sha256 file beside it is used', rel['sha256'] is None and os.path.isfile(updates.stage(rel)))
    rel = release(base, data, digest=False)
    check('without any checksum the update is refused', raises(lambda: updates.stage(rel), 'no checksum'))

    rel = release(base, data)
    rel['sha256'] = '0' * 64
    check('a download whose checksum differs is refused', raises(lambda: updates.stage(rel), 'damaged'))
    rel = release(base, data)
    rel['size'] = len(data) - 1
    check('a download larger than the release says is refused', raises(lambda: updates.stage(rel), 'larger'))
    rel = release(base, data)
    rel['size'] = len(data) + 1
    check('a download shorter than the release says is refused', raises(lambda: updates.stage(rel), 'stopped'))
    rel = release(base, data)
    rel['url'] = 'https://example.com/TotK-Notes.zip'
    with patched(updates, TEST_URL=''):
        check('a download from anywhere but the repository is refused', raises(lambda: updates.stage(rel), 'does not look'))
        check("the repository's own release files are taken", updates._url_ok(updates.DOWNLOADS + 'v1.0.1/TotK-Notes.zip'))

    for name, words in (('TotK Notes/../evil.exe', 'outside'), ('Other/TotK Notes.exe', 'outside'), ('C:/evil.exe', 'outside')):
        rel = release(base, make_zip(dict(GOOD, **{name: b'x'})))
        check(f'a zip holding {name} is refused', raises(lambda: updates.stage(rel), words))
    rel = release(base, make_zip({'TotK Notes/web/app.js': b'x'}))
    check('a zip without the program is refused', raises(lambda: updates.stage(rel), 'no TotK Notes.exe'))
    rel = release(base, b'not a zip at all')
    check('a file that is no zip is refused', raises(lambda: updates.stage(rel), 'not a readable zip'))
    check('nothing is left unzipped by a refused update', not os.path.exists(os.path.join(t.DATA, 'update', '1.0.1', 'TotK Notes', 'evil.exe')))


class Proc:
    """A made-up started program: poll() is None while it runs; it writes the start marker if it starts well, else
    ends with code (1: an error, 0: a clean end, as a closed dialog)."""
    def __init__(self, cmd, ok, code=1, hang=False):
        self.cmd, self.ok, self.code, self.hang, self.killed = cmd, ok, code, hang, False
        if ok:
            with open(updates._marker(), 'w') as f:
                f.write('1')

    def poll(self):
        return None if (self.ok or self.hang) and not self.killed else self.code

    def kill(self):
        self.killed = True
        KILLED.append(self.cmd)

    def wait(self, seconds=None):
        return self.code


KILLED = []


def folder(path, files):
    os.makedirs(path, exist_ok=True)
    for n, data in files.items():
        with open(os.path.join(path, n), 'w') as f:
            f.write(data)


def read(path):
    with open(path) as f:
        return f.read()


def checks_finish(tmp):
    """The new program's half (finish), with every program start made up."""
    prog, new = os.path.join(tmp, 'Games', 'TotK Notes'), os.path.join(tmp, 'data', 'update', '1.0.1', 'TotK Notes')
    retry = updates._retry

    # (the old version's own README.txt, the new one's own LICENSE: names a program folder may hold, updates.KNOWN)
    def run(new_starts=True, old_closes=True, hold=None, extra=None, code=1, start_fails=False, hang=False):
        import shutil
        for p in (prog, prog + '.old', prog + '.new', new):
            shutil.rmtree(p, ignore_errors=True)
        folder(prog, dict({'TotK Notes.exe': 'old', 'README.txt': 'x'}, **({extra: 'mine'} if extra else {})))
        folder(new, {'TotK Notes.exe': 'new', 'LICENSE': 'x'})
        started = []

        def start(exe, *args):
            started.append(exe)
            if start_fails and read(exe) == 'new':
                raise OSError('access denied')
            return Proc(exe, new_starts or read(exe) == 'old', code, hang and read(exe) == 'new')
        held = open(os.path.join(prog, hold), 'a') if hold else None
        try:
            with patched(updates, start=start, _wait_pid=lambda pid, s: old_closes, WAIT_NEW=2,
                         _retry=lambda fn, seconds=10: retry(fn, 0.5)), patched(sys, executable=os.path.join(new, 'TotK Notes.exe')):
                res = updates.finish(['1234', prog])
        finally:
            if held:
                held.close()
        r = updates.last_result()
        return res, r, started

    res, r, started = run()
    check('finish: the new version is put in place of the program folder', read(os.path.join(prog, 'TotK Notes.exe')) == 'new'
          and os.path.exists(os.path.join(prog, 'LICENSE')) and not os.path.exists(os.path.join(prog, 'README.txt')))
    check('finish: the old folder and the copy beside it are removed once the new one has started',
          not os.path.exists(prog + '.old') and not os.path.exists(prog + '.new'))
    check('finish: the new program is started from the program folder', started == [os.path.join(prog, 'TotK Notes.exe')], started)
    check('finish: the result says it worked, with the new release', res == {'ok': True} and r and r['ok'] and r['release'] == updates.RELEASE, (res, r))

    res, r, started = run(new_starts=False)
    check('a new version that stops at start: the old folder is put back', read(os.path.join(prog, 'TotK Notes.exe')) == 'old'
          and os.path.exists(os.path.join(prog, 'README.txt')) and not os.path.exists(prog + '.old'))
    check('... and started again', started == [os.path.join(prog, 'TotK Notes.exe')] * 2, started)
    check('... and the result says why', r and not r['ok'] and 'stopped' in r['error'], r)

    KILLED.clear()
    res, r, started = run(new_starts=False, hang=True)
    check('a new version that never starts its server (hung, or an error dialog): it is ended and the old one put back',
          KILLED == [os.path.join(prog, 'TotK Notes.exe')] and read(os.path.join(prog, 'TotK Notes.exe')) == 'old'
          and not os.path.exists(prog + '.old') and r and not r['ok'] and 'did not start' in r['error'], (KILLED, r))

    res, r, started = run(new_starts=False, code=0)
    check('a new version that ends cleanly at start (a closed dialog) is kept', read(os.path.join(prog, 'TotK Notes.exe')) == 'new'
          and r and r['ok'], r)

    res, r, started = run(start_fails=True)
    check('a new version that cannot be started: the old folder is put back and started',
          read(os.path.join(prog, 'TotK Notes.exe')) == 'old' and started[-1] == os.path.join(prog, 'TotK Notes.exe')
          and r and not r['ok'] and 'could not be started' in r['error'], (started, r))

    res, r, started = run(extra='My save backup.zip')
    check("a program folder holding the player's own files: nothing is changed or removed",
          read(os.path.join(prog, 'TotK Notes.exe')) == 'old' and read(os.path.join(prog, 'My save backup.zip')) == 'mine'
          and not os.path.exists(prog + '.old') and not os.path.exists(prog + '.new'))
    check('... the old version is started again, and the result names the files', r and not r['ok']
          and 'My save backup.zip' in r['error'] and started == [os.path.join(prog, 'TotK Notes.exe')], (started, r))

    res, r, started = run(hold='README.txt')
    check('a program folder held open: nothing is changed', read(os.path.join(prog, 'TotK Notes.exe')) == 'old'
          and not os.path.exists(prog + '.old') and not os.path.exists(prog + '.new'))
    check('... the old version is started again, and the result says why', started == [os.path.join(prog, 'TotK Notes.exe')]
          and r and not r['ok'] and 'could not be replaced' in r['error'], (started, r))

    res, r, started = run(old_closes=False)
    check('an old version that does not close: nothing is changed or started', read(os.path.join(prog, 'TotK Notes.exe')) == 'old'
          and not started and r and not r['ok'] and 'did not close' in r['error'], (started, r))
    check('finish ignores arguments it cannot read', updates.finish(['x']) is None)

    def boom(*a):
        raise RuntimeError('made-up')
    with patched(updates, _wait_pid=lambda pid, s: True, not_ours=boom):
        res = updates.finish(['1234', prog])
    r = updates.last_result()
    check('an error nothing expected: the result still says it', r and not r['ok'] and 'made-up' in r['error'], r)


def checks_install(base, tmp):
    """The running version's half: the check from the card, then the update."""
    prog = os.path.join(tmp, 'Games2', 'TotK Notes')
    folder(prog, {'TotK Notes.exe': 'old'})
    release(base, make_zip(GOOD))
    started, closed = [], []
    with patched(updates, _S={'state': None, 'latest': None, 'got': 0, 'error': '', 'by_itself': False}, FROZEN=False, TEST_URL=f'{base}/latest',
                 start=lambda exe, *a: started.append((exe, a)), program_folder=lambda: prog):
        updates._S.update(state='available', latest=updates.latest())
        folder(prog, {'Other game.exe': 'x'})
        import shutil
        shutil.rmtree(os.path.join(t.DATA, 'update', '1.0.1'), ignore_errors=True)   # (staged by checks_release)
        updates.install(lambda: closed.append(1))
        end = time.time() + 5
        while updates.status(False)['state'] == 'downloading' and time.time() < end:
            time.sleep(0.05)
        s = updates.status(False)
        check("install refuses a program folder holding the player's own files, before downloading",
              s['state'] == 'failed' and 'Other game.exe' in s['error'] and not started and not closed
              and not os.path.exists(os.path.join(t.DATA, 'update', '1.0.1')), s)
        os.remove(os.path.join(prog, 'Other game.exe'))
        updates._S.update(state=None, latest=None)
        with patched(updates, TEST_URL=''):
            check('from the source nothing is checked', updates.status(True)['state'] == 'source')
        updates._S['state'] = None
        check('with the setting off nothing is checked', updates.status(False)['state'] == 'off')
        s = updates.status(True)
        end = time.time() + 5
        while s['state'] == 'checking' and time.time() < end:
            time.sleep(0.05)
            s = updates.status(True)
        check('the check finds the newer release', s['state'] == 'available' and s['latest']['release'] == '1.0.1', s)
        check('the page is not sent the download addresses', set(s['latest']) == {'release', 'notes', 'size'}, s['latest'])
        check('install starts', updates.install(lambda: closed.append(1)))
        check('a second install while one runs is refused', not updates.install(lambda: None))
        end = time.time() + 10
        while not closed and time.time() < end:
            time.sleep(0.05)
        want = (os.path.join(t.DATA, 'update', '1.0.1', 'TotK Notes', 'TotK Notes.exe'), ('--finish-update', str(os.getpid()), prog))
        check('install starts the new program with the contract\'s arguments, then closes the app', started == [want] and closed == [1], (started, closed))
        check('the state is "closing"', updates.status(True)['state'] == 'closing')

        SITE['/latest']['tag_name'] = 'v' + updates.RELEASE
        updates._S.update(state=None, latest=None)
        s = updates.status(True)
        while s['state'] == 'checking':
            time.sleep(0.05)
            s = updates.status(True)
        check('the same release on GitHub: up to date, and its text can be read ("What\'s new?")', s['state'] == 'current'
              and s['latest'] == {'release': updates.RELEASE, 'notes': SITE['/latest']['body'], 'size': SITE['/latest']['assets'][0]['size']}, s)
        check('... which cannot be installed over itself', not updates.install(lambda: closed.append(2)) and updates.status(True)['state'] == 'current')
        SITE['/latest']['tag_name'] = 'v0.9.9'
        updates.check_now()
        while updates.status(True)['state'] == 'checking':
            time.sleep(0.05)
        s = updates.status(True)
        check('an older one on GitHub than this: up to date, and nothing said of it', s['state'] == 'current' and s['latest'] is None, s)
        SITE.clear()
        updates.check_now()
        while updates.status(True)['state'] == 'checking':
            time.sleep(0.05)
        check('no release found: "none", no error', updates.status(True)['state'] == 'none')

        # "Update by itself": the start's check goes straight on to the update.
        def first_check(update_with):
            updates._S.update(state=None, latest=None, by_itself=False)
            s = updates.status(True, update_with)
            end = time.time() + 10
            while s['state'] in ('checking', 'downloading') and time.time() < end:
                time.sleep(0.05)
                s = updates.status(True)
            return s
        release(base, make_zip(GOOD))
        started.clear()
        closed.clear()
        updates._clear_result()
        s = first_check(None)
        check('without "Update by itself" a new release waits for the button', s['state'] == 'available' and not started, s)
        s = first_check(lambda: closed.append(1))
        end = time.time() + 5
        while not closed and time.time() < end:
            time.sleep(0.05)
        check('with "Update by itself" the check updates at once, and tells the page', s['state'] == 'closing' and s['byItself']
              and len(started) == 1 and closed == [1], (s, started, closed))
        started.clear()
        closed.clear()
        with patched(updates, RELEASE='1.0.1'):
            updates.write_result(False, 'made-up failure')
        s = first_check(lambda: closed.append(1))
        check('... but not to a release whose update failed before: that one waits for the button',
              s['state'] == 'available' and not started and not closed, (s, started))
        updates._clear_result()


def checks_local():
    check('the test address is only taken on this PC', updates._local('http://127.0.0.1:8798/latest')
          and not updates._local('http://127.0.0.1:1@evil.example/latest') and not updates._local('https://127.0.0.1:1/')
          and not updates._local('http://127.0.0.1.evil.example/'))


def checks_result(tmp):
    updates.write_result(True)
    check('a fresh result is shown', updates.last_result() == {'ok': True, 'release': updates.RELEASE, 'error': ''})
    with patched(updates, _STARTED=time.time() + updates.RECENT + 60):
        check('an old result is not', updates.last_result() is None)


def main():
    httpd = ThreadingHTTPServer(('127.0.0.1', 0), Site)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = f'http://127.0.0.1:{httpd.server_address[1]}'
    try:
        # (the running version is taken as 1.0.0 whatever the app's own number, so that the made-up v1.0.1 is newer)
        with scratch() as tmp, patched(t, DATA=os.path.join(tmp, 'data')), patched(updates, TEST_URL=f'{base}/latest'), \
                patched(updates, RELEASE='1.0.0'):
            os.makedirs(t.DATA)
            checks_local()
            checks_release(base, tmp)
            checks_result(tmp)
            checks_finish(tmp)
            checks_install(base, tmp)
    finally:
        httpd.shutdown()
    done()


if __name__ == '__main__':
    main()
