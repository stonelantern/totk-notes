"""Telling a voice memory by its sound, and whether its words are exactly right (1.5.0; docs/RESEARCH.md "Voice memories",
"The player's own recording"). The app ships neither: voice_prints.json holds, for each memory's English recording, how loud it
is ten times a second in 16 steps (its print: nothing can be heard or read out of it), and one code made from its whole text
(code: nothing can be read out of that either; it only says whether a text the player's own recording gave is the right one).

  find(files)          which memories are in these sounds, and where
  steps(id)            a memory's print, for what is wrong with a sound of it (voicecheck.py)
  exact(id, text)      whether this is a memory's text, letter by letter
Made by spike/voice_prints.py."""
import functools
import hashlib
import json
import os
import re
import unicodedata

import numpy as np

import voicememories

HERE = os.path.dirname(os.path.abspath(__file__))
PRINTS = os.path.join(HERE, 'voice_prints.json')

# ---- by its sound

STEP = 0.02                       # seconds between two levels the page sends
PER = 5                           # levels to a step of a print (0.1 s)
DECIBELS = 3                      # to a step of a print's loudness
DEEP = 60                         # what lies further under a sound's loudest moment counts as this far under it
ROOM = 2.0                        # seconds of silence round each sound: it may begin a little late or end a little early
# How alike a place must be to a print (the correlation of the two courses of loudness), and by how much more than to any other
# print. Measured on the 240 memories, 2026-12-23. A memory's own print: 0.98 at least; in 360 made bad on purpose 0.97 in a room with
# echo and hiss, 0.87 in a far one, 0.98 squeezed to 8 kbit/s, 0.73 with music as loud as the voice. Another's at the same place: 0.70 at
# most, and 0.26 behind; anywhere along the whole 84 minutes 0.74. Speech that is no memory (these played backwards, and with their
# breaths shuffled, 340 minutes): five places from 0.73 to 0.76. So from SURE on it is the memory, and under it perhaps: the page
# looks for its title in the picture then, or asks (docs/RESEARCH.md "The player's own recording").
ALIKE, AHEAD, SURE = 0.73, 0.1, 0.8


@functools.cache
def _file():
    with open(PRINTS, encoding='utf-8') as f:
        rows = json.load(f)['memories']
    return {voicememories.ident(who, no): (np.array([int(c, 16) for c in loud], float), code_) for who, no, loud, code_ in rows}


def ids():
    """Every memory that has a print."""
    return list(_file())


def steps(id_):
    """A memory's print: how loud its English recording is each tenth of a second, 15 the loudest (printed)."""
    return _file()[id_][0]


def course(levels):
    """The loudness of each tenth of a second, in decibels, every STEP from the first on. levels: bytes, one each STEP, in half
    decibels under the loudest a sound can be (the page's voiceLevelText)."""
    power = 10 ** (np.frombuffer(levels, np.uint8) / -20.0)
    if len(power) < PER:
        return np.zeros(0)
    total = np.concatenate([[0], np.cumsum(power)])
    return 10 * np.log10(np.maximum((total[PER:] - total[:-PER]) / PER, 1e-13))


def printed(levels):
    """A print: the course's steps, ten a second, 15 the loudest and 0 all that is 45 decibels under it or more."""
    loud = course(levels)[::PER]
    return np.clip(np.round((loud - loud.max() + 15 * DECIBELS) / DECIBELS), 0, 15)


def _alike(line, prints):
    """For each print, how alike each place of the line (a course) is to it: (its id, an array over the line's places)."""
    rows = [line[s::PER] for s in range(PER)]
    size = 1 << int(np.ceil(np.log2(len(rows[0]) + max(map(len, prints.values())))))
    waves = [np.fft.rfft(r, size) for r in rows]
    sums = [(np.concatenate([[0], np.cumsum(r)]), np.concatenate([[0], np.cumsum(r * r)])) for r in rows]
    for id_, p in prints.items():
        q, n, out = p - p.mean(), len(p), np.zeros(len(line))
        wave, long = np.conj(np.fft.rfft(q, size)), np.sqrt((q * q).sum())
        for s, (w, (one, two)) in enumerate(zip(waves, sums)):
            k = len(rows[s]) - n + 1
            if k <= 0:
                continue
            var = two[n:] - two[:-n] - (one[n:] - one[:-n]) ** 2 / n
            # (where it hardly moves, a decibel at most, there is nothing to compare)
            out[s:s + PER * k:PER] = np.where(var > n, np.fft.irfft(w * wave, size)[:k] / (long * np.sqrt(np.maximum(var, 1e-9))), 0)
        yield id_, out


