"""Makes app/voice_memories.json, the 240 voice memories' places the app ships, from what two wikis list
(spike/voice_places.tsv) and their titles in the game's languages; checks each place against the game's own ground.

  voice_merge.py [TITLES.json]     TITLES: {'Zelda 1': {'en': ..., 'ja': ..., ...}, ...} (else the titles already in the
                                   shipped file are kept)

A place is the middle of the two lists' (they agree within 15 units across, median 4.2), but for SLIPS below. Its height:
the game's ground where that is within GROUND_NEAR of the listed height, else the listed one (places in caves, on
buildings and on islands' upper floors: the map's ground is not what one stands on there).
"""
import json
import math
import os
import statistics
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'app'))
import mapmarks         # noqa: E402
import totkfmt as t     # noqa: E402

LAYER = {'Rauru': 'sky', 'Zelda': 'surface', 'Kohga': 'depths'}
OUT = os.path.join(ROOT, 'app', 'voice_memories.json')
# One wrong or missing digit each, told by the other list and by what the game has there:
SLIPS = {
    ('Rauru', 2): ('zw', 'north', -1650),       # -165 written: open sky; the other's stands by the Mining Cave, 2,299 up
    ('Zelda', 123): ('zw', 'north', -3545),     # -3445 written: over the island's chasm; the other's is Toronbo Beach
    ('Rauru', 14): ('zw', 'height', 961),       # 861 written: 100 under the ground both stand on
}
SEA = 105.5             # the HUD's height is the ground's less this (the median of both lists' places on open ground)
GROUND_NEAR = 3.0


def listed():
    out = {}
    with open(os.path.join(ROOT, 'spike', 'voice_places.tsv'), encoding='utf-8') as f:
        rows = [line.rstrip('\n').split('\t') for line in f if not line.startswith('#')]
    for r in rows[1:]:
        v = [float(x) for x in r[2:8]]
        out[r[0], int(r[1])] = {'zw': dict(zip(('x', 'north', 'height'), v[:3])), 'zd': dict(zip(('x', 'north', 'height'), v[3:]))}
    return out


def main():
    titles = {}
    if len(sys.argv) > 1:
        with open(sys.argv[1], encoding='utf-8') as f:
            titles = json.load(f)
    elif os.path.exists(OUT):
        with open(OUT, encoding='utf-8') as f:
            old = json.load(f)
        titles = {f'{m[0]} {m[1]}': dict(zip(old['languages'], m[3])) for m in old['memories']}
    langs = ['en'] + sorted({k for v in titles.values() for k in v} - {'en'})
    romfs, rows, apart, off = t.RomFS(), [], [], 0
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
        y = (a['height'] + b['height']) / 2 + SEA
        ground = mapmarks.map_height(LAYER[who], x, z, romfs)
        if ground is not None and abs(ground - y) <= GROUND_NEAR:
            y = ground
        else:
            off += 1
        names = titles[f'{who} {no}']
        rows.append([who, no, [round(x, 1), round(y, 1), round(z, 1)], [names.get(k, '') for k in langs]])
    print(f'{len(rows)} places; apart: median {statistics.median(apart):.1f}, most {max(apart):.1f}; '
          f'{off} not on the map\'s open ground')
    with open(OUT, 'w', encoding='utf-8', newline='\r\n') as f:
        f.write('{"about": "The voice memories of Zelda Notes: narrator, number, place [x, y, z] in the game\'s units, titles by '
                'language. Made by spike/voice_merge.py.",\n"languages": ' + json.dumps(langs) + ',\n"memories": [\n')
        f.write(',\n'.join(json.dumps(r, ensure_ascii=False) for r in rows))
        f.write('\n]}\n')


if __name__ == '__main__':
    main()
