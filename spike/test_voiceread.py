"""Checks how a voice memory's words are read off the pictures of a recording (app/voiceread.py), with a made-up text: the text
found among what else a picture shows, what is read wrong at one size and right at others, the usual slips of Windows' text
recognition, a long text put together from the pictures it was scrolled through, the code that tells the right reading from
the likely ones, what cannot be right as a part of it is never seen, and where the official app's page stands in a picture. Most of it
with a stand-in for Windows' reading that slips where it is told to; then pictures drawn here are read by Windows itself (where it can:
else that part is not checked).

  test_voiceread.py     runs every check; exit code 1 if one fails
"""
import threading

import numpy as np

from testkit import check, done, patched
import voicematch
import voiceread as vr

LINES = ['When the rain stops, the old bridge', 'is still there... I\'m sure of it. Did', 'anyone cross it? They\'d all have to—', 'Oh! It was a well-',
         'known path, "the long way round," and', 'nobody goes there on foot, as far as', 'we know. OK, I\'ll take a look before', 'sunset.']
WHOLE = ('When the rain stops, the old bridge is still there... I\'m sure of it. Did anyone cross it? They\'d all have to— Oh! It was a well-known '
         'path, "the long way round," and nobody goes there on foot, as far as we know. OK, I\'ll take a look before sunset.')
CODES = {'zelda-1': (None, voicematch.code('zelda-1', WHOLE))}

PITCH, TALL, LEFT = 30, 14, 200


def picture(shown, top=100, size=(400, 700), more=()):
    """A picture for the stand-in: each line a block of one shade, which says which line it is. shown: {line: its place from the top};
    more: other things in the picture, [(shade, x, y, how tall, how wide)]."""
    pic = np.zeros(size, np.uint8)
    for k, at in shown.items():
        y = top + at * PITCH
        pic[max(0, y):max(0, y + TALL), LEFT:LEFT + 6 * len(LINES[k])] = k + 1
    for shade, x, y, tall, wide in more:
        pic[y:y + tall, x:x + wide] = shade
    return pic


OTHER = {90: 'A Title of Two Words', 91: '0:12', 92: 'Voice Memories', 101: 'Something else is said', 102: 'in this one, and it is', 103: 'no part of the other text', 104: 'sunset.'}


def reader(slips=None, small=()):
    """Reads such pictures as Windows would, but for its slips: {(line, size read at: 0, 1 or 2, None: any): what it reads there}. small: the
    lines it passes over when it reads a whole picture."""
    slips = slips or {}

    def lines(gray, tag, k=1.0):
        whole = k == 1.0
        at = None if whole else min(range(3), key=lambda s: abs(vr.SIZES[s] / PITCH - k))
        out = []
        for shade in np.unique(gray)[1:]:
            rows, cols = np.nonzero(gray == shade)
            text = OTHER.get(int(shade)) or LINES[shade - 1]
            if whole and shade - 1 in small:
                continue
            if rows.max() - rows.min() + 1 < 0.7 * TALL:                # (cut off: something is read all the same)
                text = text[::2]
            for key in ((shade - 1, at), (shade - 1, None)):
                if key in slips:
                    text = slips[key]
                    break
            if text:
                out.append(vr.Line(text, float(cols.min()), float(rows.min()), float(cols.max() + 1), float(rows.max() + 1)))
        return out
    return lines


ALL = {k: k for k in range(len(LINES))}
# (a title, a clock, a line under the title; and a word right beside the text's short fourth line)
AROUND = [(90, 150, 20, 20, 200), (91, 20, 380, 12, 30), (92, 190, 60, 12, 90), (91, LEFT + 230, 100 + 3 * PITCH, 14, 30)]


def read(pictures, slips=None, coded=True, small=(), finish=True, lang='en'):
    w = vr.Words('zelda-1' if coded else 'zelda-2', 'en-US', lang)
    with patched(vr, lines=reader(slips, small)):
        for p in pictures:
            w.add(p)
        if finish:
            w.finish()
    return w


