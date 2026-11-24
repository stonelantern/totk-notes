"""The dragons as the map draws them: each one's model, skinned to its skeleton, its flying loop (Wait) and its
textures, from the game's files, into cache/dragons/ for the page (web/dragon3d.js):

  dragons.json      per model: shapes (material, texture, index and vertex counts and where they are in the .bin),
                    bone count, frame count and the loop's length in seconds; per dragon: its model and textures
  <model>.bin       per shape: positions (f32 x3), normals (f32 x3), UVs (f32 x2), second UVs (f32 x2), 4 bone indices
                    (u16, into the bones used), 4 weights (f32), indices (u32); then each used bone's inverse bind
                    matrix (f32 3 x 4), then per frame of the loop each one's posed model-space matrix (f32 3 x 4)
  <texture>.png     the textures, decoded

The full-detail models are used: Enemy_Dragon for the elemental dragons (their actors name its distant version,
Enemy_Dragon_Far, which has the same skeleton; the full one is the same dragon close up, with the same animation
project Enemy_Dragon_Animation and the 4096-pixel textures), and Enemy_Dragon_Light, which the flying Light Dragon's
actor (Enemy_Dragon_Light_001) names as its model project, Enemy_Dragon_Light_Far being its distant version; with
Enemy_Dragon_Light_Animation.

Their looks are the material animations beside each model (Enemy_Dragon.anim, Enemy_Dragon_Light.anim):
  Dragon_Color_ftp   the elemental dragons' albedos: frame 0 Fire, 1 Ice, 2 Electric, per material (the horns'
                     base, Mt_HornBody, takes each one's Horn_Alb, the rest its Body_Alb; the eyes' emission map
                     its Eye_*_Emc, the eyes' albedo the Eye_*_Alb of the same element)
  EmmMskScroll_<element>_fcl, Dragon_Eye_<element>_fcl, Dragon_Light_Luminance_fcl
                     the colour each material's emission map glows in (Dinraal orange, Naydra cyan, Farosh a
                     flickering yellow-green; HDR values, several times 1)
  EmmMskScroll_fsp, Dragon_Eye_fsp, Dragon_Light_Luminance_fsp
                     its brightness over the loop
The three elemental dragons share Dinraal's emission maps (their materials name them; the colour animation alone
differs). Each glow is the colour times the brightness, brought into 0..1 by 1 - exp(-GLOW_EXPOSURE x), sampled
GLOW_SAMPLES times over the longer of the two loops.

Every material is opaque, with no alpha test (each one's render info: "opaque", alpha test "false"); the body
albedo's alpha is not transparency but where the belly scales show: where it is low, the material's
Scale_Stomach_Alb, laid out by the second UVs, takes its place (the page mixes the two by it).
Models are .bfres.mc, unpacked by tools/mc_decode (MeshCodec).

  dragonmodel.py              builds cache/dragons
  dragonmodel.py pose KIND F  renders kind at frame F to cache/dragons/pose.png (checking the skinning)
"""
import os
import subprocess
import sys
import tempfile

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bfres          # noqa: E402
import totkfmt as t   # noqa: E402

