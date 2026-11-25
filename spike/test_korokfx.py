"""Checks how the first run finds the Korok hints' effect textures (app/korokfx.py textures) on a made-up effect file:
each sign's textures are the ones whose guid is in one of its own emitters (not another set's), in its emitters'
order, without the normal maps, each once; a texture as wide as three of its heights is three frames; a texture the
game's files do not hold is left out. Nothing is read from the game.

  test_korokfx.py     runs every check; exit code 1 if one fails
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done  # noqa: E402
import korokfx  # noqa: E402

G = {'TreeLeaf_Alb': 2091548161, 'TreeLeaf_Nrm': 34304682, 'KiraKiraAnim': 3217120109, 'Glow07': 1140554928,
     'WaterFoam04': 149074959, 'Gone': 998877665, 'Tiny': 7}


def emitter(name, *textures):
    return b'EMTR' + bytes(12) + name.encode() + b'\0' + bytes(8) + b''.join(struct.pack('<I', G[t]) for t in textures)


def eset(name, *emitters):
    return b'ESET' + bytes(12) + name.encode() + b'\0' + bytes(16) + b''.join(emitters)


PTCL = b'VFXB    ' + b''.join([
    eset('Npc_HiddenKorok_InvisibleMove_Sign', emitter('Grass_00', 'TreeLeaf_Alb', 'TreeLeaf_Nrm'),
         emitter('CrossStar_00', 'KiraKiraAnim', 'KiraKiraAnim'), emitter('Glow_00', 'Glow07', 'Tiny'),
         emitter('Again', 'Glow07', 'Gone')),
    eset('Korog_Sign', emitter('Grass', 'TreeLeaf_Nrm', 'TreeLeaf_Alb'), emitter('Kira', 'KiraKiraAnim')),
    eset('HiddenKorok_RctFld_WaterSplash', emitter('Ripple', 'WaterFoam04', 'Glow07')),     # (another set's after it)
])
SIZES = {'TreeLeaf_Alb': (112, 177), 'TreeLeaf_Nrm': (112, 177), 'KiraKiraAnim': (384, 128), 'Glow07': (128, 128),
         'WaterFoam04': (64, 64), 'Tiny': (64, 64)}


class FakeRomFS:
    files = {f'TexToGo/{n}.txtg': None for n in SIZES}

    def read(self, path):
        if path == korokfx.FILE:
            return b'effect'
        return bytes(8) + struct.pack('<HH', *SIZES[path[len('TexToGo/'):-len('.txtg')]]) + bytes(64)


def byml(data):
    assert data == b'effect'
    return {'Esets': [], 'PtclBin': PTCL, 'Textures': [{'guid': g, 'name': n} for n, g in G.items()]}


def main():
    fx = korokfx.textures(FakeRomFS(), byml)
    check('the swirling leaves: the leaf, then the sparkle of 3 frames (its normal map left out)',
          fx.get('LeafEffect') == [['TreeLeaf_Alb', 1], ['KiraKiraAnim', 3]], fx.get('LeafEffect'))
    check('the invisible Korok: leaf, sparkle, glow, each once (named twice in one emitter too), one the files lack '
          'left out, a guid too small to be looked for left out',
          fx.get('InvisibleKorok') == [['TreeLeaf_Alb', 1], ['KiraKiraAnim', 3], ['Glow07', 1]], fx.get('InvisibleKorok'))
    check('only the two signs', set(fx) == {'LeafEffect', 'InvisibleKorok'}, sorted(fx))
    check('a square texture: one frame', korokfx.frames(FakeRomFS(), 'Glow07') == 1)
    check('a tall one: one frame', korokfx.frames(FakeRomFS(), 'TreeLeaf_Alb') == 1)
    # The first run's export: a texture that cannot be read is left out, the others written, nothing raised.
    import testkit
    with testkit.scratch() as out:
        def picture(data):
            if data[8:12] == struct.pack('<HH', 128, 128):
                raise IndexError('a texture this build cannot give')
            return 1, 1, bytes(4)
        with testkit.patched(korokfx, picture=picture):
            got = korokfx.export(FakeRomFS(), ['Glow07', 'KiraKiraAnim'], out)
        check('a texture that fails is left out, the rest written', got == ['KiraKiraAnim']
              and sorted(os.listdir(out)) == ['KiraKiraAnim.png'], (got, os.listdir(out)))
    done()


if __name__ == '__main__':
    main()
