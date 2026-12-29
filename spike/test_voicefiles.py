"""Checks the bringing in of the player's own voice memory files (app/voicefiles.py): which memory a file's name means (by
narrator and number, by title in every language of the game, in albums, folders and sets without names), two files for one
memory, the words beside a sound and those of many in one text, zips and folders, the copies kept and what is removed,
the memories cut out of a film or a long recording, the titles in a film's pictures, the pictures of what the memories are about and
whether a film's page is a memory's own, which words are taken and whether they are right (the memories' own are made up here), a
memory's own place in a file that holds more than it, what the player puts right by hand later, several requests at once, and that
nothing outside the app's own copies is ever touched. No sound is needed for any of it: the files are a few made-up bytes (what is heard
in one: test_voicecheck.py).

  test_voicefiles.py     runs every check; exit code 1 if one fails
"""
import contextlib
import io
import json
import os
import threading
import time
import zipfile

import numpy as np

from testkit import check, done, patched, scratch
import appstate
import voicecheck
import voicefiles as vf
import voicematch
import voicememories as vm
import voiceread


@contextlib.contextmanager
def fresh():
    """An app data folder with nothing in it, and a folder of the player's beside it; of the game's own words nothing is at hand."""
    with scratch() as tmp:
        data, mine = os.path.join(tmp, 'data'), os.path.join(tmp, 'mine')
        os.makedirs(data)
        os.makedirs(mine)
        with patched(appstate, VOICE_FILE=os.path.join(data, 'voice.json'), VOICE_DIR=os.path.join(data, 'voices')), \
                patched(vm, MEMORIES=vm.Memories()), patched(vf, CURRENT=None), patched(voicecheck, _known=lambda: None):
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
        check('kept: a copy named for its memory, with its words and the page\'s reading of it', got == {'ok': True, 'kept': 2, 'words': 1, 'exact': 0, 'scenes': 0}
              and s['zelda-1'] == {'name': 'Zelda 1.mp3', 'long': 12.346, 'shape': '0123', 'talk': [[0.11, 2.5]], 'file': 'zelda-1.mp3', 'text': 'zelda-1.srt'}
              and body('zelda-1.mp3') == b'first', s.get('zelda-1'))
        check('... for the memory the player said, and no reading that is none', s['zelda-9'] == {'name': 'Zelda 2.MP3', 'file': 'zelda-9.mp3'} and body('zelda-9.mp3') == b'second', s.get('zelda-9'))
        check('a length out of all reason is none', vf.reading({'long': -3}) == vf.reading({'long': 1e9}) == vf.reading({}) == {})
        about = vf.about('zelda-1')
        check('what the page asks to play it', (about['long'], about['shape'], about['name'], about['exact']) == (12.346, '0123', 'Zelda 1.mp3', None)
              and about['words'] == {'timed': True, 'lines': [[1.0, 2.0, 'Hello']]}, about)
        check('one without a sound: none', vf.about('zelda-3') is None and vf.sound('zelda-3') == (None, None) and vf.about('nonsense') is None)
        check('the player\'s own files are as they were', all(os.path.exists(p) for p in (a, b, srt)))

        # The same memory again: its new sound takes the place of the old one, whose copy goes; the words went with the old.
        stranger = put(appstate.VOICE_DIR, 'my own note.txt', b'mine')
        half = put(appstate.VOICE_DIR, 'zelda-44.mp3.part', b'left by a crash')
        # (its ending is made of the letters a picture's sum is made of)
        for n in ('zelda-44.aac.part', 'zelda-44.2.aac.part', 'rauru-3.0a1b2c3d.jpg.part'):
            put(appstate.VOICE_DIR, n, b'so was this')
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
                           'a part that was not sent': [{'i': 0, 'id': 'zelda-20', 'from': 0, 'to': 4}]}.items():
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
        for n in ('zelda-70.mp3', 'zelda-70.srt', 'zelda-70.2.wav'):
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
        check('the list of them was damaged: no copy is removed', there == ['my own note.txt', 'zelda-70.2.wav', 'zelda-70.mp3', 'zelda-70.srt', 'zelda-71.mp3'], there)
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

        def third(src, stem):
            n.append(stem)
            return full() if len(n) == 3 else real(src, stem)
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

            def second(src, stem):
                n.append(stem)
                if len(n) == 2:
                    stop()
                return real(src, stem)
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

        def slowly(src, stem):
            if threading.current_thread() is one:
                began.set()
                go.wait(5)
                return real(src, stem)
            name = real(src, stem)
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


def says(what):
    """What it was refused with, or None where it was not."""
    try:
        what()
    except ValueError as e:
        return str(e)


def check_parts():
    """A film or a long recording, of which only the memories cut out of it come here."""
    srt = ('1\n00:00:01,000 --> 00:00:04,000\nIn the first\n\n2\n00:00:09,000 --> 00:00:10,400\nJust over the cut\n\n'
           '3\n00:00:09,800 --> 00:00:12,000\nUp a little before it\n\n4\n00:00:12,000 --> 00:00:14,000\nIn the second\n\n'
           '5\n00:00:21,000 --> 00:00:22,000\nAfter the last part\n')
    with fresh() as mine:
        imp = vf.start()
        imp.add_held('Videos/My film.mp4', 900 << 20, 0)
        imp.add_held('Videos/My film.mp4', 900 << 20, 1)
        imp.add_held('notes.docx', 5, 2)
        imp.add_paths([put(mine, 'My film.srt', 'x'), put(mine, 'Rauru 1-2.wav', b'long')])
        imp.texts['videos/my film.srt'] = put(mine, 'other/My film.srt', srt)
        got = imp.look()
        wav, film = got['items']
        check('a film that stays where it is: in the list, by its name and its number on the page; told twice, once', len(got['items']) == 2 and film['name'] == 'Videos/My film.mp4' and film['held'] == 0
              and film['film'] and film['text'] and imp.path(film['i']) is None and got['other'] == 1, got['items'])
        check('... and a sound beside it is no film', wav['film'] is False and wav['held'] is None and wav['span'] == [1, 2], wav)
        sent = {'zelda-1': b'one' * 9, 'zelda-2': b'two', 'rauru-1': b'three'}
        for id_, b in sent.items():
            imp.add_part(id_, '.m4a', io.BytesIO(b).read, len(b))
        check('a part of no memory, or of a kind that is none: refused', [says(lambda: imp.add_part(i, e, io.BytesIO(b'x').read, 1)) is not None for i, e in
                                                                          (('../x', '.m4a'), ('zelda-3', '.exe'), ('zelda-3', '/../x.mp3'))] == [True] * 3 and set(imp.parts) == set(sent))
        rows = [{'i': film['i'], 'id': 'zelda-1', 'from': 0.5, 'to': 10}, {'i': film['i'], 'id': 'zelda-2', 'from': 10, 'to': 20}, {'i': wav['i'], 'id': 'rauru-1', 'from': 0, 'to': 7.25}]
        check('one whose sound was not sent: refused, and nothing is kept', 'did not come along' in (says(lambda: imp.keep([*rows, {'i': wav['i'], 'id': 'rauru-2', 'from': 7, 'to': 9}])) or '')
              and 'did not come along' in (says(lambda: imp.keep([{'i': film['i'], 'id': 'zelda-3'}])) or '') and not os.path.exists(appstate.VOICE_FILE))
        got = imp.keep(rows)
        s = kept()
        check('the parts sent: a file each, those very bytes', got['kept'] == 3 and {i: body(s[i]['file']) for i in s} == sent and s['zelda-1']['name'] == 'My film.mp4', (got, s))
        check('its words: each part its own, from its own start, one over the cut only in the part most of it is in',
              vf.said('zelda-1') == {'timed': True, 'lines': [[0.5, 3.5, 'In the first'], [8.5, 9.5, 'Just over the cut']]}
              and vf.said('zelda-2') == {'timed': True, 'lines': [[0.0, 2.0, 'Up a little before it'], [2.0, 4.0, 'In the second']]},
              (vf.said('zelda-1'), vf.said('zelda-2')))
        there = sorted(os.listdir(appstate.VOICE_DIR))
        check('asked to keep them again, as the answer was lost: the same answer, and nothing done twice', imp.keep(rows) == got and sorted(os.listdir(appstate.VOICE_DIR)) == there and 'incoming' not in there, there)
        lrc = vf.lines_of('[00:01.00]One\n[00:12.00]Two, to the end\n', '.lrc')
        got = vf.part_lines(lrc, [(0, 10), (10, 20.5)])
        check('... a line without an end: to the end of the part it begins in', [vf.lines_of(s, '.vtt')['lines'] for s in got] == [[[1.0, 10.0, 'One']], [[2.0, 10.5, 'Two, to the end']]], got)
        check('... words without times: none', vf.part_lines({'timed': False, 'text': 'x'}, [(0, 10)]) == [''])
        got = vf.part_lines({'timed': True, 'lines': [[59.9996, 3661.5, 'x']]}, [(0, 4000)])
        check('... a clock never says 60 seconds', '00:01:00.000 --> 01:01:01.500' in got[0], got)


