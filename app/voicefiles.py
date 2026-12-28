"""The player's own sound files for the voice memories (voicememories.py): looking through the files, folder or zip they
choose or drop on the page, telling which memory each one is, and keeping them in the app's data folder (appstate.VOICE_DIR)
so that an update, or moving the files they came from, loses nothing. The app ships no sound and no words of Nintendo's.

An import goes in steps, each a request of the page's (web/voiceimport.js):
  start()            a new import; add_paths / add_upload / add_held fill it
  look()             which memory each sound is by its name (Matcher), as a list the page shows: matched, to check, missing
  match(levels)      which memories they hold by their sound (voicecheck.find), and where in them
  title, picture     a film's pictures: which memory one shows, and its words read off it (voiceread.py)
  check, correct     whether the words of the texts, or those the player put right, are the memories' own
  listen             what is wrong with a sound, and where (voicecheck.compare)
  add_part           a memory's sound, cut out of a film or a long recording by the page
  keep(take)         what the player agreed to: copied, and written in voice.json ("sounds")
Later on a memory can be put right by hand (web/voicefix.js): heard says what is wrong with its sound, mend writes down where
in its file it begins and ends, its words, and when each of them is said.
Whether a file plays, how long it is, its shape and its pauses are the page's to say: only the window's own player reads
every kind of sound it can play."""
import concurrent.futures
import difflib
import lzma
import os
import re
import shutil
import threading
import unicodedata
import zipfile
import zlib

import appstate
import voicecheck
import voicematch
import voicememories
import voiceread

# The kinds the window can play, by the file's ending, and what the server calls each (server.send_sound).
SOUNDS = {'.mp3': 'audio/mpeg', '.m4a': 'audio/mp4', '.mp4': 'audio/mp4', '.aac': 'audio/aac', '.ogg': 'audio/ogg',
          '.oga': 'audio/ogg', '.opus': 'audio/ogg', '.wav': 'audio/wav', '.flac': 'audio/flac', '.webm': 'audio/webm',
          '.weba': 'audio/webm'}
