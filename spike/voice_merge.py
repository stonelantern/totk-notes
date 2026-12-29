"""Makes app/voice_memories.json, the 240 voice memories' places the app ships, from what two wikis list
(spike/voice_places.tsv), what each memory is about and how near to it Link must come (spike/voice_subjects.tsv: the middle of
that thing in the game's own files, or the official app's own icon) and their titles in the game's languages; checks each place
against the game's own ground.

  voice_merge.py [-v] [TITLES.json]     TITLES: {'Zelda 1': {'en': ..., 'ja': ..., ...}, ...} (else the titles already in the
                                        shipped file are kept); -v: how far each place was taken, and to what

A place is the middle of the two lists' (they agree within 15 units across, median 4.2), but for SLIPS below, or that of the
memory's subject where it has one. Its height: the game's ground, where the two lists stood on it (the listed height is the ground's to
within GROUND_NEAR where they say) and it is as high at the place itself; else the listed one (caves, buildings, floors: the
map's ground is not what one stands on there), or for a group of animals or plants their own. Where the two listed heights are
farther apart than HEIGHTS_NEAR, one of the two stood on the thing itself (a statue's pedestal, a roof): the lower one counts.
Held against the floors of the game's own models (2026-12-28), the heights of the 83 places found at less than 15 units are good to
about a unit. About 10 s: all the maps' files are read.
"""
import json
import math
import os
import re
import statistics
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'app'))
import bfres            # noqa: E402
import dragonmodel      # noqa: E402
import mapmarks         # noqa: E402
import partmodel        # noqa: E402
import totkfmt as t     # noqa: E402
import voicememories    # noqa: E402

LAYER = {'Rauru': 'sky', 'Zelda': 'surface', 'Kohga': 'depths'}
FIELD = {'Rauru': 'MainField', 'Zelda': 'MainField', 'Kohga': 'MinusField'}
OUT = os.path.join(ROOT, 'app', 'voice_memories.json')
# One wrong or missing digit each, told by the other list and by what the game has there:
SLIPS = {
    ('Rauru', 2): ('zw', 'north', -1650),       # -165 written: open sky; the other's stands by the Mining Cave, 2,299 up
    ('Zelda', 123): ('zw', 'north', -3545),     # -3445 written: over the island's chasm; the other's is Toronbo Beach
    ('Rauru', 14): ('zw', 'height', 961),       # 861 written: 100 under the ground both stand on
    ('Zelda', 5): ('zw', 'height', 68),         # 60 written: 7 under the only floor of the guards' chamber
}
# What the official app writes under each one's title, from this number on: the area, and for Kohga the part of his story (read off a
# recording of all 240; all but Zelda 135's, which lies among its like). The game's own map areas are finer (areas.py), and the
# nearest of its region labels is often another (the king's grave on the Great Plateau: Faron's).
AREAS = {
    'Rauru': {1: 'Great Sky Island', 14: 'Necluda Sky', 16: 'Lanayru Sky', 21: 'Akkala Sky', 24: 'Central Hyrule Sky', 25: 'Hebra Sky',
              28: 'Central Hyrule Sky', 29: 'Hebra Sky', 30: 'Gerudo Sky', 33: 'Faron Sky'},
    'Zelda': {1: 'Hyrule Castle', 14: 'Central Hyrule', 21: 'Great Hyrule Forest', 22: 'Eldin', 23: 'Hebra', 36: 'Central Hyrule', 41: 'Gerudo',
              58: 'Central Hyrule', 73: 'Great Hyrule Forest', 74: 'Eldin', 75: 'Great Hyrule Forest', 76: 'Eldin', 87: 'Akkala', 89: 'Eldin',
              90: 'Akkala', 99: 'Lanayru', 110: 'Necluda', 111: 'Central Hyrule', 112: 'Faron', 115: 'Necluda', 136: 'Lanayru',
              137: 'Necluda', 148: 'Great Hyrule Forest'},
    'Kohga': {1: 'Part One - The Fall', 20: 'Part Two - Research', 41: 'Part Three - Search for the Magnificent One'},
}
SEA = 105.5             # the HUD's height is the ground's less this (the median of both lists' places on open ground)
GROUND_NEAR, HEIGHTS_NEAR = 1.65, 3.0       # (at 1.65 a floor over the ground, and the ground, are told apart in all of the 83 above)
# No place is taken farther than REACH from the middle of the two lists. Where either list's own coordinates would not find the memory at its
# place (each has a distance of its own, `near` in voice_subjects.tsv), the lists' middle is kept beside it: one stands there for the memory in
# the official app, and it is found within FOUND of it too (voicememories.FOUND_NEAR). Only there, as a second spot has the memory found
# earlier on its side: until 2026-12-28 a step of 1 unit to spare was asked for, seven more had one without need, and the fountain was found
# 2.4 before its wall on the way from the Kyononis Shrine. STEPS: but for Zelda Wiki's of the Depths' Zora Statues, a step short of it (8.0).
# An object's own origin can be higher or lower than one stands (a statue on its pillar): up to OTHER_HEIGHT.
FOUND, FARTHEST, REACH = 7.0, 15.0, 14.6
STEPS = {('Kohga', 31)}
OTHER_HEIGHT = 40.0
ALL_WITHIN = 20.0