OUT = os.path.join(t.DATA, 'dragons')
DECODER_NAMES = ('mc_decode.exe',)
# The full models (Enemy_Dragon_Far and Enemy_Dragon_Light_Far, the distant versions, have a third and a sixth of
# their triangles). The Light Dragon's hair piece (Enemy_Dragon_Light_Hair) is a separate 1-unit model,
# left out.
MODELS = {
    'Enemy_Dragon': {'mc': 'Model/Enemy_Dragon.Enemy_Dragon.bfres.mc',
                     'anim': 'Model/Enemy_Dragon_Animation.anim.bfres.zs', 'clip': 'Wait'},
    'Enemy_Dragon_Light': {'mc': 'Model/Enemy_Dragon_Light.Enemy_Dragon_Light.bfres.mc',
                           'anim': 'Model/Enemy_Dragon_Light_Animation.anim.bfres.zs', 'clip': 'Wait'},
}
# The textures are 4096 x 2048 at most; the largest mip up to this size is taken (the map shows a dragon a few
# hundred pixels long at most).
TEXTURE_SIZE = 1024
# Each model's material animations: the file, its texture pattern animation (None: the model's own textures) and its
# looping brightness animations.
LOOKS = {
    'Enemy_Dragon': {'anim': 'Model/Enemy_Dragon.anim.bfres.zs', 'pattern': 'Dragon_Color_ftp',
                     'brightness': ('EmmMskScroll_fsp', 'Dragon_Eye_fsp')},
    'Enemy_Dragon_Light': {'anim': 'Model/Enemy_Dragon_Light.anim.bfres.zs', 'pattern': None,
                           'brightness': ('Dragon_Light_Luminance_fsp',)},
}
# Each dragon: its model, its frame of the pattern animation and its colour animations.
DRAGONS = {
    'Fire': ('Enemy_Dragon', 0, ('EmmMskScroll_Fire_fcl', 'Dragon_Eye_Fire_fcl')),
    'Ice': ('Enemy_Dragon', 1, ('EmmMskScroll_Ice_fcl', 'Dragon_Eye_Ice_fcl')),
    'Electric': ('Enemy_Dragon', 2, ('EmmMskScroll_Thunder_fcl', 'Dragon_Eye_Thunder_fcl')),
    'Light': ('Enemy_Dragon_Light', None, ('Dragon_Light_Luminance_fcl',)),
}
# The shader parameters (by name hash): the emission colour, and the emission brightness (the eyes have their own).
EMISSION_COLOUR = '2141b30325ea0319'
EMISSION_BRIGHTNESS = ('a4a95c80465e35e5', '6d1ed22b6e832ed2')
GLOW_EXPOSURE = 0.22     # Dinraal's mane then glows the orange of its Compendium picture
GLOW_SAMPLES = 64
# Shapes for another dragon's horns (the Far model has all three; Fire has Horn_Model, Ice and Electric theirs).
HORNS = {'Fire': 'Horn_Model', 'Ice': 'Ice_Horn_Model', 'Electric': 'Thunder_Horn_Model'}
UI_FPS = 30


def decoder():
    """The MeshCodec helper: beside this program (packaged) or in tools/mc_decode (built)."""
    for d in (os.path.dirname(sys.executable), HERE, os.path.join(HERE, '..', 'build', 'mc'),
              getattr(sys, '_MEIPASS', HERE)):
        for n in DECODER_NAMES:
            p = os.path.join(d, n)
            if os.path.isfile(p):
                return p
    return None


# The helper takes 0.10 s for each dragon model and 0.49 s for the largest of the game's 12,396 .bfres.mc files
# (Model/UnitedActor_b1aaf9b3.Group00, 19.9 MB; timed three times each, 2026-11-17). One still running after
# DECODE_TIMEOUT, over a hundred times that, has hung: it is stopped, and the caller falls back (the dragons stay
# pictures, a build's part is drawn without its model).
DECODE_TIMEOUT = 60


def unpack(romfs, path):
    """The .bfres of a .bfres.mc, through the MeshCodec helper. RuntimeError, with the helper's own message, when it
    fails or hangs."""
    exe = decoder()
    if not exe:
        raise FileNotFoundError('mc_decode.exe (tools/mc_decode) not found')
    with tempfile.TemporaryDirectory() as tmp:
        src, dst = os.path.join(tmp, 'in.mc'), os.path.join(tmp, 'out.bfres')
        with open(src, 'wb') as f:
            f.write(romfs.read(path))
        try:
            subprocess.run([exe, src, dst], check=True, capture_output=True, timeout=DECODE_TIMEOUT,
                           creationflags=0x08000000)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f'mc_decode did not finish {path} in {DECODE_TIMEOUT} s') from None
        except subprocess.CalledProcessError as e:
            said = (e.stderr or b'').decode('utf-8', 'replace').strip()[-300:]
            raise RuntimeError(f'mc_decode failed on {path} (exit code {e.returncode})' + (f': {said}' if said else '')) from None
        with open(dst, 'rb') as f:
            return f.read()


