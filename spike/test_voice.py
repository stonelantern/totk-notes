"""Checks the voice memories' places and what finds them (app/voicememories.py): the shipped list against the two lists it was
made from, the sensor and the finds along made-up ways of Link's round made-up memories, the short cut that spares most
readings a look at every place against a plain look each time, and the player's file (kept, reset, damaged, moved on).
The distances are those measured on recordings of the official app (docs/RESEARCH.md "Voice memories"), not the module's.

  test_voice.py     runs every check; exit code 1 if one fails
"""
import contextlib
import ctypes
import json
import math
import os
import random
import threading
import time

from testkit import ROOT, check, done, patched, scratch
import appstate
import voicememories as vm

# Measured: found at 14.6 units, not at 15.0 or more (told apart to about half a unit); two pulses at 39, one at 47.
FOUND_AT, NOT_AT, TWO_AT, ONE_AT = 14.6, 15.5, 39.0, 47.0


# ---- the shipped list

def check_places():
    with open(vm.PLACES, encoding='utf-8') as f:
        d = json.load(f)
    rows = d['memories']
    numbers = {}
    for who, no, *_ in rows:
        numbers.setdefault(who, []).append(no)
    check('240 memories: 150 of Zelda, 35 of Rauru, 55 of Kohga, each number once', len(rows) == 240 and
          {w: sorted(n) for w, n in numbers.items()} == {'Zelda': list(range(1, 151)), 'Rauru': list(range(1, 36)), 'Kohga': list(range(1, 56))},
          {w: len(n) for w, n in numbers.items()})
    # Against the raw lists: x and north (-z) of each. Three have a slip in one of the two (voice_merge.SLIPS).
    raw = {}
    with open(os.path.join(ROOT, 'spike', 'voice_places.tsv'), encoding='utf-8') as f:
        for line in f:
            r = line.rstrip('\n').split('\t')
            if not line.startswith('#') and r[0] != 'narrator':
                raw[r[0], int(r[1])] = [(float(r[2]), float(r[3]), float(r[4])), (float(r[5]), float(r[6]), float(r[7]))]
    # What a memory is about, where that is one thing in the game's files (voice_subjects.tsv): its place is that thing's middle.
    about, twice = {}, []
    with open(os.path.join(ROOT, 'spike', 'voice_subjects.tsv'), encoding='utf-8') as f:
        for line in f:
            r = line.rstrip('\n').split('\t')
            if not line.startswith('#') and r[0] != 'narrator':
                twice += [r[:2]] if (r[0], int(r[1])) in about else []
                about[r[0], int(r[1])] = r[2:]
    check('what a memory is about: each of them known, and once', not twice and set(about) <= set(raw) and len(about) > 100
          and all(len(r) == 3 and r[0] in ('middle', 'origin', 'all', 'at', 'official') and r[2] for r in about.values()), (twice, set(about) - set(raw)))
    # (a guide's coordinates must lead to it: in the reach measured on the official app from the middle of the two lists, and within 15 of
    # either, straight)
    lost, steps = [], {}
    for who, no, (x, y, z), _ in rows:
        if (who, no) in about:
            a, b = raw[who, no]
            if math.hypot(a[0] - b[0], a[1] - b[1]) > 15:          # (one of the two has a slip: the other)
                a = b = min((a, b), key=lambda p: math.hypot(p[0] - x, p[1] + z))
            off = math.dist((x, y - 105.5, -z), [(a[0] + b[0]) / 2, (a[2] + b[2]) / 2, (a[1] + b[1]) / 2])
            if off > FOUND_AT:
                lost.append((who, no, round(off, 1)))
            off = max(math.dist((x, y - 105.5, -z), (p[0], p[2], p[1])) for p in (a, b))
            if off > 15:
                steps[who, no] = round(off, 1)
    check('who stands at the lists\' place finds each one that was moved', not lost, lost)
    check('... and who stands where either has it, but for the statue on the Zora\'s plaza: two steps short of it', steps == {('Zelda', 102): 16.8}, steps)
    at = {(who, no): pos for who, no, pos, _ in rows}
    told = [(k, r[1], at[k]) for k, r in about.items() if r[0] in ('at', 'official')]
    check('a place that is given is the one shipped', len(told) > 20 and all([float(v) for v in what.split()] == [p[0], p[2]] for _, what, p in told),
          [t for t in told if [float(v) for v in t[1].split()] != [t[2][0], t[2][2]]][:3])
    # Things whose own origin is their middle, as the game's files place them (Translate, x and z; read from them 2026-12-25).
    things = {('Zelda', 14): (-254.0, -426.0), ('Zelda', 102): (3305.35, -478.26), ('Zelda', 62): (-1288.22, 2220.73),
              ('Zelda', 130): (1775.91, 984.36), ('Zelda', 107): (3758.98, -418.15), ('Zelda', 70): (-279.6, 41.09),
              ('Zelda', 10): (-254.0, -1061.77), ('Zelda', 150): (431.66, -2110.99), ('Rauru', 4): (453.76, 636.06)}
    off = {k: round(math.hypot(at[k][0] - x, at[k][2] - z), 2) for k, (x, z) in things.items()}
    check('the fountain, the statues, the grave, Impa\'s house and the bell: each place at the thing itself', max(off.values()) < 1, off)
    far, high = [], []
    for who, no, (x, y, z), _ in rows:
        off = [math.hypot(x - a[0], -z - a[1]) for a in raw[who, no]]
        if max(off) > 8 and (who, no) not in about:
            far.append((who, no, round(min(off), 1)))
        # (the HUD's height is the ground's less about 105.5)
        if min(abs(y - 105.5 - a[2]) for a in raw[who, no]) > 8:
            high.append((who, no, y))
    check('each other place within 8 units of both lists, but where one of them has a slip: there of the other',
          sorted(f[:2] for f in far) == [('Zelda', 123)] and all(f[2] <= 8 for f in far), far)
    check('each height within 8 of a list\'s', not high, high)
    check('the sky\'s are high, the Depths\' below the ground', min(r[2][1] for r in rows if r[0] == 'Rauru') > 600
          and max(r[2][1] for r in rows if r[0] == 'Kohga') < 0)
    langs = len(d['languages'])
    check('a title in each of 15 languages', langs == 15 and d['languages'][0] == 'en'
          and all(len(r[3]) == langs and all(s.strip() for s in r[3]) for r in rows))
    owner, shared = {}, []
    for who, no, _, titles in rows:
        for s in set(titles):
            if owner.setdefault(s.casefold(), (who, no)) != (who, no):
                shared.append(s)
    check('no title is that of two memories (a file is told by it)', not shared, shared[:5])
    # The repository is public and may have the places, never what is told there.
    check('nothing but narrator, number, place, titles and areas', set(d) == {'about', 'languages', 'areas', 'memories'}
          and all(len(r) == 4 for r in rows) and max(len(s) for r in rows for s in r[3]) < 60)