# What a screen recorder writes: the sound is cut out of it, and the words are read off its pictures.
FILMS = {'.mp4': 'video/mp4', '.webm': 'video/webm', '.mov': 'video/quicktime', '.m4v': 'video/mp4', '.mkv': 'video/x-matroska', '.3gp': 'video/3gpp'}
KINDS = {**FILMS, **SOUNDS}
TEXTS = ('.srt', '.vtt', '.lrc', '.txt')         # the first there is of these is a sound's words (timed ones first)
MOST_FILES = 5000                 # an import of more (sounds, or texts) is a folder chosen by mistake (a whole drive)
MOST_BYTES = 8 << 30              # in all, unpacked: 240 memories are some 100 MB as MP3, 1.5 GB as WAV
MOST_TEXT = 2 << 20
SCENE, MOST_SCENE = '.jpg', 4 << 20             # the picture of what a memory is about, as the page sends it: some 10 KB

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
        self.parts = {}              # memory -> its sound cut out of one of the items (add_part)
        self.scenes = {}             # memory -> the picture of what it is about, cut out of a film (add_scene)
        self.levels = {}             # item -> how loud it is all along (match)
        self.reads = {}              # memory -> what was read of its words off a film's pictures (voiceread.Words)
        self.hand = {}               # memory -> its words as the player put them right
        self.right = {}              # (memory, what is said in a text) -> whether these are its own words (judge; None: it cannot be told)
        self.english = set()         # the memories known by their sound, whose prints are of the English recordings, or read in English
        self.lang = None             # the language of the title seen in a picture last
        self.matcher = None          # what the names and titles mean (look)
        self.refused = set()         # what the page has sent that was refused: the log has the first of each kind (server.py post_voice_bytes)
        self.kept = None             # what keep came to: the same answer where the page asks again, its first one lost on the way
        self.tmp = os.path.join(appstate.VOICE_DIR, 'incoming')
        self.bytes = self.files = 0
        self.lock = threading.Lock()         # (the page sends several at once, each in a thread of its own here)
        self.known = set()                   # (name, size) of the items: one sent again, as its answer was lost, is there once
        clear_incoming()

    def here(self):
        """Given up, or another begun: this one stops where it is, however many files it still has to go through."""
        if CURRENT is not self:
            raise ValueError('that import is over: choose the files again')

    def _new_temp(self, ending):
        os.makedirs(self.tmp, exist_ok=True)
        with self.lock:
            self.files += 1
            return os.path.join(self.tmp, f'{self.n}-{self.files}{ending}')

    def _room(self, more):
        self.here()
        with self.lock:
            self.bytes += more
            full = self.bytes > MOST_BYTES
        if full:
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
        if ending in KINDS:
            self._item(name, path, os.path.getsize(path))
        elif ending in TEXTS:
            if len(self.texts) >= MOST_FILES:
                raise ValueError(f'more than {MOST_FILES:,} texts: choose only those with the voice memories')
            self.texts[name.casefold()] = path
        else:
            self.other += 1

    def _item(self, name, path, size, **more):
        with self.lock:
            if (name, size) in self.known:
                return
            if len(self.items) >= MOST_FILES:
                raise ValueError(f'more than {MOST_FILES:,} sound files: choose only those with the voice memories')
            self.known.add((name, size))
            self.items.append({'name': name, 'path': path, 'size': size, **more})

    def add_held(self, name, size, held):
        """A film or a large sound dropped on the page, which reads it where it lies: only its name comes here, and later the
        memories cut out of it (add_part), so that a film of an hour is not copied for the few megabytes of sound in it. held: the
        page's own number for it."""
        self.here()
        if os.path.splitext(name)[1].lower() not in KINDS:
            self.other += 1
            return
        self._item(name_of(name), None, size, held=held)

    def add_zip(self, name, path):
        """A zip's sounds and texts, unpacked under names of our own (the names inside are only read)."""
        try:
            with zipfile.ZipFile(path) as z:
                for info in z.infolist():
                    ending = os.path.splitext(info.filename)[1].lower()
                    if info.is_dir() or ending not in KINDS and ending not in TEXTS:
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
        name = name_of(name)
        ending = os.path.splitext(name)[1].lower()
        self.add(name, self._taken(name, ending if ending in (*KINDS, *TEXTS, '.zip') else '.other', read, size))

    def _taken(self, name, ending, read, size):
        """The bytes that come through read(n), put into a file of our own; its path."""
        self._room(size)
        out = self._new_temp(ending)
        with open(out, 'wb') as f:
            while size > 0:
                chunk = read(min(size, 1 << 20))
                if not chunk:
                    raise ValueError(f'{name} did not arrive whole')
                f.write(chunk)
                size -= len(chunk)
        return out

    def add_part(self, id_, ending, read, size):
        """A memory's sound, cut out of a film or a long recording by the page (web/voicemedia.js)."""
        if id_ not in voicememories.MEMORIES.load().by_id or ending not in SOUNDS:
            raise ValueError(f'not a memory\'s sound: {id_!r}, {ending!r}')
        self.parts[id_] = self._taken(id_, ending, read, size)

    def add_scene(self, id_, read, size):
        """The picture of what a memory is about, cut out of a film's by the page (web/voicepic.js): a JPEG."""
        if id_ not in voicememories.MEMORIES.load().by_id or not 0 < size <= MOST_SCENE:
            raise ValueError(f'not a memory\'s picture: {id_!r}, {size}')
        path = self._taken(id_, SCENE, read, size)
        with open(path, 'rb') as f:
            if f.read(3) != b'\xff\xd8\xff':
                raise ValueError(f'not a picture: {id_!r}')
        self.scenes[id_] = path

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
        match = self.matcher = Matcher(mem)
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
                'reads': bool(voiceread.languages()),
                'items': [{'i': it['i'], 'name': it['name'], 'size': it['size'], 'id': it['id'], 'sure': it['sure'], 'how': it['how'],
                           'who': it['who'], 'span': it['span'], 'note': it['note'], 'text': bool(it['text']),
                           'film': os.path.splitext(it['name'])[1].lower() in FILMS, 'held': it.get('held'), 'twice': it.get('twice'),
                           'again': bool(it['id'] and it['id'] in have)} for it in self.items]}

    def other_words(self, match):
        """Words that are not those of one sound of this import (self.said: {memory: (ending, text)}): a text with the words of many
        (chapters), whatever it is called: as the recording of them all, too; or one named as a memory is, whose sound may have come
        before. Gives how many texts said nothing."""
        beside, nothing = {}, 0
        for it in self.items:
            if it['text']:
                beside.setdefault(it['text'], []).append(it)
        self.said = {}
        for name, path in sorted(self.texts.items()):
            stem, ending = os.path.splitext(name)
            if path in beside and ending != '.txt':
                continue
            self.here()
            with open(path, 'rb') as f:
                text = decoded(f.read(MOST_TEXT))
            many = chapters(text, stem, match) if ending == '.txt' else {}
            got = match.one(name)
            if len(many) > 1 or many and not got['id']:
                self.said.update({i: ('.txt', s) for i, s in many.items()})
                for it in beside.get(path, ()):
                    it['text'] = None
            elif path in beside:
                continue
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

    def has(self, i):
        return isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(self.items)

    # ---- which memories they are, by their sound

    def match(self, levels):
        """Which memories these items hold and where (voicecheck.find). levels: {item: how loud it is all along}."""
        self.here()
        at = [i for i in levels if self.has(i)]
        self.levels.update((i, levels[i]) for i in at)
        found = voicecheck.find([levels[i] for i in at])
        self.english.update(p['id'] for places in found for p in places if p['sure'])
        return dict(zip(at, found))

    def listen(self, rows):
        """What is wrong with each of these sounds, and where in it the memory is (voicecheck.compare: ([[kind, at, long], ...], [from, to] or None)), in
        seconds from where the sound begins. rows: as texts_of's. The page asks only for those that are the English recordings: of others
        it cannot be told."""
        self.here()
        out = []
        for i, id_, span in rows:
            if i not in self.levels or id_ not in voicememories.MEMORIES.load().by_id:
                raise ValueError(f'not a sound of this import: {i!r}, {id_!r}')
            out.append(voicecheck.compare(id_, stretch(self.levels[i], span)))
        return out

    # ---- the words, off a film's pictures or out of a text

    def tag(self, lang):
        """What Windows reads a text of this language with: its own text recognition where it is there, for one in Latin letters else
        another's of that kind (it misses more, which the memory's code then shows); None where there is none."""
        tags = voiceread.languages()
        own = [x for x in tags if x.lower().startswith(lang)]
        return next(iter(own + [x for x in tags if lang not in OTHER_LETTERS and not x.lower().startswith(OTHER_LETTERS)]), None)

    def title(self, gray):
        """Which memory a picture shows, by the title in it: {'id', 'lang'}, both None where none is seen. Tried with what read the
        last one first, then with all Windows has, English before the others."""
        mem = voicememories.MEMORIES.load()
        titles = Titles.of(mem)
        tags = voiceread.languages()
        for tag in sorted(tags, key=lambda x: (not x.lower().startswith(self.lang or 'en'), not x.lower().startswith('en'))):
            got = titles.seen(voiceread.lines(gray, tag), tag[:2].lower())
            if got:
                self.lang = got[1]
                return {'id': got[0], 'lang': got[1]}
        return {'id': None, 'lang': None}

    def picture(self, id_, gray, lang='en', last=False):
        """One more picture of a memory's text: what is read of it by now, and whether that is right to the letter (voicematch.exact,
        which knows the English texts). last: there is no other."""
        self.here()
        if id_ not in voicememories.MEMORIES.load().by_id:
            raise ValueError(f'no memory: {id_!r}')
        w = self.reads.get(id_)
        if lang == 'en':
            self.english.add(id_)
            if w is None and (had := self.had(id_)):        # (nothing to read: they are known)
                return {'text': spoken(lines_of(had[1], had[0])), 'exact': True, 'coded': True, 'more': False, 'box': None}
        tag = self.tag(lang)
        if tag is None:
            raise ValueError(f'Windows cannot read that language here ({lang})')
        if w is None:
            w = self.reads[id_] = voiceread.Words(id_, tag, lang)
        before = len(w.rows)
        w.add(gray)
        if last:
            w.finish()
        return {'text': w.text, 'exact': w.exact, 'coded': w.coded, 'more': len(w.rows) > before, 'box': w.box,
                **({'doubts': voicecheck.doubts(w.text)} if last and w.coded and not w.exact else {})}

    def page(self, id_, gray, lang='en'):
        """Where the official app's page stands in a picture taken while this memory is told (voiceread.page, {'page': ... or None}), and
        'titled': whether its title is seen there. None where the picture shows another memory's words, or two at once, as where a film blends
        one page into the next: its text is compared with what is known of the memory's."""
        self.here()
        mem, tag = voicememories.MEMORIES.load(), self.tag(lang)
        got = voiceread.page(gray, tag) if tag and id_ in mem.by_id else None
        if got is None:
            return {'page': None}
        at, text, over = got
        title = Titles.of(mem).seen([*over, *text], lang)
        told, seen = self.best(id_), [tight(x.text) for x in text]
        own = tight(said_in(*told[:2])) if told else ''
        # (a line of the text's own is there for its better half: a letter or two are read wrong)
        there = sum(len(s) for s in seen if 2 * difflib.SequenceMatcher(None, s, own, autojunk=False).find_longest_match().size >= len(s))
        if title and title[0] != id_ or (2 * there < sum(map(len, seen)) if own else not title):
            return {'page': None}
        return {'page': {**at, 'titled': bool(title)}}

    def correct(self, id_, text):
        """The words of a memory as the player put them right: whether they are its own now."""
        self.here()
        if id_ not in voicememories.MEMORIES.load().by_id:
            raise ValueError(f'no memory: {id_!r}')
        text = self.hand[id_] = voicematch.plain(text)
        ok = self.right[id_, text] = bool(text) and voicematch.exact(id_, text)
        return {'text': text, 'exact': ok, **({} if ok else {'doubts': voicecheck.doubts(text)})}

    def texts_of(self, rows):
        """What the texts of this import say of each memory: {memory: [(ending, text), ...]}, first the one beside its sound (of a
        recording's the lines of its part; without times it is that of the one memory taken out of it, and of several it does not say
        whose words are whose), then one that came by itself.
        rows: [(item, memory, its (from, to) in the item where it is a part of it, else None)]. The times are counted from the memory's own start."""
        out, spans = {}, {}
        for i, id_, span in rows:
            path = self.items[i]['text']
            if path and span:
                spans.setdefault(i, {})[id_] = span
            elif path:
                out[id_] = [read_text(path)]
        for i, of in spans.items():
            ending, text = read_text(self.items[i]['text'])
            words_ = lines_of(text, ending)
            if len(of) == 1 and not words_['timed']:
                out[next(iter(of))] = [(ending, text)]
            for id_, vtt in zip(of, part_lines(words_, list(of.values()))):
                if vtt:
                    out[id_] = [('.vtt', vtt)]
        for id_, own in self.said.items():
            out.setdefault(id_, []).append(own)
        return {id_: [(ending, self.untitled(id_, text) if ending == '.txt' else text) for ending, text in all_] for id_, all_ in out.items()}

    def untitled(self, id_, text):
        """A memory's text without its first line, where that is only its title, or its narrator and number: copied along with it."""
        first, _, rest = text.strip().partition('\n')
        got = self.matcher.named('', first.strip()) if rest and len(first) <= 120 else None
        return rest if got and got['whole'] and got['id'] == id_ else text

    def check(self, rows):
        """Whether the texts that came with the sounds are the memories' own words: {memory: {'text', 'exact'}} for the best there is
        of each (best), also of one without a text, where its words are in the app already. rows: as texts_of's."""
        self.here()
        if not all(self.has(i) for i, *_ in rows):
            raise ValueError('not a file of this import')
        texts = self.texts_of(rows)
        self.judge(texts)
        out = {}
        for id_ in dict.fromkeys([*texts, *(id_ for _, id_, _ in rows)]):
            if got := self.best(id_, texts.get(id_, ())):
                ending, text, ok = got
                out[id_] = {'text': said_in(ending, text), 'exact': ok, **({'doubts': voicecheck.doubts(said_in(ending, text))} if ok is False else {})}
        return out

    def judge(self, texts):
        """Finds out of these texts (texts_of) whether they are the memories' own words (self.right). By what is said in them, not by the
        text: a part's lines have times of their own, which are others again once its sound is cut out."""
        todo = {(id_, said_in(*x)) for id_, all_ in texts.items() for x in all_} - set(self.right)
        # (there are codes of the English words only: of others it cannot be told. All of an import are in one language. A few are
        # tried whatever they look like: of one short text its commonest words may say too little.)
        ours = english(said_ for _, said_ in todo)
        told = [key for key in todo if voicematch.coded(key[0]) and key[1]] if ours or len(todo) <= FEW else []
        self.right.update(dict.fromkeys(todo))
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for key, ok in zip(told, pool.map(lambda key: voicematch.exact(*key), told)):
                self.right[key] = True if ok else False if ours else None

    def had(self, id_, right=True):
        """The words a memory has in the app already, (ending, text, whether they are right to the letter), or None. right: only where
        they are; else any that are in English."""
        s = voicememories.MEMORIES.load().data['sounds'].get(id_, {})
        if right and not s.get('exact') or not OURS.fullmatch(s.get('text', '')):
            return None
        try:
            ending, text = read_text(os.path.join(appstate.VOICE_DIR, s['text']))
        except OSError:
            return None
        # (its times are of the file it came with, in which the memory may begin later)
        return (*moved(ending, text, -(s.get('from') or 0.0)), s.get('exact')) if 'exact' in s or english([spoken(lines_of(text, ending))]) else None

    def best(self, id_, texts=()):
        """The best there is of a memory's words, (ending, text, whether they are right: None where that cannot be told), or None: any
        that are right to the letter, those with times before others, and those there are from before (had) where the new sound is an
        English one too; then what the player wrote; then a text of which it cannot be told, what was read off the pictures, and last a
        text known to differ. With an English sound that brings no words at all, those from before stay, right or not. None too where the
        player has taken all of them out. texts: its (ending, text) of texts_of."""
        all_ = []
        if id_ in self.hand:
            if not self.hand[id_]:
                return None
            all_.append((1, 1, '.txt', self.hand[id_], self.right.get((id_, self.hand[id_]), False)))
        w = self.reads.get(id_)
        if w and w.text:
            all_.append((3, 1, '.txt', w.text, w.exact if w.coded else None))
        for ending, text in texts:
            ok = self.right.get((id_, said_in(ending, text)))
            all_.append((2 if ok is None else 4, 0 if lines_of(text, ending)['timed'] else 1, ending, text, ok))
        got = min(all_, key=lambda x: (0 if x[4] else x[0], x[1]))[2:] if all_ else None
        return (id_ in self.english if got is None else got[2] is False) and self.had(id_, right=got is not None) or got

    def keep(self, take):
        """Copies what the player agreed to into the data folder and writes it down. take: [{'i': the item, 'id': the
        memory, and the page's reading of it: 'long' its length in seconds, 'shape' how loud it is along it, 'talk' where in
        it someone speaks, 'wrong' what is wrong with it (listen); for one that is a part of a film or a longer recording also 'from', 'to', the
        seconds it is at there: its sound was cut out (add_part), a little wider than it is, by 'lead' seconds at its start, so that
        its start and end can still be moved (mend)}]. The words found apart from the sounds (other_words) go with every memory that has a
        sound then. All of it or nothing: where it fails on its way (a full disk, given up), what was there before is there
        still."""
        mem = voicememories.MEMORIES.load(change=True)
        todo, ids = [], set()
        for row in take:
            i, id_ = row.get('i'), row.get('id')
            if not isinstance(i, int) or not 0 <= i < len(self.items) or id_ not in mem.by_id or id_ in ids:
                raise ValueError(f'not a file and a memory of this import: {i!r}, {id_!r}')
            ids.add(id_)
            span = [float(row[k]) for k in ('from', 'to')] + [max(0.0, float(row.get('lead') or 0))] if row.get('to') is not None else None
            if span and not 0 <= span[0] < span[1]:
                raise ValueError(f'{id_}: from {span[0]} to {span[1]}')
            path = self.parts.get(id_) if span else self.path(i)
            if path is None:
                raise ValueError(f'{id_}: its sound did not come along')
            todo.append((i, id_, span, path, reading(row)))
        with _KEEPING:
            if self.kept:
                return self.kept
            try:
                self.kept = self._keep(mem, todo)
                return self.kept
            except Exception:
                clear_unused()          # (the copies it had made, which nothing names)
                raise

    def _keep(self, mem, todo):
        os.makedirs(appstate.VOICE_DIR, exist_ok=True)
        # Each copy goes under a name not in use, then voice.json names it, then what nothing names any more is removed: at
        # no moment does voice.json name a file that is not whole.
        new, pictures, texts = {}, set(), self.texts_of([(i, id_, span and span[:2]) for i, id_, span, *_ in todo])
        self.judge(texts)                    # (what the page has not asked about)

        def words_of(id_, begins):
            # (a text's times are kept as those of the sound's file, in which the memory begins at `begins`: moving that later moves no line)
            got = self.best(id_, texts.get(id_, ()))
            return {} if got is None else {'text': _write(id_, *moved(*got[:2], begins)), **({} if got[2] is None else {'exact': got[2]})}
        for i, id_, span, path, read in todo:
            self.here()
            place = {'from': round(span[2], 3), 'to': round(span[2] + span[1] - span[0], 3)} if span else {}
            # (a sound that brings no picture leaves the one there is; and so does a picture that cannot be written, as while something else holds the file)
            scene = mem.data['sounds'].get(id_, {}).get('scene')
            if id_ in self.scenes:
                try:
                    scene = _scene(self.scenes[id_], id_)
                    pictures.add(id_)
                except OSError as e:
                    print(f'voice memories: a picture was not kept ({type(e).__name__} {e.winerror or e.errno})')
            new[id_] = {'name': self.items[i]['name'].rpartition('/')[2], **read, **place, 'file': _copy(path, id_), **words_of(id_, place.get('from', 0.0)),
                        **({'scene': scene} if scene else {})}
        with mem.lock:
            before = mem.data['sounds']
            sounds = mem.data['sounds'] = {**before, **new}
            # (words that came without their sound: for those that have one from before)
            told = [i for i in self.said if i in before and i not in new]
            try:
                for i in told:
                    sounds[i] = {**{k: v for k, v in before[i].items() if k not in ('text', 'exact')}, **words_of(i, before[i].get('from') or 0.0)}
                mem.keep()
            except Exception:
                mem.data['sounds'] = before
                mem.changed()
                raise
        clear_unused()
        clear_incoming()
        have = [sounds[i] for i in {*new, *told}]
        return {'ok': True, 'kept': len(new), 'words': sum(1 for s in have if s.get('text')), 'exact': sum(1 for s in have if s.get('exact')),
                'scenes': len(pictures)}


