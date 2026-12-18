"""Checks app/layout.py's readers on made-up files written here from the layout format (CI has no game files): an
animation with a pane entry, a material entry and an entry for a pane's user data (target 2: TotK's stamina wheel
animates its shader's __CUS_Vec2_0 that way, and the reader took such an entry for a pane's and failed, 2026-12-18),
and a layout whose material is drawn by a shader of the game's own (flag bit 20, its name after the projections)
with the user data that shader reads after its picture.

  test_layout.py          runs every check; exit code 1 if one fails
"""
import struct

from testkit import check, done, patched
import layout as L
import iconparts

VERSION = 0x09000000        # (TotK's layouts: version 9, read as the word at + 8)


def file(magic, sections):
    """A layout or animation file: the 0x14-byte header, then the sections (magic, body) each with its 8-byte head."""
    body = b''.join(m + struct.pack('<I', 8 + len(b)) + b for m, b in sections)
    head = magic + struct.pack('<HHIIH2x', 0xFEFF, 0x14, VERSION, 0x14 + len(body), len(sections))
    return head + body


def name28(s):
    return s.encode().ljust(28, b'\0')


def curve(tag_index, target, keys):
    """One hermite curve: index, target, type 2, the key count, the keys' offset from the curve, the keys."""
    head = struct.pack('<BBBxH2xI', tag_index, target, 2, len(keys), 12)
    return head + b''.join(struct.pack('<3f', *k) for k in keys)


def step_curve(tag_index, target, keys):
    """One step curve (visibility): type 1, each key a frame and a u16 value in 8 bytes."""
    head = struct.pack('<BBBxH2xI', tag_index, target, 1, len(keys), 12)
    return head + b''.join(struct.pack('<fH2x', f, v) for f, v in keys)


def tag(magic, curves):
    """A tag: its magic, the curve count, each curve's offset from the tag, the curves."""
    offs, at, blobs = [], 8 + 4 * len(curves), []
    for c in curves:
        offs.append(at)
        blobs.append(c)
        at += len(c)
    return magic + struct.pack('<B3x', len(curves)) + struct.pack(f'<{len(offs)}I', *offs) + b''.join(blobs)


def pane_entry(name, target, tags):
    """A pane (0) or material (1) entry: name, tag count, target, the tags' offsets from the entry, the tags."""
    offs, at, blobs = [], 32 + 4 * len(tags), []
    for t in tags:
        offs.append(at)
        blobs.append(t)
        at += len(t)
    return name28(name) + struct.pack('<BB2x', len(tags), target) + struct.pack(f'<{len(offs)}I', *offs) + b''.join(blobs)


def user_entry(name, tags_users):
    """A user data entry (target 2): name, tag count, target 2, then where the tags' offsets are and where the user data
    names are (both from the entry); the offsets (from the entry), the tags, and the names' table (offsets from the
    table, one per tag) with the names."""
    n = len(tags_users)
    tags_at = 40
    at = tags_at + 4 * n
    offs, blobs = [], []
    for t, _ in tags_users:
        offs.append(at)
        blobs.append(t)
        at += len(t)
    names_at = at
    strings, noffs, sat = [], [], 4 * n
    for _, u in tags_users:
        noffs.append(sat)
        s = u.encode() + b'\0'
        s += b'\0' * (-len(s) % 4)
        strings.append(s)
        sat += len(s)
    return (name28(name) + struct.pack('<BB2xII', n, 2, tags_at, names_at) + struct.pack(f'<{n}I', *offs)
            + b''.join(blobs) + struct.pack(f'<{n}I', *noffs) + b''.join(strings))


def animation(frames, entries):
    """pai1: frame count, no textures, the entry count and the entries' table's offset from the section."""
    table_at = 8 + 12           # (from the section's start: its head, then the body's 12 bytes)
    offs, at = [], table_at + 4 * len(entries)
    for e in entries:
        offs.append(at)
        at += len(e)
    body = struct.pack('<H2xHHI', frames, 0, len(entries), table_at) + struct.pack(f'<{len(offs)}I', *offs) + b''.join(entries)
    return file(b'FLAN', [(b'pai1', body)])


