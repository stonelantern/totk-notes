"""TotK Notes local server: serves the map page, the tiles, the markers evaluated against a save slot, and Link's
live position read from the running game. Read-only towards the game and its saves, except the stamps, pins and
Autobuild put-ins the player asks for. This module is the HTTP side and the start; what it serves comes from
savestate (a save's progress), livegame and livedata (the running game), mapmarks (stamps and pins), health (the
status list), gamereport (Game setup and the report) and gameassets, sharing appstate.

  GET /api/markers            markers without their save tests (static, cached by the page)
  GET /api/progress?slot=&v=  which markers are done in a slot, plus stats; {"same": true} if v is still current
  GET /api/live               {"running": bool, "pos": [x, y, z] | null, "facing": [x, z] | null,
                               "camera": [x, z] | null (where the camera looks),
                               "warp": bool | null (Link warping out or in: fast travel)}
  GET /api/live/stream        the same as server-sent events, on every change (up to the game's frame rate)
  GET /api/dragons            {"dragons": [{"kind": "Light" | "Fire" | "Electric" | "Ice", "pos": [x, y, z]}]}
  GET /api/dragons/rails      the rails they fly along, from the game's files
  GET /api/compendium         the Compendium's entries (progress's "compendium": one state digit per entry)
  GET /api/areas?at=sky,X,Z;...  the game's own map area at each of these places, for the icons the page makes itself
  GET /api/album              the album's photos; /save/album/<file>, /save/picturebook/<file> the pictures
  GET /api/heropath?slot=     Hero's Path: where Link has been, from the slot's footprint.sav: {points: [x, z,
                              layer | flags << 2, ...] (layer 0 sky, 1 surface, 2 Depths; flags 1 death, 2 warp),
                              oldest first, capacity: the save's room for points}
  GET /api/adventure          the Adventure Log's quests and the Character Profiles (app/adventure.py); their
                              progress is in /api/progress (quests, profiles)
  POST /api/travel            {"key": "Dungeon133"} -> {"ok": bool, "why": str}: the running game fast travels
                              there, as its own map does (fasttravel.py; it writes into the game); a paused game is
                              waited for ({"waiting": true, "n": ...}), and {"cancel": true} ends the wait
  GET /api/travel             {"waiting", "key", "left", "n", "last"}: the wait, and how the last travel ended
  POST /api/window/topmost?on=1  keep the compact window on top (when run by totknotes.py); every POST takes a JSON
                              object, and every request needs this run's key (Handler.guard, entry_url)
  POST /api/window/hotkey?keys=Ctrl+Shift+M  the Compact window's hotkey (keys= for none); GET /api/hotkey what it is
                              now (HOTKEY)
  GET /api/voice              the voice memories (voicememories.py): places, titles, which are found and have a sound;
                              /api/voice/sound?id=zelda-67 the player's file (in parts: Range), /api/voice/about?id= its
                              length, shape and words, /api/voice/photo?id= the picture of what it is about
                              (voicepictures.py), /api/voice/scene?id= the one out of the player's film,
                              /api/voice/chime?k=low|mid|high the sensor's sounds, from the player's game
  POST /api/voice/on {"on"}, /reset, /remove {"ids"}, /photos  the sensor's switch, all not found again, sounds taken
                              away, the pictures fetched
  POST /api/voice/import/...  bringing the player's sound files and films in (voicefiles.py): pick {"from": "files" |
                              "folder"} (Windows' dialog), or start, then file?n=&name= for each dropped one (its bytes
                              as the body) and held {"n", "name", "size", "held"} for a large one the page reads itself;
                              look {"n"}: what each is by its name; match {"n", "levels"}: by its sound; title?n=&w=&h= and
                              picture?n=&w=&h=&id=: what a film's picture says (grey, a byte a pixel); check {"n",
                              "rows"} and correct {"n", "id", "text"}: whether words are the memory's own; part?n=&id=&end=
                              a memory's sound, cut out by the page; page?n=&w=&h=&id=: where the official app's page
                              stands in a picture, and scene?n=&id= what the page cut out of it (a JPEG): what the
                              memory is about; heard: what came of it, for the log; keep {"n",
                              "take"} copies what was agreed to; cancel. While it runs GET /api/voice/import/sound?n=&i=
                              gives one of its files
  GET /api/voice/reader       what Windows reads English off a picture with here (voiceocr.py state); POST {"do": "add"} has
                              Windows add it, which asks the player, and {"do": "settings"} opens Windows' page for it
  GET /tiles/<layer>/<zoom>/<col>-<row>.png?v=<variant>, /tiles/<layer>/0s/<col>-<row>-<i>-<j>.png?v=<variant>
      (zoom-0 pieces): the variant a save calls for (progress's "tiles"), decoded from the game's files on first use
      (tilestore.py); /assets/icons/<name>.png, /assets/fonts/<name>.otf, /assets/effects/<texture>.png (the Korok hints'),
      /assets/dungeons/<texture>.png (the
      temples' and the Castle's maps: dungeonmaps.py), and the page under web/
"""
import base64
import glob
import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, parse_qsl, unquote, urlencode

# numpy's linear algebra (OpenBLAS) with one thread, set before numpy is first imported: with one thread for each of
# this PC's 24 cores it committed 792 MB at import, which nothing here needs (17 MB with one), and its threads made the
# little algebra the app does slower, not faster (50 inverses of 300 x 300: 4.2 s against 0.11 s; measured 2026-11-17).
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import totkfmt as t        # noqa: E402
from tilestore import TileStore     # noqa: E402
import firstrun                     # noqa: E402
import appstate  # noqa: E402
import areagrid  # noqa: E402
import gameassets  # noqa: E402
import gamereport  # noqa: E402
import health  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402
import mapmarks  # noqa: E402
import savestate  # noqa: E402
import updates  # noqa: E402
import voicecheck  # noqa: E402
import voicefiles  # noqa: E402
import voicememories  # noqa: E402
import voiceocr  # noqa: E402
import voicepictures  # noqa: E402
import voiceread  # noqa: E402


WEB = os.path.join(HERE, 'web')


GZIP_MIN = 2048         # bytes: a smaller answer is sent as it is


GZIP_LEVEL = 5          # zlib's level: markers.json, 691 KB, to 134 KB in 9.8 ms (level 9: 129 KB in 23 ms; measured 2026-11-17)


MIME = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
        '.mjs': 'text/javascript; charset=utf-8', '.css': 'text/css',
        '.png': 'image/png', '.json': 'application/json', '.svg': 'image/svg+xml', '.otf': 'font/otf',
        '.jpg': 'image/jpeg', '.webp': 'image/webp', '.bin': 'application/octet-stream'}


def init_data():
    appstate.TILES = appstate.TILES or TileStore()
    appstate.STATE = appstate.STATE or savestate.SaveState()


WINDOWS = {}         # name -> fn(query) -> bool: topmost (keep the compact window on top)
# The Compact window's hotkey (totknotes.py, hotkey.py): available only in the app's own window; keys the one chosen
# (config.json), on whether it is registered now, error why not.
HOTKEY = {'available': False, 'keys': '', 'on': False, 'error': ''}
CLOSE_WINDOWS = None  # fn() that closes the app's windows, so that it ends (totknotes.py; for an update: close_app)
CLOSING = False       # set by close_app: the program ends once its windows are closed (totknotes.ended)


PREFS_LOCK = threading.Lock()


