"""The player's own sound files for the voice memories (voicememories.py): looking through the files, folder or zip they
choose or drop on the page, telling which memory each one is, and keeping them in the app's data folder (appstate.VOICE_DIR)
so that an update, or moving the files they came from, loses nothing. The app ships no sound and no words of Nintendo's.

An import goes in steps, each a request of the page's (web/voiceimport.js):
  start()            a new import; add_paths / add_upload fill it
  look()             which memory each sound is (Matcher), as a list the page shows: matched, to check, missing
  keep(take)         what the player agreed to: copied, and written in voice.json ("sounds")
Whether a file plays, how long it is, its shape and its pauses are the page's to say: only the window's own player reads
every kind of sound it can play."""
import lzma
import os
import re
import shutil
import threading
import unicodedata
import zipfile
import zlib

import appstate
import voicememories

# The kinds the window can play, by the file's ending, and what the server calls each (server.send_sound).
SOUNDS = {'.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.mp4': 'audio/mp4', '.aac': 'audio/aac', '.ogg': 'audio/ogg',
          '.oga': 'audio/ogg', '.opus': 'audio/ogg', '.wav': 'audio/wav', '.flac': 'audio/flac', '.webm': 'audio/webm',
          '.weba': 'audio/webm'}
TEXTS = ('.srt', '.vtt', '.lrc', '.txt')         # the first there is of these is a sound's words (timed ones first)
MOST_FILES = 5000                 # an import of more (sounds, or texts) is a folder chosen by mistake (a whole drive)
MOST_BYTES = 8 << 30              # in all, unpacked: 240 memories are some 100 MB as MP3, 1.5 GB as WAV
MOST_TEXT = 2 << 20

# How the narrators are written: the game's own names for them in its languages (Mals, ActorMsg/Npc and PictureBook,
# 1.4.3; the Russian Zelda and Kohga from its other texts, as those two hold them by grammar tags only).
NARRATORS = {'Rauru': ('Rauru', 'Raul', 'ラウル', '라울', '劳鲁', '勞魯', 'Рауру'),
             'Kohga': ('Kohga', 'Koga', 'Kogg', 'コーガ', '코가', '可盖', '可蓋', 'Кога'),
             'Zelda': ('Zelda', 'ゼルダ', '젤다', '塞尔达', '薩爾達', 'Зельда', 'Зельды')}
# What else a file's name says that is neither the narrator, the number nor the title. The first ones hold "Zelda" without
# naming the narrator.
AROUND = ('The Legend of Zelda', 'Legend of Zelda', 'Zelda Notes', 'Zelda TotK', 'Zelda Tears of the Kingdom',
          'Tears of the Kingdom', 'Voice Memories', 'Voice Memory', 'Voice Memos', 'Voice Memo', 'Voice Logs', 'Voice Log', 'Memories',
          'Memory', 'Nintendo Switch 2 Edition', 'Nintendo', 'TotK', 'Master', 'Princess', 'King', 'Number', 'No', 'Nr', 'Track', 'Audio', 'Voice')


def words(s):
    """s as it is compared: lower case, without accents, signs or spaces' kinds, letters and digits apart ('Zelda067' is
    zelda, 067), as a list of words. An apostrophe splits nothing that matters: titles are compared without the spaces."""
    s = unicodedata.normalize('NFKD', s.casefold())
    s = ''.join(c if c.isalnum() else ' ' for c in s if unicodedata.category(c) != 'Mn')
    return re.sub(r'(?<=[^\W\d])(?=\d)|(?<=\d)(?=[^\W\d])', ' ', s).split()


def tight(s):
    return ''.join(words(s))


def without(ws, part):
    """The words ws with the letters of part (a tight string) taken out where they stand one after another, whatever the
    spaces, or None where they do not. What stood on its two sides stays apart."""
    all_ = ''.join(ws)
    at = all_.find(part)
    if at < 0 or not part:
        return None
    out, k = [], 0
    for w in ws:
        a, b = max(0, min(len(w), at - k)), max(0, min(len(w), at + len(part) - k))
        out += [w[:a], w[b:]] if b > a else [w]
        k += len(w)
    return [w for w in out if w]


