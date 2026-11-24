"""Readers for the game's UI layouts (BFLYT: textures, materials, panes) and their animations (BFLAN: per-frame curves
on material and vertex colours, texture patterns, visibility), as far as the map icons need them. Little-endian
files only (the Switch's).
"""
import struct


def _cstr(b):
    return b.split(b'\0', 1)[0].decode('utf-8', 'replace')


def _sections(data, magic):
    assert data[:4] == magic, data[:4]
    hdr = struct.unpack_from('<H', data, 6)[0]
    version = struct.unpack_from('<I', data, 8)[0]
    count = struct.unpack_from('<H', data, 0x10)[0]
    off = hdr
    for _ in range(count):
        kind = data[off:off + 4]
        size = struct.unpack_from('<I', data, off + 4)[0]
        yield kind, off, size, version
        off += size


class Layout:
    """textures: [name]; materials: [{name, black, white, textures: [name]}]; panes: [{kind, name, parent, alpha,
    size, translate, rotate, scale, material?, vertex_colors?, part?}]"""

    def __init__(self, data):
        self.textures, self.materials, self.panes = [], [], []
        stack, last = [], None
        for kind, off, size, version in _sections(data, b'FLYT'):
            body = off + 8
            if kind == b'txl1':
                n = struct.unpack_from('<H', data, body)[0]
                for i in range(n):
                    p = struct.unpack_from('<I', data, body + 4 + 4 * i)[0]
                    self.textures.append(_cstr(data[body + 4 + p:body + 4 + p + 128]))
            elif kind == b'mat1':
                n = struct.unpack_from('<H', data, body)[0]
                for i in range(n):
                    m = off + struct.unpack_from('<I', data, body + 4 + 4 * i)[0]
                    self.materials.append(self._material(data, m, version))
            elif kind in (b'pan1', b'pic1', b'txt1', b'wnd1', b'bnd1', b'prt1', b'scr1', b'ali1'):
                p = self._pane(data, body, kind)
                p['parent'] = stack[-1]['name'] if stack else None
                self.panes.append(p)
                last = p
            elif kind == b'pas1':
                stack.append(last)
            elif kind == b'pae1':
                stack.pop()

    # Combiner modes of a TEV stage (how a material's textures are combined) and blend factors, as numbered in the
    # layout format.
    TEV = ['Replace', 'Modulate', 'Add', 'Exclude', 'Interpolate', 'Subtract', 'Dodge', 'Burn', 'Overlay',
           'Indirect', 'BlendIndirect', 'EachIndirect']
    BLEND_OP = ['Disable', 'Add', 'Subtract', 'ReverseSubtract', 'SelectMin', 'SelectMax']
    BLEND_FACTOR = ['Zero', 'One', 'DestColor', 'DestInvColor', 'SrcAlpha', 'SrcInvAlpha', 'DestAlpha',
                    'DestInvAlpha', 'SrcColor', 'SrcInvColor']

    def _material(self, data, m, version):
        """A material: colours, textures with their transforms (translate x/y, rotate, scale x/y), TEV stages,
        alpha test and blend. Field order and the flag bits that say which blocks are present follow the layout
        format (version 8 and up: flags, then the colours)."""
        name = _cstr(data[m:m + 28])
        if version >> 24 >= 8:
            flags = struct.unpack_from('<I', data, m + 28)[0]
            black, white = tuple(data[m + 36:m + 40]), tuple(data[m + 40:m + 44])
            p = m + 44
        else:
            black, white = tuple(data[m + 28:m + 32]), tuple(data[m + 32:m + 36])
            flags = struct.unpack_from('<I', data, m + 36)[0]
            p = m + 40
        n_tex, n_mtx, n_gen = flags & 3, (flags >> 2) & 3, (flags >> 4) & 3
        n_tev = (flags >> 6) & 7
        has_alpha_cmp, has_blend = (flags >> 9) & 1, (flags >> 10) & 1
        has_blend_logic, has_ind = (flags >> 12) & 1, (flags >> 14) & 1
        n_proj = (flags >> 15) & 3
        # Thresholding alpha interpolation: the alpha is not lerp(black, white, a) but how far a lies from black's
        # alpha to white's, clamped (the beam rings: as black's alpha rises their fainter parts drop out first).
        threshold = bool((flags >> 18) & 1) if version >> 24 >= 8 else False
        texs, wraps = [], []
        for i in range(n_tex):
            idx, ws, wt = struct.unpack_from('<HBB', data, p)
            texs.append(self.textures[idx] if idx < len(self.textures) else idx)
            wraps.append((ws, wt))
            p += 4
        srts = []
        for i in range(n_mtx):
            srts.append(struct.unpack_from('<5f', data, p))
            p += 20
        gens = []
        for i in range(n_gen):
            gens.append(tuple(data[p:p + 4]))
            p += 16
        tevs = []
        for i in range(n_tev):
            c, a = data[p], data[p + 1]
            tevs.append((self.TEV[c] if c < len(self.TEV) else c, self.TEV[a] if a < len(self.TEV) else a))
            p += 4
        alpha_cmp = None
        if has_alpha_cmp:
            alpha_cmp = (data[p], struct.unpack_from('<f', data, p + 4)[0])
            p += 8
        blend = None
        if has_blend:
            op, src, dst = data[p], data[p + 1], data[p + 2]
            blend = (self.BLEND_OP[op], self.BLEND_FACTOR[src], self.BLEND_FACTOR[dst])
            p += 4
        if has_blend_logic:
            p += 4
        if has_ind:
            p += 12
        proj = []
        for i in range(n_proj):
            proj.append(struct.unpack_from('<4fI', data, p))
            p += 20
        return {'name': name, 'black': black, 'white': white, 'textures': texs, 'wraps': wraps, 'srts': srts,
                'texgens': gens, 'tev': tevs, 'alpha_compare': alpha_cmp, 'blend': blend, 'projection': proj,
                'threshold': threshold}

    @staticmethod
    def _pane(data, b, kind):
        alpha = data[b + 2]
        name = _cstr(data[b + 4:b + 28])
        tr = struct.unpack_from('<3f', data, b + 0x24)
        rot = struct.unpack_from('<3f', data, b + 0x30)
        sc = struct.unpack_from('<2f', data, b + 0x3C)
        sz = struct.unpack_from('<2f', data, b + 0x44)
        p = {'kind': kind.decode(), 'name': name, 'alpha': alpha, 'translate': tr, 'rotate': rot, 'scale': sc,
             'size': sz, 'visible': bool(data[b] & 1), 'origin': data[b + 1],
             # Bit 1 of the flags: the pane's alpha reaches its children (the UI library's InfluencedAlpha); when it
             # is clear, the children take their parents' alpha as if this pane had none of its own.
             'influenced': bool(data[b] & 2)}
        if kind == b'pic1':
            p['vertex_colors'] = [tuple(data[b + 0x4C + 4 * i:b + 0x50 + 4 * i]) for i in range(4)]
            p['material'] = struct.unpack_from('<H', data, b + 0x5C)[0]
            # Texture coordinates of the corners, per texture: top-left, top-right, bottom-left, bottom-right (u, v).
            n = data[b + 0x5E]
            p['texcoords'] = [[struct.unpack_from('<2f', data, b + 0x60 + 32 * i + 8 * k) for k in range(4)]
                              for i in range(n)]
        elif kind == b'prt1':
            p['part'] = _cstr(data[b + 0x54:b + 0x54 + 0x40])
        return p


