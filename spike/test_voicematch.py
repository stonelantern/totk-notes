"""Checks how a voice memory is known by its sound and by its words (app/voicematch.py): made-up sounds told apart by the course
of their loudness, wherever in a long recording they are, louder or softer, begun late, twice, a little like or not at all; a
text right to the letter or not; and what voice_prints.json holds of the 240: a print and a code for each, and no words.

  test_voicematch.py     runs every check; exit code 1 if one fails
"""
import hashlib
import json
import os
import re

import numpy as np

from testkit import APP, check, done, patched
import voicematch as vm

RNG = np.random.default_rng(5)


def course(secs):
    """How loud someone is who speaks for so long, each tenth of a second, in decibels: words of 0.2 to 0.5 s, loud or less, and
    pauses between them."""
    out = []
    while len(out) < secs * 10:
        out += list(RNG.uniform(-22, -3) + RNG.uniform(-3, 3, RNG.integers(2, 6)))
        if RNG.random() < 0.5:
            out += [-48.0] * int(RNG.integers(1, 5))
    return np.array(out[:int(secs * 10)])


def sound(db, louder=0.0):
    """The page's levels of it: a byte each fiftieth of a second, in half decibels under the loudest there can be."""
    return bytes(np.clip(np.round(np.repeat(db + louder - 10, 5) * -2), 0, 255).astype(np.uint8))


def silence(secs):
    return bytes([200]) * round(secs * 50)


def print_of(db):
    """Its print as spike/voice_prints.py makes one: 16 steps of 3 dB, the loudest tenth 15."""
    return np.clip(np.round((db - db.max() + 45) / 3), 0, 15)


SAID = {f'zelda-{k}': course(8 + 2 * k) for k in range(1, 7)}
FILE = {i: (print_of(db), '') for i, db in SAID.items()}


def check_find():
    # Four of them one after another, not in their order, softer and louder, with pauses of all lengths, one there twice (the second
    # time with a hiss that hides its pauses), and before them something that is none.
    other, at, parts, t = course(20), {}, [sound(course(20)), silence(1.5)], 21.5
    hiss = np.maximum(SAID['zelda-2'], -30)
    for id_, db, louder, gap in (('zelda-3', SAID['zelda-3'], -18, 0.68), ('zelda-1', SAID['zelda-1'], 0, 0.14), ('zelda-2', SAID['zelda-2'], 6, 3.0),
                                 ('zelda-5', SAID['zelda-5'], -9, 0.5), ('zelda-2 again', hiss, 0, 0)):
        at[id_] = t, t + len(db) / 10
        parts += [sound(db, louder), silence(gap)]
        t += len(db) / 10 + round(gap * 50) / 50
    got = vm.find([b''.join(parts)])[0]
    check('four memories in one recording, one of them twice: each, in their order', [g['id'] for g in got] == ['zelda-3', 'zelda-1', 'zelda-2', 'zelda-5', 'zelda-2'], got)
    want = [at[k] for k in ('zelda-3', 'zelda-1', 'zelda-2', 'zelda-5', 'zelda-2 again')]
    check('... where they are, to a level', len(got) == 5 and all(abs(g['from'] - a) <= 0.011 and abs(g['to'] - b) <= 0.011 for g, (a, b) in zip(got, want)), (got, want))
    check('... surely, and the second of the two is the one less like it', len(got) == 5 and all(g['sure'] for g in got) and [g['again'] for g in got] == [False] * 4 + [True]
          and got[4]['like'] < got[2]['like'], got)

    # Files of their own, among them some there is nothing to know of.
    files = {'whole': sound(SAID['zelda-4']), 'begun 0.7 s late': sound(SAID['zelda-6'])[35:], 'with a long silence before it': silence(9) + sound(SAID['zelda-1']),
             'none of them': sound(other), 'a tenth of a second': silence(0.1), 'nothing in it': b'', 'silence': silence(30), 'one level all along': bytes([40]) * 2000,
             'its first 5 s': sound(SAID['zelda-5'])[:250]}
    got = dict(zip(files, vm.find(list(files.values()))))
    one = {k: [(g['id'], g['from'], g['to']) for g in v] for k, v in got.items()}
    check('each file its own', one['whole'] == [('zelda-4', 0.0, 16.0)] and one['with a long silence before it'] == [('zelda-1', 9.0, 19.0)], one)
    late = one['begun 0.7 s late']
    check('... one begun a little late: from its first moment', len(late) == 1 and late[0][0] == 'zelda-6' and late[0][1] == 0 and abs(late[0][2] - 19.3) < 0.06, late)
    check('... and nothing in the others', not any(got[k] for k in list(files)[3:]), {k: got[k] for k in list(files)[3:]})
    check('no files at all, or none with a sound: nothing', vm.find([]) == [] and vm.find([b'', b'\x10']) == [[], []])

    # The less it is like it, the less sure; and one that is as much like another is neither.
    over, grades = course(16), []
    for share in np.arange(0, 1.01, 0.05):
        got = vm.find([sound(SAID['zelda-4'] * (1 - share) + share * over)])[0]
        grades.append([(g['id'], g['like'], g['sure']) for g in got])
    says = ''.join('n' if not g else 's' if g[0][2] else 'p' for g in grades)
    check('something else in it, more and more: surely, then perhaps, then no longer', re.fullmatch('s+p+n+', says) and all(len(g) <= 1 and all(i == 'zelda-4' for i, *_ in g) for g in grades), (says, grades))
    likes = {k: [g[0][1] for g, s in zip(grades, says) if s == k] for k in 'sp'}
    check('... from 0.8 on surely, from 0.73 on perhaps', min(likes['s']) >= 0.8 > max(likes['p']) and min(likes['p']) >= 0.73, likes)
    twin = SAID['zelda-4'] + RNG.uniform(-3, 3, 160)
    with patched(vm, _file=lambda: {**FILE, 'rauru-1': (print_of(twin), '')}):
        got = vm.find([sound((SAID['zelda-4'] + twin) / 2)])[0]
    check('as much like two of them: neither', got == [], got)
    near = SAID['zelda-4'] * 0.5 + 0.5 * over
    with patched(vm, _file=lambda: {**FILE, 'rauru-1': (print_of(near), ''), 'rauru-2': (print_of(near[20:140]), '')}):
        got = vm.find([sound(SAID['zelda-4'])])[0]
        alone = vm.find([sound(near[20:140])])[0]
    check('like others too, but clearly most like one: that one', [g['id'] for g in got] == ['zelda-4'] and alone and alone[0]['id'].startswith('rauru'), (got, alone))
    hum = -20 + (SAID['zelda-4'] - SAID['zelda-4'].mean()) / 20
    check('a hum that goes up and down with its words by a decibel: nothing', vm.find([sound(hum)]) == [[]], vm.find([sound(hum)]))


