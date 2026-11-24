"""Works out a game build's live layout from the running game itself, for a build that has no row in builds.py.

A row of builds.py is one build's layout, measured by hand with the user playing. This finds the same things by what
they hold, so that a game version (or a port of one) the app has never seen still shows Link on the map. It was
written on 2026-11-12 from what three measured builds have in common (1.0.0, 1.2.1 and 1.4.3):

  the game keeps its long-lived objects behind pointers in its program's data and bss, a few thousand of them. Every
  object such a pointer leads to is read (its first 12 KiB) and looked through:
  - the game data manager is the object with a table of the save's field names in it (gamedata.py then reads any save
    field by name, as on a known build);
  - the camera's object holds a copy of Link's position with the camera's own 12 bytes after it, a few units away,
    and both are the translation of a transform (a 3 x 4 matrix with an orthonormal rotation) somewhere else. No
    other pair of triples in the game's objects is like that, which is how Link is told from everything else that
    has a place in the world;
  - Link's own object is where his transform is, with a dozen copies of his position round it; the other copies, in
    other objects, are the independent readings his position is checked against;
  - the words that tell riding and fast travel sit at one of two distances from his transform (1.0.0's, or the one
    1.2.1 and 1.4.3 share);
  - the map's name is the 16 bytes that hold 'MainField' 0x50 before a 'MinusField' (its first letter is cleared
    while Link is in a shrine), the shrine's name a 'DungeonNNN', the dragons four records 0x68 apart that lie on
    the dragons' rails.

What is found is a layout in the shape of a builds.py row ('where' and 'profile'), so livegame.Live reads through it
with the code it has. It is a guess until it has held up: Link's position is only given while a copy of it in another
object agrees with his transform, and the layout counts as confirmed (and is then kept for the build, layouts.json)
once Link has moved and the copies moved with him. Nothing is ever written to a game through such a layout.

  autolayout.py          the layout of the running game, printed, with what a builds.py row has for it if there is one
"""
import json
import math
import os
import re
import struct
import threading
import time

import numpy as np

# Of what discover() returns: a kept layout of another version is worked out again. 2 (2026-11-13): Link is looked
# for only in a loaded world; a layout of version 1 may be one read at the title screen. 3 (2026-11-13): the camera's
# place had to hold the camera's transform; a version 2 layout may have Link's own position there (no camera cone). 4 (2026-11-13): a shrine's name
# places are taken only when many places hold it; a version 3 layout may have two stale ones (Jojon's shrine shown as Ekochiu's).
VERSION = 4
SPAN = 0x3000            # how much of each object is read
NEAR = 1.0               # two readings of Link's position this near are the same one (copies lag by a frame)
# The riding words and the fast-travel word, counted from Link's transform: 1.2.1's and 1.4.3's first, then 1.0.0's.
RIDING_REL = [(0x3D0, 0x1D8C), (0x3B8, 0x1D74)]
WARP_REL = [0x23A4, 0x2384]
AHEAD_REL = 0xC8         # from the map's name to the copy of Link's position beside it (livegame.Live.AHEAD): 1.0.0, 1.2.1, 1.4.3
WORD_SETS = [(RIDING_REL[1], WARP_REL[1]), (RIDING_REL[0], WARP_REL[0])]     # a version's own three: 1.0.0's, then the other
# The dragons' table: four records 0x68 bytes apart (livegame.Live reads it with these: the one place they are written).
DRAGON_STRIDE, DRAGON_COUNT = 0x68, 4
_READABLE = {0x02, 0x04, 0x08, 0x20, 0x40, 0x80}    # page protections that can be read (memprobe.PAGE_READABLE)
NOTE = b'\x04\0\0\0\x14\0\0\0\x03\0\0\0GNU\0'       # the header of a program's build id note; the 20 bytes follow


