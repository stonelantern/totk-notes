"""The pictures of what the voice memories are about, one for each of the 240: photographs taken for this app in the game itself
(docs/RESEARCH.md "The memories' pictures, taken in the game"). They are neither in this repository nor in the program but in a
repository of their own, PICTURES, as one zip: the app fetches it once, by itself, and keeps it in its data folder. Without them
all works as with them: a memory then shows the picture cut out of the player's own film (web/voicepic.js), or its piece of the map.

What goes out: that one download from GitHub, which carries the app's name and release number (its User-Agent) and nothing about
the player. It is not made while the gear's "Check for updates" is off, which is the player's word on whether the app goes out by
itself; the Voice Memories page then has a button for it (web/voice.js voicePhotosHtml).

A set is named by its number and known by its size and SHA-256 (SET), so another file in its place is refused. A newer set is a
new number here: the app then fetches that one, and the older goes once the newer is there."""
import hashlib
import http.client
import os
import re
import shutil
import threading
import time
import urllib.error
import urllib.request
import zipfile

import totkfmt as t
import updates
import voicememories

PICTURES = 'stonelantern/totk-notes-pictures'
SET = {'no': 1, 'pictures': 240, 'size': 12930866, 'sha256': '92d9c92dcd5094d74064121968dea846d8ca090fb6900de4ca55ef8a64a32923'}
NAME = 'voice-memory-pictures.zip'
ENTRY = re.compile(r'((?:zelda|rauru|kohga)-[1-9]\d{0,2})\.webp')
MOST_ONE = 2 << 20              # bytes one picture may have (they have some 54 KB)
# A try that found no way out to GitHub is made again after so many seconds: a PC just woken has no network for a while, and a player who
# connects later need not start the app again. What GitHub answered (that there is no such file) is final until the next start, but for its
# own troubles (5xx, and 429: asked too often).
AGAIN = (30, 300, 1800, 7200)

# Tests only, as updates.TEST_URL: a made-up set served on this PC.
TEST_URL = os.environ.get('TOTKNOTES_PICTURES_URL', '')
if updates.FROZEN or not updates._local(TEST_URL):
    TEST_URL = ''

_LOCK = threading.Lock()
_S = {'state': 'none', 'error': ''}         # none, getting, or failed: why


def home():
    return os.path.join(t.DATA, 'voice-pictures')


def have():
    """The number of the set that is there, 0 for none: this version's, or until that is fetched the one before. (A set's folder is given its
    name once every picture of it is written.)"""
    try:
        return max((int(n) for n in os.listdir(home()) if n.isdecimal() and int(n) <= SET['no']), default=0)
    except OSError:
        return 0


def path(id_):
    """The full path of a memory's picture, or None."""
    if not ENTRY.fullmatch(f'{id_}.webp'):
        return None
    p = os.path.join(home(), str(have()), f'{id_}.webp')
    return p if os.path.isfile(p) else None


def state():
    """What the page is told: which set there is (0: none yet), and until it is this version's, how the fetching goes and how many MB it has."""
    n = have()
    if n == SET['no']:
        return {'set': n}
    with _LOCK:
        return {'set': n, **_S, 'mb': round(SET['size'] / 1e6)}


def url():
    return TEST_URL or f'https://github.com/{PICTURES}/releases/download/v{SET["no"]}/{NAME}'