# The languages of the titles in voice_memories.json, as Windows names them; those whose letters are not Latin need Windows' text
# recognition for their own.
OTHER_LETTERS = ('ja', 'ko', 'zh', 'ru', 'uk', 'bg', 'el', 'sr', 'ar', 'he', 'hi', 'th')


NEARLY = 0.88                       # how alike a line must be to a title: one letter in eight wrong is that
TWINS = 0.94                        # so alike two titles are taken for the same


class Titles:
    """The memories' titles as a picture shows them (Titles.of(memories), made once)."""
    MADE = None

    def __init__(self, mem):
        self.mem, self.ids, self.by = mem, {}, {}
        for id_, ts in mem.titles.items():
            for lang, s in zip(mem.languages, ts):
                self.ids.setdefault(tight(s), {}).setdefault(lang[:2], set()).add(id_)
        for s, langs in self.ids.items():
            for lang in langs:
                self.by.setdefault(lang, []).append(s)

    @classmethod
    def of(cls, mem):
        if cls.MADE is None or cls.MADE.mem is not mem:
            cls.MADE = cls(mem)
        return cls.MADE

    def seen(self, read, lang):
        """(the memory, its title's language) for the title among a picture's lines, or None. It stands over the memory's text (under that the
        app can list others), in one line or broken into two or three: from the topmost line on, the longest title that begins there
        ("Cathedral Reminiscence" ends with another's), in the language read with before any other. Else the one title of that language
        it is nearly, a letter or two read wrong, or a picture beside it read as one. None too where another title is all but the same: the
        six "Master Kohga's Education" have only a number of their own, in a circle, which Windows reads as anything."""
        text, _ = voiceread.column(read)
        over, runs = sorted((x for x in read if not text or x.y0 < text[0].y0), key=lambda x: x.y0), []
        for k, a in enumerate(over):
            run, tall = [a], a.y1 - a.y0
            for x in over[k + 1:]:              # (what else is at that height, the narrator's name at the right, is not under it)
                if len(run) < 3 and abs(x.x0 - a.x0) < 1.7 * tall and 0.5 * tall < x.y0 - run[-1].y0 < 2 * tall:
                    run.append(x)
            runs += [tight(' '.join(x.text for x in run[:n])) for n in range(len(run), 0, -1)]
        found = next(((s, of) for s in runs for of in sorted(self.ids.get(s, ()), key=lambda x: x != lang)), None)
        for s in runs if found is None else ():
            near = difflib.get_close_matches(s, self.by.get(lang, ()), 1, NEARLY) if len(s) >= 8 else []
            if near:
                found = near[0], lang
                break
        if found is None or len(self.ids[found[0]][found[1]]) > 1 or len(difflib.get_close_matches(found[0], self.by[found[1]], 2, TWINS)) > 1:
            return None
        return next(iter(self.ids[found[0]][found[1]])), found[1]