def check_words():
    right = 'It\'s here - "the old mill", I think... Or was it? Well-known, anyway— Oh!'
    # (the code as it stands in voice_prints.json: worked out here by itself, as a change of it would make every one of the 240 wrong)
    own = hashlib.scrypt(right.replace(' - ', '-').replace('— ', '—').encode(), salt=b'TotK Notes, voice memory zelda-1', n=32768, r=8, p=1, maxmem=1 << 26, dklen=8).hex()
    check('the code of a text: as the ones there are were made', vm.code('zelda-1', right) == own, vm.code('zelda-1', right))
    other = 'And this is the other way it is written.'
    codes = {'zelda-1': (None, f'{own} {vm.code("zelda-1", other)}'), 'zelda-2': (None, vm.code('zelda-2', other))}
    with patched(vm, _file=lambda: codes):
        same = {'as it is': right, 'signs of another kind': 'It’s here - “the old mill”, I think… Or was it? Well‐known, anyway― Oh!',
                'over many lines': right.replace(' ', '\n', 5) + '\n', 'no space at the dash': right.replace('— ', '—'), 'its other way': other}
        wrong = {'a letter': right.replace('mill', 'mi1l'), 'a sign': right.replace('Oh!', 'Oh.'), 'a large letter': right.replace('Or', 'or'), 'a word less': right.replace(' Oh!', ''),
                 'no space': right.replace('the old', 'theold'), 'nothing': ''}
        check('right to the letter, however it is set', [k for k, s in same.items() if not vm.exact('zelda-1', s)] == [])
        check('... and not with anything else in it', [k for k, s in wrong.items() if vm.exact('zelda-1', s)] == [])
        check('the same words said of another memory have another code', vm.code('zelda-1', other) != vm.code('zelda-2', other) and not vm.exact('zelda-2', right))
        check('a memory there is no code of: never', not vm.coded('zelda-3') and not vm.exact('zelda-3', right))


def check_file():
    with open(os.path.join(APP, 'voice_memories.json'), encoding='utf-8') as f:
        places = json.load(f)
    path = os.path.join(APP, 'voice_prints.json')
    with open(path, encoding='utf-8') as f:
        text = f.read()
    rows = json.loads(text)['memories']
    of = {'Zelda': 150, 'Rauru': 35, 'Kohga': 55}
    check('a print and a code for each of the 240', sorted((who, no) for who, no, _, _ in rows) == sorted((who, no) for who, n in of.items() for no in range(1, n + 1)), len(rows))
    check('... as many as there are places', len(rows) == len(places['memories']))
    odd = [(who, no) for who, no, loud, code in rows if not re.fullmatch(r'[0-9a-f]{40,900}', loud) or 'f' not in loud or not re.fullmatch(r'[0-9a-f]{16}( [0-9a-f]{16})*', code)]
    check('... of steps of loudness and codes alone', odd == [], odd)
    codes = [c for *_, code in rows for c in code.split()]
    check('... no code twice', len(codes) == len(set(codes)))
    others = {w for w in re.findall(r'[A-Za-z]{3,}', re.sub(r'"[0-9a-f ]{16,}"', '', text))} - set(of)
    check('no words of theirs in it', len(others) < 60 and len(re.sub(r'"[0-9a-f ]{16,}"', '', text)) < 8000, (len(others), sorted(others)[:20]))
    ids = {i: p for i, (p, _) in vm._file().items()}
    check('read as the app reads it', len(ids) == 240 and all(p.max() == 15 and p.min() >= 0 for p in ids.values()))


check_file()
with patched(vm, _file=lambda: FILE):
    check_find()
check_words()
done()
