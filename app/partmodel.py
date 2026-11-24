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
import re
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t   # noqa: E402

OUT = os.path.join(t.DATA, 'parts')
TEXTURES = 7         # the textures' own format (the .textures marker): 6 every mip level the file holds, 7 BC5 read
BC5_FORMAT = 7       # (the texture file's byte 0x3C for a BC5 texture: decode_map)
FORMAT = 10          # in each <actor>.json: bumped when what is written changes, so the app exports it again (and
                     # with TEXTURES: a new TEXTURES clears every texture, and a part kept would point to none)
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
    # Byte 0x3C 7: BC5, two channels (the Korok's normal maps and the like: the frame dump of 2026-11-24 shows them
    # bound as BC5; read as BC3 they came out as noise, also for the 8 Autobuild parts with such a normal map).
    img = dm.decode_txtg(data, single=data[0x13] in (0, 3, 4), largest=largest, bc5=data[0x3C] == BC5_FORMAT)
    if not img:
        return None
    return _channels(data, img)


def _channels(data, img):
    """img (width, height, RGBA) with the header's channel order (bytes 0x14 to 0x17, decode_map) applied."""
    w, h, rgba = img
    src = np.frombuffer(rgba, np.uint8).reshape(-1, 4)
    out = np.empty_like(src)
    for k, code in enumerate(data[0x14:0x18]):
        c = code & 7
        out[:, k] = src[:, c] if c < 4 else (0 if c == 4 else 255)
    return w, h, out.tobytes()


# The ground's own materials (TexToGo/MaterialAlb.txtg: 121 layers of 1024 x 1024, 11 mip levels each), which some
# objects take their colour from instead of a texture of their own: the Korok rocks (Obj_LiftRock*_A_01, material
# Mt_Rock_WhiteRock_A, samplers tma MaterialAlb and tmc MaterialCmb). Which layer is in the material's parameters: 5, 6
# and 25 hold it alike for the three rocks (white 4, Gerudo 21, Eldin 31; found 2026-11-24 by comparing the three
# models, whose material and geometry are otherwise the same, and checked by the layers' look: grey stone, sandy brown).
# A layer is exported as its own texture, <array>_Layer<NNN>.
TERRAIN_ARRAYS = {'MaterialAlb'}
LAYER_PARAM = 5


def terrain_albedo(mat, bound):
    """The name a material's colour is exported by when it takes it from the ground's texture array ('MaterialAlb_Layer004'
    for layer 4: bound to the sampler tma, the layer its parameter LAYER_PARAM), else None."""
    params = mat.get('params') or ()
    if bound.get('tma') not in TERRAIN_ARRAYS or len(params) <= LAYER_PARAM:
        return None
    layer = float(params[LAYER_PARAM])
    whole = np.isfinite(layer) and layer == int(layer) and 0 <= layer < 1000
    return f"{bound['tma']}_Layer{int(layer):03d}" if whole else None


def txtg_surfaces(data):
    """{(layer, mip): (offset, size)} of a texture file's compressed pieces: a 0x50-byte header (the u16 at 0 its size;
    width, height and layers u16 at 8, 10 and 12; mip levels the byte at 14), then (u16 layer, u8 mip, u8 count) for each
    piece, then (u32 size, u32 flags) for each, then the pieces (zstd frames) in that order."""
    import struct
    hs = struct.unpack_from('<H', data, 0)[0]
    layers, mips = struct.unpack_from('<H', data, 12)[0], data[14]
    n = layers * mips
    at, out = hs + 12 * n, {}
    for i in range(n):
        layer, mip, count = struct.unpack_from('<HBB', data, hs + 4 * i)
        if count != 1:
            return {}           # (pieces holding several surfaces: a layout not seen, not read)
        size = struct.unpack_from('<I', data, hs + 4 * n + 8 * i)[0]
        out[(layer, mip)] = (at, size)
        at += size
    return out


