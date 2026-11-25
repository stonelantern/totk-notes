"""The pictures of the two Korok hints that are effects, not objects: the swirling leaves (LeafEffect) and the invisible
Korok's trail (InvisibleKorok). The game draws them with particle emitters (docs/RESEARCH.md 'Korok puzzles'); the app
shows the emitters' own textures in the Korok's tooltip, as the game's files hold them: the leaf, the sparkle (a
flipbook, played as a loop) and the glow. Not the swirl as it moves in the game: the emitters' settings (how many,
where, how fast, their colours) are not decoded.

  textures(romfs, byml)       {puzzle kind: [[texture, frames], ...]} from the effect file
  export(romfs, names, out)   writes <out>/<texture>.png for each, returns the names written
"""
import os
import re
import struct

FILE = 'Effect/HiddenKorok.Nin_NX_NVN.esetb.byml.zs'
# Which emitter set is each hint: by their names (the hidden Korok's AI shows a sign for both kinds, ShowSignByHomePos
# and ShowSignFromHiddenKorok; the file has these two sets, the others being the dive's catch and the Korok's
# appearing).
SIGNS = {'LeafEffect': 'Korog_Sign', 'InvisibleKorok': 'Npc_HiddenKorok_InvisibleMove_Sign'}
NORMAL_MAP = '_Nrm'         # (an emitter's normal map: not a picture of its own)
# A guid is looked for as 4 bytes anywhere in an emitter: a small one would be found in any data. 1.4.3's 22 are all
# from 34,304,682 up; a file with a guid under this is not read for it.
MIN_GUID = 1 << 16


def textures(romfs, byml):
    """{puzzle kind: [[texture name, frames], ...]} in the order of the set's emitters. The file is a BYML of `Esets`
    (the sets' names), `Textures` (each texture's name and guid) and `PtclBin` (the particle binary, VFXB: an ESET per
    set, an EMTR per emitter, which names its textures by guid only). A texture is a set's where its guid is in one of
    that set's emitters. Frames: a texture as wide as a whole number of its heights is that many square frames side by
    side (KiraKiraAnim, 384 x 128: three), as the game's flipbooks are laid out."""
    d = byml(romfs.read(FILE))
    pb = bytes(d['PtclBin'])
    guids = {x['guid']: x['name'] for x in d['Textures']}
    # Each set's name: the first name after its ESET (the set's own; a short set's next bytes hold its emitters' names).
    sets = []
    for m in re.finditer(rb'ESET', pb):
        own = re.search(rb'[A-Za-z][A-Za-z0-9_]{3,}(?=\0)', pb[m.start() + 4:m.start() + 0x200])
        sets.append((m.start(), own.group().decode() if own else ''))
    out = {}
    for kind, name in SIGNS.items():
        start = next((o for o, own in sets if own == name), None)
        if start is None:
            continue
        end = next((o for o, _ in sets if o > start), len(pb))
        emitters = [m.start() for m in re.finditer(rb'EMTR', pb[start:end])] + [end - start]
        names = []
        for a, b in zip(emitters, emitters[1:]):
            block = pb[start + a:start + b]
            found = sorted((block.find(struct.pack('<I', g)), n) for g, n in guids.items()
                           if g >= MIN_GUID and struct.pack('<I', g) in block)
            for _, n in found:
                if not n.endswith(NORMAL_MAP) and n not in names:
                    names.append(n)
        out[kind] = [[n, frames(romfs, n)] for n in names if f'TexToGo/{n}.txtg' in romfs.files]
    return out


def frames(romfs, name):
    w, h = struct.unpack_from('<HH', romfs.read(f'TexToGo/{name}.txtg'), 8)
    return w // h if h and w % h == 0 and w > h else 1


def picture(data):
    """(width, height, RGBA) of an effect texture. Two-channel textures are told by their view: red as the colour and
    green as the alpha (bytes 0x14 to 0x17 0, 0, 0, 1) is how BC5 is read. KiraKiraAnim (format byte 7) and Glow07
    (format byte 5) both have it; Glow07 read as BC3 is noise and as BC5 a soft glow, so byte 5 is not always BC3
    (docs/RESEARCH.md 'Korok puzzles'). The others by the format byte: 6 BC4 (one channel), else colour. Not
    partmodel.decode_map: its one-channel test (byte 0x13) takes the leaf, a BC1 colour picture, for one channel."""
    import dragonmodel as dm
    import partmodel
    two = data[0x3C] == partmodel.BC5_FORMAT or list(data[0x14:0x18]) == [0, 0, 0, 1]
    img = dm.decode_txtg(data, single=data[0x3C] == 6, largest=512, bc5=two)
    return partmodel._channels(data, img) if img else None


def export(romfs, names, out):
    """Each texture as <out>/<name>.png (with its alpha); the names written."""
    import tiles
    done = []
    for n in sorted(set(names)):
        try:            # (one texture another build cannot give: its picture missing, not the first run stopped)
            img = picture(romfs.read(f'TexToGo/{n}.txtg'))
            if img:
                os.makedirs(out, exist_ok=True)
                tiles.write_png(os.path.join(out, f'{n}.png'), *img, alpha=True)
                done.append(n)
        except Exception as e:
            print(f'korok effect {n}: {e!r}')
    return done