def name_of(name):
    """The name a page gives a file, its folders with '/' between them and nothing that leads out of them."""
    return '/'.join(p for p in name.replace('\\', '/').split('/') if p not in ('', '.', '..'))[-1000:]


def spoken(words_):
    """All the words of a text (lines_of) one after another."""
    return ' '.join(x[2] for x in words_['lines']) if words_['timed'] else words_['text']


def said_in(ending, text):
    """What is said in a text, as it is compared (voicematch.plain): all its words, without times."""
    return voicematch.plain(spoken(lines_of(text, ending)))


def read_text(path):
    """(its ending, its text) of a text file."""
    with open(path, 'rb') as f:
        return os.path.splitext(path)[1].lower(), decoded(f.read(MOST_TEXT))


# The commonest words of English. Measured 2026-12-23 on what is said in the game, in each of its languages: of forty texts taken
# together they are 0.34 of the words or more in English, and 0.07 at most in any other (Dutch); of one the length of a memory 0.37
# and 0.16 (999 of 1,000), but an English one can have as few as 0.09.
FEW = 8
ENGLISH = frozenset('the and to of a i you it is that in was for my this be have me but not with we he on so what they his are if as all at by'.split())


def english(texts):
    """Whether these texts, taken together, are in English: by the game's own words, or by the commonest where these are not at hand."""
    texts = ' '.join(texts)
    if (said := voicecheck.english(texts)) is not None:
        return said
    ws = re.findall(r"[^\W\d_]+", texts.lower())
    return sum(w in ENGLISH for w in ws) > 0.2 * len(ws)


