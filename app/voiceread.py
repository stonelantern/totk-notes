"""The words of a voice memory, read off the pictures of the player's own recording of the official app (1.5.0; docs/RESEARCH.md
"Voice memories", "The player's own recording"): the app shows a memory's whole text while it plays. Windows' own text
recognition does the reading (Windows.Media.Ocr, part of Windows 10 and 11: nothing leaves the computer); this module finds the
text among what else the picture shows, reads it at several sizes, puts together what is seen of it in several pictures (a long
text is scrolled), and settles what they disagree on, by the memory's code where it has one (voicematch.exact).

  languages()                       what Windows can read here, as tags ('en-US'); empty where it cannot
  Words(id, tag, lang).add(gray)    one more picture of a memory (a grey one, numpy, rows first); finish() after the last
  Words.text, .exact                what was read so far, and whether the memory's code says it is right
  page(gray, tag)                   where the official app's page stands in a picture (for what a memory is about: web/voicepic.js)"""
import collections
import difflib
import functools
import heapq
import re

import numpy as np

import voicematch

try:
    from winrt.windows.globalization import Language
    from winrt.windows.graphics.imaging import BitmapPixelFormat, SoftwareBitmap
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter
    MISSING = None                    # why nothing can be read here, for the log
except Exception as e:                # (a Windows without it, or older than 10: the sounds are found all the same)
    OcrEngine, MISSING = None, f'{type(e).__name__}: {e}'

Line = collections.namedtuple('Line', 'text x0 y0 x1 y1')

# ---- one picture's lines

def languages():
    global MISSING
    if OcrEngine is None:
        return []
    try:
        tags = [x.language_tag for x in OcrEngine.available_recognizer_languages]
        MISSING = None if tags else 'no language in Windows has it'
    except Exception as e:
        tags, MISSING = [], f'{type(e).__name__}: {e}'
    return tags


@functools.cache
def largest():
    """Pixels to a side: a larger picture this Windows does not read (10000 on Windows 11, less on an older one)."""
    try:
        return int(OcrEngine.max_image_dimension)
    except Exception:
        return 2600


_FREE = collections.defaultdict(list)     # tag -> its engines not at work: each reads one picture at a time, and several are asked for at once


def _recognized(bitmap, tag):
    try:
        engine = _FREE[tag].pop()
    except IndexError:
        engine = OcrEngine.try_create_from_language(Language(tag))
        if engine is None:
            raise ValueError(f'Windows cannot read {tag} here')
    got = engine.recognize_async(bitmap).get()
    _FREE[tag].append(engine)
    return got


def grey(b, w, h):
    """A picture's bytes, one a pixel, as the rest of this module takes them."""
    return np.frombuffer(b, np.uint8).reshape(h, w)