def check_put_together():
    w = read([picture(ALL, more=AROUND)], finish=False)
    check('a text among other things in the picture: the text alone, right to the letter', w.text == WHOLE and w.exact, w.text)
    check('... where it stood, with a line of room round it', w.box == [LEFT - 30, 70, LEFT + 6 * max(map(len, LINES)) + 30, 100 + 9 * 30], w.box)
    w = read([picture(ALL, more=AROUND)], small=(7,))
    check('a last line of one word, passed over in the whole picture: read all the same', w.exact, w.text)

    w = read([picture(ALL, more=AROUND)], {(3, 0): 'Oh! It vvas a well-'}, coded=False)
    check('a word beside a line of it: no part of it', w.text == WHOLE, w.text)

    # Read wrong at one size of three, and at two of them alike.
    once = {(0, 0): 'When the ram stops, the old bridge', (5, 2): 'nobody goes there on foot, as tar as'}
    w = read([picture(ALL)], once, coded=False)
    check('wrong at one size: what the others say, with no code to go by', w.text == WHOLE and not w.exact and not w.coded, w.text)
    twice = {(0, 0): 'When the ram stops, the old bridge', (0, 1): 'When the ram stops, the old bridge'}
    w = read([picture(ALL)], twice)
    check('wrong at two of three: the code knows the third is right', w.exact and w.text == WHOLE, w.text)
    w = read([picture(ALL)], twice, coded=False)
    check('... without one it stays as mostly read', w.text == WHOLE.replace('rain', 'ram') and not w.exact, w.text)
    # Slips that show at every size: each is known, and tried.
    for name, slips in {'the marks set apart from what they enclose': {(4, None): 'known path, " the long way round, " and'}, 'a stop for a comma': {(0, None): 'When the rain stops. the old bridge'}, 'no space after the dots': {(1, None): 'is still there...I\'m sure of it. Did'},
                        'large for small': {(6, None): 'we know. OK, I\'ll take a look before', (5, None): 'nobody goes there on foot, as far as', (4, None): 'known path, "the Way round," and'}}.items():
        w = read([picture(ALL)], slips)
        check(f'at every size {name}: ' + ('right by the code' if name != 'large for small' else 'and a word less: never right'), w.exact == (name != 'large for small'), w.text)

    # Four lines each read in two ways, the right one the less likely in two of them: beyond what is tried for a picture, not at the end.
    two = {(k, s): LINES[k].replace(a, b) for k, a, b in ((0, 'old', 'odd'), (5, 'foot', 'fool')) for s in (0, 1)}
    two.update({(k, 0): LINES[k].replace(a, b) for k, a, b in ((1, 'sure', 'sore'), (2, 'cross', 'gross'), (6, 'look', 'lock'))})
    tried, real = [], voicematch.exact
    with patched(voicematch, exact=lambda id_, text: tried.append(text) or real(id_, text)):
        w = read([picture(ALL)], two, finish=False)
        first, few = w.exact, len(tried)
        with patched(vr, lines=reader(two)):
            w.add(picture(ALL))
            w.finish()
    check('many ways it may be: few are tried for each picture, all at the end, and none twice', not first and w.exact and few <= 8 and len(tried) == len(set(tried)), (first, w.text, few, len(tried) - len(set(tried))))