def listed():
    out = {}
    with open(os.path.join(ROOT, 'spike', 'voice_places.tsv'), encoding='utf-8') as f:
        rows = [line.rstrip('\n').split('\t') for line in f if not line.startswith('#')]
    for r in rows[1:]:
        v = [float(x) for x in r[2:8]]
        out[r[0], int(r[1])] = {'zw': dict(zip(('x', 'north', 'height'), v[:3])), 'zd': dict(zip(('x', 'north', 'height'), v[3:]))}
    return out


def reach_of(near):
    """The near column of voice_subjects.tsv: a distance, or a room as its heights and the corners of its outline (voicememories.beyond)."""
    if not near.startswith('in '):
        return float(near)
    low, high, *corners = near.split()[1:]
    room = [[float(low), float(high)], *([float(v) for v in c.split(',')] for c in corners)]
    assert len(room) > 3 and room[0][0] < room[0][1] and all(len(c) == 2 for c in room), f'not a room: {near}'
    return room


def subjects():
    """{(narrator, number): (how, what, near)} of voice_subjects.tsv."""
    with open(os.path.join(ROOT, 'spike', 'voice_subjects.tsv'), encoding='utf-8') as f:
        rows = [line.rstrip('\n').split('\t') for line in f if not line.startswith('#')]
    out = {(r[0], int(r[1])): (r[2], r[3], reach_of(r[4])) for r in rows[1:]}
    assert len(out) == len(rows) - 1, 'a memory stands there twice'
    assert all(isinstance(near, list) or FOUND <= near <= FARTHEST for _, _, near in out.values()), 'a distance out of bounds'
    return out


def placed(names, romfs):
    """Every object of these names (patterns) on the two maps: {map: [(name, where, turned, how large)]}. The map's merged groups
    are left out: what is in them stands there by the group's own place."""
    one = re.compile('|'.join(names))
    some = re.compile('|'.join(names).encode())
    out = {}
    for field in set(FIELD.values()):
        out[field] = []
        for path in romfs.find(f'Banc/{field}/', '.bcett.byml.zs'):
            if path.startswith(f'Banc/{field}/Merged/'):
                continue
            data = romfs.read(path)
            if not some.search(data):
                continue
            for a in t.byml(data).get('Actors', []):
                if one.fullmatch(a['Gyaml']):
                    out[field].append((a['Gyaml'], *(np.array(a.get(k, (v, v, v)), float)
                                                     for k, v in (('Translate', 0.0), ('Rotate', 0.0), ('Scale', 1.0)))))
    return out


def turn(r):
    """The matrix of an object's Rotate (about x, then y, then z)."""
    (cx, cy, cz), (sx, sy, sz) = np.cos(r), np.sin(r)
    return (np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]) @ np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
            @ np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]]))


def middle(thing, romfs, boxes={}):
    """The middle, in the world, of the box round an object's model as it stands there."""
    name, where, turned, large = thing
    if name not in boxes:
        shapes = dragonmodel.skinned_shapes(bfres.Model(dragonmodel.unpack(romfs, partmodel.model_path(romfs, name))))
        pos = np.concatenate([s['pos'] for s in shapes])
        boxes[name] = pos.min(0), pos.max(0)
    corners = np.array([[boxes[name][i >> k & 1][k] for k in range(3)] for i in range(8)])
    world = corners * large @ turn(turned).T + where
    return (world.min(0) + world.max(0)) / 2


def subject(how, what, x, y, z, things, romfs):
    """(x, the height of a group or None, z) of what a memory is about, near the lists' place (x, y, z)."""
    if how == 'lists':
        return x, None, z
    if how in ('at', 'official'):
        x, z = (float(v) for v in what.split())
        return x, None, z
    found = []
    for thing in things:
        if re.fullmatch(what, thing[0]) and abs(thing[1][1] - y) <= OTHER_HEIGHT:
            # (an animal's or a plant's model is not made for its place: where it stands is enough for a group)
            at = middle(thing, romfs) if how == 'middle' else thing[1]
            found.append((math.hypot(at[0] - x, at[2] - z), at[0], thing[1][1], at[2]))
    if not found:
        raise SystemExit(f'no {what} stands near {x:.0f}, {z:.0f}')
    if how == 'all':
        near = [f for f in found if f[0] <= ALL_WITHIN]
        return tuple(statistics.mean(f[k] for f in near) for k in (1, 2, 3))
    _, x, _, z = min(found)
    return x, None, z


