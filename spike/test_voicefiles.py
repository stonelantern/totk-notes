"""Checks the bringing in of the player's own voice memory files (app/voicefiles.py): which memory a file's name means (by
narrator and number, by title in every language of the game, in albums, folders and sets without names), two files for one
memory, the words beside a sound and those of many in one text, zips and folders, the copies kept and what is removed,
parts of a long recording, and that nothing outside the app's own copies is ever touched. No sound is needed for any of
it: the files are a few made-up bytes.

  test_voicefiles.py     runs every check; exit code 1 if one fails
"""
import contextlib
import io
import json
import os
import threading
import zipfile

from testkit import check, done, patched, scratch
import appstate
import voicefiles as vf
import voicememories as vm


@contextlib.contextmanager
def fresh():
    """An app data folder with nothing in it, and a folder of the player's beside it."""
    with scratch() as tmp:
        data, mine = os.path.join(tmp, 'data'), os.path.join(tmp, 'mine')
        os.makedirs(data)
        os.makedirs(mine)
        with patched(appstate, VOICE_FILE=os.path.join(data, 'voice.json'), VOICE_DIR=os.path.join(data, 'voices')), \
                patched(vm, MEMORIES=vm.Memories()), patched(vf, CURRENT=None):
            yield mine


def put(folder, name, body=b'sound'):
    path = os.path.join(folder, *name.split('/'))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(body if isinstance(body, bytes) else body.encode('utf-8'))
    return path


def look(files, folder=True):
    """The look through these files ({name: body}) of the player's, chosen as a folder or one by one: (the import, its answer)."""
    with contextlib.ExitStack() as s:
        mine = s.enter_context(fresh())
        paths = [put(mine, 'My files/' + n, b) for n, b in files.items()]
        imp = vf.start()
        imp.add_paths([os.path.join(mine, 'My files')] if folder else paths)
        return imp.look()


def ids(got):
    return {it['name'].rpartition('/')[2]: it['id'] for it in got['items']}


def check_names():
    mem = vm.Memories()
    with fresh():
        mem.load()
    match = vf.Matcher(mem)
    title = {i: ts[0] for i, ts in mem.titles.items()}
    # What a person would take each name for. (None: it does not say.)
    cases = {
        'Zelda 67.mp3': 'zelda-67', 'zelda_067.mp3': 'zelda-67', 'Zelda067.ogg': 'zelda-67', 'ZELDA-67 .mp3': 'zelda-67',
        'Zelda Memory 67.mp3': 'zelda-67', 'Zelda - Voice Memory #67.mp3': 'zelda-67', '067 - Zelda.mp3': 'zelda-67',
        '67 Zelda.mp3': 'zelda-67', 'Princess Zelda 7.mp3': 'zelda-7', 'z67.mp3': 'zelda-67', 'r5.mp3': 'rauru-5',
        'Rauru 35.mp3': 'rauru-35', 'King Rauru 12.mp3': 'rauru-12', 'Rauru Voice Memory 08.m4a': 'rauru-8',
        'Master Kohga 55.mp3': 'kohga-55', 'Kohga 9.wav': 'kohga-9', 'kohga9.wav': 'kohga-9',
        # The game's own name holds the narrator's: it says nothing of who tells it.
        'The Legend of Zelda Tears of the Kingdom - Rauru 3.mp3': 'rauru-3', 'Zelda TotK Kohga 4.mp3': 'kohga-4',
        'Zelda Notes - Voice Memories - Rauru 021.mp3': 'rauru-21', 'Legend of Zelda Voice Memory 12.mp3': None,
        # In the narrator's folder a number is enough; without one it is not.
        'Zelda/001.mp3': 'zelda-1', 'Rauru/Memory 5.mp3': 'rauru-5', 'Master Kohga/09.mp3': 'kohga-9', 'Voice/Kohga/disc 1/12.mp3': 'kohga-12',
        '001.mp3': None, 'Track 12.mp3': None,
        # More than the narrator has.
        'Rauru 36.mp3': None, 'Kohga 56.mp3': None, 'Zelda 151.mp3': None, 'Zelda 0.mp3': None,
        'holiday.mp3': None, 'Zelda.mp3': None,
        # The narrators in the game's other languages.
        'ゼルダ 12.mp3': 'zelda-12', 'ラウル12.mp3': 'rauru-12', 'コーガ様 3.mp3': 'kohga-3', '젤다 5.mp3': 'zelda-5', '塞尔达 8.mp3': 'zelda-8',
        'Зельда 9.mp3': 'zelda-9', 'Кога 2.mp3': 'kohga-2', 'Raul 4.mp3': 'rauru-4', 'Kogg 6.mp3': 'kohga-6',
        # The title, whatever stands round it.
        f'{title["zelda-14"]}.mp3': 'zelda-14', f'{title["zelda-14"].upper()}.mp3': 'zelda-14',
        f'{title["zelda-14"].replace(" ", "_")}.mp3': 'zelda-14', f'14 - {title["zelda-14"]}.mp3': 'zelda-14',
        f'Kohga - {title["kohga-20"]}.mp3': 'kohga-20', f'[{title["rauru-9"]}] (Voice Memory).mp3': 'rauru-9',
    }
    wrong = {n: got for n, want in cases.items() if (got := match.one(n)['id']) != want}
    check(f'{len(cases)} names as a person would read them', not wrong, wrong)
    unsure = [n for n, want in cases.items() if want and not match.one(n)['sure']]
    check('... and surely', not unsure, unsure)
    # A title in any language, alone, with the album's track number (which runs on over the narrators: not the memory's), and
    # with an accent written the other way (as a Mac writes file names).
    import unicodedata
    bad = []
    for i, ts in mem.titles.items():
        for s in set(ts):
            for name in (f'{s}.mp3', f'203 {unicodedata.normalize("NFD", s)}.mp3'):
                got = match.one(name)
                if got['id'] != i or not got['sure']:
                    bad.append((name, got['id'], i))
    check('every title in every language: its own memory', not bad, bad[:5])
    got = match.one(f'Zelda 12 and what comes after {title["zelda-14"]}.mp3')
    check('the title of one and the number of another, and more: to check', got['id'] == 'zelda-14' and not got['sure'] and 'Zelda 12' in got['note'], got)
    got = match.one('Zelda 1-10.mp3')
    check('ten in one file: said so, and not taken for the first', got['id'] is None and got['span'] == [1, 10] and got['who'] == 'Zelda', got)
    dates = [match.one(f'Zelda {d}.mp3')['span'] for d in ('2025-07-01', '01-07-2025', '2005-07-31', '1-7-25')]
    check('a date is no span', dates == [None] * 4, dates)
    check('names are compared without accents, signs and case, letters and digits apart', vf.words('Café_ZÉLDA067 (é)') == ['cafe', 'zelda', '067', 'e'], vf.words('Café_ZÉLDA067 (é)'))
    got = match.one('12.mp3')
    check('a number alone: whose is not said', got['id'] is None and '12' in got['note'], got)