def log_line(req):
    """The log's line for what the page made of an import (a player's report has the log's end): how many files there were, what was
    known by its sound, how many words are right, and what each long recording was taken apart by. Only numbers, and the names of a
    few kinds, are taken from what it says."""
    def n(of, key):
        v = of.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 1 << 40 else 0

    def kind(of, key):
        v = of.get(key)
        return v if isinstance(v, str) and re.fullmatch(r'[a-z0-9.-]{1,12}', v) else ''
    blind = '' if n(req, 'reads') else f" (no text recognition here{': ' if voiceread.MISSING else ''}{voiceread.MISSING or ''})"
    said = (f"voice memories: an import, {n(req, 'files')} files, {n(req, 'sure')} matched ({n(req, 'sound')} by sound), {n(req, 'broken')} that do not play; "
            f"words for {n(req, 'words')}, {n(req, 'exact')} exact{blind}")
    if n(req, 'wrong'):
        said += f"; something wrong in the sound of {n(req, 'wrong')}"
    long = req.get('long')
    for c in [c for c in long if isinstance(c, dict)][:10] if isinstance(long, list) else []:
        said += f"; a {'film' if n(c, 'film') else 'recording'} of {n(c, 'secs')} s{' (' + kind(c, 'shows') + ')' if kind(c, 'shows') else ''}: "
        said += f"{n(c, 'parts')} memories by {kind(c, 'by') or 'nothing'}, {n(c, 'twice')} in it twice"
        if n(c, 'talk'):                  # (tried at its pauses)
            said += f", {n(c, 'talk')} stretches of speech, {n(c, 'silent')} silences"
        if kind(c, 'lang'):
            said += f", its words in {kind(c, 'lang')}"
    return said


