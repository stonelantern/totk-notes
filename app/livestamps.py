"""The stamps and pins on the game's map, as the running game has them, read from (and placed into) its memory.

The map keeps them in its game data, each array twice (two copies side by side that the game updates together):
  stamps: layer (EnumArray 3523368596: Sky, Ground, Underground), symbol (EnumArray 349697220: Invalid, Sword, ...,
          Ore) and position (Vector2Array 4065313511, x and z), 300 each;
  pins:   colour (EnumArray 459450946: Invalid, Red, Blue, Yellow, Green, Purple, LightBlue) and position
          (Vector3Array 1603528463), 6 each, a slot per pin set, in the order they were set.
The save holds the same fields. A stamp slot whose symbol is Invalid is free, as is a pin slot whose colour is.

In memory (measured on the running game, from where its layers array starts, A the first copy and B the second):
the pin colours lie PIN_COLOUR before the layers, the symbols LAYER_TO_SYMBOL after them, the positions LAYER_TO_POS
after them and the pins' positions LAYER_TO_PIN_POS. They are found by that shape (300 layer values in a row, 300
symbols where they should be, and 6 pin colours before them), which only the map's own copy has (the game data's
first copy of the stamps lies otherwise, and the game's map does not read it).

What is written shows on the game's map the next time it is opened (the map reads them when it opens), and goes into
the game's next save. A stamp is written position, layer, then symbol last, so the game never sees half of one.
Everything a change writes is checked first (finite positions, values inside the game's enums) and packed before the
first byte goes out, through a handle opened for that change alone and checked to be the very process the arrays were
read from (open_writer); the arrays themselves are read through a handle that may only read.

On any other build of the game (NamedMarks, 2026-11-12) the five arrays are found by their names instead, through the
game data manager (gamedata.field_places): they are the game data's own arrays, each with its second copy, on game
1.2.1 at the very addresses the shape above gives there. Nothing is measured per version; the server writes through
them only once what they hold has equalled the player's save (equals_save, mapmarks.write_proof)."""
import contextlib
import ctypes
import ctypes.wintypes as wt
import math
import struct
import threading
import time

import numpy as np

COUNT, PINS = 300, 6
LAYER_TO_SYMBOL = 0x970            # symbols A; each copy B follows its A
LAYER_TO_POS = 0x20370
LAYER_TO_PIN_POS = 0x235D0
PIN_COLOUR = -0x50
COPY = {'layer': 4 * COUNT, 'symbol': 4 * COUNT, 'pos': 8 * COUNT, 'pin': 4 * PINS, 'pin_pos': 12 * PINS}
PROCESS_VM_WRITE, PROCESS_VM_OPERATION = 0x0020, 0x0008
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class Changed(Exception):
    """The slot a removal names no longer holds the mark the page showed (the game changed it since)."""


def _finite(*values):
    return all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in values)


def _index(i, lo, hi, what):
    """i as an index lo <= i < hi into one of the game's enums, or ValueError (a bool or a float is not one)."""
    if isinstance(i, bool) or not isinstance(i, (int, np.integer)) or not lo <= i < hi:
        raise ValueError(f'bad {what}: {i!r}')
    return int(i)