class Matcher:
    """Which memory a file's name means. mem: the voicememories.Memories."""

    def __init__(self, mem):
        self.count = {}
        for m in mem.all:
            self.count[m['who']] = max(self.count.get(m['who'], 0), m['no'])
        # title without spaces -> the memories that have it, in any language; the longest first, so that 'South Lomei'
        # is not taken for 'Lomei'
        self.titles = {}
        for i, ts in mem.titles.items():
            for s in ts:
                if tight(s):
                    self.titles.setdefault(tight(s), set()).add(i)
        self.longest = sorted(self.titles, key=lambda s: -len(s))
        self.around = [tight(s) for s in AROUND]
        self.names = [(who, tight(n)) for who, ns in NARRATORS.items() for n in ns]

    def narrator(self, ws):
        """(narrator or None, the words without it and what is AROUND, with None where the narrator stood)."""
        for s in self.around[:5]:
            while (left := without(ws, s)) is not None:
                ws = left
        for who, n in self.names:         # (Rauru and Kohga before Zelda, whose name the game's own title has)
            for k, w in enumerate(ws):
                if w == n or (len(n) > 4 or not n.isascii()) and w.startswith(n) and len(w) <= len(n) + 2:
                    return who, ws[:k] + [None] + ws[k + 1:]
            if not n.isascii() and (left := without(ws, n)) is not None:
                return who, left
        for k, w in enumerate(ws[:-1]):
            if w in ('z', 'r', 'k') and ws[k + 1].isdecimal():
                return {'z': 'Zelda', 'r': 'Rauru', 'k': 'Kohga'}[w], ws[:k] + [None] + ws[k + 1:]
        return None, ws

    def number(self, ws, most):
        """The memory's number among the words: right after the narrator, else the first word, else the only one."""
        ok = [(k, int(w)) for k, w in enumerate(ws) if w and w.isdecimal() and len(w) <= 4 and 1 <= int(w) <= most]
        if None in ws:
            k = ws.index(None) + 1
            while k < len(ws) and ws[k] and not ws[k].isdecimal() and (ws[k] in self.around or ws[k] in ('memory', 'voice')):
                k += 1
            if any(j == k for j, _ in ok):
                return next(n for j, n in ok if j == k)
        if ok and ok[0][0] == 0:
            return ok[0][1]
        return ok[0][1] if len(ok) == 1 else None

    def one(self, name):
        """named() for one file's name (with its folders, '/' between them)."""
        folders, _, base = name.rpartition('/')
        return self.named(folders, os.path.splitext(base)[0])

    def named(self, folders, stem):
        """{'id', 'sure', 'how', 'who', 'span', 'note', 'whole'} for a name in these folders ('/' between them). whole: it
        says nothing but the memory."""
        ws = words(stem)
        flat = ''.join(ws)
        title = next((s for s in self.longest if s in flat), None)
        by_title = self.titles[title] if title else set()
        rest = without(ws, title) if title else ws
        who, rest = self.narrator(rest)
        if who is None:
            for folder in reversed(folders.split('/')):
                who, _ = self.narrator(words(folder))
                if who:
                    break
        if title and who and len(by_title) > 1:
            by_title = {i for i in by_title if i.startswith(who.lower())}
        titled = next(iter(by_title)) if len(by_title) == 1 else None
        # Memories 1 to 10 in one file ('Zelda 1-10'), not a date (2025-07-01).
        span = re.search(r'(?<![\d-])(\d{1,3})\s*(?:-|–|~|to)\s*(\d{1,3})(?![\d-])', stem)
        if span and who and not titled and 1 <= int(span[1]) < int(span[2]) <= self.count[who]:
            return {'id': None, 'sure': False, 'how': '', 'who': who, 'span': [int(span[1]), int(span[2])],
                    'note': f'{who} {int(span[1])} to {int(span[2])} in one file', 'whole': False}
        no = self.number(rest, self.count[who]) if who else None
        numbered = voicememories.ident(who, no) if no else None
        left = [w for w in rest if w and not w.isdecimal()]
        for s in self.around:
            while (cut := without(left, s)) is not None:
                left = cut
        whole = not left
        out = {'id': None, 'sure': False, 'how': '', 'who': who, 'span': None, 'note': '', 'whole': whole}
        if titled:
            # The name is the title and nothing else but what is around it: that is the memory, whatever the number says
            # (an album's track number runs on through the three narrators).
            same = numbered in (None, titled)
            return {**out, 'id': titled, 'sure': whole or same, 'how': 'both' if numbered == titled else 'title',
                    'note': '' if whole or same else f'the name also says {who} {no}'}
        if numbered:
            return {**out, 'id': numbered, 'sure': True, 'how': 'number'}
        if len(by_title) > 1:
            return {**out, 'note': 'the title is that of more than one memory'}
        nums = [w for w in rest if w and w.isdecimal()]
        return {**out, 'note': f'It says number {int(nums[0])}, but not whose.' if len(nums) == 1 and not who else ''}