def decode_layer(data, layer, largest=TEXTURE_MAX):
    """(width, height, RGBA) of one layer of an array texture at its largest mip no larger than `largest`, or None.
    Only the format these arrays are in (byte 0x3C 1: ASTC 8 x 8 blocks, block-linear as the GPU lays them out; each
    piece's size checked against it)."""
    import ctypes
    import struct
    import tiles
    try:
        from compression import zstd
    except ImportError:
        from backports import zstd
    if data[0x3C] != 1:
        return None
    w0, h0 = struct.unpack_from('<HH', data, 8)
    pieces = txtg_surfaces(data)
    mip = 0
    while max(w0 >> mip, h0 >> mip) > largest and (layer, mip + 1) in pieces:
        mip += 1
    if (layer, mip) not in pieces:
        return None
    at, size = pieces[(layer, mip)]
    raw = zstd.ZstdDecompressor().decompress(data[at:at + size])
    w, h = max(1, w0 >> mip), max(1, h0 >> mip)
    if len(raw) < ((w + 7) // 8) * ((h + 7) // 8) * 16:
        return None
    gobs = 1
    while gobs < 16 and gobs * 8 < (h + 7) // 8:
        gobs *= 2
    out = ctypes.create_string_buffer(w * h * 4)
    if tiles._dll.astc_decode_swizzled(raw, len(raw), w, h, 8, 8, gobs.bit_length() - 1, 1, out) != 0:
        return None
    return _channels(data, (w, h, out.raw))


def export(romfs, actor, out=OUT):
    """Writes the actor's model (see the module's docstring); returns its json, or None if it has no model."""
    import bfres
    import dragonmodel as dm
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
    if KOROK_PART.match(actor):
        return korok_export(romfs, actor, out)
    path = model_path(romfs, actor)
    if path is None:
        return None
    model = bfres.Model(dm.unpack(romfs, path))
    return _write(romfs, actor, out, dm.skinned_shapes(model))


def _write(romfs, actor, out, items, baked=None):
    """Writes <actor>.json, .bin and the textures (the module's docstring) for model-space shapes as
    dragonmodel.skinned_shapes gives them. baked: {texture name: (the game's texture it is made from, f)}, a texture
    the game colours as it draws (the Korok parts, korok_export): f((w, h, RGBA)) -> (w, h, RGBA) at every level."""
    import dragonmodel as dm
    import tiles
    baked = baked or {}
    shapes, pos, nrm, uv, tan, uv1, ca, idx = [], [], [], [], [], [], [], []
    vfirst = ifirst = 0
    for s in items:
        mat = s['material']
        # Each map by the sampler the material binds it to (bfres 'samplers'), else by its name's suffix.
        bound = dict(zip(mat.get('samplers') or (), mat['textures']))
        albedo = bound.get('_a0') or dm.texture_of(mat, ('_Alb',), {})
        albedo = s.get('albedo') or albedo or terrain_albedo(mat, bound)
        emission = bound.get('_e0') or dm.texture_of(mat, ('_Emm',), {})
        normal = s.get('normal') or bound.get('_n0') or dm.texture_of(mat, ('_Nrm',), {})
        metal = bound.get('_mt0') or dm.texture_of(mat, ('_Mtl',), {})
        # A layered material (the game's shaders 9ff2037c6a0abffb, bf10feafc81cb7c4): a second albedo (_a1) shown where
        # the first's alpha is low, seen through a height map (_gn0).
        albedo2, height = bound.get('_a1'), bound.get('_gn0')
        n, k = len(s['pos']), len(s['indices'])
        shapes.append({'name': s['name'], 'material': mat['name'], 'albedo': albedo, 'emission': emission,
                       'normal': normal, 'metal': metal, 'albedo2': albedo2, 'height': height,
                       'mode': mat.get('mode', 'opaque'), 'decal': bool(mat.get('decal')), 'face': mat.get('face', 'front'),
                       'params': [round(float(v), 5) if np.isfinite(v) else 0.0 for v in mat.get('params', ())],   # not NaN: json would be invalid
                       **({'emissionColor': s['emission_color']} if s.get('emission_color') else {}),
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
        src, bake = baked.get(name, (name, None))
        base, _, layer = src.partition('_Layer')
        arr = base in TERRAIN_ARRAYS and layer.isdigit()
        dec = (lambda d, largest=TEXTURE_MAX: decode_layer(d, int(layer), largest)) if arr else decode_map
        if bake:
            dec = (lambda d, largest=TEXTURE_MAX, dec=dec, bake=bake: (lambda i: i and bake(i))(dec(d, largest)))
        try:
            data = romfs.read(f'TexToGo/{base if arr else src}.txtg')
            img = dec(data)
        except Exception:       # (a texture this build keeps otherwise: the model without it, not no model)
            img = None
        if img:
            w, h, rgba = img
            level, size = 1, max(w, h)
            while size > 1:
                size //= 2
                sub = dec(data, largest=size)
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


# ---- the Korok friends' figures (web/korok.js: the picture of a Korok friend; importer.korok_puzzles)
#
# A Korok is put together from UMii parts, coloured as the game draws them (read from a frame dump of a Korok friend,
# 2026-11-24, docs/RESEARCH.md "How the game colours a Korok"): its body (UMii_Korogu_BodyC_M_000, the friend's own
# UMiiParam: Body Type C, Number0), its mask (UMii_Korogu_Face_M_<KorokMask>, on the body's Head bone: the mask's draw
# stood exactly at the posed Head) and its backpack (UMii_Korogu_BackPack_C_000, its root on Spine_1: the backpack's
# first matrix in the dump is the body's posed Spine_1 to 1e-4). Each look is in the Korok's own map entry
# (KorokSkinColor 0-4, KorokMask 0-8, KorokBackpackColor 0-11). Its leaves: KorokLeftPlant and KorokRightPlant 1 put
# a leaf in that hand (UMii_Korogu_Plant<L|R>_C_000), 0 none (a second dump, 2026-11-24, at a friend with 1 and 1: two
# leaf draws, one exactly on the posed Weapon_L bone, with its axes; the friend of the first dump, 0 and 0, had none).
# (C_000 or C_001 for a 1: the dump cannot tell them apart, both 1638 indices; their shapes are nearly the same.)
#
# Three kinds of part, each exported as an object of its own with its colours baked into its albedo (build3d.js draws
# a texture as it is):
#   KorokFig_Body_<skin>          the body, posed (POSE)
#   KorokFig_Face_<mask>_<skin>   the mask and its nose, at the Head bone's place
#   KorokFig_Pack_<colour>        the backpack, at Spine_1's place
#   KorokFig_Plant_<0 left, 1 right>  a hand's leaf, on its Weapon_L or Weapon_R bone
KOROK_PART = re.compile(r'KorokFig_(Body|Face|Pack|Plant)_(\d+)(?:_(\d+))?$')
KOROK_PLANTS = (('KorokLeftPlant', 'UMii_Korogu_PlantL_C_000', 'Weapon_L'),
                ('KorokRightPlant', 'UMii_Korogu_PlantR_C_000', 'Weapon_R'))
KOROK_BODY = 'UMii_Korogu_BodyC_M_000'
KOROK_FACE = 'UMii_Korogu_Face_M_{:03d}'
KOROK_PACK = 'UMii_Korogu_BackPack_C_000'
KOROK_SKINS, KOROK_MASKS, KOROK_PACKS = 5, 9, 12
# The pose: the friend's actor plays 'Wait' by itself (Component/ASInfo/DefaultPlayWait, AutoPlayASName), its
# passenger animation's Default_Wait; its first frame. (The dump's own pose matched no frame exactly: in the game it
# is blended and the head turns toward Link.)
KOROK_POSE = ('Model/UMii_Korogu_Body_M_Passenger_Animation.anim.bfres.zs', 'Default_Wait', 0)
# The colours, from the material animations that hold them (a frame each; the shader's constant buffer c11 held the
# frame the Korok's map entry names). The body and the nose: albedo = w * A + (1 - w) * B per channel (fs
# 184560bdb433b81a), w the albedo texture (the body's a one-channel BC4, the nose's an sRGB BC1 read as linear).
KOROK_SKIN = {'Mt_Korogu_Body': ('Model/UMii_Korogu_Body.anim.bfres.zs', 'UMii_Korogu_Body_ColorChange_fcl'),
              'Mt_Korogu_Nose': ('Model/UMii_Korogu_Face.anim.bfres.zs', 'UMii_Korogu_Face_ColorChange_fcl')}
KOROK_SKIN_A, KOROK_SKIN_B = '2141b30325ea0319', 'c330a3b6b40f27f3'
# The backpack (fs 752c4591fa34e9f6): albedo = base x lerp(1, favourite, ClrMsk_00) x lerp(1, second, ClrMsk_01),
# its colours the Favorite_Color and Sub_Color_1 animations' frame KorokBackpackColor. (Which mask goes with which
# colour: the favourite of the dump's backpack, dark brown, covers the bag, ClrMsk_00's area; the lighter second
# colour its flap, ClrMsk_01's: the materials' own order of samplers, _cm0 and _cm1.)
KOROK_PACK_ANIM = 'Model/UMii_Korogu_BackPack_C_000.anim.bfres.zs'
KOROK_FAV = ('UMii_Korogu_BackPack_C_000_Favorite_Color_fcl', 'c330a3b6b40f27f3')
KOROK_SUB = ('UMii_Korogu_BackPack_C_000_Sub_Color_1_fcl', '2129c1662532932b')
# The lantern's glow (Mt_Lanthanum): the backpack's NightGlow_fsp, colour 0x2141b30325ea0319 (1, 0.3, 0.08) x strength
# 0xa4a95c80465e35e5 (5.28 to 6.14, flickering; its first frame). It plays by day too: the frame dump's emission target
# has the lantern orange (tone-mapped 0.79, 0.54, 0.24). The emission map's red is taken as build3d.js takes it for the
# other glowing materials (the lantern's own shader was not read). Kept in the part (emissionColor), not by the
# material's name: the Autobuild backpack's picture was not checked for it.
KOROK_GLOW = ('Model/UMii_Korogu_BackPack_C_Animation.anim.bfres.zs', 'NightGlow_fsp', 'Mt_Lanthanum',
              '2141b30325ea0319', 'a4a95c80465e35e5')
# The gloss: these materials' shaders (the body's and nose's, the mask's db9998081a0ac0b4, the backpack's) take it from
# their _s0 map's red, not from the normal map's blue as the Autobuild parts' do (build3d.js reads the blue): baked
# into the normal map's blue.
KOROK_GLOSS = {'Mt_Korogu_Body', 'Mt_Korogu_Nose', 'Mt_Korogu_Face', 'Mt_BackPack_Body'}


def srgb_to_linear(c):
    c = np.asarray(c, np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb8(c):
    c = np.clip(np.asarray(c, np.float64), 0, 1)
    s = np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)
    return np.round(s * 255).astype(np.uint8)


def fcl_colour(anims, anim, material, param, frame):
    """(r, g, b) of a colour animation (bfres.material_animations' result) at a frame."""
    vals = anims[anim]['materials'][material]['params'][param]
    return tuple(float(np.atleast_1d(vals[o])[min(frame, len(np.atleast_1d(vals[o])) - 1)]) for o in (0, 4, 8))


def skin_mix(a, b, linear_w):
    """The body's and the nose's albedo: per channel w * a + (1 - w) * b (linear colours), as RGBA bytes (sRGB)."""
    def f(img):
        w, h, rgba = img
        px = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
        wt = linear_w(px[..., :3])
        lin = wt * np.asarray(a) + (1 - wt) * np.asarray(b)
        out = np.empty((h, w, 4), np.uint8)
        out[..., :3] = linear_to_srgb8(lin)
        out[..., 3] = 255
        return w, h, out.tobytes()
    return f


def _resample(m, w, h):
    """A one-channel map (h0, w0) resampled bilinearly to (h, w), texel centres aligned (as the GPU samples it)."""
    h0, w0 = m.shape
    ys = np.clip((np.arange(h) + 0.5) * h0 / h - 0.5, 0, h0 - 1)
    xs = np.clip((np.arange(w) + 0.5) * w0 / w - 0.5, 0, w0 - 1)
    y0, x0 = np.floor(ys).astype(int), np.floor(xs).astype(int)
    y1, x1 = np.minimum(y0 + 1, h0 - 1), np.minimum(x0 + 1, w0 - 1)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    top = m[y0][:, x0] * (1 - fx) + m[y0][:, x1] * fx
    bot = m[y1][:, x0] * (1 - fx) + m[y1][:, x1] * fx
    return top * (1 - fy) + bot * fy


def pack_mix(fav, sub, mask0, mask1):
    """The backpack's albedo: base x lerp(1, fav, mask0) x lerp(1, sub, mask1) in linear light; the masks (0..1 arrays)
    resampled to each level's size."""
    def f(img):
        w, h, rgba = img
        px = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
        m0, m1 = _resample(mask0, w, h)[..., None], _resample(mask1, w, h)[..., None]
        lin = srgb_to_linear(px[..., :3] / 255) * (1 + m0 * (np.asarray(fav) - 1)) * (1 + m1 * (np.asarray(sub) - 1))
        out = np.empty((h, w, 4), np.uint8)
        out[..., :3] = linear_to_srgb8(lin)
        out[..., 3] = 255
        return w, h, out.tobytes()
    return f


def gloss_mix(spm):
    """A normal map with the gloss (spm, 0..1, resampled to each level's size) in its blue, opaque."""
    def f(img):
        w, h, rgba = img
        px = np.frombuffer(rgba, np.uint8).reshape(h, w, 4).copy()
        px[..., 2] = np.round(_resample(spm, w, h) * 255).astype(np.uint8)
        px[..., 3] = 255
        return w, h, px.tobytes()
    return f


def _cache(romfs):
    """What the Korok parts read once, kept with the game files it was read from (another game: read again)."""
    return romfs.__dict__.setdefault('_korok_cache', {})


def _korok_model(romfs, name):
    import bfres
    import dragonmodel as dm
    cache = _cache(romfs)
    if name not in cache:
        cache[name] = bfres.Model(dm.unpack(romfs, f'Model/{name}.{name}.bfres.mc'))
    return cache[name]


def korok_pose(romfs):
    """(the body model, its bones' skin matrices at KOROK_POSE (bones, 3, 4), each bone's posed model-space 4 x 4)."""
    import bfres
    import dragonmodel as dm
    cache = _cache(romfs)
    if 'pose' not in cache:
        model = _korok_model(romfs, KOROK_BODY)
        path, anim_name, frame = KOROK_POSE
        anim = bfres.skeletal_animation(romfs.read(path), anim_name)
        world = dm.posed_world(model.skeleton, anim, frame)
        cache['pose'] = (model, dm.skin_matrices(model, anim, frame), world)
    return cache['pose']


def _posed(s, mats):
    """A skinned_shapes shape moved to the pose (its vertices by their bones' skin matrices and weights)."""
    b = s['bones'].astype(np.int64)
    M = np.einsum('nk,nkij->nij', s['weights'].astype(np.float64), mats.astype(np.float64)[b])
    out = dict(s)
    out['pos'] = (np.einsum('nij,nj->ni', M[:, :, :3], s['pos']) + M[:, :, 3]).astype(np.float32)
    for k in ('nrm',):
        v = np.einsum('nij,nj->ni', M[:, :, :3], s[k])
        out[k] = (v / np.maximum(np.linalg.norm(v, axis=1, keepdims=True), 1e-6)).astype(np.float32)
    t3 = np.einsum('nij,nj->ni', M[:, :, :3], s['tan'][:, :3])
    t3 /= np.maximum(np.linalg.norm(t3, axis=1, keepdims=True), 1e-6)
    out['tan'] = np.concatenate([t3, s['tan'][:, 3:4]], 1).astype(np.float32)
    return out


def korok_figure(romfs, dyn):
    """The parts of a Korok friend as the picture draws them, [[part, 3 x 4 row-major matrix]], for its map entry's
    looks (dyn), or None when one is missing or out of range."""
    try:
        skin, mask, colour = (int(dyn[k]) for k in ('KorokSkinColor', 'KorokMask', 'KorokBackpackColor'))
    except (KeyError, TypeError, ValueError):
        return None
    if not (0 <= skin < KOROK_SKINS and 0 <= mask < KOROK_MASKS and 0 <= colour < KOROK_PACKS):
        return None
    import dragonmodel as dm
    model, _, world = korok_pose(romfs)
    names = [b['name'] for b in model.skeleton['bones']]
    bind = dm.bind_world(model.skeleton)

    def at(bone, axes=False):
        # The part at the bone's posed place without the bone's own axes: posed x inverse bind, then the bone's bind
        # position (the dump: the mask's matrix is the body's skin matrix for Head with Head's bind translation, the
        # backpack's root the same for Spine_1, both to 1e-4; the bones' axes are turned against the model's).
        # A leaf in a hand takes the bone's own axes too (axes: the posed bone's matrix as it is; the second dump's
        # leaf sat on Weapon_L's posed origin to 1e-4, its axes within the hand's pose).
        i = names.index(bone)
        if axes:
            return [round(float(v), 5) for v in world[i][:3].reshape(-1)]
        m = world[i] @ np.linalg.inv(bind[i])
        m[:3, 3] += m[:3, :3] @ bind[i][:3, 3]
        return [round(float(v), 5) for v in m[:3].reshape(-1)]
    one = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0]
    parts = [[f'KorokFig_Body_{skin}', one], [f'KorokFig_Face_{mask}_{skin}', at('Head')],
             [f'KorokFig_Pack_{colour}', at('Spine_1')]]
    for side, (key, _, bone) in enumerate(KOROK_PLANTS):
        if str(dyn.get(key)) == '1':
            parts.append([f'KorokFig_Plant_{side}', at(bone, axes=True)])
    return parts


def korok_export(romfs, name, out):
    """Writes one Korok part (KOROK_PART), or returns None for a name out of range."""
    import bfres
    import dragonmodel as dm
    kind, a, b = KOROK_PART.match(name).groups()
    a, b = int(a), int(b) if b is not None else None
    baked = {}
    if kind == 'Body' and a < KOROK_SKINS and b is None:
        model, mats, _ = korok_pose(romfs)
        items = [_posed(s, mats) for s in dm.skinned_shapes(model)]
    elif kind == 'Face' and a < KOROK_MASKS and b is not None and b < KOROK_SKINS:
        # (the mask's shadow shape, Mt_Korogu_Face_Shadow, has no textures and writes no colour in the game: left out)
        items = [s for s in dm.skinned_shapes(_korok_model(romfs, KOROK_FACE.format(a))) if s['material']['textures']]
    elif kind == 'Pack' and a < KOROK_PACKS and b is None:
        items = dm.skinned_shapes(_korok_model(romfs, KOROK_PACK))
    elif kind == 'Plant' and a < len(KOROK_PLANTS) and b is None:
        items = dm.skinned_shapes(_korok_model(romfs, KOROK_PLANTS[a][1]))
    else:
        return None
    skin = a if kind == 'Body' else b
    for s in items:
        mat = s['material']
        bound = dict(zip(mat.get('samplers') or (), mat['textures']))
        src = bound.get('_a0')
        # (each baked texture named by everything it is made from: one shared by two parts is the same texture)
        if mat['name'] in KOROK_GLOSS and bound.get('_n0') and bound.get('_s0'):
            w, h, px = decode_map(romfs.read(f'TexToGo/{bound["_s0"]}.txtg'), 1024)
            s['normal'] = f'KorokFig_{bound["_n0"]}_G_{bound["_s0"]}'
            baked[s['normal']] = (bound['_n0'], gloss_mix(np.frombuffer(px, np.uint8).reshape(h, w, 4)[..., 0] / 255))
        if mat['name'] in KOROK_SKIN:
            anims = bfres.material_animations(romfs.read(KOROK_SKIN[mat['name']][0]))
            anim = KOROK_SKIN[mat['name']][1]
            ca = fcl_colour(anims, anim, mat['name'], KOROK_SKIN_A, skin)
            cb = fcl_colour(anims, anim, mat['name'], KOROK_SKIN_B, skin)
            # (the body's BC4 is a plain value; the nose's sRGB BC1 is read as linear by the GPU)
            weight = (lambda rgb: rgb[..., :1] / 255) if mat['name'] == 'Mt_Korogu_Body' else (lambda rgb: srgb_to_linear(rgb / 255))
            s['albedo'] = f'KorokFig_{src}_S{skin}'
            baked[s['albedo']] = (src, skin_mix(ca, cb, weight))
        elif mat['name'] == 'Mt_BackPack_Body':
            anims = bfres.material_animations(romfs.read(KOROK_PACK_ANIM))
            fav = fcl_colour(anims, KOROK_FAV[0], mat['name'], KOROK_FAV[1], a)
            sub = fcl_colour(anims, KOROK_SUB[0], mat['name'], KOROK_SUB[1], a)
            masks = []
            for k in ('_cm0', '_cm1'):
                w, h, px = decode_map(romfs.read(f'TexToGo/{bound[k]}.txtg'), 1024)
                masks.append(np.frombuffer(px, np.uint8).reshape(h, w, 4)[..., 0] / 255)
            s['albedo'] = f'KorokFig_{src}_C{a}'
            baked[s['albedo']] = (src, pack_mix(fav, sub, *masks))
        elif mat['name'] == KOROK_GLOW[2]:
            anims = bfres.material_animations(romfs.read(KOROK_GLOW[0]))
            colour = fcl_colour(anims, KOROK_GLOW[1], mat['name'], KOROK_GLOW[3], 0)
            strength = float(np.atleast_1d(anims[KOROK_GLOW[1]]['materials'][mat['name']]['params'][KOROK_GLOW[4]][0])[0])
            s['emission_color'] = [round(c * strength, 5) for c in colour]
    return _write(romfs, name, out, items, baked)


if __name__ == '__main__':
    r = t.RomFS()
    for a in sys.argv[1:]:
        i = export(r, a)
        print(a, 'no model' if i is None else f"{len(i['shapes'])} shapes, {i['vertices']} vertices")