def check_look():
    got = look({'Zelda/010.mp3': 'a', 'Zelda/9.mp3': 'b', 'Zelda/cover.jpg': 'c', 'Kohga 3.ogg': 'd', 'notes.pdf': 'e'})
    check('a folder: every sound in it, in the order a person counts, the rest left out',
          [it['id'] for it in got['items']] == ['kohga-3', 'zelda-9', 'zelda-10'] and got['other'] == 2, got)
    got = look({'Zelda 5.mp3': 'a', 'zz copy/Zelda 5.mp3': 'b', 'zz copy/Zelda 5.srt': '1\n00:00:01,000 --> 00:00:02,000\nHello\n'})
    first = [it for it in got['items'] if it['id'] == 'zelda-5']
    second = [it for it in got['items'] if it['id'] is None]
    check('two files for one memory: the one with its words has it, the other is to be checked',
          len(first) == len(second) == 1 and first[0]['text'] and 'same memory' in second[0]['note'], got['items'])
    # Sets whose names say nothing: only offered, and only when they are exactly one narrator's or all.
    for n, who, one, last in ((35, ['Rauru'], 'rauru-1', 'rauru-35'), (55, ['Kohga'], 'kohga-1', 'kohga-55'),
                              (150, ['Zelda'], 'zelda-1', 'zelda-150'), (240, ['Zelda', 'Rauru', 'Kohga'], 'zelda-1', 'kohga-55')):
        got = look({f'sound ({k}).mp3': 'x' for k in range(1, n + 1)})
        o = got['order']
        check(f'{n} files without names: nothing taken, the order offered', not any(it['id'] for it in got['items']) and o
              and o['who'] == who and o['ids'][0] == one and o['ids'][n - 1] == last and len(set(o['ids'].values())) == n, o and (o['who'], len(o['ids'])))
        names = {it['i']: it['name'] for it in got['items']}
        check('... in the order a person counts', names[1].endswith('(2).mp3') and names[9].endswith('(10).mp3'), names[9])
    check('34 files: not offered', look({f'{k}.mp3': 'x' for k in range(1, 35)})['order'] is None)
    got = look({**{f'sound {k}.mp3': 'x' for k in range(1, 36)}, 'Rauru 3.mp3': 'x'})
    check('35 and one that is Rauru\'s already: not offered', got['order'] is None)