def natural(name):
    """Sorts 'Zelda 9' before 'Zelda 10'."""
    return [(0, int(w), '') if w.isdecimal() else (1, 0, w) for part in name.split('/') for w in words(part) + ['']]


def decoded(b):
    """A text file's text: UTF-8 (with or without its mark), UTF-16 with its mark, else Windows' Western letters."""
    for enc in (('utf-16',) if b[:2] in (b'\xff\xfe', b'\xfe\xff') else ('utf-8-sig',)) + ('cp1252', 'latin-1'):
        try:
            return b.decode(enc)
        except UnicodeDecodeError:
            pass


def _clock(s):
    out = 0.0
    for part in s.replace(',', '.').split(':'):
        out = out * 60 + float(part)
    return out


def lines_of(text, ending):
    """The words a text file holds: {'timed': True, 'lines': [[from, to, text], ...]} in seconds for .srt, .vtt and .lrc,
    {'timed': False, 'text': ...} for plain text, or for one of those whose times cannot be read."""
    text = text.replace('\r\n', '\n').replace('\r', '\n').strip('\ufeff')
    clean = lambda s: ' '.join(re.sub(r'<[^>]*>|\{\\[^}]*\}', '', s).split())   # noqa: E731  (<i>, <v Zelda>, {\an8})
    lines = []
    if ending in ('.srt', '.vtt'):
        time_ = r'((?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3})'
        for block in re.split(r'\n\s*\n', text):
            rows = block.strip().split('\n')
            for k, row in enumerate(rows):
                m = re.match(rf'\s*{time_}\s*-->\s*{time_}', row)
                if m:
                    said = clean(' '.join(rows[k + 1:]))
                    if said:
                        lines.append([_clock(m[1]), _clock(m[2]), said])
                    break
    elif ending == '.lrc':
        marks = []
        for row in text.split('\n'):
            at = re.findall(r'\[(\d+:\d{1,2}(?:[.:]\d{1,3})?)\]', row)
            said = clean(re.sub(r'\[[^\]]*\]', '', row))
            marks += [(_clock(re.sub(r':(\d+)$', r'.\1', a) if a.count(':') == 2 else a), said) for a in at]
        marks.sort(key=lambda m: m[0])
        # (a line ends where the next begins; the last one with the sound: None)
        lines = [[a, marks[k + 1][0] if k + 1 < len(marks) else None, said] for k, (a, said) in enumerate(marks) if said]
    if lines:
        return {'timed': True, 'lines': sorted(lines, key=lambda x: x[0])}
    if ending in ('.srt', '.vtt', '.lrc'):
        text = '\n'.join(r for r in text.split('\n') if '-->' not in r and not r.strip().isdecimal() and r.strip() != 'WEBVTT')
        text = re.sub(r'\[[\d:.]+\]', '', text)
    return {'timed': False, 'text': '\n'.join(clean(r) for r in text.split('\n')).strip()}