def test_animation():
    keys_tx = [(0.0, 5.0, 0.0), (10.0, 15.0, 0.0)]
    keys_col = [(0.0, 242.0, 0.0), (11.0, 0.0, 0.0)]
    keys_x = [(1.0, 0.01, 0.01), (200.0, 2.0, 0.01)]
    keys_y = [(0.0, 0.0, 0.01), (100.0, 1.0, 0.01)]
    a = L.Animation(animation(300, [
        pane_entry('N_Gauge_00', 0, [tag(b'FLPA', [curve(0, 0, keys_tx)])]),
        pane_entry('P_GaugeMain_00', 1, [tag(b'FLMC', [curve(0, 4, keys_col)])]),
        user_entry('P_GaugeMain_00', [(tag(b'FLEU', [curve(0, 0, keys_x)]), '__CUS_Vec2_0'),
                                      (tag(b'FLEU', [curve(1, 0, keys_y)]), '__CUS_Vec2_2')]),
    ]))
    check('three entries read', len(a.entries) == 3 and a.frames == 300, [e['name'] for e in a.entries])
    pane, mat, user = a.entries
    check('a pane entry', pane['kind'] == 'pane' and pane['curves'][0]['tag'] == 'FLPA'
          and [tuple(k) for k in pane['curves'][0]['keys']] == keys_tx and 'user' not in pane['curves'][0])
    check('a material entry', mat['kind'] == 'material' and mat['curves'][0]['target'] == 4
          and [tuple(k) for k in mat['curves'][0]['keys']] == keys_col)
    check('a user data entry: its kind and both tags', user['kind'] == 'user' and len(user['curves']) == 2, user)
    c0, c1 = user['curves']
    check('... the first: the user data it changes, which value, its keys',
          (c0['tag'], c0['user'], c0['index']) == ('FLEU', '__CUS_Vec2_0', 0)
          and [tuple(round(v, 4) for v in k) for k in c0['keys']] == keys_x, c0)
    check('... the second: the next name in the table, value y',
          (c1['user'], c1['index']) == ('__CUS_Vec2_2', 1)
          and [tuple(round(v, 4) for v in k) for k in c1['keys']] == keys_y, c1)
    bad = bytearray(animation(10, [pane_entry('X', 0, [tag(b'FLPA', [curve(0, 0, keys_tx)])])]))
    bad[bad.index(b'X\0') + 29] = 3
    try:
        L.Animation(bytes(bad))
        check('an entry of a target with no reading is refused', False)
    except ValueError as e:
        check('an entry of a target with no reading is refused', 'target 3' in str(e), e)


def texl(names):
    offs, at, blobs = [], 4 * len(names), []
    for n in names:
        offs.append(at)
        s = n.encode() + b'\0'
        s += b'\0' * (-len(s) % 4)
        blobs.append(s)
        at += len(s)
    return struct.pack('<H2x', len(names)) + struct.pack(f'<{len(names)}I', *offs) + b''.join(blobs)


def material(name, flags, black, white, tex=None, shader=None):
    """A material (layout version 8 and up): name, flags, a word, the colours, a texture with its wrap, an identity
    texture SRT and a texture coordinate generator (when tex is given), the shader's 0x60-byte name block (bit 20)."""
    m = name28(name) + struct.pack('<II', flags, 0) + bytes(black) + bytes(white)
    if tex is not None:
        m += struct.pack('<HBB', tex, 4, 4) + struct.pack('<5f', 0, 0, 0, 1, 1) + bytes(16)
    if shader is not None:
        m += shader.encode().ljust(0x60, b'\0') + b'\xff' * 20
    return m


def materials(mats):
    offs, at = [], 8 + 4 + 4 * len(mats)
    for m in mats:
        offs.append(at)
        at += len(m)
    return struct.pack('<H2x', len(mats)) + struct.pack(f'<{len(offs)}I', *offs) + b''.join(mats)