PREFS_MAX = 1 << 20      # bytes: one request, one setting, and all of them together


_PREFS = None


def prefs():
    global _PREFS
    with PREFS_LOCK:
        if _PREFS is None:
            try:
                with open(appstate.PREFS_FILE, encoding='utf-8') as f:
                    _PREFS = {str(k): str(v) for k, v in json.load(f).items()}
            except (OSError, ValueError, AttributeError):
                _PREFS = {}
        return dict(_PREFS)


def prefs_change(req):
    """{key: text, or None to forget it}: merged into the kept settings and written (to a new file put in place of the
    old one, so a crash mid-write cannot leave half a file)."""
    global _PREFS
    prefs()
    with PREFS_LOCK:
        kept = dict(_PREFS)
        for k, v in req.items():
            if not isinstance(k, str) or not k.startswith('totknotes.') or len(k) > 64:
                continue
            if v is None:
                kept.pop(k, None)
            # The page has about ten settings: no more than 64 are kept, so the file cannot grow without end.
            elif isinstance(v, str) and len(v) <= PREFS_MAX and (k in kept or len(kept) < 64):
                kept[k] = v
        # All of them together stay under PREFS_MAX too: a thousand times what they hold in use (cache/prefs.json was
        # 1,043 bytes on 2026-11-17). Only a change that makes them larger is refused, so that removing settings
        # always works (the page does not read the answer: prefs.js send).
        size = lambda d: sum(len(k) + len(v) for k, v in d.items())   # noqa: E731
        if size(kept) > PREFS_MAX and size(kept) > size(_PREFS):
            return {'ok': False, 'error': 'too large'}
        # Written first: the settings in memory change only once they are in the file (totkfmt.write_json).
        t.write_json(appstate.PREFS_FILE, kept, indent=1)
        _PREFS = kept
    return {'ok': True}


def user_dir():
    if appstate.STATE.user_dir is None:
        appstate.STATE.progress()
    return appstate.STATE.user_dir


def album():
    """The album's photos, newest first: [{'n', 'photo', 'thumb', 'time'}]."""
    d = os.path.join(user_dir() or '', 'album')
    out = []
    for p in glob.glob(os.path.join(d, '*_Photo.jpg')):
        n = os.path.basename(p).split('_')[0]
        thumb = f'{n}_Thumb.jpg'
        out.append({'n': int(n) if n.isdigit() else n, 'photo': os.path.basename(p),
                    'thumb': thumb if os.path.exists(os.path.join(d, thumb)) else os.path.basename(p),
                    'time': os.path.getmtime(p)})
    return sorted(out, key=lambda x: (-x['time'], -x['n'] if isinstance(x['n'], int) else 0))


# Who may use the server. It listens on 127.0.0.1 only, but every program and every web page in a browser on this PC
# can reach that address: the 2026-11-17 audit read C:\Windows\win.ini through it from a request with a made-up Host
# header (DNS rebinding lets a web site send exactly that). So each run makes a secret key; the launcher opens its
# windows on entry_url(), whose ?key= the server swaps for a cookie (named for the port, as cookies ignore ports, and
# SameSite=Strict, so other sites' pages never send it); every request must carry that cookie, or the key in an
# X-TotK-Key header (scripts and tests). The Host must be this server's own address, and a request a browser marks
# as coming from another site (Origin, Sec-Fetch-Site) is refused even with the cookie.
KEY = secrets.token_urlsafe(32)


PORT = None          # the port serve() bound, for entry_url


# What the pages may load and run: only this server's own files (no inline scripts: the Album's picture fallback and
# the setup page use listeners), pictures also from data: and blob: URLs (the legend's icons, build pictures, QR codes),
# sounds from blob: ones (a memory just cut out of a film: web/voiceimport.js).
CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
       "media-src 'self' blob:; font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'none'")


REFUSED = 'TotK Notes: this page only opens from the TotK Notes window.\n'


def entry_url(path='/', **query):
    """The address the launcher opens a window on: the page with this run's key (see KEY)."""
    return f'http://127.0.0.1:{PORT}{path}?{urlencode({**query, "key": KEY})}'


def _same_key(given):
    return bool(given) and hmac.compare_digest(given.encode(), KEY.encode())


def inside(base, name):
    """The full path of the file name in folder base, or None when the name could reach anywhere else: a separator, a
    drive or stream colon, a NUL, a leading dot. Then checked once more on the resolved path, so that a link or
    junction cannot lead out either. (Names arrive percent-decoded: decode first, check after.)"""
    if not name or name[0] == '.' or any(c in name for c in '/\\:\0'):
        return None
    root = os.path.normcase(os.path.realpath(base))
    full = os.path.realpath(os.path.join(base, name))
    try:
        return full if os.path.commonpath([root, os.path.normcase(full)]) == root else None
    except ValueError:       # (another drive)
        return None