def chapters(text, name, match):
    """{memory: its words} in a text that holds the words of many, as a page of them copied into a file does: each stands
    under a line that says the memory (its title, or its narrator and number) and nothing else. A table's row, copied, has
    all of it in one line with tabs between: the memory, then its words last. name: the file's, which may say whose they are."""
    out, at = {}, None
    for row in text.replace('\r\n', '\n').replace('\r', '\n').split('\n'):
        cells = [c.strip() for c in row.split('\t') if c.strip()]
        for head in ([' '.join(cells[:k]) for k in range(1, len(cells))] if len(cells) > 1 else cells):
            got = match.named(name, head) if len(head) <= 120 else None
            if got and got['id'] and got['whole']:
                at = got['id']
                break
        else:
            if at and cells:
                out.setdefault(at, []).append(' '.join(cells))
            continue
        if len(cells) > 1:
            out.setdefault(at, []).append(cells[-1])
            at = None
    return {i: '\n'.join(rows) for i, rows in out.items()}


class Import:
    """One import, from the files' choice to their copies."""

    def __init__(self, n):
        self.n, self.items, self.texts, self.said, self.other = n, [], {}, {}, 0
        self.tmp = os.path.join(appstate.VOICE_DIR, 'incoming')
        self.bytes = self.files = 0
        clear_incoming()

    def here(self):
        """Given up, or another begun: this one stops where it is, however many files it still has to go through."""
        if CURRENT is not self:
            raise ValueError('that import is over: choose the files again')

    def _new_temp(self, ending):
        os.makedirs(self.tmp, exist_ok=True)
        self.files += 1
        return os.path.join(self.tmp, f'{self.n}-{self.files}{ending}')

    def _room(self, more):
        self.here()
        self.bytes += more
        if self.bytes > MOST_BYTES:
            raise ValueError(f'more than {MOST_BYTES >> 30} GB of files: choose only those with the voice memories')

    def add(self, name, path):
        """One file on disk, by the name it is known by (with its folders, '/' between them)."""
        self.here()
        base = name.rpartition('/')[2]
        ending = os.path.splitext(base)[1].lower()
        if base.startswith('.'):           # (what a Mac leaves beside each file: ._Zelda 1.mp3)
            return
        if ending == '.zip':
            return self.add_zip(name, path)
        if ending in SOUNDS:
            if len(self.items) >= MOST_FILES:
                raise ValueError(f'more than {MOST_FILES:,} sound files: choose only those with the voice memories')
            self.items.append({'name': name, 'path': path, 'size': os.path.getsize(path)})
        elif ending in TEXTS:
            if len(self.texts) >= MOST_FILES:
                raise ValueError(f'more than {MOST_FILES:,} texts: choose only those with the voice memories')
            self.texts[name.casefold()] = path
        else:
            self.other += 1

    def add_zip(self, name, path):
        """A zip's sounds and texts, unpacked under names of our own (the names inside are only read)."""
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    ending = os.path.splitext(info.filename)[1].lower()
                    if info.is_dir() or ending not in SOUNDS and ending not in TEXTS:
                        self.other += not info.is_dir()
                        continue
                    # (the size a zip gives is only what it says of itself: counted again as it is unpacked)
                    out = self._new_temp(ending)
                    with z.open(info) as src, open(out, 'wb') as dst:
                        while chunk := src.read(1 << 20):
                            self._room(len(chunk))
                            dst.write(chunk)
                    self.add(info.filename.replace('\\', '/'), out)
        except (zipfile.BadZipFile, zlib.error, lzma.LZMAError, NotImplementedError, RuntimeError, EOFError) as e:
            # (RuntimeError: it needs a password; zlib's and lzma's: its bytes are damaged)
            raise ValueError(f'{os.path.basename(name)} could not be unpacked ({e})')

    def add_paths(self, paths):
        """What a dialog gave: files, or a folder with all that is in it."""
        for p in paths:
            if os.path.isdir(p):
                seen = 0
                for d, _, names in os.walk(p):
                    for n in names:
                        seen += 1
                        if seen > 20 * MOST_FILES:
                            raise ValueError('that folder holds too many files: choose the one with the voice memories')
                        full = os.path.join(d, n)
                        if os.path.splitext(n)[1].lower() != '.zip':       # (a folder of downloads: not every zip in it)
                            self.add(os.path.relpath(full, os.path.dirname(p)).replace(os.sep, '/'), full)
            else:
                self.add(os.path.basename(p), p)

    def add_upload(self, name, read, size):
        """A file dropped on the page: its bytes come through read(n)."""
        name = '/'.join(p for p in name.replace('\\', '/').split('/') if p not in ('', '.', '..'))[-1000:]
        self._room(size)
        out = self._new_temp(os.path.splitext(name)[1].lower() if os.path.splitext(name)[1].lower() in (*SOUNDS, *TEXTS, '.zip') else '.other')
        with open(out, 'wb') as f:
            while size > 0:
                chunk = read(min(size, 1 << 20))
                if not chunk:
                    raise ValueError(f'{name} did not arrive whole')
                f.write(chunk)
                size -= len(chunk)
        self.add(name, out)

    def text_for(self, item):
        """The words' file for a sound: of the same name beside it (Zelda 1.srt, Zelda 1.mp3.srt, Zelda 1.en.srt)."""
        stem = os.path.splitext(item['name'])[0].casefold()
        for ending in TEXTS:
            for name in (stem + ending, item['name'].casefold() + ending):
                if name in self.texts:
                    return self.texts[name]
            for name in sorted(self.texts):
                if name.endswith(ending) and re.fullmatch(re.escape(stem) + r'\.[a-z]{2,3}(-[a-z]{2,4})?' + re.escape(ending), name):
                    return self.texts[name]
        return None

    def look(self):
        """What the page shows: every sound with the memory it was taken for."""
        mem = voicememories.MEMORIES.load()
        match = Matcher(mem)
        self.items.sort(key=lambda it: natural(it['name']))
        taken = {}
        for k, it in enumerate(self.items):
            it.update(i=k, text=self.text_for(it), **match.one(it['name']))
        # Two files for one memory: the surer one has it, else one with its words, else the first; the other is to be checked.
        for it in sorted((it for it in self.items if it['id']), key=lambda it: (not it['sure'], it['how'] != 'both', not it['text'], it['i'])):
            if it['id'] in taken:
                it.update(id=None, sure=False, twice=it['id'], note=f"The same memory as {taken[it['id']]['name'].rpartition('/')[2]}")
            else:
                taken[it['id']] = it
        texts_left = self.other_words(match)
        have = mem.data['sounds']
        return {'n': self.n, 'other': self.other, 'texts_left': texts_left, 'order': self.order(mem), 'words': sorted(self.said),
                'items': [{'i': it['i'], 'name': it['name'], 'size': it['size'], 'id': it['id'], 'sure': it['sure'], 'how': it['how'],
                           'who': it['who'], 'span': it['span'], 'note': it['note'], 'text': bool(it['text']),
                           'again': bool(it['id'] and it['id'] in have)} for it in self.items]}

    def other_words(self, match):
        """Words that are not beside a sound of this import (self.said: {memory: (ending, text)}): a text named as a memory
        is, whose sound may have come before, or one with the words of many (chapters). Gives how many texts said nothing."""
        beside, nothing = {it['text'] for it in self.items if it['text']}, 0
        self.said = {}
        for name, path in sorted(self.texts.items()):
            if path in beside:
                continue
            self.here()
            with open(path, 'rb') as f:
                text = decoded(f.read(MOST_TEXT))
            stem, ending = os.path.splitext(name)
            many = chapters(text, stem, match) if ending == '.txt' else {}
            got = match.one(name)
            if len(many) > 1 or many and not got['id']:
                self.said.update({i: ('.txt', s) for i, s in many.items()})
            elif got['id'] and got['sure']:
                self.said[got['id']] = (ending, text)
            else:
                nothing += 1
        return nothing

    def order(self, mem):
        """A full set whose names say nothing: as many files left as one narrator has memories, or as there are in all,
        and none of those matched yet. {'who': [narrators], 'ids': {item: memory}}, by the files' order, for the page to ask
        the player about; or None. (All 240: in the official app's order of the narrators.)"""
        left = [it for it in self.items if not it['id'] and not it.get('twice') and not it['span']]
        got = {it['id'].partition('-')[0] for it in self.items if it['id']}
        sets = [[who] for who in ('Zelda', 'Rauru', 'Kohga')] + [['Zelda', 'Rauru', 'Kohga']]
        for whos in sets:
            ids = [m['id'] for who in whos for m in mem.all if m['who'] == who]
            if len(left) == len(ids) and not got & {w.lower() for w in whos} \
                    and all(it['who'] in (None, *whos) for it in left):
                return {'who': whos, 'ids': {it['i']: i for it, i in zip(left, ids)}}
        return None

    def path(self, i):
        return self.items[i]['path'] if isinstance(i, int) and 0 <= i < len(self.items) else None

    def keep(self, take):
        """Copies what the player agreed to into the data folder and writes it down. take: [{'i': the item, 'id': the
        memory, and the page's reading of it: 'long' its length in seconds, 'shape' how loud it is along it, 'talk' where in
        it someone speaks; for one that is a part of a longer recording also 'from', 'to', the seconds it is at there, and
        'bytes', the part of the file that holds them, where that can stand alone (an MP3, whose frames can): it is copied as
        a file of its own, as a player only finds a moment in a long MP3 roughly}]. The words found apart from the sounds
        (other_words) go with every memory that has a sound then. All of it or nothing: where it fails on its way (a full
        disk, given up), what was there before is there still."""
        mem = voicememories.MEMORIES.load(change=True)
        todo, ids = [], set()
        for row in take:
            i, id_ = row.get('i'), row.get('id')
            if self.path(i) is None or id_ not in mem.by_id or id_ in ids:
                raise ValueError(f'not a file and a memory of this import: {i!r}, {id_!r}')
            ids.add(id_)
            span = [float(row[k]) for k in ('from', 'to')] if row.get('to') is not None else None
            part = [int(b) for b in row['bytes']] if span and row.get('bytes') else None
            if span and not 0 <= span[0] < span[1] or part and not 0 <= part[0] < part[1] <= self.items[i]['size']:
                raise ValueError(f'{id_}: from {span[0]} to {span[1]}')
            todo.append((i, id_, span, part, reading(row)))
        with _KEEPING:
            try:
                return self._keep(mem, todo)
            except Exception:
                clear_unused()          # (the copies it had made, which nothing names)
                raise

    def _keep(self, mem, todo):
        os.makedirs(appstate.VOICE_DIR, exist_ok=True)
        # Each copy goes under a name not in use, then voice.json names it, then what nothing names any more is removed: at
        # no moment does voice.json name a file that is not whole.
        new, recording, words_ = {}, {}, {}
        for i, id_, span, part, read in todo:
            self.here()
            it = self.items[i]
            entry = new[id_] = {'name': it['name'].rpartition('/')[2], **read}
            if span and not part:
                recording[i] = recording.get(i) or _copy(it['path'], 'recording')
                entry.update(file=recording[i], **{'from': round(span[0], 3), 'to': round(span[1], 3)})
            else:
                entry['file'] = _copy(it['path'], id_, part)
            if it['text'] and not span:
                entry['text'] = _copy(it['text'], id_)
            elif it['text']:
                # (a recording's text gives each part its own lines; without times it does not say whose words are whose)
                if i not in words_:
                    with open(it['text'], 'rb') as f:
                        whole = lines_of(decoded(f.read(MOST_TEXT)), os.path.splitext(it['text'])[1].lower())
                    spans = {id2: span2 for i2, id2, span2, *_ in todo if i2 == i and span2}
                    words_[i] = dict(zip(spans, part_lines(whole, list(spans.values()))))
                if words_[i][id_]:
                    entry['text'] = _write(id_, '.vtt', words_[i][id_])
        with mem.lock:
            before = mem.data['sounds']
            sounds = mem.data['sounds'] = {**before, **new}
            told = [i for i in self.said if i in sounds and not (i in new and new[i].get('text'))]
            try:
                for i in told:
                    sounds[i] = {**sounds[i], 'text': _write(i, *self.said[i])}
                mem.keep()
            except Exception:
                mem.data['sounds'] = before
                mem.changed()
                raise
        clear_unused()
        clear_incoming()
        return {'ok': True, 'kept': len(new), 'words': sum(1 for i in {*new, *told} if sounds[i].get('text'))}


