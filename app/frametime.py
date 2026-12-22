"""The game's own frame time, read from the running game: what the HUD's stamina wheel works out the length of its red
sprint stretch with (docs/RESEARCH.md "Link's stamina"), and what the marks' reply waits two frames of
(mapmarks.settle_seconds, docs/RESEARCH.md "The Stamp Box's choice and its Set").

The game keeps the time of the frame it is making in one object that a global points at (main+0x3ADA848 in 1.4.3,
loaded by 178 places in its code). Its floats, from its start: the frame's length in frames of a 30-a-second clock
(0.208 at 144 frames a second), that length's inverse, the length in seconds, the frames a second, then the first three
again scaled by the game's speed (the same at the normal speed). The HUD's wheel (the update at 0x2129604 in 1.4.3)
sets its GaugeSpeed frame to 30 x the fall of its Gauge frame this frame x the scaled length / the length, so the
Link card's wheel needs the scaled length (+0x10) as the game had it when the stamina was read.

Found in any build by eight of those loads, a masked stretch of code around each ADRP + ADD (gamecode.make_sig on
1.4.3's code; spike/frametime_sigs.py makes them again), the address most of them agree on (gamecode.locate), and
checked at every reading by the object's own arithmetic: each length times its inverse is 1, the length in frames is 30
times the length in seconds, and the frames a second are the inverse of the seconds. A build whose code does not match
finds nothing, and says so in the status list and the report (the card's wheel then draws no red stretch).
"""
import math
import struct
import threading

import gamecode

# The global as 1.4.3 has it, and the loads of it that find it in another build (spread over the code: 0x10252c,
# 0x561780, 0x95348c, 0x196ac9c, 0x1f581ac, 0x20eb2d0, 0x212d4ec and 0x2169b78 in 1.4.3).
GLOBAL = 0x3ADA848
SIGS = [
    {'words': [2051086592, 1409286144, 2415919113, 2432696617, 3103881832, 4181721401],
     'masks': [4294967295, 4278190111, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
    {'words': [505528320, 2483027968, 2415919112, 2432696584, 4181721352, 3108058377],
     'masks': [4294967295, 4227858432, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
    {'words': [4181729896, 3019898888, 2415919112, 2432696584, 4181721352, 3108058377],
     'masks': [4294967295, 4278190111, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
    {'words': [4181721800, 4177527784, 2415919112, 2432696584, 4181721344, 2483027968],
     'masks': [4294967295, 4294967295, 2667577375, 4290774015, 4294967295, 4227858432], 'adrp': 2, 'add': 3},
    {'words': [706675688, 956426248, 2415919112, 2432696584, 4181721352, 3108058377],
     'masks': [4294967295, 4294967295, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
    {'words': [3594453248, 335544320, 2415919112, 2432696584, 4181721352, 3175092490],
     'masks': [4294967295, 4227858432, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
    {'words': [4181746952, 3594453248, 2415919124, 2432696980, 3175112297, 4181721736],
     'masks': [4294967295, 4294967295, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
    {'words': [956965704, 335544320, 2415919112, 2432696584, 4181721352, 3175092481],
     'masks': [4294967295, 4227858432, 2667577375, 4290774015, 4294967295, 4294967295], 'adrp': 2, 'add': 3},
]
FLOATS = 7                      # the object's floats read: the three lengths and the frames a second, then the three scaled
SCALED = 4                      # the scaled length in frames of the 30-a-second clock (+0x10)
NEAR = 1e-3                     # how near the object's arithmetic must hold (float32 rounding is a hundred times smaller)


def valid(f):
    """Whether seven floats are the frame-time object: each length times its inverse is 1, the length in frames 30
    times the length in seconds, the frames a second the inverse of the seconds (a frame of up to a second). The scaled
    three may all be 0 (the game's clock stopped), else they hold the same rules."""
    if len(f) != FLOATS or not all(math.isfinite(x) for x in f[:4]):
        return False
    a, inv, sec, fps, sa, sinv, ssec = f

    def near(x, y):
        return abs(x - y) <= NEAR * max(1.0, abs(y))
    if not (0 < a <= 30 and near(a * inv, 1) and near(a, 30 * sec) and near(sec * fps, 1)):
        return False
    if not (math.isfinite(sa) and math.isfinite(ssec)) or sa < 0:
        return False
    if sa == 0:
        return ssec == 0
    return math.isfinite(sinv) and sa <= 30 and near(sa * sinv, 1) and near(sa, 30 * ssec)


class FrameTime:
    """The frame-time object of one run of the game: found in the background (its code is read once), then read at
    each stamina reading. state: 'looking', 'found' (the global is known), 'missing' (why: `why`); `checked`: a reading
    passed the object's arithmetic in this run."""

    def __init__(self, proc, base):
        self.proc, self.base = proc, base
        self.state, self.why, self.at, self.checked, self.error = 'looking', None, None, False, None
        # Readings of the found global that failed the object's arithmetic, and the last of them (for the report: a
        # build whose object differs is told from one whose Link never sprinted).
        self.rejected, self.last_bad = 0, None
        threading.Thread(target=self._find, daemon=True).start()

    def _find(self):
        try:
            ins = gamecode.text_of(self.proc, self.base)
            if ins is None or not len(ins):
                self.state, self.why = 'missing', "the game's code could not be read"
                return
            at = gamecode.locate(ins, {f'{GLOBAL:#x}': SIGS}).get(GLOBAL)
        except Exception as e:      # (kept for the report: a search that fails must not only keep "looking")
            self.error = f'{type(e).__name__}: {e}'
            self.state, self.why = 'missing', f'its search failed ({self.error})'
            return
        if at is None:
            self.state, self.why = 'missing', 'none of the game code that reads it was found in this version'
            return
        self.at, self.state = at, 'found'

    def _floats(self):
        """The object's FLOATS floats as the game has them now; None while the object is not found or what is read is
        not it."""
        if self.at is None:
            return None
        try:
            obj = self.proc.u64(self.base + self.at)
            raw = self.proc.read(obj, 4 * FLOATS) if obj else None
        except (OSError, struct.error, TypeError, ValueError):
            return None
        if not raw or len(raw) != 4 * FLOATS:
            return None
        f = struct.unpack(f'<{FLOATS}f', raw)
        if not valid(f):
            self.rejected += 1
            self.last_bad = [round(x, 6) for x in f]
            return None
        self.checked = True
        return f

    def scale(self):
        """The frame's length in frames of the 30-a-second clock, scaled by the game's speed ([object+0x10]), as the
        game has it now; None while the object is not found or what is read is not it."""
        f = self._floats()
        return None if f is None else f[SCALED]

    def seconds(self):
        """The frame's length in seconds, not scaled ([object+0x8]): it goes on while the game's clock is stopped, as
        with its map open, where the scaled three are 0 (mapmarks.settle_seconds); None as scale."""
        f = self._floats()
        return None if f is None else f[2]

    def report(self):
        """The report's lines (gamereport.game_report)."""
        line = (f"frame length (the stamina wheel's red stretch, the marks' settling, frametime.py): {self.state}"
                + (f' ({self.why})' if self.why else ''))
        if self.at is not None:
            line += f"; its global at main+{self.at:#x}; read and checked in this run: {'yes' if self.checked else 'not yet'}"
            if self.rejected:
                line += f'; readings refused by its checks: {self.rejected} (the last: {self.last_bad})'
        return [line]