class BadRequest(Exception):
    """A request body the server will not read: (HTTP status, what is wrong)."""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def guard(self, post):
        """Whether this request may be answered (see KEY); if not, the answer is already sent. A GET carrying the
        key is answered with the cookie and the same address without the key (so it is not left in the window's
        address or history)."""
        port = self.server.server_address[1]
        if self.headers.get('Host', '') not in (f'127.0.0.1:{port}', f'localhost:{port}'):
            return self.refuse()
        if self.headers.get('Sec-Fetch-Site', 'none') not in ('same-origin', 'none'):
            return self.refuse()
        origin = self.headers.get('Origin')
        if origin is not None and origin not in (f'http://127.0.0.1:{port}', f'http://localhost:{port}'):
            return self.refuse()
        url = urlparse(self.path)
        query = parse_qsl(url.query, keep_blank_values=True)
        given = [v for k, v in query if k == 'key']
        if given and not post:
            if not _same_key(given[-1]):
                return self.refuse()
            rest = [(k, v) for k, v in query if k != 'key']
            # (a path the browser could read as another site's, //host or \host, goes to the page itself)
            path = url.path if url.path.startswith('/') and not url.path.startswith('//') and '\\' not in url.path else '/'
            self.send_response(303)
            self.send_header('Location', path + ('?' + urlencode(rest) if rest else ''))
            self.send_header('Set-Cookie', f'totknotes_{port}={KEY}; Path=/; HttpOnly; SameSite=Strict')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return False
        if _same_key(self.headers.get('X-TotK-Key', '')):
            return True
        # Read by hand: a browser sends 127.0.0.1's cookies of every port, other programs' too, and http.cookies stops
        # quietly at the first one it cannot parse (a JSON value), which would hide this one.
        for part in self.headers.get('Cookie', '').split(';'):
            name, _, value = part.strip().partition('=')
            if name == f'totknotes_{port}' and _same_key(value):
                return True
        return self.refuse()

    def refuse(self):
        body = REFUSED.encode()
        self.send_response(403)
        self.send_header('Content-Type', 'text/plain; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)
        return False

    def read_json(self, limit):
        """The request's body: a JSON object of at most limit bytes, sent as application/json (which a page on another
        site cannot send without asking first, and this server never says yes)."""
        try:
            n = int(self.headers.get('Content-Length', '0'))
        except ValueError:
            raise BadRequest(400, 'bad Content-Length')
        if n < 0:
            raise BadRequest(400, 'bad Content-Length')
        if n > limit:
            raise BadRequest(413, 'too large')
        if self.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/json':
            raise BadRequest(415, 'JSON only')
        try:
            req = json.loads(self.rfile.read(n) or b'{}')
        except ValueError:
            raise BadRequest(400, 'not JSON')
        if not isinstance(req, dict):
            raise BadRequest(400, 'not a JSON object')
        return req

    def _gzip(self, body, kind):
        '''body compressed when the window takes gzip and it is text or data worth it (the markers are 691 KB as
        JSON, 134 KB compressed); with the header to say so. Pictures are compressed already.'''
        if (len(body) < GZIP_MIN or not kind.startswith(('application/json', 'text/', 'image/svg'))
                or 'gzip' not in self.headers.get('Accept-Encoding', '')):
            return body, False
        import gzip
        return gzip.compress(body, GZIP_LEVEL), True

    def send_json(self, obj, status=200):
        body, packed = self._gzip(json.dumps(obj, separators=(',', ':')).encode(), 'application/json')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        if packed:
            self.send_header('Content-Encoding', 'gzip')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, path, store=True):
        '''A file, with an ETag of its size and time: the window keeps a copy and asks each time whether it is still
        the same (Cache-Control no-cache), and gets a 304 with no body when it is. With the port the same at every start
        (serve), its cache lasts from one start to the next: a day's max-age would then have served the old page for a
        day after an update, and a game file changed under the same name. store=False for what is on disk already
        and would only be copied into the window's cache (the map tiles: 124 MB of its 207 MB, audit 2026-11-17, M-9).'''
        try:
            st = os.stat(path) if path else None
        except OSError:
            st = None
        if st is None or not os.path.isfile(path):
            self.send_error(404)
            return
        tag = f'"{st.st_mtime_ns:x}-{st.st_size:x}"'
        ext = os.path.splitext(path)[1]
        kind = MIME.get(ext, 'application/octet-stream')
        if store and self.headers.get('If-None-Match') == tag:
            self.send_response(304)
            self.send_header('ETag', tag)
            self.send_header('Cache-Control', 'no-cache')
            self.end_headers()
            return
        with open(path, 'rb') as f:
            body = f.read()
        body, packed = self._gzip(body, kind)
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        if packed:
            self.send_header('Content-Encoding', 'gzip')
        if store:
            self.send_header('ETag', tag)
            self.send_header('Vary', 'Accept-Encoding')      # (the same ETag for the packed and the plain body)
        self.send_header('Cache-Control', 'no-cache' if store else 'no-store')
        self.send_header('X-Content-Type-Options', 'nosniff')
        if ext == '.html':
            self.send_header('Content-Security-Policy', CSP)
            self.send_header('Referrer-Policy', 'no-referrer')
        self.end_headers()
        self.wfile.write(body)

    def send_sound(self, path):
        """One of the player's sound files, the part the window asks for (Range): its player asks for one at every jump to
        another moment, and starts while the rest is still coming; a film is read the same way. Sent in pieces, as a recording
        can be large, and not kept in the window's cache (it is on disk already, as the map tiles are)."""
        kind = voicefiles.KINDS.get(os.path.splitext(path or '')[1].lower())
        try:
            f = open(path, 'rb') if kind else None
        except OSError:
            f = None
        if f is None:
            return self.send_error(404)
        with f:
            size = os.fstat(f.fileno()).st_size
            a, b = 0, size - 1
            m = re.fullmatch(r'bytes=(\d*)-(\d*)', self.headers.get('Range', '').strip())
            part = bool(m and (m[1] or m[2]))
            if part and m[1]:
                a, b = int(m[1]), min(int(m[2] or size), size - 1)
            elif part:
                a = max(0, size - int(m[2]))          # (the last bytes of it)
            if part and a > b:
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return
            self.send_response(206 if part else 200)
            self.send_header('Content-Type', kind)
            self.send_header('Content-Length', str(b - a + 1))
            self.send_header('Accept-Ranges', 'bytes')
            if part:
                self.send_header('Content-Range', f'bytes {a}-{b}/{size}')
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            f.seek(a)
            left = b - a + 1
            while left > 0:
                piece = f.read(min(left, 1 << 16))
                if not piece:
                    break
                self.wfile.write(piece)
                left -= len(piece)

    def stream_live(self):
        """Server-sent events: Link's position and facing whenever they change (read 250 times a second, faster
        than the game's frame rate, so each game frame goes out within a few milliseconds), and once a second
        otherwise, until the page goes away."""
        self.send_response(200)
        self.send_header('Content-Type', 'text/event-stream')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        seq = 0
        livedata.FEED.join()
        try:
            while True:
                got = livedata.FEED.wait(seq, 2.0)
                if got is None:
                    continue
                seq, event = got
                self.wfile.write(event)
                self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            livedata.FEED.leave()

    def send_response(self, code, message=None):
        self.responded = True
        super().send_response(code, message)

    def answer(self, fn):
        """Runs one route, the one place a request's errors are handled: a BadRequest is answered with its status and
        why; anything else that goes wrong is written to the log (the path only: a query may hold the key) and
        answered 500 with what went wrong, where nothing has been sent yet (a route that fails half way through its
        answer can only be cut off). Before, an error in a GET dropped the connection with no answer and no word in
        the report. A page that went away mid-answer is not an error."""
        self.responded = False
        try:
            return fn()
        except BadRequest as e:
            status, why = e.args
            return self.send_json({'ok': False, 'error': why}, status)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            return None
        except Exception as e:
            import applog
            applog.note(f'{self.command} {urlparse(self.path).path}', e)
            if not self.responded:
                return self.send_json({'ok': False, 'error': applog.describe(e)}, 500)

    # The POST routes: everything that changes something, each with a JSON object (read_json).
    POST_ROUTES = {
        '/api/marks': 'post_marks',
        '/api/travel': 'post_travel',
        '/api/autobuild/put': 'post_autobuild_put',
        '/api/prefs': 'post_prefs',
        '/api/pagelog': 'post_pagelog',
        **{f'/api/voice/import/{k}': 'post_voice_bytes' for k in ('file', 'part', 'title', 'picture', 'page', 'scene')},
        **{f'/api/game/{k}': 'post_game' for k in ('choose', 'forget', 'program', 'saves', 'saves/reset', 'hardware')},
    }
    POST_PREFIXES = (('/api/window/', 'post_window'), ('/api/update/', 'post_update'), ('/api/voice/', 'post_voice'))

    def do_POST(self):
        if not self.guard(post=True):
            return
        url = urlparse(self.path)
        p = url.path
        name = self.POST_ROUTES.get(p) or next((m for start, m in self.POST_PREFIXES if p.startswith(start)), None)
        if not name:
            return self.send_error(404)
        return self.answer(lambda: getattr(self, name)(parse_qs(url.query), p))

    def post_marks(self, q, p):
        """POST /api/marks: place or remove a stamp or pin in the running game (mapmarks.marks_change)."""
        if appstate.STATE is None:
            return self.send_error(404)
        req = self.read_json(4096)
        try:
            return self.send_json(mapmarks.marks_change(req))
        except (ValueError, LookupError, TypeError, ArithmeticError, OSError) as e:
            return self.send_json({'ok': False, 'error': str(e)}, 400)

    def post_travel(self, q, p):
        """POST /api/travel {"key": "Dungeon133"}: make the running game fast travel there, the way its own map
        does (fasttravel.py). GET-less on purpose: it writes into the game."""
        if appstate.STATE is None:
            return self.send_error(404)
        req = self.read_json(1024)
        try:
            return self.send_json(livedata.travel_post(req))
        except (ValueError, KeyError, TypeError, OSError) as e:
            return self.send_json({'ok': False, 'why': str(e)}, 400)

    def post_autobuild_put(self, q, p):
        """POST /api/autobuild/put: put a build into the running game's Autobuild history."""
        if appstate.STATE is None:
            return self.send_error(404)
        req = self.read_json(1 << 16)
        try:
            return self.send_json(mapmarks.autobuild_put(req))
        except (ValueError, KeyError, TypeError, OSError) as e:
            return self.send_json({'ok': False, 'error': str(e)}, 400)

    def post_prefs(self, q, p):
        """POST /api/prefs: the page's settings that changed."""
        req = self.read_json(PREFS_MAX)
        try:
            return self.send_json(prefs_change(req))
        except (ValueError, TypeError, OSError) as e:
            return self.send_json({'ok': False, 'error': str(e)}, 400)

    # What the page may write in the log: why the map could not be drawn (core.js, gl.js GLR.failure). The window gives
    # no other trace of it, and a player once saw "The map cannot be drawn" at one start and not at the next
    # (2026-11-24): the report's log lines now say what the browser answered.
    PAGELOG_WHAT = {'webgl', 'script'}
    PAGELOG_CHARS = 400

    def post_pagelog(self, q, p):
        """POST /api/pagelog {what, detail}: one line in the log (log.txt)."""
        req = self.read_json(4096)
        what, detail = req.get('what'), req.get('detail')
        if not isinstance(what, str) or what not in self.PAGELOG_WHAT or not isinstance(detail, str):
            return self.send_json({'ok': False}, 400)
        text = ''.join(c if c.isprintable() else ' ' for c in detail)[:self.PAGELOG_CHARS]
        print(f'page: {what}: {text}')
        return self.send_json({'ok': True})

    def post_game(self, q, p):
        """POST /api/game/*: the Game setup's buttons (the page shows their 'note')."""
        req = self.read_json(4096)
        try:
            if p == '/api/game/hardware':
                return self.send_json(gamereport.game_hardware())
            if p == '/api/game/program':
                return self.send_json(gamereport.game_program(req))
            if p.startswith('/api/game/saves'):
                return self.send_json(gamereport.game_saves(p.endswith('reset')))
            return self.send_json(gamereport.game_choose() if p == '/api/game/choose' else gamereport.game_forget())
        except (OSError, ValueError, AttributeError) as e:
            return self.send_json({'ok': False, 'note': str(e)}, 400)

    def post_update(self, q, p):
        """POST /api/update/check or /api/update/install: the gear's TotK Notes card (updates.py)."""
        self.read_json(4096)
        if p == '/api/update/check':
            return self.send_json({'ok': updates.check_now()})
        if p == '/api/update/install':
            return self.send_json({'ok': updates.install(close_app)})
        return self.send_error(404)

    MOST_LEVELS = 1 << 23              # characters of an import/match: more than 30 hours of sound

    def post_voice(self, q, p):
        """POST /api/voice/*: the voice memories' switch, reset, import and putting right (voicememories.py, voicefiles.py). What cannot be
        done is answered {"ok": false, "error": why}, in words the page shows."""
        what = p[len('/api/voice/'):]
        req = self.read_json(self.MOST_LEVELS if what in ('import/match', 'fix/look') else 1 << 20)
        try:
            if what == 'on':
                voicememories.MEMORIES.set_on(req.get('on') is True)
            elif what == 'reset':
                voicememories.MEMORIES.reset()
            elif what == 'photos':
                voicepictures.start()
            elif what == 'remove':
                ids = req.get('ids')
                if ids != 'all' and not (isinstance(ids, list) and all(isinstance(i, str) for i in ids)):
                    raise ValueError('which ones is not said')
                voicefiles.remove(ids)
            elif what == 'import/start':
                return self.send_json({'ok': True, 'n': voicefiles.start().n})
            elif what == 'import/pick':
                return self.send_json(self.voice_pick(req))
            elif what == 'import/held':
                name, size, held = req.get('name'), req.get('size'), req.get('held')
                if not isinstance(name, str) or not all(isinstance(x, int) and x >= 0 for x in (size, held)):
                    raise ValueError('which file is not said')
                voicefiles.current(req.get('n')).add_held(name, size, held)
            elif what == 'import/look':
                return self.send_json({'ok': True, **voicefiles.current(req.get('n')).look()})
            elif what == 'import/match':
                levels = req.get('levels')
                if not isinstance(levels, dict) or not all(isinstance(x, str) for x in levels.values()):
                    raise ValueError('no sound was sent')
                got = voicefiles.current(req.get('n')).match({int(i): base64.b64decode(x) for i, x in levels.items()})
                return self.send_json({'ok': True, 'found': got})
            elif what == 'import/listen':
                got = voicefiles.current(req.get('n')).listen(self.voice_rows(req.get('rows')))
                return self.send_json({'ok': True, 'wrong': [wrong for wrong, _ in got], 'places': [place for _, place in got]})
            elif what == 'import/check':
                return self.send_json({'ok': True, 'words': voicefiles.current(req.get('n')).check(self.voice_rows(req.get('rows')))})
            elif what == 'import/correct':
                if not isinstance(req.get('text'), str):
                    raise ValueError('no words were sent')
                return self.send_json({'ok': True, **voicefiles.current(req.get('n')).correct(req.get('id'), req['text'])})
            elif what == 'import/keep':
                take = req.get('take')
                if not isinstance(take, list) or not all(isinstance(row, dict) for row in take):
                    raise ValueError('nothing was chosen')
                got = voicefiles.current(req.get('n')).keep(take)
                print(f"voice memories: {got['kept']} sounds added, {got['words']} with words, {got['exact']} of them exact, {got['scenes']} with a picture")
                return self.send_json(got)
            elif what == 'import/heard':
                print(voicefiles.log_line(req))
            elif what == 'import/seen':
                print(voicefiles.seen_line(req))
            elif what == 'fix/look':
                if not isinstance(req.get('levels'), str):
                    raise ValueError('no sound was sent')
                return self.send_json({'ok': True, **voicefiles.heard(req.get('id'), base64.b64decode(req['levels']), (float(req['from']), float(req['to'])))})
            elif what == 'fix/words':
                if not isinstance(req.get('text'), str) or req.get('id') not in voicememories.MEMORIES.load().by_id:
                    raise ValueError('no words were sent')
                ok = voicefiles.right(req['id'], req['text'])
                return self.send_json({'ok': True, 'exact': ok, 'doubts': voicecheck.doubts(req['text']) if ok is False else []})
            elif what == 'fix/keep':
                return self.send_json({'ok': True, **voicefiles.mend(req.get('id'), req)})
            elif what == 'import/cancel':
                voicefiles.cancel()
            elif what == 'reader':
                if req.get('do') not in ('add', 'settings'):
                    raise ValueError('what to do is not said')
                (voiceocr.add if req['do'] == 'add' else voiceocr.settings)()
                return self.send_json({'ok': True, **voiceocr.state()})
            else:
                return self.send_error(404)
        except (ValueError, TypeError, KeyError, OSError) as e:
            # (in the log without what it says: that can name the player's files)
            print(f'voice memories: {what} came to nothing ({type(e).__name__})')
            return self.send_json({'ok': False, 'error': self.words_of(e)}, 400)
        return self.send_json({'ok': True})

    @staticmethod
    def words_of(e):
        """What an error says, for the page (Windows' own words for one of its, without its number and the path)."""
        return e.strerror or str(e) if isinstance(e, OSError) else str(e)

    def voice_pick(self, req):
        """Windows' own dialog for the files or the folder, then the look through them; {'none': True} when it was closed. One
        dialog of the app's at a time (gamereport's, for the game's folder and the saves', are of the same kind)."""
        import gamesetup
        if not gamereport._SETUP_LOCK.acquire(blocking=False):
            raise ValueError('A window to choose from is already open (it may be behind this one): close it first.')
        try:
            if req.get('from') == 'folder':
                got = gamesetup.pick_folder('Choose the folder with your voice memory sound files')
                paths = [got] if got else []
            else:
                kinds = ' '.join(f'*{e}' for e in (*voicefiles.KINDS, *voicefiles.TEXTS, '.zip')).replace(' ', ';')
                paths = gamesetup.pick_files('Choose your recording of the voice memories, or their sound files',
                                             [('Videos, sounds, their texts, or a zip', kinds), ('All files', '*.*')])
        finally:
            gamereport._SETUP_LOCK.release()
        if not paths:
            return {'ok': True, 'none': True}
        imp = voicefiles.start()
        imp.add_paths(paths)
        return {'ok': True, **imp.look()}

    @staticmethod
    def voice_rows(rows):
        """[(item, memory, (from, to) or None)] of what the page says each file, or each part of one, is."""
        if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get('i'), int) and isinstance(r.get('id'), str) for r in rows):
            raise ValueError('which files is not said')
        return [(r['i'], r['id'], None if r.get('to') is None else (float(r['from']), float(r['to']))) for r in rows]

    MOST_PIXELS = 1 << 24              # of a film's picture: the page sends none larger than 2560 by 2560

    def post_voice_bytes(self, q, p):
        """POST /api/voice/import/<file, part, scene, title, picture or page>?n=<import>&...: a file dropped on the page (name), a
        memory's sound (id, end: its ending), the picture of what it is about (id) or a film's picture (w, h, and for its words and
        where the page stands in it id, lang, last), its bytes as the body, sent as application/octet-stream (as with JSON, a page on
        another site cannot send that without asking first)."""
        if self.headers.get('Content-Type', '').split(';')[0].strip().lower() != 'application/octet-stream':
            raise BadRequest(415, 'bytes only')
        what, one = p.rpartition('/')[2], {k: v[0] for k, v in q.items()}
        try:
            size, n = int(self.headers.get('Content-Length', '')), int(one.get('n', ''))
            w, h = (int(one.get(k, '')) for k in 'wh') if what in ('title', 'picture', 'page') else (0, 0)
        except ValueError:
            raise BadRequest(400, 'bad request')
        if not 0 <= size <= (self.MOST_PIXELS if w else voicefiles.MOST_BYTES):
            raise BadRequest(413, 'too large')
        left, out, imp = size, {}, None

        def read(most):
            nonlocal left
            got = self.rfile.read(min(most, left))
            left = left - len(got) if got else 0
            return got
        try:
            imp = voicefiles.current(n)
            if what == 'file':
                imp.add_upload(one.get('name', 'file'), read, size)
            elif what == 'part':
                imp.add_part(one.get('id'), one.get('end'), read, size)
            elif what == 'scene':
                imp.add_scene(one.get('id'), read, size)
            else:
                if min(w, h) < 1 or w * h != size:
                    raise ValueError('that is no picture')
                gray = voiceread.grey(read(size), w, h)
                out = (imp.title(gray) if what == 'title' else imp.page(one.get('id'), gray, one.get('lang', 'en')) if what == 'page'
                       else imp.picture(one.get('id'), gray, one.get('lang', 'en'), 'last' in one))
        except (ValueError, OSError) as e:
            if imp and what not in imp.refused:          # (in the log once for each kind, and without what it says, which can name the player's files)
                imp.refused.add(what)
                print(f'voice memories: import/{what} came to nothing ({type(e).__name__})')
            # (the rest of it is taken in and dropped: the window does not hear an answer that comes while it still sends,
            # and this one says why, as a full disk)
            while left:
                read(1 << 20)
            return self.send_json({'ok': False, 'error': self.words_of(e)}, 400)
        return self.send_json({'ok': True, **out})

    def post_window(self, q, p):
        """POST /api/window/<name>?...: the app's windows (totknotes.py sets WINDOWS); not available when only the
        server runs."""
        self.read_json(4096)
        fn = WINDOWS.get(p.split('/')[3])
        return self.send_json({'ok': bool(fn(q))} if fn else {'ok': False})

    # The GET routes: a path, or a path's start, and the method that answers it (each takes the query and the path).
    GET_ROUTES = {
        '/api/setup': 'get_setup',
        '/api/prefs': 'get_prefs',
        '/api/game': 'get_game',
        '/api/game/report': 'get_game_report',
        '/api/update': 'get_update',
        '/api/hotkey': 'get_hotkey',
        '/api/travel': 'get_travel',
        '/api/markers': 'get_markers',
        '/api/progress': 'get_progress',
        '/api/heights': 'get_heights',
        '/api/openmasks': 'get_openmasks',
        '/api/effecttex': 'get_effecttex',
        '/api/live/heropath': 'get_live_heropath',
        '/api/mapopen': 'get_mapopen',
        '/api/live/done': 'get_live_done',
        '/api/live': 'get_live',
        '/api/live/health': 'get_live_health',
        '/api/dragons': 'get_dragons',
        '/api/marks': 'get_marks',
        '/api/dragons/rails': 'get_dragon_rails',
        '/api/live/stream': 'get_live_stream',
        '/api/compendium': 'get_compendium',
        '/api/areas': 'get_areas',
        '/api/autobuild': 'get_autobuild',
        '/api/autobuild/picturesize': 'get_picture_size',
        '/api/autobuild/pic': 'get_build_picture',
        '/api/autobuild/part': 'get_part',
        '/api/autobuild/partbin': 'get_part',
        '/api/autobuild/parttex': 'get_part',
        '/api/autobuild/schematicbuild': 'get_schematic_build',
        '/api/autobuild/schematic': 'get_schematic',
        '/api/autobuild/check': 'get_build_check',
        '/api/heropath': 'get_heropath',
        '/api/adventure': 'get_adventure',
        '/api/album': 'get_album',
        '/api/voice': 'get_voice',
        '/api/voice/sound': 'get_voice_sound',
        '/api/voice/about': 'get_voice_about',
        '/api/voice/scene': 'get_voice_scene',
        '/api/voice/photo': 'get_voice_photo',
        '/api/voice/chime': 'get_voice_chime',
        '/api/voice/reader': 'get_voice_reader',
        '/api/voice/import/sound': 'get_voice_import_sound',
    }
    GET_PREFIXES = (
        ('/save/', 'get_save_file'),
        ('/assets/', 'get_asset'),
        ('/tiles/', 'get_tile'),
    )
    # Answered while the app's data is still being built (the setup page asks them); every other /api/, /tiles/,
    # /assets/ and /save/ request waits for the data (503), and the page itself is the setup page then.
    DURING_SETUP = {'/api/setup', '/api/prefs', '/api/game', '/api/game/report'}

    def do_GET(self):
        if not self.guard(post=False):
            return
        url = urlparse(self.path)
        q = parse_qs(url.query)
        p = url.path
        if appstate.STATE is None and p not in self.DURING_SETUP:
            # Still building from the game's files: the setup page, which follows /api/setup and then reloads.
            if p in ('/', '/index.html'):
                return self.answer(lambda: self.send_file(os.path.join(WEB, 'setup.html')))
            if p.startswith(('/api/', '/tiles/', '/assets/', '/save/')):
                return self.send_error(503)
        name = self.GET_ROUTES.get(p) or next((m for start, m in self.GET_PREFIXES if p.startswith(start)), None)
        if name:
            return self.answer(lambda: getattr(self, name)(q, p))
        # The page's own files: one name under web/ (it has no folders).
        return self.answer(lambda: self.send_file(inside(WEB, 'index.html' if p in ('/', '') else unquote(p[1:]))))

    def get_setup(self, q, p):
        """GET /api/setup"""
        return self.send_json({'ready': appstate.STATE is not None, 'recomp': t.RECOMP,
                               **(appstate.SETUP.as_dict() if appstate.SETUP else {})})

    def get_prefs(self, q, p):
        """GET /api/prefs"""
        return self.send_json(prefs())

    def get_game(self, q, p):
        """GET /api/game"""
        return self.send_json(gamereport.game_info())

    def get_update(self, q, p):
        """GET /api/update: this version, the newest release, an update under way (updates.status). The check of this
        run starts with the first call while the page's setting "Check for updates" is on, and with "Auto Update" (off
        by default) the update follows when it finds a new version."""
        kept = prefs()
        return self.send_json(updates.status(auto=kept.get('totknotes.updatecheck') != '0',
                                             update_with=close_app if kept.get('totknotes.autoupdate') == '1' else None))

    def get_travel(self, q, p):
        """GET /api/travel: a travel waiting for the game to be clicked, and how the last one ended."""
        return self.send_json(livedata.travel_state())

    def get_hotkey(self, q, p):
        """GET /api/hotkey: the Compact window's hotkey (HOTKEY), for the gear's TotK Notes card."""
        return self.send_json(HOTKEY)

    def get_game_report(self, q, p):
        """GET /api/game/report"""
        return self.send_json({'text': gamereport.game_report()})

    def get_markers(self, q, p):
        """GET /api/markers"""
        # finished: each map tile's finished version (every tower's region surveyed, every story change made),
        # which "Show undiscovered" shows on every layer.
        return self.send_json({'markers': appstate.STATE.public, 'depths': appstate.STATE.depths,
                               'dungeons': appstate.STATE.dungeons, 'warps': appstate.STATE.warps,
                               'finished': appstate.TILES.choose(None) if appstate.TILES else None})

    def get_progress(self, q, p):
        """GET /api/progress"""
        slot = int(q['slot'][0]) if q.get('slot', [''])[0].isdigit() else None
        res = appstate.STATE.progress(slot)
        if q.get('v', [None])[0] == res.get('version'):
            return self.send_json({'same': True})
        return self.send_json(res)

    def get_heights(self, q, p):
        """GET /api/heights"""
        body = None
        try:
            body = mapmarks.height_tile(q.get('layer', [''])[0], int(q['col'][0]), int(q['row'][0]))
        except (KeyError, ValueError):
            pass
        if body is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'max-age=86400')
        self.end_headers()
        self.wfile.write(body)
        return

    def get_openmasks(self, q, p):
        """GET /api/openmasks"""
        m = appstate.TILES.open_masks() if appstate.TILES else ({}, {})
        return self.send_json({'towers': m[0], 'tiles': m[1]})

    def get_effecttex(self, q, p):
        """GET /api/effecttex"""
        f = gameassets.effect_texture(q.get('name', [''])[0])
        return self.send_file(f) if f else self.send_error(404)

    def get_live_heropath(self, q, p):
        """GET /api/live/heropath"""
        def num(k):
            try:
                return int(q.get(k, [''])[0])
            except ValueError:
                return None
        return self.send_json(livedata.heropath_reply(num('epoch'), num('end')))

    def get_mapopen(self, q, p):
        """GET /api/mapopen"""
        return self.send_json(gameassets.map_open_effect())

    def get_live_done(self, q, p):
        """GET /api/live/done"""
        # The live done and state strings (live_done), with the version they belong to.
        if livedata._DONE['ver'] is None:
            return self.send_json({'ver': None})
        return self.send_json({'ver': livedata._DONE['ver'], 'done': livedata._DONE['bits'], 'states': livedata._DONE['states'],
                               'quests': livedata._DONE['quests'], 'qoff': livedata._DONE.get('qoff') or {}, 'tiles': livedata._DONE.get('tiles'), 'tiles_load': bool(livedata._DONE.get('tiles_load')), 'hp': livedata._HP['ver'], 'compendium': livedata._DONE['book'],
                               'stats': livedata._DONE['stats'], 'shown': livedata._DONE.get('shown') or {},
                               'travel': livedata._DONE.get('travel') or {}, 'loot': livedata._DONE.get('loot') or {}})

    def get_live(self, q, p):
        """GET /api/live"""
        return self.send_json(livedata.live_sample(True))

    def get_live_health(self, q, p):
        """GET /api/live/health"""
        # Which live features work on the running game (live_health), from the last sample taken.
        with livegame.LIVE_LOCK:
            h = health._try('health', health.live_health, None)
        if h is None:
            # The check itself went wrong: said, not hidden.
            h = {'running': livegame.LIVE.proc is not None, 'problems': 1, 'rows': [
                {'key': 'health', 'label': 'This list', 'state': 'bad',
                 'note': f"Could not be made ({health._FAILED.get('health', ('error',))[0]})"}]}
        return self.send_json(h)

    def get_dragons(self, q, p):
        """GET /api/dragons"""
        return self.send_json(livedata.dragons_sample())

    def get_marks(self, q, p):
        """GET /api/marks"""
        return self.send_json(mapmarks.marks_sample())

    def get_dragon_rails(self, q, p):
        """GET /api/dragons/rails"""
        return self.send_json(gameassets.dragon_rails())

    def get_live_stream(self, q, p):
        """GET /api/live/stream"""
        return self.stream_live()

    def get_areas(self, q, p):
        """GET /api/areas?at=surface,1200.5,-340.2;sky,... : the game's own map area at each of these places (areagrid.py),
        for the icons the page makes as it runs (the others have theirs in the markers), null outside the map.
        {"wait": true} while the grid is being read, {} where it cannot be."""
        grid = areagrid.of(t.RECOMP)       # (of the game the map was built from, whichever runs)
        if grid.status != 'ready':
            return self.send_json({'wait': True} if grid.status == 'preparing' else {})
        try:
            at = [(layer, float(x), float(z)) for layer, x, z in (s.split(',') for s in q.get('at', [''])[0].split(';'))]
            return self.send_json({'areas': [grid.areas.at(*place) for place in at]})
        except (ValueError, OverflowError):
            raise BadRequest(400, 'not a place')

    def get_compendium(self, q, p):
        """GET /api/compendium"""
        return self.send_json({'entries': appstate.STATE.compendium})

    def get_autobuild(self, q, p):
        """GET /api/autobuild"""
        slot = q.get('slot', [''])[0]
        return self.send_json(appstate.STATE.autobuild(int(slot) if slot.isdigit() else None))

    def get_picture_size(self, q, p):
        """GET /api/autobuild/picturesize"""
        return self.send_json({'size': gameassets.build_picture_size()})

    def get_build_picture(self, q, p):
        """GET /api/autobuild/pic"""
        # A build's picture as the game drew it, kept by the app (autobuild.store_pictures), by its key.
        k = q.get('k', [''])[0]
        if len(k) == 16 and all(c in '0123456789abcdef' for c in k):
            return self.send_file(os.path.join(appstate.CACHE, 'autobuild', k + '.png'))
        return self.send_error(404)

    def get_part(self, q, p):
        """GET /api/autobuild/part, /api/autobuild/partbin, /api/autobuild/parttex"""
        # One object's model for drawing a build (app/partmodel.py), exported the first time it is asked for.
        name = q.get('a', [''])[0]
        if not name or not all(c.isalnum() or c == '_' for c in name):
            return self.send_error(404)
        if p == '/api/autobuild/parttex':
            # l: a smaller mip level of the texture (partmodel: <name>.<level>.png).
            lv = q.get('l', [''])[0]
            tail = f'.{int(lv)}.png' if lv.isdigit() and 0 < int(lv) < 16 else '.png'
            return self.send_file(os.path.join(appstate.CACHE, 'parts', name + tail))
        info = gameassets.part_model(name)
        if p == '/api/autobuild/part':
            return self.send_json(info or {'none': True})
        return self.send_file(os.path.join(appstate.CACHE, 'parts', name + '.bin')) if info else self.send_error(404)

    def get_schematic_build(self, q, p):
        """GET /api/autobuild/schematicbuild"""
        # A schematic's own record (its parts and their places), as a build's.
        import autobuild
        name = q.get('a', [''])[0]
        if name not in {s['actor'] for s in appstate.STATE.schematics()['schematics']}:
            return self.send_error(404)
        rec = (appstate.TILES.r if appstate.TILES else t.RomFS()).read(f'Game/BluePrint/CombinedActorInfo/{name}.cai')
        info = autobuild.parse(rec, size=len(rec))
        if not info:
            return self.send_error(404)
        return self.send_json({'parts': [{'actor': a, 'm': m} for a, m in zip(info['parts'], autobuild.placements(rec))],
                               'box': autobuild.bounds(rec)})

    def get_schematic(self, q, p):
        """GET /api/autobuild/schematic"""
        body = appstate.STATE.schematic_picture(q.get('a', [''])[0])
        if body is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'image/png')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'max-age=86400')
        self.end_headers()
        self.wfile.write(body)
        return

    def get_build_check(self, q, p):
        """GET /api/autobuild/check"""
        # A share code pasted on the page: what it builds, or ok false and why not (the same check as putting it
        # in: autobuild.decode, against this game's own parts).
        import autobuild
        try:
            rec, eye, _ = autobuild.decode(q.get('code', [''])[0], mapmarks.actor_names())
        except ValueError as e:
            return self.send_json({'ok': False, 'error': str(e)})
        if getattr(appstate.STATE, 'part_names', None) is None:
            appstate.STATE.part_names = autobuild.Names(appstate.TILES.r if appstate.TILES else t.RomFS())
        info = autobuild.parse(rec)
        # Its picture, when it is a build the game has drawn on this PC (the same record).
        key = autobuild.picture_key(rec)
        pic = key if os.path.isfile(os.path.join(appstate.CACHE, 'autobuild', key + '.png')) else None
        return self.send_json({'ok': True, 'parts': [{'actor': a, 'name': appstate.STATE.part_names(a), 'm': m}
                                                     for a, m in zip(info['parts'], autobuild.placements(rec))],
                               'links': info['links'], 'box': autobuild.bounds(rec), 'eye': eye, 'pic': pic, 'key': key})

    def get_heropath(self, q, p):
        """GET /api/heropath"""
        slot = q.get('slot', [''])[0]
        points = appstate.STATE.hero_path(int(slot) if slot.isdigit() else None)
        return self.send_json({'points': points, 'capacity': getattr(appstate.STATE, 'hero_capacity', 0)})

    def get_adventure(self, q, p):
        """GET /api/adventure"""
        return self.send_json(appstate.STATE.adventure)

    def get_album(self, q, p):
        """GET /api/album"""
        return self.send_json({'photos': album()})

    def get_voice(self, q, p):
        """GET /api/voice"""
        return self.send_json({**voicememories.MEMORIES.public(), 'photos': voicepictures.state()})

    def get_voice_reader(self, q, p):
        """GET /api/voice/reader"""
        return self.send_json(voiceocr.state())

    def get_voice_sound(self, q, p):
        """GET /api/voice/sound"""
        return self.send_sound(voicefiles.sound(q.get('id', [''])[0])[0])

    def get_voice_about(self, q, p):
        """GET /api/voice/about"""
        got = voicefiles.about(q.get('id', [''])[0])
        return self.send_json(got) if got else self.send_error(404)

    def get_voice_scene(self, q, p):
        """GET /api/voice/scene"""
        return self.send_file(voicefiles.scene(q.get('id', [''])[0]))

    def get_voice_photo(self, q, p):
        """GET /api/voice/photo"""
        return self.send_file(voicepictures.path(q.get('id', [''])[0]))

    def get_voice_import_sound(self, q, p):
        """GET /api/voice/import/sound"""
        try:
            return self.send_sound(voicefiles.current(int(q['n'][0])).path(int(q['i'][0])))
        except (KeyError, ValueError):
            return self.send_error(404)

    def get_voice_chime(self, q, p):
        """GET /api/voice/chime"""
        body = voicememories.chime(q.get('k', [''])[0])
        if body is None:
            return self.send_error(404)
        self.send_response(200)
        self.send_header('Content-Type', 'audio/wav')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def get_save_file(self, q, p):
        """GET /save/..."""
        # The player's own pictures: album/ (photos and thumbnails) and picturebook/ (Compendium photos).
        parts = p.split('/')[2:]
        name = unquote(parts[1]) if len(parts) == 2 else ''
        if parts[:1] in (['album'], ['picturebook']) and name.endswith('.jpg') and user_dir():
            return self.send_file(inside(os.path.join(user_dir(), parts[0]), name))
        return self.send_error(404)

    def get_asset(self, q, p):
        """GET /assets/..."""
        parts = p.split('/')[2:]
        if parts == ['icon_parts.json']:
            return self.send_file(os.path.join(appstate.CACHE, 'icon_parts.json'))
        if len(parts) == 2 and parts[0] in ('icons', 'fonts', 'compendium', 'dragons', 'profiles', 'dungeons', 'effects'):
            return self.send_file(inside(os.path.join(appstate.CACHE, parts[0]), unquote(parts[1])))
        return self.send_error(404)

    def get_tile(self, q, p):
        """GET /tiles/..."""
        parts = p.split('/')[2:]
        v = q.get('v', [''])[0]
        # /tiles/<layer>/openmask/<tower number>.png?ab=<A|B>: the game's mask of a tower's region.
        if len(parts) == 3 and parts[1] == 'openmask' and parts[2][:-4].isdigit() and parts[2].endswith('.png') and appstate.TILES:
            ab = q.get('ab', [''])[0]
            f = appstate.TILES.open_mask(parts[0], int(parts[2][:-4]), ab) if ab in ('', 'A', 'B') else None
            return self.send_file(f) if f else self.send_error(404)
        if len(parts) == 3 and parts[2].endswith('.png') and all(c in 'FTAB_' for c in v):
            nums = parts[2][:-4].split('-')
            if parts[0] in ('surface', 'sky', 'depths') and all(n.isdigit() for n in nums):
                if parts[1] == '0s' and len(nums) == 4:
                    f = appstate.TILES.path(parts[0], 0, int(nums[0]), int(nums[1]), v, (int(nums[2]), int(nums[3])))
                elif parts[1].isdigit() and len(nums) == 2:
                    f = appstate.TILES.path(parts[0], int(parts[1]), int(nums[0]), int(nums[1]), v)
                else:
                    f = None
                if f:
                    return self.send_file(f, store=False)
        return self.send_error(404)