def seen_line(req):
    """The log's line for the pictures of what the memories are about (web/voicepic.js voiceScenes): how many of them were looked for, seen, found to
    stand as the official app's page does, cut out and taken. Only numbers, and the first error's kind and plain words."""
    def n(key):
        v = req.get(key)
        return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 1 << 40 else 0
    said = (f"voice memories: pictures for {n('memories')} memories out of {n('films')} films: {n('looks')} looks, a page for {n('pages')}, "
            f"{n('laid')} of them as the official app has it, {n('cut')} cut out, {n('sent')} taken")
    error, why = req.get('error'), req.get('why')
    if isinstance(error, str) and re.fullmatch(r'[A-Za-z]{1,40}', error):
        # (nothing in it that could be a file's name or its folder's)
        plain = isinstance(why, str) and re.fullmatch(r"""[A-Za-z0-9 ,()'"-]{1,100}""", why)
        said += f'; the first error: {error} ({why})' if plain else f'; the first error: {error}'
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
    wrong = row.get('wrong')
    # (an empty list is something else than none: it was looked at, and nothing is wrong)
    if isinstance(wrong, list) and len(wrong) <= 100 and all(isinstance(w, list) and len(w) == 3 and w[0] in WRONG for w in wrong):
        out['wrong'] = [[kind, round(float(a), 1), round(float(b), 1)] for kind, a, b in wrong]
    return out


