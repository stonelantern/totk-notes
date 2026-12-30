"""Checks how the app fetches its own pictures of what the voice memories are about (app/voicepictures.py), from a made-up set served
on this PC: that it is kept whole or not at all, that another file in its place is refused, what is tried again and what is not,
that nothing goes out where the player wants no checks for updates, and what the server gives the page of it. Nothing goes to
GitHub and nothing is written outside a temporary folder.

  test_voicepictures.py     runs every check; exit code 1 if one fails
"""
import contextlib
import hashlib
import io
import json
import os
import shutil
import subprocess
import threading
import time
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from testkit import check, done, patched, scratch
from test_http import Http
import appstate
import server
import totkfmt as t
import updates
import voicememories
import voicepictures

SITE = {'asked': [], 'body': b'', 'status': 200, 'cut': 0, 'hold': None, 'then': []}


class Site(BaseHTTPRequestHandler):
    """The made-up release's file. cut: so many of the first answers stop half way; hold: an event waited for before the answer; then: what is
    done as each request comes in."""

    def do_GET(self):
        SITE['asked'].append((self.path, self.headers.get('User-Agent')))
        if SITE['then']:
            SITE['then'].pop(0)()
        if SITE['hold']:
            SITE['hold'].wait(10)
        self.send_response(SITE['status'])
        self.send_header('Content-Length', str(len(SITE['body'])))
        self.end_headers()
        if SITE['status'] == 200:
            half, SITE['cut'] = SITE['cut'] > 0, max(0, SITE['cut'] - 1)
            self.wfile.write(SITE['body'][:len(SITE['body']) // 2] if half else SITE['body'])

    def log_message(self, *a):
        pass


def zipped(names):
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as z:
        for n, data in names.items():
            z.writestr(n, data)
    return out.getvalue()


PICTURES = {'zelda-14.webp': b'RIFF the fountain', 'rauru-1.webp': b'RIFF the stump', 'kohga-55.webp': b'RIFF the last'}


def offer(body, no=1, **wrong):
    """Puts a set on the made-up site; what the app is told of it (patched in as voicepictures.SET), right unless said otherwise."""
    SITE.update(asked=[], body=body, status=200, cut=0, hold=None, then=[])
    return {'no': no, 'pictures': len(PICTURES), 'size': len(body), 'sha256': hashlib.sha256(body).hexdigest(), **wrong}


def ended():
    """Every fetching has come to its end."""
    for th in threading.enumerate():
        if th.name == 'voice pictures':
            th.join(20)


def fetched(told, waits=(), **how):
    """One fetching, to its end: what the app's log has of it."""
    with patched(voicepictures, SET=told), contextlib.redirect_stdout(io.StringIO()) as said:
        if not voicepictures.start(waits, **how):
            return None
        ended()
    return said.getvalue()


def until(what, seconds=5):
    end = time.time() + seconds
    while not what() and time.time() < end:
        time.sleep(0.005)
    return bool(what())


def files():
    top = os.path.join(t.DATA, 'voice-pictures')
    return sorted(os.path.relpath(os.path.join(d, n), top).replace('\\', '/') for d, _, names in os.walk(top) for n in names)


def checks(tmp):
    # (a right that the temporary folder itself has not, so that a folder made with no regard to those round it shows)
    subprocess.run(['icacls', t.DATA, '/grant', '*S-1-1-0:(OI)(CI)(R)'], capture_output=True)
    told = offer(zipped({**PICTURES, 'README.md': b'text', 'zelda-0.webp': b'no such', 'link-1.webp': b'nor he', '../zelda-3.webp': b'out',
                         'more/zelda-4.webp': b'deeper', 'zelda-5.exe': b'a program', 'zelda-6.webp': b'0' * ((2 << 20) + 1)}))
    with patched(voicepictures, SET=told):
        check('before: no set, no picture, and how large it is', voicepictures.state() == {'set': 0, 'state': 'none', 'error': '', 'mb': 2} and voicepictures.path('zelda-14') is None,
              voicepictures.state())
        before = voicememories.MEMORIES.load().ver
        said = fetched(told)
        check('fetched, and said so in the log', 'fetched' in said and 'not' not in said, said)
        check('its pictures are there, and of the zip nothing else', files() == sorted(f'1/{n}' for n in PICTURES), files())
        check('... in a folder like any other of the app\'s: whoever may read those may read it', _may_read(os.path.join(voicepictures.home(), '1')) == _may_read(_plain(tmp)), _may_read(os.path.join(voicepictures.home(), '1')))
        check('... nor beside the folder', not os.path.exists(os.path.join(tmp, 'zelda-3.webp')) and not os.path.exists(os.path.join(t.DATA, 'zelda-3.webp')))
        p = voicepictures.path('zelda-14')
        check('a memory has its picture', p and open(p, 'rb').read() == PICTURES['zelda-14.webp'], p)
        check('one that is not there has none; nor has what is no memory', not any(voicepictures.path(i) for i in ('zelda-15', 'zelda-014', '../1/zelda-14', 'zelda-14.webp', '', 'README')))
        check('the page is told of the set, and that the list is a new one', voicepictures.state() == {'set': 1} and voicememories.MEMORIES.ver != before)
        check('the request says which app it is, and no more', SITE['asked'] == [('/set', f'TotK-Notes/{updates.RELEASE}')], SITE['asked'])
        check('there: not fetched again', voicepictures.start() is False and len(SITE['asked']) == 1)

    # a newer set, in an app that knows of it
    newer = offer(zipped({'zelda-14.webp': b'RIFF a better one'}), no=2, pictures=1)
    os.makedirs(os.path.join(voicepictures.home(), 'new-left'))                 # (the app was closed in the middle of a fetching)
    open(os.path.join(voicepictures.home(), 'new-left', voicepictures.NAME), 'wb').close()
    with patched(voicepictures, SET=newer):
        check('an app that knows a newer set shows the older until that is there', open(voicepictures.path('zelda-14'), 'rb').read() == PICTURES['zelda-14.webp'] and voicepictures.state() == {'set': 1, 'state': 'none', 'error': '', 'mb': 0}, voicepictures.state())
        fetched(newer)
        check('... then it has that one, and the older is gone, as is what an earlier try left', files() == ['2/zelda-14.webp'] and voicepictures.state() == {'set': 2}, files())

    # what is refused
    for name, body, wrong in (('another file', zipped(PICTURES), {'sha256': '0' * 64}), ('a larger one', zipped(PICTURES), {'size': 100}), ('no zip', b'<html>not here</html>', {}),
                              ('one without all its pictures', zipped(PICTURES), {'pictures': 4}), ('one whose pictures lie in a folder', zipped({f'set/{n}': b for n, b in PICTURES.items()}), {})):
        told = offer(body, no=3, **wrong)
        said = fetched(told, (0, 0))
        with patched(voicepictures, SET=told):
            st = voicepictures.state()
        check(f'{name} in its place: refused, not asked for again, and nothing of it kept', 'could not be fetched' in said and len(SITE['asked']) == 1 and files() == ['2/zelda-14.webp'] and st['set'] == 2
              and st['state'] == 'failed' and st['error'], (said, SITE['asked'], files(), st))
    told = offer(zipped(PICTURES), no=3)
    SITE['status'] = 404
    fetched(told, (0, 0))
    with patched(voicepictures, SET=told):
        check('GitHub has no such file: asked once, and the page is told why', len(SITE['asked']) == 1 and '404' in voicepictures.state()['error'], voicepictures.state())
    # what is tried again
    told = offer(zipped(PICTURES), no=3)
    SITE['status'] = 503
    fetched(told, (0, 0))
    check('GitHub in trouble of its own: asked again', len(SITE['asked']) == 3, SITE['asked'])
    told = offer(zipped(PICTURES), no=3)
    SITE['cut'] = 2
    fetched(told, (0, 0, 0))
    with patched(voicepictures, SET=told):
        check('a download that stops half way is tried again until it is whole', len(SITE['asked']) == 3 and voicepictures.state() == {'set': 3} and files() == sorted(f'3/{n}' for n in PICTURES), (SITE['asked'], files()))
    told = offer(zipped(PICTURES), no=4)
    with patched(voicepictures, TEST_URL='http://127.0.0.1:9/set'):
        said = fetched(told, (0,))
        with patched(voicepictures, SET=told):
            check('no way out: tried as often as it may be, then left, with the reason', said.count('could not be fetched') == 2 and voicepictures.state()['error'] == 'no connection to GitHub', (said, voicepictures.state()))
    # only one at a time
    told = offer(zipped(PICTURES), no=5)
    SITE['hold'] = threading.Event()
    with patched(voicepictures, SET=told), contextlib.redirect_stdout(io.StringIO()):
        first = voicepictures.start(())
        for _ in range(200):
            if SITE['asked']:
                break
            time.sleep(0.01)
        during, twice = voicepictures.state(), voicepictures.start(())
        SITE['hold'].set()
        ended()
        after = voicepictures.state()
    check('while it is fetched the page is told so, and it is not begun twice', first and during['state'] == 'getting' and twice is False and len(SITE['asked']) == 1, (during, twice))
    check('... and then it is there', after == {'set': 5}, after)
    # the player's button, while the app's own next try waits
    told = offer(zipped(PICTURES), no=6)
    SITE['status'] = 503
    with patched(voicepictures, SET=told), contextlib.redirect_stdout(io.StringIO()) as said:
        voicepictures.start((0.4, 0))
        until(lambda: voicepictures.state().get('state') == 'failed')
        SITE['status'] = 200
        pressed = voicepictures.start()
        ended()
    check('the button, pressed while the next try waits: fetched once, and nothing after it', pressed and len(SITE['asked']) == 2 and said.getvalue().strip().endswith('fetched') and files() == sorted(f'6/{n}' for n in PICTURES), (SITE['asked'], said.getvalue()))
    told = offer(zipped(PICTURES), no=7)
    SITE['status'] = 503
    with patched(voicepictures, SET=told), contextlib.redirect_stdout(io.StringIO()):
        voicepictures.start((0.2,))
        until(lambda: voicepictures.state().get('state') == 'failed')
        SITE.update(status=200, hold=threading.Event())
        voicepictures.start()
        time.sleep(0.5)                                                         # (the waiting one's turn comes while that download runs)
        during = len(SITE['asked'])
        SITE['hold'].set()
        ended()
        after = voicepictures.state()
    check('... and never two downloads at once', during == 2 and len(SITE['asked']) == 2 and after == {'set': 7}, (during, SITE['asked'], after))
    # what the pages are told, and when
    told = offer(zipped(PICTURES), no=8)
    SITE['status'] = 503
    seen = []
    changed = voicememories.MEMORIES.changed
    with patched(voicepictures, SET=told), patched(voicememories.MEMORIES, changed=lambda: (seen.append(voicepictures.state().get('state', 'there')), changed())):
        SITE['then'] = [lambda: None, lambda: SITE.update(status=200)]
        with contextlib.redirect_stdout(io.StringIO()):
            voicepictures.start((0,))
            ended()
    check('the pages are told at each change: fetching, that it failed, fetching again, there', seen == ['getting', 'failed', 'getting', 'there'], seen)
    # what no one thought of
    told = offer(zipped(PICTURES), no=9)

    def odd():
        raise ValueError('something else')
    with patched(voicepictures, fetch=odd):
        said = fetched(told, (0, 0))
    with patched(voicepictures, SET=told):
        st = voicepictures.state()
        check('whatever goes wrong is said, and leaves the button', st['state'] == 'failed' and st['error'] == 'something else' and said.count('could not') == 1, (st, said))
        lines = voicepictures.report()
    check('the report has it', lines == ["voice memories' own pictures: set 8 (set 9: failed, something else)"], lines)
    # at the app's start
    begun = []
    with patched(voicepictures, start=lambda *a: begun.append(a) or True):
        voicepictures.at_start(lambda: {'totknotes.updatecheck': '0'})
        check('at its start the app fetches none where the player wants no checks for updates', not begun)
        voicepictures.at_start(lambda: {'totknotes.updatecheck': '1'})
        voicepictures.at_start(dict)
        check('... and does with that setting on, and where it was never touched', len(begun) == 2)
    told, kept = offer(zipped(PICTURES), no=9), {}
    SITE.update(status=503, then=[lambda: None, lambda: kept.update({'totknotes.updatecheck': '0'})])
    with patched(voicepictures, SET=told, AGAIN=(0, 0, 0)), contextlib.redirect_stdout(io.StringIO()):
        voicepictures.at_start(lambda: kept)
        ended()
        after = voicepictures.state()
    check('a player who turns that setting off is heard before the next try', len(SITE['asked']) == 2 and after['state'] == 'failed', (SITE['asked'], after))
    with patched(voicepictures, SET={'no': 1, 'pictures': 240, 'size': 0, 'sha256': ''}, TEST_URL=''):
        check('an app that knows no set asks for none', voicepictures.start() is False)
    check('its address: the set of that number in the pictures\' own repository', _address() == f'https://github.com/{voicepictures.PICTURES}/releases/download/v7/{voicepictures.NAME}', _address())


def _plain(tmp):
    p = os.path.join(tmp, 'data', 'plain')
    os.makedirs(p, exist_ok=True)
    return p


def _may_read(path):
    """Who may do what with a folder, as Windows has it."""
    said = subprocess.run(['icacls', path], capture_output=True, text=True, errors='replace').stdout.replace(path, '')
    return sorted(line.strip() for line in said.splitlines() if ':(' in line)


def _address():
    with patched(voicepictures, TEST_URL='', SET={'no': 7, 'size': 1, 'sha256': ''}):
        return voicepictures.url()


def routes(tmp):
    httpd = server.Server(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    told = offer(zipped(PICTURES), no=6)
    shutil.rmtree(voicepictures.home())
    try:
        with patched(server, PORT=port), patched(voicepictures, SET=told):
            req, key = Http(port), {'X-TotK-Key': server.KEY, 'Content-Type': 'application/json'}
            check('without the key: refused', req('GET', '/api/voice/photo?id=zelda-14', {}, b'')[0] == 403 and req('POST', '/api/voice/photos', {'Content-Type': 'application/json'}, b'{}')[0] == 403)
            check('before: the list says there is none, and there is no picture', json.loads(req('GET', '/api/voice', key)[2])['photos']['set'] == 0 and req('GET', '/api/voice/photo?id=zelda-14', key)[0] == 404
                  and not SITE['asked'], SITE['asked'])
            st, _, b = req('POST', '/api/voice/photos', key, b'{}')
            ended()
            check('the page\'s button has them fetched', st == 200 and json.loads(b) == {'ok': True} and json.loads(req('GET', '/api/voice', key)[2])['photos'] == {'set': 6}, (st, b))
            st, h, b = req('GET', '/api/voice/photo?id=rauru-1', key)
            check('a picture goes to the page as what it is', st == 200 and b == PICTURES['rauru-1.webp'] and h['content-type'] == ['image/webp'], (st, h))
            check('none of what is no memory', req('GET', '/api/voice/photo?id=..%2F6%2Frauru-1', key)[0] == 404)
    finally:
        httpd.shutdown()
        httpd.server_close()


if __name__ == '__main__':
    site = ThreadingHTTPServer(('127.0.0.1', 0), Site)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    try:
        with scratch() as folder, patched(t, DATA=os.path.join(folder, 'data')), patched(voicepictures, TEST_URL=f'http://127.0.0.1:{site.server_address[1]}/set'), \
                patched(appstate, STATE=object(), CACHE=folder, VOICE_FILE=os.path.join(folder, 'voice.json'), VOICE_DIR=os.path.join(folder, 'voices')), \
                patched(voicememories, MEMORIES=voicememories.Memories()):
            os.makedirs(t.DATA)
            checks(folder)
            routes(folder)
    finally:
        site.shutdown()
    done()