def check_scrolled():
    # Five lines are in sight at a time, the outer ones half out of it.
    first, second, third = ({k: k - s for k in range(8) if 0 <= k - s < 5} for s in (0, 2, 3))
    def pic(shown):
        p = picture(shown, top=20, size=(20 + 4 * PITCH + 6, 700))      # (the fifth: 6 of its 14 rows)
        return p
    w = read([pic(first)], finish=False)
    check('a long text\'s first part: read, and not right yet', not w.exact and w.text.startswith('When the rain stops') and 'nobody' not in w.text, w.text)
    w = read([pic(first), pic(second), pic(third), picture({k: k - 4 for k in range(4, 8)}, top=20)])
    check('scrolled through: all of it, each line once', w.exact and w.text == WHOLE and len(w.rows) == 8, (w.text, len(w.rows)))
    w = read([picture({k: k - 4 for k in range(4, 8)}, top=20), pic(second), pic(first)])
    check('... and from its end to its start', w.exact and len(w.rows) == 8, (w.text, len(w.rows)))
    other = picture({}, more=[(101, 300, 40, 14, 130), (102, 300, 70, 14, 130), (103, 300, 100, 14, 140)])
    w = read([pic(first), other, pic(second), picture({k: k - 4 for k in range(4, 8)}, top=20)])
    check('a picture of another text between them: left out', w.exact and len(w.rows) == 8, (w.text, len(w.rows)))
    w = read([picture({k: k for k in range(7)})])
    check('a last line that never shows: not right, and all that was seen', not w.exact and w.text == WHOLE.removesuffix(' sunset.'), w.text)
    blank = read([np.zeros((200, 200), np.uint8), picture({}, more=AROUND)])
    check('nothing to read: nothing', blank.text == '' and not blank.exact and blank.box is None, (blank.text, blank.box))
    other = picture({}, more=[(101, 300, 20, 14, 130), (102, 300, 50, 14, 130), (103, 300, 80, 14, 140), (104, 300, 110, 14, 40)])
    w = read([picture({k: k - 3 for k in range(3, 8)}, top=20), other, picture({k: k for k in range(5)}, top=20)])
    check('... also where it ends with the same word', w.exact and [len(r) for r in w.rows] == [1] * 8, (w.text, w.rows))


