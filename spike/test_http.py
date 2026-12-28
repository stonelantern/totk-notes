"""Checks who app/server.py answers and what it serves (Handler.guard, inside, read_json, the POST routes): the attacks
the 2026-11-17 audit found or tried (any file through a drive letter or an escaped separator, another site's page, a
made-up Host header, a body that is not JSON), and that the app's own window still gets everything. A real server on a
free port of 127.0.0.1, with a made-up cache, settings file and secret file in a temporary folder; no game, no data of
the player's.

  test_http.py     runs every check; exit code 1 if one fails
"""
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import types
from urllib.parse import quote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
sys.path.insert(0, HERE)

from testkit import patched  # noqa: E402
import server  # noqa: E402
import appstate  # noqa: E402
import areagrid  # noqa: E402

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)


class Http:
    """Raw HTTP/1.0 requests, so that every header (Host, Content-Length) is exactly what the test says."""

    def __init__(self, port):
        self.port = port
        self.host = f'127.0.0.1:{port}'

    def __call__(self, method, path, headers=None, body=b''):
        heads = {'Host': self.host, **(headers or {})}
        if body and 'Content-Length' not in heads:
            heads['Content-Length'] = str(len(body))
        head = f'{method} {path} HTTP/1.0\r\n' + ''.join(f'{k}: {v}\r\n' for k, v in heads.items() if v is not None)
        with socket.create_connection(('127.0.0.1', self.port), timeout=10) as s:
            s.sendall(head.encode() + b'\r\n' + body)
            raw = b''
            while True:
                b = s.recv(65536)
                if not b:
                    break
                raw += b
        top, _, rest = raw.partition(b'\r\n\r\n')
        lines = top.decode('latin-1').split('\r\n')
        status = int(lines[0].split()[1])
        got = {}
        for line in lines[1:]:
            k, _, v = line.partition(':')
            got.setdefault(k.strip().lower(), []).append(v.strip())
        return status, got, rest