def bind_world(skel):
    """Each bone's model-space matrix in the bind pose."""
    out = []
    for b in skel['bones']:
        m = bfres.srt_matrix(b['scale'], b['rotate'], b['translate'])
        out.append(out[b['parent']] @ m if b['parent'] >= 0 else m)
    return out


def posed_world(skel, anim, frame):
    """Each bone's model-space matrix at a frame of the animation (bind values where it leaves a channel)."""
    out = []
    for b in skel['bones']:
        v = anim['bones'].get(b['name'])
        s, r, tr = list(b['scale']), list(b['rotate'][:3]), list(b['translate'])
        if v is not None:
            row = v[min(frame, len(v) - 1)]
            s = [row[k] if not np.isnan(row[k]) else s[k] for k in range(3)]
            r = [row[3 + k] if not np.isnan(row[3 + k]) else r[k] for k in range(3)]
            tr = [row[7 + k] if not np.isnan(row[7 + k]) else tr[k] for k in range(3)]
        m = bfres.srt_matrix(s, r, tr)
        out.append(out[b['parent']] @ m if b['parent'] >= 0 else m)
    return out


def skinned_shapes(model, skip=()):
    """Each shape as model-space vertices weighted to bones: positions, normals, UVs, bone indices (4, into the
    skeleton) and weights, indices. Rigid shapes (one bone a vertex, in that bone's space) and unskinned ones (the
    shape's bone) are moved into model space with weight 1 on their bone."""
    skel = model.skeleton
    W = bind_world(skel)
    mtb = skel['matrix_to_bone']
    out = []
    for s in model.shapes:
        if s['name'] in skip:
            continue
        vb = model.vertex_buffers[s['vertex_buffer']]
        a = vb['attrs']
        n = vb['count']
        pos = a['_p0'][:, :3].astype(np.float64)
        nrm = a['_n0'][:, :3].astype(np.float64) if '_n0' in a else np.tile([0.0, 1.0, 0.0], (n, 1))
        # The tangent (xyz) and the bitangent's sign (w), for normal maps (web/build3d.js); none: along x.
        tan = a['_t0'][:, :4].astype(np.float64) if '_t0' in a and a['_t0'].shape[1] >= 4 else np.tile([1.0, 0.0, 0.0, 1.0], (n, 1))
        # The vertex colour's alpha (a glow layer's weight in the game's layered materials, web/build3d.js); none: 1.
        calpha = a['_c0'][:, 3].astype(np.float32) if '_c0' in a and a['_c0'].shape[1] >= 4 else np.ones(n, np.float32)
        uv = a['_u0'][:, :2] if '_u0' in a else np.zeros((n, 2), np.float32)
        uv1 = a['_u1'][:, :2] if '_u1' in a else uv
        bones = np.zeros((n, 4), np.int32)
        weights = np.zeros((n, 4), np.float32)
        if s['skin'] >= 2:
            k = min(s['skin'], 4)
            idx = a['_i0'][:, :k].astype(np.int64)
            bones[:, :k] = np.array(mtb)[idx]
            w = a['_w0'][:, :k] if '_w0' in a else np.ones_like(idx, np.float32)
            weights[:, :w.shape[1]] = w
            weights /= np.maximum(weights.sum(1, keepdims=True), 1e-6)
        else:
            if s['skin'] == 1:
                # One index; past 255 its second byte is the high byte (the Light Dragon's eyes and horns, on
                # rigid matrices 306 to 311, are 8-bit x3 attributes reading 50, 1 and so on).
                i0 = a['_i0'].astype(np.int64)
                b = np.array(mtb)[i0[:, 0] + (256 * i0[:, 1] if i0.shape[1] > 1 else 0)]
            else:
                b = np.full(n, s['bone'])
            bones[:, 0] = b
            weights[:, 0] = 1
            for bi in np.unique(b):
                sel = b == bi
                m = W[bi]
                pos[sel] = pos[sel] @ m[:3, :3].T + m[:3, 3]
                nrm[sel] = nrm[sel] @ m[:3, :3].T
                tan[sel, :3] = tan[sel, :3] @ m[:3, :3].T
        nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-6)
        tan[:, :3] /= np.maximum(np.linalg.norm(tan[:, :3], axis=1, keepdims=True), 1e-6)
        out.append({'name': s['name'], 'material': model.materials[s['material']], 'pos': pos.astype(np.float32),
                    'nrm': nrm.astype(np.float32), 'tan': tan.astype(np.float32), 'calpha': calpha, 'uv': uv.astype(np.float32), 'uv1': uv1.astype(np.float32), 'bones': bones.astype(np.uint8)
                    if bones.max() < 256 else bones, 'weights': weights, 'indices': s['indices']})
    return out


