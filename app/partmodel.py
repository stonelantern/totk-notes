"""One object's 3D model for drawing an Autobuild build (web/build3d.js), exported from the game's files the first time a
build needs it and kept in <data>/parts/:

  <actor>.json   {shapes: [{material, albedo, normal, metal, emission, albedo2, height, mode, face, decal, params, first,
                 count (indices), vfirst, vcount}], min, max}
  <actor>.bin    positions (f32 x3), normals (f32 x3), UVs (f32 x2), tangents (f32 x4: xyz and the bitangent's sign),
                 second UVs (f32 x2) and the vertex colour's alpha (f32) for every vertex of every shape, then the
                 indices (u32, into all the vertices: each shape's offset by its first vertex)
  <texture>.png  each albedo (_Alb), normal (_Nrm: red and green the tangent-space normal, blue the gloss, as the
                 game's G-buffer shaders read them, docs/RESEARCH.md 'The lighting'), metal (_Mtl) and emission (_Emm) map,
                 decoded, at most TEXTURE_MAX pixels a side (the build pictures are 320 x 180: nothing larger shows);
                 <texture>.<level>.png its smaller mip levels as the file holds them, down to 1 pixel

The model is the one the object's actor names (Pack/Actor/<actor>.pack.zs, its ModelInfo: Model/<ModelProjectName>.
<FmdbName>.bfres.mc, unpacked by tools/mc_decode). Its shapes are put in model space in the skeleton's rest pose
(dragonmodel.skinned_shapes), which is how the game's build pictures show every object, also one with several rigid
bodies (a wheel's turning wheel, a spring's head): see autobuild.placements. An object without a model (an area, an
effect) exports nothing.

  partmodel.py ACTOR...     exports them (into the app's data folder)
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t   # noqa: E402

OUT = os.path.join(t.DATA, 'parts')
TEXTURES = 6         # the textures' own format (the .textures marker): 6, every mip level the file holds
FORMAT = 8           # in each <actor>.json: bumped when what is written changes, so the app exports it again
TEXTURE_MAX = 256


def model_path(romfs, actor):
    """The .bfres.mc of an actor's model, or None."""
    try:
        files = t.sarc_files(romfs.read(f'Pack/Actor/{actor}.pack.zs'))
    except (KeyError, OSError):
        return None
    info = next((t.byml(v) for k, v in files.items() if k.startswith('Component/ModelInfo/')), None)
    if info and info.get('ModelProjectName') and info.get('FmdbName'):
        path = f"Model/{info['ModelProjectName']}.{info['FmdbName']}.bfres.mc"
        return path if path in romfs.files else None
    # A Korok friend's backpack (KorokCarryPassenger_Pair_BP) has an empty ModelInfo: its model is put together from
    # UMii parts (UMiiParam). The one thing in its pack that names a model is the helper bone file
    # (Phive/HelperBone/UMii_Korogu_BackPack_C_000.bphhb), the physics of the backpack, and the game's own picture of
    # the build (2026-11-11) shows just the backpack with its fruit, so that model's "_Object" form (the one made to
    # be a physical object) is the one drawn.
    for k in files:
        if k.startswith('Phive/HelperBone/') and k.endswith('.bphhb'):
            name = k[len('Phive/HelperBone/'):-len('.bphhb')]
            for path in (f'Model/{name}.{name}_Object.bfres.mc', f'Model/{name}.{name}.bfres.mc'):
                if path in romfs.files:
                    return path
    return None


def decode_map(data, largest=TEXTURE_MAX):
    """(width, height, RGBA bytes) of a texture as the game's shaders see it, or None. The header's byte 0x13 tells a
    one-channel texture (0, 3, 4: the metal and emission masks, BC4) from the others, and bytes 0x14 to 0x17 are the
    view's channel order, which the frame dump shows the GPU using (docs/RESEARCH.md 'The lighting': a metal mask reads r r r r,
    the white common texture 1 1 1 1, the flat normal r r 1 1): 0 to 3 a channel (+8 on sRGB colour maps), 4 zero,
    5 one."""
    import dragonmodel as dm
    img = dm.decode_txtg(data, single=data[0x13] in (0, 3, 4), largest=largest)
    if not img:
        return None
    w, h, rgba = img
    src = np.frombuffer(rgba, np.uint8).reshape(-1, 4)
    out = np.empty_like(src)
    for k, code in enumerate(data[0x14:0x18]):
        c = code & 7
        out[:, k] = src[:, c] if c < 4 else (0 if c == 4 else 255)
    return w, h, out.tobytes()