def on_ground(layer, x, y, z, romfs, near=GROUND_NEAR):
    """The height of the map's open ground there where it is about the one given, else that one; and whether it was."""
    ground = mapmarks.map_height(layer, x, z, romfs)
    return (ground, True) if ground is not None and abs(ground - y) <= near else (y, False)


def main():
    args = [a for a in sys.argv[1:] if a != '-v']
    titles = {}
    if args:
        with open(args[0], encoding='utf-8') as f:
            titles = json.load(f)
    elif os.path.exists(OUT):
        with open(OUT, encoding='utf-8') as f:
            old = json.load(f)
        titles = {f'{m[0]} {m[1]}': dict(zip(old['languages'], m[4])) for m in old['memories']}
    langs = ['en'] + sorted({k for v in titles.values() for k in v} - {'en'})
    romfs, rows, apart, off, taken = t.RomFS(), [], [], 0, []
    about = subjects()
    things = placed({what for how, what, _ in about.values() if how in ('middle', 'origin', 'all')}, romfs)
    for (who, no), p in sorted(listed().items(), key=lambda kv: (list(LAYER).index(kv[0][0]), kv[0][1])):
        if (who, no) in SLIPS:
            which, field, value = SLIPS[who, no]
            p[which][field] = value
        a, b = p['zw'], p['zd']
        d = math.hypot(a['x'] - b['x'], a['north'] - b['north'])
        apart.append(d)
        if d > 15 or abs(a['height'] - b['height']) > 10:
            print(f'{who} {no}: the lists are {d:.0f} apart, heights {a["height"]:.0f} and {b["height"]:.0f}')
        x, z = (a['x'] + b['x']) / 2, -(a['north'] + b['north']) / 2
        low, high = sorted((a['height'] + SEA, b['height'] + SEA))
        y = (low + high) / 2 if high - low <= HEIGHTS_NEAR else low
        listed_at = x, y, z
        how, what, near = about[who, no]
        x, own, z = subject(how, what, x, y, z, things[FIELD[who]], romfs)
        below, open_ground = on_ground(LAYER[who], *listed_at, romfs)
        if open_ground:
            y, open_ground = on_ground(LAYER[who], x, y, z, romfs, HEIGHTS_NEAR)
        if own is not None and not open_ground:
            y, open_ground = on_ground(LAYER[who], x, own, z, romfs, HEIGHTS_NEAR)
        off += not open_ground
        spots, reach = [(x, y, z)], [near]
        names = titles[f'{who} {no}']

        def short():
            """How far beyond the memory's reach the worse of the two lists' own coordinates is (whoever follows one that stood on the
            thing comes to it below; in a house, one that is under its floor or on its roof goes in by the door)."""
            def off(p, s, r):
                return voicememories.beyond(s, r, (p['x'], r[0][0] if isinstance(r, list) else min(p['height'] + SEA, low + HEIGHTS_NEAR), -p['north']))
            return max(min(off(p, s, r) for s, r in zip(spots, reach)) for p in (a, b))
        moved = math.dist((x, y, z), listed_at)
        if how != 'lists':
            taken.append(moved)
        if short() > 0:
            spots.append((listed_at[0], below, listed_at[2]))
            reach.append(FOUND)
        if '-v' in sys.argv:
            print(f'{who} {no} {names["en"]}: {moved:.1f} ({x - listed_at[0]:+.1f}, {y - listed_at[1]:+.1f}, {z - listed_at[2]:+.1f}) '
                  f'{how} {what}, {f"inside {near}" if isinstance(near, list) else f"within {near:.0f}"}{", or where one stands for it" if spots[1:] else ""}')
        if moved > REACH or (short() > 0 and (who, no) not in STEPS):
            raise SystemExit(f'{who} {no}: {what} is {moved:.1f} units from where the lists have it, one of them {short():.1f} beyond its reach')
        spots = [[round(v, 1) for v in s] for s in spots]
        rows.append([who, no, spots[0], near if isinstance(near, list) else int(near), [names.get(k, '') for k in langs], *spots[1:]])
    print(f'{len(rows)} places; apart: median {statistics.median(apart):.1f}, most {max(apart):.1f}; '
          f'{off} not on the map\'s open ground; {len(taken)} at what they are about, median {statistics.median(taken):.1f} from '
          f'the lists\' place, most {max(taken):.1f}; {sum(len(r) > 5 for r in rows)} with a second spot')
    with open(OUT, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('{"about": "The voice memories of Zelda Notes: narrator, number, place [x, y, z] in the game\'s units, how near to it Link must come (or the room '
                'it is found in: its lowest and highest height, then the corners [x, z] of its outline), titles by language, and where one stands for it if that is farther; and the '
                'area each lies in, from that number on. Made by spike/voice_merge.py.",\n"languages": '
                + json.dumps(langs) + ',\n"areas": ' + json.dumps(AREAS) + ',\n"memories": [\n')
        f.write(',\n'.join(json.dumps(r, ensure_ascii=False) for r in rows))
        f.write('\n]}\n')


if __name__ == '__main__':
    main()