def load_data(progress=None):
    """init_data, after a build (progress: its firstrun.Progress) or at a start with the data already built. A failure is
    shown on the setup page (it stays up, since STATE stays None) instead of ending the thread unseen with every step
    ticked (audit 2026-11-17), and the data is marked as not built, so the next start builds it again."""
    try:
        voicefiles.clear_incoming()     # (what an import left there when the app was closed in the middle of it)
        init_data()
        threading.Thread(target=warm_live, daemon=True, name='warm live').start()
    except Exception as ex:
        import traceback
        traceback.print_exc()
        try:
            firstrun.invalidate(t.RECOMP)
        except OSError:
            pass
        p = progress or firstrun.Progress()
        p.error, p.again = f"Loading the app's data: {ex!r}", True
        appstate.SETUP = p


def warm_live():
    """The first readings of a game already running, made as the app starts instead of when the page first asks (audit
    P-5): attaching to the game and its first sample (0.3 s), the save the live progress is checked against, and the
    search for the map's pins (2.3 s, in a thread of its own). The same work the page's first requests start, only
    earlier: measured on a cold start beside the running game, the page asked for them 0.6 s after it opened and showed
    the pins at 4 s. Nothing is done when no game runs (the page's readings attach when one starts)."""
    try:
        livedata.live_sample()
        if livegame.LIVE.proc is None:
            return
        # Before anything else touches the game: a fast travel setup left behind by an app that was killed or
        # crashed mid-travel would have the game queueing a travel every frame for ever, and nothing else repairs
        # it -- the status row would simply refuse and hide the button (review, 2026-12-01).
        try:
            import fasttravel
            if fasttravel.recover(pid=livegame.LIVE.pid):
                # (printed, as the log's lines are: applog.note takes an error, and called without one it raised,
                # so a repair was logged as a failure to look for one; 2026-12-07)
                print('a fast travel setup left behind was taken out of the game', flush=True)
        except Exception as e:      # (no game of the measured build, or it went away: nothing to repair)
            import applog
            applog.note('looking for a fast travel setup left behind', e)
        if appstate.STATE is not None:
            appstate.STATE.progress()
        mapmarks.marks_sample()
    except Exception as e:          # (a warm-up that fails changes nothing: the page's own requests do the same work)
        import applog
        applog.note('the warm-up of the first readings', e)


