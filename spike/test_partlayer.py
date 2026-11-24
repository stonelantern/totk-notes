"""Checks how an object that takes its colour from the ground's texture array is exported (app/partmodel.py): the layer
named by its material's parameter (the Korok rocks: white 4, Gerudo 21, Eldin 31, bound to the sampler tma), and where
each (layer, mip) piece of an array texture lies in its file (txtg_surfaces), on a made-up file laid out as the game's
TexToGo/MaterialAlb.txtg: a 0x50-byte header, a (u16 layer, u8 mip, u8 count) entry for each piece, then (u32 size,
u32 flags) for each, then the pieces. Nothing is read from the game.

  test_partlayer.py         runs every check; exit code 1 if one fails
"""
import struct

from testkit import check, done
import server  # noqa: F401  (puts app/ on the path)
import partmodel  # noqa: E402


def material(layer, n=74):
    params = [0.0] * n
    if n > 5:
        params[5] = params[6] = float(layer)
    return {'params': params}


def main():
    bound = {'tma': 'MaterialAlb', 'tmc': 'MaterialCmb', 'bake0': 'CmnTex_BakeDefault'}
    got = partmodel.terrain_albedo(material(4), bound)
    check('the white rock: layer 4 of the ground\'s colours', got == 'MaterialAlb_Layer004', got)
    got = partmodel.terrain_albedo(material(31), bound)
    check('the Eldin rock: layer 31', got == 'MaterialAlb_Layer031', got)
    check('a material with its own textures: none', partmodel.terrain_albedo(material(4), {'_a0': 'Rock_Alb'}) is None)
    check('too few parameters: none', partmodel.terrain_albedo(material(4, n=3), bound) is None)
    check('a layer that is no whole number: none', partmodel.terrain_albedo(material(4.5), bound) is None)
    check('a parameter that is not a number: none', partmodel.terrain_albedo(material(float('nan')), bound) is None)

    # A made-up array: 2 layers x 2 mips, pieces in the order the table lists them (each mip's layers, then the next).
    order = [(0, 0), (1, 0), (0, 1), (1, 1)]
    sizes = [11, 13, 5, 7]
    head = bytearray(0x50)
    struct.pack_into('<HH4sHHHB', head, 0, 0x50, 0x11, b'6PK0', 16, 16, 2, 2)
    table = b''.join(struct.pack('<HBB', layer, mip, 1) for layer, mip in order)
    table += b''.join(struct.pack('<II', size, 6) for size in sizes)
    data = bytes(head) + table + b''.join(bytes([k]) * size for k, size in enumerate(sizes))
    got = partmodel.txtg_surfaces(data)
    first = 0x50 + 12 * 4
    check('each piece found where it lies', got == {(0, 0): (first, 11), (1, 0): (first + 11, 13), (0, 1): (first + 24, 5),
                                                     (1, 1): (first + 29, 7)}, got)
    at, size = got[(1, 1)]
    check('the last piece is the file\'s end', data[at:at + size] == bytes([3]) * 7 and at + size == len(data))
    many = bytearray(data)
    many[0x50 + 3] = 2
    check('pieces holding several surfaces (a layout not seen): not read', partmodel.txtg_surfaces(bytes(many)) == {})
    check('an array in another format than ASTC 8 x 8: not decoded', partmodel.decode_layer(data, 0) is None)
    done()


if __name__ == '__main__':
    main()
