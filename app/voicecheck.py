"""What is wrong with a voice memory the player has brought in, and where, so that they can put it right by hand (1.5.0;
docs/RESEARCH.md "Voice memories", "What is wrong with a sound, and where"). A sound is compared, along its whole length, with how
loud the memory's English recording is (its print, voicematch.py); a text's words with those the game's own texts use.

  compare(id, levels)      (what is wrong with a memory's sound, where in it the memory is)
  find(files)              which memories are in these sounds, those too that are not there whole
  doubts(text)             the words of a text that were most likely misread
  english(text)            whether a text is in English at all, the one language of which all this can be told

What can be wrong, each as [kind, at, long], in seconds of the sound:
  start, end    its first or last `long` seconds are missing
  skip          `long` seconds of it are missing at `at`
  gap           it stops for so long and then goes on
  gone          so long nothing is heard where the memory speaks
  more          so long something else is heard: a chime, music, someone else
  other         it is not this memory, or hardly anything of it

Measured with the 240 memories (2026-12-24, and again 2026-12-28 with a second recording, a phone's, that stutters). Nothing is said of any of
the 480 in the two; nor of the first one's in seven kinds (as it is, very quiet, in a room with echo and hiss, in a far one, its loudness
levelled out, with music 20 and 10 dB under the voice), 1,680. Of 120 made bad on purpose, each kind of damage at a place of its own: half
a second to five missing at the start or the end, or a stop of half a second to two, told in 119 or 120; half a second or a second of
silence in 118 and 119; as much skipped in 117 and 118, the others being a word from an end, where all up to it counts as missing; a chime
of 1.5 s as loud as the voice in 103, twice as loud in all, one of 0.7 s in 33 (over the voice it hardly changes how loud it is). All
at their place, to a tenth of a second.
`find`: all 240 surely in either; 1,200 made bad in fifteen ways (a half or a third of one, seconds missing, skipped or silent, stops), eight
in a recording: 1,170 known surely, 17 perhaps, none taken for another. Of 160 minutes of speech that is no memory one place was taken for
one surely, and four perhaps."""
import functools
import re

import numpy as np

import appstate
import voicematch

STEP, PER = voicematch.STEP, voicematch.PER

# ---- the print laid along the sound

# What the way through both costs: a step of the print whose place in the sound is CAP decibels or more off counts 1; one left out, as
# the sound has nothing of it, LEFT; each break in the sound (a piece missing or in it that is not the memory's) JUMP, which is
# more than any few steps that happen to fit elsewhere could save; and each level of the sound passed over next to nothing.
CAP, LEFT, JUMP, PASSED = 12.0, 0.3, 4.0, 0.004
FLOOR = 1                         # up to this step a print says only "this quiet, or more so"
VOICE = 8                         # from this one on someone speaks
FAR = 1e9


def _off(heard, want, deep):
    """What it costs that a step of the print is heard this loud."""
    return np.minimum(np.where(deep, np.maximum(heard - want, 0), np.abs(heard - want)), CAP) / CAP


def _least(x):
    """For each place the least there is in x up to it, with what was passed over since (PASSED), and where that is."""
    k = np.arange(len(x))
    y = x - PASSED * k
    least = np.minimum.accumulate(y)
    return least + PASSED * k, np.maximum.accumulate(np.where(y <= least, k, 0))