def pic(name, mat, alpha=255):
    """A pic1 body: flags (visible), origin, alpha, the name, placement, white vertex colours, the material, one set of
    texture coordinates (top-left, top-right, bottom-left, bottom-right)."""
    b = bytearray(0x60 + 32)
    b[0], b[1], b[2] = 1, 0, alpha
    b[4:4 + len(name)] = name.encode()
    struct.pack_into('<3f3f2f2f', b, 0x24, 0, 0, 0, 0, 0, 0, 1, 1, 82, 82)
    for i in range(4):
        b[0x4C + 4 * i:0x50 + 4 * i] = b'\xff' * 4
    struct.pack_into('<HB', b, 0x5C, mat, 1)
    struct.pack_into('<8f', b, 0x60, 0, 0, 1, 0, 0, 1, 1, 1)
    return bytes(b)


def user_data(items):
    """usd1: the count, then 12-byte entries (the name's and the data's offsets from the entry, count, type), then the
    data and the names."""
    n = len(items)
    tail, entries = b'', []
    base = 0x0C + 12 * n          # where the tail starts, from the section
    for k, (nm, typ, vals) in enumerate(items):
        e_at = 0x0C + 12 * k
        if typ == 2:
            data = struct.pack(f'<{len(vals)}f', *vals)
            count = len(vals)
        elif typ == 1:
            data = struct.pack(f'<{len(vals)}i', *vals)
            count = len(vals)
        else:
            data = vals.encode() + b'\0'
            count = len(vals)
        data += b'\0' * (-len(data) % 4)
        data_at = base + len(tail)
        tail += data
        s = nm.encode() + b'\0'
        s += b'\0' * (-len(s) % 4)
        name_at = base + len(tail)
        tail += s
        entries.append(struct.pack('<IIHBx', name_at - e_at, data_at - e_at, count, typ))
    return struct.pack('<H2x', n) + b''.join(entries) + tail


def test_layout():
    vec0, flt = [2.0, 0.0], [1.0]
    ly = L.Layout(file(b'FLYT', [
        (b'usd1', user_data([('LayoutOwn', 2, [5.0])])),      # the layout's own: no pane's
        (b'txl1', texl(['Stamina_00^d'])),
        (b'mat1', materials([
            material('P_GaugeMain_00', 1 | 1 << 2 | 1 << 4 | 1 << 20, (0, 227, 26, 0), (0, 227, 26, 255), 0, 'CircleGaugeThreshold_00'),
            material('P_Plain_00', 1 | 1 << 2 | 1 << 4, (0, 0, 0, 0), (255, 255, 255, 255), 0),
            material('P_Shadowed_00', 1 << 17 | 1 << 20, (0, 0, 0, 0), (255, 255, 255, 255)),
        ])),
        (b'pic1', pic('P_GaugeMain_00', 0)),
        (b'usd1', user_data([('__CUS_Vec2_0', 2, vec0), ('__CUS_Float_0', 2, flt), ('Count', 1, [3]), ('Note', 0, 'abc')])),
        (b'pic1', pic('P_Plain_00', 1, 200)),
        # (a user data section after the start of a pane's children belongs to no pane read here)
        (b'pas1', b''),
        (b'usd1', user_data([('Stray', 2, [1.0])])),
        (b'pae1', b''),
    ]))
    m0, m1, m2 = ly.materials
    check('the shader a material names (bit 20)', m0['shader'] == 'CircleGaugeThreshold_00', m0['shader'])
    check('... its colours and texture read as before', (m0['black'], m0['white'], m0['textures']) ==
          ((0, 227, 26, 0), (0, 227, 26, 255), ['Stamina_00^d']))
    check('a material without one: None', m1['shader'] is None)
    check('a shader after a block not read (a font shadow): \'?\', not a name read from the wrong place', m2['shader'] == '?')
    p0, p1 = ly.panes
    check('the user data after a picture is its own', p0.get('user') == {'__CUS_Vec2_0': vec0, '__CUS_Float_0': flt,
                                                                        'Count': [3], 'Note': 'abc'}, p0.get('user'))
    check('the layout\'s own user data goes to no pane, a picture without any has none', 'user' not in p1)
    check('the panes read as before', (p1['name'], p1['alpha'], p1['material']) == ('P_Plain_00', 200, 1))


