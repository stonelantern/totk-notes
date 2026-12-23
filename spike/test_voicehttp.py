"""Checks the voice memories' routes of app/server.py on a real server on a free port: the list, the switch and the reset, a
sound in parts as the window's player asks for it (Range), an import from the dropped files to the copies, what is answered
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

    def logged(*a):
        """What the app's log has of a POST (print is what goes there: applog.py), and its answer."""
        with contextlib.redirect_stdout(io.StringIO()) as said:
            got = post(*a)
        return said.getvalue().strip(), got

    for method, path in (('GET', '/api/voice'), ('GET', '/api/voice/sound?id=zelda-1'), ('POST', '/api/voice/reset'), ('POST', '/api/voice/import/file?n=1&name=x.mp3')):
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
    st, h, b = get(f'/api/voice/import/sound?n={n}&i={items["zelda-1"]}&from=1000&to=3000')
    check('... only a part of it', st == 200 and b == SOUND[1000:3000], (st, len(b)))
    st, h, b = get(f'/api/voice/import/sound?n={n}&i={items["zelda-1"]}&from=1000&to=3000', Range='bytes=10-19')
    check('... and a part of that part', st == 206 and b == SOUND[1010:1020] and h['content-range'] == ['bytes 10-19/2000'], (st, h.get('content-range'), len(b)))
    for q in (f'n={n}&i=99', f'n={n}&i=-1', f'n={n + 1}&i=0', f'n={n}', 'n=x&i=0', f'n={n}&i=0&from=a&to=b'):
        check(f'a file there is none of ({q}): 404', get('/api/voice/import/sound?' + q)[0] == 404)
    said, (st, got) = logged('/api/voice/import/heard', {'files': 3, 'sure': 2, 'broken': 1, 'long': [
        {'secs': 5030, 'talk': 1921, 'silent': 240, 'parts': 240, 'twice': 1}, {'secs': 600, 'talk': 50, 'silent': 0, 'parts': 0, 'twice': 0}, {'secs': 5400, 'talk': 0, 'silent': 0, 'parts': 0, 'twice': 0}]})
    check('what the page made of an import: in the log', st == 200 and got == {'ok': True} and said == (
        'voice memories: an import, 3 sound files, 2 matched, 1 that do not play; a recording of 5030 s: 1921 stretches of speech, 240 silences, '
        'cut into 240, 1 left out as there twice; a recording of 600 s: 50 stretches of speech, 0 silences, not cut; '
        'a recording of 5400 s: no speech read in it, not cut'), (st, said))
    odd = [logged('/api/voice/import/heard', w) for w in ({'files': 'Zelda 1.mp3', 'sure': -1, 'broken': True, 'long': [{'secs': ['a'], 'parts': '\n2026'}, 'x', None]}, {'long': 'all'}, {})]
    check('... numbers alone are taken from it', [(o[1][0], o[0].count('\n')) for o in odd] == [(200, 0)] * 3 and all(o[0].startswith('voice memories: an import, 0 sound files, 0 matched, 0 that do not play') for o in odd)
          and not any(w in o[0] for o in odd for w in ('Zelda', '2026', 'a]', 'True')), odd)
    check('keeping nothing that was chosen: said', post('/api/voice/import/keep', {'n': n, 'take': 'all'})[0] == 400)
    said, (st, got) = logged('/api/voice/import/keep', {'n': n, 'take': [{'i': items['zelda-1'], 'id': '../../x'}]})
    check('keeping under a name that is no memory: refused, with why', st == 400 and got['ok'] is False and got['error'], (st, got))
    check('... in the log that it came to nothing, not what it says, which can name a file', said == 'voice memories: import/keep came to nothing (ValueError)', said)
    said, (st, got) = logged('/api/voice/import/keep', {'n': n, 'take': [{'i': items['zelda-1'], 'id': 'zelda-1', 'long': 3.5}, {'i': items['rauru-2'], 'id': 'rauru-2'}]})
    check('kept', st == 200 and got == {'ok': True, 'kept': 2, 'words': 1}, (st, got))
    check('... and in the log, how many', said == 'voice memories: 2 sounds added, 1 with words', said)
    ms = {m['id']: m for m in json.loads(get('/api/voice')[2])['memories']}
    check('the list says which have a sound, and words', ms['zelda-1'].get('sound') == 1 and ms['zelda-1'].get('words') == 1 and ms['rauru-2'].get('sound') == 1
          and 'words' not in ms['rauru-2'] and 'sound' not in ms['zelda-5'])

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
    os.remove(voicefiles.sound('rauru-2')[0])
    check('its file taken out of the folder by hand: 404, not a broken answer', get('/api/voice/sound?id=rauru-2')[0] == 404)

    check('taking away without saying which: said', post('/api/voice/remove')[0] == 400 and post('/api/voice/remove', {'ids': [1]})[0] == 400)
    post('/api/voice/remove', {'ids': ['zelda-1']})
    check('one taken away', 'sound' not in next(m for m in json.loads(get('/api/voice')[2])['memories'] if m['id'] == 'zelda-1'))
    check('a route there is none of: 404', post('/api/voice/nonsense')[0] == 404 and get('/api/voice/nonsense')[0] == 404)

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
        check('... from a dialog that shows sounds, texts and zips', {'*.mp3', '*.m4a', '*.wav', '*.srt', '*.txt', '*.zip'} <= set(kinds) and ' ' not in asked[-1][0][1], kinds)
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
            patched(voicememories, MEMORIES=voicememories.Memories()), patched(voicefiles, CURRENT=None):
        main(tmp_)
done()