class Animation:
    """tags: [{name, start, end}] (from pat1); frames; entries: [{name, kind ('pane'|'material'), curves: [{tag (FLMC,
    FLVC, FLTP, FLVI, FLPA, ...), target, type, keys: [(frame, value[, slope])]}]}]; textures: [name] for FLTP."""

    def __init__(self, data):
        self.tags, self.entries, self.textures, self.frames = [], [], [], 0
        for kind, off, size, _ in _sections(data, b'FLAN'):
            body = off + 8
            if kind == b'pat1':
                name_off = struct.unpack_from('<I', data, body + 4)[0]
                start, end = struct.unpack_from('<hh', data, body + 0x10)
                self.tags.append({'name': _cstr(data[off + name_off:off + name_off + 64]), 'start': start, 'end': end})
            elif kind == b'pai1':
                self.frames = struct.unpack_from('<H', data, body)[0]
                ntex, nent = struct.unpack_from('<HH', data, body + 4)
                ent_tbl = struct.unpack_from('<I', data, body + 8)[0]
                tex_tbl = body + 12
                for i in range(ntex):
                    p = struct.unpack_from('<I', data, tex_tbl + 4 * i)[0]
                    self.textures.append(_cstr(data[tex_tbl + p:tex_tbl + p + 128]))
                for i in range(nent):
                    e = off + struct.unpack_from('<I', data, off + ent_tbl + 4 * i)[0]
                    self.entries.append(self._entry(data, e))

    @staticmethod
    def _entry(data, e):
        name = _cstr(data[e:e + 28])
        ntags, target = data[e + 28], data[e + 29]
        curves = []
        for i in range(ntags):
            t = e + struct.unpack_from('<I', data, e + 32 + 4 * i)[0]
            tag = data[t:t + 4].decode('latin-1')
            n = data[t + 4]
            for j in range(n):
                c = t + struct.unpack_from('<I', data, t + 8 + 4 * j)[0]
                idx, tgt, ctype = data[c], data[c + 1], data[c + 2]
                nkeys = struct.unpack_from('<H', data, c + 4)[0]
                koff = c + struct.unpack_from('<I', data, c + 8)[0]
                keys = []
                for k in range(nkeys):
                    if ctype == 1:      # step: frame, u16 value
                        f, v = struct.unpack_from('<fH', data, koff + 8 * k)
                        keys.append((f, v))
                    else:               # hermite: frame, value, slope
                        keys.append(struct.unpack_from('<3f', data, koff + 12 * k))
                curves.append({'tag': tag, 'index': idx, 'target': tgt, 'type': ctype, 'keys': keys})
        return {'name': name, 'kind': 'material' if target == 1 else 'pane', 'curves': curves}