WRONG = ('start', 'end', 'skip', 'gap', 'gone', 'more', 'other')      # (voicecheck.py)


def stretch(levels, span):
    """The part of a sound's levels that lies between span's (from, to), in seconds; all of it where that is None."""
    return levels if span is None else levels[max(0, round(span[0] / voicematch.STEP)):round(span[1] / voicematch.STEP)]


def part_lines(words_, spans):
    """A recording's words (lines_of) shared out among its parts [(from, to), ...]: for each, a .vtt of its own lines, its
    times counted from its start; '' for one without any. A line goes to the one part it is up in the longest: one of the
    next part can come up a little before the cut, and one of the last stay a little after it."""
    rows = [[] for _ in spans]
    for x, y, w in words_['lines'] if words_['timed'] else ():
        # (a line without an end, the last of a .lrc, is up to the end of the part it begins in)
        up = [min(x + 0.001 if y is None else y, b) - max(x, a) for a, b in spans]
        k = up.index(max(up))
        if up[k] > 0:
            a, b = spans[k]
            rows[k].append([max(0.0, x - a), (b if y is None else min(y, b)) - a, w])
    return [vtt(r) if r else '' for r in rows]


def vtt(lines):
    """Lines [(from, to, words)] as the text of a .vtt file."""
    def clock(s):
        ms = round(s * 1000)
        return f'{ms // 3600000:02}:{ms // 60000 % 60:02}:{ms // 1000 % 60:02}.{ms % 1000:03}'
    return 'WEBVTT\n' + ''.join(f'\n{clock(a)} --> {clock(b)}\n{w}\n' for a, b, w in lines)


def moved(ending, text, by):
    """(ending, text) of a text whose times are to be `by` seconds later; as it is where it has none."""
    words_ = lines_of(text, ending) if by else {'timed': False}
    if not words_['timed']:
        return ending, text
    # (a line without an end, the last of a .lrc: up as long as its letters take to say)
    return '.vtt', vtt([(max(0.0, a + by), max(0.0, (a + max(2.0, len(w) / 15) if b is None else b) + by), w) for a, b, w in words_['lines']])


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


def _copy(src, stem):
    """Copies src into VOICE_DIR as stem and its ending (_free); its name there."""
    name = _free(stem, os.path.splitext(src)[1].lower())
    dst = os.path.join(appstate.VOICE_DIR, name)
    try:
        shutil.copyfile(src, dst + '.part')
        os.replace(dst + '.part', dst)
    finally:
        if os.path.exists(dst + '.part'):
            os.remove(dst + '.part')
    return name


def _scene(src, id_):
    """Copies a memory's picture into VOICE_DIR; its name there, which another picture of the same memory does not have (the window keeps one
    it has loaded for good)."""
    with open(src, 'rb') as f:
        b = f.read()
    name = f'{id_}.{zlib.crc32(b):08x}{SCENE}'
    dst = os.path.join(appstate.VOICE_DIR, name)
    if not os.path.exists(dst):
        with open(dst + '.part', 'wb') as f:
            f.write(b)
        os.replace(dst + '.part', dst)
    return name


# (a second one's number, or a picture's sum: an ending like .aac is made of the same letters)
OURS = re.compile(r'(?:zelda|rauru|kohga)-\d+(?:\.(?:\d+|[0-9a-f]{8}))?(\.[a-z0-9]+)(?:\.part)?')


def clear_unused():
    """Removes the copies no memory names any more (only files named as ours are). None of them while a voice.json that could
    not be read stands set aside: which ones it named cannot be told, and the player may have no others."""
    if voicememories.MEMORIES.asides():
        return
    used = {s[k] for s in voicememories.MEMORIES.data['sounds'].values() for k in ('file', 'text', 'scene') if s.get(k)}
    try:
        names = os.listdir(appstate.VOICE_DIR)
    except OSError:
        return
    for n in names:
        m = OURS.fullmatch(n)
        if n not in used and m and (m[1] in SOUNDS or m[1] in TEXTS or m[1] == SCENE):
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