def check_areas():
    # As the official app writes them under the title (read off its own pictures, at both ends of a few).
    want = {'zelda-1': 'Hyrule Castle', 'zelda-13': 'Hyrule Castle', 'zelda-14': 'Central Hyrule', 'zelda-62': 'Central Hyrule', 'zelda-89': 'Eldin',
            'zelda-147': 'Necluda', 'zelda-150': 'Great Hyrule Forest', 'rauru-13': 'Great Sky Island', 'rauru-14': 'Necluda Sky',
            'rauru-28': 'Central Hyrule Sky', 'rauru-29': 'Hebra Sky', 'kohga-19': 'Part One - The Fall', 'kohga-20': 'Part Two - Research',
            'kohga-55': 'Part Three - Search for the Magnificent One'}
    got = {m['id']: m['area'] for m in vm.Memories().public()['memories']}
    check('each has the area the official app writes', len(got) == 240 and all(got.values()) and {k: got[k] for k in want} == want,
          {k: got.get(k) for k in want if got.get(k) != want[k]})


# ---- made-up memories: far enough from each other that each case has one to do with

A = (1000.0, 200.0, 1000.0)
HIGH = (1000.0, 245.0, 1000.0)          # right above A, as Zelda 10 is above Zelda 9
B = (5000.0, 200.0, 1000.0)
C, D = (5000.0, 200.0, 3000.0), (5000.0, 200.0, 3040.0)
MADE = [['Zelda', 1, A], ['Zelda', 2, HIGH], ['Zelda', 3, B], ['Rauru', 1, C], ['Kohga', 1, D]]