def check_scenes():
    """The pictures of what the memories are about, which the page cuts out of a film."""
    def jpeg(s):
        return b'\xff\xd8\xff\xe0' + s

    def there():
        return sorted(n for n in os.listdir(appstate.VOICE_DIR) if n != 'incoming')

    def bring(mine, *names, scenes=()):
        """An import of these sounds, with these pictures ({memory: bytes})."""
        imp = vf.start()
        imp.add_paths([put(mine, f'{n}.mp3', n.encode()) for n in names])
        imp.look()
        for id_, b in dict(scenes).items():
            imp.add_scene(id_, io.BytesIO(b).read, len(b))
        return imp, [{'i': it['i'], 'id': it['id']} for it in imp.items]
    one, two = jpeg(b'the gate'), jpeg(b'the gate, by night' * 9)
    with fresh() as mine:
        imp, rows = bring(mine, 'Zelda 1', 'Zelda 2')
        big = vf.MOST_SCENE + 1
        no = [says(lambda: imp.add_scene(i, io.BytesIO(b).read, n)) for i, b, n in
              (('zelda-999', one, len(one)), ('../x', one, len(one)), ('zelda-1', b'', 0), ('zelda-1', jpeg(b' ' * big), big), ('zelda-1', b'\x89PNG....', 8), ('zelda-1', b'<svg onload="x()">', 18), ('zelda-1', one, len(one) + 1))]
        check('a picture of no memory, none, one far too large, one that is no JPEG, or not whole: refused', None not in no and imp.scenes == {}, no)
        for id_, b in {'zelda-1': one, 'zelda-3': two}.items():
            imp.add_scene(id_, io.BytesIO(b).read, len(b))
        got, s = imp.keep(rows), kept()
        name = s['zelda-1'].get('scene')
        check('kept beside its sound, those very bytes; one of a memory whose sound was not taken: not', got['scenes'] == 1 and body(name) == one and there() == sorted(['zelda-1.mp3', 'zelda-2.mp3', name]) and 'scene' not in s['zelda-2'], (got, s, there()))
        marks = {m['id']: m.get('scene') for m in vm.MEMORIES.public()['memories']}
        check('... and the pages are told of it by its name', marks['zelda-1'] == name and [i for i, n in marks.items() if n] == ['zelda-1'], name)
        check('... the file itself, for the server', vf.scene('zelda-1') == os.path.join(appstate.VOICE_DIR, name) and [vf.scene(i) for i in ('zelda-2', 'zelda-3', 'nonsense')] == [None] * 3)
        check('... and the report counts them', ', 1 with a picture;' in vm.MEMORIES.report()[0], vm.MEMORIES.report())

        imp, rows = bring(mine, 'Zelda 1')
        got = imp.keep(rows)
        check('its sound again, without a picture: the one there was stays', got['scenes'] == 0 and kept()['zelda-1']['scene'] == name and body(name) == one, got)
        vf.mend('zelda-1', {'from': 0.5, 'to': 2.0, 'long': 1.5, 'text': 'x'})
        check('... and put right by hand', kept()['zelda-1']['scene'] == name and body(name) == one)
        imp, rows = bring(mine, 'Zelda 1', scenes={'zelda-1': one})
        imp.keep(rows)
        check('the same picture again: the same file', kept()['zelda-1']['scene'] == name and [n for n in there() if n.endswith('.jpg')] == [name], there())
        # A window keeps a picture it has loaded for good: another picture is another name.
        imp, rows = bring(mine, 'Zelda 1', scenes={'zelda-1': two})
        imp.keep(rows)
        new = kept()['zelda-1']['scene']
        check('another picture: under another name, and the old one goes', new != name and body(new) == two and [n for n in there() if n.endswith('.jpg')] == [new], (name, there()))

        # Something else holds the picture's file for a moment (a virus scanner): the sounds are added, and the picture there was stays.
        def held(src, id_):
            if id_ != 'zelda-3':
                raise PermissionError(13, 'Access is denied', src)
            return written(src, id_)
        written = vf._scene
        imp, rows = bring(mine, 'Zelda 1', 'Zelda 2', 'Zelda 3', scenes={'zelda-1': one, 'zelda-2': one, 'zelda-3': one})
        with patched(vf, _scene=held), contextlib.redirect_stdout(io.StringIO()) as log:
            got = imp.keep(rows)
        s = kept()
        check('a picture that cannot be written: its sound is added all the same, and what picture it had stays', got['ok'] and got['kept'] == 3 and got['scenes'] == 1 and s['zelda-1']['scene'] == new and body(new) == two
              and 'scene' not in s['zelda-2'] and body(s['zelda-3']['scene']) == one, (got, s))
        check('... which the log has, without its name', log.getvalue().splitlines() == ['voice memories: a picture was not kept (PermissionError 13)'] * 2, log.getvalue())
        vf.remove(['zelda-3'])

        def full(*a, **kw):
            raise ValueError('the disk is full')
        imp, rows = bring(mine, 'Zelda 1', 'Zelda 2', scenes={'zelda-1': one, 'zelda-2': one})
        with patched(vm.Memories, keep=full):
            no = says(lambda: imp.keep(rows))
        check('one that fails on its way: the picture there was, and none of the new', 'full' in (no or '') and kept()['zelda-1']['scene'] == vm.MEMORIES.data['sounds']['zelda-1']['scene'] == new
              and [n for n in there() if n.endswith('.jpg')] == [new], (no, there()))
        vm.MEMORIES.data['sounds']['zelda-2']['scene'] = '../voice.json'
        check('a name that is not one of ours, in a voice.json changed by hand: no file', vf.scene('zelda-2') is None)
        vm.MEMORIES.data['sounds']['zelda-2']['scene'] = 'zelda-1.mp3'
        check('... nor a sound', vf.scene('zelda-2') is None)
        del vm.MEMORIES.data['sounds']['zelda-2']['scene']
        vf.remove(['zelda-1'])
        check('its sound removed: the picture too', there() == [kept()['zelda-2']['file']] and vf.scene('zelda-1') is None, there())


def check_seen_line():
    said = vf.seen_line({'memories': 240, 'films': 1, 'looks': 252, 'pages': 238, 'laid': 238, 'cut': 236, 'sent': 235, 'error': 'TypeError', 'why': "Cannot read properties of undefined (reading 'x')"})
    check('the log\'s line for the pictures', said == 'voice memories: pictures for 240 memories out of 1 films: 252 looks, a page for 238, 238 of them as the official app has it, 236 cut out, 235 taken; '
          "the first error: TypeError (Cannot read properties of undefined (reading 'x'))", said)
    odd = [vf.seen_line(x) for x in ({}, {'memories': 'C:/x', 'looks': True, 'error': ''}, {'error': 'Error', 'why': 'C:/Users/me/My film.mp4'}, {'error': 'My film.mp4', 'why': 'x'}, {'error': 'Error\nvoice', 'why': 5}, {'error': 'Error', 'why': 'x' * 101})]
    none = 'voice memories: pictures for 0 memories out of 0 films: 0 looks, a page for 0, 0 of them as the official app has it, 0 cut out, 0 taken'
    check('... only numbers and plain words are taken from what it is told', odd == [none, none, none + '; the first error: Error', none, none, none + '; the first error: Error'], odd)


