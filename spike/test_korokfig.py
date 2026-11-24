"""Checks the Korok friends' pictures (app/partmodel.py korok_figure, korok_export's colours; importer.korok_puzzles):
the colours mixed as the game's shaders mix them (read from the frame dump of a Korok friend, docs/RESEARCH.md "How
the game colours a Korok"), each part placed where the dump had it, and every Korok friend's marker given its own
parts. Also that a BC5 texture is read as two channels. Nothing is read from the game: made-up textures, skeletons and
map actors.

  test_korokfig.py     runs every check; exit code 1 if one fails
"""
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done, patched, scratch  # noqa: E402
import importer  # noqa: E402
import partmodel as pm  # noqa: E402
import dragonmodel as dm  # noqa: E402
import appicon  # noqa: E402


def srgb8(v):
    """sRGB byte of a linear value (IEC 61966-2-1), written here apart from the module's."""
    v = min(max(v, 0.0), 1.0)
    return round(255 * (v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055))


def lin(b):
    c = b / 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def img(pixels, w):
    a = np.array(pixels, np.uint8).reshape(-1, w, 4)
    return a.shape[1], a.shape[0], a.tobytes()


def px(res):
    w, h, rgba = res
    return np.frombuffer(rgba, np.uint8).reshape(h, w, 4)