def scaled(gray, k):
    """gray, k times as large."""
    n = int(1 / k + 1e-6)
    if n > 1:                         # (much smaller: averaged first, as points picked out of it would lose the thin strokes)
        h, w = gray.shape[0] // n * n, gray.shape[1] // n * n
        gray, k = gray[:h, :w].reshape(h // n, n, w // n, n).mean((1, 3)), k * n
    if abs(k - 1) < 0.01:
        return gray
    h, w = gray.shape

    def places(n):
        at = np.clip((np.arange(round(n * k)) + 0.5) / k - 0.5, 0, n - 1)
        one = np.minimum(at.astype(int), max(0, n - 2))
        return one, np.minimum(one + 1, n - 1), at - one
    y, y2, fy = places(h)
    x, x2, fx = places(w)
    rows = gray[y] * (1 - fy)[:, None] + gray[y2] * fy[:, None]
    return rows[:, x] * (1 - fx) + rows[:, x2] * fx


def lines(gray, tag, k=1.0):
    """What Windows reads in a picture, made k times as large for it, each line where it stands in the picture itself."""
    k = min(k, largest() / max(gray.shape))
    pic = np.clip(scaled(gray.astype(np.float32), k), 0, 255).astype(np.uint8)
    w = DataWriter()
    w.write_bytes(pic.tobytes())
    bitmap = SoftwareBitmap.create_copy_from_buffer(w.detach_buffer(), BitmapPixelFormat.GRAY8, pic.shape[1], pic.shape[0])
    out = []
    for line in _recognized(bitmap, tag).lines:
        r = [x.bounding_rect for x in line.words]
        out.append(Line(line.text, min(q.x for q in r) / k, min(q.y for q in r) / k, max(q.x + q.width for q in r) / k, max(q.y + q.height for q in r) / k))
    return out


def column(read):
    """The memory's text among the lines of a picture, (its lines, the distance from one to the next): the most letters in lines that
    begin at one left edge, are of one size and stand evenly under each other, as nothing else on the official app's screen does."""
    read, best, most, pitch = sorted(read, key=lambda x: x.y0), [], 0, 0
    for i, a in enumerate(read):
        tall = a.y1 - a.y0
        # (a line of low letters alone is two thirds as high as one with all kinds)
        like = [x for x in read if abs(x.x0 - a.x0) <= 0.35 * tall and 0.6 * tall < x.y1 - x.y0 < 1.7 * tall]
        for b in like:
            step = b.y0 - a.y0
            if not 1.3 * tall < step < 3.2 * tall:
                continue
            run = [a, b]
            while nxt := [x for x in like if abs(x.y0 - run[-1].y0 - step) <= 0.16 * step]:
                run.append(nxt[0])
            if (size := sum(len(x.text) for x in run)) > most:
                best, most, pitch = run, size, (run[-1].y0 - a.y0) / (len(run) - 1)
    return best, pitch


def _drawn():
    """The cross that shuts the official app's page, 14 pixels across where a line of the text is 36 high: what `cross` looks for."""
    y, x = np.mgrid[-10:11, -10:11].astype(float)
    t = np.clip(1.75 - np.minimum(abs(x - y), abs(x + y)) / 2 ** 0.5, 0, 1) * (np.maximum(abs(x), abs(y)) <= 7)
    t -= t.mean()
    return t / np.sqrt((t * t).sum())


CROSS = _drawn()


def cross(gray, left, pitch, first):
    """Where the page's cross is, at its top over the text's left edge: [x, y, how like one it is] of the likeliest place, or None. (Windows
    reads it as a letter on one page in eight only. By its shape it was found on all of 480, but some at 0.41 only, where other things come to
    0.64: which pages have one at the same place says it surely, and of one alone 0.65. What is less like one than any of these is none.)"""
    k, x0 = 36 / pitch, max(0, int(left - 0.75 * pitch))
    part = scaled(gray[:max(1, int(first - 4.5 * pitch)), x0:int(left + 0.75 * pitch)].astype(np.float32), k)
    n = len(CROSS)
    if min(part.shape) < n:
        return None
    w = np.lib.stride_tricks.sliding_window_view(part, (n, n))
    said = (w * CROSS).sum((2, 3))
    like = np.where(said > 60, said / np.sqrt(np.maximum(1e-3, (w * w).sum((2, 3)) - n * n * w.mean((2, 3)) ** 2)), 0)
    y, x = np.unravel_index(like.argmax(), like.shape)
    if like[y, x] < 0.4:
        return None
    return [float((x + n // 2) / k + x0), float((y + n // 2) / k), round(float(like[y, x]), 3)]


def page(gray, tag):
    """The official app's page in a picture of a memory being told, by what stands on it: {'left': its text's left edge, 'pitch': the distance from
    one line to the next, 'first': the top of its first line; 'cross': as `cross` says it; 'over': where each line over the text stands, the area
    and the title: [left, top, right, bottom]}, and the lines themselves (Line), of the text and over it. None where there is no text."""
    read = lines(gray, tag)
    text, pitch = column(read)
    if len(text) < 2:
        return None
    left, right, first = min(t.x0 for t in text), max(t.x1 for t in text), text[0].y0
    # (a speck beside a line is read as part of it, and there the column ends: what stands on the same steps over it is of the text too, one
    # line at most not read between two)
    at, tall = first, float(np.median([t.y1 - t.y0 for t in text]))
    while first - (at := at - pitch) < 2.5 * pitch:
        if on := [t.y0 for t in read if abs(t.y0 - at) < 0.15 * pitch and left - pitch < t.x0 < left + 0.35 * pitch and t.y1 - t.y0 < 1.4 * tall]:
            at = first = on[0]
    # (what stands over the text is read better by itself, as large as its own lines are)
    x = max(0, int(left - pitch))
    part = gray[:max(1, int(first - 0.1 * pitch)), x:int(right + 2 * pitch)]
    over = [t._replace(x0=t.x0 + x, x1=t.x1 + x) for t in lines(part, tag, SIZES[2] / pitch)]
    over = [t for t in over if abs(t.x0 - left) < pitch and t.x1 - t.x0 > 0.8 * pitch and t.y1 < first - 3.3 * pitch]
    return {'left': left, 'pitch': pitch, 'first': first, 'cross': cross(gray, left, pitch, first), 'over': [[t.x0, t.y0, t.x1, t.y1] for t in over]}, text, over


# ---- what is read, put right where it is known to slip

RUN_ON = ('ja', 'zh')                 # languages without spaces: Windows puts one between any two letters of theirs


def tidy(t, lang='en'):
    """A line as Windows reads it, its usual slips put right. In English: dots read apart, a capital I read as an l or a 1 in I'm and
    I'll, OK read with a nought, a small l read as a capital I, an apostrophe or a stop with spaces round it. In another language (where
    "l'" is no slip, and nothing tells whether a guess was right) it stays as it was read, but for a space before a comma or a stop."""
    if lang in RUN_ON:
        return re.sub(r'(?<=[^\x00-\xff]) +(?=[^\x00-\xff])', '', ' '.join(t.split()))
    if lang != 'en':
        return re.sub(r' +([,.])', r'\1', ' '.join(t.split()))
    t = re.sub('[•·∙]', '.', voicematch.plain(t))
    t = re.sub(r'\.(?: ?\.)+', lambda m: '...' if m[0].count('.') <= 4 else m[0], t)
    t = re.sub(r"\b[l1]'(m|ll|d|ve)\b", r"I'\1", t)
    t = re.sub(r"\b[I1l]'11\b", "I'll", t)
    t = re.sub(r'\b0K\b', 'OK', t)
    t = re.sub(r'\b0{2,}(?=[,.!?]|$)', lambda m: 'O' + 'o' * (len(m[0]) - 1), t)
    t = re.sub(r"(?<=\w) ?' ?(?=(?:t|s|ll|re|ve|d|m)\b)", "'", t)
    t = re.sub(r'\bl\b', 'I', t)
    t = re.sub(r'\bI(?=[aeioy][a-z])', 'l', t)
    t = re.sub(r'(?<=[A-Z])l(?=[A-Z])', 'I', t)
    return re.sub(r' +([,.?!;:])', r'\1', t)


def quoted(t):
    """A whole text with each quotation mark beside what it encloses, as Windows sets them apart from it."""
    out, inside = [], False
    for c in t:
        if c == '"':
            inside = not inside
            if not inside and out and out[-1] == ' ':
                out.pop()
            if inside and out and out[-1] not in ' —.':
                out.append(' ')
        elif out and out[-1] == '"' and (inside and c == ' ' or not inside and c.isalnum()):
            if inside:
                continue
            out.append(' ')
        out.append(c)
    return ' '.join(''.join(out).split())


def joined(rows, lang='en'):
    """Lines put together to a text: a word broken at its hyphen, and what a dash joins, without a space. (Where a dash breaks a
    sentence off and another begins, the app has one: "and— Oh".)"""
    if lang in RUN_ON:
        return ''.join(rows)
    out = ''
    for t in rows:
        if not out or out[-1] == '-' and out[-2:-1] != ' ' or t[:1] == '—' or out[-1] == '—' and not re.match(r'["\']?(?!I\b)[A-Z]', t):
            out += t
        else:
            out += f' {t}'
    return out


def slips(t):
    """What a line may be instead, where Windows is known to misread without its being seen: each with how unlikely it is."""
    for m in re.finditer(r'\.\.\. (?=\S)', t):
        yield 1.0, t[:m.end() - 1] + t[m.end():]
    for m in re.finditer(r'(?<=[^ .])\.\.\.(?=[^\s.,!?"—])', t):
        yield 1.5, f'{t[:m.end()]} {t[m.end():]}'
    if re.search(r'(?<=\.)I\b', t):
        yield 1.0, re.sub(r'(?<=\.)I\b', '1', t)
    if re.search(r'[!?]\.\.\.', t):
        yield 1.0, re.sub(r'([!?])\.\.\.', r'\1 ...', t)
    if re.search(r'(?<![.])[.](?= [a-z]|$)', t):
        yield 0.9, re.sub(r'(?<![.])[.](?= [a-z]|$)', ',', t)
    # (letters that are the same large and small: the text recognition of another language than the text's takes one for the other)
    large = list(re.finditer(r'(?<=[\w,;\'] )[COPSVWXZ](?=[a-z])', t))
    for m in large:
        yield 0.5, t[:m.start()] + m[0].lower() + t[m.end():]
    if len(large) > 1:
        yield 0.8, re.sub(r'(?<=[\w,;\'] )[COPSVWXZ](?=[a-z])', lambda m: m[0].lower(), t)


# ---- a memory's pictures put together

SIZES = (37, 52, 74)                  # pixels from line to line the text is read at
EDGE = 0.4                            # what a line counts for at the edge of a picture, where it may be cut off
TRIES, LAST = 6, 40                   # codes tried for each picture, and once there is no more (each a tenth of a second)


def letters(t):
    return ''.join(c for c in t.casefold() if c.isalnum())


def alike(a, b):
    a, b = letters(a), letters(b)
    return 1.0 if a == b else difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


class Words:
    """What the pictures of one memory show of its text. tag: what Windows reads them with; lang: the text's language. coded: its text
    is one there is a code of (voicematch: the English ones)."""

    def __init__(self, id_, tag, lang='en'):
        self.id, self.tag, self.lang, self.coded = id_, tag, lang, lang == 'en' and voicematch.coded(id_)
        self.rows = []                # [Counter: what a line was read as, and how often], from the text's first to its last
        self.text, self.exact = '', False
        self.box = None               # where the text stood in the last picture that showed it: [left, top, right, bottom]
        self.tried = set()

    def add(self, gray):
        """One more picture. True once the text is known to be right."""
        text, pitch = column(lines(gray, self.tag))
        if len(text) >= 2:
            self.merge(self.closer(gray, text, pitch))
            self.settle()
        return self.exact

    def closer(self, gray, text, pitch):
        """The text's own part of the picture read again at each of SIZES: a row for each line, [Counter]. (Read with all else in the
        picture, a line of one short word is passed over: the rows next to those found are looked into as well, and on from there.)"""
        left, right, top = min(x.x0 for x in text), max(x.x1 for x in text), text[0].y0
        rows = {}
        first, last = 0, round((text[-1].y0 - top) / pitch)
        while True:
            x, y = max(0, int(left - 0.4 * pitch)), max(0, int(top + (first - 1.4) * pitch))
            part = gray[y:min(gray.shape[0], int(top + (last + 1.9) * pitch)), x:min(gray.shape[1], int(right + 2 * pitch))]
            rows.clear()
            for size in SIZES:
                for t in lines(part, self.tag, size / pitch):
                    k = round((t.y0 + y - top) / pitch)
                    if first - 1 <= k <= last + 1 and abs(t.y0 + y - top - k * pitch) < 0.3 * pitch and abs(t.x0 + x - left) < 0.2 * pitch:
                        rows.setdefault(k, collections.Counter())[tidy(t.text, self.lang)] += 1
            more = first - 1 in rows, last + 1 in rows
            if not any(more) or len(rows) > 60:
                break
            first, last = first - more[0], last + more[1]
        self.box = [round(x) for x in (left - pitch, top + (first - 1) * pitch, right + pitch, top + (last + 2) * pitch)]
        out = [rows.get(k, collections.Counter()) for k in range(first, last + 1)]
        for k in {0, len(out) - 1} if len(out) > 2 else ():       # (the first and the last may be scrolled half out of sight, and another picture shows them whole)
            for t in out[k]:
                out[k][t] *= EDGE
        return out

    def merge(self, new):
        """The rows of one more picture beside those there are: where they fit best, wherever the text was scrolled to."""
        if not new:
            return
        if not self.rows:
            self.rows = new
            return
        top = lambda c: max(c, key=c.get) if c else ''       # noqa: E731
        old, now = [top(r) for r in self.rows], [top(r) for r in new]
        best = None
        for s in sorted(range(-len(now) + 1, len(old)), key=abs):       # (now[j] stands at old[j + s])
            fit = [alike(now[j], old[j + s]) for j in range(len(now)) if 0 <= j + s < len(old)]
            good = sum(x > 0.75 for x in fit) - 0.5 * sum(x <= 0.75 for x in fit)
            if best is None or good > best[0]:
                best = good, s
            if s == 0 and good >= 0.8 * len(now):
                break
        good, s = best
        if good <= 0:                 # (no line in common: a picture of something else, or a part of the text not reached step by step)
            return
        if s < 0:
            self.rows = [collections.Counter() for _ in range(-s)] + self.rows
            s = 0
        for j, r in enumerate(new):
            while j + s >= len(self.rows):
                self.rows.append(collections.Counter())
            self.rows[j + s].update(r)

    def choices(self):
        """The texts it may be, the likeliest first: each line as it was mostly read, then with the other readings of the lines."""
        rows = []
        for r in self.rows:
            if not r:
                continue
            most, all_ = max(r.values()), {}
            for t, n in r.items():
                all_[t] = min(all_.get(t, 9), 2.5 * (1 - n / most))
                for more, other in slips(t) if self.coded else ():
                    all_[other] = min(all_.get(other, 9), all_[t] + more)
            rows.append(sorted((c, t) for t, c in all_.items() if c < 2.4))
        if not rows:
            return
        heap, seen = [(0.0, (0,) * len(rows))], set()
        while heap:
            cost, at = heapq.heappop(heap)
            if at in seen:
                continue
            seen.add(at)
            text = joined([r[k][1] for r, k in zip(rows, at)], self.lang)
            yield quoted(text) if self.lang == 'en' else text
            if '..."' in text:
                yield text
            for j, k in enumerate(at):
                if k + 1 < len(rows[j]):
                    heapq.heappush(heap, (cost + rows[j][k + 1][0] - rows[j][k][0], at[:j] + (k + 1,) + at[j + 1:]))

    def settle(self, tries=TRIES):
        """The text as it was mostly read, or the first of its choices the memory's code says is right."""
        if self.exact:
            return
        self.text = ''
        for text in self.choices():
            self.text = self.text or text
            if not tries or not self.coded:
                break
            if text not in self.tried:
                self.tried.add(text)
                tries -= 1
                if voicematch.exact(self.id, text):
                    self.text, self.exact = text, True
                    return

    def finish(self):
        """There is no other picture: more of the choices are tried. True where one is right."""
        self.settle(LAST)
        return self.exact