def check_page():
    """Whether the page that stands in a film's picture is this memory's own."""
    L, at = voiceread.Line, {'left': 30.0, 'pitch': 36.0, 'first': 300.0, 'cross': [30.0, 14.0, 0.9], 'over': []}
    title = {}

    def shown(text, over=''):
        """voiceread.page's answer for a page with this text and this title over it."""
        def rows(s, y):
            return [L(x, 30, y + 36 * k, 300, y + 20 + 36 * k) for k, x in enumerate(s.split('\n') if s else [])]
        return at, rows(text, 300), rows(over, 200)
    with fresh(), ours():
        mem = vm.MEMORIES.load()
        title.update({i: ts[0] for i, ts in mem.titles.items()})

        def page(what, id_='zelda-1', tags=('en-US',), hand=None):
            imp = vf.start()
            if hand is not None:
                imp.correct(id_, hand)
            with patched(voiceread, languages=lambda: list(tags), page=lambda gray, tag: what):
                return imp.page(id_, np.zeros((9, 9), np.uint8))['page']
        own, others = 'It was raining,\nand I was\nat home.', 'The sun was out...\nand so was I.'
        words = RIGHT['zelda-1']
        check('its own words: the page, and whether its title is seen', page(shown(own), hand=words) == {**at, 'titled': False} and page(shown(own, title['zelda-1']), hand=words) == {**at, 'titled': True})
        check('... read with a letter wrong in every line, and one line not of it', page(shown('It was rainlng,\nand I wos\nat bome.\n00:12'), hand=words) is not None)
        check('another\'s words; its own words under another\'s title: not its page', page(shown(others), hand=words) is None and page(shown(own, title['zelda-2']), hand=words) is None)
        check('two pages at once, as where a film blends one into the next: most of it another\'s: not', page(shown('at home.\nThe sun was out...\nand so was I.'), hand=words) is None)
        check('no words of it are known: by its title alone', page(shown(own, title['zelda-1'])) == {**at, 'titled': True} and page(shown(own)) is None)
        check('no page in the picture, no such memory, or no text recognition in this Windows: none', page(None, hand=words) is page(shown(own), 'zelda-999') is page(shown(own, title['zelda-1']), tags=()) is None)


def check_at_once():
    """The page sends several at once: each request is in a thread of its own."""
    def slow(name):
        """A counter during whose reading another thread comes to run, as it may at any moment."""
        def get(self):
            v = self.__dict__.get(name)
            time.sleep(0)
            return v
        return property(get, lambda self, v: self.__dict__.update({name: v}))
    with fresh():
        imp = type('Import', (vf.Import,), {k: slow(k) for k in ('files', 'bytes', 'known')})(1)
        names = []

        def work():
            for j in range(40):
                names.append(imp._new_temp('.mp3'))
                imp._room(1)
                imp._item(f'{j}.mp3', 'x', j)
        with patched(vf, CURRENT=imp):
            ts = [threading.Thread(target=work) for _ in range(8)]
            for t in ts:
                t.start()
            for t in ts:
                t.join(20)
        check('eight sent at once: each under a name of its own, all counted, what comes again once', len(set(names)) == 320 and imp.bytes == 320 and sorted(it['size'] for it in imp.items) == list(range(40)),
              (len(set(names)), imp.bytes, len(imp.items)))
    with fresh() as mine:
        imp = vf.start()
        imp.add_paths([put(mine, 'Zelda 1.mp3', b'one')])
        imp.look()
        copies, real, got = [], vf._copy, []

        def slowly(src, stem):
            copies.append(stem)
            threading.Event().wait(0.05)
            return real(src, stem)
        with patched(vf, _copy=slowly):
            ts = [threading.Thread(target=lambda: got.append(imp.keep([{'i': 0, 'id': 'zelda-1'}]))) for _ in range(3)]
            for t in ts:
                t.start()
            for t in ts:
                t.join(5)
        check('asked to keep the same import three times at once: done once', copies == ['zelda-1'] and len(got) == 3 and got[0] == got[1] == got[2], (copies, got))


# ---- the words: whether they are right, and which are taken (the memories' own made up here)

RIGHT = {'zelda-1': 'It was raining, and I was at home.', 'zelda-2': 'The sun was out... and so was I.', 'zelda-3': 'We are at the gate. Is it you?', 'rauru-1': 'Long ago, this was all water.'}
LATIN = 'Todas las casas del valle estaban vacías cuando llegamos, y nadie supo decirnos la razón.'


def ours(asked=None):
    """The memories' texts are RIGHT. asked: gets each text it was asked for."""
    def exact(id_, text):
        if asked is not None:
            asked.append((id_, text))
        return RIGHT.get(id_) == voicematch.plain(text)
    return patched(voicematch, coded=lambda id_: id_ in RIGHT, exact=exact)


def timed(text):
    return f'1\n00:00:01,000 --> 00:00:02,000\n{text}\n'


def check_checked():
    with fresh() as mine, ours():
        files = {'Zelda 1.srt': timed(RIGHT['zelda-1']), 'Zelda 2.txt': RIGHT['zelda-2'].replace('sun', 'son'), 'Zelda 3.txt': RIGHT['zelda-3'].replace(' ', '\n', 3), 'Zelda 4.txt': 'There is no code of this one, and so it is not known.'}
        imp = vf.start()
        imp.add_paths([put(mine, f'{k}.mp3') for k in ('Zelda 1', 'Zelda 2', 'Zelda 3', 'Zelda 4', 'Zelda 5')] + [put(mine, n, b) for n, b in files.items()] + [put(mine, 'Rauru 1.txt', RIGHT['rauru-1'])])
        imp.look()
        got = imp.check([(it['i'], it['id'], None) for it in imp.items])
        check('texts beside their sounds, and one by itself: right to the letter, not, or not to be told', {i: w['exact'] for i, w in got.items()} == {'zelda-1': True, 'zelda-2': False, 'zelda-3': True, 'zelda-4': None, 'rauru-1': True}
              and got['zelda-3']['text'] == RIGHT['zelda-3'], got)
        # Put right by hand: not yet, then so.
        a, b = imp.correct('zelda-2', 'The sun was out, and so was I.'), imp.correct('zelda-2', RIGHT['zelda-2'].replace('...', '…').replace(' ', '  '))
        check('a text put right by hand: not yet; then it is', a['exact'] is False and b == {'text': RIGHT['zelda-2'], 'exact': True}, (a, b))
        check('... of no memory: refused', says(lambda: imp.correct('zelda-999', 'x')) is not None)
        res = imp.keep([{'i': it['i'], 'id': it['id']} for it in imp.items])
        s = kept()
        check('kept so: the right ones, how many they are, and what is known of each', res == {'ok': True, 'kept': 5, 'words': 4, 'exact': 3, 'scenes': 0} and [s[f'zelda-{k}'].get('exact') for k in range(1, 6)] == [True, True, True, None, None]
              and vf.said('zelda-2') == {'timed': False, 'text': RIGHT['zelda-2']} and vf.said('zelda-1')['timed'] and 'text' not in s['zelda-5'], (res, s))
        check('... and the pages are told', [vf.about(f'zelda-{k}')['exact'] for k in (1, 4, 5)] == [True, None, None]
              and [m.get('exact') for m in vm.MEMORIES.public()['memories'] if m['id'] in ('zelda-1', 'zelda-4')] == [1, None])

    # In another language nothing tells whether a text is right: not said to be wrong, and not tried where they are many.
    for n, tried in ((4, True), (30, False)):
        asked = []
        with fresh() as mine, ours(asked), patched(voicematch, coded=lambda id_: True):
            imp = vf.start()
            imp.add_paths([put(mine, f'es/Zelda {k}{e}', LATIN if e == '.txt' else 'x') for k in range(1, n + 1) for e in ('.mp3', '.txt')])
            imp.look()
            got = imp.check([(it['i'], it['id'], None) for it in imp.items])
            check(f'{n} texts in Spanish: as they are', len(got) == n and all(w['exact'] is None for w in got.values()) and bool(asked) == tried, (got.get('zelda-1'), len(asked)))
    dutch = 'Het dorp was leeg toen we eindelijk aankwamen, en niemand kon ons vertellen waarom iedereen de huizen had verlaten.'
    check('whether texts are in English', [vf.english(x) for x in ([RIGHT['zelda-1']], RIGHT.values(), [dutch], [LATIN], ['Il pleuvait, et je suis resté à la maison.'], ['雨が降っていた。'], [], [''])] == [True, True, False, False, False, False, False, False])