def build_id(proc, base):
    """The build id of the main program at base (40 hex digits), found by its note wherever it sits in the image, or
    None. The same in every port of one game version."""
    # The note ends the read-only tables, right before the data (1.0.0: 0x40DF790, 1.2.1: 0x41A9F88), so that part is
    # searched first: a game left in the background is paged out, and reading its whole image back took half a minute.
    rng = data_range(proc, base)
    spans = ([rng] if rng else []) + [(0, 1 << 27)]
    for lo, hi in spans:
        tail = b''
        # In steps of 1 MiB, and page by page where such a step fails: the image has holes between its parts, a read
        # across one fails as a whole, and the note may sit in the last pages before one (the made-up game of
        # spike/test_autolayout.py showed it: its whole image is smaller than a step).
        for off in range(lo & ~0xFFFFF, hi, 1 << 20):
            chunk = proc.read(base + off, 1 << 20)
            pieces = [chunk] if chunk else [proc.read(base + off + o, 0x1000) for o in range(0, 1 << 20, 0x1000)]
            if not chunk and not any(pieces):
                tail = b''
                continue
            for piece in pieces:
                if not piece:
                    tail = b''
                    continue
                buf = tail + piece
                i = buf.find(NOTE)
                if i >= 0 and i + len(NOTE) + 20 <= len(buf):
                    return buf[i + len(NOTE):i + len(NOTE) + 20].hex()
                tail = buf[-(len(NOTE) + 20):]
    return None


def data_range(proc, base):
    """(start, end) offsets of the part of the main program that can hold pointers to the game's objects: from its
    read-only tables to the end of its bss, by its MOD0 header. None if there is no such header."""
    import gamecode
    m = gamecode.mod0(proc, base)
    if m is None:
        return None
    _, _, _, end, start = m
    if not 0 < end < 1 << 30:
        return None
    return (start & ~7 if 0 < start < end else 0), end


