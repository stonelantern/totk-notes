"""Finds the game's globals in its own ARM64 code, so that Link's live position works on any game version the recomp
is built from, not only the one the addresses were found in.

The addresses in livegame.Live are offsets into the game's main program (its .bss), so they move between game updates.
Code that uses a global loads its address with ADRP + ADD (or LDR); a stretch of that code, with every address and
branch target masked out, is a signature that still matches after an update moves things around. `make` builds
signatures for the known globals from a build where their addresses are known (written to live_sigs.json); `locate`
finds each signature in another build's code and decodes where its ADRP + ADD points. Several sites per global vote.

Making and checking the signatures is spike/gamecode_cli.py (make, locate).
"""
import os
from collections import Counter

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SIGS = os.path.join(HERE, 'live_sigs.json')
MAX_WORDS = 48


def mod0(proc, base):
    """The program's MOD0 header: (its offset from the program's start, dynamic, bss start, bss end, eh_frame_hdr start)
    with the four as offsets from the program's start, or None where the header's magic is not there (a read that
    failed, a region that is no program). The one reader of it (it was parsed in four places with different checks,
    one with none: audit C72)."""
    import struct
    head = proc.read(base + 4, 4)
    off = struct.unpack('<I', head)[0] if head else 0
    hdr = proc.read(base + off, 0x14) if 0 < off < 1 << 30 else None
    if not hdr or len(hdr) < 0x14 or hdr[:4] != b'MOD0':
        return None
    return (off, *(off + v for v in struct.unpack_from('<4i', hdr, 4)))


def main_base(proc):
    """Where the game's main program sits in the running game: 0x7000000000 in this recomp, else the start of the
    first region of guest memory, 16 MB or more, that holds a Switch program (its MOD0 header, at the offset its second
    word gives). UltraTears loads it at 0x800000000 (its src/runtime/rt.h MAIN_BASE) into read-write memory, so
    writable regions are looked at too (its sdk and subsdk0 modules are under 16 MB). None if there is none."""
    import struct
    import memprobe as mp

    def is_module(base):
        head = proc.read(base, 8)
        if not head:
            return False
        mod0 = struct.unpack_from('<I', head, 4)[0]
        return 0 < mod0 < 1 << 30 and proc.read(base + mod0, 4) == b'MOD0'

    if is_module(mp.MAIN_BASE):
        return mp.MAIN_BASE
    for base, size, _ in proc.regions(prot=mp.PAGE_READABLE):
        if size >= 1 << 24 and is_module(base):
            return base
    return None


def attach(proc):
    """(what to read the game through, where its main program sits in that): proc itself and main_base(proc) for a
    game that keeps the game's addresses as the host's; a memprobe.GuestProc for one that keeps the game's memory in
    a window (a committed region of 4 GiB or more: SkyboundTOTK), with the main program the biggest of the Switch
    programs found in it (its main at 0x8000000 beside a subsdk at 0xC700000, on 64 KiB steps: a third of a second).
    (proc, None) if no main program is found."""
    import struct
    import memprobe as mp
    base = main_base(proc)
    if base is not None:
        return proc, base
    for start, size, _ in list(proc.regions(0, 1 << 47, mp.PAGE_RW)):
        if size < 1 << 32:
            continue
        guest = mp.GuestProc(proc, start, size)
        best = None
        for off in range(0, min(size, 1 << 33), 0x10000):
            head = guest.read(off, 8)
            mod0 = struct.unpack_from('<I', head, 4)[0] if head else 0
            hdr = guest.read(off + mod0, 16) if 0 < mod0 < 1 << 28 else None
            if hdr and hdr[:4] == b'MOD0':
                extent = mod0 + struct.unpack_from('<i', hdr, 12)[0]         # to the end of its bss
                # (16 MB or more, as main_base asks: the main program is 70 MB, and bytes that only look like a
                # program's header in some other big region must not be taken for one)
                if extent >= 1 << 24 and (best is None or extent > best[0]):
                    best = (extent, off)
        if best:
            return guest, best[1]
    return proc, None