@contextlib.contextmanager
def held_open(path, share=0):
    """The file opened as a program does that lets no other near it (share: 4, or rename it only); what it gives lets go of it."""
    k = ctypes.WinDLL('kernel32', use_last_error=True)
    k.CreateFileW.restype = ctypes.c_void_p
    h = [k.CreateFileW(ctypes.c_wchar_p(path), 0x80000000, share, None, 3, 0, None)]
    if h[0] in (None, ctypes.c_void_p(-1).value):
        raise OSError(ctypes.get_last_error(), 'the file could not be held')

    def let_go():
        while h:
            k.CloseHandle(ctypes.c_void_p(h.pop()))
    try:
        yield let_go
    finally:
        let_go()


class Walk:
    """A Memories of its own on the made-up places, told Link's positions on a made-up clock."""

    def __init__(self, on=True):
        self.m = vm.Memories()
        self.t = 100.0
        self.m.load()
        if on:
            self.m.set_on(True)

    def at(self, *pos, after=0.005, **more):
        self.t += after
        return self.m.note(tuple(pos), more.pop('where', 'MainField'), now=self.t, **more)[0]

    @property
    def found(self):
        return list(self.m.data['found'])


def beside(p, dx=0.0, dy=0.0, dz=0.0):
    return p[0] + dx, p[1] + dy, p[2] + dz


def check_found():
    w = Walk(on=False)
    check('the sensor off: nothing is found on the very place, and it says nothing', w.at(*B) is None and w.found == [], w.found)
    w = Walk()
    w.at(*beside(B, NOT_AT))
    check(f'at {NOT_AT} units: not found', w.found == [], w.found)
    before = w.m.ver
    w.at(*beside(B, FOUND_AT))
    check(f'at {FOUND_AT}: found, and the page is told by a new version', w.found == ['zelda-3'] and w.m.ver > before, w.found)
    check('when it was found is kept', abs(w.m.data['found']['zelda-3'] - time.time()) < 3)
    ver = w.m.ver
    w.at(*B)
    check('found once only', w.found == ['zelda-3'] and w.m.ver == ver)

    w = Walk()
    w.at(*beside(A, dy=-1.0))
    check('the height counts: under one 45 higher, only the near one is found', w.found == ['zelda-1'], w.found)
    w.at(*beside(HIGH, dy=-FOUND_AT))
    check('... and that one once Link is up there', w.found == ['zelda-1', 'zelda-2'], w.found)

    # Running past: neither reading is near, the way between them is.
    w = Walk()
    w.at(*beside(B, -28, dz=10))
    w.at(*beside(B, 27, dz=10))
    check('past it between two readings: found', w.found == ['zelda-3'], w.found)
    w = Walk()
    w.at(*beside(B, -28, dz=NOT_AT))
    w.at(*beside(B, 27, dz=NOT_AT))
    check(f'past it at {NOT_AT}: not', w.found == [], w.found)
    w = Walk()
    w.at(*beside(B, 0, dz=-40))
    w.at(*beside(B, 0, dz=-20))
    check('towards it but not there yet: not', w.found == [], w.found)
    w = Walk()
    w.at(*beside(B, -300))
    w.at(*beside(B, 300))
    check('a jump over it (a fast travel): not', w.found == [], w.found)
    w = Walk()
    w.at(*beside(B, -28, dz=10))
    w.at(*beside(B, 27, dz=10), after=5.0)
    check('after 5 s without a reading the way is not known: not', w.found == [], w.found)

    w = Walk()
    check('a loading screen up: not, and the sensor is silent', w.at(*B, loading=True) == 0 and w.found == [], w.found)
    w.at(*beside(B, -28, dz=10))
    w.at(*beside(B, 0), loading=True)
    w.at(*beside(B, 27, dz=10))
    check('no way is drawn across a loading screen', w.found == [], w.found)
    check('inside a shrine, whose places are its own: not', w.at(*B, where='Dungeon042') == 0 and w.found == [], w.found)
    check('no position: silent', w.m.note(None, None, now=w.t + 1)[0] == 0)
    w.at(*B, where=None)
    check('a game whose map name is not read: found', w.found == ['zelda-3'], w.found)

    w = Walk()
    w.at(*beside(C, dz=-NOT_AT))
    none = w.found
    w.at(*beside(D, dz=-10))
    check('two passed in one step: both', none == [] and w.found == ['rauru-1', 'kohga-1'], (none, w.found))
    w = Walk()
    w.at(*beside(B, -28, dz=10))
    w.m.set_on(False)
    w.at(*B)
    w.m.set_on(True)
    w.at(*beside(B, 27, dz=10))
    check('passed while the sensor was off, on again before the next reading: not', w.found == [], w.found)