class LiveMarks:
    def __init__(self, layer_values, symbol_values, pin_values):
        """The enums' value hashes in order (the symbols' and the pins' first is Invalid)."""
        self.layers = np.array(layer_values, np.uint32)
        self.symbols = np.array(symbol_values, np.uint32)
        self.pins = np.array(pin_values, np.uint32)
        self.proc = None
        self.pid = None
        self.owned = False          # whether self.proc's handle is this object's to close (not the server's reader)
        self.addr = None
        self.lock = threading.Lock()
        self.next_try = 0
        self.searching = False      # a search for the arrays runs (_search, in a thread of its own)
        self.pid_source = None      # the game's process, as the server follows it (else the first program by name)
        self.may_write = None       # asked before every change with what the game is read through (mapmarks.write_proof)
        self._peeked = None         # the bytes peek last found to be the arrays
        self._peek_retry = 0.0      # when peek may try to find the arrays again (time.time())

    def _where(self, what, copy=0, addr=None):
        a = self.addr if addr is None else addr
        off = {'layer': 0, 'symbol': LAYER_TO_SYMBOL, 'pos': LAYER_TO_POS, 'pin': PIN_COLOUR,
               'pin_pos': LAYER_TO_PIN_POS}[what]
        return a + off + copy * COPY[what]

    def _attach(self):
        """Whether the arrays are found (called under self.lock). The search for them (a few seconds of reading the
        game's memory) runs in a thread of its own, without the lock: it held it before, and every read and change of
        the pins waited behind it for 3 to 4 s, every 10 s while the pins were not found (audit 2026-11-17, M-3)."""
        if self.proc is not None and self.addr is not None and self._valid(self.addr):
            return True
        if self.searching or time.time() < self.next_try:
            return False
        self.next_try = time.time() + 10           # a full search takes a few seconds: not more than every 10
        self._drop()
        pid = self.pid_source() if self.pid_source else _pid()
        if pid is None:
            return False
        self.searching = True
        threading.Thread(target=self._search, args=(pid,), daemon=True, name='pin search').start()
        return False

    SEARCH_WAIT = 10.0       # seconds a reading or a change waits for a search under way (a search takes 3 to 9 s)

    def _await(self):
        """Waits, without the lock, for a search for the arrays that is under way (or that this starts), up to
        SEARCH_WAIT: the request that comes first after the game starts gets the pins, as when the search ran inside it,
        and not "the game is not running" (2026-11-17); other requests are not held up meanwhile."""
        deadline = time.time() + self.SEARCH_WAIT
        while True:
            with self.lock:
                if self._attach() or not self.searching:
                    return
            if time.time() > deadline:
                return
            time.sleep(0.05)

    @staticmethod
    def _open(pid):
        """The game's process, read only (each change opens its own handle that may write, open_writer, and closes it
        again), or None."""
        import memprobe as mp
        try:
            return mp.Proc(pid)
        except OSError:
            return None

    def _search(self, pid):
        proc, addr = None, None
        try:
            proc = self._open(pid)
            if proc is not None:
                addr = self._find(proc)
        finally:
            with self.lock:
                self.searching = False
                if addr is not None:
                    self._drop()
                    self.proc, self.pid, self.owned, self.addr = proc, pid, True, addr
                elif proc is not None and hasattr(proc, 'close'):
                    proc.close()

    def _drop(self):
        """Forgets the game it reads, closing the handle it opened itself (a game closed or started again left one
        open for each search before 2026-11-17)."""
        if self.proc is not None and self.owned and hasattr(self.proc, 'close'):
            self.proc.close()
        self.proc, self.addr, self.owned = None, None, False

    # Read in pieces of FIND_CHUNK bytes, each with the COUNT words after it, so that a run across two pieces is found:
    # a region read whole (a port keeps the game's 4 GiB in one) made the search's arrays several times its size, the
    # 0.9 to 1.9 GB peaks of the audit (2026-11-17, M-1).
    FIND_CHUNK = 1 << 24

    def _find(self, proc=None):
        proc = proc or self.proc
        for base, size, _ in proc.regions():
            if size < 4 * COUNT:
                continue
            for off in range(0, size, self.FIND_CHUNK):
                b = proc.read(base + off, min(self.FIND_CHUNK + 4 * COUNT, size - off))
                if not b or len(b) < 4 * COUNT:
                    continue
                a = np.frombuffer(b[:len(b) // 4 * 4], '<u4')
                m = np.isin(a, self.layers)
                if m.sum() < COUNT:
                    continue
                run = np.convolve(m.astype(np.int16), np.ones(COUNT, np.int16), 'valid')
                for i in np.nonzero(run == COUNT)[0]:
                    if self._valid(base + off + 4 * int(i), proc):
                        return base + off + 4 * int(i)
        return None

    def _u32(self, addr, n, proc=None):
        b = (proc or self.proc).read(addr, 4 * n)
        return np.frombuffer(b, '<u4') if b and len(b) == 4 * n else None

    def _valid(self, addr, proc=None):
        lay = self._u32(self._where('layer', 0, addr), COUNT, proc)
        sym = self._u32(self._where('symbol', 0, addr), COUNT, proc)
        pin = self._u32(self._where('pin', 0, addr), PINS, proc)
        return self._values_ok(lay, sym, pin)

    def _values_ok(self, lay, sym, pin):
        """Whether the layers, symbols and pin colours read (u32 arrays, None where a read failed) are every one a value
        of its enum: what tells the arrays from other memory."""
        return (lay is not None and sym is not None and pin is not None and np.isin(lay, self.layers).all()
                and np.isin(sym, self.symbols).all() and np.isin(pin, self.pins).all())

    def _known(self):
        """Whether where the arrays are is known (called under self.lock)."""
        return self.proc is not None and self.addr is not None

    PEEK_RETRY = 1.0         # seconds between peek's attempts to find the arrays while they are not found

    def peek(self):
        """The five arrays' first copies as bytes, in COPY's order, read without waiting: None while the game or its
        arrays are not found, a search for them runs, or a read fails. Whatever the game does to its stamps and pins
        changes them (mapmarks.marks_version, which the live readings carry 30 times a second, so that the page asks for
        the marks the moment they change: PLANNED.md 1.4.0 d). Only bytes that differ from the last ones are checked to
        be the arrays (_values_ok), and where they are not the arrays are looked for again (_attach): on the running
        game (1.4.3, 2026-12-19) the five reads took 19 us and the check 72 more (141 by the fields' names), which at
        every look would have been most of its cost."""
        with self.lock:
            if not self._known():
                self._peeked = None
                # (by the fields' names an attempt asks the game data for five entries under LIVE_LOCK: not more than
                # once every PEEK_RETRY while they lead to no arrays, as read() is asked once a second: review of 1.4.0 d)
                if time.time() < self._peek_retry:
                    return None
                if not self._attach():
                    self._peek_retry = time.time() + self.PEEK_RETRY
                    return None
            for attempt in (0, 1):
                got = tuple(self.proc.read(self._where(what, 0), size) for what, size in COPY.items())
                if any(b is None or len(b) != size for b, size in zip(got, COPY.values())):
                    break
                if got == self._peeked:
                    return got
                u32 = lambda b: np.frombuffer(b, '<u4')
                if self._values_ok(u32(got[0]), u32(got[1]), u32(got[3])):
                    self._peeked = got
                    return got
                # (not the arrays any more: the game made them again elsewhere, or it is another run of it)
                self._peeked = None
                if attempt or not self._attach():
                    break
            self._peeked = None
            return None

    def raw(self):
        """The five arrays as the game holds them, {'layer', 'symbol', 'pos', 'pin', 'pin_pos': bytes}, or None if the
        game is not found or the two copies of one differ (caught between the game's two writes)."""
        self._await()
        with self.lock:
            if not self._attach():
                return None
            out = {}
            for what, size in COPY.items():
                a, b = self.proc.read(self._where(what, 0), size), self.proc.read(self._where(what, 1), size)
                if a is None or a != b:
                    return None
                out[what] = a
            return out

    def read(self):
        """{'stamps': [{slot, pos [x, z], layer index, symbol index}], 'pins': [{slot, pos [x, y, z], colour index}]}
        of what is placed, or None if the game is not found."""
        self._await()
        with self.lock:
            if not self._attach():
                return None
            lay = self._u32(self._where('layer'), COUNT)
            sym = self._u32(self._where('symbol'), COUNT)
            pos = self.proc.read(self._where('pos'), 8 * COUNT)
            pin = self._u32(self._where('pin'), PINS)
            pin_pos = self.proc.read(self._where('pin_pos'), 12 * PINS)
            if lay is None or sym is None or pos is None or pin is None or pin_pos is None:
                self._drop()
                return None
            pos = np.frombuffer(pos, '<f4').reshape(COUNT, 2)
            pin_pos = np.frombuffer(pin_pos, '<f4').reshape(PINS, 3)
            index = lambda values, v: int(np.nonzero(values == v)[0][0])
            stamps = [{'slot': i, 'pos': [round(float(pos[i, 0]), 1), round(float(pos[i, 1]), 1)],
                       'layer': index(self.layers, lay[i]), 'symbol': index(self.symbols, sym[i])}
                      for i in range(COUNT) if sym[i] != self.symbols[0]]
            pins = [{'slot': i, 'pos': [round(float(v), 1) for v in pin_pos[i]], 'colour': index(self.pins, pin[i])}
                    for i in range(PINS) if pin[i] != self.pins[0]]
            return {'stamps': stamps, 'pins': pins}

    def place_stamp(self, x, z, layer_index, symbol_index):
        """Writes a stamp into the first free slot; its slot, or None (game not found, or all 300 used).
        ValueError, with nothing written, for a position that is not a finite number or an index outside the enums
        (the symbol's 0 is Invalid, which is no stamp)."""
        if not _finite(x, z):
            raise ValueError('bad position')
        lay = struct.pack('<I', int(self.layers[_index(layer_index, 0, len(self.layers), 'layer')]))
        sym = struct.pack('<I', int(self.symbols[_index(symbol_index, 1, len(self.symbols), 'symbol')]))
        pos = struct.pack('<2f', x, z)
        self._await()
        with self.lock:
            if not self._attach():
                return None
            free = np.nonzero(self._u32(self._where('symbol'), COUNT) == self.symbols[0])[0]
            if not len(free):
                return None
            i = int(free[0])
            self._write_all([w for c in (0, 1) for w in ((self._where('pos', c) + 8 * i, pos), (self._where('layer', c) + 4 * i, lay))]
                            + [(self._where('symbol', c) + 4 * i, sym) for c in (0, 1)])
            return i

    def place_pin(self, x, y, z, colour_index):
        """Sets the pin of a colour (moved if it is already set, as the game's Stamp Box has one of each); its
        slot, or None. ValueError, with nothing written, as for place_stamp."""
        if not _finite(x, y, z):
            raise ValueError('bad position')
        colour_index = _index(colour_index, 1, len(self.pins), 'colour')
        col, pos = struct.pack('<I', int(self.pins[colour_index])), struct.pack('<3f', x, y, z)
        self._await()
        with self.lock:
            if not self._attach():
                return None
            pin = self._u32(self._where('pin'), PINS)
            same = np.nonzero(pin == self.pins[colour_index])[0]
            free = np.nonzero(pin == self.pins[0])[0]
            if not len(same) and not len(free):
                return None
            i = int(same[0] if len(same) else free[0])
            self._write_all([(self._where('pin_pos', c) + 12 * i, pos) for c in (0, 1)]
                            + [(self._where('pin', c) + 4 * i, col) for c in (0, 1)])
            return i

    def remove(self, kind, slot, expect=None):
        """Frees a stamp's or a pin's slot, as removing it on the game's map does. expect: the mark as read() gave it
        ({'pos', 'symbol'} or {'pos', 'colour'}), which the slot must still hold, or Changed is raised and nothing
        written: the game may have moved its marks since the page showed them. ValueError for a kind other than
        'stamp' or 'pin' or a slot outside the arrays."""
        if kind not in ('stamp', 'pin'):
            raise ValueError(f'bad kind: {kind!r}')
        what, n, values = ('symbol', COUNT, self.symbols) if kind == 'stamp' else ('pin', PINS, self.pins)
        slot = _index(slot, 0, n, 'slot')
        self._await()
        with self.lock:
            if not self._attach():
                return False
            if expect is not None and self._mark(kind, slot) != self._rounded(kind, expect):
                raise Changed()
            free = struct.pack('<I', int(values[0]))
            self._write_all([(self._where(what, c) + 4 * slot, free) for c in (0, 1)])
            return True

    def _mark(self, kind, slot):
        """(position as read() rounds it, enum index) of a slot as the game holds it now; the index is 0 (Invalid)
        for a free slot. Needs the lock."""
        if kind == 'stamp':
            v, raw = self._u32(self._where('symbol') + 4 * slot, 1), self.proc.read(self._where('pos') + 8 * slot, 8)
            values, n = self.symbols, 2
        else:
            v, raw = self._u32(self._where('pin') + 4 * slot, 1), self.proc.read(self._where('pin_pos') + 12 * slot, 12)
            values, n = self.pins, 3
        if v is None or raw is None:
            raise Changed()
        found = np.nonzero(values == v[0])[0]
        return [round(float(c), 1) for c in struct.unpack(f'<{n}f', raw)], int(found[0]) if len(found) else -1

    @staticmethod
    def _rounded(kind, expect):
        try:
            return [round(float(c), 1) for c in expect['pos']], int(expect['symbol' if kind == 'stamp' else 'colour'])
        except (KeyError, TypeError, ValueError):
            raise ValueError('bad mark to remove')

    def _write_all(self, writes):
        """Writes [(game address, bytes)] in their order through one handle opened for them and closed after. Nothing
        is written when the proof (may_write) or the handle fails: OSError."""
        if self.may_write and not self.may_write(self.proc):
            raise OSError('not proved for this run of the game')
        with self._writer() as put:
            for addr, data in writes:
                put(addr, data)

    @contextlib.contextmanager
    def _writer(self):
        import memprobe as mp
        h = open_writer(self.pid, self.proc)
        try:
            yield lambda addr, data: write(h, self.proc, addr, data)
        finally:
            mp.k32.CloseHandle(wt.HANDLE(h))


class NamedMarks(LiveMarks):
    """The same on a build whose layout was not measured: each array and its second copy where the game data manager
    has the field of that name. source() gives (what to read the game through, its process id, {'layer' | 'symbol' |
    'pos' | 'pin' | 'pin_pos': (address, address of the copy)}), or None while the game or its data is not found."""

    def __init__(self, layer_values, symbol_values, pin_values, source):
        super().__init__(layer_values, symbol_values, pin_values)
        self.source = source
        self.at = None

    def _where(self, what, copy=0, addr=None):
        return self.at[what][copy]

    def _known(self):
        return self.proc is not None and self.at is not None

    def _attach(self):
        # Read through the server's own reader (not this object's to close); the game may have been started again
        # since a request was let through, so _write_all asks may_write again for the very reader written to.
        got = self.source()
        self.owned = False
        if not got:
            self.proc = self.at = None
            return False
        self.proc, self.pid, self.at = got
        # What the names lead to must look like the arrays (every value one of the enum's), as on the measured build.
        if not self._valid(None):
            self.proc = self.at = None
            return False
        return True


def _started(handle):
    """When the process behind a handle started (GetProcessTimes' creation time), or None."""
    import memprobe as mp
    times = [wt.FILETIME() for _ in range(4)]
    if not mp.k32.GetProcessTimes(wt.HANDLE(handle), *(ctypes.byref(t) for t in times)):
        return None
    return times[0].dwHighDateTime << 32 | times[0].dwLowDateTime


def open_writer(pid, reader):
    """A handle that may write into the game that reader reads (memprobe.Proc or GuestProc), or OSError. Opened by
    the process id, then checked to be that very process by its start time: Windows gives a process id out again
    once its process is gone, so a game started again could otherwise be written at the old run's addresses. The
    caller closes it."""
    import memprobe as mp
    h = mp.k32.OpenProcess(PROCESS_VM_WRITE | PROCESS_VM_OPERATION | PROCESS_QUERY_LIMITED_INFORMATION, False, pid) if pid else None
    if not h:
        raise OSError('the game could not be opened for writing')
    started = _started(h)
    if started is None or started != _started(getattr(reader, 'h', None) or 0):
        mp.k32.CloseHandle(wt.HANDLE(h))
        raise OSError('the game was started again')
    return h


def write(handle, proc, addr, data):
    """Writes data at the game's address addr through a handle that may write: at the host's address for a game read
    through a window of its own addresses (memprobe.GuestProc), which is where its memory is."""
    import memprobe as mp
    n = ctypes.c_size_t()
    buf = ctypes.create_string_buffer(data, len(data))
    if not mp.k32.WriteProcessMemory(wt.HANDLE(handle), ctypes.c_uint64(addr + getattr(proc, 'start', 0)), buf, len(data), ctypes.byref(n)):
        raise OSError(ctypes.get_last_error())
    if n.value != len(data):
        raise OSError(f'wrote {n.value} of {len(data)} bytes')


def equals_save(raw, sv, fields):
    """Whether the five arrays the game holds (LiveMarks.raw) are those of a save (save.Save): the proof that the
    names lead to the map's stamps and pins on this build, before anything is written through them. fields: {'layer',
    'symbol', 'pos', 'pin', 'pin_pos': name hash}."""
    types = {'layer': ('EnumArray', '<u4'), 'symbol': ('EnumArray', '<u4'), 'pos': ('Vector2Array', '<f4'),
             'pin': ('EnumArray', '<u4'), 'pin_pos': ('Vector3Array', '<f4')}
    for what, (typ, fmt) in types.items():
        v = sv.get(typ, fields[what])
        if not isinstance(v, list) or np.array(v, fmt).tobytes() != raw[what]:
            return False
    return True


def _pid():
    # Windows' own process list (memprobe.pid_of), not a `tasklist` started every 10 s while the game is closed.
    # Either native build (totkfmt.GAMES): the recomp's totk.exe or UltraTears.exe.
    import memprobe as mp
    import totkfmt as t
    return mp.pid_of_any(t.game_exes())[0]