def find(files):
    """Which memories these sounds hold: for each, [{'id', 'from', 'to' (seconds in it), 'like', 'sure' (SURE), 'again': whether the
    same memory is also somewhere else, more alike there}], in their order. files: each one's levels (course). All are looked through as one long
    line, so that hundreds of short ones take no longer than one long one."""
    prints = {i: p for i, (p, _) in _file().items()}
    room, line, starts = round(ROOM / STEP), [], []
    at = 0
    for levels in files:
        loud = course(levels)
        low = loud.max() - DEEP if len(loud) else 0.0
        starts.append((at + room, len(levels) if len(loud) else 0))
        line.append(np.concatenate([np.full(room, low), np.maximum(loud, low)]))
        at += room + len(loud)
    if not files or not any(n for _, n in starts):
        return [[] for _ in files]
    line = np.concatenate([*line, np.full(room, line[-1][0])])
    # Every place that is like enough to a print, then the most alike first: a place goes to one memory.
    places = []
    for id_, like in _alike(line, prints):
        ok = np.flatnonzero(like >= ALIKE - AHEAD)
        for run in np.split(ok, np.flatnonzero(np.diff(ok) > 1 / STEP) + 1) if len(ok) else ():
            k = int(run[like[run].argmax()])
            places.append((float(like[k]), k, len(prints[id_]) * PER, id_))
    places.sort(reverse=True)
    taken, out, seen = [], [[] for _ in files], set()
    for like, k, n, id_ in places:
        over = [t for t in taken if min(k + n, t[1] + t[2]) - max(k, t[1]) > 0.25 * min(n, t[2])]
        if like >= ALIKE and not over:
            taken.append((like, k, n, id_, []))
        for t in over:
            t[4].append(like)                     # (what else is like that place: how sure it is)
    for like, k, n, id_, others in sorted(taken, reverse=True):
        if others and like - max(others) < AHEAD:
            continue
        f = max(i for i, (a, _) in enumerate(starts) if a - room <= k + n // 2)
        a, long = starts[f]
        out[f].append({'id': id_, 'from': round(max(0, k - a) * STEP, 2), 'to': round(min(long, k - a + n) * STEP, 2), 'like': round(like, 3),
                       'sure': like >= SURE, 'again': id_ in seen})
        seen.add(id_)
    return [sorted(rows, key=lambda r: r['from']) for rows in out]


# ---- by its words

def plain(text):
    """A text as it is compared: one kind of apostrophe, quotation mark and dash, dots for an ellipsis, single spaces."""
    text = unicodedata.normalize('NFC', text)
    for signs, one in (('‘’‛ʼ´`', "'"), ('“”„‟«»', '"'), ('―', '—'), ('‐‑', '-')):
        text = re.sub(f'[{signs}]', one, text)
    return ' '.join(text.replace('…', '...').split())


def code(id_, text):
    """The code of a memory's whole text. Slow on purpose (a tenth of a second and 32 MB, as for a password): from the code nobody
    gets to the text but by trying whole texts one by one. (A space beside a dash does not count: where a line ends with the dash
    nothing shows whether there is one.)"""
    return hashlib.scrypt(re.sub(' ?([—-]) ?', r'\1', plain(text)).encode(), salt=f'TotK Notes, voice memory {id_}'.encode(), n=1 << 15, r=8, p=1, maxmem=1 << 26, dklen=8).hex()


def coded(id_):
    return id_ in _file()


def exact(id_, text):
    """Whether text is what the memory says, letter by letter and sign by sign (its English text: there is no code of others)."""
    return coded(id_) and code(id_, text) in _file()[id_][1].split()