def check_words():
    def says(text, ending):
        return vf.lines_of(text, ending)
    srt = '\ufeff1\r\n00:00:01,500 --> 00:00:03,250\r\n<i>First</i> line\r\nof two rows\r\n\r\n2\r\n00:01:02,000 --> 01:00:00,000\r\nSecond\r\n'
    check('.srt: seconds, rows joined, no marks', says(srt, '.srt') == {'timed': True, 'lines': [[1.5, 3.25, 'First line of two rows'], [62.0, 3600.0, 'Second']]}, says(srt, '.srt'))
    vtt = 'WEBVTT\n\nNOTE x\n\nintro\n00:01.500 --> 00:03.000 align:start\n<v Zelda>Hello there\n\n00:04.000 --> 00:05.000\n\n'
    check('.vtt: short clocks, a name before the time, an empty line left out', says(vtt, '.vtt') == {'timed': True, 'lines': [[1.5, 3.0, 'Hello there']]}, says(vtt, '.vtt'))
    lrc = '[ti:Title]\n[00:12.50]Second\n[00:01.00]First\n[00:20.00]\n'
    check('.lrc: in order, each until the next', says(lrc, '.lrc') == {'timed': True, 'lines': [[1.0, 12.5, 'First'], [12.5, 20.0, 'Second']]}, says(lrc, '.lrc'))
    check('.txt: as it is', says('One.\r\nTwo.  \r\n', '.txt') == {'timed': False, 'text': 'One.\nTwo.'})
    check('an .srt whose times cannot be read: its words all the same', says('1\nsoon --> later\nHello\n', '.srt') == {'timed': False, 'text': 'Hello'}, says('1\nsoon --> later\nHello\n', '.srt'))
    word = 'Zelda – é ゼ'
    check('text in UTF-8, with its mark, UTF-16', all(vf.decoded(b).strip('\ufeff') == word for b in (word.encode(), word.encode('utf-8-sig'), word.encode('utf-16'))))
    check('text in Windows\' Western letters', vf.decoded('café'.encode('cp1252')) == 'café')

    got = look({'Zelda 5.mp3': 'a', 'Zelda 5.en.srt': 'x', 'Kohga 2.mp3': 'b', 'Kohga 2.mp3.txt': 'c', 'Rauru 1.mp3': 'd', 'other.txt': 'e', 'Rauru 9.txt': 'What Rauru 9 says'})
    check('words beside their sound, by its name', {it['id']: it['text'] for it in got['items']} == {'zelda-5': True, 'kohga-2': True, 'rauru-1': False}, got['items'])
    check('a text named as a memory whose sound is not here: kept for it; one that says nothing: counted', got['words'] == ['rauru-9'] and got['texts_left'] == 1, (got['words'], got['texts_left']))

    mem = vm.Memories()
    with fresh():
        mem.load()
    match = vf.Matcher(mem)
    t14, t15 = mem.titles['zelda-14'][0], mem.titles['zelda-15'][0]
    page = f'Voice memories\n\n{t14}\nIt was raining.\nI went out.\n\nZelda 15: {t15}\nThe sun.\n\nRauru 3\nLong ago.\n'
    got = vf.chapters(page, 'all of them', match)
    check('a page of many: each memory\'s words under its line', got == {'zelda-14': 'It was raining.\nI went out.', 'zelda-15': 'The sun.', 'rauru-3': 'Long ago.'}, got)
    table = f'No\tTitle\tText\n14\t{t14}\tIt was raining.\n15\t{t15}\tThe sun.\n'
    got = vf.chapters(table, 'Zelda', match)
    check('a table\'s rows: the last cell', got == {'zelda-14': 'It was raining.', 'zelda-15': 'The sun.'}, got)
    got = vf.chapters(f'{t14}\nIn Zelda 15 I said that Rauru 3 was old.\n', '', match)
    check('a memory named within a sentence starts no other', list(got) == ['zelda-14'], got)