def main():
    tmp = tempfile.mkdtemp(prefix='totknotes-test-')
    saved = {k: getattr(server, k) for k in ('_PREFS', 'WINDOWS', 'PORT')}
    shared = {k: getattr(appstate, k) for k in ('STATE', 'CACHE', 'PREFS_FILE')}
    httpd = None
    try:
        cache = os.path.join(tmp, 'cache')
        os.makedirs(os.path.join(cache, 'fonts'))
        with open(os.path.join(cache, 'fonts', 'ok.otf'), 'wb') as f:
            f.write(b'font bytes')
        secret = os.path.join(tmp, 'secret.txt')
        with open(secret, 'w') as f:
            f.write('SECRET-CONTENT')
        appstate.CACHE = cache
        appstate.PREFS_FILE = os.path.join(tmp, 'prefs.json')
        server._PREFS = None
        appstate.STATE = object()          # past the "still building" gate; only routes that do not use it are asked
        calls = []
        server.WINDOWS = {'topmost': lambda q: calls.append(q) or True}
        httpd = server.Server(('127.0.0.1', 0), server.Handler)
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        port = httpd.server_address[1]
        server.PORT = port
        req = Http(port)
        key = {'X-TotK-Key': server.KEY}
        cookie_name = f'totknotes_{port}'

        # -- a server too busy to take connections keeps them waiting (one refused was a script the window never got: the
        # player's "placeIcon is not defined", 2026-12-21): 40 made while none is taken
        busy, waiting = server.Server(('127.0.0.1', 0), server.Handler), []
        try:
            for _ in range(40):
                waiting.append(socket.create_connection(busy.server_address, timeout=1))
        except OSError as e:
            check('40 connections to a busy server all wait', False, f'{len(waiting)} did, then {e!r}')
        else:
            check('40 connections to a busy server all wait', True)
        for c in waiting:
            c.close()
        busy.server_close()

        # -- the key: given once, kept as a cookie
        st, _, body = req('GET', '/')
        check('no key: refused', st == 403 and b'TotK Notes window' in body, st)
        st, h, _ = req('GET', '/?compact=1&key=' + server.KEY)
        cookie = (h.get('set-cookie') or [''])[0]
        check('the key: answered with the same page without it', st == 303 and h.get('location') == ['/?compact=1'], (st, h.get('location')))
        check('the key: a cookie named for the port, HttpOnly and SameSite=Strict',
              cookie.startswith(f'{cookie_name}={server.KEY};') and 'HttpOnly' in cookie and 'SameSite=Strict' in cookie, cookie)
        jar = {'Cookie': f'{cookie_name}={server.KEY}'}
        st, h, body = req('GET', '/', jar)
        check('with the cookie: the page', st == 200 and b'<html' in body.lower(), st)
        check('the page: a Content-Security-Policy with no inline scripts',
              "script-src 'self';" in (h.get('content-security-policy') or [''])[0], h.get('content-security-policy'))
        check('the page: nosniff', h.get('x-content-type-options') == ['nosniff'], h.get('x-content-type-options'))
        # -- caching and compression (step 6): an ETag and no-cache, a 304 for the same file, gzip for text
        st, h, body = req('GET', '/core.js', jar)
        tag = (h.get('etag') or [''])[0]
        check('a file: an ETag, kept by the window but asked again (no-cache)', st == 200 and tag and h.get('cache-control') == ['no-cache'], h)
        st, h, body = req('GET', '/core.js', {**jar, 'If-None-Match': tag})
        check('the same file asked with its ETag: 304 and no body', st == 304 and body == b'', (st, len(body)))
        st, h, body = req('GET', '/core.js', {**jar, 'Accept-Encoding': 'gzip, deflate'})
        import gzip
        plain = open(os.path.join(server.WEB, 'core.js'), 'rb').read()
        check('a script, when the window takes gzip: compressed, the same bytes unpacked',
              st == 200 and h.get('content-encoding') == ['gzip'] and gzip.decompress(body) == plain and len(body) < len(plain) / 2,
              (st, h.get('content-encoding'), len(body)))
        st, h, body = req('GET', '/core.js', jar)
        check('without Accept-Encoding: as it is', st == 200 and 'content-encoding' not in h and body == plain)
        for other in ('other=1; ', 'x={"a": 1}; ', 'a=b; c; '):
            check(f'other cookies before ours ({other.strip()}): the page',
                  req('GET', '/core.js', {'Cookie': f'{other}{cookie_name}={server.KEY}; z=1'})[0] == 200)
        # The answer to a GET with the key never leads to another site: a Location of //host or \host would.
        for path in ('/\\attacker.example', '//attacker.example/x', '/%5Cattacker.example', '/\\\\attacker.example'):
            st, h, _ = req('GET', path + '?key=' + server.KEY)
            loc = (h.get('location') or [''])[0]
            check(f'the key on {path}: stays on this site ({loc})', st == 303 and loc.startswith('/') and not loc.startswith('//') and '\\' not in loc, loc)
        check('a wrong key: refused', req('GET', '/?key=nope')[0] == 403)
        check('a wrong cookie: refused', req('GET', '/', {'Cookie': f'{cookie_name}=nope'})[0] == 403)
        check('the cookie of another port: refused', req('GET', '/', {'Cookie': f'totknotes_{port + 1}={server.KEY}'})[0] == 403)
        check('the key as a header (scripts): the page', req('GET', '/core.js', key)[0] == 200)
        check('entry_url: this port, the key, the query', server.entry_url(compact=1) ==
              f'http://127.0.0.1:{port}/?compact=1&key={server.KEY}', server.entry_url(compact=1))

        # -- who is asking
        check('another Host (DNS rebinding): refused even with the key', req('GET', '/', {**key, 'Host': 'attacker.example:%d' % port})[0] == 403)
        check('another port in Host: refused', req('GET', '/', {**key, 'Host': f'127.0.0.1:{port + 1}'})[0] == 403)
        check('localhost as Host: answered', req('GET', '/core.js', {**key, 'Host': f'localhost:{port}'})[0] == 200)
        for site in ('cross-site', 'same-site'):
            check(f'Sec-Fetch-Site {site}: refused even with the cookie', req('GET', '/core.js', {**jar, 'Sec-Fetch-Site': site})[0] == 403)
        check('Sec-Fetch-Site same-origin: answered', req('GET', '/core.js', {**jar, 'Sec-Fetch-Site': 'same-origin'})[0] == 200)
        for origin in ('http://attacker.example', 'null', f'http://127.0.0.1:{port + 1}'):
            check(f'Origin {origin}: refused even with the cookie', req('GET', '/core.js', {**jar, 'Origin': origin})[0] == 403)
        check('Origin of the page itself: answered', req('GET', '/core.js', {**jar, 'Origin': f'http://127.0.0.1:{port}'})[0] == 200)

        # -- the areas of the icons the page makes as it runs (areagrid.py): a made-up grid, asked for as the page does
        named = []

        class Areas:
            def at(self, layer, x, z):
                named.append((layer, x, z))
                float(int(x)), float(int(z))        # (as the real one, which cannot take what is not a number)
                return None if x > 6000 else f'{layer} area'

        grid = types.SimpleNamespace(status='ready', areas=Areas())
        with patched(areagrid, of=lambda folder: grid):
            st, _, body = req('GET', '/api/areas?at=surface,1200.5,-340.2;depths,-1,2.0;sky,9000,0', key)
            check('the areas at three places, in their order', st == 200 and json.loads(body) == {'areas': ['surface area', 'depths area', None]}
                  and named == [('surface', 1200.5, -340.2), ('depths', -1.0, 2.0), ('sky', 9000.0, 0.0)], (st, body, named))
            # (Chrome sends the places as search.js writes them, but any window may write the separators in %XX)
            check('...and escaped', json.loads(req('GET', '/api/areas?at=surface%2C1%2C2%3Bsky%2C3%2C4', key)[2]) == {'areas': ['surface area', 'sky area']})
            for bad in ('', '?at=', '?at=surface,1', '?at=surface,1,2;', '?at=surface,x,2', '?at=surface,nan,2', '?at=surface,inf,2', '?at=surface,1,2,3'):
                check(f'not a place: refused ({bad or "nothing"})', req('GET', '/api/areas' + bad, key)[0] == 400, req('GET', '/api/areas' + bad, key)[0])
            many = ';'.join(['surface,-1234.5,-1234.5'] * 300)
            check('300 places in one question, as many as the page asks at once', len(json.loads(req('GET', f'/api/areas?at={many}', key)[2])['areas']) == 300)
            check('no key: refused', req('GET', '/api/areas?at=surface,1,2')[0] == 403)
            grid.status = 'preparing'
            check('while the grid is read: wait', json.loads(req('GET', '/api/areas?at=surface,1,2', key)[2]) == {'wait': True})
            grid.status = 'unsupported'
            check('a game whose grid cannot be read: nothing, and no wait', json.loads(req('GET', '/api/areas?at=surface,1,2', key)[2]) == {})

        # -- files: only under their folder, whatever the spelling
        sec = secret.replace('\\', '/')
        attacks = ['/' + sec, '/' + quote(sec), '/' + quote(secret, safe=''), '/C:/Windows/win.ini', '/C:%5cWindows%5cwin.ini',
                   '/..%5c..%5cREADME.md', '/%2e%2e/README.md', '/%2e%2e%5cREADME.md', '/core.js%00.png', '/core.js:stream',
                   '/assets/fonts/..%5c..%5csecret.txt', '/assets/fonts/%2e%2e%2f%2e%2e%2fsecret.txt', '/assets/fonts/..%2f..%2fsecret.txt',
                   '/assets/fonts/' + quote(secret, safe=''), '/assets/fonts/C:%5cWindows%5cwin.ini', '/assets/fonts/ok.otf%00',
                   '/assets/fonts/ok.otf:x', '/assets/fonts/.ok.otf']
        for a in attacks:
            st, _, body = req('GET', a, key)
            check(f'not served: {a[:70]}', st == 404 and b'SECRET' not in body and b'16-bit' not in body, st)
        check('a font under assets/fonts: served', req('GET', '/assets/fonts/ok.otf', key)[2] == b'font bytes')
        # The player's own pictures (/save/): a made-up save folder with one photo, a secret picture beside it.
        user = os.path.join(tmp, 'user')
        os.makedirs(os.path.join(user, 'album'))
        with open(os.path.join(user, 'album', 'photo.jpg'), 'wb') as f:
            f.write(b'photo bytes')
        with open(os.path.join(tmp, 'secret.jpg'), 'w') as f:
            f.write('SECRET-CONTENT')
        appstate.STATE = types.SimpleNamespace(user_dir=user)
        check('a photo under the save folder: served', req('GET', '/save/album/photo.jpg', key)[2] == b'photo bytes')
        for a in ('/save/album/..%5c..%5csecret.jpg', '/save/album/%2e%2e%2f%2e%2e%2fsecret.jpg', '/save/album/' + quote(os.path.join(tmp, 'secret.jpg'), safe=''),
                  '/save/album/photo.jpg:x.jpg', '/save/other/photo.jpg'):
            st, _, body = req('GET', a, key)
            check(f'not served: {a[:70]}', st == 404 and b'SECRET' not in body, st)
        appstate.STATE = None
        check('still building: the setup page', b'setup.js' in req('GET', '/', key)[2])
        check('still building: no pictures, no data', req('GET', '/save/album/photo.jpg', key)[0] == 503 and req('GET', '/assets/fonts/ok.otf', key)[0] == 503)
        appstate.STATE = object()
        check('inside: a plain name', server.inside(cache, 'fonts') == os.path.realpath(os.path.join(cache, 'fonts')))
        for bad in ('..', '.x', 'a/b', 'a\\b', 'C:x', 'x\0', '', os.path.join(tmp, 'secret.txt')):
            check(f'inside: refused {bad!r}', server.inside(cache, bad) is None)

        # -- bodies: a JSON object of a bounded size, sent as JSON
        js = {**key, 'Content-Type': 'application/json'}
        st, _, body = req('POST', '/api/prefs', js, b'{"totknotes.test": "1"}')
        check('a setting: kept', st == 200 and b'"ok":true' in body, (st, body))
        check('text/plain (what another page can send unasked): refused', req('POST', '/api/prefs', {**key, 'Content-Type': 'text/plain'}, b'{}')[0] == 415)
        check('no Content-Type: refused', req('POST', '/api/prefs', key, b'{}')[0] == 415)
        check('Content-Length not a number: refused', req('POST', '/api/prefs', {**js, 'Content-Length': 'x'}, b'{}')[0] == 400)
        check('Content-Length negative: refused', req('POST', '/api/prefs', {**js, 'Content-Length': '-5'}, b'{}')[0] == 400)
        check('a body over the limit: refused', req('POST', '/api/prefs', {**js, 'Content-Length': str(server.PREFS_MAX + 1)})[0] == 413)
        check('JSON that is not an object: refused', req('POST', '/api/prefs', js, b'[1, 2]')[0] == 400)
        check('not JSON: refused', req('POST', '/api/prefs', js, b'{nope')[0] == 400)
        check('POST without the key: refused', req('POST', '/api/prefs', {'Content-Type': 'application/json'}, b'{}')[0] == 403)
        check('POST from another site: refused', req('POST', '/api/prefs', {**js, 'Origin': 'http://attacker.example'}, b'{}')[0] == 403)
        check('POST marked cross-site: refused', req('POST', '/api/prefs', {**js, 'Sec-Fetch-Site': 'cross-site'}, b'{}')[0] == 403)
        half = 'x' * (server.PREFS_MAX // 2)
        req('POST', '/api/prefs', js, ('{"totknotes.a": "%s"}' % half).encode())
        st, _, body = req('POST', '/api/prefs', js, ('{"totknotes.b": "%s"}' % half).encode())
        check('settings over the total limit: not kept', b'too large' in body and 'totknotes.b' not in server.prefs(), body[:80])
        st, _, body = req('POST', '/api/prefs', js, ('{"totknotes.b": "%s", "totknotes.a": null}' % half).encode())
        check('a change that removes as much as it adds: kept', b'"ok":true' in body and 'totknotes.a' not in server.prefs(), body[:80])
        server._PREFS['totknotes.c'] = 'x' * (server.PREFS_MAX)        # (a file already over the limit)
        st, _, body = req('POST', '/api/prefs', js, b'{"totknotes.b": null}')
        check('over the limit already: a removal still kept', b'"ok":true' in body and 'totknotes.b' not in server.prefs(), body[:80])

        # -- what changes something is a POST
        st, _, _ = req('GET', '/api/window/topmost?on=1', key)
        check('GET /api/window: not a window call', st == 404 and not calls, (st, calls))
        st, _, body = req('POST', '/api/window/topmost?on=1', js, b'{}')
        check('POST /api/window/topmost: the window call, with its query', st == 200 and calls and calls[-1].get('on') == ['1'], (st, calls))
        check('POST /debug/shot (removed): not found', req('POST', '/debug/shot', js, b'{}')[0] == 404)
        # -- the page's line in the log (why the map could not be drawn): only what it names, as text
        st, _, body = req('POST', '/api/pagelog', js, b'{"what": "webgl", "detail": "no WebGL2 context"}')
        check('POST /api/pagelog: a webgl line taken', st == 200 and b'"ok":true' in body, (st, body))
        check('...another kind: refused', req('POST', '/api/pagelog', js, b'{"what": "other", "detail": "x"}')[0] == 400)
        check('...a kind that is not text: refused, not a failure', req('POST', '/api/pagelog', js, b'{"what": ["webgl"], "detail": "x"}')[0] == 400)
        check('...a detail that is not text: refused', req('POST', '/api/pagelog', js, b'{"what": "webgl", "detail": 5}')[0] == 400)
        check('...without the key: refused', req('POST', '/api/pagelog', {'Content-Type': 'application/json'}, b'{}')[0] == 403)

        # -- the route tables: every path leads to a method that is there
        names = [*server.Handler.GET_ROUTES.values(), *(m for _, m in server.Handler.GET_PREFIXES),
                 *server.Handler.POST_ROUTES.values(), *(m for _, m in server.Handler.POST_PREFIXES)]
        check('every route has its method', all(callable(getattr(server.Handler, m, None)) for m in names),
              [m for m in names if not callable(getattr(server.Handler, m, None))])
        # -- one error handler: a route that fails is answered 500 with what went wrong, and logged (before, the
        # connection was dropped with no answer)
        import applog
        logged = []

        def boom(self, q, p):
            raise KeyError('nothing here')
        with patched(server.Handler, get_adventure=boom), patched(applog, note=lambda what, e: logged.append(what)):
            st, _, body = req('GET', '/api/adventure', key)
        check('a route that fails: 500 with why, and the path logged (not the query)', st == 500 and b'KeyError' in body
              and logged == ['GET /api/adventure'], (st, body[:120], logged))
    finally:
        if httpd is not None:
            httpd.shutdown()
            httpd.server_close()
        for k, v in saved.items():
            setattr(server, k, v)
        for k, v in shared.items():
            setattr(appstate, k, v)
        shutil.rmtree(tmp, ignore_errors=True)
    print(f'{len(FAILED)} failed' if FAILED else 'all passed')
    return 1 if FAILED else 0


if __name__ == '__main__':
    sys.exit(main())