def export(romfs, actor, out=OUT):
    """Writes the actor's model (see the module's docstring); returns its json, or None if it has no model."""
    import bfres
    import dragonmodel as dm
    import tiles
    os.makedirs(out, exist_ok=True)
    # Textures are kept by name and shared by every model; a format that changes what they hold (TEXTURES: 4 the
    # header's channel order applied, 6 their mip levels) clears the old ones once, so none is kept from before.
    marker = os.path.join(out, '.textures')
    try:
        kept = open(marker).read().strip()
    except OSError:
        kept = ''
    if kept != str(TEXTURES):
        for f in os.listdir(out):
            if f.endswith('.png'):
                os.remove(os.path.join(out, f))
        with open(marker, 'w') as f:
            f.write(str(TEXTURES))
    path = model_path(romfs, actor)
    if path is None:
        return None
    model = bfres.Model(dm.unpack(romfs, path))
    shapes, pos, nrm, uv, tan, uv1, ca, idx = [], [], [], [], [], [], [], []
    vfirst = ifirst = 0
    for s in dm.skinned_shapes(model):
        mat = s['material']
        # Each map by the sampler the material binds it to (bfres 'samplers'), else by its name's suffix.
        bound = dict(zip(mat.get('samplers') or (), mat['textures']))
        albedo = bound.get('_a0') or dm.texture_of(mat, ('_Alb',), {})
        emission = bound.get('_e0') or dm.texture_of(mat, ('_Emm',), {})
        normal = bound.get('_n0') or dm.texture_of(mat, ('_Nrm',), {})
        metal = bound.get('_mt0') or dm.texture_of(mat, ('_Mtl',), {})
        # A layered material (the game's shaders 9ff2037c6a0abffb, bf10feafc81cb7c4): a second albedo (_a1) shown where
        # the first's alpha is low, seen through a height map (_gn0).
        albedo2, height = bound.get('_a1'), bound.get('_gn0')
        n, k = len(s['pos']), len(s['indices'])
        shapes.append({'name': s['name'], 'material': mat['name'], 'albedo': albedo, 'emission': emission,
                       'normal': normal, 'metal': metal, 'albedo2': albedo2, 'height': height,
                       'mode': mat.get('mode', 'opaque'), 'decal': bool(mat.get('decal')), 'face': mat.get('face', 'front'),
                       'params': [round(float(v), 5) if np.isfinite(v) else 0.0 for v in mat.get('params', ())],   # not NaN: json would be invalid
                       'first': ifirst, 'count': k, 'vfirst': vfirst, 'vcount': n})
        pos.append(s['pos'])
        nrm.append(s['nrm'])
        uv.append(s['uv'])
        tan.append(s['tan'])
        uv1.append(s['uv1'])
        ca.append(s['calpha'])
        idx.append(np.asarray(s['indices'], np.uint32) + np.uint32(vfirst))
        vfirst += n
        ifirst += k
    if not shapes:
        return None
    P = np.concatenate(pos).astype(np.float32)
    with open(os.path.join(out, actor + '.bin'), 'wb') as f:
        f.write(P.tobytes() + np.concatenate(nrm).astype(np.float32).tobytes() + np.concatenate(uv).astype(np.float32).tobytes()
                + np.concatenate(tan).astype(np.float32).tobytes() + np.concatenate(uv1).astype(np.float32).tobytes()
                + np.concatenate(ca).astype(np.float32).tobytes() + np.concatenate(idx).tobytes())
    for name in {s[k] for s in shapes for k in ('albedo', 'emission', 'normal', 'metal', 'albedo2', 'height')}:
        if not name or os.path.isfile(os.path.join(out, name + '.png')):
            continue
        # Every mip level the file holds, from the largest kept (<name>.png) down to 1 pixel (<name>.<level>.png): the
        # game samples its own levels, whose cut-out alpha keeps its coverage (the fan's fence: a quarter of the texels
        # below half alpha at every level), where levels made by averaging lose it and the holes stop being cut.
        try:
            data = romfs.read(f'TexToGo/{name}.txtg')
            img = decode_map(data)
        except (KeyError, OSError):
            img = None
        if img:
            w, h, rgba = img
            level, size = 1, max(w, h)
            while size > 1:
                size //= 2
                sub = decode_map(data, largest=size)
                if not sub or max(sub[0], sub[1]) != size:
                    break
                tiles.write_png(os.path.join(out, f'{name}.{level}.png'), sub[0], sub[1], sub[2], alpha=True)
                level += 1
            tiles.write_png(os.path.join(out, name + '.png'), w, h, rgba, alpha=True)
    info = {'format': FORMAT, 'shapes': shapes, 'vertices': int(len(P)), 'indices': int(ifirst),
            'min': P.min(0).round(4).tolist(), 'max': P.max(0).round(4).tolist()}
    with open(os.path.join(out, actor + '.json'), 'w', encoding='utf-8') as f:
        json.dump(info, f, separators=(',', ':'))
    return info


if __name__ == '__main__':
    r = t.RomFS()
    for a in sys.argv[1:]:
        i = export(r, a)
        print(a, 'no model' if i is None else f"{len(i['shapes'])} shapes, {i['vertices']} vertices")