def check_zip():
    def zipped(files):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w') as z:
            for n, body in files.items():
                z.writestr(n, body)
        return b.getvalue()
    pack = zipped({'Voices/Zelda/001.mp3': b'one', 'Voices/Zelda/001.srt': b'words', '../../../evil Zelda 2.mp3': b'two', 'C:/Windows/Zelda 3.mp3': b'three',
                   '__MACOSX/Voices/Zelda/._001.mp3': b'junk', 'Voices/read me.exe': b'no'})
    with fresh() as mine:
        path = put(mine, 'voices.zip', pack)
        imp = vf.start()
        imp.add_paths([path])
        got = imp.look()
        inside = os.path.join(appstate.VOICE_DIR, 'incoming') + os.sep
        everywhere = [os.path.join(d, n) for d, _, ns in os.walk(os.path.dirname(os.path.dirname(appstate.VOICE_DIR))) for n in ns]
        check('a zip: its sounds, by the folders in it', ids(got) == {'001.mp3': 'zelda-1', 'evil Zelda 2.mp3': 'zelda-2', 'Zelda 3.mp3': 'zelda-3'}
              and next(it for it in got['items'] if it['id'] == 'zelda-1')['text'], got)
        check('... unpacked nowhere but among the app\'s own, whatever the names in it say',
              all(it['path'].startswith(inside) for it in imp.items) and all(p.startswith(inside) or p == path for p in everywhere), everywhere)
        vf.cancel()
        check('given up: what was unpacked is gone, the zip is not', not os.path.exists(inside) and os.path.exists(path))
    for name, body in (('broken.zip', pack[:60]), ('not one.zip', b'no zip at all')):
        with fresh() as mine:
            try:
                vf.start().add_paths([put(mine, name, body)])
                said = None
            except ValueError as e:
                said = str(e)
            check(f'{name}: said, by its name', said and name in said, said)
    # Its bytes damaged on the way: the list of its files is whole, one of them is not.
    long = bytes(range(251)) * 400
    for kind, name in ((zipfile.ZIP_DEFLATED, 'deflated'), (zipfile.ZIP_LZMA, 'lzma')):
        b = io.BytesIO()
        with zipfile.ZipFile(b, 'w', kind) as z:
            z.writestr('Zelda 1.wav', long)
        hurt = bytearray(b.getvalue())
        hurt[60:90] = b'\xff' * 30
        with fresh() as mine:
            try:
                vf.start().add_paths([put(mine, f'{name}.zip', bytes(hurt))])
                said = None
            except ValueError as e:
                said = str(e)
            check(f'a damaged one ({name}): said, by its name', said and f'{name}.zip' in said, said)
    got = look({'Zelda 1.mp3': 'a', 'downloads.zip': pack})
    check('a folder with a zip in it: the zip is left alone', ids(got) == {'Zelda 1.mp3': 'zelda-1'}, got)
    with fresh() as mine, patched(vf, MOST_BYTES=1000):
        try:
            vf.start().add_paths([put(mine, 'big.zip', zipped({f'Zelda {k}.wav': b'\0' * 400 for k in range(1, 5)}))])
            said = None
        except ValueError as e:
            said = str(e)
        check('a zip that unpacks to more than the limit: stopped', said is not None, said)
    for ending in ('mp3', 'txt'):
        with fresh() as mine, patched(vf, MOST_FILES=5):
            for k in range(1, 7):
                put(mine, f'all/Zelda {k}.{ending}')
            try:
                vf.start().add_paths([os.path.join(mine, 'all')])
                said = None
            except ValueError as e:
                said = str(e)
            check(f'a folder with too many .{ending}: stopped', said is not None and 'more than 5 ' in said, said)


def take(imp, *rows):
    names = {it['name'].rpartition('/')[2]: it['i'] for it in imp.items}
    return [{'i': names[n], 'id': i, **more} for n, i, more in rows]


def kept():
    with open(appstate.VOICE_FILE, encoding='utf-8') as f:
        return json.load(f)['sounds']


def refused(imp, rows):
    try:
        imp.keep(rows)
    except ValueError:
        return True
    return False


def body(name):
    with open(os.path.join(appstate.VOICE_DIR, name), 'rb') as f:
        return f.read()