def heard(req):
    """The log's line for what the page made of an import (a player's report has the log's end): how many files there were, and what a
    long recording was cut by, or not. Only numbers are taken from what it says."""
    def n(of, key):
        v = of.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 1 << 40 else 0
    said = f"voice memories: an import, {n(req, 'files')} sound files, {n(req, 'sure')} matched, {n(req, 'broken')} that do not play"
    long = req.get('long')
    for c in [c for c in long if isinstance(c, dict)][:10] if isinstance(long, list) else []:
        said += f"; a recording of {n(c, 'secs')} s: "
        if not n(c, 'talk'):              # (over 40 minutes and no MP3: the page does not look into it, and says so)
            said += 'no speech read in it, not cut'
            continue
        said += (f"{n(c, 'talk')} stretches of speech, {n(c, 'silent')} silences, "
                 + (f"cut into {n(c, 'parts')}, {n(c, 'twice')} left out as there twice" if n(c, 'parts') else 'not cut'))
    return said


def reading(row):
    """The page's reading of a sound, as it is kept: only what is of the right kind and size."""
    out, long = {}, float(row.get('long') or 0)
    if 0 < long < 86400:
        out['long'] = round(long, 3)
    shape, talk = row.get('shape'), row.get('talk')
    if isinstance(shape, str) and 0 < len(shape) <= 400 and shape.isascii() and shape.isdecimal():
        out['shape'] = shape
    if isinstance(talk, list) and 0 < len(talk) <= 2000:
        out['talk'] = [[round(float(a), 2), round(float(b), 2)] for a, b in talk]
    return out