def laid(line, want, deep):
    """Where in the sound the print's steps are: [(the first step, its place in the line, how many follow it without a break)], in
    their order, and forwards only. line: how loud the sound is (voicematch.course), want: how loud each step should be, deep: the steps
    that may be quieter than that. The cheapest way, found step by step: at each place either on from the last step, or after a piece
    of the print left out (gone), or after a piece of the sound passed over, or it begins here."""
    n, size = len(want), len(line)
    how, came = np.zeros((n, size), np.int8), np.zeros((n, size), np.int32)
    begun = np.zeros((n, size), bool)                  # (in what is left out: whether it began with this step)
    places, off = np.arange(size), _off(line[None, :], want[:, None], deep[:, None])
    on, gone = off[0].copy(), np.full(size, FAR)
    how[0] = 3
    early = np.where(places < PER, 0, JUMP)            # (the print's first steps are missing: the sound begins with a later one, or something else is before it)
    late = np.where(places >= size - 2 * PER, 0, JUMP)
    best = FAR, 0, 0
    for t in range(1, n + 1):
        end = on + LEFT * (n - t) + (0 if t == n else late)
        k = int(end.argmin())
        if end[k] < best[0]:
            best = float(end[k]), t - 1, k
        if t == n:
            break
        ways, where = np.full((4, size), FAR), np.zeros((4, size), np.int32)
        ways[0, PER:], where[0, PER:] = on[:-PER], places[:-PER]
        for way, x, cost, near in (1, gone, 0, PER - 2), (2, on, JUMP, PER + 1):
            least, at = _least(x)
            ways[way, near:], where[way, near:] = least[:-near] + cost, at[:-near]
        ways[3] = LEFT * t + early
        how[t] = way = ways.argmin(0)
        came[t] = where[way, places]
        first, more = on + JUMP + LEFT, gone + LEFT
        begun[t] = first < more
        gone = np.minimum(first, more)
        on = off[t] + ways[way, places]
    _, t, k = best
    out, last = [], t
    while True:                       # (the way back)
        way = how[t, k]
        if way == 0:
            t, k = t - 1, k - PER
            continue
        out.append((int(t), int(k), int(last - t + 1)))
        if way == 3:
            return out[::-1]
        t, k = t - 1, came[t, k]
        if way == 1:
            while not begun[t, k]:
                t -= 1
            t -= 1
        last = t


# A phone's recording stutters: its sound stops for a moment in the middle of a word and is late by as much, and a pause after it is
# shorter, so that it is right again. A real one of all 240 (2026-12-28) did so in most: 0.07 s late or early within a memory, 0.16 in
# one of ten, 0.4 at most, for some seconds at a time. Nothing of the memory is missing there, and its steps are followed to where they
# are: up to WANDER from their place, each change costing SLIP. (At 1.5, memories made to stutter five times as often gave 21 false alarms in
# 240, at 1.0 seven; at 0.5 half a second of silence could be passed by for less: 44 of 120 told, against 118 from 0.75 on.)
WANDER, SLIP = 20, 1.0            # levels (0.4 s); steps that are wholly off


def followed(line, want, deep, k):
    """Where in the line each of these steps is, the first being at k or near it: the cheapest way along the sound, in which they may run
    late or early for a while."""
    away = np.arange(-WANDER, WANDER + 1)
    places = k + np.arange(len(want))[:, None] * PER + away
    off = _off(line[np.clip(places, 0, len(line) - 1)], want[:, None], deep[:, None])
    off[(places < 0) | (places >= len(line))] = 1
    cost, came = off[0] + SLIP * (away != 0), np.zeros(off.shape, np.int8)
    stay = np.arange(len(away))
    for t in range(1, len(want)):
        # (from any other place, but never back to what was heard already)
        near = np.minimum.accumulate(cost)
        at = np.maximum.accumulate(np.where(cost <= near, stay, 0))
        since = np.minimum(stay + PER - 1, len(away) - 1)
        moved = near[since] + SLIP
        came[t] = np.where(moved < cost, at[since], stay)
        cost = np.minimum(cost, moved) + off[t]
    out, j = np.zeros(len(want), int), int(cost.argmin())
    for t in range(len(want) - 1, -1, -1):
        out[t] = np.clip(places[t, j], 0, len(line) - 1)
        j = came[t, j]
    return out


WINDOW, FITS = 40, 0.8            # steps of a print, and how alike a place must be to them for the sound's loudness to be taken from it