def check_beside():
    """The words' file beside a film or a long recording, of which only the memories cut out of it come here."""
    near = RIGHT['zelda-2'].replace('sun', 'son')
    first, rest = RIGHT['zelda-1'].split(', ')
    srt = f'1\n00:00:01,000 --> 00:00:03,000\n{first},\n\n2\n00:00:03,000 --> 00:00:05,000\n{rest}\n\n3\n00:00:11,000 --> 00:00:14,000\n{near}\n'

    def film(mine, texts, name='all', parts=((0.5, 6.0), (10.0, 15.0)), asks=True):
        """A film with these texts beside it, its parts Zelda 1, 2 ...: asked about where they were heard, kept where they were cut, a
        little beside that. What was said of each, and what was kept."""
        imp = vf.start()
        imp.add_held(f'{name}.mp4', 1 << 30, 0)
        imp.add_paths([put(mine, n, b) for n, b in texts.items()])
        got = imp.look()
        ids = [f'zelda-{k + 1}' for k in range(len(parts))]
        said = imp.check([(0, i, p) for i, p in zip(ids, parts)]) if asks else None
        for i in ids:
            imp.add_part(i, '.m4a', io.BytesIO(b'x').read, 1)
        imp.keep([{'i': 0, 'id': i, 'from': a - 0.04, 'to': b + 0.03} for i, (a, b) in zip(ids, parts)])
        return got, said, kept()
    asked = []
    with fresh() as mine, ours(asked):
        _, said, s = film(mine, {'all.srt': srt})
        check('a film with the lines of all: which of its memories have their own words', [said[i]['exact'] for i in ('zelda-1', 'zelda-2')] == [True, False], said)
        check('... that is kept with them, though their times are others now, and was asked once', [s[i].get('exact') for i in ('zelda-1', 'zelda-2')] == [True, False] and len(asked) == 2
              and vf.said('zelda-1')['lines'] == [[0.54, 2.54, f'{first},'], [2.54, 4.54, rest]], (s, asked, vf.said('zelda-1')))
        # The next has a mistake where the app has the right words: these stay.
        wrong = srt.replace('raining', 'reigning')
        _, said, s = film(mine, {'all.srt': wrong})
        check('... a faulty text for one whose words are right: those stay, as was said', said['zelda-1'] == {'text': RIGHT['zelda-1'], 'exact': True} and s['zelda-1'].get('exact') is True
              and vf.spoken(vf.said('zelda-1')) == RIGHT['zelda-1'], (said, s['zelda-1']))
    with fresh() as mine, ours():
        _, _, s = film(mine, {'all.srt': srt}, asks=False)
        check('texts nobody has asked about: looked at when they are kept', [s[i].get('exact') for i in ('zelda-1', 'zelda-2')] == [True, False], s)
    # Without times: of one memory all of it is its own; of several only what stands under their titles.
    for name, texts in (('Zelda 1', {'Zelda 1.txt': RIGHT['zelda-1']}), ('mine', {'mine.txt': RIGHT['zelda-1']})):
        with fresh() as mine, ours():
            got, said, s = film(mine, texts, name, ((0.5, 6.0),))
            check(f'“{name}.mp4” with a text without times, one memory in it: its words', got['items'][0]['text'] and said == {'zelda-1': {'text': RIGHT['zelda-1'], 'exact': True}} and s['zelda-1'].get('exact') is True, (got['items'], said, s))
    with fresh() as mine, ours():
        got, said, s = film(mine, {'all.txt': f"Zelda 1\n{RIGHT['zelda-1']}\n\nZelda 2\n{RIGHT['zelda-2']}\n"})
        check('a text called as the film, with the words of many under their titles: each has its own', got['words'] == ['zelda-1', 'zelda-2'] and not got['items'][0]['text'] and got['texts_left'] == 0
              and [said[i]['exact'] for i in ('zelda-1', 'zelda-2')] == [True, True] and [s[i].get('exact') for i in ('zelda-1', 'zelda-2')] == [True, True], (got, said, s))
    with fresh() as mine, ours():
        got, said, s = film(mine, {'all.txt': f"{RIGHT['zelda-1']}\n{RIGHT['zelda-2']}"})
        check('... that names none: it does not say whose words are whose', said == {} and not any('text' in x for x in s.values()), (said, s))
    with fresh() as mine, ours():
        imp = vf.start()
        imp.add_paths([put(mine, 'notes.txt', f"Zelda 1\n{RIGHT['zelda-1']}\n"), put(mine, 'Zelda 3.txt', f"Zelda 2\n{RIGHT['zelda-2']}\n\nRauru 1\n{RIGHT['rauru-1']}\n")])
        got = imp.look()
        check('a text with the words of one under its title, and one called as a memory that has those of two others: by their titles', got['words'] == ['rauru-1', 'zelda-1', 'zelda-2'] and got['texts_left'] == 0
              and {i: w['exact'] for i, w in imp.check([]).items()} == {'rauru-1': True, 'zelda-1': True, 'zelda-2': True}, (got['words'], imp.check([])))
    # A text of one memory that was copied with its title over it.
    with fresh() as mine, ours():
        title = vm.MEMORIES.load().titles['zelda-1'][0]
        firsts = {'a': title, 'b': f'Zelda 001 - {title}', 'c': 'Zelda 1\n', 'd': title.upper() + '\n', 'e': 'Zelda 2', 'f': 'A word before it', 'g': f'Of {title} I say'}
        got = {}
        for k, first in firsts.items():
            imp = vf.start()
            imp.add_paths([put(mine, f'{k}/Zelda 1.mp3', k.encode()), put(mine, f'{k}/Zelda 1.txt', f"\n{first}\n{RIGHT['zelda-1']}\n")])
            imp.look()
            got[k] = imp.check([(0, 'zelda-1', None)])['zelda-1']
        check('a text with its own title over it: its words are what stands under that; any other line is one of its words', {k: w['exact'] for k, w in got.items()} == {**dict.fromkeys('abcd', True), **dict.fromkeys('efg', False)}
              and got['a']['text'] == RIGHT['zelda-1'] and got['f']['text'].startswith('A word before it It was'), got)
    with fresh() as mine, ours():
        imp = vf.start()
        imp.add_paths([put(mine, 'Zelda 1.mp3'), put(mine, 'Zelda 1.txt', near)])
        imp.look()
        a = imp.correct('zelda-1', '  ')
        imp.keep([{'i': 0, 'id': 'zelda-1'}])
        check('words the player has taken out: none', a == {'text': '', 'exact': False, 'doubts': []} and 'text' not in kept()['zelda-1'], (a, kept()))


