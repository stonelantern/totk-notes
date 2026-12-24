"""Checks what the app says is wrong with a voice memory's sound and words (app/voicecheck.py), with the prints the app ships and sounds made
up from them: a voice that is as loud as the print says at every tenth of a second. Whole ones of every kind say nothing; each kind of damage
is told where it was done; one that is not there whole is still found, one after another in a long recording too, and speech that is none of
them is not taken for one; and the words that were perhaps misread. How well all this does on the real recordings: docs/RESEARCH.md "What is wrong
with a sound, and where".

  test_voicecheck.py     runs every check; exit code 1 if one fails
"""
import numpy as np

from testkit import check, done, patched
import applog
import appstate
import voicecheck as vc
import voicematch as vm

rng = np.random.default_rng(1224)


def said(id_, loud=-12.0, hiss=-75.0, slope=1.0, more=0.0, sway=0.0):
    """How loud a memory is every 0.02 s, in decibels, with half a second of silence on both sides: at each step of its print what that stands
    for, some way off as every recording is (rounded to 3 dB in the print), on a floor of hiss. slope: a recording whose loudness was
    levelled out has less between loud and soft. more: how far off beside that. sway: by so much it swells and fades, once in four seconds."""
    p = np.repeat(vm.steps(id_), 5)
    line = np.where(p <= 0, -99.0, loud + slope * 3 * (p - 15)) + rng.normal(0, 0.8 + more, len(p)) + sway * np.sin(np.arange(len(p)) / 200 * 2 * np.pi)
    return floor(np.concatenate([np.full(25, -99.0), line, np.full(25, -99.0)]), hiss)


def floor(line, hiss):
    return 10 * np.log10(10 ** (np.asarray(line) / 10) + 10 ** ((hiss + rng.normal(0, 0.5, len(line))) / 10))


def levels(line):
    """As the page sends them: half decibels under the loudest there can be, a byte each."""
    return np.clip(np.round(-2 * np.asarray(line)), 0, 255).astype(np.uint8).tobytes()


def told(id_, line, **more):
    return vc.compare(id_, levels(line), **more)[0]


def near(got, want, by=0.35):
    """Whether these are the faults that were made, [[kind, at, long]], each at its place and as long, by so many seconds."""
    return [g[0] for g in got] == [w[0] for w in want] and all(abs(g[k] - w[k]) <= by for g, w in zip(got, want) for k in (1, 2))


IDS = [f'zelda-{k}' for k in (1, 4, 17, 60, 103, 149)] + ['rauru-1', 'rauru-20', 'kohga-1', 'kohga-30']
S = 50                              # levels a second
QUIET = np.full(75, -99.0)          # a second and a half of nothing