def check_keep():
    with fresh() as mine:
        a, b = put(mine, 'Zelda 1.mp3', b'first'), put(mine, 'Zelda 2.MP3', b'second')
        srt = put(mine, 'Zelda 1.srt', '1\n00:00:01,000 --> 00:00:02,000\nHello\n')
        imp = vf.start()
        imp.add_paths([a, b, srt])
        imp.look()
        got = imp.keep(take(imp, ('Zelda 1.mp3', 'zelda-1', {'long': 12.3456, 'shape': '0123', 'talk': [[0.111, 2.5]]}), ('Zelda 2.MP3', 'zelda-9', {'long': float('nan'), 'shape': '<b>', 'talk': 'x'})))
        s = kept()
        check('kept: a copy named for its memory, with its words and the page\'s reading of it', got == {'ok': True, 'kept': 2, 'words': 1}
              and s['zelda-1'] == {'name': 'Zelda 1.mp3', 'long': 12.346, 'shape': '0123', 'talk': [[0.11, 2.5]], 'file': 'zelda-1.mp3', 'text': 'zelda-1.srt'}
              and body('zelda-1.mp3') == b'first', s.get('zelda-1'))
        check('... for the memory the player said, and no reading that is none', s['zelda-9'] == {'name': 'Zelda 2.MP3', 'file': 'zelda-9.mp3'} and body('zelda-9.mp3') == b'second', s.get('zelda-9'))
        check('a length out of all reason is none', vf.reading({'long': -3}) == vf.reading({'long': 1e9}) == vf.reading({}) == {})
        about = vf.about('zelda-1')
        check('what the page asks to play it', (about['from'], about['to'], about['long'], about['shape'], about['name']) == (0, None, 12.346, '0123', 'Zelda 1.mp3')
              and about['words'] == {'timed': True, 'lines': [[1.0, 2.0, 'Hello']]}, about)
        check('one without a sound: none', vf.about('zelda-3') is None and vf.sound('zelda-3') == (None, None) and vf.about('nonsense') is None)
        check('the player\'s own files are as they were', all(os.path.exists(p) for p in (a, b, srt)))

        # The same memory again: its new sound takes the place of the old one, whose copy goes; the words went with the old.
        stranger = put(appstate.VOICE_DIR, 'my own note.txt', b'mine')
        half = put(appstate.VOICE_DIR, 'zelda-44.mp3.part', b'left by a crash')
        key = about['key']
        imp = vf.start()
        imp.add_paths([put(mine, 'again/Zelda 1.ogg', b'better')])
        check('one that has a sound already is said to', imp.look()['items'][0]['again'] is True)
        imp.keep(take(imp, ('Zelda 1.ogg', 'zelda-1', {})))
        there = sorted(os.listdir(appstate.VOICE_DIR))
        check('a better file for it: the old copy and its words are gone, nothing else', there == ['my own note.txt', 'zelda-1.ogg', 'zelda-9.mp3'] and not os.path.exists(half) and os.path.exists(stranger), there)
        check('... and the page is told it is another', vf.about('zelda-1')['key'] != key)

        # Words that come after the sound.
        imp = vf.start()
        imp.add_paths([put(mine, 'later/Zelda 9.txt', 'What she says.')])
        check('a text alone, for a memory that has its sound', imp.look()['words'] == ['zelda-9'])
        got = imp.keep([])
        check('... is kept with it', got['words'] == 1 and vf.said('zelda-9') == {'timed': False, 'text': 'What she says.'}, got)

        # What cannot be: nothing is written for it.
        imp = vf.start()
        imp.add_paths([put(mine, 'x/Zelda 20.mp3', b'x')])
        imp.look()
        before = (kept(), sorted(os.listdir(appstate.VOICE_DIR)))
        for name, rows in {'a file there is none of': [{'i': 5, 'id': 'zelda-20'}], 'a number below': [{'i': -1, 'id': 'zelda-20'}], 'a memory there is none of': [{'i': 0, 'id': '../x'}],
                           'one memory twice': [{'i': 0, 'id': 'zelda-20'}, {'i': 0, 'id': 'zelda-20'}], 'a part that ends before it starts': [{'i': 0, 'id': 'zelda-20', 'from': 5, 'to': 4}],
                           'a part beyond the file': [{'i': 0, 'id': 'zelda-20', 'from': 0, 'to': 4, 'bytes': [0, 99]}]}.items():
            check(f'refused, and nothing changed: {name}', refused(imp, rows) and (kept(), sorted(n for n in os.listdir(appstate.VOICE_DIR) if n != 'incoming')) == before)
        old = imp
        vf.start()
        for n in (old.n, None, 'x'):
            try:
                vf.current(n)
                check('an import that is over is not gone on with', False, n)
            except ValueError:
                check('an import that is over is not gone on with', True)

        # Taking away: only that, and all.
        vf.remove(['zelda-1', 'nonsense'])
        check('one taken away: its copy too', 'zelda-1' not in kept() and not os.path.exists(os.path.join(appstate.VOICE_DIR, 'zelda-1.ogg')) and 'zelda-9' in kept())
        vf.remove('all')
        check('all taken away: only the app\'s own copies', kept() == {} and os.listdir(appstate.VOICE_DIR) == ['my own note.txt'], os.listdir(appstate.VOICE_DIR))

        # A voice.json that could not be read stands set aside: the copies it named are the player's, perhaps the only ones.
        for n in ('zelda-70.mp3', 'zelda-70.srt', 'recording.wav'):
            put(appstate.VOICE_DIR, n)
        with open(appstate.VOICE_FILE, 'w') as g:
            g.write('{"sounds": {"zelda-70"')
        with patched(vm, MEMORIES=vm.Memories()):
            imp = vf.start()
            imp.add_paths([put(mine, 'after/Zelda 71.mp3', b'new')])
            imp.look()
            imp.keep(take(imp, ('Zelda 71.mp3', 'zelda-71', {})))
            vf.remove(['zelda-71'])
            there = sorted(os.listdir(appstate.VOICE_DIR))
        check('the list of them was damaged: no copy is removed', there == ['my own note.txt', 'recording.wav', 'zelda-70.mp3', 'zelda-70.srt', 'zelda-71.mp3'], there)
        os.remove(appstate.VOICE_FILE + '.unread')
        vf.clear_unused()
        check('... with nothing set aside, what nothing names goes', os.listdir(appstate.VOICE_DIR) == ['my own note.txt'], os.listdir(appstate.VOICE_DIR))

        # voice.json is the player's to edit: a path in it leads nowhere outside.
        secret = put(mine, 'secret.mp3', b'secret')
        vm.MEMORIES.data['sounds']['zelda-2'] = {'file': os.path.relpath(secret, appstate.VOICE_DIR), 'text': '../voice.json'}
        check('a path written into the file: no sound', vf.sound('zelda-2') == (None, None) and vf.about('zelda-2') is None)
        vm.MEMORIES.data['sounds']['zelda-2'] = {'file': 'zelda-2.mp3', 'text': '../voice.json'}
        check('... nor words', vf.said('zelda-2') is None)