def check_best():
    """Which words are taken where there are several."""
    right, near = RIGHT['zelda-1'], RIGHT['zelda-1'].replace('home', 'hone')
    with fresh() as mine, ours():
        def best(texts=(), hand=None, read=None, coded=True, id_='zelda-1', told=True):
            imp = vf.start()
            if hand:
                imp.correct(id_, hand)
            if read:
                w = imp.reads[id_] = voiceread.Words(id_, 'en-US', 'en' if coded else 'es')
                w.text, w.exact = read, coded and read == RIGHT[id_]
            for ending, text in texts:
                said = vf.said_in(ending, text)
                imp.right[id_, said] = voicematch.exact(id_, said) if told else None
            return imp.best(id_, texts)
        srt, txt, bad = ('.srt', timed(right)), ('.txt', right), ('.srt', timed(near))
        check('two that are right: the one with times', best([txt, srt]) == (*srt, True))
        check('right without times before wrong with them', best([bad, txt]) == (*txt, True))
        check('what the pictures say, where it is right, before a wrong text', best([bad], read=right) == ('.txt', right, True))
        check('what the player wrote before all that is not right', best([bad], hand='It was raining.', read=near) == ('.txt', 'It was raining.', False))
        check('of two that are not right: the pictures', best([bad], read=near) == ('.txt', near, False))
        check('in another language: the text that came before what was read', best([('.txt', LATIN)], read='Todas las casas', coded=False, told=False) == ('.txt', LATIN, None)
              and best(read='Todas las casas', coded=False) == ('.txt', 'Todas las casas', None))
        check('nothing: none', best() is None)

        # Right already, from an import before: these are the memory's words, whatever recording of it comes next, but in English.
        imp = vf.start()
        imp.add_paths([put(mine, 'a/Zelda 1.mp3', b'old'), put(mine, 'a/Zelda 1.srt', timed(right))])
        imp.look()
        imp.check([(0, 'zelda-1', None)])
        imp.keep([{'i': 0, 'id': 'zelda-1'}])
        s = kept()['zelda-1']
        check('words right to the letter: kept as that', s['exact'] is True and s['file'] == 'zelda-1.mp3', s)
        check('another recording of it, of which nothing says it is in English: they are not taken for its words', vf.start().best('zelda-1') is None)

        def again(name, *more, found=None, **files):
            imp = vf.start()
            imp.add_paths([put(mine, f'{name}/Zelda 1.ogg', name.encode()), *(put(mine, f'{name}/Zelda 1.{e}', b) for e, b in files.items())])
            imp.look()
            with patched(voicecheck, find=lambda levels: [[{'id': 'zelda-1', 'sure': found}]] if found is not None else [[]]):
                imp.match({0: b''})
            for what in more:
                what(imp)
            got = imp.check([(0, 'zelda-1', None)]).get('zelda-1')
            imp.keep([{'i': 0, 'id': 'zelda-1'}])
            return got, kept()['zelda-1'], imp
        got, s, _ = again('b', found=True)
        check('a new sound known by its sound, without words: those that were right stay', got == {'text': right, 'exact': True} and s['exact'] is True and vf.said('zelda-1')['timed'] and body(s['file']) == b'b', (got, s))
        got, s, _ = again('c', found=True, txt=near)
        check('... with words that are not: so too', got == {'text': right, 'exact': True} and s['exact'] is True and vf.said('zelda-1')['timed'], (got, s))
        got, s, _ = again('c2', txt=near)
        check('... with such words beside a sound nothing is known of: they say themselves that it is in English', got == {'text': right, 'exact': True} and s['exact'] is True, (got, s))
        wrong = np.zeros((9, 9), np.uint8)
        got, s, imp = again('d', lambda imp: got_.append(imp.picture('zelda-1', wrong)))
        check('... a film of it: known, and nothing is read', got_ == [{'text': right, 'exact': True, 'coded': True, 'more': False, 'box': None}] and imp.reads == {} and s['exact'] is True, (got_, s))
        got, s, _ = again('e0', found=True, txt=LATIN)
        check('... one known by its sound, with a text in another language beside it: that is what the player wants to read', got == {'text': LATIN, 'exact': None} and vf.said('zelda-1')['text'] == LATIN, (got, s))
        again('e1', srt=timed(right))
        got, s, _ = again('e', txt=LATIN)
        check('... but a new one in another language brings its own', got['exact'] is None and 'exact' not in s and vf.said('zelda-1') == {'timed': False, 'text': LATIN}, (got, s))
        got, s, _ = again('f', found=True)
        check('... whose words, in another language, go with it', got is None and 'text' not in s, (got, s))
        # Nearly right (one letter; the last word of a film's never shown), then the same recording without its words.
        got, s, _ = again('f2', txt=near)
        check('nearly right: said not to be', got == {'text': near, 'exact': False, 'doubts': []} and s['exact'] is False, (got, s))
        got, s, _ = again('f3', found=True)
        check('... a new sound that brings no words does not take them away', got == {'text': near, 'exact': False, 'doubts': []} and s['exact'] is False and vf.said('zelda-1')['text'] == near and body(s['file']) == b'f3', (got, s))
        got, s, _ = again('f4', found=True, txt=near.replace('raining', 'rainy'))
        check('... one that brings its own: those', s['exact'] is False and vf.said('zelda-1')['text'] == near.replace('raining', 'rainy'), (got, s))
        got, s, _ = again('f5')
        check('... nor are they taken for the words of one that may be in any language', got is None and 'text' not in s, (got, s))
        with patched(voicematch, coded=lambda id_: False):
            again('f6', txt=near)
        got, s, _ = again('f7', found=True)
        check('... so too those of which it was never told', got == {'text': near, 'exact': None} and 'exact' not in s and vf.said('zelda-1')['text'] == near, (got, s))
        # A text that is not beside the sound: with a new sound for the memory, and alone.
        for name, files, want in (('g', {'sounds/Zelda 1.wav': b'g', 'texts/Zelda 1.txt': right}, (b'g', right, True)), ('h', {'texts/Zelda 1.txt': LATIN}, (b'g', LATIN, None))):
            imp = vf.start()
            imp.add_paths([os.path.dirname(put(mine, f'{name}/{n}', b)) for n, b in files.items()])
            items = imp.look()['items']
            imp.check([(it['i'], 'zelda-1', None) for it in items])
            imp.keep([{'i': it['i'], 'id': 'zelda-1'} for it in items])
            s = kept()['zelda-1']
            check('a text that came by itself, ' + ('with a new sound: both are the memory\'s' if items else 'alone: to the sound there is, and it is not said to be right'),
                  (body(s['file']), vf.said('zelda-1').get('text'), s.get('exact')) == want, (s, vf.said('zelda-1')))


got_ = []


# ---- what is wrong with a sound, and putting it right

def check_listen():
    with fresh():
        imp = vf.start()
        imp.add_held('all.mp4', 1, 0)
        imp.add_held('one.mp4', 2, 1)
        asked, says_ = [], ([['gap', 1.0, 2.0]], [0.5, 3.0])
        with patched(voicecheck, find=lambda files: [[] for _ in files], compare=lambda id_, levels, apart=0.0: asked.append((id_, levels, apart)) or says_):
            imp.match({0: bytes(range(200)), 1: b'other'})
            got = imp.listen([(0, 'zelda-1', (1.0, 2.0)), (1, 'zelda-2', None)])
            check('what is wrong with a sound: asked of its own stretch of the file, 50 levels a second, or of all of it', asked == [('zelda-1', bytes(range(50, 100)), 0.0), ('zelda-2', b'other', 0.0)] and got == [says_, says_], (asked, got))
            check('... of a file whose sound never came, or of no memory: refused', says(lambda: vf.start().listen([(0, 'zelda-1', None)])) is not None and says(lambda: imp.listen([(0, 'zelda-999', None)])) is not None)