# text_of's last reading, shared: at attach four searches ask for the code at once (the signatures, the places, the
# loading screen, the frame time; about 60 MB each), and each read and joined its own, 600 MB at the peak (2026-11-17, measured). One
# reads it, the others wait for it and take the same array, and it is let go TEXT_KEEP seconds after it was last asked for.
_TEXT = {'key': None, 'ins': None, 'used': 0.0}
_TEXT_LOCK = __import__('threading').Lock()
TEXT_KEEP = 60.0


def text_of(proc, base):
    """The main program's code as uint32 instructions, read from the running game (its first, read-only segment up
    to the MOD0 header, which the recomp keeps mapped as the Switch would). The array is shared: read-only."""
    import time
    import threading
    key = (getattr(proc, 'h', None), getattr(proc, 'start', 0), base)
    with _TEXT_LOCK:
        if _TEXT['key'] != key or _TEXT['ins'] is None:
            _TEXT.update(key=key, ins=_text_read(proc, base))
        _TEXT['used'] = time.time()
        ins = _TEXT['ins']

    def drop():
        with _TEXT_LOCK:
            if time.time() - _TEXT['used'] >= TEXT_KEEP - 0.5:
                _TEXT.update(key=None, ins=None)
    t = threading.Timer(TEXT_KEEP, drop)
    t.daemon = True
    t.start()
    return ins


def _text_read(proc, base):
    import struct
    mod0 = struct.unpack('<I', proc.read(base + 4, 4))[0]
    size = mod0 & ~0xFFF
    if size == 0:
        # The header sits at the start of the program here (Weeping of the Empire: MOD0 at + 8), so its place does not
        # end the code. The tables the loader keeps (the exception-handling index) lie after it in the read-only
        # data: their start, from the header, is a bound that holds all the code and not much more.
        eh = struct.unpack('<i', proc.read(base + mod0 + 16, 4))[0]
        size = (mod0 + eh) & ~0xFFF
    # (read straight into one buffer: joining the pieces held the code twice)
    out = bytearray(size)
    for o in range(0, size, 1 << 24):
        c = proc.read(base + o, min(1 << 24, size - o))
        if c is None or len(c) != min(1 << 24, size - o):
            return None
        out[o:o + len(c)] = c
    ins = np.frombuffer(out, np.uint32)
    ins.flags.writeable = False
    return ins


def _imm_reg_masks(ins, lo, hi):
    """Masks for ins[lo:hi]: bits that hold code or data addresses are 0, the rest 1."""
    m = np.full(hi - lo, 0xFFFFFFFF, np.uint32)
    page_regs = {}                                    # register -> index of the ADRP that set it
    for j, w in enumerate(int(x) for x in ins[lo:hi]):
        if (w & 0x1F000000) == 0x10000000:            # ADR / ADRP
            m[j] = 0x9F00001F
            if w & 0x80000000:
                page_regs[w & 31] = j
            continue
        rn, rd = (w >> 5) & 31, w & 31
        if (w & 0x7C000000) == 0x14000000:            # B / BL
            m[j] = 0xFC000000
        elif (w & 0xFF000010) == 0x54000000:          # B.cond
            m[j] = 0xFF00001F
        elif (w & 0x7E000000) == 0x34000000:          # CBZ / CBNZ
            m[j] = 0xFF00001F
        elif (w & 0x7E000000) == 0x36000000:          # TBZ / TBNZ
            m[j] = 0xFFF8001F
        elif (w & 0x3B000000) == 0x18000000:          # LDR (literal)
            m[j] = 0xFF00001F
        elif rn in page_regs and ((w & 0x7F800000) == 0x11000000 or (w & 0x3B000000) == 0x39000000):
            m[j] = 0xFFC003FF                         # ADD / LDR / STR (immediate) off an ADRP: the low 12 bits
        # A register this writes no longer holds a page (a store's low bits name the register it reads).
        if (w & 0x3B400000) != 0x39000000:
            page_regs.pop(rd, None)
    return m