def part_lines(words_, spans):
    """A recording's words (lines_of) shared out among its parts [(from, to), ...]: for each, a .vtt of its own lines, its
    times counted from its start; '' for one without any. A line goes to the one part it is up in the longest: one of the
    next part can come up a little before the cut, and one of the last stay a little after it."""
    def clock(s):
        ms = round(s * 1000)
        return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000:03}'
    rows = [[] for _ in spans]
    for x, y, w in words_['lines'] if words_['timed'] else ():
        # (a line without an end, the last of a .lrc, is up to the end of the part it begins in)
        up = [min(x + 0.001 if y is None else y, b) - max(x, a) for a, b in spans]
        k = up.index(max(up))
        if up[k] > 0:
            a, b = spans[k]
            rows[k].append(f'\n{clock(max(0.0, x - a))} --> {clock((b if y is None else min(y, b)) - a)}\n{w}\n')
    return ['WEBVTT\n' + ''.join(r) if r else '' for r in rows]


def _free(stem, ending):
    """A name in VOICE_DIR not in use: stem and its ending, or stem.2, stem.3 ... where that is taken."""
    k, name = 1, stem + ending
    while os.path.exists(os.path.join(appstate.VOICE_DIR, name)):
        k += 1
        name = f'{stem}.{k}{ending}'
    return name