def check_place():
    """The memory's own place in a file that holds a few seconds more on both sides."""
    srt = '1\n00:00:12,000 --> 00:00:14,000\nIt was raining,\n\n2\n00:00:14,000 --> 00:00:14,500\nand I was at home.\n'

    def cut(mine, lead, name='all', srt=srt, **more):
        imp = vf.start()
        imp.add_held(f'{name}.mp4', 1 << 30, 0)
        if srt:
            imp.add_paths([put(mine, f'{name}.srt', srt)])
        imp.look()
        with patched(voicecheck, find=lambda files: [[{'id': 'zelda-1', 'sure': True}]]):
            imp.match({0: b''})
        imp.add_part('zelda-1', '.m4a', io.BytesIO(name.encode()).read, len(name))
        imp.keep([{'i': 0, 'id': 'zelda-1', 'from': 10.0, 'to': 15.0, 'lead': lead, 'long': 5.0, **more}])
        return kept()['zelda-1'], vf.about('zelda-1')
    lines = [[2.0, 4.0, 'It was raining,'], [4.0, 4.5, 'and I was at home.']]
    with fresh() as mine, ours():
        s, about = cut(mine, 4.0, wrong=[['end', 4.96, 1.23]])
        check('cut out wider than it is: where in its file it begins and ends', (s['from'], s['to'], about['from'], about['to'], about['long']) == (4.0, 9.0, 4.0, 9.0, 5.0), s)
        check('... its lines with the file\'s times there, and with its own for the page', vf.said('zelda-1')['lines'] == [[a + 4, b + 4, w] for a, b, w in lines] and about['words'] == {'timed': True, 'lines': lines} and about['exact'] is True, (vf.said('zelda-1'), about))
        check('... and what is wrong with it', s['wrong'] == [['end', 5.0, 1.2]] == about['wrong'] and about['fine'] is False, s)
        s, about = cut(mine, 0.5, 'b', srt=None)
        check('the same out of another recording, without words: those from before, at the same moments of it', (s['from'], s['to']) == (0.5, 5.5) and about['words']['lines'] == lines and about['exact'] is True and about['wrong'] is None, (s, about))
        s, about = cut(mine, 0, 'c', srt=None, wrong=[])
        check('... cut out just as it is; looked at, and nothing is wrong', (s['from'], s['to']) == (0.0, 5.0) and about['words']['lines'] == lines and about['wrong'] == [], (s, about))
        # Words that come later, without a sound, for one that begins four seconds into its file; the last line of a .lrc has no end.
        cut(mine, 4.0, 'd', srt=None)
        for name, text, want in ('Zelda 1.srt', '1\n00:00:01,000 --> 00:00:03,000\nIt was raining,\n\n2\n00:00:03,000 --> 00:00:04,000\nand I was at home.\n', [1.0, 3.0, 3.0, 4.0]), ('Zelda 1.lrc', '[00:01.00]It was raining,\n[00:03.00]and I was at home.\n', [1.0, 3.0, 3.0, 5.0]):
            imp = vf.start()
            imp.add_paths([put(mine, f'later/{name}', text)])
            imp.look()
            imp.keep([])
            about, inside = vf.about('zelda-1'), vf.said('zelda-1')['lines']
            check(f'words that come later, without a sound: at their moments of the memory, wherever it begins in its file ({name})',
                  [x for a, b, _ in about['words']['lines'] for x in (a, b)] == want and [x for a, b, _ in inside for x in (a, b)] == [x + 4 for x in want], (about['words'], inside))
    with fresh() as mine:
        for name, bad in {'no such kind': [['loud', 1, 1]], 'no list': 'start', 'half of one': [['start', 1]]}.items():
            check(f'what is said to be wrong is of the kinds there are ({name})', 'wrong' not in vf.reading({'wrong': bad}))
        imp = vf.start()
        imp.add_paths([put(mine, 'Zelda 1.mp3')])
        imp.look()
        imp.keep(take(imp, ('Zelda 1.mp3', 'zelda-1', {'long': 9.0})))
        check('a sound of its own: from its beginning, to wherever its file ends', (vf.about('zelda-1')['from'], vf.about('zelda-1')['to']) == (0.0, None) and 'from' not in kept()['zelda-1'])


def check_mend():
    with fresh() as mine, ours():
        imp = vf.start()
        imp.add_paths([put(mine, 'Zelda 1.mp3', b'one'), put(mine, 'Zelda 1.srt', '1\n00:00:05,000 --> 00:00:07,000\nIt was reigning,\n\n2\n00:00:07,000 --> 00:00:08,000\nand I was at home.\n')])
        imp.look()
        imp.keep(take(imp, ('Zelda 1.mp3', 'zelda-1', {'long': 20.0, 'wrong': [['more', 1, 2]]})))
        first = kept()['zelda-1']

        def mend(**row):
            return vf.mend('zelda-1', {'from': 4.5, 'to': 9.0, 'long': 4.5, **row}), kept()['zelda-1'], vf.about('zelda-1')
        _, s, about = mend()
        check('its start and its end moved: that, and its words stay at their moments of the file', (s['from'], s['to'], s['long'], s['text'], s['file']) == (4.5, 9.0, 4.5, first['text'], 'zelda-1.mp3') and 'wrong' not in s
              and [x[:2] for x in about['words']['lines']] == [[0.5, 2.5], [2.5, 3.5]], (s, about['words']))
        got, s, about = mend(lines=[[5.25, 7, 'It was  raining,'], [7, 8.5, 'and I was at home.']], wrong=[['gap', 1, 1]])
        check('its lines written and timed by hand: kept with the file\'s times, and right to the letter now', got == {'text': RIGHT['zelda-1'], 'exact': True} and s['exact'] is True and s['wrong'] == [['gap', 1.0, 1.0]]
              and vf.said('zelda-1')['lines'] == [[5.25, 7.0, 'It was raining,'], [7.0, 8.5, 'and I was at home.']] and about['words']['lines'][0][:2] == [0.75, 2.5], (got, s, vf.said('zelda-1')))
        there = [n for n in os.listdir(appstate.VOICE_DIR) if n != 'incoming']
        check('... the text it had goes, its sound stays', sorted(there) == sorted([s['file'], s['text']]) and body(s['file']) == b'one', there)
        got, s, about = mend(text='It was raining, and I was at hone.', fine=True)
        check('a text without times: so too; and the player said it is fine', got['exact'] is False and s['exact'] is False and about['words'] == {'timed': False, 'text': 'It was raining, and I was at hone.'} and s['fine'] is about['fine'] is True, (got, s))
        marks = {m['id']: (m.get('fine'), m.get('unlike'), m.get('wrong')) for m in vm.MEMORIES.public()['memories'] if m['id'] == 'zelda-1'}
        check('... then the pages mark nothing', marks == {'zelda-1': (1, None, None)}, marks)
        got, s, _ = mend(text=LATIN, wrong=[['end', 3, 2], ['end', 4, 1]])
        marks = next(m for m in vm.MEMORIES.public()['memories'] if m['id'] == 'zelda-1')
        check('... changed again: it is looked at anew; in another language nothing tells whether it is right', got == {'text': LATIN, 'exact': None} and 'exact' not in s and 'fine' not in s and set(marks['wrong']) == {'end'} and 'unlike' not in marks, (got, s, marks))
        mend(text='That is not what she said at all.')
        check('... words known not to be its own: the pages are told', next(m for m in vm.MEMORIES.public()['memories'] if m['id'] == 'zelda-1').get('unlike') == 1)
        _, s, about = mend(text=' ')
        check('its words taken out: none', 'text' not in s and 'exact' not in s and about['words'] is None and [n for n in os.listdir(appstate.VOICE_DIR) if n != 'incoming'] == ['zelda-1.mp3'], s)

        # What could not be compared this time keeps what was said of it, at the same places of the sound.
        mend(**{'from': 4.5}, wrong=[['start', 0, 2], ['gap', 1, 1], ['end', 3, 2]], fine=True)
        _, s, about = mend(**{'from': 5.0}, unheard=True)
        check('it could not be compared: still marked as it was, and where that is now', s['wrong'] == about['wrong'] == [['start', 0.0, 2.0], ['gap', 0.5, 1.0], ['end', 2.5, 2.0]] and about['fine'] is True, s)
        _, s, about = mend(wrong=[])
        check('... compared again: what is said now', about['wrong'] == [] and about['fine'] is False, s)
        _, s, about = mend(unheard=True)
        check('... one of which nothing was wrong: so still', about['wrong'] == [], s)
        # Whether words are right takes long to work out on purpose: Link's way past the memories must not wait for it.
        free = []

        def right(id_, text, real=vf.right):
            def ask():
                if mem.lock.acquire(blocking=False):
                    mem.lock.release()
                    free.append(not vf._KEEPING.locked())
            other = threading.Thread(target=ask)
            other.start()
            other.join()
            return real(id_, text)
        mem = vm.MEMORIES
        with patched(vf, right=right):
            mend(text=RIGHT['zelda-1'])
        check('whether the words are right is worked out while nothing else waits', free == [True], free)

        before, there = kept(), sorted(os.listdir(appstate.VOICE_DIR))
        for name, row in {'it ends before it begins': {'from': 9, 'to': 9}, 'before the file': {'from': -1}, 'no number': {'from': 'x'}, 'none': {'from': float('nan')}, 'no lines': {'lines': []}, 'lines that are none': {'lines': [[1, 2]]}}.items():
            check(f'refused, and nothing changed: {name}', says(lambda: mend(**row)) is not None and (kept(), sorted(os.listdir(appstate.VOICE_DIR))) == (before, there))
        check('... a memory without a sound', says(lambda: vf.mend('zelda-2', {'from': 0, 'to': 1})) is not None)

        def full():
            raise OSError('the disk is full')
        with patched(vm.MEMORIES, keep=full):
            try:
                mend(text='New words.')
                check('it cannot be written: said', False)
            except OSError:
                check('it cannot be written: as it was before, and nothing is left behind', (kept(), sorted(os.listdir(appstate.VOICE_DIR))) == (before, there) and vm.MEMORIES.data['sounds'] == before, (kept(), os.listdir(appstate.VOICE_DIR)))