def test_export():
    """iconparts' export of a part drawn by a shader of the game's own (the stamina wheel's kind): the shader and the
    picture's __CUS_ values on its layer, an animation as curves the page evaluates at any frame (CURVES: the user data
    value, the material colour and a pane's visibility as steps), PANES leaving out the pictures under other panes,
    and a shader with no drawing refused."""
    vec0 = [2.0, 0.0]
    def layout(shader='CircleGaugeThreshold_00'):
        return file(b'FLYT', [
            (b'txl1', texl(['Ring^d'])),
            (b'mat1', materials([
                material('P_Ring', 1 | 1 << 2 | 1 << 4 | 1 << 20, (0, 227, 26, 0), (0, 227, 26, 255), 0, shader),
                material('P_Other', 1 | 1 << 2 | 1 << 4, (0, 0, 0, 0), (255, 255, 255, 255), 0),
            ])),
            (b'pan1', pic('RootPane', 0)[:0x4C]),
            (b'pas1', b''),
            (b'pan1', pic('N_Gauge', 0)[:0x4C]),
            (b'pas1', b''),
            (b'pic1', pic('P_Ring', 0)),
            (b'usd1', user_data([('__CUS_Vec2_0', 2, vec0), ('__CUS_Float_0', 2, [1.0]), ('Note', 0, 'x')])),
            (b'pae1', b''),
            (b'pic1', pic('P_Other', 1)),
            (b'pae1', b''),
        ])
    keys_x = [(1.0, 0.01, 0.01), (200.0, 2.0, 0.01)]
    keys_col = [(0.0, 242.0, 0.0), (11.0, 0.0, 0.0)]
    gauge = animation(300, [
        user_entry('P_Ring', [(tag(b'FLEU', [curve(0, 0, keys_x)]), '__CUS_Vec2_0')]),
        pane_entry('P_Ring', 1, [tag(b'FLMC', [curve(0, 4, keys_col)])]),
        pane_entry('N_Gauge', 0, [tag(b'FLVI', [step_curve(0, 0, [(0.0, 0), (0.01, 1)])])]),
    ])
    files = {'blyt/PaGauge_00.bflyt': layout(), 'anim/PaGauge_00_Gauge.bflan': gauge}
    with patched(iconparts, CURVES={'PaGauge_00': ['Gauge']}, PANES={'PaGauge_00': ('N_Gauge',)}):
        out = iconparts.export_part(files, 'PaGauge_00', [])
    names = [l['name'] for l in out['layers']]
    check('export: only the pictures under the panes named (PANES)', names == ['P_Ring'], names)
    ring = out['layers'][0]
    check('... the layer\'s shader and its __CUS_ values (not the other user data)',
          ring['mat'].get('shader') == 'CircleGaugeThreshold_00' and ring['user'] == {'__CUS_Vec2_0': vec0, '__CUS_Float_0': [1.0]},
          (ring['mat'].get('shader'), ring['user']))
    c = out.get('curves', {}).get('Gauge', {})
    check('... the animation as curves: its length', c.get('length') == 300, c.get('length'))
    lay = c.get('layers', {}).get('P_Ring', {})
    check('... the user data value\'s keys under user:<name>:<value>', [tuple(k) for k in lay.get('user:__CUS_Vec2_0:0', [])] == keys_x,
          lay)
    check('... the material colour\'s under color0', [tuple(k) for k in lay.get('color0', [])] == keys_col, lay.get('color0'))
    check('... the pane\'s visibility as steps [frame, value]', c.get('panes', {}).get('N_Gauge', {}).get('vis') == [[0.0, 0], [0.01, 1]],
          c.get('panes'))
    files['blyt/PaGauge_00.bflyt'] = layout('SomeOtherShader_00')
    try:
        with patched(iconparts, CURVES={'PaGauge_00': ['Gauge']}, PANES={'PaGauge_00': ('N_Gauge',)}):
            iconparts.export_part(files, 'PaGauge_00', [])
        check('a shader with no drawing: refused', False)
    except ValueError as e:
        check('a shader with no drawing: refused', 'SomeOtherShader_00' in str(e), e)


test_animation()
test_layout()
test_export()
done()