def check_sensor():
    w = Walk()
    check('two pulses at 39 units', w.at(*beside(B, TWO_AT)) == 2)
    w = Walk()
    check('one at 47', w.at(*beside(B, ONE_AT)) == 1)
    check('silent far from all', w.at(*beside(B, 900)) == 0)
    # (ours, the app's: no recording shows where the single pulse ends)
    check('one pulse up to 200 units, silent beyond', Walk().at(*beside(B, 199)) == 1 and Walk().at(*beside(B, 201)) == 0)
    w = Walk()
    w.at(*beside(B, 30))
    w.at(*beside(B, 30), loading=True)
    check('after a loading screen, on the same spot: at once as before', w.at(*beside(B, 30)) == 2)
    # On the line between two steps it does not flutter: the step reached is kept until he is clearly out of it.
    w = Walk()
    says = []
    for k in range(40):
        says.append(w.at(*beside(B, 40.0 + (0.9 if k % 2 else -0.9))))
    check('to and fro over the line between one and two: no flutter', len(set(says)) == 1, says[:8])
    check('... and one again once he is out of it', w.at(*beside(B, ONE_AT)) == 1)
    w = Walk()
    w.at(*beside(B, FOUND_AT))
    check('silent once the one near is found', w.at(*beside(B, FOUND_AT - 1)) == 0)
    w.m.set_on(False)
    check('turned off: says nothing', w.at(*beside(A, 30)) is None)
    w.m.set_on(True)
    w.at(*beside(A, 30))
    check('turned on where he stands: at once', w.at(*beside(A, 30)) == 2)


def check_short_cut():
    """Between looks at every place Link goes as far as nothing can change: along random ways the answers are those of a
    plain look at every place at every reading, made here by the rule itself."""
    places = {f'{w.lower()}-{n}': p for w, n, p in MADE}
    rng = random.Random(5)
    w, near = Walk(), 0
    left, state, was, wrong = dict(places), 0, None, []
    pos = [4900.0, 200.0, 1000.0]
    goal = B
    looks = []
    real = vm.way_off
    with patched(vm, way_off=lambda p, a, b: looks.append(1) or real(p, a, b)):
        for k in range(20000):
            if k % 400 == 0:
                goal = rng.choice(list(places.values()))
                pos = [g + rng.uniform(-90, 90) for g in goal]
                was = None if was and math.dist(was, pos) > 60 else was
            pos = [x + (g - x) * 0.01 + rng.uniform(-1.5, 1.5) for x, g in zip(pos, goal)]
            got = w.at(*pos)
            # the rule: the way from the last position, unless he jumped
            a = was or pos
            for i, p in list(left.items()):
                ab = [q - o for o, q in zip(a, pos)]
                n = sum(c * c for c in ab)
                s = 0 if n == 0 else max(0, min(1, sum((q - o) * c for q, o, c in zip(p, a, ab)) / n))
                if math.dist(p, [o + s * c for o, c in zip(a, ab)]) <= 15.0:
                    del left[i]
            gap = min((math.dist(p, pos) for p in left.values()), default=math.inf)
            state = 2 if gap <= (42 if state == 2 else 40) else 1 if gap <= (202 if state else 200) else 0
            was = list(pos)
            near += state == 2
            if got != state or set(w.found) != set(places) - set(left):
                wrong.append((k, got, state, w.found, sorted(left)))
                break
            if not left:                              # (all found: from the start again)
                w.m.reset()
                left, state, was = dict(places), 0, None
                w.m.prev, w.m.state = None, 0
    check('20,000 readings along random ways: as a plain look at every place at each', not wrong and near > 1000, wrong or near)
    check('... with a look at every place at few of them', len(looks) < 20000 * len(places) / 4, len(looks))
    w = Walk()
    w.at(*beside(B, 30))
    with patched(vm, way_off=lambda *a: 1 / 0):
        for _ in range(1000):
            w.at(*beside(B, 30))
    check('standing still: none', True)


