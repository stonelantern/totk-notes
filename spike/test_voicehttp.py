"""Checks the voice memories' routes of app/server.py on a real server on a free port: the list, the switch and the reset, a
sound in parts as the window's player asks for it (Range), the picture of what one is about, an import from the dropped files to the copies, what is answered
when something cannot be done, that Windows' dialogs lead to the same, what the app's log has of it (never a file's name), and
that none of it answers without this run's key.
The app's data folder is a temporary one; no game and no sound is needed.

  test_voicehttp.py     runs every check; exit code 1 if one fails
"""
import contextlib
import io
import json
import os
import socket
import threading
import time
from urllib.parse import quote

from testkit import check, done, patched, scratch
from test_http import Http
import appstate
import server
import voicefiles
import voicememories
import voiceocr

SOUND = bytes(range(256)) * 700            # (179,200 bytes: more than one piece of what the server sends at a time)


def main(tmp):
    httpd = server.Server(('127.0.0.1', 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    port = httpd.server_address[1]
    try:
        with patched(server, PORT=port):
            routes(tmp, Http(port))
    finally:
        httpd.shutdown()
        httpd.server_close()


def routes(tmp, req):
    key = {'X-TotK-Key': server.KEY}

    def get(path, **heads):
        st, h, b = req('GET', path, {**key, **{k.replace('_', '-'): v for k, v in heads.items()}})
        return st, h, b

    def post(path, what=None, raw=None, kind=None):
        st, _, b = req('POST', path, {**key, 'Content-Type': kind or ('application/json' if raw is None else 'application/octet-stream')},
                       json.dumps(what or {}).encode() if raw is None else raw)
        try:
            return st, json.loads(b)
        except ValueError:
            return st, b

    def why(what, req_=None, raw=None):
        """What an import/ request is refused with: the status and the reason the page is told."""
        st, got = post(f'/api/voice/import/{what}', req_, raw=raw)
        return st, got.get('error') if isinstance(got, dict) else None

    def logged(*a):
        """What the app's log has of a POST (print is what goes there: applog.py), and its answer."""
        with contextlib.redirect_stdout(io.StringIO()) as said:
            got = post(*a)
        return said.getvalue().strip(), got

    for method, path in (('GET', '/api/voice'), ('GET', '/api/voice/sound?id=zelda-1'), ('GET', '/api/voice/scene?id=zelda-1'), ('GET', '/api/voice/reader'), ('POST', '/api/voice/reader'), ('POST', '/api/voice/reset'), ('POST', '/api/voice/import/file?n=1&name=x.mp3'), ('POST', '/api/voice/import/scene?n=1&id=zelda-1')):
        check(f'{method} {path} without the key: refused', req(method, path, {'Content-Type': 'application/json'}, b'{}' if method == 'POST' else b'')[0] == 403)

    st, h, b = get('/api/voice')
    v = json.loads(b)
    check('the list: 240 memories, none found, the sensor off', st == 200 and len(v['memories']) == 240 and not v['on'] and not any(m['found'] for m in v['memories']))
    st, got = post('/api/voice/on', {'on': True})
    v2 = json.loads(get('/api/voice')[2])
    check('the switch: on, and a new version for the pages', st == 200 and got == {'ok': True} and v2['on'] and v2['ver'] != v['ver'])
    post('/api/voice/on', {'on': 'yes'})
    check('... only a true is on', json.loads(get('/api/voice')[2])['on'] is False)
    voicememories.MEMORIES.data['found']['zelda-3'] = 5
    check('found: when', next(m for m in json.loads(get('/api/voice')[2])['memories'] if m['id'] == 'zelda-3')['found'] == 5)
    post('/api/voice/reset')
    check('the reset: none found', not any(m['found'] for m in json.loads(get('/api/voice')[2])['memories']))

    # -- an import of dropped files, as the page makes it
    st, got = post('/api/voice/import/start')
    n = got['n']
    for name, raw in (('Zelda/001.mp3', SOUND), ('Zelda/001.txt', 'What she says – yes.'.encode()), ('Rauru 2.ogg', b'ogg'), ('ゼルダ 5.mp3', b'five')):
        st, got = post(f'/api/voice/import/file?n={n}&name={quote(name)}', raw=raw)
        check(f'dropped: {name}', st == 200 and got == {'ok': True}, (st, got))
    check('... as anything but bytes: refused', post(f'/api/voice/import/file?n={n}&name=x.mp3', raw=b'{}', kind='application/json')[0] == 415)
    check('... to an import there is none of: said', post(f'/api/voice/import/file?n={n + 1}&name=x.mp3', raw=b'x')[0] == 400)
    check('... with no number of one: refused', post('/api/voice/import/file?name=x.mp3', raw=b'x')[0] == 400)
    # One that cannot be taken is answered only once all of it has come: a window still sending may not hear the answer.
    with socket.create_connection(('127.0.0.1', req.port), timeout=5) as s:
        s.sendall(f'POST /api/voice/import/file?n={n + 1}&name=x.wav HTTP/1.0\r\nHost: {req.host}\r\nX-TotK-Key: {server.KEY}\r\n'
                  f'Content-Type: application/octet-stream\r\nContent-Length: 5000\r\n\r\n'.encode() + b'x' * 1000)
        s.settimeout(0.3)
        try:
            early = s.recv(100)
        except TimeoutError:
            early = None
        s.settimeout(5)
        s.sendall(b'x' * 4000)
        said = b''
        while more := s.recv(65536):
            said += more
    check('... one that cannot be taken: answered once it has all come, with why', early is None and b' 400 ' in said.split(b'\r\n')[0]
          and b'choose the files again' in said, (early, said[:200]))

    class Full(OSError):
        pass
    with patched(voicefiles.Import, add_upload=lambda self, name, read, size: read(1000) and (_ for _ in ()).throw(Full(28, 'No space left on device', 'C:/x'))):
        st, got = post(f'/api/voice/import/file?n={n}&name=x.wav', raw=b'x' * 5000)
    check('... a full disk half way: said, without a path', st == 400 and got == {'ok': False, 'error': 'No space left on device'}, (st, got))
    with patched(voicefiles, MOST_BYTES=4):
        check('... too large: refused before it is read', post(f'/api/voice/import/file?n={n}&name=x.mp3', raw=b'12345')[0] == 413)
    st, look = post('/api/voice/import/look', {'n': n})
    items = {it['id']: it['i'] for it in look['items']}
    check('the look: each file\'s memory', st == 200 and set(items) == {'zelda-1', 'rauru-2', 'zelda-5'}, look)
    st, h, b = get(f'/api/voice/import/sound?n={n}&i={items["zelda-1"]}')
    check('one of its files played before it is kept', st == 200 and b == SOUND and h['content-type'] == ['audio/mpeg'], (st, len(b)))
    st, h, b = get(f'/api/voice/import/sound?n={n}&i={items["zelda-1"]}', Range='bytes=1010-1019')
    check('... and a piece of it', st == 206 and b == SOUND[1010:1020] and h['content-range'] == [f'bytes 1010-1019/{len(SOUND)}'], (st, h.get('content-range'), len(b)))
    for q in (f'n={n}&i=99', f'n={n}&i=-1', f'n={n + 1}&i=0', f'n={n}', 'n=x&i=0'):
        check(f'a file there is none of ({q}): 404', get('/api/voice/import/sound?' + q)[0] == 404)
    def windows(*tags, why=''):
        return patched(voicefiles.voiceread, languages=lambda: list(tags), MISSING=why)
    with windows('en-US'):
        said, (st, got) = logged('/api/voice/import/heard', {'files': 3, 'sure': 2, 'sound': 1, 'broken': 1, 'words': 239, 'exact': 238, 'long': [
            {'secs': 5030, 'film': 1, 'shows': 'avc', 'by': 'sound', 'lang': 'en', 'parts': 240, 'twice': 1}, {'secs': 600, 'film': 0, 'shows': 'hevc', 'by': '', 'talk': 50, 'silent': 0, 'parts': 0, 'twice': 0}]})
    check('what the page made of an import: in the log', st == 200 and got == {'ok': True} and said == (
        'voice memories: an import, 3 files, 2 matched (1 by sound), 1 that do not play; words for 239, 238 exact; '
        'a film of 5030 s (avc): 240 memories by sound, 1 in it twice, its words in en; '
        'a recording of 600 s (hevc): 0 memories by nothing, 0 in it twice, 50 stretches of speech, 0 silences'), (st, said))
    with windows('ja'):
        odd = [logged('/api/voice/import/heard', w) for w in ({'files': 'Zelda 1.mp3', 'sure': -1, 'broken': True, 'long': [{'secs': ['a'], 'parts': '\n2026', 'by': 'Zelda 2', 'shows': 'a\nb', 'lang': ['Zelda']}, 'x', None]}, {'long': 'all'}, {})]
    check('... numbers and the names of kinds alone are taken from it', [(o[1][0], o[0].count('\n')) for o in odd] == [(200, 0)] * 3
          and all(o[0].startswith('voice memories: an import, 0 files, 0 matched (0 by sound), 0 that do not play; words for 0, 0 exact (no text recognition for English here)') for o in odd)
          and not any(w in o[0] for o in odd for w in ('Zelda', '2026', 'a]', 'True')), odd)

    with windows('es-MX', 'ja'):
        said, _ = logged('/api/voice/import/heard', {'files': 1})
    check('... that English was read with another language\'s text recognition', said == 'voice memories: an import, 1 files, 0 matched (0 by sound), 0 that do not play; words for 0, 0 exact (read with es-MX)', said)
    with windows(why='why it is'):
        said, _ = logged('/api/voice/import/heard', {'files': 1, 'sure': 1, 'sound': 1, 'wrong': 2})
    check('... why nothing can be read, and in how many something is wrong with the sound', said == 'voice memories: an import, 1 files, 1 matched (1 by sound), 0 that do not play; words for 0, 0 exact (no text recognition for English here: why it is); something wrong in the sound of 2', said)

    # -- what Windows reads English with, and having it add that (voiceocr.py)
    with windows('ja', 'es-MX'):
        st, h, b = get('/api/voice/reader')
        check('what reads English on this PC', st == 200 and json.loads(b) == voiceocr.state() == {'tag': 'es-MX', 'own': False, 'can': True, 'adding': False, 'error': ''}, (st, b))
        done_ = []
        with patched(voiceocr, add=lambda: done_.append('add') or True, settings=lambda: done_.append('settings')):
            got = [post('/api/voice/reader', w) for w in ({'do': 'add'}, {'do': 'settings'}, {}, {'do': 'remove'})]
        check('Windows asked to add it, or its settings opened; nothing else', done_ == ['add', 'settings'] and [st for st, _ in got] == [200, 200, 400, 400] and got[0][1] == {'ok': True, **voiceocr.state()} and not got[3][1]['ok'], (done_, got))

        def none():
            raise OSError(2, 'nothing opens that')
        with patched(voiceocr, settings=none):
            st, got = post('/api/voice/reader', {'do': 'settings'})
        check('... its settings cannot be opened: said', st == 400 and got == {'ok': False, 'error': 'nothing opens that'}, (st, got))

    # -- what is known of them by their sound, off their pictures, and of their words
    post('/api/voice/import/held', {'n': n, 'name': 'C:\\Videos\\My film.mp4', 'size': 900 << 20, 'held': 0})
    imp = voicefiles.current(n)
    check('a film that stays where it is: only its name', imp.items[-1] == {'name': 'C:/Videos/My film.mp4', 'path': None, 'size': 900 << 20, 'held': 0}, imp.items[-1])
    bad = [why('held', {'n': n, **w}) for w in ({}, {'name': 'x.mp4', 'size': -1, 'held': 0}, {'name': 'x.mp4', 'size': '1', 'held': 0}, {'name': 5, 'size': 1, 'held': 0}, {'name': 'x.mp4', 'size': 1})]
    check('... not said which: refused, and why', bad == [(400, 'which file is not said')] * 5 and len(imp.items) == 4, bad)
    film = os.path.join(tmp, 'My film.mkv')
    with open(film, 'wb') as f:
        f.write(SOUND)
    imp.items.append({'name': 'My film.mkv', 'path': film, 'size': len(SOUND)})
    st, h, b = get(f'/api/voice/import/sound?n={n}&i={len(imp.items) - 1}', Range='bytes=0-3')
    check('a film on the disk: read piece by piece', st == 206 and h['content-type'] == ['video/x-matroska'] and b == SOUND[:4], (st, h.get('content-type'), b))
    imp.items.pop()
    asked = []
    with patched(voicefiles.voicecheck, find=lambda files: asked.append(files) or [[{'id': 'zelda-9', 'from': 1.0, 'to': 9.5, 'like': 0.9, 'sure': True, 'again': False}]] * len(files)):
        st, got = post('/api/voice/import/match', {'n': n, 'levels': {'0': 'AAEC', '1': '//8='}})
    check('their loudness sent: which memories they hold', st == 200 and asked == [[b'\0\1\2', b'\xff\xff']] and set(got['found']) == {'0', '1'} and got['found']['1'][0]['id'] == 'zelda-9', (st, asked, got))
    with patched(voicefiles.voicecheck, find=lambda files: [[] for _ in files]):
        st, got = post('/api/voice/import/match', {'n': n, 'levels': {'0': 'A' * (3 << 20)}})
        check('... of hours of sound', st == 200 and got == {'ok': True, 'found': {'0': []}}, (st, got))
        bad = [why('match', {'n': n, 'levels': w}) for w in ('x', {'0': 5}, None, {'x': 'AAEC'}, {'0': 'A'})]
        check('... as no sound can be: refused', [b[0] for b in bad] == [400] * 5 and [b[1] for b in bad[:3]] == ['no sound was sent'] * 3, bad)
    js = {**key, 'Content-Type': 'application/json'}
    check('... more than there can be: refused before it is read', [req('POST', '/api/voice/import/match', {**js, 'Content-Length': str(k)})[0] for k in (9 << 20, 1 << 40)] == [413] * 2)
    check('... and any other route takes less', req('POST', '/api/voice/import/look', {**js, 'Content-Length': str(2 << 20)})[0] == 413)

    asked = []
    with patched(voicefiles.voicecheck, compare=lambda id_, levels, apart=0.0: asked.append((id_, levels)) or ([['gap', 1.0, 2.0]], [0.0, 0.1])):
        st, got = post('/api/voice/import/listen', {'n': n, 'rows': [{'i': 0, 'id': 'zelda-1', 'from': 0.02, 'to': 0.06}, {'i': 0, 'id': 'zelda-2'}]})
        check('what is wrong with their sound, and where they are in it', st == 200 and got == {'ok': True, 'wrong': [[['gap', 1.0, 2.0]]] * 2, 'places': [[0.0, 0.1]] * 2} and [a[0] for a in asked] == ['zelda-1', 'zelda-2'] and len(asked[0][1]) == 2, (st, got, len(asked[0][1])))
        bad = [why('listen', {'n': n, 'rows': w}) for w in ('x', [{'i': 77, 'id': 'zelda-1'}], [{'i': 0, 'id': 'x'}])]
        check('... of which is not said, or none of this import: refused', [b[0] for b in bad] == [400] * 3, bad)

    seen = []
    with patched(voicefiles.Import, title=lambda self, gray: seen.append(gray) or {'id': 'zelda-9', 'lang': 'en'}, picture=lambda self, *a: seen.append(a) or {'text': 'What – she says', 'exact': False}):
        got = post(f'/api/voice/import/title?n={n}&w=3&h=2', raw=b'\0\1\2\3\4\5'), post(f'/api/voice/import/picture?n={n}&w=2&h=1&id=zelda-9&lang=es', raw=b'\7\x08'), post(f'/api/voice/import/picture?n={n}&w=1&h=1&id=zelda-9&last=1', raw=b'\7')
        check('a picture: its rows one under the other, a byte a pixel', got[0] == (200, {'ok': True, 'id': 'zelda-9', 'lang': 'en'}) and seen[0].tolist() == [[0, 1, 2], [3, 4, 5]], (got, seen))
        check('... one with the words of a memory: which, its language, whether it is the last', got[1] == got[2] == (200, {'ok': True, 'text': 'What – she says', 'exact': False})
              and [(a[0], a[1].tolist(), *a[2:]) for a in seen[1:]] == [('zelda-9', [[7, 8]], 'es', False), ('zelda-9', [[7]], 'en', True)], (got, seen))
        bad = [why(q, raw=b'123456') for q in (f'title?n={n}&w=3&h=3', f'title?n={n}&w=-3&h=-2', f'title?n={n}&w=0&h=6', f'title?n={n}&w=a&h=6', f'title?n={n}&h=6', 'picture?w=3&h=2&id=zelda-9')]
        check('... that is none: refused', bad == [(400, 'that is no picture')] * 3 + [(400, 'bad request')] * 3 and len(seen) == 3, bad)
        with patched(server.Handler, MOST_PIXELS=5):
            check('... larger than any: refused before it is read', post(f'/api/voice/import/title?n={n}&w=3&h=2', raw=b'123456')[0] == 413)
    st, got = post(f'/api/voice/import/part?n={n}&id=zelda-9&end=.m4a', raw=SOUND)
    with open(imp.parts['zelda-9'], 'rb') as f:
        check('a memory\'s sound, cut out by the page', st == 200 and got == {'ok': True} and f.read() == SOUND)
    bad = [post(f'/api/voice/import/part?n={k}{q}', raw=b'x')[0] for k, q in ((n, '&id=zelda-999&end=.m4a'), (n, '&id=zelda-9&end=.exe'), (n, '&id=zelda-9'), (n, ''), (n + 1, '&id=zelda-9&end=.m4a'))]
    check('... of no memory, of no kind of sound, for another import: refused', bad == [400] * 5 and set(imp.parts) == {'zelda-9'}, bad)

    # The picture of what one is about: where the page stands in a film's, and what was cut out of it.
    seen, page = [], {'page': {'left': 30.0, 'pitch': 36.0, 'first': 300.0, 'cross': None, 'over': [], 'titled': True}}
    with patched(voicefiles.Import, page=lambda self, *a: seen.append(a) or page):
        got = post(f'/api/voice/import/page?n={n}&w=2&h=1&id=zelda-9&lang=es', raw=b'\7\x08')
        check('where the page stands in a picture: of which memory, and its language', got == (200, {'ok': True, **page}) and [(a[0], a[1].tolist(), *a[2:]) for a in seen] == [('zelda-9', [[7, 8]], 'es')], (got, seen))
        check('... in what is none: refused', why(f'page?n={n}&w=3&h=3&id=zelda-9', raw=b'12') == (400, 'that is no picture') and len(seen) == 1)
    picture = b'\xff\xd8\xff\xe0' + SOUND[:5000]
    st, got = post(f'/api/voice/import/scene?n={n}&id=zelda-1', raw=picture)
    with open(imp.scenes['zelda-1'], 'rb') as f:
        check('... and what was cut out of it', st == 200 and got == {'ok': True} and f.read() == picture, (st, got))
    bad = [post(f'/api/voice/import/scene?n={k}{q}', raw=b)[0] for k, q, b in ((n, '&id=zelda-999', picture), (n, '', picture), (n, '&id=zelda-2', b'<svg/>'), (n, '&id=zelda-2', b''), (n, '&id=zelda-2', picture + b' ' * voicefiles.MOST_SCENE), (n + 1, '&id=zelda-2', picture))]
    check('... of no memory, no such picture, one far too large, for another import: refused', bad == [400] * 6 and set(imp.scenes) == {'zelda-1'}, bad)

    with patched(voicefiles.voicematch, coded=lambda id_: True, exact=lambda id_, text: text == 'What she says – yes.'):
        st, got = post('/api/voice/import/check', {'n': n, 'rows': [{'i': items['zelda-1'], 'id': 'zelda-1'}]})
        check('whether the words that came are right', st == 200 and got == {'ok': True, 'words': {'zelda-1': {'text': 'What she says – yes.', 'exact': True}}}, (st, got))
        bad = [why('check', {'n': n, 'rows': w}) for w in ('x', [5], [{'i': 0}], [{'id': 'zelda-1'}], [{'i': '0', 'id': 'zelda-1'}], [{'i': 99, 'id': 'zelda-1'}], [{'i': 0, 'id': 'zelda-1', 'to': 5}], [{'i': 0, 'id': 'zelda-1', 'from': 'a', 'to': 5}])]
        check('... of which files is not said: refused', [b[0] for b in bad] == [400] * 8 and [b[1] for b in bad[:6]] == ['which files is not said'] * 5 + ['not a file of this import'], bad)
        st, got = post('/api/voice/import/correct', {'n': n, 'id': 'zelda-9', 'text': 'What she  says – no.'})
        check('words put right by hand: not yet', st == 200 and got == {'ok': True, 'text': 'What she says – no.', 'exact': False, 'doubts': []}, (st, got))
        bad = [why('correct', {'n': n, **w}) for w in ({'id': 'zelda-9'}, {'id': 'zelda-9', 'text': ['x']}, {'id': 'x', 'text': 'x'}, {'text': 'x'})]
        check('... none, or of no memory: refused', [b[0] for b in bad] == [400] * 4 and [b[1] for b in bad[:2]] == ['no words were sent'] * 2 and 'no words were sent' not in (bad[2][1], bad[3][1]), bad)
    imp.hand.clear()
    imp.right.clear()
    check('keeping nothing that was chosen: said', post('/api/voice/import/keep', {'n': n, 'take': 'all'})[0] == 400)
    said, got = logged('/api/voice/import/seen', {'memories': 240, 'films': 1, 'looks': 240, 'pages': 240, 'laid': 240, 'cut': 238, 'sent': 238, 'error': '', 'why': ''})
    check('what came of the pictures: in the log', got == (200, {'ok': True}) and said == 'voice memories: pictures for 240 memories out of 1 films: 240 looks, a page for 240, 240 of them as the official app has it, 238 cut out, 238 taken', (said, got))
    imp.refused.clear()
    said = [logged(f'/api/voice/import/{q}', None, b'<svg/>')[0] for q in (f'scene?n={n}&id=zelda-2', f'scene?n={n}&id=zelda-3', f'title?n={n}&w=3&h=3', f'title?n={n}&w=3&h=3', f'scene?n={n + 1}&id=zelda-2')]
    check('... what was sent and refused: the first of each kind, without what it says; nothing of an import that is over', said == ['voice memories: import/scene came to nothing (ValueError)', '', 'voice memories: import/title came to nothing (ValueError)', '', ''], said)
    said, (st, got) = logged('/api/voice/import/keep', {'n': n, 'take': [{'i': items['zelda-1'], 'id': '../../x'}]})
    check('keeping under a name that is no memory: refused, with why', st == 400 and got['ok'] is False and got['error'], (st, got))
    check('... in the log that it came to nothing, not what it says, which can name a file', said == 'voice memories: import/keep came to nothing (ValueError)', said)
    said, (st, got) = logged('/api/voice/import/keep', {'n': n, 'take': [{'i': items['zelda-1'], 'id': 'zelda-1', 'long': 3.5}, {'i': items['rauru-2'], 'id': 'rauru-2'}]})
    check('kept', st == 200 and got == {'ok': True, 'kept': 2, 'words': 1, 'exact': 0, 'scenes': 1}, (st, got))
    check('... and in the log, how many', said == 'voice memories: 2 sounds added, 1 with words, 0 of them exact, 1 with a picture', said)
    ms = {m['id']: m for m in json.loads(get('/api/voice')[2])['memories']}
    check('the list says which have a sound, and words', ms['zelda-1'].get('sound') == 1 and ms['zelda-1'].get('words') == 1 and ms['rauru-2'].get('sound') == 1
          and 'words' not in ms['rauru-2'] and 'sound' not in ms['zelda-5'])

    # -- one put right by hand
    fix = lambda what, **w: post(f'/api/voice/fix/{what}', w)       # noqa: E731
    asked = []
    with patched(voicefiles, heard=lambda id_, levels, span: asked.append((id_, levels, span)) or {'wrong': [], 'place': None, 'other': None}):
        st, got = fix('look', id='zelda-1', levels='AAEC', **{'from': 1, 'to': 2.5})
        check('what is wrong with a stretch of it', st == 200 and got == {'ok': True, 'wrong': [], 'place': None, 'other': None} and asked == [('zelda-1', b'\0\1\2', (1.0, 2.5))], (st, got, asked))
        check('... of hours of sound', fix('look', id='zelda-1', levels='A' * (3 << 20), **{'from': 1, 'to': 2})[0] == 200)
        bad = [fix('look', **w) for w in ({'id': 'zelda-1', 'from': 1, 'to': 2}, {'id': 'zelda-1', 'levels': 'AAEC'}, {'id': 'zelda-1', 'levels': 'A', 'from': 1, 'to': 2}, {'id': 'zelda-1', 'levels': 'AAEC', 'from': 'x', 'to': 2})]
        check('... no sound, or not which part of it: refused', [b[0] for b in bad] == [400] * 4 and bad[0][1]['error'] == 'no sound was sent', bad)
    with patched(voicefiles.voicematch, exact=lambda id_, text: text == 'What she says – yes.'), patched(voicefiles.voicecheck, doubts=lambda text: ['tbe']):
        got = [fix('words', id='zelda-1', text=s) for s in ('What she says – yes.', 'And this is not what she says at all.', 'Il pleuvait.')]
        check('whether words are its own; where not, those perhaps misread', got == [(200, {'ok': True, 'exact': True, 'doubts': []}), (200, {'ok': True, 'exact': False, 'doubts': ['tbe']}), (200, {'ok': True, 'exact': None, 'doubts': []})], got)
        check('... of no memory, or none: refused', [fix('words', **w)[0] for w in ({'id': 'x', 'text': 'a'}, {'text': 'a'}, {'id': 'zelda-1'}, {'id': ['a'], 'text': 'a'})] == [400] * 4)
        st, got = fix('keep', id='zelda-1', text='What she says – yes.', long=3.5, wrong=[], **{'from': 0.25, 'to': 3.25})
        about = json.loads(get('/api/voice/about?id=zelda-1')[2])
        check('kept as it was put right, and told so to the page', st == 200 and got == {'ok': True, 'text': 'What she says – yes.', 'exact': True} and (about['from'], about['to'], about['exact'], about['wrong'], about['words']) == (0.25, 3.25, True, [], {'timed': False, 'text': 'What she says – yes.'}), (st, got, about))
        said, (st, got) = logged('/api/voice/fix/keep', {'id': 'zelda-5', 'from': 0, 'to': 1})
        check('... one without a sound: refused, with why', st == 400 and 'no sound' in got['error'] and said == 'voice memories: fix/keep came to nothing (ValueError)', (st, got, said))
        check('... nor without its place', fix('keep', id='zelda-1')[0] == 400)

    # -- playing one: whole, and in the parts a player asks for
    st, h, b = get('/api/voice/sound?id=zelda-1')
    check('its sound, whole', st == 200 and b == SOUND and h['accept-ranges'] == ['bytes'] and h['content-length'] == [str(len(SOUND))] and h['cache-control'] == ['no-store'], (st, len(b)))
    size = len(SOUND)
    for asked, a, z in (('bytes=0-', 0, size), ('bytes=100-199', 100, 200), ('bytes=179000-999999', 179000, size), ('bytes=-50', size - 50, size), ('bytes=-999999', 0, size), (f'bytes={size - 1}-', size - 1, size)):
        st, h, b = get('/api/voice/sound?id=zelda-1', Range=asked)
        check(f'{asked}: those bytes', st == 206 and b == SOUND[a:z] and h['content-range'] == [f'bytes {a}-{z - 1}/{size}'] and h['content-length'] == [str(z - a)], (st, len(b), h.get('content-range')))
    for asked in (f'bytes={size}-', 'bytes=200-100'):
        st, h, b = get('/api/voice/sound?id=zelda-1', Range=asked)
        check(f'{asked}: there are none', st == 416 and b == b'' and h['content-range'] == [f'bytes */{size}'], (st, len(b)))
    for asked in ('bytes=-', 'bytes=0-1,5-6', 'pages=1-2'):
        check(f'{asked}: not taken for a part, the whole', get('/api/voice/sound?id=zelda-1', Range=asked)[0] == 200)
    check('no sound for it, no such memory, none said: 404', all(get(f'/api/voice/sound{q}')[0] == 404 for q in ('?id=zelda-5', '?id=../voice.json', '')))
    st, h, b = get('/api/voice/about?id=zelda-1')
    about = json.loads(b)
    check('what there is to know of it', st == 200 and about['long'] == 3.5 and about['words'] == {'timed': False, 'text': 'What she says – yes.'} and about['key'], about)
    check('... of one without a sound: 404', get('/api/voice/about?id=zelda-5')[0] == 404)
    m = next(m for m in json.loads(get('/api/voice')[2])['memories'] if m['id'] == 'zelda-1')
    st, h, b = get('/api/voice/scene?id=zelda-1')
    check('the picture of what it is about', st == 200 and b == picture and h['content-type'] == ['image/jpeg'] and m['scene'].startswith('zelda-1.') and m['scene'].endswith('.jpg'), (st, h, m))
    check('... again, by a window that has it: not sent twice', get('/api/voice/scene?id=zelda-1', If_None_Match=h['etag'][0])[0] == 304)
    check('... of one without, no such memory, none said: 404', all(get(f'/api/voice/scene{q}')[0] == 404 for q in ('?id=zelda-5', '?id=../voice.json', '')))
    os.remove(voicefiles.scene('zelda-1'))
    check('... taken out of the folder by hand: 404', get('/api/voice/scene?id=zelda-1')[0] == 404)
    os.remove(voicefiles.sound('rauru-2')[0])
    check('its file taken out of the folder by hand: 404, not a broken answer', get('/api/voice/sound?id=rauru-2')[0] == 404)

    check('taking away without saying which: said', post('/api/voice/remove')[0] == 400 and post('/api/voice/remove', {'ids': [1]})[0] == 400)
    post('/api/voice/remove', {'ids': ['zelda-1']})
    check('one taken away', 'sound' not in next(m for m in json.loads(get('/api/voice')[2])['memories'] if m['id'] == 'zelda-1'))
    check('a route there is none of: 404', post('/api/voice/nonsense')[0] == 404 and get('/api/voice/nonsense')[0] == 404)

    # -- what the page needs to read a film: the library as a module, and a sound just cut out of one played
    st, h, b = get('/mediabunny.min.mjs')
    check('the library that opens films: a script', st == 200 and h['content-type'] == ['text/javascript; charset=utf-8'] and len(b) > 500000, (st, h.get('content-type'), len(b)))
    st, h, b = get('/')
    rules = dict((x.split(' ')[0], x.split(' ')[1:]) for x in h['content-security-policy'][0].split('; '))
    check('the page may play a sound made in it, and still load nothing from elsewhere', rules['media-src'] == ["'self'", 'blob:'] and rules['connect-src'] == ["'self'"] and 'blob:' not in rules['script-src'], rules)

    # -- Windows' dialogs (their answers made up)
    import gamesetup
    mine = os.path.join(tmp, 'mine')
    os.makedirs(mine)
    for name in ('Zelda 7.mp3', 'Kohga 8.mp3'):
        with open(os.path.join(mine, name), 'wb') as f:
            f.write(b'x')
    asked = []
    with patched(gamesetup, pick_folder=lambda title: asked.append(title) or mine, pick_files=lambda title, kinds: asked.append(kinds) or [os.path.join(mine, 'Zelda 7.mp3')]):
        st, got = post('/api/voice/import/pick', {'from': 'folder'})
        check('a folder chosen: looked through', st == 200 and {it['id'] for it in got['items']} == {'zelda-7', 'kohga-8'} and got['n'] > n, got)
        st, got = post('/api/voice/import/pick', {'from': 'files'})
        check('files chosen: looked through', st == 200 and [it['id'] for it in got['items']] == ['zelda-7'], got)
        kinds = asked[-1][0][1].split(';')
        check('... from a dialog that shows films, sounds, texts and zips', {'*.mp4', '*.mov', '*.mkv', '*.mp3', '*.m4a', '*.wav', '*.srt', '*.txt', '*.zip'} <= set(kinds) and ' ' not in asked[-1][0][1], kinds)
    with patched(gamesetup, pick_folder=lambda title: None, pick_files=lambda title, kinds: []):
        check('the dialog closed: nothing', post('/api/voice/import/pick', {'from': 'folder'})[1] == {'ok': True, 'none': True} and post('/api/voice/import/pick')[1] == {'ok': True, 'none': True})
    # One still open (behind the window, perhaps): no second one.
    up, answer = threading.Event(), threading.Event()
    with patched(gamesetup, pick_folder=lambda title: up.set() or answer.wait(5) and None, pick_files=lambda title, kinds: ['never']):
        first = []
        waits = threading.Thread(target=lambda: first.append(post('/api/voice/import/pick', {'from': 'folder'})))
        waits.start()
        up.wait(5)
        st, got = post('/api/voice/import/pick', {'from': 'files'})
        other = server.gamereport.game_saves()
        answer.set()
        waits.join(5)
        check('a dialog is open already: said, for another one of these and for the one of the saves', st == 400 and 'already open' in got['error'] and 'already open' in other['note'], (got, other))
        check('... the first one goes on', first and first[0][1] == {'ok': True, 'none': True}, first)
        check('... and then the next one opens', post('/api/voice/import/pick', {'from': 'folder'})[1] == {'ok': True, 'none': True})
    st, got = post('/api/voice/import/cancel')
    check('given up', st == 200 and voicefiles.CURRENT is None and not os.path.exists(os.path.join(appstate.VOICE_DIR, 'incoming')))
    check('the player\'s files are where they were', sorted(os.listdir(mine)) == ['Kohga 8.mp3', 'Zelda 7.mp3'])
    # The app closed in the middle of an import: what it had unpacked goes at the next start.
    left = os.path.join(appstate.VOICE_DIR, 'incoming')
    os.makedirs(left)
    with open(os.path.join(left, '1-1.wav'), 'wb') as f:
        f.write(b'x' * 100)
    with patched(server, init_data=lambda: None, warm_live=lambda: None):
        server.load_data()
    check('the app starts: what an import left behind is gone', not os.path.exists(left))

    # A live reading tells the voice memories where Link is only where a page has asked for it (livedata.live_sample).
    asked = []
    with patched(server.livedata, live_sample=lambda page=False: asked.append(page) or {'voice': None}):
        get('/api/live')
    check('/api/live: a reading for the page', asked == [True], asked)
    del asked[:]
    feed = server.livedata.LiveFeed()
    with patched(server.livedata, live_sample=lambda page=False: asked.append(page) or {'voice': None, 'pos': (0.0, 0.0, 0.0)}):
        feed.join()
        feed.wait(0, 5)
        feed.leave()
        while feed.running:
            time.sleep(0.01)
    check('... the stream\'s so too', asked and set(asked) == {True}, asked)

    # -- the sensor's chime, from the game (made up here)
    with patched(voicememories, chime=lambda k: b'RIFF' if k == 'low' else None):
        st, h, b = get('/api/voice/chime?k=low')
        check('a chime: a WAV', st == 200 and b == b'RIFF' and h['content-type'] == ['audio/wav'], (st, h))
        check('... of no such name: 404', get('/api/voice/chime?k=x')[0] == 404 and get('/api/voice/chime')[0] == 404)


with scratch() as tmp_:
    with patched(appstate, STATE=object(), CACHE=tmp_, VOICE_FILE=os.path.join(tmp_, 'voice.json'), VOICE_DIR=os.path.join(tmp_, 'voices')), \
            patched(voicememories, MEMORIES=voicememories.Memories()), patched(voicefiles, CURRENT=None), patched(voicefiles.voicecheck, _known=lambda: None):
        main(tmp_)
done()