def _write(stem, ending, text):
    """A text into VOICE_DIR as stem and its ending (_free); its name there."""
    name = _free(stem, ending)
    with open(os.path.join(appstate.VOICE_DIR, name), 'w', encoding='utf-8', newline='\n') as f:
        f.write(text)
    return name


def _copy(src, stem, part=None):
    """Copies src, or only its bytes part[0] to part[1], into VOICE_DIR as stem and its ending (_free); its name there."""
    name = _free(stem, os.path.splitext(src)[1].lower())
    dst = os.path.join(appstate.VOICE_DIR, name)
    try:
        if part:
            with open(src, 'rb') as f, open(dst + '.part', 'wb') as g:
                f.seek(part[0])
                left = part[1] - part[0]
                while left > 0 and (piece := f.read(min(left, 1 << 20))):
                    g.write(piece)
                    left -= len(piece)
        else:
            shutil.copyfile(src, dst + '.part')
        os.replace(dst + '.part', dst)
    finally:
        if os.path.exists(dst + '.part'):
            os.remove(dst + '.part')
    return name


OURS = re.compile(r'(?:(?:zelda|rauru|kohga)-\d+|recording)(?:\.\d+)?(\.[a-z0-9]+)(?:\.part)?')


def clear_unused():
    """Removes the copies no memory names any more (only files named as ours are). None of them while a voice.json that could
    not be read stands set aside: which ones it named cannot be told, and the player may have no others."""
    if voicememories.MEMORIES.asides():
        return
    used = {s[k] for s in voicememories.MEMORIES.data['sounds'].values() for k in ('file', 'text') if s.get(k)}
    try:
        names = os.listdir(appstate.VOICE_DIR)
    except OSError:
        return
    for n in names:
        m = OURS.fullmatch(n)
        if n not in used and m and (m[1] in SOUNDS or m[1] in TEXTS):
            try:
                os.remove(os.path.join(appstate.VOICE_DIR, n))
            except OSError:
                pass                # (being played: the next import removes it)