def _search(ins, words, masks, first=None):
    """Indices where the masked pattern starts."""
    # Start from its most specific word.
    order = sorted(range(len(words)), key=lambda j: -bin(int(masks[j])).count('1'))
    a = order[0]
    cand = np.nonzero((ins & masks[a]) == words[a])[0] - a
    cand = cand[(cand >= 0) & (cand + len(words) <= len(ins))]
    for j in order[1:]:
        if len(cand) == 0:
            break
        cand = cand[(ins[cand + j] & masks[j]) == words[j]]
    return cand


SITES_STEP = 1 << 20       # instructions looked at at once by sites (8 MB per 64-bit array)


def sites(ins, addr):
    """(index of the ADRP, index of the ADD) of every ADRP + ADD (within 12 instructions) that makes addr. The ADRPs
    are found SITES_STEP instructions at a time: over all 11 million at once, its 64-bit arrays held about 370 MB
    (measured 2026-11-17)."""
    hits = []
    for lo in range(0, len(ins), SITES_STEP):
        part = ins[lo:lo + SITES_STEP]
        pc = (np.arange(len(part), dtype=np.int64) + lo) * 4
        adrp = (part & 0x9F000000) == 0x90000000
        imm = (((part >> 5) & 0x7FFFF).astype(np.int64) << 2) | ((part >> 29) & 3).astype(np.int64)
        imm = np.where(imm >= 1 << 20, imm - (1 << 21), imm)
        page = (pc & ~0xFFF) + (imm << 12)
        hits.extend(int(i) + lo for i in np.nonzero(adrp & (page == (addr & ~0xFFF)))[0])
    out = []
    for i in hits:
        rd = int(ins[i]) & 31
        for k in range(1, 12):
            if i + k >= len(ins):
                break
            w = int(ins[i + k])
            if (w & 0xFF800000) == 0x91000000 and (w >> 5) & 31 == rd and (w >> 10) & 0xFFF == addr & 0xFFF:
                out.append((int(i), int(i + k)))
                break
            if w & 31 == rd and (w & 0x9F000000) != 0x90000000:
                break
    return out


def target(ins, i, k):
    """The address an ADRP at i and an ADD at k make."""
    w = int(ins[i])
    imm = (((w >> 5) & 0x7FFFF) << 2) | ((w >> 29) & 3)
    if imm >= 1 << 20:
        imm -= 1 << 21
    return ((i * 4) & ~0xFFF) + (imm << 12) + ((int(ins[k]) >> 10) & 0xFFF)


def locate(ins, sigs, guessed=None):
    """{global offset (as in the signatures' build): its offset in this build} for each global, the address most
    of its sites agree on. A global with no site of its own (one reached only as a member of a bigger object) moves
    by as much as the nearest global found within 64 KiB of it. Those are estimates, not finds (on game 1.0.0 the two
    that were checked were both wrong, 2026-11-11): they are added to the set `guessed`, if one is given, so that the
    app can say which is which."""
    out = {}
    for g, lst in sigs.items():
        votes = Counter()
        for s in lst:
            words, masks = np.array(s['words'], np.uint32), np.array(s['masks'], np.uint32)
            hits = _search(ins, words, masks)
            if len(hits) == 1:
                at = int(hits[0])
                votes[target(ins, at + s['adrp'], at + s['add'])] += 1
        if votes:
            out[int(g, 16)] = votes.most_common(1)[0][0]
    for g in map(lambda x: int(x, 16), sigs):
        if g not in out:
            near = min(out, key=lambda o: abs(o - g), default=None)
            if near is not None and abs(near - g) < 1 << 16:
                out[g] = g + out[near] - near
                if guessed is not None:
                    guessed.add(g)
    return out