def start_data():
    """Loads the app's data, or builds it first (in the background; the setup page follows it)."""
    if firstrun.ready():
        load_data()
        return
    appstate.SETUP = firstrun.start()
    progress = appstate.SETUP

    def wait():
        while not (progress.done or progress.error):
            time.sleep(0.2)
        if progress.done:
            load_data(progress)
    threading.Thread(target=wait, daemon=True).start()


# The app's own port, the same at every start (port 0 to serve): the window's storage and cache belong to the page's
# address, so with a new random port at every start its cache never served anything again and only grew (207 MB here),
# and every setting lived only in the server's copy (prefs.js). Taken when free; when another program holds it, any free
# port, as before. A number no common program uses (none in IANA's list).
APP_PORT = 47231


def close_app():
    """Ends the app for an update: its windows are closed (CLOSE_WINDOWS), and with them the program; where that
    cannot be done (a tab of the default browser) or has not ended it within 10 s, the program ends outright. Its
    settings are already written: every change is, as it is made (prefs_change)."""
    global CLOSING
    CLOSING = True
    if CLOSE_WINDOWS:
        try:
            CLOSE_WINDOWS()
        except Exception as e:
            import applog
            applog.note('closing the windows for an update', e)
    timer = threading.Timer(10 if CLOSE_WINDOWS else 0.5, lambda: os._exit(0))
    timer.daemon = True
    timer.start()