def skin_matrices(model, anim, frame):
    """(bones, 3, 4) posed-world x inverse-bind for one frame."""
    W = bind_world(model.skeleton)
    P = posed_world(model.skeleton, anim, frame)
    return np.array([(p @ np.linalg.inv(w))[:3] for p, w in zip(P, W)], np.float32)


# ---- textures (TexToGo/<name>.txtg: a 0x50-byte header with u16 width and height at 8, then each mip as a zstd
# frame, its blocks in the Switch's block-linear layout; mips too small for a GOB are stored linearly). The format
# is told here by the first mip's size: 16 bytes a 4 x 4 block, BC3 (a BC4 alpha block then a BC1 colour block);
# 8, BC1, or BC4 for the single-channel emission masks (_Emm).

def decode_txtg(data, single=False, largest=TEXTURE_SIZE, bc5=False):
    """(width, height, RGBA bytes) of a texture's largest mip no wider or taller than `largest`, or None. bc5: 16 bytes a
    block are two one-channel blocks (red, green), not BC3 (partmodel.decode_map says which by the format byte)."""
    import ctypes
    import struct
    import tiles
    try:
        from compression import zstd
    except ImportError:
        from backports import zstd
    w, h = struct.unpack_from('<HH', data, 8)
    at = data.find(bytes.fromhex('28b52ffd'), 0x50)
    if at < 0:
        return None
    rest, level, mip = data[at:], 0, None
    first = None
    while True:
        o = zstd.ZstdDecompressor()
        mip = o.decompress(rest)
        if first is None:
            first = len(mip)
        if max(w >> level, h >> level) <= largest or not o.unused_data:
            break
        rest, level = o.unused_data, level + 1
    # Bytes a block, from the first mip (BC1 and BC4 8, BC3 16).
    bpb = 16 if first >= ((w + 3) // 4) * ((h + 3) // 4) * 16 else 8
    w, h = max(1, w >> level), max(1, h >> level)
    nx, ny = (w + 3) // 4, (h + 3) // 4
    # Block height (in 8-row GOBs) as the GPU picks it for this many block rows, up to 16.
    gobs = 1
    while gobs < 16 and gobs * 8 < ny:
        gobs *= 2
    lin = ctypes.create_string_buffer(nx * ny * bpb)
    if tiles._dll.unswizzle(mip, len(mip), nx, ny, bpb, gobs.bit_length() - 1, lin):
        lin = ctypes.create_string_buffer(mip[:nx * ny * bpb])
    raw = lin.raw[:nx * ny * bpb]
    out = ctypes.create_string_buffer(w * h * 4)
    if bpb == 8 or bc5:
        tiles._dll.bc_decode(raw, w, h, 5 if bc5 else 4 if single else 1, out)
        return w, h, out.raw
    blocks = np.frombuffer(raw, np.uint8).reshape(-1, 16)
    tiles._dll.bc_decode(blocks[:, 8:].tobytes(), w, h, 1, out)
    rgba = np.frombuffer(out.raw, np.uint8).reshape(h, w, 4).copy()
    tiles._dll.bc_decode(blocks[:, :8].tobytes(), w, h, 4, out)
    rgba[:, :, 3] = np.frombuffer(out.raw, np.uint8).reshape(h, w, 4)[:, :, 0]
    return w, h, rgba.tobytes()


# ---- export

FRAME_STEP = 2      # every other frame of the loop is kept; the page blends between them


def texture_of(material, suffixes, swap):
    for name in material['textures']:
        name = swap.get(name, name)
        if name.endswith(suffixes):
            return name
    return None


def swaps(textures, pattern, frame):
    """{the material's texture: the one the pattern animation puts in its place} at a frame (samplers _a0 and _e0,
    the material's first two textures). The eyes' albedo is the Eye_*_Alb of their emission map's element (the
    pattern's albedo curve for them reads one texture past it)."""
    if not pattern:
        return {}
    out = {}
    for k, sampler in enumerate(('_a0', '_e0')):
        names = pattern['patterns'].get(sampler)
        if names and k < len(textures):
            out[textures[k]] = names[min(frame, len(names) - 1)]
    eye = out.get(textures[1]) if len(textures) > 1 else None
    if eye and eye.startswith('Enemy_Dragon_Eye_') and eye.endswith('_Emc'):
        out[textures[0]] = eye[:-4] + '_Alb'
    return out


def glow(material, colours, brightness):
    """The material's emission colour over its loop, GLOW_SAMPLES samples of [r, g, b] in 0..1; None if its colour
    animation leaves it unlit."""
    colour = next((a['materials'][material]['params'].get(EMISSION_COLOUR) for a in colours
                   if material in a['materials']), None)
    if not colour:
        return None
    level = next((v for a in brightness if material in a['materials']
                  for h, p in a['materials'][material]['params'].items() if h in EMISSION_BRIGHTNESS
                  for v in [p.get(0)] if v is not None), 1.0)
    span = max([a['frames'] for a in colours + brightness] or [1])

    def at(v, f, frames):
        if not hasattr(v, '__len__'):
            return float(v)
        return float(v[int(f) % max(frames, 1)])
    out = []
    for k in range(GLOW_SAMPLES):
        f = k * span / GLOW_SAMPLES
        frames = max(a['frames'] for a in colours)
        lv = at(level, f, max(a['frames'] for a in brightness) if brightness else 1)
        out.append([round(1 - float(np.exp(-GLOW_EXPOSURE * at(colour.get(c * 4, 0.0), f, frames) * lv)), 3)
                    for c in range(3)])
    return {'samples': out, 'seconds': span / UI_FPS}


def export(romfs=None, out=OUT):
    """Writes dragons.json, a .bin per model and the textures (see the module's docstring)."""
    import tiles
    r = romfs or t.RomFS()
    os.makedirs(out, exist_ok=True)
    # The page draws the models only when dragons.json is there (web/dragon3d.js; pictures otherwise), and it is
    # written last: an export that stops part way must not leave the old one describing the new, half-written files.
    try:
        os.remove(os.path.join(out, 'dragons.json'))
    except FileNotFoundError:
        pass
    import time
    manifest = {'models': {}, 'dragons': {}, 'version': int(time.time())}   # the page asks for the files by it
    textures = set()
    for mname, spec in MODELS.items():
        model = bfres.Model(unpack(r, spec['mc']))
        anim = bfres.skeletal_animation(r.read(spec['anim']), spec['clip'])
        shapes = skinned_shapes(model)
        # Only the bones vertices use, numbered in a list of their own.
        used = sorted({int(b) for sh in shapes for b, w in zip(sh['bones'].ravel(), sh['weights'].ravel()) if w > 0})
        remap = np.zeros(max(used) + 1, np.int64)
        remap[used] = np.arange(len(used))
        blob = bytearray()
        info = []
        for sh in shapes:
            n = len(sh['pos'])
            bones = remap[np.minimum(sh["bones"].astype(np.int64), len(remap) - 1)].astype(np.uint16)
            parts = [sh['pos'], sh['nrm'], sh['uv'], sh['uv1'], bones, sh['weights'].astype(np.float32),
                     sh['indices'].astype(np.uint32)]
            at = len(blob)
            for p in parts:
                blob += np.ascontiguousarray(p).tobytes()
                while len(blob) % 4:
                    blob += bytes(1)
            info.append({'name': sh['name'], 'material': sh['material']['name'], 'vertices': n,
                         'indices': len(sh['indices']), 'offset': at, 'textures': sh['material']['textures']})
        frames = list(range(0, anim['frames'], FRAME_STEP))
        # Each used bone's inverse bind matrix, then per frame its posed model-space matrix: the page bends the posed
        # bones along the dragon's rail before multiplying the two (web/dragon3d.js).
        inv_at = len(blob)
        W = bind_world(model.skeleton)
        blob += np.array([np.linalg.inv(W[b])[:3] for b in used], np.float32).tobytes()
        mats_at = len(blob)
        for f in frames:
            P = posed_world(model.skeleton, anim, f)
            blob += np.array([P[b][:3] for b in used], np.float32).tobytes()
        with open(os.path.join(out, mname + '.bin'), 'wb') as f:
            f.write(bytes(blob))
        allpos = np.concatenate([sh['pos'] for sh in shapes])
        manifest['models'][mname] = {
            'shapes': info, 'bones': len(used), 'frames': len(frames), 'matrices': mats_at, 'inverse_bind': inv_at,
            'seconds': anim['frames'] / UI_FPS, 'min': allpos.min(0).tolist(), 'max': allpos.max(0).tolist()}
    anims = {m: bfres.material_animations(r.read(spec['anim'])) for m, spec in LOOKS.items()}
    for kind, (mname, frame, colour_names) in DRAGONS.items():
        shapes = manifest['models'][mname]['shapes']
        horns = {f'{h}__Mt_Horn' for k, h in HORNS.items() if k != kind} if mname == 'Enemy_Dragon' else set()
        a = anims[mname]
        pattern = a.get(LOOKS[mname]['pattern'])
        colours = [a[n] for n in colour_names if n in a]
        brightness = [a[n] for n in LOOKS[mname]['brightness'] if n in a]
        looks = []
        for i, sh in enumerate(shapes):
            if sh['name'] in horns:
                continue
            mat = {'textures': sh['textures']}
            swap = swaps(sh['textures'], (pattern or {}).get('materials', {}).get(sh['material']), frame or 0)
            # The albedo; a material with none named so (the Light Dragon's eye rims) has a common texture first.
            alb = texture_of(mat, ('_Alb',), swap) or (sh['textures'][0] if sh['textures'] else None)
            lit = glow(sh['material'], colours, brightness)
            emc = texture_of(mat, ('_Emc', '_Emm'), swap) if lit else None
            belly = texture_of(mat, ('_Scale_Stomach_Alb',), swap)
            textures.update(x for x in (alb, emc, belly) if x)
            looks.append({'shape': i, 'albedo': alb, 'emission': emc, 'belly': belly, 'glow': lit if emc else None})
        manifest['dragons'][kind] = {'model': mname, 'shapes': looks}
    placeholders = set()
    for name in sorted(textures):
        try:
            dec = decode_txtg(r.read(f'TexToGo/{name}.txtg'), single=name.endswith('_Emm'))
        except (KeyError, OSError):
            dec = None
        if dec and min(dec[0], dec[1]) < 4:
            placeholders.add(name)      # a 1 x 1 stand-in (the Light Dragon's fur has no glow of its own)
        if dec:
            tiles.write_png(os.path.join(out, name + '.png'), dec[0], dec[1], dec[2], alpha=True)
        else:
            print('texture not decoded:', name)
    for d in manifest['dragons'].values():
        for sh in d['shapes']:
            if sh['emission'] in placeholders:
                sh['emission'] = None
    t.write_json(os.path.join(out, 'dragons.json'), manifest)
    return manifest


def render(shapes, mats, size=512, out='pose.png', view='top'):
    """A flat-shaded, z-buffered picture of the posed shapes seen from above or the side (checking only)."""
    import tiles
    pts, tris = [], []
    for sh in shapes:
        M = mats[sh['bones'].astype(np.int64)]                       # (n, 4, 3, 4)
        p = np.concatenate([sh['pos'], np.ones((len(sh['pos']), 1), np.float32)], 1)
        v = np.einsum('nkij,nj->nki', M, p)
        v = (v * sh['weights'][:, :, None]).sum(1)
        base = sum(len(x) for x in pts)
        pts.append(v)
        tris.append(sh['indices'].reshape(-1, 3) + base)
    P = np.concatenate(pts)
    if view == 'side':                    # looking along x: z across, y up
        P = np.stack([P[:, 2], P[:, 0], -P[:, 1]], 1)
    T = np.concatenate(tris)
    lo, hi = P.min(0), P.max(0)
    scale = (size - 8) / max(hi[0] - lo[0], hi[2] - lo[2])
    X = (P[:, 0] - lo[0]) * scale + 4
    Y = (P[:, 2] - lo[2]) * scale + 4
    Z = P[:, 1]
    img = np.zeros((size, size, 4), np.uint8)
    zb = np.full((size, size), -1e9)
    for a, b, c in T:
        e1, e2 = P[b] - P[a], P[c] - P[a]
        nz = np.cross(e1, e2)
        nn = np.linalg.norm(nz)
        if nn == 0:
            continue
        light = 0.25 + 0.75 * abs(nz[1] / nn)
        xs, ys = (X[a], X[b], X[c]), (Y[a], Y[b], Y[c])
        x0, x1 = int(max(min(xs), 0)), int(min(max(xs) + 1, size - 1))
        y0, y1 = int(max(min(ys), 0)), int(min(max(ys) + 1, size - 1))
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        d = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(d) < 1e-9:
            continue
        l1 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / d
        l2 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / d
        l3 = 1 - l1 - l2
        inside = (l1 >= 0) & (l2 >= 0) & (l3 >= 0)
        z = l1 * Z[a] + l2 * Z[b] + l3 * Z[c]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        win = inside & (z > sub)
        sub[win] = z[win]
        col = int(255 * light)
        img[y0:y1 + 1, x0:x1 + 1][win] = (col, col, col, 255)
    tiles.write_png(out, size, size, img.tobytes(), alpha=True)


if __name__ == '__main__':
    r = t.RomFS()
    if not sys.argv[1:]:
        m = export(r)
        for k, v in m['models'].items():
            print(k, len(v['shapes']), 'shapes', v['bones'], 'bones', v['frames'], 'frames')
    if sys.argv[1:2] == ['pose']:
        kind, frame = sys.argv[2], int(sys.argv[3])
        view = sys.argv[4] if len(sys.argv) > 4 else 'top'
        mname = DRAGONS[kind][0]
        spec = MODELS[mname]
        model = bfres.Model(unpack(r, spec['mc']))
        anim = bfres.skeletal_animation(r.read(spec['anim']), spec['clip'])
        skip = {f'{h}__Mt_Horn' for k, h in HORNS.items() if k != kind}
        shapes = skinned_shapes(model, skip)
        os.makedirs(OUT, exist_ok=True)
        mats = skin_matrices(model, anim, frame)
        render(shapes, mats, out=os.path.join(OUT, f'pose_{view}_{frame}.png'), view=view)
        print(len(shapes), 'shapes,', anim['frames'], 'frames')
