"""Updates in one click (PLANNED.md "Before release", 1): the app asks GitHub for the newest release and, on the
player's word, downloads it, checks it, and puts it in place of the program folder. The player's data
(%LOCALAPPDATA%/TotK Notes: the map built from their game, settings, notes) stays as it is.

What goes out: one request to GitHub's public releases API (api.github.com, no account or key), when the gear's
TotK Notes card first shows that the setting "Check for updates" is on (the default), or when the player presses
"Check now". It carries the app's name and release number (its User-Agent) and nothing about the player. Only the
packaged program checks: from the source, update with git. (The app's one other request by itself: voicepictures.py.)

The contract between versions. The running version does the first half and the NEW version's program the second, so
every later version must keep all of this, as the 1.0.0 program will call it:
- A release is a published GitHub release of RELEASES (not a draft or a prerelease) tagged 'v' and three numbers
  (v1.0.1), with the asset ASSET (one top folder, TOP, holding EXE) and its SHA-256: GitHub's own `digest` of the asset,
  or else the asset ASSET + '.sha256' (build.py writes it beside the zip).
- The running version unzips it into <data>/update/<release>/ and starts the new program from there:
      "<data>/update/<release>/TotK Notes/TotK Notes.exe" --finish-update <pid> <program folder>
  and then closes. <pid> is its own process id, <program folder> the folder its program runs from.
- The new program (finish, at the top of totknotes.main: before the single-instance check, the log and the game) waits
  for <pid> to end, moves <program folder> to '<program folder>.old', copies itself into its place and starts it there.
  It writes <data>/update/result.json, {"ok": true or false, "release": "1.0.1", "error": the reason in words}, which
  whichever version runs next shows. Should the new program stop before its server is up, the old folder is put back
  and started: a failed update leaves the old version running.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile

# The environment this program started with, before totknotes.py set the game folder (TOTK_RECOMP) and WebView2's
# arguments: the new program gets this one, so that it reads config.json as a fresh start does (a game folder chosen
# in the gear since this start is used, as the gear promises). totknotes.py imports this module before it changes
# anything. The PyInstaller loader's own variables are left out: they would make the new program take the old one's
# files for its own (PyInstaller's documentation; PYINSTALLER_RESET_ENVIRONMENT asks its loader to start afresh).
START_ENV = {k: v for k, v in os.environ.items() if not k.upper().startswith(('_PYI', '_MEI'))}

RELEASE = '1.5.2'               # this version: tag v1.5.2 on GitHub; build.py writes it into version.txt
RELEASES = 'stonelantern/totk-notes'
API = f'https://api.github.com/repos/{RELEASES}/releases/latest'
DOWNLOADS = f'https://github.com/{RELEASES}/releases/download/'
ASSET, TOP, EXE = 'TotK-Notes.zip', 'TotK Notes', 'TotK Notes.exe'
MAX_ZIP = 400 << 20             # bytes the download may have (the 1.0.0 zip: 26 MB)
MAX_UNZIPPED = 2 << 30          # bytes its files may have together (61 MB unzipped)
MOST_NOTES = 20000              # characters of a release's text (1.0.0's had 3,969: at the 4,000 of before, a longer one lost its end)
TIMEOUT = 20                    # s for GitHub to answer a request, or to send the next part of the download
WAIT_OLD = 60                   # s the new program waits for the old one to close
WAIT_NEW = 90                   # s it waits for the new one to have its server up (a data rebuild comes after that)
RECENT = 600                    # s after which an update's result is no longer shown
FROZEN = getattr(sys, 'frozen', False)
# The entries of a program folder that are TotK Notes' own: what every build ships (build.py stops a build that ships
# another one), and what Windows adds. The update replaces the whole folder, so it is refused while the folder holds
# anything else (a player who put the program among other files would lose them). Only ever add names.
KNOWN = {'totk notes.exe', '_internal', 'mc_decode-source', 'license', 'readme.txt', 'third_party_notices.txt',
         'version.txt', 'desktop.ini', 'thumbs.db'}


def _local(url):
    """True for an http address on this PC itself (127.0.0.1, by the parsed host: '...127.0.0.1:1@elsewhere' is not)."""
    from urllib.parse import urlparse
    try:
        u = urlparse(url)
        return u.scheme == 'http' and u.hostname == '127.0.0.1'
    except ValueError:
        return False


# Tests only (spike/test_updates.py, the gear's card on a test server): a made-up release served on this PC. Ignored by
# the packaged program, and so is any address not on this PC.
TEST_URL = os.environ.get('TOTKNOTES_UPDATE_URL', '')
if FROZEN or not _local(TEST_URL):
    TEST_URL = ''


class UpdateError(Exception):
    """A reason the update cannot go on, in words for the player."""


def home():
    """<data>/update: the download, the unzipped new version, and the result."""
    import totkfmt
    return os.path.join(totkfmt.DATA, 'update')


def program_folder():
    """The folder the running program is in, or None from the source (nothing to replace)."""
    return os.path.dirname(os.path.abspath(sys.executable)) if FROZEN else None


def parse(tag):
    """(1, 0, 1) from 'v1.0.1' or '1.0.1'; None for anything else."""
    m = re.fullmatch(r'v?(\d{1,4})\.(\d{1,4})\.(\d{1,4})', str(tag or '').strip())
    return tuple(int(x) for x in m.groups()) if m else None


def _request(url, accept='application/json'):
    return urllib.request.Request(url, headers={'User-Agent': f'TotK-Notes/{RELEASE}', 'Accept': accept})


def _url_ok(url):
    """Where a download may come from: the repository's own release files on GitHub (it may then send the file from
    its download servers: the checksum given by api.github.com is what proves the file is the one published)."""
    return isinstance(url, str) and (_local(url) if TEST_URL else url.startswith(DOWNLOADS))


def latest():
    """The newest release, {'release', 'notes', 'url', 'size', 'sha256' or None, 'sha_url' or None}, or None when
    there is none to be had: no release yet, or the repository not public (GitHub then answers 404)."""
    try:
        with urllib.request.urlopen(_request(TEST_URL or API, 'application/vnd.github+json'), timeout=TIMEOUT) as r:
            data = json.loads(r.read(1 << 20))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise
    if not isinstance(data, dict) or data.get('draft') or data.get('prerelease'):
        return None
    rel = parse(data.get('tag_name'))
    assets = {a.get('name'): a for a in data.get('assets') or [] if isinstance(a, dict)}
    zipped = assets.get(ASSET)
    if rel is None or not zipped:
        return None
    digest = str(zipped.get('digest') or '').lower()
    side = assets.get(ASSET + '.sha256') or {}
    return {'release': '.'.join(map(str, rel)), 'notes': str(data.get('body') or '')[:MOST_NOTES],
            'url': zipped.get('browser_download_url'), 'size': zipped.get('size'),
            'sha256': digest[7:] if re.fullmatch(r'sha256:[0-9a-f]{64}', digest) else None,
            'sha_url': side.get('browser_download_url')}


def newer(rel):
    return rel is not None and parse(rel['release']) > parse(RELEASE)


def not_writable(prog):
    """Why the program folder cannot be replaced, or None: it is renamed in its parent folder and made again, so both
    must take a new file (a folder under Program Files, or read-only, does not)."""
    for d, what in ((prog, 'its folder'), (os.path.dirname(prog), 'the folder it is in')):
        p = os.path.join(d, f'.totknotes-write-test-{os.getpid()}')
        try:
            with open(p, 'w'):
                pass
            os.remove(p)
        except OSError:
            return (f"Windows doesn't let TotK Notes change {what} ({d}). Move the TotK Notes folder somewhere of "
                    'your own (Documents, for example), or download the new version yourself.')
    return None


def not_ours(prog, new=None):
    """Why the program folder may not be replaced as a whole, or None: it holds entries that are not TotK Notes' own
    (KNOWN, and those of the new version's folder new), or it is a drive's top folder."""
    if os.path.dirname(prog) == prog:
        return f'TotK Notes runs from the top of a drive ({prog}): put it in a folder of its own to update it.'
    try:
        mine = KNOWN | ({n.lower() for n in os.listdir(new)} if new else set())
        other = sorted(n for n in os.listdir(prog) if n.lower() not in mine)
    except OSError as e:
        return f'Its folder could not be read ({e}).'
    if other:
        return (f"Its folder ({prog}) holds files that are not TotK Notes' ({', '.join(other[:4])}"
                f"{' ...' if len(other) > 4 else ''}), which the update would remove: put TotK Notes in a folder of its "
                'own, or move those files out.')
    return None


def _sha256_of(rel):
    if rel.get('sha256'):
        return rel['sha256']
    if not _url_ok(rel.get('sha_url')):
        raise UpdateError('The release has no checksum to check the download against.')
    with urllib.request.urlopen(_request(rel['sha_url'], 'application/octet-stream'), timeout=TIMEOUT) as r:
        m = re.match(rb'\s*([0-9a-fA-F]{64})\b', r.read(4096))
    if not m:
        raise UpdateError("The release's checksum file could not be read.")
    return m.group(1).decode().lower()


def stage(rel, progress=lambda got: None):
    """Downloads the release, checks its size and SHA-256, and unzips it into home()/<release>; returns the new
    program's path there."""
    size = rel.get('size')
    if not isinstance(size, int) or not 0 < size <= MAX_ZIP or not _url_ok(rel.get('url')):
        raise UpdateError('The release on GitHub does not look like a TotK Notes release.')
    want = _sha256_of(rel)
    base = home()
    os.makedirs(base, exist_ok=True)
    part = os.path.join(base, ASSET + '.part')
    h, got = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(_request(rel['url'], 'application/octet-stream'), timeout=TIMEOUT) as r, open(part, 'wb') as f:
            if not r.geturl().startswith('https://') and not TEST_URL:
                raise UpdateError('The download was not sent over a secure connection.')
            while True:
                chunk = r.read(1 << 18)
                if not chunk:
                    break
                got += len(chunk)
                if got > size:
                    raise UpdateError('The download is larger than the release says.')
                h.update(chunk)
                f.write(chunk)
                progress(got)
        if got != size:
            raise UpdateError('The download stopped before the end. Try again.')
        if h.hexdigest() != want:
            raise UpdateError('The download was damaged (its checksum does not match the release). Try again.')
        dest = os.path.join(base, rel['release'])
        _remove(dest)
        _unzip(part, dest)
    finally:
        try:
            os.remove(part)
        except OSError:
            pass
    return os.path.join(dest, TOP, EXE)


def _unzip(path, dest):
    """Unzips the release, with every name checked first: all inside one TOP folder, none leaving it, EXE there."""
    try:
        with zipfile.ZipFile(path) as z:
            infos = z.infolist()
            total = 0
            for i in infos:
                parts = i.filename.replace('\\', '/').split('/')
                if parts[0] != TOP or '..' in parts or ':' in i.filename or i.filename.startswith('/'):
                    raise UpdateError(f'The release holds a file outside its folder ({i.filename}).')
                total += i.file_size
            if total > MAX_UNZIPPED:
                raise UpdateError('The release unzips larger than any TotK Notes version.')
            if f'{TOP}/{EXE}' not in {i.filename for i in infos}:
                raise UpdateError(f'The release has no {EXE}.')
            z.extractall(dest)
    except zipfile.BadZipFile as e:
        raise UpdateError(f'The release is not a readable zip ({e}).')


def _remove(path):
    """Removes a folder and all in it; False if some of it stays (a file in use)."""
    if not os.path.exists(path):
        return True
    shutil.rmtree(path, ignore_errors=True)
    return not os.path.exists(path)


def _retry(fn, seconds=10):
    """fn() until it no longer raises OSError (a folder held for a moment by Explorer or a virus scanner), for up to
    seconds; True if it worked."""
    end, wait = time.time() + seconds, 0.2
    while True:
        try:
            fn()
            return True
        except OSError:
            if time.time() > end:
                return False
            time.sleep(wait)
            wait = min(wait * 2, 2)


def start(exe, *args):
    """Starts a program of the app's, detached from this one, with the environment this one started with. Its working
    folder is the data folder, not the program's: a program folder that is a process's working folder cannot be
    renamed, and the browser processes the app starts keep the working folder they are given."""
    env = dict(START_ENV, PYINSTALLER_RESET_ENVIRONMENT='1')
    flags = 0x00000008 | 0x00000200        # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen([exe, *args], cwd=os.path.dirname(home()), env=env, close_fds=True, creationflags=flags)


# The running version's half: the check and the install, for the gear's card (server.py /api/update).
_LOCK = threading.Lock()
_STARTED = time.time()
_S = {'state': None, 'latest': None, 'got': 0, 'error': '', 'by_itself': False}


def _set(**kw):
    with _LOCK:
        _S.update(kw)


def status(auto, update_with=None):
    """What the gear's TotK Notes card shows. The first call with auto (the setting "Check for updates") starts the
    check of this run; given update_with (the setting "Auto Update": close_app), that check goes on to update when
    it finds a new version, as the Update button would."""
    with _LOCK:
        if _S['state'] is None:
            if not FROZEN and not TEST_URL:
                _S['state'] = 'source'
            elif auto:
                _S.update(state='checking', by_itself=update_with is not None)
                threading.Thread(target=_check, args=(update_with,), daemon=True, name='update check').start()
        s = dict(_S, release=RELEASE, state=_S['state'] or 'off')
    s['byItself'] = bool(s.pop('by_itself', False))
    s['result'] = last_result()
    if s['latest']:
        s['latest'] = {k: s['latest'][k] for k in ('release', 'notes', 'size')}
    return s


def check_now():
    with _LOCK:
        if _S['state'] in ('checking', 'downloading', 'closing') or (not FROZEN and not TEST_URL):
            return False
        _S.update(state='checking', error='')
    threading.Thread(target=_check, daemon=True, name='update check').start()
    return True


def _check(update_with=None):
    try:
        rel = latest()
    except (OSError, ValueError) as e:
        # (urllib's errors are OSErrors: no connection, a timeout, GitHub's other answers)
        return _set(state='offline', error=_reason(e))
    if not newer(rel):
        # (this version's own text goes along: the gear's "What's new?", and the popup after an update made by itself)
        return _set(state='current' if rel else 'none', latest=rel if rel and parse(rel['release']) == parse(RELEASE) else None)
    _set(state='available', latest=rel)
    # Updating by itself, except to a release whose update already failed here (the result says so, however old):
    # that one waits for the player's button, or it would be tried again at every start.
    if update_with is not None and not failed_before(rel['release']):
        print(f'update: {rel["release"]} found, updating by itself (the setting "Auto Update")')
        install(update_with)


def failed_before(release):
    """True if the last update's result is a failure of the update to release."""
    try:
        with open(_result_path(), encoding='utf-8') as f:
            r = json.load(f)
        return isinstance(r, dict) and not r.get('ok') and r.get('release') == release
    except (OSError, ValueError):
        return False


def _reason(e):
    if isinstance(e, urllib.error.HTTPError):
        return f'GitHub answered {e.code}'
    if isinstance(e, urllib.error.URLError):
        return 'no connection to GitHub'
    return str(e) or type(e).__name__


def install(close_app):
    """Starts the update to the release the check found; close_app() closes this program's windows once the new
    program is waiting for it."""
    with _LOCK:
        if _S['state'] not in ('available', 'failed') or not _S['latest']:
            return False
        rel = _S['latest']
        _S.update(state='downloading', got=0, error='')
    threading.Thread(target=_install, args=(rel, close_app), daemon=True, name='update').start()
    return True


def _install(rel, close_app):
    import applog
    try:
        prog = program_folder()
        if prog is None:
            raise UpdateError('Running from the source: update it with git.')
        why = not_writable(prog)
        if why:
            raise UpdateError(why)
        why = not_ours(prog)
        if why:
            raise UpdateError(why)
        exe = stage(rel, lambda got: _set(got=got))
        why = not_ours(prog, os.path.dirname(exe))
        if why:
            raise UpdateError(why)
        _clear_result()
        start(exe, '--finish-update', str(os.getpid()), prog)
        print(f'update: {RELEASE} -> {rel["release"]}, the new program started; closing')
    except UpdateError as e:
        return _set(state='failed', error=str(e))
    except Exception as e:
        applog.note('update', e)
        return _set(state='failed', error=_reason(e) if isinstance(e, OSError) else applog.describe(e))
    _set(state='closing')
    time.sleep(1.5)                  # (the page shows "closing" first)
    close_app()


# The result of the last update, for whichever version runs next.
def _result_path():
    return os.path.join(home(), 'result.json')


def write_result(ok, error=''):
    import totkfmt
    os.makedirs(home(), exist_ok=True)
    totkfmt.write_json(_result_path(), {'ok': ok, 'release': RELEASE, 'error': error, 'time': time.time()})


def _clear_result():
    try:
        os.remove(_result_path())
    except OSError:
        pass


def last_result():
    """The last update's result while it is news: since shortly before this program started."""
    try:
        with open(_result_path(), encoding='utf-8') as f:
            r = json.load(f)
        if isinstance(r, dict) and float(r.get('time', 0)) > _STARTED - RECENT:
            return {'ok': bool(r.get('ok')), 'release': str(r.get('release', '')), 'error': str(r.get('error', ''))}
    except (OSError, ValueError, TypeError):
        pass
    return None


# The new version's half.
def _marker():
    return os.path.join(home(), 'started')


def started():
    """Called by every start once its server is up: the finishing program waits for this, and the leftovers of an
    update (the unzipped release, the old folder) are removed once it has ended."""
    try:
        os.makedirs(home(), exist_ok=True)
        with open(_marker(), 'w') as f:
            f.write(str(os.getpid()))
    except OSError:
        pass
    if FROZEN:
        threading.Thread(target=_tidy, args=(program_folder(),), daemon=True, name='update tidy').start()


def _tidy(prog, seconds=WAIT_NEW + 30):
    """Removes the update's leftovers: each unzipped release (its program may still be finishing, so this is tried
    until it ends) and the old program folder, once the update's result says it went well."""
    base, end = home(), time.time() + seconds
    here = os.path.normcase(os.path.abspath(sys.executable))
    # Not before an update's result is written: the finishing program, which runs from the unzipped release, has
    # done its work once it has written it (a start that is no update's waits the same, then tidies what is left).
    while not last_result() and time.time() < end:
        time.sleep(1)
    while True:
        left = []
        try:
            names = os.listdir(base)
        except OSError:
            names = []
        for n in names:
            p = os.path.join(base, n)
            if os.path.isdir(p) and parse(n) and not here.startswith(os.path.normcase(p) + os.sep) and not _remove(p):
                left.append(p)
        r = last_result()
        if prog and r and r['ok'] and r['release'] == RELEASE:
            left += [p for p in (prog + '.old', prog + '.new') if not _remove(p)]
        if not left or time.time() > end:
            return
        time.sleep(5)


def _wait_pid(pid, seconds):
    """True once process pid has ended (or never was), False if it still runs after seconds."""
    import ctypes
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.OpenProcess.restype = ctypes.c_void_p
    h = k32.OpenProcess(0x00100000, False, pid)            # SYNCHRONIZE
    if not h:
        return True
    try:
        return k32.WaitForSingleObject(ctypes.c_void_p(h), int(seconds * 1000)) == 0
    finally:
        k32.CloseHandle(ctypes.c_void_p(h))


def finish(args):
    """--finish-update <pid> <program folder>: run by the new program from home()/<release>/TOP (see the contract
    above). Returns what it wrote to result.json."""
    try:
        pid, prog = int(args[0]), os.path.normpath(os.path.abspath(args[1]))
    except (IndexError, ValueError):
        return None
    try:
        return _finish(pid, prog)
    except Exception as e:           # (whatever happens, the result says so)
        return _fail(prog, f'The update stopped: {type(e).__name__}: {e}', restart=False)


def _fail(prog, error, restart=True):
    """Writes the failed result, and starts the program in prog again (the old version, by then) if asked."""
    try:
        write_result(False, error)
    except OSError:
        pass
    if restart and os.path.isfile(os.path.join(prog, EXE)):
        try:
            start(os.path.join(prog, EXE))
        except OSError:
            pass
    return {'ok': False, 'error': error}


def _finish(pid, prog):
    new = os.path.dirname(os.path.abspath(sys.executable))
    old, fresh = prog + '.old', prog + '.new'
    if not _wait_pid(pid, WAIT_OLD):
        return _fail(prog, 'The running version did not close.', restart=False)
    why = not_ours(prog, new)
    if why:
        return _fail(prog, why)
    # The new version is copied beside the program folder first, then the two are swapped by two renames: the folder
    # is without a program only between those, not for the whole copy (a shutdown or a kill there would leave none).
    _remove(old)                     # (leftovers of an update that stopped half way)
    _remove(fresh)
    try:
        shutil.copytree(new, fresh)
    except OSError as e:
        _remove(fresh)
        return _fail(prog, f'The new version could not be copied ({e}).')
    if not _retry(lambda: os.rename(prog, old)):
        _remove(fresh)
        return _fail(prog, f'Its folder could not be replaced: is a file in {prog} open in another program?')
    if not _retry(lambda: os.rename(fresh, prog)):
        if not _retry(lambda: os.rename(old, prog)):
            return _fail(prog, f'The new version could not be put in place, nor the old one put back: it is in {old}.', restart=False)
        _remove(fresh)
        return _fail(prog, 'The new version could not be put in place; the old one is back.')
    try:
        os.remove(_marker())
    except OSError:
        pass
    why = 'The new version stopped as it started'
    try:
        proc = start(os.path.join(prog, EXE))
    except OSError as e:
        proc, why = None, f'The new version could not be started ({e})'
    end = time.time() + WAIT_NEW
    while proc and not os.path.exists(_marker()) and proc.poll() is None and time.time() < end:
        time.sleep(0.25)
    # No server up: the old one is put back. The new one either ended with an error (one nothing caught ends the
    # program with exit code 1), or still runs after WAIT_NEW without its server: hung, or showing the error dialog of
    # PyInstaller's loader (an error before the app's log starts), which keeps the process alive. A program that
    # never started a server is no working update, so it is ended and the old one kept. Only a clean end (0: the
    # player closed the game-folder dialog, or another copy of the app was already running and was brought to the
    # front) is not the new version failing.
    if proc is not None and not os.path.exists(_marker()) and proc.poll() is None:
        why = f'The new version did not start within {WAIT_NEW} s'
        try:
            proc.kill()
            proc.wait(10)
        except (OSError, subprocess.TimeoutExpired):
            pass
    elif proc is not None and (os.path.exists(_marker()) or proc.poll() == 0):
        _remove(old)
        write_result(True)
        return {'ok': True}

    def put_back():
        if os.path.exists(prog):
            shutil.rmtree(prog)          # (raises while a file is still held: retried)
        os.rename(old, prog)
    if not _retry(put_back):
        return _fail(prog, f'{why}, and the old one could not be put back: it is in {old}.', restart=False)
    return _fail(prog, f'{why}; the old one is back.')