def check_file():
    f = appstate.VOICE_FILE
    w = Walk()
    w.at(*B)
    with open(f, encoding='utf-8') as g:
        kept = json.load(g)
    check('written at once: the switch and what is found', kept['on'] is True and list(kept['found']) == ['zelda-3'], kept)
    again = Walk(on=False)
    check('read again at the next start', again.m.data['on'] is True and again.found == ['zelda-3'], again.m.data)
    # What a later version of the app wrote beside these stays.
    kept['later'] = {'x': 1}
    with open(f, 'w', encoding='utf-8') as g:
        json.dump(kept, g)
    w = Walk()
    w.at(*A)
    with open(f, encoding='utf-8') as g:
        kept = json.load(g)
    check('what it does not know in the file is kept', kept.get('later') == {'x': 1} and set(kept['found']) == {'zelda-3', 'zelda-1'}, kept)
    w.m.data['sounds']['zelda-1'] = {'file': 'zelda-1.mp3', 'name': 'my private name.mp3', 'text': 'zelda-1.srt'}
    when = {m['id']: m['found'] for m in w.m.public()['memories']}
    check('the page is sent when each was found', abs(when['zelda-1'] - time.time()) < 3 and abs(when['zelda-3'] - time.time()) < 3 and when['zelda-2'] == 0, when)
    ver = w.m.ver
    w.m.reset()
    with open(f, encoding='utf-8') as g:
        kept = json.load(g)
    check('reset: none found, the sounds stay, the pages are told', kept['found'] == {} and list(kept['sounds']) == ['zelda-1'] and w.m.ver > ver, kept)
    pub = w.m.public()
    one = next(m for m in pub['memories'] if m['id'] == 'zelda-1')
    other = next(m for m in pub['memories'] if m['id'] == 'zelda-3')
    check('the page is sent: place, layer, title, found, and that it has a sound and words', len(pub['memories']) == 5 and pub['on'] is True
          and one == {'id': 'zelda-1', 'who': 'Zelda', 'no': 1, 'pos': list(A), 'layer': 'surface', 'title': 'Title Zelda 1', 'area': 'Area of Zelda',
                      'found': 0, 'sound': 1, 'words': 1}
          and 'sound' not in other, one)
    line = w.m.report()
    check('the report: one line of numbers, no name of a file of the player\'s', len(line) == 1 and '0 of 5 found' in line[0]
          and '1 with a sound' in line[0] and 'private' not in line[0], line)
    with open(f, 'w', encoding='utf-8') as g:
        json.dump({'v': 1, 'on': 0, 'found': {'zelda-1': 5, 'zelda-999': 6}, 'sounds': {'zelda-999': {'file': 'x'}, 'zelda-3': 'x', 'zelda-2': {'file': 7}}}, g)
    w = Walk(on=False)
    check('names of no memory, and what is no file of one, are left out', w.m.data['found'] == {'zelda-1': 5} and w.m.data['sounds'] == {}
          and w.m.data['on'] is False and '1 of 5 found, 0 with a sound' in w.m.report()[0], w.m.data)
    for bad in (b'{"on": tr', b'[1, 2]', b'\xff\xfe\x00', b'{"found": 5}'):
        with open(f, 'wb') as g:
            g.write(bad)
        w = Walk(on=False)
        aside = os.path.exists(f + '.unread')
        with open(f + '.unread', 'rb') as g:
            same = g.read() == bad
        check(f'a file that cannot be read ({bad[:12]!r}): set aside as it is, and the app starts afresh', aside and same and w.found == []
              and 'set aside' in w.m.report()[0], w.m.report())
        w.m.set_on(True)
        w.at(*A)
        check('... and goes on from there', w.found == ['zelda-1'])
        with open(f, 'wb') as g:
            g.write(b'damaged again')
        Walk(on=False)
        with open(f + '.unread', 'rb') as g, open(f + '.unread2', 'rb') as h:
            both = g.read() == bad and h.read() == b'damaged again'
        check('... a second one beside the first, not over it', both and vm.Memories.asides() == [os.path.basename(f) + n for n in ('.unread', '.unread2')], vm.Memories.asides())
        os.remove(f + '.unread')
        os.remove(f + '.unread2')

    # Held by another program at the start (a virus scanner, a backup): for a moment, and for longer. What the player found is
    # in it, whole: it is taken in as soon as it can be, and nothing is written over it, nor is it put away.
    whole = {'v': 1, 'on': True, 'found': {'zelda-3': 7}, 'sounds': {}}
    with open(f, 'w', encoding='utf-8') as g:
        json.dump(whole, g)
    with held_open(f) as let_go:
        threading.Timer(0.3, let_go).start()
        w = Walk(on=False)
    check('held for a moment: waited for, and read', w.found == ['zelda-3'] and w.m.data['on'] is True and vm.Memories.asides() == [], (w.m.data, vm.Memories.asides()))
    def refused(what):
        try:
            what()
        except OSError as e:
            return str(e)
    with patched(vm, RETRY=0.4):
        with held_open(f):
            t0 = time.perf_counter()
            w = Walk(on=False)
            took = time.perf_counter() - t0
            check('held for longer: the app goes on without it, after a second or so', w.found == [] and 0.5 < took < 3, took)
            check('... and the report and the page say so', 'could not be read yet (PermissionError)' in w.m.report()[0] and w.m.public()['held'] is True and w.m.public()['aside'] == [], w.m.report())
            ver = w.m.ver
            for what, do in {'switched on': lambda: w.m.set_on(True), 'started over': w.m.reset}.items():
                check(f'... {what} meanwhile: refused with why, nothing changed', 'another program' in (refused(do) or '') and not w.m.data['on'], w.m.data)
            t0, looks, real = time.perf_counter(), [], vm.Memories.text
            with patched(vm.Memories, text=staticmethod(lambda tries=20: looks.append(tries) or real(tries))):
                for _ in range(400):
                    w.at(*A)
                    time.sleep(0.002)
            took = time.perf_counter() - t0
            check('... the live readings do not wait for it, and tell the page of nothing', took < 1.6 and w.m.ver == ver, (took, w.m.ver - ver))
            check('... and only now and then look whether it is let go', 1 <= len(looks) <= took / 0.4 + 1 and set(looks) == {1}, (len(looks), took))
        with open(f, encoding='utf-8') as g:
            check('... it is as it was', json.load(g) == whole)
        time.sleep(0.45)
        w.at(0.0, 200.0, -3000.0)
        check('... let go: the next reading takes in all of it, and tells the pages', w.found == ['zelda-3'] and w.m.data['on'] is True and w.m.ver > ver
              and w.m.public()['held'] is False and vm.Memories.asides() == [], (w.m.data, vm.Memories.asides()))
        w.at(*A)
        with open(f, encoding='utf-8') as g:
            now = json.load(g)
        check('... and goes on from it', set(now['found']) == {'zelda-3', 'zelda-1'} and 'could not' not in w.m.report()[0], now)
        with open(f, 'w', encoding='utf-8') as g:
            json.dump(whole, g)
        with held_open(f):
            w = Walk(on=False)
        w.m.set_on(False)
        with open(f, encoding='utf-8') as g:
            now = json.load(g)
        check('... a change right after it is let go: made to what is in it', now['found'] == whole['found'] and now['on'] is False and w.found == ['zelda-3'], now)
        with held_open(f):
            w = Walk(on=False)
        os.remove(f)
        w.m.set_on(True)
        with open(f, encoding='utf-8') as g:
            check('... or removed by the player meanwhile: a new one is written', json.load(g)['on'] is True and vm.Memories.asides() == [])
        with open(f, 'w', encoding='utf-8') as g:
            json.dump(whole, g)
        with held_open(f, share=4):
            w = Walk(on=False)
            check('held by one that would let it be renamed: it is whole, and not set aside', w.m.public()['held'] is True and vm.Memories.asides() == [] and os.path.exists(f))
        # Broken, and open elsewhere so that it can be read but not renamed.
        with open(f, 'wb') as g:
            g.write(b'{"on": tr')
        with open(f, 'rb'):
            w = Walk(on=False)
            check('broken and held: nothing is written over it', refused(lambda: w.m.set_on(True)) and vm.Memories.asides() == [] and w.m.public()['held'] is True)
            with open(f, 'rb') as g:
                check('... it is as it was', g.read() == b'{"on": tr')
        w.m.set_on(True)
        check('... let go: set aside, and the page says so', vm.Memories.asides() == [os.path.basename(f) + '.unread'] == w.m.public()['aside'] and w.m.data['on'] is True and w.m.public()['held'] is False)
        os.remove(f + '.unread')
        os.remove(f)
        # Another program holds the file just when one is found.
        w = Walk()
        ver, tries = w.m.ver, []

        def held(path, data, tries_=20, **kw):
            tries.append(tries_)
            raise PermissionError('held')
        with patched(vm.t, write_json=held):
            w.at(*A)
            check('the file cannot be written just then: found all the same, and the pages are told', w.found == ['zelda-1'] and w.m.ver > ver, w.m.data)
            check('... the report says it is not in it yet', 'not in the file yet' in w.m.report()[0], w.m.report())
            ver = w.m.ver
            for _ in range(100):
                w.at(*A)
                time.sleep(0.01)
            check('... tried again now and then, without waiting for it, and no news to the pages', 2 <= len(tries) <= 5 and set(tries) == {1} and w.m.ver == ver, (tries, w.m.ver - ver))
        time.sleep(0.45)
        w.at(*A)
        with open(f, encoding='utf-8') as g:
            kept = json.load(g)
        with patched(vm.t, write_json=held):
            said = refused(lambda: w.m.set_on(False))
        check('the switch, while the file cannot be written: said, and it is as the player has it', said == 'held' and w.m.data['on'] is False, (said, w.m.data))
        time.sleep(0.45)
        w.at(*A)
        with open(f, encoding='utf-8') as g:
            check('... and written later too', json.load(g)['on'] is False)
        w.m.set_on(True)
        check('... and written once it can be, with nothing else found', set(kept['found']) == {'zelda-1'} and 'not in the file' not in w.m.report()[0], kept)