def fetch():
    """Downloads the set, checks it, and puts it in its place. Raises updates.UpdateError, or whatever went wrong. (All of it is made in a
    folder of this try's own: another copy of the app may be at the same.)"""
    base = home()
    os.makedirs(base, exist_ok=True)
    work = os.path.join(base, f'new-{os.getpid()}-{time.time_ns()}')           # (not tempfile's: that one Windows opens to this account alone)
    os.makedirs(work)
    part, new = os.path.join(work, NAME), os.path.join(work, 'set')
    h, got = hashlib.sha256(), 0
    try:
        with urllib.request.urlopen(updates._request(url(), 'application/octet-stream'), timeout=updates.TIMEOUT) as r, open(part, 'wb') as f:
            if not r.geturl().startswith('https://') and not TEST_URL:
                raise updates.UpdateError('it was not sent over a secure connection')
            while chunk := r.read(1 << 18):
                got += len(chunk)
                if got > SET['size']:
                    raise updates.UpdateError('it is larger than it should be')
                h.update(chunk)
                f.write(chunk)
        if got != SET['size']:
            raise OSError('it stopped before the end')                          # (the connection's doing: tried again)
        if h.hexdigest() != SET['sha256']:
            raise updates.UpdateError('it is not the file it should be')
        os.makedirs(new)
        with zipfile.ZipFile(part) as z:
            for i in z.infolist():
                if ENTRY.fullmatch(i.filename) and i.file_size <= MOST_ONE:     # (its README stays where it is)
                    with z.open(i) as src, open(os.path.join(new, i.filename), 'wb') as f:
                        shutil.copyfileobj(src, f)
        if len(os.listdir(new)) != SET['pictures']:
            raise updates.UpdateError('some of the pictures are not in it')
        if not updates._retry(lambda: os.rename(new, os.path.join(base, str(SET['no'])))) and have() != SET['no']:
            raise updates.UpdateError('Windows did not let the app put them in their place')
    finally:
        shutil.rmtree(work, ignore_errors=True)
    for n in os.listdir(base):
        if n != str(SET['no']):
            shutil.rmtree(os.path.join(base, n), ignore_errors=True)


def _now(state, error=''):
    """How the fetching goes now: the pages are told at each change, as they ask for the list again (and the pictures show)."""
    with _LOCK:
        _S.update(state=state, error=error)
    with voicememories.MEMORIES.lock:
        voicememories.MEMORIES.changed()


def _passing(e):
    """Whether a try that went wrong so is worth making again: the way to GitHub failed, not what came of it."""
    if isinstance(e, urllib.error.HTTPError):
        return e.code >= 500 or e.code == 429
    return isinstance(e, (OSError, http.client.HTTPException))


def _run(waits, may):
    for n, wait in enumerate((0, *waits)):
        if n:
            time.sleep(wait)
            with _LOCK:
                if have() == SET['no'] or not may():
                    return
                if _S['state'] == 'getting':        # (the player pressed the page's button meanwhile, and that one is at it)
                    continue
                _S['state'] = 'getting'
        _now('getting')
        try:
            fetch()
        except Exception as e:                      # (whatever it is: a state left at 'getting' would never be tried again)
            why = str(e) if isinstance(e, updates.UpdateError) else updates._reason(e)
            print(f"voice memories: their pictures could not be fetched ({why})")
            _now('failed', why)
            if not _passing(e):
                return
        else:
            print('voice memories: their pictures fetched')
            return _now('none')


def start(waits=(), may=lambda: True):
    """Fetches the set in the background, where it is not there and nothing fetches it yet: once, and again after so many seconds each as long
    as there is no way out to GitHub and may() still allows it. True where it began."""
    with _LOCK:
        if have() == SET['no'] or _S['state'] == 'getting' or not (SET['size'] or TEST_URL):
            return False
        _S.update(state='getting', error='')
    threading.Thread(target=_run, args=(waits, may), daemon=True, name='voice pictures').start()
    return True


def at_start(prefs):
    """The app's start (totknotes.main): fetched where they are not there, unless the player wants no checks for updates, so nothing that goes
    out by itself. prefs() gives the page's settings as they are then: asked again before every try."""
    def may():
        return prefs().get('totknotes.updatecheck') != '0'
    return may() and start(AGAIN, may)


def report():
    """The report's line (gamereport.game_report)."""
    s = state()
    return [f"voice memories' own pictures: {'set ' + str(s['set']) if s['set'] else 'none yet'}"
            + (f" (set {SET['no']}: {s['state']}{', ' + s['error'] if s['error'] else ''})" if 'state' in s and SET['size'] else '')]