def serve(port=0):
    """Starts the server on 127.0.0.1 in a background thread; returns the port: `port`, or for 0 APP_PORT where it is
    free, else a free one."""
    start_data()
    # Windows sleeps in steps of ~15.6 ms by default; 1 ms steps keep the live stream's reads evenly spaced.
    try:
        import ctypes
        ctypes.WinDLL('winmm').timeBeginPeriod(1)
    except OSError:
        pass
    global PORT
    httpd = None
    if port == 0:
        try:
            httpd = Server(('127.0.0.1', APP_PORT), Handler)
        except OSError:
            pass                    # (another program has it, or a second copy of the app: a free one)
    httpd = httpd or Server(('127.0.0.1', port), Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    PORT = httpd.server_address[1]
    return PORT


class Server(ThreadingHTTPServer):
    # On Windows SO_REUSEADDR (http.server's default) lets a second socket bind a port that is already in use, so a
    # port taken by another program would not be noticed: asked for exclusively instead.
    allow_reuse_address = False
    daemon_threads = True      # live streams never end on their own
    # How many connections may wait to be taken. A window opens six at once and the Compact window six more; Python's own 5
    # is full with six, and Windows refuses the rest after trying for 2 seconds: with the server busy that long (its
    # start, beside the running game) a window did not get one of its scripts (measured 2026-12-21: of 12 connections made
    # while none was taken for 2.5 seconds, 6 were refused, none with 128). The map then stopped with "placeIcon is not
    # defined" (the player, 2026-12-21) or without gl.js (2026-12-07, its cause not known then).
    request_queue_size = 128

    def server_bind(self):
        import socket
        if hasattr(socket, 'SO_EXCLUSIVEADDRUSE'):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def scratch(folder):
    """A test server's own settings files (CLAUDE.md: a test server must not share the player's), in folder; the
    layouts the app has worked out are copied there first, so that the test starts from what the app knows."""
    os.makedirs(folder, exist_ok=True)
    layouts = os.path.join(folder, 'layouts.json')
    if not os.path.exists(layouts) and os.path.exists(appstate.LAYOUTS_FILE):
        import shutil
        shutil.copyfile(appstate.LAYOUTS_FILE, layouts)
    appstate.PREFS_FILE, appstate.GUIDE_FILE, appstate.LAYOUTS_FILE, appstate.VOICE_FILE, appstate.VOICE_DIR = (
        os.path.join(folder, n) for n in ('prefs.json', 'guide.json', 'layouts.json', 'voice.json', 'voices'))


if __name__ == '__main__':
    # python server.py [PORT] [--scratch FOLDER]: a server on its own (tests). It prints the address to open, with
    # this run's key; scripts send the key as an X-TotK-Key header.
    args = sys.argv[1:]
    if '--scratch' in args:
        i = args.index('--scratch')
        scratch(args[i + 1])
        import applog
        applog.start(args[i + 1])          # (its log beside its other files, not in the app's data folder)
        del args[i:i + 2]
    port = serve(int(args[0]) if args else 8765)
    print(f'TotK Notes on {entry_url()}\nkey: {KEY}', flush=True)
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass
