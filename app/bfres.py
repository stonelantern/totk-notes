"""The parts of Tears of the Kingdom's BFRES (version 10) the dragons need: models (vertex buffers, shapes, the
skeleton, material texture names) and skeletal animations. Offsets are as the file has them, before loading
relocates them; the vertex and index buffers lie after the BFRES, at the offset its first word there gives (a
.bfres.mc unpacked by tools/mc_decode).

Layouts, worked out against the files and against the game's own loaded copy of Enemy_Dragon_Light_Far:
  FMDL  +08 name, +18 skeleton, +20 vertex buffers (FVTX, 0x58 each), +28 shapes (FSHP, 0x60 each),
        +38 materials (FMAT), +68 u16 counts: vertex buffers, shapes, materials
  FVTX  +08 attributes (0x10 each: name, u16 format, u16 offset, u16 buffer), +30 buffer sizes, +38 strides
        (0x10 apart), +48 u32 offset in the buffer area, u8 attribute count, u8 buffer count, +50 u32 vertex count,
        +54 u8 skin count (weights per vertex)
  FSHP  +08 name, +18 meshes (+18 u32 index offset in the buffer area, u32 primitive, u32 index format,
        u32 index count), +20 skin bone indices (u16), +50 u16 index, material, bone, vertex buffer, skin bone
        index count, u8 skin count
  FSKL  +10 bones (0x58 each: name, +20 u16 index, parent, i16 smooth and rigid matrix, +30 scale, rotation
        (Euler x, y, z, then 1), translation), +18 matrix-to-bone list (u16: the smooth matrices, then the rigid
        ones; a vertex's _i0 indexes it), +38 u16 bones, smooth matrices, rigid matrices
  FMAT  +08 name, +20 texture names
  FSKA  +08 name, +28 bone animations (0x38 each: name, curves, base values, +28 u32 flags, u8 x2, u8 curve count,
        u8 translate start), +40 u32 frame count
        Base values: scale (flag 0x08), rotation (0x10, 4 values), translation (0x20), each only if flagged;
        channels left out keep the bone's bind pose.
  curve (0x30): frames, keys, u16 flags (frame type, key type, curve type), u16 key count, u32 target (scale x, y,
        z at 0x04, translation at 0x10, rotation at 0x20), f32 start, end, scale, offset, delta (integer curves,
        types 4 and up: the offset is an i32)
  FMAA  +08 name, +28 material animations (0x40 each), +38 texture names (pattern animations), +58 u32 frame
        count, +62 u16 material animation count
        material animation: +00 name (the material's), +08 shader parameter animations (0x18 each: u64 the
        parameter's name hash, u16 first curve, float curve count, int curve count, first constant, constant
        count), +10 texture pattern animations (0x10 each: sampler name, u16 curve), +18 curves, +20 constants
        (u32 target byte offset in the parameter, value), +32 u16 parameter animation count, +34 pattern count,
        +36 constant count, +38 curve count
"""
import math
import struct

import numpy as np


class Reader:
    def __init__(self, data):
        self.d = data

    def u8(self, o): return self.d[o]
    def u16(self, o): return struct.unpack_from('<H', self.d, o)[0]
    def i16(self, o): return struct.unpack_from('<h', self.d, o)[0]
    def u32(self, o): return struct.unpack_from('<I', self.d, o)[0]
    def u64(self, o): return struct.unpack_from('<Q', self.d, o)[0]
    def f32s(self, o, n): return struct.unpack_from(f'<{n}f', self.d, o)

    def name(self, o):
        p = self.u64(o)
        n = self.u16(p)
        return self.d[p + 2:p + 2 + n].decode('utf-8', 'replace')


# Vertex attribute formats (u16): high byte the layout, low byte the number kind (1 unorm, 2 snorm, 3 uint,
# 5 float). Layouts: (components, bytes per component). An attribute may use fewer components than its layout has,
# and the next one then starts in the unused rest: positions (16 x4 half) use 3, bone indices and weights as many as
# the vertex buffer's skin count; so only the bytes up to the buffer's stride are read.
LAYOUTS = {0x02: (1, 1), 0x09: (2, 1), 0x0A: (3, 1), 0x0B: (4, 1), 0x12: (2, 2), 0x15: (4, 2), 0x17: (2, 4),
           0x18: (3, 4)}