def check_heard():
    """What the page is told while a memory is put right (the sound itself: made up)."""
    with fresh():
        levels, asked = bytes(200), []

        def compare(id_, some, apart=0.0):
            asked.append((len(some), apart))
            return ([['other', 0.0, 4.0]], None) if id_ == 'zelda-2' else ([['start', 0.0, 1.0]], [1.5, 3.0])
        def holds(*rows):
            return patched(voicecheck, compare=compare, find=lambda files: [[{'id': i, 'from': a, 'to': b, 'sure': sure} for i, a, b, sure in rows] for _ in files])
        with holds(('zelda-1', 1.5, 3.0, True), ('rauru-1', 3.1, 4.0, True)):
            got = vf.heard('zelda-1', levels, (1.0, 3.0))
            check('what is wrong with the stretch, and where the memory is in all that was sent, others\' sound beside it', got == {'wrong': [['start', 0.0, 1.0]], 'place': [1.5, 3.0], 'other': None} and asked == [(200, voicecheck.APART), (100, 0.0)], (got, asked))
        with holds(('kohga-1', 0.0, 1.6, True), ('rauru-1', 1.5, 3.0, True), ('kohga-2', 3.1, 4.0, True)):
            check('it is another memory: which, by what most of the stretch is', vf.heard('zelda-2', levels, (1.0, 3.0)) == {'wrong': [['other', 0.0, 2.0]], 'place': None, 'other': 'rauru-1'}, vf.heard('zelda-2', levels, (1.0, 3.0)))
            check('... also where, compared with it alone, a piece of this one seems to be in it', vf.heard('zelda-1', levels, (1.0, 3.0)) == {'wrong': [['other', 0.0, 2.0]], 'place': None, 'other': 'rauru-1'})
        with holds(('rauru-1', 1.0, 2.5, True), ('zelda-1', 2.6, 4.0, False)):
            check('... and this one is beside it: where', vf.heard('zelda-1', levels, (1.0, 2.5)) == {'wrong': [['other', 0.0, 1.5]], 'place': [1.5, 3.0], 'other': 'rauru-1'}, vf.heard('zelda-1', levels, (1.0, 2.5)))
        with holds(('rauru-1', 1.0, 3.0, False)):
            check('... like none of them surely: it cannot be told what is wrong with it', vf.heard('zelda-2', levels, (1.0, 3.0)) == {'wrong': None, 'place': None, 'other': None})
            check('... but of one that is there in part it can', vf.heard('zelda-1', levels, (1.0, 3.0)) == {'wrong': [['start', 0.0, 1.0]], 'place': [1.5, 3.0], 'other': None})
        with holds(('rauru-1', 3.1, 4.0, True), ('kohga-1', 0.0, 0.9, True)):
            check('... a memory that is surely there, but beside the stretch: that is not what is in it', vf.heard('zelda-2', levels, (1.0, 3.0)) == {'wrong': None, 'place': None, 'other': None}, vf.heard('zelda-2', levels, (1.0, 3.0)))
        with patched(voicecheck, compare=lambda *a: ([], [1.5, 3.0]), find=lambda files: 1 / 0):
            check('nothing is wrong with it: it is not compared with the others', vf.heard('zelda-1', levels, (1.0, 3.0)) == {'wrong': [], 'place': [1.5, 3.0], 'other': None})
        check('... of no memory: refused', says(lambda: vf.heard('x', levels, (0, 1))) is not None)
    words_ = frozenset('the sun was out and so i it raining at home we are gate is you one of'.split())
    with fresh(), ours():
        for known in None, words_:
            with patched(voicecheck, _known=lambda: known):
                got = [vf.right('zelda-1', s) for s in (RIGHT['zelda-1'], RIGHT['zelda-1'].replace('home', 'hone'), LATIN)]
                check(f'whether words are right: they are, they are not, or it cannot be told ({"by the game" if known else "without the game"}\'s words)', got == [True, False, None], got)