def loudest(line, secs):
    """A place in the middle of a sound at which someone speaks for so long without a break."""
    n, least = int(secs * S), np.max(line) - 27
    at = [k for k in range(2 * S, len(line) - n - 2 * S) if np.mean(line[k:k + n] > least) > 0.9]
    return at[len(at) // 2] if at else None


def check_whole():
    kinds = {'as it is': {}, 'very quiet': {'loud': -45.0, 'hiss': -99.0}, 'with a hiss under it': {'hiss': -45.0}, 'levelled out': {'slope': 0.5}, 'less like it': {'more': 1.5},
             # (with what else is off here as much as in real ones: of 1,680 the furthest over a second were 3.1 dB louder, 3.3 softer)
             'swelling and fading': {'sway': 2.2}}
    for name, how in kinds.items():
        bad = [(i, got) for i in vm.ids()[::12] + IDS if (got := told(i, said(i, **how)))]
        check(f'whole ones, {name}: nothing to say', bad == [], bad[:3])
    line = said('zelda-4')
    place = vc.compare('zelda-4', levels(line))[1]
    check('where in the sound the memory is', abs(place[0] - 0.5) < 0.25 and abs(place[1] - (len(line) / S - 0.5)) < 0.25, (place, len(line) / S))


def check_faults():
    bad = {k: [] for k in ('start', 'end', 'skip', 'gap', 'gone', 'more')}
    for i in IDS:
        line = said(i)
        long = len(line) / S
        for cut in 1.0, 2.0:
            if not near(got := told(i, line[int((0.5 + cut) * S):]), [['start', 0, cut]]):
                bad['start'].append((i, cut, got))
            if not near(got := told(i, line[:-int((0.5 + cut) * S)]), [['end', long - 0.5 - cut, cut]]):
                bad['end'].append((i, cut, got))
        k = loudest(line, 1.5)
        if k is None:
            continue
        at = k / S
        for kind, spoilt, n in (('skip', np.concatenate([line[:k], line[k + 2 * S:]]), 2.0), ('gap', np.concatenate([line[:k], floor(QUIET, -75), line[k:]]), 1.5),
                                ('gone', np.concatenate([line[:k], floor(QUIET, -75), line[k + 75:]]), 1.5),
                                ('more', np.concatenate([line[:k], np.maximum(line[k:k + 75], np.max(line) + 6), line[k + 75:]]), 1.5)):
            if not near(got := told(i, spoilt), [[kind, at, n]], 0.6):
                bad[kind].append((i, at, n, got))
    names = {'start': 'its first seconds cut off', 'end': 'its last seconds cut off', 'skip': 'two seconds left out', 'gap': 'stopped for a second and a half', 'gone': 'silent for so long while it goes on',
             'more': 'something louder heard over it'}
    for kind, name in names.items():
        check(f'{name}: told, and where', bad[kind] == [], bad[kind][:3])
    # (none of it as much as counts by itself, SHOWN: once that broke off with an error)
    check('a second and a half that is a little too loud all along: that stretch', vc.stretches(np.repeat([0.0, vc.MORE[1] + 0.2, 0.0], [20, 15, 20]), *vc.MORE) == [(20, 35)])
    line = said('zelda-60')
    k = loudest(line, 1.5)
    both = np.concatenate([line[S + 25:k], floor(QUIET, -75), line[k:]])
    check('two at once: both, in their order', near(told('zelda-60', both), [['start', 0, 1.0], ['gap', (k - S - 25) / S, 1.5]], 0.6), told('zelda-60', both))
    # (nothing is to be told by what lies beside it)
    room = np.concatenate([floor(np.full(5 * S, -99.0), -75), line, floor(np.full(5 * S, -99.0), -75)])
    got, place = vc.compare('zelda-60', levels(room))
    check('a long silence before and after it is no fault', got == [] and abs(place[0] - 5.5) < 0.25, (got, place))


def talk(secs, seed):
    """Speech that is no memory: words and pauses of all lengths and of any loudness."""
    r, out = np.random.default_rng(seed), []
    while sum(map(len, out)) < secs * S:
        n = int(r.uniform(0.15, 0.7) * S)
        out += [-12 - r.uniform(0, 14) - 8 * np.abs(np.linspace(-1, 1, n)) ** 3 + r.normal(0, 1.5, n), np.full(int(r.choice([0.06, 0.12, 0.5, 1.0], p=[.5, .3, .15, .05]) * S), -99.0)]
    return floor(np.concatenate(out)[:int(secs * S)], -75)


def check_other():
    for name, line in {'another memory': said('rauru-1'), 'speech that is none': talk(20, 5), 'nothing at all': floor(np.full(20 * S, -99.0), -75), 'one word': said('zelda-4')[:40], 'no sound': []}.items():
        got, place = vc.compare('zelda-4', levels(line))
        check(f'{name}: it is not this one', got == [['other', 0.0, round(len(line) / S, 1)]] and place is None, (got, place))
    # (each of these has somewhere a tenth or so that is like the other one's)
    got = {(i, j): told(i, said(j)) for i, j in (('zelda-33', 'zelda-42'), ('rauru-34', 'zelda-37'), ('zelda-55', 'zelda-90'), ('zelda-59', 'kohga-29'))}
    check('another one of which hardly anything is like it: nor is that', all([w[0] for w in x] == ['other'] for x in got.values()), got)


def check_find():
    # Nine in one recording, seven of them not whole, a second and a half apart; speech of someone else's between two of them.
    parts, want, at = [], [], 0.0

    def add(line, id_=None, a=0.0, b=0.0):
        """a, b: how much of the line is silence at its start and its end."""
        nonlocal at
        parts.extend([line, floor(QUIET, -75)])
        if id_:
            want.append((id_, at + a, at + (len(line)) / S - b))
        at += (len(line) + len(QUIET)) / S
    whole = {i: said(i) for i in ('zelda-1', 'zelda-4', 'zelda-17', 'zelda-60', 'zelda-103', 'rauru-1', 'rauru-20', 'kohga-1', 'kohga-30')}
    add(whole['zelda-1'], 'zelda-1', 0.5, 0.5)
    add(whole['zelda-4'][int(3.5 * S):], 'zelda-4', 0, 0.5)
    add(whole['zelda-17'][:-int(3.5 * S)], 'zelda-17', 0.5, 0)
    k = loudest(whole['zelda-60'], 1.5)
    add(np.concatenate([whole['zelda-60'][:k], floor(np.full(4 * S, -99.0), -75), whole['zelda-60'][k:]]), 'zelda-60', 0.5, 0.5)
    k = loudest(whole['zelda-103'], 1.5)
    add(np.concatenate([whole['zelda-103'][:k], whole['zelda-103'][k + 2 * S:]]), 'zelda-103', 0.5, 0.5)
    add(talk(25, 9))
    add(whole['rauru-1'][:len(whole['rauru-1']) // 2], 'rauru-1', 0.5, 0)
    add(whole['rauru-20'][len(whole['rauru-20']) // 2:], 'rauru-20', 0, 0.5)
    k = loudest(whole['kohga-1'], 1.5)
    add(np.concatenate([whole['kohga-1'][:k], floor(QUIET, -75), whole['kohga-1'][k + 75:]]), 'kohga-1', 0.5, 0.5)
    add(whole['kohga-30'], 'kohga-30', 0.5, 0.5)
    line = np.concatenate([floor(QUIET, -75), *parts])
    got = vc.find([levels(line)])[0]
    check('nine in a recording, seven of them not whole: every one is known, in their order, and nothing else', [g['id'] for g in got] == [w[0] for w in want] and all(g['sure'] and not g['again'] for g in got), got)
    off = [(g['id'], round(g['from'] - a - 1.5, 2), round(g['to'] - b - 1.5, 2)) for g, (_, a, b) in zip(got, want) if abs(g['from'] - a - 1.5) > 0.6 or abs(g['to'] - b - 1.5) > 0.6]
    check('... where what there is of it begins and ends', off == [], off)
    like = {g['id']: g['like'] for g in got}
    check('... those that are whole are the most like their print', min(like['zelda-1'], like['kohga-30']) >= 0.9 and all(like[i] <= vm.ALIKE for i in ('zelda-4', 'zelda-17', 'zelda-103', 'rauru-1', 'rauru-20')), like)
    twice = np.concatenate([whole['zelda-4'][:-3 * S], floor(QUIET, -75), whole['zelda-4']])
    got = vc.find([levels(twice)])[0]
    check('one that broke off and was begun again: both, the whole one before the other', [(g['id'], g['again']) for g in got] == [('zelda-4', True), ('zelda-4', False)], got)
    # Two seconds of its end are missing and someone else talks on at once: laid down whole, it seems to run on into that.
    off = []
    for i in 'zelda-60', 'rauru-1', 'kohga-30':
        cut = whole[i][:-int(2.5 * S)]
        got = [(g['sure'], round(g['to'] - 7.5 - len(cut) / S, 1)) for g in vc.find([levels(np.concatenate([talk(6, 77), floor(QUIET, -75), cut, talk(12, 78)]))])[0] if g['id'] == i]
        if len(got) != 1 or not got[0][0] or abs(got[0][1]) > 0.5:
            off.append((i, got))
    check('one that is cut off while the sound goes on: it ends where it is cut off', off == [], off)
    got = vc.find([levels(whole['rauru-20'][3 * S:]), levels(talk(8, 3)), b'', levels(whole['zelda-1'])])
    check('several files: each its own', [[g['id'] for g in rows] for rows in got] == [['rauru-20'], [], [], ['zelda-1']], got)
    none = [g for k in range(2) for g in vc.find([levels(talk(300, 20 + k))])[0]]
    check('ten minutes of speech that is none of them: none', none == [], none)
    # More than is laid along at once: where in it the memory is comes first.
    hour = np.concatenate([talk(400, 40), floor(QUIET, -75), whole['zelda-4'][int(2.5 * S):], floor(QUIET, -75), talk(200, 41)])
    laid = []
    with patched(vc, laid=lambda line, *a, real=vc.laid: laid.append(len(line) / S) or real(line, *a)):
        got, place = vc.compare('zelda-4', levels(hour), vc.APART)
    check('one somewhere in ten minutes: where, and what is wrong with it', near(got, [['start', 401.5, 2.0]], 0.5) and abs(place[0] - 401.5) < 0.5, (got, place))
    check('... laid along the part of it where it is, not along all of it', laid and max(laid) < 60, laid)
    check('... another: not there', vc.compare('rauru-1', levels(hour))[1] is None)


def check_words():
    known = frozenset("the sun was out over hyrule and so i went to see what it's like modern than there he said none of it is 'cause".split())
    with patched(vc, _known=lambda: known):
        for text, want in {'The sun was out over Hyrule, and so I went.': [], 'Tbe sun was 0ut over Hyru1e—and so l went.': ['Tbe', '0ut', 'Hyru1e', 'l'], 'It’s like modem—and like modern.': ['modem'],
                           'The sun was magnificent, and I went tbere.': ['tbere'], 'The sun was magnificent.': ['magnificent'], '…': [], '': [], 'In 1986 it was 5.': ['In']}.items():
            check(f'perhaps misread in “{text}”', vc.doubts(text) == want, vc.doubts(text))
        check('no more than can be looked at', len(vc.doubts(' '.join(f'{a}{b}xq' for a in 'bcdfg' for b in 'bcdfg'))) == vc.MOST_DOUBTS)
        check('whether a text is in English: most of its words are the game\'s', [vc.english(s) for s in ('The sun was out, and so I went to see.', 'Tbe sun was out over Hyrule and so I went.', 'Le soleil brillait sur Hyrule, et so.', 'So the sun, die Sonne.', '', '…')] == [True, True, False, False, None, None])
    noted = []
    with patched(vc, _read=lambda game: 1 / 0, _UNREAD=set()), patched(applog, note=lambda *a: noted.append(a[0])), patched(appstate, game_root=lambda: 'here'):
        check('without the game\'s texts: nothing is said', vc.doubts('Tbe sun') == [] and vc.english('The sun') is None)
        check('... and why once in the log, not for every memory\'s words', len(noted) == 1, noted)
        with patched(appstate, game_root=lambda: 'elsewhere'):
            vc.english('The sun')
        check('... another game\'s too', len(noted) == 2, noted)


for part in (check_whole, check_faults, check_other, check_find, check_words):
    part()
done()
