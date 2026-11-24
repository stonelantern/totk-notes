"""Recovers GameData field names: collects identifier-like strings from the game's logic, actor and event files and
from totk.exe, hashes them with murmur3 and keeps those that match a field of GameDataList. Writes names.tsv."""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import os
import pickle
import re
import sys
import time

sys.path.insert(0, '.')
import totkfmt as t

SKIP = {'TexToGo', 'Sound', 'Model', 'Voice', 'Phive', 'TerrainArc', 'GrassStats', 'VolumeStats', 'Cull', 'Bake',
        'Shader', 'Font', 'Effect', 'Cave', 'CaveBounding', 'Forest', 'UI'}
MAX_FILE = 8 << 20
TOKEN = re.compile(rb'[A-Za-z][A-Za-z0-9_.\-]{2,96}')


def candidates(blob, out):
    for m in TOKEN.finditer(blob):
        s = m.group()
        out.add(s)
        # Field names often appear with a prefix or suffix glued on, or as one segment of a dotted path.
        if b'.' in s:
            parts = s.split(b'.')
            for i in range(len(parts)):
                for j in range(i + 1, len(parts) + 1):
                    out.add(b'.'.join(parts[i:j]))


def main():
    g = pickle.load(open(os.path.join(t.WORK, 'gdl.pkl'), 'rb'))
    want = {}
    for ty, entries in g.items():
        if ty == 'Bool64bitKey':
            continue
        for e in entries:
            want.setdefault(e['Hash'], ty)
    # Struct members name fields too.
    for e in g.get('Struct', []):
        for m in e['DefaultValue']:
            want.setdefault(m['Hash'], 'StructMember')
    print('field hashes', len(want))

    r = t.RomFS()
    strings = set()
    t0 = time.time()
    paths = [p for p, (_, size) in r.files.items() if p.split('/')[0] not in SKIP and size < MAX_FILE]
    for i, p in enumerate(paths):
        try:
            blob = r.read(p)
        except Exception as ex:
            print('skip', p, ex)
            continue
        if p.endswith('.pack.zs') or blob[:4] == b'SARC':
            try:
                for inner in t.sarc_files(blob).values():
                    candidates(inner, strings)
                continue
            except Exception:
                pass
        candidates(blob, strings)
        if i % 20000 == 0:
            print(f'{i}/{len(paths)} files, {len(strings)} strings, {time.time() - t0:.0f}s', flush=True)
    with open(t.RECOMP + r'\totk.exe', 'rb') as f:
        candidates(f.read(), strings)
    print('strings', len(strings), f'{time.time() - t0:.0f}s')

    found = {}
    for s in strings:
        h = t.murmur3_32(s)
        if h in want and h not in found:
            found[h] = s.decode('ascii')
    print(f'named {len(found)} of {len(want)} fields', f'{time.time() - t0:.0f}s')
    with open(os.path.join(t.WORK, 'names.tsv'), 'w', encoding='utf-8') as f:
        for h, name in sorted(found.items(), key=lambda kv: kv[1]):
            f.write(f'{h}\t{want[h]}\t{name}\n')


if __name__ == '__main__':
    main()