def check_trial():
    """The distances tried out by hand (web/voicereach.js): goes with them."""
    import updates
    here = [f for f in ('app/web/voicereach.js',) if os.path.exists(os.path.join(ROOT, f))]
    check('the trial of the distances is gone before 1.5.0 goes out', not here or tuple(map(int, updates.RELEASE.split('.'))) < (1, 5), here)
    w = Walk()
    check('nothing tried yet: the measured distances, and no circles', w.m.public().get('trial') == {'reach': [15, 40, 200], 'first': [15, 40, 200], 'shown': False}, w.m.public().get('trial'))
    ver = w.m.ver
    w.at(*beside(B, 120))
    w.m.set_trial({'reach': [20, 60, 100], 'shown': True})
    check('one pulse from 100 only: silent at 120 at once, with Link standing still', w.at(*beside(B, 120)) == 0 and w.m.ver > ver)
    w.at(*beside(B, 59))
    w.m.set_trial({'reach': [20, 58, 100], 'shown': True})
    check('a circle drawn in by a step from under him: one pulse at once, not held as when he steps out of it', w.at(*beside(B, 59)) == 1)
    w.m.set_trial({'reach': [20, 60, 100], 'shown': True})
    check('the report tells of it', 'other distances: 20, 60, 100' in w.m.report()[0], w.m.report())
    check('... one at 99, two at 59, found at 19 and not at 21', (w.at(*beside(B, 99)), w.at(*beside(B, 59)), w.at(*beside(B, 21)), w.found) == (1, 2, 2, [])
          and w.at(*beside(B, 19)) == 0 and w.found == ['zelda-3'], w.found)
    again = Walk(on=False).m
    check('kept for the next start', again.public()['trial'] == {'reach': [20, 60, 100], 'first': [15, 40, 200], 'shown': True}, again.public()['trial'])
    for bad in ({'reach': [30, 20, 200]}, {'reach': [15, 40]}, {'reach': [15, 40, 'x']}, {'reach': [float('nan'), 40, 200]}, {'reach': [15, 40, 1e9]}, {}):
        try:
            again.set_trial(bad)
            check('distances that cannot be are refused', False, bad)
        except ValueError:
            pass
    check('... and those before stay', again.reach() == [20, 60, 100])
    with patched(vm, TRIAL=False):
        w = Walk()
        w.m.reset()
        w.at(*beside(B, 19))
        check('the packaged program: none of it, and the measured distances', 'trial' not in w.m.public() and w.found == [] and w.at(*beside(B, 120)) == 1, w.found)
    with open(appstate.VOICE_FILE, encoding='utf-8') as g:
        kept = json.load(g)
    kept['trial'] = {'reach': 'x'}
    with open(appstate.VOICE_FILE, 'w', encoding='utf-8') as g:
        json.dump(kept, g)
    w = Walk(on=False)
    check('broken in the file: the measured ones, and nothing in the report', w.m.reach() == [15, 40, 200] and 'distances' not in w.m.report()[0], w.m.report())