def check_slips():
    cases = {'l\'m sure': 'I\'m sure', 'and 1\'ll go': 'and I\'ll go', 'I\'11 go': 'I\'ll go', 'Well••• yes': 'Well... yes', 'Well. . . yes': 'Well... yes', 'So.. .': 'So...', '0K, then': 'OK, then',
             'it \'s mine': 'it\'s mine', 'don \'t': 'don\'t', 'yes , but no .': 'yes, but no.', 'and l went': 'and I went', 'a Iittle': 'a little', 'he WlLL': 'he WILL', '“Hey”': '"Hey"', '000!': 'Ooo!'}
    got = {s: vr.tidy(s) for s in cases}
    check('the usual slips, put right', got == cases, {s: g for s, g in got.items() if g != cases[s]})
    fine = [*LINES, 'I\'d say it\'s 11 or 12 o\'clock.', 'In a word: no!', 'Is it... Is it you?', 'Ireland? I am not sure', 'All in all, a hill.']
    check('... and nothing else', [s for s in fine if vr.tidy(s) != s] == [], [vr.tidy(s) for s in fine if vr.tidy(s) != s])
    # Another language: what is a slip in English is not one there, and nothing would tell a wrong guess.
    others = {'fr': ('L\'homme de l\'eau : « Ieri » l , quoi ? Tout\u2026', 'L\'homme de l\'eau : « Ieri » l, quoi ? Tout\u2026'), 'it': ('Ieri l\'alba , “ Iena ” .', 'Ieri l\'alba, “ Iena ”.'),
              'ja': ('ゼ ル ダ が 言 っ た \u2026\u2026 OK で す', 'ゼルダが言った\u2026\u2026 OK です'), 'zh': ('你 好 ， 世 界', '你好，世界')}
    got = {k: vr.tidy(s, k) for k, (s, _) in others.items()}
    check('in other languages: as it was read, those without spaces without them', got == {k: want for k, (_, want) in others.items()}, got)
    check('... and their lines put together so', vr.joined(['ゼルダが', '言った'], 'ja') == 'ゼルダが言った' and vr.joined(['de l\'eau', 'et'], 'fr') == 'de l\'eau et')
    w = read([picture(ALL)], {(0, None): 'l\'homme et l', (4, 1): 'x'}, lang='fr')
    check('... and never said to be right, or tried for it', w.text.startswith('l\'homme et l is still') and not w.coded and not w.exact and not w.tried, (w.text, w.tried))
    check('quotation marks beside what they enclose', vr.quoted('She said " yes "and " no " .').replace(' .', '.') == 'She said "yes" and "no".', vr.quoted('She said " yes "and " no " .'))
    check('lines joined: a word broken at its hyphen, a dash, a dash alone', vr.joined(['a well-', 'known path—', 'or road—', 'Oh, yes -', 'no']) == 'a well-known path—or road— Oh, yes - no',
          vr.joined(['a well-', 'known path—', 'or road—', 'Oh, yes -', 'no']))
    read_ = [vr.Line('left edge one', 100, 50, 300, 64), vr.Line('left edge two', 101, 80, 300, 94), vr.Line('left edge three', 99, 110.5, 300, 124), vr.Line('off it', 140, 95, 400, 109),
             vr.Line('a very long line somewhere else in the picture, by itself', 400, 80, 900, 94), vr.Line('two lines at the same edge, and more in them', 100, 300, 600, 314), vr.Line('than in the three, but far from each other', 100, 420, 600, 434)]
    got, pitch = vr.column(read_)
    check('the text: lines at one edge, evenly under each other', [x.text for x in got] == ['left edge one', 'left edge two', 'left edge three'] and abs(pitch - 30.25) < 0.01, (got, pitch))
    check('no two lines that belong together: none', vr.column(read_[3:5]) == ([], 0) and vr.column([]) == ([], 0))
    big = np.zeros((300, 200), np.uint8)
    big[100:200, 50:150] = 200
    sizes = {k: vr.scaled(big.astype(np.float32), k) for k in (0.4, 1.0, 1.5, 3.0)}
    check('a picture made larger and smaller: what is in it stays where it is', all(s.shape == (round(300 * k), round(200 * k)) and abs(s[int(150 * k), int(100 * k)] - 200) < 1 and s[int(50 * k), int(100 * k)] < 1
                                                                                     for k, s in sizes.items()), {k: s.shape for k, s in sizes.items()})
    thin = np.zeros((280, 280), np.float32)
    thin[::8] = 200
    got = vr.scaled(thin, 0.25)
    check('... and thin strokes are not lost when it is made much smaller', abs(got.mean() - 25) < 1, got.mean())
    with patched(vr, OcrEngine=None, MISSING='ImportError: x'):
        check('a Windows that reads nothing: nothing fails, and why is kept', vr.languages() == [] and vr.MISSING == 'ImportError: x', vr.MISSING)

    class Engine:                     # a Windows with these languages
        max_image_dimension = 2600

        def __init__(self, *tags, fails=False):
            self.tags, self.fails = tags, fails

        @property
        def available_recognizer_languages(self):
            if self.fails:
                raise OSError('it will not')
            return [type('Language', (), {'language_tag': t}) for t in self.tags]
    said = []
    with patched(vr, MISSING='from before'):
        for e in (Engine('en-US', 'es-ES'), Engine(), Engine(fails=True), Engine('en-US')):
            with patched(vr, OcrEngine=e):
                said.append((vr.languages(), vr.MISSING))
            vr.MISSING = said[-1][1]
    check('... what it can read, and why it can not', said == [(['en-US', 'es-ES'], None), ([], 'no language in Windows has it'), ([], 'OSError: it will not'), (['en-US'], None)], said)
    for limit, e in ((2600, Engine()), (2600, None)):
        vr.largest.cache_clear()
        with patched(vr, OcrEngine=e):
            check(f'the largest picture it takes{"" if e else ", where it does not say"}', vr.largest() == limit, vr.largest())
    vr.largest.cache_clear()


# ---- where the page stands

def crossed(at, half, wide, size=(720, 1280), light=235.0, ground=60.0):
    """A picture with nothing but a cross on it: its middle, half its width and its strokes' width, drawn sixteen points to a pixel."""
    y, x = (np.mgrid[:4 * size[0], :4 * size[1]].astype(np.float32) + 0.5) / 4
    x, y = x - at[0] - 0.5, y - at[1] - 0.5
    on = (np.minimum(abs(x - y), abs(x + y)) < wide / 2 * 2 ** 0.5) & (np.maximum(abs(x), abs(y)) <= half)
    return (ground + (light - ground) * on.reshape(size[0], 4, size[1], 4).mean((1, 3))).astype(np.uint8)