def main():
    A, B = (0.05, 0.07, 0.09), (0.04, 0.06, 0.07)        # skin 3's two colours (the dump's c11[12] and [13])
    # The body: per channel w * A + (1 - w) * B, w the one-channel texture's value.
    body = pm.skin_mix(A, B, lambda rgb: rgb[..., :1] / 255)
    out = px(body(img([255, 255, 255, 255, 0, 0, 0, 0, 128, 128, 128, 128], 3)))
    check('body: weight 1 is the first colour', list(out[0, 0, :3]) == [srgb8(c) for c in A], out[0, 0])
    check('body: weight 0 is the second', list(out[0, 1, :3]) == [srgb8(c) for c in B], out[0, 1])
    w = 128 / 255
    check('body: in between, mixed in linear light', list(out[0, 2, :3]) == [srgb8(w * a + (1 - w) * b) for a, b in zip(A, B)],
          out[0, 2])
    check('body: opaque', (out[..., 3] == 255).all())
    # The nose: the same mix, its weight an sRGB texture read as linear, channel by channel.
    nose = pm.skin_mix(A, B, lambda rgb: pm.srgb_to_linear(rgb / 255))
    out = px(nose(img([200, 100, 0, 255], 1)))
    check('nose: each channel weighted by its own linear value',
          list(out[0, 0, :3]) == [srgb8(lin(v) * a + (1 - lin(v)) * b) for v, a, b in zip((200, 100, 0), A, B)], out[0, 0])

    # The backpack: base x lerp(1, favourite, mask 0) x lerp(1, second, mask 1), in linear light.
    fav, sub = (0.164, 0.088, 0.078), (0.286, 0.212, 0.181)
    m0 = np.array([[1.0, 0.0], [1.0, 0.0]])
    m1 = np.array([[0.0, 1.0], [1.0, 0.0]])
    pack = pm.pack_mix(fav, sub, m0, m1)
    out = px(pack(img([255, 255, 255, 255] * 4, 2)))
    check('backpack: mask 0 alone gives the favourite colour', list(out[0, 0, :3]) == [srgb8(c) for c in fav], out[0, 0])
    check('backpack: mask 1 alone gives the second colour', list(out[0, 1, :3]) == [srgb8(c) for c in sub], out[0, 1])
    check('backpack: both multiply', list(out[1, 0, :3]) == [srgb8(a * b) for a, b in zip(fav, sub)], out[1, 0])
    check('backpack: neither leaves the base', list(out[1, 1, :3]) == [255, 255, 255], out[1, 1])
    out = px(pack(img([128, 64, 32, 255] * 4, 2)))
    check('backpack: the base (sRGB) tinted in linear light',
          list(out[0, 0, :3]) == [srgb8(lin(v) * c) for v, c in zip((128, 64, 32), fav)], out[0, 0])
    # The masks are resampled to each level's size (here 1 pixel: their mean at the centre).
    out = px(pack(img([255, 255, 255, 255], 1)))
    check('backpack: a smaller level takes the masks resampled', list(out[0, 0, :3])
          == [srgb8((1 + 0.5 * (f - 1)) * (1 + 0.5 * (s - 1))) for f, s in zip(fav, sub)], out[0, 0])

    # The gloss: the _s0 map's red into the normal map's blue.
    out = px(pm.gloss_mix(np.array([[0.5]]))(img([10, 20, 255, 0], 1)))
    check('gloss: in the blue, the normal kept, opaque', list(out[0, 0]) == [10, 20, 128, 255], out[0, 0])

    # Placement: a part sits at its bone's posed place in the model's own axes, not the bone's (the dump: the mask's
    # matrix was the body's skin matrix for Head with Head's bind position; the bones' axes are turned against the
    # model's). A made-up skeleton whose Head and Spine_1 have turned axes, posed with the whole body turned.
    perm = np.array([[0, 0, 1, 0], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
    def bone(name, parent, t):
        return {'name': name, 'parent': parent, 'scale': (1, 1, 1), 'rotate': (0, 0, 0, 1), 'translate': t}
    skel = {'bones': [bone('Root', -1, (0, 0, 0)), bone('Spine_1', 0, (0, 0.2552, 0)), bone('Head', 1, (0, 0.5016, 0)),
                      bone('Weapon_L', 1, (0.351, 0.3955, 0)), bone('Weapon_R', 1, (-0.3434, 0.3949, 0))]}
    bind = [np.eye(4), perm.copy(), perm.copy(), perm.copy(), perm.copy()]
    bind[3][:3, 3] = (0.351, 0.3955, 0)
    bind[4][:3, 3] = (-0.3434, 0.3949, 0)
    bind[1][:3, 3] = (0, 0.2552, 0)
    bind[2][:3, 3] = (0, 0.5016, 0)
    turn = np.array([[0, 0, 1, 0], [0, 1, 0, 0], [-1, 0, 0, 0], [0, 0, 0, 1]], float)    # 90 degrees about y
    world = [turn @ b for b in bind]

    class Model:
        skeleton = skel
    with patched(pm, korok_pose=lambda romfs: (Model, None, world)), patched(dm, bind_world=lambda s: bind):
        fig = pm.korok_figure(None, {'KorokSkinColor': 3, 'KorokMask': 1, 'KorokBackpackColor': 9})
        check('the parts named by the looks', [p for p, _ in fig] == ['KorokFig_Body_3', 'KorokFig_Face_1_3', 'KorokFig_Pack_9'],
              fig)
        head = np.array(fig[1][1]).reshape(3, 4)
        want = turn @ np.array([[1, 0, 0, 0], [0, 1, 0, 0.5016], [0, 0, 1, 0], [0, 0, 0, 1]])
        check("the mask: at Head's place, in the body's axes", np.allclose(head, want[:3], atol=1e-4), head)
        spine = np.array(fig[2][1]).reshape(3, 4)
        want = turn @ np.array([[1, 0, 0, 0], [0, 1, 0, 0.2552], [0, 0, 1, 0], [0, 0, 0, 1]])
        check("the backpack: at Spine_1's place", np.allclose(spine, want[:3], atol=1e-4), spine)
        check('the body: as posed', fig[0][1] == [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0])
        check('no leaves named: none held', len(fig) == 3, fig)
        # A leaf in a hand (KorokLeftPlant / KorokRightPlant 1) sits on the posed Weapon bone with that bone's own
        # axes (the second dump's leaf on Weapon_L); 0 holds none.
        both = pm.korok_figure(None, {'KorokSkinColor': 3, 'KorokMask': 0, 'KorokBackpackColor': 5,
                                      'KorokLeftPlant': 1, 'KorokRightPlant': 1})
        check('leaves 1 and 1: one in each hand', [p for p, _ in both[3:]] == ['KorokFig_Plant_0', 'KorokFig_Plant_1'], both)
        check('the left leaf on the posed Weapon_L, its axes kept',
              np.allclose(np.array(both[3][1]).reshape(3, 4), world[3][:3], atol=1e-4), both[3][1])
        check('the right leaf on Weapon_R', np.allclose(np.array(both[4][1]).reshape(3, 4), world[4][:3], atol=1e-4), both[4][1])
        left = pm.korok_figure(None, {'KorokSkinColor': 3, 'KorokMask': 0, 'KorokBackpackColor': 5,
                                      'KorokLeftPlant': 1, 'KorokRightPlant': 0})
        check('leaves 1 and 0: the left one only', [p for p, _ in left[3:]] == ['KorokFig_Plant_0'], left)
        check('a look missing: no picture', pm.korok_figure(None, {'KorokSkinColor': 3, 'KorokMask': 1}) is None)
        check('a look out of range: no picture',
              pm.korok_figure(None, {'KorokSkinColor': 5, 'KorokMask': 1, 'KorokBackpackColor': 9}) is None
              and pm.korok_figure(None, {'KorokSkinColor': 0, 'KorokMask': 9, 'KorokBackpackColor': 9}) is None
              and pm.korok_figure(None, {'KorokSkinColor': 0, 'KorokMask': 0, 'KorokBackpackColor': 12}) is None)
    check('part names: only the four kinds', bool(pm.KOROK_PART.match('KorokFig_Face_8_4'))
          and bool(pm.KOROK_PART.match('KorokFig_Plant_1'))
          and not pm.KOROK_PART.match('KorokFig_Hat_1') and not pm.KOROK_PART.match('Obj_KorokFig_Body_1'))

    # Every Korok friend's marker gets its own parts; one whose looks give none gets no 'scene'.
    imp = importer.Import.__new__(importer.Import)
    looks = {'KorokSkinColor': 2, 'KorokMask': 6, 'KorokBackpackColor': 0}
    imp.actors = [('MainField', 'x', 'KorokCarryPassenger_Pair', 1, (0, 0, 0), looks),
                  ('MainField', 'x', 'KorokCarryProgressKeeper', 2, (3, 0, 0), {}),
                  ('MainField', 'x', 'KorokCarry_Destination', 3, (300, 0, 0), {}),
                  ('MainField', 'x', 'KorokCarryPassenger_Pair', 11, (900, 0, 0), {}),
                  ('MainField', 'x', 'KorokCarryProgressKeeper', 12, (903, 0, 0), {}),
                  ('MainField', 'x', 'KorokCarry_Destination', 13, (1200, 0, 0), {})]
    imp.links = {1: [2, 3], 11: [12, 13]}
    imp.merged = {}
    asked = []
    with patched(importer.Import, korok_figure=lambda self, dyn: asked.append(dict(dyn))
                 or (pm.korok_figure(None, dyn) if not dyn else [['KorokFig_Body_2', [1] * 12]])):
        out = imp.korok_puzzles()
    check("the friend's own looks asked for", looks in asked, asked)
    check('its marker (the keeper) has the parts', out.get(2, {}).get('scene') == [['KorokFig_Body_2', [1] * 12]], out.get(2))
    check('no looks: a line but no picture', 12 in out and 'scene' not in out[12] and out[12].get('link'), out.get(12))

    # A BC5 texture (format byte 7) is two channels, red and green; read as BC3 before (noise).
    try:
        from compression import zstd
    except ImportError:
        from backports import zstd
    block = bytes([200, 200, 0, 0, 0, 0, 0, 0, 50, 50, 0, 0, 0, 0, 0, 0])     # red 200, green 50 everywhere
    head_ = bytearray(0x50)
    head_[8:10] = (4).to_bytes(2, 'little')
    head_[10:12] = (4).to_bytes(2, 'little')
    head_[0x3C] = 7          # (BC5 in the game's texture files: the frame dump shows such textures bound as BC5)
    head_[0x13] = 4
    head_[0x14:0x18] = bytes([0, 1, 5, 5])
    w_, h_, rgba = pm.decode_map(bytes(head_) + zstd.compress(block))
    a = np.frombuffer(rgba, np.uint8).reshape(4, 4, 4)
    check('BC5: red and green, blue and alpha one (the channel order)', (a[..., 0] == 200).all() and (a[..., 1] == 50).all()
          and (a[..., 2] == 255).all() and (a[..., 3] == 255).all(), a[0, 0])

    # A baked texture is baked at every level the file holds (an 8 x 8 BC1 with a 4 x 4 level), and the part names it.
    white = bytes([255, 255, 255, 255, 0, 0, 0, 0])           # a BC1 block, all white
    tex = bytearray(0x50)
    tex[8:10] = (8).to_bytes(2, 'little')
    tex[10:12] = (8).to_bytes(2, 'little')
    tex[0x3C] = 2
    tex[0x13] = 1
    tex[0x14:0x18] = bytes([8, 9, 10, 5])
    tex = bytes(tex) + zstd.compress(white * 4) + zstd.compress(white)

    class Files:
        def read(self, path):
            assert path == 'TexToGo/Src_Alb.txtg', path
            return tex
    marks = lambda i: (i[0], i[1], bytes([i[0], i[1], 7, 255]) * (i[0] * i[1]))      # noqa: E731
    n = 3
    shape = {'name': 's', 'material': {'name': 'Mt', 'textures': ['Src_Alb'], 'samplers': ['_a0'], 'params': [],
                                       'mode': 'opaque', 'face': 'front'},
             'albedo': 'Baked_Alb', 'pos': np.zeros((n, 3), np.float32), 'nrm': np.zeros((n, 3), np.float32),
             'uv': np.zeros((n, 2), np.float32), 'tan': np.zeros((n, 4), np.float32), 'uv1': np.zeros((n, 2), np.float32),
             'calpha': np.ones(n, np.float32), 'indices': np.array([0, 1, 2]), 'emission_color': [5.0, 1.5, 0.4]}
    with scratch() as d:
        info = pm._write(Files(), 'Part', d, [shape], {'Baked_Alb': ('Src_Alb', marks)})
        big, small = appicon.read_png(os.path.join(d, 'Baked_Alb.png')), appicon.read_png(os.path.join(d, 'Baked_Alb.1.png'))
        check('the part names the baked texture', info['shapes'][0]['albedo'] == 'Baked_Alb', info['shapes'][0])
        check('the largest level baked', big.shape[:2] == (8, 8) and round(big[0, 0, 2] * 255) == 7, big[0, 0])
        check('the smaller level baked too', small.shape[:2] == (4, 4) and round(small[0, 0, 2] * 255) == 7
              and round(small[0, 0, 0] * 255) == 4, small[0, 0])
        check('no file kept under the source name', not os.path.exists(os.path.join(d, 'Src_Alb.png')))
        check("a part's own glow colour kept", info['shapes'][0].get('emissionColor') == [5.0, 1.5, 0.4], info['shapes'][0])

    # The models cannot be read (no mc_decode, a hang): tried once for the first friend, not again for the others.
    tries = []
    imp2 = importer.Import.__new__(importer.Import)
    imp2.romfs = None

    def fail(romfs, dyn):
        tries.append(1)
        raise RuntimeError('mc_decode hung')
    with patched(pm, korok_figure=fail):
        one, two = imp2.korok_figure(looks), imp2.korok_figure(looks)
    check('models not read: no picture, tried once', one is None and two is None and len(tries) == 1, tries)
    done()


if __name__ == '__main__':
    main()