def check_chimes():
    with patched(vm, _CHIMES={}):
        check('a chime of no such name: none, and nothing is kept of it', vm.chime('../x') is None and vm._CHIMES == {})
    noted = []
    import applog
    import types

    def gone(name):
        raise KeyError(name)
    with patched(appstate, TILES=types.SimpleNamespace(r=types.SimpleNamespace(raw=gone))), patched(vm, _CHIMES={}), \
            patched(applog, note=lambda what, e: noted.append(what)):
        check('a game without the sound: none (the page makes a tone), said once in the log', vm.chime('low') is None
              and vm.chime('low') is None and len(noted) == 1, noted)


check_places()
with scratch() as tmp:
    with patched(appstate, VOICE_FILE=os.path.join(tmp, 'none.json')):
        check_areas()
    made = os.path.join(tmp, 'places.json')
    with open(made, 'w', encoding='utf-8') as out:
        json.dump({'about': '', 'languages': ['en', 'de'], 'areas': {who: {'1': f'Area of {who}'} for who in ('Zelda', 'Rauru', 'Kohga')},
                   'memories': [[who, no, list(p), [f'Title {who} {no}', f'Titel {who} {no}']] for who, no, p in MADE]}, out)
    for part in (check_found, check_sensor, check_short_cut, check_file, check_trial, check_chimes):
        with patched(vm, PLACES=made), patched(appstate, VOICE_FILE=os.path.join(tmp, f'{part.__name__}.json')):
            if part in (check_found, check_sensor):
                # (each Walk starts with nothing found: the file is written, but not where the next one reads)
                with patched(vm.Memories, save=lambda self, tries=20: setattr(self, 'unsaved', False)):
                    part()
            else:
                part()
done()