def loudness(p, want, line):
    """How this sound's decibels go with the print's, (slope, gain): from the parts of it, WINDOW steps each, whose shape alone is found
    in the sound (a recording is louder or quieter as a whole, and one whose loudness was levelled out has less between loud and
    soft). None where no part is found: it is not this memory."""
    n, size = len(p), min(WINDOW, len(p), len(line) // PER - 1)
    x, y = [], []
    for a in sorted({*range(0, n - size + 1, 10), n - size}) if size >= 15 else ():
        q = want[a:a + size] - want[a:a + size].mean()
        norm, best = np.sqrt((q * q).sum()), (0.0, 0)
        for shift in range(PER) if norm >= 20 else ():
            rows = np.lib.stride_tricks.sliding_window_view(line[shift::PER], size)
            mean = rows.mean(1)
            spread = np.maximum((rows * rows).mean(1) - mean * mean, 0) * size
            like = np.where(spread > 4 * size, rows @ q / (norm * np.sqrt(np.maximum(spread, 1e-9))), 0)
            k = int(like.argmax())
            if like[k] > best[0]:
                best = float(like[k]), shift + k * PER
        if best[0] >= FITS:
            spoken = p[a:a + size] >= 5
            x.append(want[a:a + size][spoken])
            y.append(line[best[1]:best[1] + size * PER:PER][spoken])
    if not x:
        return None
    x, y, slope = np.concatenate(x), np.concatenate(y), 1.0
    for _ in range(4):
        near = np.abs(y - slope * x - np.median(y - slope * x)) < 9
        if near.sum() < 10 or np.ptp(x[near]) < 6:
            break
        slope = float(np.clip(np.polyfit(x[near], y[near], 1)[0], 0.35, 1.1))
    return slope, float(np.median(y - slope * x))


def usual(steps, heard, bottom):
    """How loud this sound usually is at each of a print's 16 steps, by its own middle values, never less at a higher one: so an echo,
    a hiss or music under all of it is nothing out of the ordinary. bottom: what the lowest steps stand for at least."""
    at, level = [], []
    for step in range(16):
        same = np.abs(steps - step) <= (0 if (steps == step).sum() >= 8 else 1)
        if same.sum() >= 4:
            at.append(step)
            level.append(np.median(heard[same]))
    out = np.interp(np.arange(16), at, np.maximum.accumulate(level))
    out[:FLOOR + 1] = np.maximum(out[:FLOOR + 1], bottom)
    return np.maximum.accumulate(out)


# ---- what is wrong with it

# How far a sound strays from its usual loudness, in decibels, on the average over a second (upwards) or half a second (downwards), and
# 12 at most for each step. Of the 1,680 whole ones the most over any second was 3.1 up and 3.3 down; a chime as loud as the
# voice, 1.5 s long, gives 4.7 in the middle, and half a second of silence all of 12.
MORE, GONE = (10, 3.5), (5, 6.5)
SHOWN = 4                         # what strays less is not counted to such a stretch at its ends
HEARD = 3, 20.0                   # something else is heard only where so many steps are louder than they should be, and no further than so under the voice:
                                  # at the edges of a pause one or two are, by a few hundredths of a second
SHORT = 3                         # steps missing at an end that are told: a word's half
BREAK = 3.5                       # steps by which what is left out and what is passed over must differ to be a piece missing, or a stop (a phone's stutter: 2.7 at most, WANDER)
NEAR = 10                         # steps left out that are not taken for a silence yet, when it is asked whether an end is the memory's
HARDLY = 0.25                     # less of the memory than this share: it is another
MOST = 120.0                      # seconds that are looked at as they are (the longest memory has 35.7, and BESIDE is on both sides)


def stretches(off, size, least):
    """[(first step, the step after the last)]: where `off` is `least` or more on the average over `size` steps."""
    if len(off) < size:
        return []
    total = np.concatenate([[0], np.cumsum(off)])
    ok, out = np.flatnonzero((total[size:] - total[:-size]) / size >= least), []
    for run in np.split(ok, np.flatnonzero(np.diff(ok) > size) + 1) if len(ok) else ():
        some = off[run[0]:run[-1] + size]
        # (all of a stretch can stray by a little less than that, and still be too much on the average)
        shown = run[0] + np.flatnonzero(some >= (SHOWN if some.max() >= SHOWN else least))
        out.append((int(shown[0]), int(shown[-1]) + 1))
    return out


def _extra(one, two):
    """By how many steps the second piece lies later in the sound than it would if the memory went on from the first without a break."""
    return (two[1] - one[1]) / PER - (two[0] - one[0])


def _joined(pieces, near=None):
    """Pieces of a print laid along a sound, (the first step, its place, how many steps, what they save), with those made one between which as
    many steps are left out as there is sound passed over: the memory goes on at its place, whatever is heard there meanwhile. near: only
    where that is no more than so many steps."""
    out = []
    for a, k, n, saves in pieces:
        if out and abs(_extra(out[-1], (a, k))) < BREAK and (near is None or a - out[-1][0] - out[-1][2] <= near):
            a0, k0, _, saved = out[-1]
            out[-1] = a0, k0, a - a0 + n, saved + saves
        else:
            out.append((a, k, n, saves))
    return out


def compare(id_, levels, apart=0.0):
    """(what is wrong with this sound of a memory, [[kind, at, long], ...] by where it is, and where in it the memory begins and ends,
    [from, to]; None where it is not this memory). levels: how loud it is, as voicematch.course takes it. apart: what a piece at either end
    must save to be the memory's though there is a break between it and the rest: more than nothing where others' sound may be
    beside it."""
    p = voicematch.steps(id_)
    long, line = round(len(levels) * STEP, 1), voicematch.course(levels)
    none = [['other', 0.0, long]], None
    if long > MOST:                    # (first where in it the memory is: laid along hours, a print would take all the memory there is)
        there = max((f for f in find([levels])[0] if f['id'] == id_), key=lambda f: f['like'], default=None)
        if there is None:
            return none
        a, b = max(0.0, there['from'] - BESIDE), there['to'] + BESIDE
        wrong, place = compare(id_, levels[round(a / STEP):round(b / STEP)], apart)
        return ([[kind, round(at + a, 1), n] for kind, at, n in wrong], [round(s + a, 2) for s in place]) if place else none
    if len(line) < 2 * PER:
        return none
    line = np.maximum(line, line.max() - voicematch.DEEP)
    want = voicematch.DECIBELS * (p - 15.0)
    if (fit := loudness(p, want, line)) is None:
        return none
    slope, gain = fit
    want = np.maximum(slope * want + gain, np.percentile(line, 5))
    pieces = [(a, k, n, LEFT * n - _off(line[k:k + n * PER:PER], want[a:a + n], p[a:a + n] <= FLOOR).sum()) for a, k, n in laid(line, want, p <= FLOOR)]
    whole = _joined(pieces, NEAR)
    while apart and len(whole) > 1:
        # (one at its place after a silence has more to say for itself than one that is somewhere else)
        first, last = (w[3] - (apart / 2 if abs(_extra(*pair)) < BREAK else apart) for w, pair in ((whole[0], whole[:2]), (whole[-1], whole[-2:])))
        if min(first, last) >= 0:
            break
        whole.pop(0 if first < last else -1)
    whole = _joined(whole)
    out = [(k0 + n * PER, _extra((a0, k0, n, 0), (a, k, 0, 0)), k) for (a0, k0, n, _), (a, k, _, _) in zip(whole, whole[1:])]
    whole = [w[:3] for w in whole]
    at = np.concatenate([np.arange(count) + a for a, _, count in whole])
    if len(at) < HARDLY * len(p):
        return none
    places = np.concatenate([followed(line, want[a:a + count], p[a:a + count] <= FLOOR, k) for a, k, count in whole])
    heard, steps = line[places], p[at].astype(int)
    off = heard - usual(steps, heard, gain - 45 * slope)[steps]
    off = np.where((steps <= FLOOR) & (off < 0), 0, np.clip(off, -CAP, CAP))
    silent, voice, wrong = stretches(-off, *GONE), float(np.median(heard[steps >= VOICE])), []
    # What is silent right after a missing start, or right before a missing end, is missing with it.
    low, high = 0, len(at)
    if at[0] >= SHORT and silent and silent[0][0] < SHORT:
        low = silent.pop(0)[1]
    if len(p) - 1 - at[-1] >= SHORT and silent and silent[-1][1] > high - SHORT:
        high = silent.pop()[0]
    if low >= high:
        return none
    first, last = int(places[low]), int(min(places[high - 1] + PER, len(levels)))
    if at[low] >= SHORT:
        wrong.append(['start', first * STEP, at[low] * PER * STEP])
    if len(p) - 1 - at[high - 1] >= SHORT:
        wrong.append(['end', last * STEP, (len(p) - 1 - at[high - 1]) * PER * STEP])
    for k, extra, on in out:
        kind = 'skip' if extra < 0 else 'more' if np.percentile(line[k:max(k + 1, on)], 60) > voice - 15 else 'gap'
        wrong.append([kind, k * STEP, abs(extra) * PER * STEP])
    loud = (off >= SHOWN) & (heard >= voice - HEARD[1])
    for kind, some in ('more', [(x, y) for x, y in stretches(off, *MORE) if loud[x:y].sum() >= HEARD[0]]), ('gone', silent):
        wrong += [[kind, places[x] * STEP, (y - x) * PER * STEP] for x, y in some]
    return sorted(([kind, round(float(x), 1), round(float(n), 1)] for kind, x, n in wrong), key=lambda w: w[1]), [round(first * STEP, 2), round(last * STEP, 2)]


# ---- a memory that is not there whole

# voicematch.find knows a memory by its whole course, laid down in one piece: one that is cut off, or stops, or skips in between, is like
# its print in parts only. So where nothing was surely found, each window of each print (WINDOW steps, one every HOP) is looked for by
# its shape; where one fits, the print goes on from there both ways for as long as that saves anything over being left out (LEFT).
HOP = 10
TRY = 3.0                         # what saves less than this is not looked at any further
BESIDE = 10                       # seconds beside where the whole one would be that may be its own too: it may stop for that long
APART = 2.5                       # what a piece of it there must save to be taken for its own (compare)
# Both ends of a whole one are there: so many steps, and how far off at most on the average, in decibels, a stutter counted as what it
# costs (2026-12-28, two real recordings, one of them stuttering: under 3.0 in all of 466 whole ones; of 1,440 whose last or first two seconds
# were made another voice that goes on at once, none was under 3.2, two under 3.4).
END, ENDS = 20, 3.3
ROWS = 2000                       # places looked at in one go
# What a memory must save to be taken for it (KNOWN) or asked about (PERHAPS), and how much more than any other at that place (BEFORE).
KNOWN, PERHAPS, BEFORE = 8.0, 6.5, 2.0


@functools.cache
def _windows():
    """All prints side by side: (how loud each step should be, a row for each memory and what is past its end left at 0; how many steps each
    has; which are deep), then their windows: (their shapes, a row each; which memory's each is; the step it begins with), and the memories."""
    ids = voicematch.ids()
    prints = [voicematch.steps(i) for i in ids]
    long = np.array([len(p) for p in prints])
    want, deep = np.zeros((len(ids), long.max())), np.zeros((len(ids), long.max()), bool)
    shapes, whose, first = [], [], []
    for i, p in enumerate(prints):
        want[i, :len(p)], deep[i, :len(p)] = voicematch.DECIBELS * (p - 15.0), p <= FLOOR
        for a in sorted({*range(0, len(p) - WINDOW + 1, HOP), max(0, len(p) - WINDOW)}):
            q = want[i, a:a + WINDOW] - want[i, a:a + WINDOW].mean()
            if len(p) >= WINDOW and (norm := np.sqrt((q * q).sum())) >= 20:
                shapes.append(q / norm)
                whose.append(i)
                first.append(a)
    return want, long, deep, np.array(shapes, np.float32), np.array(whose), np.array(first), ids


def begun(line):
    """Which memories may be in this line in part: [(what it saves in one piece, the memory, from where to where that piece is in the line,
    where the whole one would begin)], the most first."""
    want, long, deep, shapes, whose, first, ids = _windows()
    where, which, likes = [], [], []
    for shift in range(PER):
        steps = line[shift::PER]
        if len(steps) < WINDOW:
            continue
        rows = np.lib.stride_tricks.sliding_window_view(steps, WINDOW)
        for b in range(0, len(rows), ROWS):
            x = rows[b:b + ROWS]
            mean = x.mean(1)
            spread = np.maximum((x * x).mean(1) - mean * mean, 0) * WINDOW
            moves = np.flatnonzero(spread > 4 * WINDOW)            # (where it hardly moves there is nothing to compare)
            like = ((x[moves] - mean[moves, None]) / np.sqrt(spread[moves])[:, None]).astype(np.float32) @ shapes.T
            k, j = np.nonzero(like >= FITS)
            where.append((b + moves[k]) * PER + shift)
            which.append(j)
            likes.append(like[k, j])
    if not where:
        return []
    where, which, likes = np.concatenate(where), np.concatenate(which), np.concatenate(likes)
    # Of the windows that say the same, the memory and the tenth of a second it would begin at, the one most like it.
    best = np.lexsort((-likes, (where - first[which] * PER) // PER, whose[which]))
    key = np.stack([whose[which], (where - first[which] * PER) // PER], 1)[best]
    best = best[np.concatenate([[True], (np.diff(key, axis=0) != 0).any(1)])] if len(best) else best
    out, t, w = [], np.arange(want.shape[1]), np.arange(WINDOW)
    for b in range(0, len(best), ROWS):
        at, j = where[best[b:b + ROWS]], which[best[b:b + ROWS]]
        i, begin = whose[j], at - first[j] * PER
        x, y = want[i[:, None], first[j][:, None] + w], line[at[:, None] + w * PER]
        mx, my = x.mean(1), y.mean(1)
        slope = np.clip(((x - mx[:, None]) * (y - my[:, None])).mean(1) / x.var(1), 0.35, 1.1)
        place = begin[:, None] + t * PER
        there = (place >= 0) & (place < len(line)) & (t < long[i][:, None])
        off = _off(line[np.clip(place, 0, len(line) - 1)], slope[:, None] * want[i] + (my - slope * mx)[:, None], deep[i])
        total = np.cumsum(np.where(there, LEFT - off, 0), axis=1)
        over = total - np.minimum(np.minimum.accumulate(total, axis=1), 0)
        saved, end = over.max(1), over.argmax(1)
        for k in np.flatnonzero(saved >= TRY):
            before = np.concatenate([[0], total[k, :end[k] + 1]])
            out.append((float(saved[k]), ids[i[k]], int(begin[k] + before.argmin() * PER), int(begin[k] + (end[k] + 1) * PER), int(begin[k])))
    return sorted(out, reverse=True)


def find(files):
    """Which memories these sounds hold (voicematch.find), with those of which only a part is there, or that stop or skip in between: their
    'like' is less than that of any whole one, the less of them is there the less. What is wrong with each `compare` tells."""
    out = []
    for levels, found in zip(files, voicematch.find(files)):
        line, some = voicematch.course(levels), []
        whole = [f for f in found if f['sure'] and _whole(line, f)]
        ends = [0, *(round(x / STEP) for f in whole for x in (f['from'], f['to'])), len(levels)]
        for a, b in zip(ends[::2], ends[1::2]):
            if b - a > WINDOW * PER:
                some += _parts(levels[a:b], a * STEP)
        out.append(sorted([*whole, *some, *(f for f in found if f not in whole and not any(over(f, p) for p in some))], key=lambda f: f['from']))
    seen = {}
    for f in sorted((f for rows in out for f in rows), key=lambda f: -f['like']):
        f['again'] = f['id'] in seen
        seen[f['id']] = True
    return out


def _whole(line, f):
    """Whether both ends of a memory are where its whole course was found (voicematch.find): of one whose end is missing that runs on into
    whatever comes next."""
    p = voicematch.steps(f['id'])
    begin = round(f['to'] / STEP) - len(p) * PER if f['from'] == 0 else round(f['from'] / STEP)
    if begin < 0 or begin + (len(p) - 1) * PER >= len(line):
        return False
    heard, loud, slope = line[begin:begin + len(p) * PER:PER], voicematch.DECIBELS * (p - 15.0), 1.0
    for _ in range(2):                 # (and once more with as much between loud and soft as this sound has: `loudness`)
        want = np.maximum(slope * loud + np.median((heard - slope * loud)[p >= VOICE]), np.percentile(heard, 5))
        at = followed(line, want, p <= FLOOR, begin)
        off = CAP * (_off(line[at], want, p <= FLOOR) + SLIP * (np.diff(at, prepend=begin - PER) != PER))
        if max(off[:END].mean(), off[-END:].mean()) < ENDS:
            return True
        heard, spoken = line[at], p >= 5
        slope = float(np.clip(np.polyfit(loud[spoken], heard[spoken], 1)[0], 0.35, 1.1))
    return False


def over(f, g):
    """Whether two stretches, each with its 'from' and 'to', have a good part in common: a quarter of the shorter one."""
    return min(f['to'], g['to']) - max(f['from'], g['from']) > 0.25 * min(f['to'] - f['from'], g['to'] - g['from'])


def _parts(levels, since):
    """The memories of which something is in a stretch of sound where no whole one is, as `find` gives them. since: where the stretch begins."""
    line, beside = voicematch.course(levels), round(BESIDE / STEP)
    rows = [{'saved': saved, 'id': id_, 'from': a, 'to': b, 'begin': begin, 'end': begin + len(voicematch.steps(id_)) * PER}
            for saved, id_, a, b, begin in begun(np.maximum(line, line.max() - voicematch.DEEP))]
    known = []
    for row in rows:
        if row['saved'] < PERHAPS or any(over(row, k) or k['id'] == row['id'] and row['from'] < k['end'] + beside and row['to'] > k['begin'] - beside for k in known):
            continue
        if max((r['saved'] for r in rows if r['id'] != row['id'] and over(r, row)), default=0) <= row['saved'] - BEFORE:
            known.append(row)
    out = []
    for row in known:
        # (all that may be of it, up to what is surely another's: of those looked at before, which save more, all their part)
        others = [k for k in known if k is not row]
        a = max([0, row['begin'] - beside, *(k['to'] for k in others if k['to'] <= row['from'] + PER)])
        b = min([len(levels), row['end'] + beside, *(k['from'] for k in others if k['from'] >= row['to'] - PER)])
        wrong, place = compare(row['id'], levels[a:b], APART)
        if place is None:
            a, b = row['from'], row['to']
            wrong, place = compare(row['id'], levels[a:b], APART)
        if place is None:
            continue
        row['from'], row['to'] = min(row['from'], a + round(place[0] / STEP)), max(row['to'], a + round(place[1] / STEP))
        gone = sum(n for kind, _, n in wrong if kind in ('start', 'end', 'skip')) / ((row['end'] - row['begin']) * STEP)
        out.append({'id': row['id'], 'from': round(since + a * STEP + place[0], 2), 'to': round(since + a * STEP + place[1], 2),
                    'like': round(voicematch.ALIKE * max(0.0, 1 - gone), 3), 'sure': row['saved'] >= KNOWN})
    return out


# ---- and with its words

MOST_DOUBTS = 12
# Of a text's words the game's own English texts have at least so many: of each of the 240 memories' 0.91 or more, of the game's texts in
# seven other languages (200 of each) 0.59 at most. Measured 2026-12-24.
ENGLISH = 0.75
# What Windows' text recognition takes for something else, each both ways.
SWAPS = [('h', 'b'), ('l', 'i'), ('l', '1'), ('i', '1'), ('o', '0'), ('rn', 'm'), ('e', 'c'), ('t', 'f'), ('t', 'l'), ('t', 'r'), ('a', 'o'), ('n', 'u'), ('s', 'a'), ('g', 'q'), ('v', 'y'), ('cl', 'd'), ('ri', 'n'), ('vv', 'w'), ('s', '5'), ('g', '9'), ('b', '8')]


@functools.cache
def _read(game):
    """Every word of the game's English texts, lower case (game: whose they are; another folder's are read anew)."""
    import totkfmt as t
    romfs = appstate.TILES.r if appstate.TILES else t.RomFS()
    text = ' '.join(s for name, b in t.sarc_files(romfs.read('Mals/USen.Product.142.sarc.zs')).items() if name.endswith('.msbt') for s in t.msbt(b).values() if isinstance(s, str))
    return frozenset(_words(text.casefold()))


_UNREAD = set()                     # whose texts could not be read, and why: said in the log once, not for each memory's words


def _known():
    """The words of the game's English texts, or None where they are not at hand (another version's files, or none yet)."""
    game = None
    try:
        game = appstate.game_root()
        return _read(game)
    except Exception as e:
        why = game, type(e), str(e)
        if why not in _UNREAD:
            _UNREAD.add(why)
            import applog
            applog.note("the game's words, for a memory's text", e)
        return None


def _words(text):
    return re.findall(r"[^\W\d_]+(?:'[^\W\d_]+)*", voicematch.plain(text))


def english(text):
    """Whether a text is in English; None where the game's words are not at hand."""
    words = _words(text.casefold())
    if not words or (known := _known()) is None:
        return None
    return sum(w in known for w in words) >= ENGLISH * len(words)


def doubts(text):
    """The words in an English text that the game never uses in its own: where a letter was misread, that is mostly what comes of it
    ("tbe", "Hyru1e"). Those first and alone that are one letter from a word the game has; the memories have some words that are nowhere else in
    it. Only a hint of where to look: whether the text is right its code says (voicematch.exact), as a whole. Empty where the game's texts are
    not at hand."""
    if (known := _known()) is None:
        return []
    out, near = [], []
    for w in re.findall(r"[^\s—,.;:!?\"()]+", voicematch.plain(text)):
        w = w.strip("'-")
        odd = [x for x in re.findall(r"[^\W_]+(?:'[^\W_]+)*", w.casefold()) if not x.isdigit() and x not in known]
        if odd and w not in out:
            out.append(w)
            if any(x[:k] + b + x[k + len(a):] in known for x in odd for pair in SWAPS for a, b in (pair, pair[::-1]) for k in range(len(x)) if x.startswith(a, k)):
                near.append(w)
    return (near or out)[:MOST_DOUBTS]