def check_undone():
    """An import that fails on its way, or is given up: what was there before is there still, and nothing else."""
    def there():
        return kept(), {i: s['file'] for i, s in vm.MEMORIES.data['sounds'].items()}, sorted(n for n in os.listdir(appstate.VOICE_DIR) if n != 'incoming')

    def failed(what):
        try:
            what()
        except (OSError, ValueError) as e:
            return str(e)

    class Full(OSError):
        pass

    def full(*a, **kw):
        raise Full(28, 'No space left on device')
    with fresh() as mine:
        imp = vf.start()
        imp.add_paths([put(mine, 'a/Zelda 1.mp3', b'first'), put(mine, 'a/Zelda 1.srt', '1\n00:00:01,000 --> 00:00:02,000\nHello\n'), put(mine, 'a/Zelda 2.mp3', b'second')])
        imp.look()
        imp.keep(take(imp, ('Zelda 1.mp3', 'zelda-1', {}), ('Zelda 2.mp3', 'zelda-2', {})))
        before = there()
        new = [put(mine, f'b/{n}', b'new') for n in ('Zelda 1.wav', 'Zelda 3.mp3', 'Zelda 4.mp3', 'Zelda 2.txt')]

        def again():
            imp = vf.start()
            imp.add_paths(new)
            imp.look()
            return imp, take(imp, ('Zelda 1.wav', 'zelda-1', {}), ('Zelda 3.mp3', 'zelda-3', {}), ('Zelda 4.mp3', 'zelda-4', {}))
        real, n = vf._copy, []

        def third(src, stem, part=None):
            n.append(stem)
            return full() if len(n) == 3 else real(src, stem, part)
        imp, rows = again()
        with patched(vf, _copy=third):
            said = failed(lambda: imp.keep(rows))
        check('a disk full at the third copy: said, and all as before', 'No space' in (said or '') and there() == before, (said, there()))
        for name, more in {'the words': {'_write': full}, 'the list of them': {}}.items():
            imp, rows = again()
            ver = vm.MEMORIES.ver
            with contextlib.ExitStack() as s:
                if more:
                    s.enter_context(patched(vf, **more))
                else:
                    s.enter_context(patched(vm.t, write_json=full))
                said = failed(lambda: imp.keep(rows))
            check(f'... full as {name} could not be written: so too, and the pages look again', 'No space' in (said or '') and there() == before and vm.MEMORIES.ver > ver, (said, there()))
        with patched(vm.t, write_json=full):
            said = [failed(lambda: vf.remove('all')), failed(lambda: vf.remove(['zelda-1']))]
        check('... and taking them away: none is gone', all('No space' in (x or '') for x in said) and there() == before, (said, there()))

        # Given up while it copies (the page's "back"), or another one begun.
        for name, stop in {'given up': vf.cancel, 'another begun': vf.start}.items():
            imp, rows = again()
            del n[:]

            def second(src, stem, part=None):
                n.append(stem)
                if len(n) == 2:
                    stop()
                return real(src, stem, part)
            with patched(vf, _copy=second):
                said = failed(lambda: imp.keep(rows))
            check(f'{name} while it copies: stopped, and all as before', 'is over' in (said or '') and len(n) == 2 and there() == before, (said, n, there()))
        imp, rows = again()
        check('nothing in the way: all of it', imp.keep(rows)['kept'] == 3 and set(kept()) == {f'zelda-{k}' for k in range(1, 5)} and vf.said('zelda-2') == {'timed': False, 'text': 'new'}, there())

        # Given up while it still goes through a folder of thousands, or their texts.
        seen, real_add = [], vf.Import.add

        def add(self, name, path):
            seen.append(name)
            if len(seen) == 3:
                vf.cancel()
            return real_add(self, name, path)
        for k in range(1, 9):
            put(mine, f'c/Zelda {k}.mp3')
            put(mine, f'd/note {k}.txt', 'Nothing of any memory.')
        with patched(vf.Import, add=add):
            said = failed(lambda: vf.start().add_paths([os.path.join(mine, 'c')]))
        check('given up while a folder is gone through: it stops there', 'is over' in (said or '') and len(seen) == 3, (said, seen))
        imp = vf.start()
        imp.add_paths([os.path.join(mine, 'd')])
        read, real_chapters = [], vf.chapters

        def chapters(text, name, match):
            read.append(name)
            if len(read) == 2:
                vf.cancel()
            return real_chapters(text, name, match)
        with patched(vf, chapters=chapters):
            said = failed(imp.look)
        check('... and while its texts are', 'is over' in (said or '') and len(read) == 2, (said, read))

        # Given up while it copies a long one, and the next import is there before that has ended: what the first clears up
        # behind it is not the next one's, whose copies nothing names yet.
        imp, rows = again()
        began, go, copied, on = (threading.Event() for _ in range(4))

        def slowly(src, stem, part=None):
            if threading.current_thread() is one:
                began.set()
                go.wait(5)
                return real(src, stem, part)
            name = real(src, stem, part)
            copied.set()
            on.wait(5)
            return name
        ended = {}
        one = threading.Thread(target=lambda: ended.update(one=failed(lambda: imp.keep(rows))))
        with patched(vf, _copy=slowly):
            one.start()
            began.wait(5)
            imp2 = vf.start()
            imp2.add_paths([put(mine, 'e/Zelda 8.mp3', b'eight')])
            imp2.look()
            rows2 = take(imp2, ('Zelda 8.mp3', 'zelda-8', {}))
            two = threading.Thread(target=lambda: ended.update(two=imp2.keep(rows2)))
            two.start()
            copied.wait(0.5)
            go.set()
            one.join(5)
            on.set()
            two.join(5)
        s = kept().get('zelda-8')
        check('... the next import begun before that has ended: its copy is there', 'is over' in (ended.get('one') or '') and ended.get('two', {}).get('kept') == 1
              and s and os.path.isfile(os.path.join(appstate.VOICE_DIR, s['file'])), (ended, s, sorted(os.listdir(appstate.VOICE_DIR))))

        # The app's file held by another program: the import is refused before anything is copied.
        with patched(vm.MEMORIES, unread=True), patched(vm.Memories, text=staticmethod(full)):
            imp = vf.start()
            imp.add_paths(new)
            names = sorted(os.listdir(appstate.VOICE_DIR))
            said = failed(lambda: imp.keep([]))
        check('the app\'s own list held by another program: refused before anything is copied', 'another program' in (said or '') and sorted(os.listdir(appstate.VOICE_DIR)) == names, said)


