"""Prints one of the game's AI graphs (AINB, version 0x407) as nodes, the strings they are given and where each one
leads, from the game's own files. Written to read `Sequence/Map.module.ainb`, the graph behind the game's map: what
closes the map after a travel (docs/RESEARCH.md "Closing the map the way the game does", 2026-12-07). Reads files
only.

The layout, as read from that file and checked against it (no format document was used):
- the header's word at 0x10 is the node count and 0x24 the string pool; the one command (0x18 bytes) follows the
  0x74-byte header, then the nodes, 0x3C bytes each: +0 the node's type (for a node with no name: 7 chooses by a
  Bool, 3 runs its children together, 2 one after the other), +8 its name in the pool, +0x14 its body;
- a body starts with 18 (start, count) pairs into the parameter tables; the pair at slot 12 is its string inputs,
  entries of 16 bytes in the table the word at 0x34 points to (its seventh region): name, a node and parameter
  (0xffff: none), flags, the value;
- after the pairs (+0x90): ten (count, start) byte pairs, one per kind of link, and from +0xA4 the links' offsets;
  each link is a node index, and a kind-2 link (a selector's branch) is followed by the branch's name.
A node whose input comes from another node names it as kind 0.

  ainb_read.py [PATH IN THE GAME]     Sequence/Map.module.ainb by default
"""
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))


def read(d):
    u32 = lambda o: struct.unpack_from('<I', d, o)[0]          # noqa: E731
    u16 = lambda o: struct.unpack_from('<H', d, o)[0]          # noqa: E731
    pool = u32(0x24)

    def st(o):
        if pool + o >= len(d):
            return None
        e = d.find(b'\0', pool + o)
        return d[pool + o:e].decode('utf8', 'replace') if e >= 0 else None
    if d[:4] != b'AIB ' or u32(4) != 0x407:
        raise SystemExit('not an AINB of version 0x407')
    nodes_at = 0x74 + u32(0x0C) * 0x18
    count = u32(0x10)
    io = u32(0x34)
    strings = u32(io + 6 * 4)            # the region the string inputs are in (see the docstring)
    out = []
    for i in range(count):
        nb = nodes_at + i * 0x3C
        body = u32(nb + 0x14)
        name = st(u32(nb + 8)) or '(type %d)' % u16(nb)
        start, n = u32(body + 12 * 8), u32(body + 12 * 8 + 4)
        params = []
        for k in range(start, start + n):
            e = strings + 16 * k
            params.append('%s=%s' % (st(u32(e)), st(u32(e + 12))))
        links = []
        lb = body + 0x90
        for kind in range(10):
            c, s = d[lb + 2 * kind], d[lb + 2 * kind + 1]
            for j in range(c):
                eo = u32(lb + 0x14 + 4 * (s + j))
                label = st(u32(eo + 4)) if kind == 2 else None
                links.append((kind, u32(eo), label))
        out.append((i, name, params, links))
    return out


def main(path='Sequence/Map.module.ainb'):
    import totkfmt
    d = totkfmt.RomFS.shared().read(path)
    for i, name, params, links in read(d):
        print('n%-3d %-40s %s%s' % (i, name, ' '.join('[%s]' % p for p in params),
                                    ('  -> ' + ' '.join('%d:n%d%s' % (k, t, '(%s)' % lab if lab else '')
                                                        for k, t, lab in links)) if links else ''))


if __name__ == '__main__':
    main(*sys.argv[1:2])
