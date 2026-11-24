"""Looks for a loaded resource file in the running game: where in its memory the BFRES of a .bfres.mc lies, decoded.

The game unpacks a .bfres.mc (MCPK: a 12-byte header, a zstd frame without its magic holding the BFRES, then FMSH,
the vertex and index buffers in the game's own mesh compression) into one block: the BFRES followed by its buffers.
Loading relocates the BFRES's offsets into pointers, but its string pool is copied as it is, so the block is found by
a run of the string pool's bytes, and its start by the FRES magic before it.

  findres.py Model/Enemy_Dragon_Far.Enemy_Dragon_Far.bfres.mc
"""
import os as _os
import sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), '..', 'app'))   # the app's modules
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t      # noqa: E402

try:
    from compression import zstd
except ImportError:
    from backports import zstd


def unpack_mc(data):
    """(BFRES bytes, the FMSH bytes after it, size of the whole unpacked block)."""
    flags = struct.unpack_from('<I', data, 8)[0]
    o = zstd.ZstdDecompressor()
    fres = o.decompress(b'\x28\xb5\x2f\xfd' + data[12:])
    return fres, o.unused_data, (flags >> 5) << (flags & 15)


def find(proc, fres, probe=256):
    """Addresses of loaded copies of this BFRES: where a run of its string pool is found, back to its FRES magic."""
    # The string pool: BFRES v10 keeps its offset at 0x1C... rather than rely on it, take the last part of the file,
    # names and string data, which loading does not touch.
    tail = fres[-probe - 64:-64]
    hits = []
    for base, size, _ in proc.regions():
        for off in range(0, size, 1 << 24):
            chunk = proc.read(base + off, min(1 << 24, size - off) + probe)
            if not chunk:
                continue
            i = chunk.find(tail)
            while i >= 0:
                at = base + off + i - (len(fres) - probe - 64)
                head = proc.read(at, 4)
                hits.append((at, head == b'FRES'))
                i = chunk.find(tail, i + 1)
    return hits


if __name__ == '__main__':
    import memprobe as mp
    r = t.RomFS()
    fres, fmsh, total = unpack_mc(r.read(sys.argv[1]))
    print(f'BFRES {len(fres)} bytes, FMSH {len(fmsh)} bytes, unpacked block {total} bytes')
    proc = mp.Proc(mp.find_pid())
    for at, ok in find(proc, fres):
        print(f'  {at:#x}  {"FRES" if ok else "(no FRES magic there)"}')