def check_parts():
    long = bytes(range(256)) * 4
    srt = ('1\n00:00:01,000 --> 00:00:04,000\nIn the first\n\n2\n00:00:09,000 --> 00:00:10,400\nJust over the cut\n\n'
           '3\n00:00:09,800 --> 00:00:12,000\nUp a little before it\n\n4\n00:00:12,000 --> 00:00:14,000\nIn the second\n\n'
           '5\n00:00:21,000 --> 00:00:22,000\nAfter the last part\n')
    with fresh() as mine:
        imp = vf.start()
        imp.add_paths([put(mine, 'Zelda 1-2.mp3', long), put(mine, 'Zelda 1-2.srt', srt), put(mine, 'Rauru 1-2.wav', long)])
        imp.look()
        imp.keep(take(imp, ('Zelda 1-2.mp3', 'zelda-1', {'from': 0.5, 'to': 10, 'bytes': [10, 500]}), ('Zelda 1-2.mp3', 'zelda-2', {'from': 10, 'to': 20, 'bytes': [500, 1024]}),
                        ('Rauru 1-2.wav', 'rauru-1', {'from': 0, 'to': 7.25}), ('Rauru 1-2.wav', 'rauru-2', {'from': 7.25, 'to': 15})))
        s = kept()
        check('parts of a long MP3: files of their own, those very bytes', body(s['zelda-1']['file']) == long[10:500] and body(s['zelda-2']['file']) == long[500:1024]
              and 'from' not in s['zelda-1'], s['zelda-1'])
        check('parts of another kind: one copy, and where in it each is', s['rauru-1']['file'] == s['rauru-2']['file'] and body(s['rauru-1']['file']) == long
              and (s['rauru-1']['from'], s['rauru-1']['to'], s['rauru-2']['from'], s['rauru-2']['to']) == (0, 7.25, 7.25, 15), (s['rauru-1'], s['rauru-2']))
        check('its words: each part its own, from its own start, one over the cut only in the part most of it is in',
              vf.said('zelda-1') == {'timed': True, 'lines': [[0.5, 3.5, 'In the first'], [8.5, 9.5, 'Just over the cut']]}
              and vf.said('zelda-2') == {'timed': True, 'lines': [[0.0, 2.0, 'Up a little before it'], [2.0, 4.0, 'In the second']]},
              (vf.said('zelda-1'), vf.said('zelda-2')))
        lrc = vf.lines_of('[00:01.00]One\n[00:12.00]Two, to the end\n', '.lrc')
        got = vf.part_lines(lrc, [(0, 10), (10, 20.5)])
        check('... a line without an end: to the end of the part it begins in', [vf.lines_of(s, '.vtt')['lines'] for s in got] == [[[1.0, 10.0, 'One']], [[2.0, 10.5, 'Two, to the end']]], got)
        check('... words without times: none', vf.part_lines({'timed': False, 'text': 'x'}, [(0, 10)]) == [''])
        got = vf.part_lines({'timed': True, 'lines': [[59.9996, 3661.5, 'x']]}, [(0, 4000)])
        check('... a clock never says 60 seconds', '00:01:00.000 --> 01:01:01.500' in got[0], got)
        vf.remove(['rauru-1'])
        check('one part taken away: the recording stays for the other', os.path.exists(os.path.join(appstate.VOICE_DIR, s['rauru-2']['file'])))
        vf.remove(['rauru-2'])
        check('... and goes with the last', not os.path.exists(os.path.join(appstate.VOICE_DIR, s['rauru-2']['file'])))