def scene(id_):
    """The full path of the picture of what a memory is about, or None."""
    name = voicememories.MEMORIES.load().data['sounds'].get(id_, {}).get('scene') or ''
    return os.path.join(appstate.VOICE_DIR, name) if OURS.fullmatch(name) and name.endswith(SCENE) else None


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
    """What the page needs to play a memory: its own reading of it at the import (reading), from which second of its file to which it is
    played (to: None, to the file's end), its words, their times counted from there, and whether these are the memory's to the
    letter (None: that cannot be told); wrong: what is wrong with its sound (None: that cannot be told), fine: the player has said it is
    all right so. None where it has no sound."""
    path, s = sound(id_)
    if s is None:
        return None
    try:
        made = os.stat(path).st_mtime_ns // 1000000
    except OSError:
        made = 0
    begins, words_ = s.get('from') or 0.0, said(id_)
    if words_ and words_['timed']:
        words_['lines'] = [[max(0.0, round(a - begins, 3)), None if b is None else max(0.0, round(b - begins, 3)), w] for a, b, w in words_['lines']]
    # (key: another sound for the same memory has another one, for what the page keeps loaded)
    return {'key': f"{s['file']}-{made}", 'long': s.get('long'), 'from': begins, 'to': s.get('to'), 'shape': s.get('shape', ''), 'talk': s.get('talk', []),
            'name': s.get('name', ''), 'words': words_, 'exact': s.get('exact'), 'wrong': s.get('wrong'), 'fine': bool(s.get('fine'))}


# ---- a memory put right by hand, any time after (web/voicefix.js)

def heard(id_, levels, span):
    """What is wrong with the part `span`, (from, to), of a sound that is taken for a memory: {'wrong': as voicecheck.compare says it, each `at` in
    seconds from the part's start, or None where it cannot be told (it is like none of the English recordings, which the app knows
    alone), 'place': where in the whole sound the memory is, [from, to] or None, 'other': the memory the part surely is instead, or None}."""
    if id_ not in voicememories.MEMORIES.load().by_id:
        raise ValueError(f'no memory: {id_!r}')
    _, place = voicecheck.compare(id_, levels, voicecheck.APART)
    wrong, _ = voicecheck.compare(id_, stretch(levels, span))
    other, part = None, {'from': span[0], 'to': span[1]}
    if wrong:
        # (compared with the one memory alone, another's sound can seem to be a piece of it: 23 of 720 real ones did. Compared with all of them each
        # of the 240 is known for what it is, 2026-12-24)
        found = voicecheck.find([levels])[0]
        there = [x for x in found if x['sure'] and voicecheck.over(x, part)]
        if there and all(x['id'] != id_ for x in there):
            other = max(there, key=lambda x: min(x['to'], span[1]) - max(x['from'], span[0]))['id']
            wrong = [['other', 0.0, round(span[1] - span[0], 1)]]
            place = place if any(x['id'] == id_ for x in found) else None
    return {'wrong': None if place is None and other is None else wrong, 'place': place, 'other': other}


def right(id_, text):
    """Whether these are a memory's own words: None where that cannot be told, as they are in another language than English."""
    if voicematch.exact(id_, text):
        return True
    return False if english([text]) else None


def mend(id_, row):
    """What the player put right with a memory they have a sound of: row has the page's reading of it (reading), and 'from', 'to', the
    seconds of its file it is played from and to; where the words are others than before also 'text' (none: there are to be none), or
    'lines', [[from, to, words], ...] in seconds of the file, where it is known when each is said; 'fine': whether it is to be
    left as it is, whatever seems wrong with it; and 'unheard': that it could not be compared with the memory this time, so that it keeps what was
    said to be wrong with it. Gives its words as they are now: {'text', 'exact'}."""
    mem = voicememories.MEMORIES.load(change=True)
    begins, ends = float(row['from']), float(row['to'])
    if not 0 <= begins < ends < 86400:
        raise ValueError(f'from {begins} to {ends}')
    lines, text = row.get('lines'), row.get('text')
    if lines is not None:
        if not isinstance(lines, list) or not 0 < len(lines) <= 2000:
            raise ValueError('no lines were sent')
        lines = [(max(0.0, float(a)), max(0.0, float(b)), voicematch.plain(str(w))) for a, b, w in lines]
        text = ' '.join(w for *_, w in lines)
    text = None if text is None else voicematch.plain(text)
    # (before anything is locked: the calculation is a slow one on purpose, and Link's way past the memories waits for the same lock)
    ok = right(id_, text) if text else None
    with _KEEPING, mem.lock:
        before = mem.data['sounds']
        if id_ not in before:
            raise ValueError('it has no sound any more')
        old = before[id_]
        now = {k: v for k, v in old.items() if k not in ('wrong', 'fine')}
        if row.get('unheard') is True:
            by = begins - (old.get('from') or 0.0)
            now.update({k: old[k] for k in ('wrong', 'fine') if k in old})
            if now.get('wrong'):
                now['wrong'] = [[kind, at if kind in ('start', 'other') else round(max(0.0, at - by), 1), long] for kind, at, long in now['wrong']]
        now.update(reading(row), **{'from': round(begins, 3), 'to': round(ends, 3)}, **({'fine': True} if row.get('fine') is True else {}))
        if text is not None:
            now = {k: v for k, v in now.items() if k not in ('text', 'exact')}
            if text:
                now.update({'text': _write(id_, '.vtt', vtt(lines)) if lines else _write(id_, '.txt', text)}, **({} if ok is None else {'exact': ok}))
        mem.data['sounds'] = {**before, id_: now}
        try:
            mem.keep()
        except Exception:
            mem.data['sounds'] = before
            mem.changed()
            raise
        finally:
            clear_unused()
    return {'text': text, 'exact': now.get('exact')}