def check_pictures():
    """A film's pictures: the title in one, what they are read with, and what is said of the words."""
    with fresh():
        mem = vm.MEMORIES.load()
        titles, L = vf.Titles.of(mem), voiceread.Line
        check('made once', vf.Titles.of(mem) is titles)

        def shown(*rows, x=100):
            return [L(s, x + dx, y, x + 300, y + 20) for s, dx, y in rows]
        en, langs = {i: ts[0] for i, ts in mem.titles.items()}, [x[:2] for x in mem.languages]
        same = lambda i, lang: len({j for j, ts in mem.titles.items() if vf.tight(ts[langs.index(lang)]) == vf.tight(mem.titles[i][langs.index(lang)])}) > 1      # noqa: E731
        # (the narrator's name at the right, at the height of the title's lines; under the text a list with the title of another)
        around = shown(('9:41', 300, 0), ('Voice Memories', 0, 30), ('Zelda', 500, 210)) + shown(('What is said while this is shown', 0, 400), ('goes on in another line', 0, 430), (en['zelda-1'], 20, 520))
        # (six titles of Kohga's differ in a number alone, which cannot be read surely: they say nothing)
        parts = {i for i, s in en.items() if s.startswith('Master Kohga\'s Education')}
        wrong = {i: got for i, s in en.items() if (got := titles.seen(around + shown((s, 0, 200)), 'en')) != (None if i in parts else (i, 'en'))}
        check('every title in a picture: its memory; six that are all but the same: none', len(parts) == 6 and wrong == {}, list(wrong.items())[:4])
        bad = []
        for i, s in ((i, s) for i, s in en.items() if i not in parts):
            ws = s.split(' ')
            for k in range(1, len(ws)):
                if (got := titles.seen(around + shown((' '.join(ws[:k]), 0, 200), (' '.join(ws[k:]), 2, 226)), 'en')) != (i, 'en'):
                    bad.append((s, k, got))
        check('... broken over two lines anywhere', bad == [], bad[:4])
        long = [(i, s) for i, s in en.items() if len(s) >= 12 and i not in parts]
        bad = [(s, got) for i, s in long if (got := titles.seen(around + shown((s[:4] + ('x' if s[4] != 'x' else 'y') + s[5:], 0, 200)), 'en')) != (i, 'en')]
        check(f'... with a letter read wrong ({len(long)} long ones)', bad == [], bad[:4])
        none = []
        for i, ts in mem.titles.items():
            for lang, s in zip(langs, ts):
                got = titles.seen(shown((s, 0, 200)), lang)
                if got is None:
                    none.append((i, lang, s))
                elif got != (i, lang):
                    bad.append((i, lang, s, got))
        check('... and in every language: never another\'s, nor said to be in another', bad == [], bad[:4])
        odd = [x for x in none if x[0] not in parts and not same(x[0], x[1])]
        check(f'... and hardly ever none ({len(odd)} of {len(langs) * 240}, but for Kohga\'s six and what two memories share)', len(odd) <= 12, odd)
        ja = mem.titles['zelda-14'][langs.index('ja')]
        check('one in Japanese, with the spaces Windows puts between its letters', titles.seen(shown((' '.join(ja), 0, 200)), 'ja') == ('zelda-14', 'ja'), ja)
        check('no title in it: none', titles.seen(around, 'en') is None and titles.seen([], 'en') is None and titles.seen(shown(('Kohga', 0, 200)), 'en') is None)
        a, b = en['zelda-103'].rsplit(' ', 2)[0], ' '.join(en['zelda-103'].split(' ')[-2:])
        got = [titles.seen(shown(*rows), 'en') for rows in (((a, 0, 100), (b, 0, 126)), ((a, 0, 100), (b, 180, 126)), ((a, 0, 100), (b, 0, 180)), ((b, 0, 126),))]
        check('its two lines beside each other, far apart, or the second alone: no title', got == [('zelda-103', 'en'), None, None, None], (a, b, got))
        check('one that stands under the text, in the app\'s list: not this one\'s', titles.seen(around, 'en') is None, titles.seen(around, 'en'))

        # What Windows can read here decides what a text is read with.
        tried = []

        def lines(gray, tag, k=1.0):
            tried.append(tag)
            return shown((mem.titles['rauru-3'][langs.index('es')], 0, 200)) if tag == 'es-ES' and gray is not None else []
        for have, want in {('en-US', 'es-ES'): (True, True), ('es-ES',): (True, True), ('ja', 'zh-Hans-CN'): (True, False), (): (False, False)}.items():
            with patched(voiceread, languages=lambda: list(have)):
                imp = vf.start()
                look = imp.look()
                check(f'whether this Windows ({", ".join(have) or "nothing"}) reads pictures, and Latin letters: said with the list', (look['reads'], look['latin']) == want, (look['reads'], look['latin']))
                if not want[1]:
                    check('... nothing to read a memory\'s words with: said', 'cannot read' in (says(lambda: imp.picture('zelda-1', None)) or ''))
        with patched(voiceread, languages=lambda: ['es-ES', 'en-US'], lines=lines):
            imp = vf.start()
            got = imp.title('pic'), tried[:]
            del tried[:]
            check('a title in Spanish: tried in English first, then in what else there is', got == ({'id': 'rauru-3', 'lang': 'es'}, ['en-US', 'es-ES']), got)
            check('... the next picture with what read the last', imp.title('pic') == {'id': 'rauru-3', 'lang': 'es'} and tried == ['es-ES'], tried)
            check('... and none in one without a title', imp.title(None) == {'id': None, 'lang': None})

        made = []

        class Words:
            def __init__(self, id_, tag, lang):
                made.append((id_, tag, lang))
                self.rows, self.text, self.exact, self.coded, self.box, self.over = [], '', False, lang == 'en', [1, 2, 3, 4], 0
                self.tag = tag

            def add(self, gray):
                self.rows += [gray] if gray not in self.rows else []
                self.text = ' '.join(self.rows)

            def finish(self):
                self.over += 1
                self.exact = self.coded
        with patched(voiceread, languages=lambda: ['es-ES', 'en-US'], Words=Words):
            imp = vf.start()
            got = [imp.picture('zelda-1', 'one'), imp.picture('zelda-1', 'one'), imp.picture('zelda-1', 'two', 'en', True)]
            check('pictures of one memory: put together; whether one showed more; tried to the end with the last', got == [
                {'text': 'one', 'exact': False, 'coded': True, 'more': True, 'box': [1, 2, 3, 4]}, {'text': 'one', 'exact': False, 'coded': True, 'more': False, 'box': [1, 2, 3, 4]},
                {'text': 'one two', 'exact': True, 'coded': True, 'more': True, 'box': [1, 2, 3, 4]}] and made == [('zelda-1', 'en-US', 'en')] and imp.reads['zelda-1'].over == 1, (got, made))
            imp.picture('zelda-2', 'x', 'es')
            check('... each memory its own, in its language', made[1:] == [('zelda-2', 'es-ES', 'es')] and imp.english == {'zelda-1'}, (made, imp.english))
            # Windows' text recognition for English has come to be there while the list is up (voiceocr.add).
            have = ['es-ES']
            with patched(voiceread, languages=lambda: have):
                imp = vf.start()
                del made[:]
                got = [imp.picture('zelda-1', 'one', last=True)['text'], imp.picture('zelda-2', 'uno', 'es')['text'], imp.picture('zelda-3', 'three')['text']]
                have.insert(0, 'en-US')
                got += [imp.picture('zelda-1', 'two')['text'], imp.picture('zelda-2', 'dos', 'es')['text'], imp.picture('zelda-3', 'four')['text'], imp.picture('zelda-3', 'five')['text']]
            check('... Windows has come to read that language itself: read anew with that, but for what is right already or in another one', got == ['one', 'uno', 'three', 'one two', 'uno dos', 'four', 'four five']
                  and made == [('zelda-1', 'es-ES', 'en'), ('zelda-2', 'es-ES', 'es'), ('zelda-3', 'es-ES', 'en'), ('zelda-3', 'en-US', 'en')], (got, made))
            check('... of no memory, or for an import that is over: refused', says(lambda: imp.picture('x', 'one')) is not None and [vf.start(), says(lambda: imp.picture('zelda-1', 'one'))][1] is not None)

    with fresh():
        imp = vf.start()
        imp.add_held('a.mp4', 1, 0)
        imp.add_held('b.mp4', 2, 1)
        asked = []
        with patched(voicecheck, find=lambda files: asked.append(files) or [[{'id': 'zelda-1', 'sure': True}, {'id': 'zelda-2', 'sure': False}], []][:len(files)]):
            got = imp.match({0: b'a', 1: b'b', 2: b'none', -1: b'x', 'z': b'z'})
        check('which memories they hold: asked for the files there are, each answer its own; those known surely are in English', asked == [[b'a', b'b']] and got == {0: [{'id': 'zelda-1', 'sure': True}, {'id': 'zelda-2', 'sure': False}], 1: []}
              and imp.english == {'zelda-1'}, (asked, got, imp.english))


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
        imp.add_upload('Zelda/Zelda 8.mp3', io.BytesIO(b'0123456789').read, 10)
        check('the same file sent again, as the answer was lost: once', len(imp.items) == 1, imp.items)

    import gamesetup
    check('the file dialog\'s answer: one file', gamesetup.picked('D:\\a b\\Zelda 1.mp3\0') == ['D:\\a b\\Zelda 1.mp3'])
    check('... several: the folder, then their names', gamesetup.picked('D:\\a b\0Zelda 1.mp3\0Zelda 2.mp3\0') == ['D:\\a b\\Zelda 1.mp3', 'D:\\a b\\Zelda 2.mp3'])
    check('... none', gamesetup.picked('') == [])


for part in (check_names, check_look, check_words, check_zip, check_keep, check_undone, check_parts, check_scenes, check_seen_line, check_page, check_at_once, check_checked, check_beside, check_best, check_listen, check_place, check_mend, check_heard, check_pictures, check_upload):
    part()
done()