def check_upload():
    with fresh():
        imp = vf.start()
        src = io.BytesIO(b'0123456789')
        imp.add_upload('../../Zelda/../Zelda 8.mp3', src.read, 10)
        check('a dropped file: under a name of ours, known by its own', imp.items[0]['path'].startswith(imp.tmp) and imp.items[0]['name'] == 'Zelda/Zelda 8.mp3', imp.items[0])
        try:
            imp.add_upload('Zelda 9.mp3', io.BytesIO(b'123').read, 10)
            check('one that breaks off: said', False)
        except ValueError as e:
            check('one that breaks off: said', 'Zelda 9.mp3' in str(e), str(e))
        check('... and not taken for whole', len(imp.items) == 1)
        imp.add_upload('photo.jpg', io.BytesIO(b'123').read, 3)
        check('a dropped picture: counted and left out', len(imp.items) == 1 and imp.look()['other'] == 1)

    import gamesetup
    check('the file dialog\'s answer: one file', gamesetup.picked('D:\\a b\\Zelda 1.mp3\0') == ['D:\\a b\\Zelda 1.mp3'])
    check('... several: the folder, then their names', gamesetup.picked('D:\\a b\0Zelda 1.mp3\0Zelda 2.mp3\0') == ['D:\\a b\\Zelda 1.mp3', 'D:\\a b\\Zelda 2.mp3'])
    check('... none', gamesetup.picked('') == [])


for part in (check_names, check_look, check_words, check_zip, check_keep, check_undone, check_parts, check_upload):
    part()
done()