def objects(proc, base, lo, hi):
    """{address: the offset in the main program of a pointer to it} for everything outside the program that its data
    points at (the first pointer to each). Only what lies in memory the game has (its committed, readable regions)
    counts: nine in ten of the words that look like pointers lead nowhere (133,000 of them on game 1.2.1, each a
    failed read before this was checked first)."""
    regions = sorted((b, b + n) for b, n, _ in proc.regions(0x10000, 1 << 47, _READABLE))
    starts = np.array([r[0] for r in regions], np.uint64)
    ends = np.array([r[1] for r in regions], np.uint64)
    out = {}
    if not len(starts):
        return out
    for off in range(lo, hi, 1 << 24):
        raw = proc.read(base + off, min(1 << 24, hi - off))
        if not raw:
            continue
        q = np.frombuffer(raw[:len(raw) // 8 * 8], '<u8')
        ok = (q > 0x10000) & (q < (1 << 47)) & (q % 8 == 0) & ((q < base) | (q >= base + hi))
        idx = np.nonzero(ok)[0]
        at = np.searchsorted(starts, q[idx], 'right').astype(np.int64) - 1
        inside = (at >= 0) & (q[idx] < ends[np.maximum(at, 0)])
        for i in idx[inside]:
            out.setdefault(int(q[i]), off + int(i) * 8)
    return out


def _in_world(tr):
    """Rows of float triples that could be a place in the game's world (it spans 6,000 units each way and 3,600 up and
    down), and neither its origin, which unset places hold, nor a direction (a unit vector passes for a place within
    a step of the origin, and the game's objects are full of them: the first run took (1, 0, 0) for Link)."""
    with np.errstate(all='ignore'):
        return ((np.abs(tr[:, 0]) < 6000) & (np.abs(tr[:, 2]) < 6000) & (np.abs(tr[:, 1]) < 3600)
                & (np.maximum(np.abs(tr[:, 0]), np.abs(tr[:, 2])) >= 0.5) & (np.abs(tr).max(1) > 2.0))


def _rotation(r0, r1, r2, t=1e-3):
    """Where the rows r0, r1, r2 (each an array of 3-vectors) make an orthonormal rotation: unit length, at right
    angles, within t. The game's own rotations are that to 1e-6 (the dragons' table, read 3,120 times over 20 s of
    play on 1.4.3, 2026-11-23); the dragons' search keeps the 1e-2 it found every other build with (a slightly scaled
    record there would be lost silently at 1e-3; the right-angle checks it lacked before pass any rotation)."""
    return ((np.abs((r0 * r0).sum(1) - 1) < t) & (np.abs((r1 * r1).sum(1) - 1) < t) & (np.abs((r2 * r2).sum(1) - 1) < t)
            & (np.abs((r0 * r1).sum(1)) < t) & (np.abs((r0 * r2).sum(1)) < t) & (np.abs((r1 * r2).sum(1)) < t))


def matrices(buf):
    """[(offset, translation)] of the 3 x 4 transforms in buf: row-major, the rotation orthonormal, the translation a
    place in the world."""
    f = np.frombuffer(buf[:len(buf) // 4 * 4], '<f4')
    if len(f) < 13:
        return []
    w = np.lib.stride_tricks.sliding_window_view(f, 12)
    with np.errstate(all='ignore'):
        r0, r1, r2 = w[:, 0:3], w[:, 4:7], w[:, 8:11]
        tr = w[:, [3, 7, 11]]
        ok = _rotation(r0, r1, r2) & _in_world(tr)
    return [(int(i) * 4, tuple(float(x) for x in tr[i])) for i in np.nonzero(ok)[0]]


def _places(bufs):
    """(addresses, triples) of every float triple in the objects that could be a place in the world."""
    addrs, rows = [], []
    for p, buf in bufs.items():
        f = np.frombuffer(buf[:len(buf) // 4 * 4], '<f4')
        if len(f) < 3:
            continue
        w = np.lib.stride_tricks.sliding_window_view(f, 3)
        i = np.nonzero(_in_world(w))[0]
        addrs.append(p + i * 4)
        rows.append(w[i])
    if not rows:
        return np.zeros(0, np.int64), np.zeros((0, 3), 'f4')
    return np.concatenate(addrs).astype(np.int64), np.concatenate(rows)


def find_manager(proc, bufs, objs, sv):
    """The offset in the main program of the pointer to the game data manager: the object with a table of the save's
    Int names in it, the one whose table comes first (three pointers lead into the manager; the one gamedata.py reads
    from has the Int descriptor 0xD0 in, on every build measured). None if the game's data is not the save's."""
    ints = set(sv.raw.get('Int', ()))
    if len(ints) < 50:
        return None
    best = None
    for p, buf in bufs.items():
        head = buf[:0x1000]
        if len(head) < 0x1000:
            continue
        n = np.frombuffer(head, '<u4')[::2]
        a = np.frombuffer(head, '<u8')
        ok = np.nonzero((n[:-2] >= 50) & (n[:-2] < (1 << 20)) & (a[1:-1] > 0x10000) & (a[1:-1] < (1 << 47))
                        & (a[2:] > 0x10000) & (a[2:] < (1 << 47)))[0]
        for o in ok[:64]:
            table = proc.read(int(a[o + 2]), min(int(n[o]), 64) * 16)
            if not table:
                continue
            names = np.frombuffer(table[:len(table) // 8 * 8], '<u4')[::2]
            if sum(int(x) in ints for x in names if x) >= 8:
                if best is None or int(o) < best[0]:
                    best = (int(o), objs[p])
                break
    return best[1] if best else None


def _reach(objs, addr, span=SPAN):
    """[(global, offset)] of the pointers that reach the address addr within span, the nearest first."""
    out = [(g, addr - p) for p, g in objs.items() if 0 <= addr - p < span - 48]
    return sorted(out, key=lambda x: x[1])


MIN_COPIES = 5           # places in memory that must hold Link's position for it to be told from anything else
MIN_SHRINE_COPIES = 8    # places that must hold a shrine's name before they are taken for where the game keeps it (32 on game 1.1.0)
CAM_LAG = 3.0            # how far from Link's transform the copy of his position in the camera's object may be as he moves


def find_link(proc, objs, bufs, strict=True):
    """What tells where Link is, or None while he is not in the world: {'pos', 'matrix': [(global, offset)] of his
    transform (the first is the nearest pointer), 'matrix_at' its address, 'chains': [(global, offset)] of the copies
    of his position in other objects, 'camera': (global, offset) or None, 'copies': how many places hold it}.

    Link's position is the translation of a transform that the most places in the game's objects hold a copy of: 34
    on game 1.2.1 as he stood still, where the camera's had 7 and every other transform's 2 or fewer (2026-11-12);
    438 on game 1.1.0, the camera's 84, the next 2 (2026-11-13).

    He is taken only together with his camera (strict): the transform with the next most copies, a few units from
    him. Without Link in the world the camera's own transform is the one the most places hold, and it was taken for
    him on game 1.1.0 (2026-11-13): at the title screen, whose scene it drifts through, and for the two seconds a
    save takes to put him down, when the map's name is there already (see discover). That object follows Link in
    play, so the map showed "Link" a few units off, with no camera and words that never told a ride or a travel.
    With the camera for Link there is no second such transform near it, and nothing is taken. Not strict is how it
    was before, for a version where no camera is found this way."""
    mats = [(p, o, tr) for p, buf in bufs.items() for o, tr in matrices(buf)]
    addrs, rows = _places(bufs)
    if not mats or not len(rows):
        return None

    def held(tr, tol):
        with np.errstate(all='ignore'):
            return np.abs(rows - np.array(tr, 'f4')).max(1) <= tol

    # Counted to the float (copies of one thing are equal, or a frame apart while it moves), and only for places that
    # are not whole numbers: the objects are full of small constants ((0, -1, 5) is the translation of a 'transform'
    # of 0s and -1s that hundreds of triples lie within a step of; the second run took it for Link). One coordinate
    # that is not whole is enough: where a shrine sets Link down two of the three are (-50.0, -4.5, -21.0 in the
    # recording of 2026-11-12).
    cands = sorted({tr for _, _, tr in mats if any(abs(c - round(c)) > 1e-4 for c in tr)})
    if not cands:
        return None
    count = {tr: int(held(tr, 0.02).sum()) for tr in cands}
    pos = max(cands, key=count.get)
    n = count[pos]
    if n < MIN_COPIES:
        return None
    # (Not a transform in Link's own object: while he moves fast, the copy of his transform that is a frame behind is
    # one with copies of its own, more than 0.3 units from him.)
    own = [p + o for p, o, tr in mats if max(abs(x - y) for x, y in zip(tr, pos)) <= 0.02]
    inside = {tr for p, o, tr in mats if any(abs(p + o - a) < 0x4000 for a in own)}
    by = [tr for tr in cands if tr != pos and tr not in inside and count[tr] >= MIN_COPIES and abs(tr[1] - pos[1]) < 60
          and 0.3 < math.hypot(tr[0] - pos[0], tr[2] - pos[2]) < 60]
    cam_at = max(by, key=count.get) if by else None
    if strict and cam_at is None:
        return None
    # The transform itself: of its copies in his object (the one with the most copies of the position round it) the
    # first (the next is the same transform again 0x60 on; the riding and fast-travel words are counted from the first).
    there = sorted({p + o for p, o, tr in mats if max(abs(x - y) for x, y in zip(tr, pos)) <= 0.02})
    spots = np.sort(addrs[held(pos, NEAR)])

    def crowd(addr):
        return int(((spots > addr - SPAN) & (spots < addr + SPAN)).sum())
    top = max(crowd(a) for a in there)
    matrix_at = next(a for a in there if crowd(a) == top)
    # While he moves the two are a frame apart, and the first may be the one that is not equal to the float: a search
    # made as he walked took the second (game 1.1.0, 2026-11-13), and with it words 0x60 from where they are.
    if matrix_at - 0x60 in {p + o for p, o, tr in mats if max(abs(x - y) for x, y in zip(tr, pos)) <= NEAR}:
        matrix_at -= 0x60
    matrix = _reach(objs, matrix_at)[:2]
    if not matrix:
        return None
    # The independent copies: outside his object, one per place in memory, those only one pointer leads to first (an
    # object of its own rather than a slot in a pool, which the game may fill otherwise the next time it runs).
    how = {int(a): _reach(objs, int(a)) for a in spots if abs(int(a) - matrix_at) >= 0x4000}
    # One per pointer: two copies behind the same nearest pointer are in one object.
    chains, seen = [], set()
    for a in sorted((a for a in how if how[a]), key=lambda a: (len(how[a]), how[a][0][1])):
        if how[a][0][0] not in seen:
            chains.append(how[a][0])
            seen.add(how[a][0][0])
        if len(chains) >= 6:
            break
    if not chains:
        return None
    # The camera: the place 12 bytes after one of those copies that holds the camera's own position (cam_at), in the
    # most objects. Without that to go by (not strict): one a few units from Link, which while he walks may be a copy
    # of his own position a frame old, that reads as no camera once he stands (taken so on game 1.1.0, 2026-11-13).
    votes = {}
    if cam_at is not None:
        # Known the camera's position, its copies are looked for directly: the place after a copy of Link's position
        # that holds it. While Link walks the camera's object keeps his position a few frames behind his transform
        # (more than NEAR from it: a search made as he walked found no camera on game 1.1.0, 2026-11-13), so the
        # copy before it need only be within CAM_LAG of him.
        for c in map(int, addrs[held(cam_at, NEAR)]):
            if abs(c - matrix_at) < 0x4000:
                continue
            b = proc.read(c - 12, 12)
            q = struct.unpack('<3f', b) if b else None
            if q and all(math.isfinite(v) for v in q) and math.dist(q, pos) <= CAM_LAG and math.dist(cam_at, pos) > NEAR:
                got = _reach(objs, c)
                if got:
                    votes.setdefault(round(cam_at[0], 1), []).append((len(got), got[0][1] - 0xC, got[0][0]))
    else:
        for a in how:
            b = proc.read(a + 12, 12)
            q = struct.unpack('<3f', b) if b else None
            if not (q and how[a] and all(math.isfinite(v) for v in q)):
                continue
            if abs(q[1] - pos[1]) < 60 and 0.3 < math.hypot(q[0] - pos[0], q[2] - pos[2]) < 60:
                votes.setdefault(tuple(round(v, 1) for v in q), []).append(how[a][0])
    if cam_at is not None:
        # Of the places that hold it, the one fewest pointers lead to first (an object of its own rather than a slot in
        # a pool), then the nearest to its pointer: as for the copies of Link's position.
        best = min((c for v in votes.values() for c in v), default=None)
        cam = (best[2], best[1]) if best else None
    else:
        cam = min(max(votes.values(), key=len), key=lambda x: x[1]) if votes else None
    return {'pos': pos, 'matrix': matrix, 'matrix_at': matrix_at, 'chains': chains, 'copies': n,
            'camera': (cam[0], cam[1] + 0xC) if cam else None}


def _flag(proc, addr):
    """The riding flag at addr: 0 or 1, or None for anything else."""
    b = proc.read(addr, 4)
    v = struct.unpack('<I', b)[0] if b else None
    return v if v in (0, 1) else None


def _pointer(proc, addr):
    """The pointer whose upper half is the word at addr (the second riding word and the fast-travel word are such
    halves: livegame.Live.RIDING): False for a null one, True for one that leads to memory the game has, None for
    anything else."""
    b = proc.read(addr - 4, 8)
    q = struct.unpack('<Q', b)[0] if b else None
    if q is None:
        return None
    return False if q == 0 else True if q % 4 == 0 and proc.read(q, 8) is not None else None


def _riding_ok(proc, at, rels):
    """Whether the two riding words could be at at + rels: a flag and a pointer that say the same."""
    flag, held = _flag(proc, at + rels[0]), _pointer(proc, at + rels[1])
    return flag is not None and held is not None and bool(flag) == held


def words(proc, at):
    """(the riding words' distances, the fast-travel word's) from Link's transform at `at`, or None while they cannot
    be told. A version has all three at its own distances, and they are told only at rest, when the flag is 0 and
    both pointers are null. The set that is wholly off is taken, 1.0.0's first: on 1.2.1 the place of 1.0.0's
    fast-travel word holds a 3 (as a pointer's upper half, an address that may well be readable: no "is it a pointer"
    test rules it out, only "is it null" does), while on 1.0.0 the other set's places hold 0 like anything unused
    (SkyboundTOTK, 2026-11-12: taken one by one, the search took the wrong ones there). While Link rides or travels
    (a save loading is one) no set is off: nothing is taken then, and they are asked for again (livegame.Live._auto_tick,
    once a second: on game 1.1.0, 2026-11-13, two searches 45 s apart both fell into a fast travel)."""
    return next((s for s in WORD_SETS if _flag(proc, at + s[0][0]) == 0 and _pointer(proc, at + s[0][1]) is False
                 and _pointer(proc, at + s[1]) is False), None)


def find_names(objs, bufs):
    """(the map name's place, the shrine names' places): (global, offset) and [(global, offset)]."""
    field, shrines = None, {}
    for p, buf in bufs.items():
        for m in re.finditer(rb'MinusField\0', buf):
            o = m.start() - 0x50
            if o >= 0 and buf[o + 1:o + 10] == b'ainField\0' and buf[o:o + 1] in (b'M', b'\0'):
                if field is None or o < field[1]:
                    field = (objs[p], o)
        for m in re.finditer(rb'Dungeon\d{3}\0', buf):
            shrines.setdefault(m.group(0), []).append((objs[p], m.start()))
    if not shrines:
        return field, []
    # The name most copies hold is the shrine Link is in or was in last; a few of its copies, one per pointer. Of
    # at least MIN_SHRINE_COPIES: the first copies of a shrine's name to be written, as he goes in, are two or three,
    # and two that stayed at the shrine before that one while 32 hold the new one were taken on game 1.1.0
    # (2026-11-13: Jojon's shrine shown as Ekochiu's).
    best = max(shrines.values(), key=len)
    if len(best) < MIN_SHRINE_COPIES:
        return field, []
    picked, used = [], set()
    for g, o in sorted(best, key=lambda x: x[1]):
        if g not in used:
            picked.append((g, o))
            used.add(g)
        if len(picked) >= 6:
            break
    return field, picked if len(picked) >= 4 else []


def find_dragons(proc, objs, bufs, rails, rail_distance, reach=120.0):
    """[(global, [0x10, offset])] of the dragons' table (livegame.Live.DRAGONS): four records 0x68 apart behind the
    pointer 0x10 into an object, each with a place that lies on a dragon's rail."""
    out = []
    for p, buf in bufs.items():
        if len(buf) < 0x18:
            continue
        q = struct.unpack_from('<Q', buf, 0x10)[0]
        if not (0x10000 < q < 1 << 47 and q % 8 == 0):
            continue
        tab = proc.read(q, 0x1000)
        if not tab:
            continue
        f = np.frombuffer(tab, '<f4')
        # A record: the dragon's rotation (3 x 3, orthonormal), then its place (and its speed after that).
        w = np.lib.stride_tricks.sliding_window_view(f, 12)
        with np.errstate(all='ignore'):
            r0, r1, r2, at = w[:, 0:3], w[:, 3:6], w[:, 6:9], w[:, 9:12]
            ok = (_rotation(r0, r1, r2, 1e-2)
                  & np.isfinite(at).all(1) & (np.abs(at) < 1e4).all(1) & (np.abs(at) > 1).any(1))
        step = DRAGON_STRIDE // 4
        last = len(ok) - step * (DRAGON_COUNT - 1)
        cand = np.nonzero(ok[:last] & ok[step:last + step] & ok[2 * step:last + 2 * step] & ok[3 * step:last + 3 * step])[0]
        for i in cand:
            kinds = set()
            for k in range(DRAGON_COUNT):
                pos = tuple(float(x) for x in at[i + k * step])
                kind, d = min(((r['kind'], rail_distance(pos, r['line'])) for r in rails), key=lambda x: x[1])
                if d > reach:
                    break
                kinds.add(kind)
            else:
                if len(kinds) >= 3:
                    out.append((objs[p], [0x10, int(i) * 4 + 0x24]))
                    break
        if len(out) >= 2:
            break
    return out


def empty_profile():
    """A profile with nothing found in it: every key a builds.py profile can have, so that livegame.Live reads nothing
    at a 1.4.3 address through it. (Pins, stamps and Autobuild go by the fields' names on such a build, and are
    written only after mapmarks.write_proof: the 'marks' and 'autobuild' keys no longer decide it.)"""
    return {'CHAINS': [], 'POS_MATRIX': [], 'MATRIX': [], 'AHEAD': None, 'WARP': None, 'RIDING': None, 'FIELD': None, 'SHRINE': [],
            'CAMERA': None, 'DRAGONS': [], 'TRACKED': None, 'HORSE': None, 'HORSE_OUT': None, 'HORSE_CALC': None,
            'GAMEDATA_MGR': None, 'ANCHOR': True, 'marks': False, 'autobuild': False}


def other_words(proc, layout, kind):
    """The riding words ('RIDING') or the fast-travel word ('WARP') at the next of the known distances from Link's
    transform, for a layout whose current ones turned out not to tell (health.health_note); None if there is no
    other, or it does not hold what such words hold."""
    prof = layout['profile']
    if not prof['POS_MATRIX']:
        return None
    g, o = prof['POS_MATRIX'][0]
    base = proc.u64(layout['base'] + layout['where'].get(g, g)) if layout.get('base') else None
    if not base:
        return None
    if kind == 'RIDING':
        now = tuple(r - o for r in prof['RIDING'][1]) if prof['RIDING'] else None
        rest = [r for r in RIDING_REL if r != now]
        for rels in rest:
            if _riding_ok(proc, base + o, rels):
                return (g, tuple(o + r for r in rels))
        return None
    now = prof['WARP'][1] - o if prof['WARP'] else None
    for rel in (r for r in WARP_REL if r != now):
        if _pointer(proc, base + o + rel) is not None:
            return (g, o + rel)
    return None


def merged(old, new):
    """The layout old with what only new found added to it (a search made later: the dragons once the world is
    loaded, the shrine's name once Link has been in one). What old has is kept as it is."""
    prof = dict(old['profile'])
    for k, v in new['profile'].items():
        if not prof.get(k) and v:
            prof[k] = v
    return dict(old, profile=prof, where={**new['where'], **old['where']},
                found=old['found'] + [f for f in new['found'] if f not in old['found']])


def discover(proc, base, sv=None, rails=None, rail_distance=None, need_world=True):
    """The layout of the game at base, as far as it can be told right now: {'version', 'where', 'profile', 'found':
    [what was found], 'pos': Link's position or None, 'made'}. 'profile' always has every key a builds.py profile has
    (None for what was not found), so nothing is ever read at a 1.4.3 address through it. None if the game's program
    cannot be read at all.

    Link is looked for only in a loaded world, which the map's name tells, and taken only with his camera beside him
    (need_world; find_link says what went wrong without: the camera taken for Link at the title screen of game
    1.1.0, 2026-11-13, the app open while the game was started). need_world False is for a version whose map name
    or camera this search cannot find (livegame.Live._auto_search asks so only with a save loaded): one of the two is
    then enough, the name without a camera or a camera without the name, never neither (the title screen has
    neither, whatever the game's data says of a save)."""
    rng = data_range(proc, base)
    if rng is None:
        return None
    objs = objects(proc, base, *rng)
    bufs = {}
    for p in objs:
        b = proc.read(p, SPAN) or proc.read(p, 0x1000)
        if b:
            bufs[p] = b
    # Most of what looks like a pointer in the program's data leads nowhere: only what could be read counts from here on.
    objs = {p: objs[p] for p in bufs}
    prof = empty_profile()
    found, pos = [], None
    mgr = find_manager(proc, bufs, objs, sv) if sv is not None else None
    if mgr is not None:
        prof['GAMEDATA_MGR'] = mgr
        found.append('data')
    field, shrines = find_names(objs, bufs)
    link = find_link(proc, objs, bufs, strict=need_world or not field) if field or not need_world else None
    if link:
        pos = link['pos']
        prof['CHAINS'] = [(g, [o]) for g, o in link['chains']]
        prof['POS_MATRIX'] = [link['matrix'][0]]
        prof['MATRIX'] = list(link['matrix'])
        prof['CAMERA'] = link['camera']
        found += ['pos'] + (['camera'] if link['camera'] else [])
        g, o = link['matrix'][0]
        if field:
            # The copy of his position beside the map's name, where every measured version has one.
            # (Read from the snapshot Link's position was found in, not from the game now: while he walks the two
            # are further apart than NEAR and the copy was not found in a search made as he moved, 2026-11-13.)
            a = proc.u64(base + field[0])
            snap = bufs.get(a)
            b = snap[field[1] + AHEAD_REL:field[1] + AHEAD_REL + 12] if snap else None
            if not b or len(b) < 12:
                b = proc.read(a + field[1] + AHEAD_REL, 12) if a else None
            if b and max(abs(x - y) for x, y in zip(struct.unpack('<3f', b), pos)) <= NEAR:
                prof['AHEAD'] = (field[0], field[1] + AHEAD_REL)
        riding, warp = words(proc, link['matrix_at']) or (None, None)
        if riding:
            prof['RIDING'] = (g, tuple(o + r for r in riding))
            found.append('riding')
        if warp is not None:
            prof['WARP'] = (g, o + warp)
            found.append('warp')
    if field:
        prof['FIELD'] = field
        found.append('map')
    if shrines:
        prof['SHRINE'] = shrines
        found.append('shrine')
    if rails and rail_distance:
        prof['DRAGONS'] = find_dragons(proc, objs, bufs, rails, rail_distance)
        if prof['DRAGONS']:
            found.append('dragons')
    used = {prof['GAMEDATA_MGR'], *(g for g, _ in prof['CHAINS']), *(g for g, _ in prof['MATRIX']),
            *(g for g, _ in prof['SHRINE']), *(g for g, _ in prof['DRAGONS']),
            *(x[0] for x in (prof['WARP'], prof['RIDING'], prof['FIELD'], prof['CAMERA']) if x)} - {None}
    return {'version': VERSION, 'where': {g: g for g in sorted(used)}, 'profile': prof, 'found': found,
            'pos': pos, 'made': time.time(), 'objects': len(bufs), 'base': base,
            'matrix_at': link['matrix_at'] if link else None}


# ---- the layouts kept from one run of a game to the next (layouts.json in the app's data folder)

def _plain(x):
    if isinstance(x, dict):
        return {str(k): _plain(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_plain(v) for v in x]
    return x


def load(path, build):
    """The layout kept for a build id, or None (none kept, or kept by another version of this search)."""
    try:
        with open(path, encoding='utf-8') as f:
            got = json.load(f).get(build)
    except (OSError, ValueError, AttributeError):
        return None
    if not isinstance(got, dict) or got.get('version') != VERSION or not isinstance(got.get('profile'), dict):
        return None
    try:
        return dict(got, where={int(k): int(v) for k, v in got['where'].items()})
    except (ValueError, TypeError, AttributeError):
        return None


_KEEP_LOCK = threading.Lock()


def keep(path, build, layout):
    """Keeps a layout for a build id (None forgets it). The position thread and a search's thread may both keep one
    at once (2026-11-13: two writers of one temporary file left a file that was not JSON), so one at a time."""
    with _KEEP_LOCK:
        try:
            with open(path, encoding='utf-8') as f:
                every = json.load(f)
            if not isinstance(every, dict):
                every = {}
        except (OSError, ValueError):
            every = {}
        if layout is None:
            every.pop(build, None)
        else:
            every[build] = _plain(layout)
        import totkfmt as t
        t.write_json(path, every, indent=1)


if __name__ == '__main__':
    import sys
    import gamecode
    import memprobe as mp
    import save as S
    import totkfmt as t
    import builds
    import appstate
    import gameassets
    import livegame
    names, folders = t.game_pids()
    if not names + folders:
        sys.exit('no game is running')
    proc, base = gamecode.attach(mp.Proc((names + folders)[0]))
    if base is None:
        sys.exit("the game's main program was not found in its memory")
    saves = sorted(t.save_files(appstate.game_root()), key=os.path.getmtime)
    rails = gameassets.dragon_rails()
    t0 = time.time()
    lay = discover(proc, base, S.Save.load(saves[-1]) if saves else None, rails, gameassets.rail_distance)
    took = time.time() - t0
    print(f'build id {build_id(proc, base)}; {lay["objects"]} objects; {took:.2f} s; found {lay["found"]}')
    # What a row has for this build, or the class's own layout if it is 1.4.3 itself: to compare with.
    known = builds.identify(proc, base) or ({'where': {}, 'profile': {}} if builds.is_base(proc, base) else None)

    def hexed(x, there=False):
        """x with its numbers in hex; there: the 1.4.3 offsets a row names its globals by turned into this build's."""
        if isinstance(x, (list, tuple)):
            return [hexed(y, there) for y in x]
        if isinstance(x, int) and not isinstance(x, bool):
            return hex(known['where'].get(x, x) if there and x > 0x100000 else x)
        return x
    for k, v in lay['profile'].items():
        line = f'  {k}: {hexed(v)}'
        if known and k in ('CHAINS', 'POS_MATRIX', 'MATRIX', 'WARP', 'RIDING', 'FIELD', 'SHRINE', 'CAMERA', 'DRAGONS', 'GAMEDATA_MGR'):
            line += '\n      row: ' + str(hexed(known['profile'].get(k, getattr(livegame.Live, k, None)), True))
        print(line)
    print('  pos', lay['pos'])