def clear_incoming():
    shutil.rmtree(os.path.join(appstate.VOICE_DIR, 'incoming'), ignore_errors=True)


CURRENT = None                      # the import under way: a new one takes its place
_LOCK = threading.Lock()
# One at a time copies or takes away: an import given up while it copies clears up behind it, and the next one's copies, which
# nothing names yet, are not to go with it.
_KEEPING = threading.Lock()
_COUNT = 0


def start():
    global CURRENT, _COUNT
    with _LOCK:
        _COUNT += 1
        CURRENT = Import(_COUNT)
        return CURRENT


def current(n):
    """The import n, where it is still the one under way."""
    now = CURRENT
    if now is None or now.n != n:
        raise ValueError('that import is over: choose the files again')
    return now


def cancel():
    global CURRENT
    with _LOCK:
        CURRENT = None
        clear_incoming()


def remove(ids):
    """Takes the sounds of these memories away again ('all': every one)."""
    mem = voicememories.MEMORIES.load(change=True)
    with _KEEPING, mem.lock:
        before = mem.data['sounds']
        gone = list(before) if ids == 'all' else [i for i in ids if i in before]
        if gone:
            mem.data['sounds'] = {i: s for i, s in before.items() if i not in gone}
            try:
                mem.keep()
            except Exception:           # (not written, so not done: their files stay)
                mem.data['sounds'] = before
                mem.changed()
                raise
        clear_unused()
    return len(gone)


def sound(id_):
    """(the full path of a memory's sound, its entry) or (None, None)."""
    s = voicememories.MEMORIES.load().data['sounds'].get(id_)
    if not s or not OURS.fullmatch(s['file']):
        return None, None
    return os.path.join(appstate.VOICE_DIR, s['file']), s


def said(id_):
    """A memory's words (lines_of), or None."""
    _, s = sound(id_)
    if not s or not s.get('text') or not OURS.fullmatch(s['text']):
        return None
    try:
        with open(os.path.join(appstate.VOICE_DIR, s['text']), 'rb') as f:
            got = lines_of(decoded(f.read(MOST_TEXT)), os.path.splitext(s['text'])[1])
    except OSError:
        return None
    return got if got.get('lines') or got.get('text') else None


def about(id_):
    """What the page needs to play a memory: where in its file it is, the page's own reading of it at the import (reading),
    and its words. None where it has no sound."""
    path, s = sound(id_)
    if s is None:
        return None
    try:
        made = os.stat(path).st_mtime_ns // 1000000
    except OSError:
        made = 0
    # (key: another sound for the same memory has another one, for what the page keeps loaded)
    return {'key': f"{s['file']}-{made}", 'from': s.get('from', 0), 'to': s.get('to'), 'long': s.get('long'),
            'shape': s.get('shape', ''), 'talk': s.get('talk', []), 'name': s.get('name', ''), 'words': said(id_)}