def decode_attribute(raw, fmt, count):
    """(count, n) float32 values of one attribute, from (count, k) bytes (k: what the stride leaves from its
    offset)."""
    layout, kind = fmt >> 8, fmt & 0xFF
    if layout == 0x0E and kind == 2:                  # 10_10_10_2 snorm
        w = raw[:, :4].copy().view('<u4')[:, 0].astype(np.int64)
        out = np.empty((count, 3), np.float32)
        for k in range(3):
            c = (w >> (10 * k)) & 0x3FF
            out[:, k] = np.maximum(np.where(c >= 512, c - 1024, c) / 511.0, -1)
        return out
    if layout not in LAYOUTS:
        raise ValueError(f'attribute format {fmt:#x} not handled')
    n, size = LAYOUTS[layout]
    n = min(n, raw.shape[1] // size)
    b = raw[:, :n * size].copy()
    if size == 1:
        v = b.view(np.int8) if kind == 2 else b
    elif size == 2:
        v = b.view({5: '<f2', 2: '<i2'}.get(kind, '<u2'))
    else:
        v = b.view({5: '<f4', 2: '<i4'}.get(kind, '<u4'))
    v = v.astype(np.float32)
    if kind == 1:
        v /= float(2 ** (8 * size) - 1)
    elif kind == 2:
        v = np.maximum(v / float(2 ** (8 * size - 1) - 1), -1)
    return v


def euler_matrix(rx, ry, rz):
    """Rotation matrix of Euler angles applied X, then Y, then Z (BFRES' Euler XYZ)."""
    cx, sx, cy, sy, cz, sz = math.cos(rx), math.sin(rx), math.cos(ry), math.sin(ry), math.cos(rz), math.sin(rz)
    X = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    Z = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return Z @ Y @ X


def srt_matrix(s, r, t):
    m = np.eye(4)
    m[:3, :3] = euler_matrix(*r[:3]) * np.asarray(s)[None, :]
    m[:3, 3] = t
    return m


class Model:
    def __init__(self, data, index=0):
        r = self.r = Reader(data)
        fres_size = r.u32(0x1C)
        self.base = r.u32(fres_size)              # where the buffer area starts
        model = r.u64(0x28) + 0x78 * index
        assert data[model:model + 4] == b'FMDL'
        self.name = r.name(model + 8)
        n_vtx, n_shp, n_mat = r.u16(model + 0x68), r.u16(model + 0x6A), r.u16(model + 0x6C)
        self.skeleton = self._skeleton(r.u64(model + 0x18))
        self.materials = [self._material(r.u64(model + 0x38) + i * 0xB0) for i in range(n_mat)]
        vtx = r.u64(model + 0x20)
        self.vertex_buffers = [self._vertices(vtx + 0x58 * i) for i in range(n_vtx)]
        shp = r.u64(model + 0x28)
        self.shapes = [self._shape(shp + 0x60 * i) for i in range(n_shp)]

    def _skeleton(self, o):
        r = self.r
        assert r.d[o:o + 4] == b'FSKL'
        bones_at = r.u64(o + 0x10)
        n, n_smooth, n_rigid = r.u16(o + 0x38), r.u16(o + 0x3A), r.u16(o + 0x3C)
        bones = []
        for i in range(n):
            b = bones_at + 0x58 * i
            bones.append({'name': r.name(b), 'parent': r.i16(b + 0x22), 'smooth': r.i16(b + 0x24),
                          'rigid': r.i16(b + 0x26), 'scale': r.f32s(b + 0x30, 3), 'rotate': r.f32s(b + 0x3C, 4),
                          'translate': r.f32s(b + 0x4C, 3)})
        mtb = r.u64(o + 0x18)
        matrix_to_bone = [r.u16(mtb + 2 * i) for i in range(n_smooth + n_rigid)]
        return {'bones': bones, 'matrix_to_bone': matrix_to_bone, 'smooth': n_smooth}

    def _material(self, o):
        r = self.r
        assert r.d[o:o + 4] == b'FMAT', hex(o)
        n_tex = r.u8(o + 0xA2)
        tex = r.u64(o + 0x20)
        # The material's shader parameters as one block of floats (+0x58 the block, the u16 at +0xA8 its size in bytes):
        # colours, strengths and scales whose names are in the shader archive, not here, so they are kept by offset.
        block = r.u64(o + 0x58)
        params = list(r.f32s(block, r.u16(o + 0xA8) // 4)) if block else []
        # The material's render state, a list of string values (pointer array at +0x40; the names of its entries are in
        # the shader archive): among them the blend mode, 'opaque', 'mask' (alpha cut-out) or 'translucent', and 'seal'
        # for a decal (drawn onto other surfaces, not a surface of its own).
        states = []
        at = r.u64(o + 0x40)
        for k in range(24):
            try:
                p = r.u64(at + 8 * k)
                n = r.u16(p)
                states.append(r.d[p + 2:p + 2 + n].decode('latin1') if n < 40 else '')
            except (struct.error, IndexError):
                states.append('')
        # The sampler each texture is bound to (+0x38, a name dictionary in the textures' order): _a0 albedo, _n0
        # normal, _mt0 metal, _e0 emission, as the game's G-buffer shaders take them (docs/RESEARCH.md 'The lighting'); a common
        # texture (CmnTex_<hash>: a white or a flat one) can stand in any of them.
        samplers = []
        try:
            d = r.u64(o + 0x38)
            if d and r.u32(d) == 0 and r.u32(d + 4) == n_tex:
                samplers = [r.name(d + 8 + 0x10 * (i + 1) + 8) for i in range(n_tex)]
        except (struct.error, IndexError):
            samplers = []
        return {'name': r.name(o + 8), 'textures': [r.name(tex + 8 * i) for i in range(n_tex)], 'params': params,
                'samplers': samplers,
                # 'custom': blended by the state's blend entries (add, src_alpha, one_minus_src_alpha): the Zonai
                # container's glass.
                'mode': next((v for v in states if v in ('opaque', 'mask', 'translucent', 'custom')), 'opaque'),
                # The faces drawn: 'front' (back faces culled: 96 of the 97 materials of the Autobuild parts), 'both'.
                'face': next((v for v in states if v in ('front', 'back', 'both')), 'front'),
                'decal': 'seal' in states}

    def _vertices(self, o):
        r = self.r
        assert r.d[o:o + 4] == b'FVTX'
        attrs_at, sizes, strides = r.u64(o + 8), r.u64(o + 0x30), r.u64(o + 0x38)
        pool, n_attr, n_buf = r.u32(o + 0x48), r.u8(o + 0x4C), r.u8(o + 0x4D)
        count, skin = r.u32(o + 0x50), r.u8(o + 0x54)
        bufs, at = [], self.base + pool
        for k in range(n_buf):
            stride, size = r.u32(strides + 0x10 * k), r.u32(sizes + 0x10 * k)
            bufs.append((at, stride))
            at += size
        # Buffers follow each other in the pool, each aligned as the sizes array says (they are stored padded).
        attrs = {}
        for k in range(n_attr):
            a = attrs_at + 0x10 * k
            name, fmt, off, buf = r.name(a), r.u16(a + 8), r.u16(a + 0xC), r.u16(a + 0xE)
            start, stride = bufs[buf]
            raw = np.frombuffer(r.d, np.uint8, count * stride, start).reshape(count, stride)[:, off:]
            attrs[name] = decode_attribute(raw, fmt, count)
        return {'count': count, 'skin': skin, 'attrs': attrs}

    def _shape(self, o):
        r = self.r
        assert r.d[o:o + 4] == b'FSHP'
        mesh = r.u64(o + 0x18)
        ioff, prim, ifmt, icount = r.u32(mesh + 0x20), r.u32(mesh + 0x24), r.u32(mesh + 0x28), r.u32(mesh + 0x2C)
        dt = {0: np.uint8, 1: np.uint16, 2: np.uint32}[ifmt]
        indices = np.frombuffer(r.d, dt, icount, self.base + ioff).astype(np.uint32)
        index, mat, bone, vbuf, n_skin_bones = (r.u16(o + 0x50 + 2 * k) for k in range(5))
        skin_bones_at = r.u64(o + 0x20)
        skin_bones = [r.u16(skin_bones_at + 2 * k) for k in range(n_skin_bones)]
        return {'name': r.name(o + 8), 'material': mat, 'bone': bone, 'vertex_buffer': vbuf, 'primitive': prim,
                'indices': indices, 'skin_bones': skin_bones, 'skin': r.u8(o + 0x5A)}


# ---- skeletal animation

def _curve_values(r, c, frame_count):
    """The curve sampled at every whole frame 0..frame_count (inclusive): (target byte offset, values)."""
    frames_at, keys_at = r.u64(c), r.u64(c + 8)
    flags, n = r.u16(c + 0x10), r.u16(c + 0x12)
    target = r.u32(c + 0x14)
    start, end, scale, offset, delta = r.f32s(c + 0x18, 5)
    ftype, ktype, ctype = flags & 3, (flags >> 2) & 3, (flags >> 4) & 7
    if ctype >= 4:                                     # integer (and boolean) curves: an integer offset, no scale
        scale, offset = 1.0, struct.unpack_from('<i', r.d, c + 0x24)[0]
    if ftype == 0:
        frames = np.array(r.f32s(frames_at, n))
    elif ftype == 1:
        frames = np.frombuffer(r.d, '<i2', n, frames_at).astype(np.float64) / 32.0
    else:
        frames = np.frombuffer(r.d, np.uint8, n, frames_at).astype(np.float64)
    per = {0: 4, 1: 2, 2: 1, 3: 0}.get(ctype, 1)       # cubic: 4 coefficients a key; linear: 2; baked/step: 1
    kdt = {0: '<f4', 1: '<i2', 2: 'i1'}[ktype]
    keys = np.frombuffer(r.d, kdt, n * per, keys_at).astype(np.float64).reshape(n, per)
    keys = keys * scale
    keys[:, 0] += offset
    out = np.empty(frame_count + 1)
    for f in range(frame_count + 1):
        x = min(max(f, frames[0]), frames[-1])
        i = int(np.searchsorted(frames, x, side='right')) - 1
        i = min(max(i, 0), n - 1)
        k = keys[i]
        if ctype == 0:
            span = (frames[i + 1] - frames[i]) if i + 1 < n else 1.0
            t = (x - frames[i]) / span if span else 0.0
            out[f] = k[0] + k[1] * t + k[2] * t * t + k[3] * t * t * t
        elif ctype == 1:
            span = (frames[i + 1] - frames[i]) if i + 1 < n else 1.0
            t = (x - frames[i]) / span if span else 0.0
            out[f] = k[0] + k[1] * t
        else:
            out[f] = k[0]
    return target, out


# A curve's target -> its column in skeletal_animation's arrays.
CHANNEL = {0x04: 0, 0x08: 1, 0x0C: 2, 0x20: 3, 0x24: 4, 0x28: 5, 0x2C: 6, 0x10: 7, 0x14: 8, 0x18: 9}


def skeletal_animation(data, name):
    """{'frames': n, 'bones': {bone name: (n + 1, 10) array of scale x3, rotate x3 (Euler), pad, translate x3}}
    for the named FSKA; channels the animation leaves alone are None in the array's place (NaN)."""
    r = Reader(data)
    i = -1
    while True:
        i = data.find(b'FSKA', i + 1)
        if i < 0:
            raise KeyError(name)
        if r.name(i + 8) == name:
            break
    frame_count = r.u32(i + 0x40)
    n_bones = r.u16(i + 0x4C)
    arr = r.u64(i + 0x28)
    out = {}
    for k in range(n_bones):
        b = arr + 0x38 * k
        flags = r.u32(b + 0x28)
        n_curves = r.u8(b + 0x2E)        # (0x2D and 0x2F: the first rotation and translation curves, not needed here)
        vals = np.full((frame_count + 1, 10), np.nan)
        base = r.u64(b + 0x10)
        pos = 0
        if flags & 0x08:                              # base scale
            vals[:, 0:3] = r.f32s(base, 3)
            pos = 3
        if flags & 0x10:                              # base rotate (4 values)
            vals[:, 3:7] = r.f32s(base + 4 * pos, 4)
            pos += 4
        if flags & 0x20:                              # base translate
            vals[:, 7:10] = r.f32s(base + 4 * pos, 3)
        curves = r.u64(b + 8)
        for c in range(n_curves):
            target, v = _curve_values(r, curves + 0x30 * c, frame_count)
            ch = CHANNEL.get(target)
            if ch is not None:
                vals[:, ch] = v
        out[r.name(b)] = vals
    return {'frames': frame_count, 'bones': out}


# ---- material animation

def material_animations(data):
    """{name: {'frames': n, 'materials': {material: {'params': {name hash: {target byte offset: value or
    (n + 1) array}}, 'patterns': {sampler: [texture name a frame]}}}}} for every FMAA in an .anim BFRES: the
    colour (fcl), shader parameter (fsp), texture SRT (fts) and texture pattern (ftp) animations."""
    r = Reader(data)
    out = {}
    i = -1
    while True:
        i = data.find(b'FMAA', i + 1)
        if i < 0:
            return out
        frames = r.u32(i + 0x58)
        n_mat = r.u16(i + 0x62)
        mats_at, tex_at = r.u64(i + 0x28), r.u64(i + 0x38)
        materials = {}
        for k in range(n_mat):
            m = mats_at + 0x40 * k
            n_par, n_pat, n_const, n_curve = (r.u16(m + 0x32 + 2 * j) for j in range(4))
            curves = [_curve_values(r, r.u64(m + 0x18) + 0x30 * j, frames) for j in range(n_curve)]
            consts = [(r.u32(r.u64(m + 0x20) + 8 * j), r.f32s(r.u64(m + 0x20) + 8 * j + 4, 1)[0])
                      for j in range(n_const)]
            params = {}
            for j in range(n_par):
                p = r.u64(m + 8) + 0x18 * j
                first, n_float, n_int, first_const, n_c = (r.u16(p + 8 + 2 * q) for q in range(5))
                vals = {t: v for t, v in consts[first_const:first_const + n_c]}
                vals.update({t: v for t, v in curves[first:first + n_float + n_int]})
                params[r.d[p:p + 8].hex()] = vals
            patterns = {}
            for j in range(n_pat):
                p = r.u64(m + 0x10) + 0x10 * j
                _, idx = curves[r.u16(p + 8)]
                patterns[r.name(p)] = [r.name(tex_at + 8 * int(t)) for t in idx]
            materials[r.name(m)] = {'params': params, 'patterns': patterns}
        out[r.name(i + 8)] = {'frames': frames, 'materials': materials}