def check_page():
    # As the official app's page stands in a film: the text from 313 on at 498, 37.25 from line to line; over it the player's line, the title in two
    # lines, its area, and the cross. (Read as Windows does: a part of the picture gives what stands in it, by its own corner.)
    P, first, left = 37.25, 313.0, 498.0
    text = [vr.Line(f'line {k} of what is said', left + k % 2, first + k * P, left + 260, first + k * P + 19) for k in range(9)]
    area, one, two = vr.Line('Hyrule', left + 1, 103, 570, 116), vr.Line('A Title in', left + 2, 125, 700, 149), vr.Line('Two Lines', left + 1, 153, 690, 177)
    player = vr.Line('||||', left - 3, first - 1.8 * P, left + 250, first - 1.8 * P + 37)
    pic = crossed((left, 14.5), 7.2, 2.5)
    asked = []

    def page(*there, pic=pic, small=()):
        def lines(gray, tag, k=1.0):
            asked.append(round(k, 2))
            # (its part of the picture begins one line distance beside the text)
            dx = int(left - P) if k != 1.0 else 0
            return [t._replace(x0=t.x0 - dx, x1=t.x1 - dx) for t in there if t.y1 <= gray.shape[0] and (k != 1.0 or t not in small)]
        with patched(vr, lines=lines):
            return vr.page(pic, 'en-US')
    at, said, over = page(area, one, two, player, *text, small=(area,))
    check('the page: the text, its line distance and its first line', (at['left'], round(at['pitch'], 2), at['first']) == (left, P, first) and said == text, at)
    check('... the area and the title over it, where they are in the whole picture, not the player\'s line; read in a part of their own, larger', [[round(v) for v in o] for o in at['over']] == [[round(v) for v in t[1:]] for t in (area, one, two)]
          and [t.text for t in over] == ['Hyrule', 'A Title in', 'Two Lines'] and asked == [1.0, round(74 / P, 2)], (at['over'], asked))
    x, y, like = at['cross']
    check('... and the cross', abs(x - left) < 0.7 and abs(y - 14.5) < 0.7 and like > 0.85, at['cross'])
    # A speck beside a line, read as its beginning: there the column of lines ends, and the longer half was taken for the text (six pages of 480).
    odd = [t._replace(x0=left - 18) if k == 3 else t for k, t in enumerate(text)]
    got = page(one, two, player, *odd)[0]['first'], page(one, two, player, *odd[:2], *odd[3:])[0]['first'], page(one, two, player, *(t for k, t in enumerate(odd) if k not in (1, 2)))[0]['first']
    check('the text\'s first line, where one after it was read with a speck beside it; and one of them not at all', got[:2] == (first, first), got)
    check('... two of them not: what stands over the gap is not taken for the text\'s', got[2] == first + 3 * P, got)
    # (the player's line is a step above the text on some pages: it is taller than a line of it)
    high = vr.Line('||||', left - 3, first - 2 * P, left + 250, first - 2 * P + 37)
    check('... nor is the player\'s line, where it stands two lines above', page(one, two, high, *text)[0]['first'] == first, page(one, two, high, *text)[0]['first'])
    check('no text in it: no page', page(area, one) is None and page() is None)

    got = vr.cross(crossed((1000.5, 60), 14, 4.9, size=(1200, 1400)), 1000.0, 72.0, 620.0), vr.cross(crossed((205, 11), 4.2, 1.6, size=(400, 500)), 204.0, 21.0, 180.0)
    check('a cross in a film twice as large, and in a small one', all(abs(g[0] - x) < 1.2 and abs(g[1] - y) < 1.2 and g[2] > 0.75 for g, (x, y) in zip(got, ((1000.5, 60), (205, 11)))), got)
    ys, xs = np.mgrid[:720, :1280]
    got = [vr.cross(p.astype(np.uint8), left, P, first) for p in (np.full((720, 1280), 60), 60 + 40 * np.sin(xs / 9) + 40 * np.sin(ys / 13), 200 * ((xs // 6) % 2))]
    check('none there: none is said to be, but for something that is a little like one', got[0] is None and all(g is None or 0.4 <= g[2] < 0.5 for g in got), got)
    check('... nor in a picture that has no room over the text', vr.cross(pic[:, :], left, P, 100.0) is None)


# ---- pictures drawn here, read by Windows itself

def drawn(lines, size=(1280, 720), px=26, at=(520, 230), font='Segoe UI', title='A Made-Up Title'):
    import clr
    clr.AddReference('System.Drawing')
    from System import Array, Byte
    from System.Drawing import Bitmap, Color, Font, FontStyle, Graphics, GraphicsUnit, Rectangle, SolidBrush
    from System.Drawing.Imaging import ImageLockMode, PixelFormat
    from System.Drawing.Text import TextRenderingHint
    from System.Runtime.InteropServices import Marshal
    bmp = Bitmap(*size)
    g = Graphics.FromImage(bmp)
    g.TextRenderingHint = TextRenderingHint.AntiAlias
    g.Clear(Color.FromArgb(38, 34, 28))
    ink = SolidBrush(Color.FromArgb(232, 228, 214))
    g.DrawString(title, Font(font, float(px * 1.15), FontStyle.Bold, GraphicsUnit.Pixel), ink, float(at[0]), float(at[1] - 3 * px))
    g.DrawString('9:41', Font(font, float(px * 0.7), FontStyle.Regular, GraphicsUnit.Pixel), ink, float(at[0] + 330), 20.0)
    for k, s in enumerate(lines):
        g.DrawString(s, Font(font, float(px), FontStyle.Regular, GraphicsUnit.Pixel), ink, float(at[0]), float(at[1] + k * px * 1.6))
    d = bmp.LockBits(Rectangle(0, 0, *size), ImageLockMode.ReadOnly, PixelFormat.Format24bppRgb)
    raw = Array.CreateInstance(Byte, d.Stride * size[1])
    Marshal.Copy(d.Scan0, raw, 0, raw.Length)
    bmp.UnlockBits(d)
    return np.frombuffer(bytes(raw), np.uint8).reshape(size[1], d.Stride)[:, :3 * size[0]].reshape(size[1], size[0], 3).mean(2).astype(np.uint8)


def check_windows():
    tag = next((x for x in vr.languages() if x.lower().startswith('en')), None)
    if tag is None:
        print('not checked: Windows has no English text recognition here' + (f' ({vr.MISSING})' if vr.MISSING else ''))
        return
    got = {}

    def one(name, *pictures):
        w = vr.Words('zelda-1', tag)
        for p in pictures:
            w.add(p)
        w.finish()
        got[name] = w
    jobs = [('large', drawn(LINES)), ('small', drawn(LINES, size=(854, 480), px=16, at=(340, 130))),
            ('scrolled', drawn(LINES[:5], px=30, at=(400, 300)), drawn(LINES[3:], px=30, at=(400, 250)))]
    ts = [threading.Thread(target=one, args=j) for j in jobs]             # (all at once, as the page asks)
    for t in ts:
        t.start()
    for t in ts:
        t.join(60)
    for name in ('large', 'small', 'scrolled'):
        w = got.get(name)
        check(f'Windows reads a drawn picture ({name}): right to the letter', w and w.exact and w.text == WHOLE, w and w.text)
    titles = [x.text for x in vr.lines(jobs[0][1], tag)]
    check('... and the title over it', 'A Made-Up Title' in titles, titles)
    # Made larger than this Windows takes: only as large as it does, and its lines stand where they are in the picture itself.
    sizes, real = [], vr._recognized

    def seen(bitmap, tag):
        sizes.append((bitmap.pixel_width, bitmap.pixel_height))
        return real(bitmap, tag)
    with patched(vr, _recognized=seen, largest=lambda: 2600):
        small, large = (next((x for x in vr.lines(jobs[0][1], tag, k) if x.text == 'A Made-Up Title'), None) for k in (1.0, 3.0))
    check('a picture no larger than this Windows reads', sizes == [(1280, 720), (2600, 1462)] and small and large and max(abs(a - b) for a, b in zip(small[1:], large[1:])) < 4, (sizes, small, large))


with patched(voicematch, _file=lambda: CODES):
    check_put_together()
    check_scrolled()
    check_slips()
    check_page()
    check_windows()
done()
