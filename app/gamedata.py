"""The running game's own copy of its save data (GameData), read by field name, on any build of the game.

The game data manager (a global, livegame.Live's 0x3AD66B0, found again in other builds by gamecode.py) holds one
descriptor per field type, a few words each: the type's field count, a pointer to its entries and a pointer to a
hash table of (name hash, entry index) pairs, 8 bytes each, with as many empty slots. Every entry is an object of a fixed size for its type (its
first word a vtable in the game's program) with the field's value in it, then a second copy of the value right after.
For Int fields in the build this was found in: count at manager + 0xD0, entries at + 0xD8 (0x28 bytes each, the value
at + 0x1C), names at + 0xE0. Found as the place of the value that turned from -1 to 1 as a horse was taken out of a
stable (the save's Int 0x8843D8D7), then checked on every Int of the save: all 5517 of them held the save's value.

None of those offsets is taken as given: for each type the descriptor, the entries' size and the value's place in
them are found by matching the player's save (a few hundred of its fields, which hold the same values in the game
while it runs, most of them never changing), so a build that moves them still works.

Arrays are the same, but their entries hold, instead of the value, the array's length and a pointer to its elements,
then the length and a pointer to the second copy (Vector3Array: descriptor at manager + 0x430, 0x48-byte entries,
the pair at + 0x28 and + 0x38; found on the Travel Medallions' places, 0x636B4637).

Bool and Enum fields (2026-11-06): the Bool descriptor sits at manager + 0x10 (24-byte entries: the flag is one byte at
+ 22 and its copy the next byte, + 23), the Enum one at + 0x250 (56-byte entries: the value, which is the enum value's
name hash, a word at + 24 with its copy after it). Both were found by the same matching as the rest, on the player's
save; read_many gets every field of a type in one read of its entries, which is how a thousand markers are checked a
second."""
import struct
import time

# Value sizes and formats of the types read here.
FORMATS = {'Int': ('<i', 4), 'UInt': ('<I', 4), 'Float': ('<f', 4), 'Vector3': ('<3f', 12),
           'Vector3Array': ('<3f', 12), 'IntArray': ('<i', 4), 'UIntArray': ('<I', 4), 'EnumArray': ('<I', 4), 'Int64': ('<q', 8), 'UInt64': ('<Q', 8), 'Bool': ('<B', 1), 'Enum': ('<I', 4)}
def _vec(fmt):
    """True for a vector's format ('<3f': a tuple of numbers), False for a number's."""
    return any(c.isdigit() for c in fmt)


DESCRIPTOR_SPAN = 0x1000     # how far into the manager the descriptors are looked for
SAMPLE = 400                 # save fields used to recognise a type's descriptor and its values


class GameData:
    def __init__(self, proc, mgr_addr, sv):
        """proc: memprobe.Proc; mgr_addr: the manager's address; sv: a save.Save of the player's (any slot)."""
        self.p, self.mgr, self.sv = proc, mgr_addr, sv
        self.types = {}      # type -> {'entries', 'stride', 'value', 'names': {hash: index}} or None (not found)
        self._flags_retry = (0.0, 15.0)     # object_flags' search: when it may run again, and the last wait (s)
        self._flags_saved = -1              # ... and the size of the save's set it last searched with
        self.tables = {}     # type -> (entries, stride, {hash: index}) or None, for field_places

    def _known(self, typ):
        """(hash, value) of the save's fields of a type, those that are not 0 first (they tell more)."""
        vals = [(h, self.sv.get(typ, h)) for h in self.sv.raw.get(typ, {})]
        vals = [(h, v) for h, v in vals if v is not None]
        if typ == 'Bool':
            # Mixed, true and false by turns: a byte that is always 1 (or 0) must not look like the flag.
            yes, no = [hv for hv in vals if hv[1]], [hv for hv in vals if not hv[1]]
            mixed = [x for pair in zip(yes, no) for x in pair]
            return mixed[:SAMPLE]
        if typ.endswith('Array'):
            # Arrays: those with something in them first.
            vals.sort(key=lambda hv: not any(any(e) if isinstance(e, tuple) else e for e in hv[1]))
            return vals[:SAMPLE]
        vals.sort(key=lambda hv: not any(hv[1]) if isinstance(hv[1], tuple) else hv[1] in (0, -1))
        return vals[:SAMPLE]

    def _find(self, typ):
        fmt, size = FORMATS[typ]
        known = self._known(typ)
        if len(known) < 3:
            return None
        head = self.p.read(self.mgr, DESCRIPTOR_SPAN)
        if not head:
            return None
        hashes = {h for h, _ in known}
        for o in range(0, DESCRIPTOR_SPAN - 24, 8):
            n = struct.unpack_from('<I', head, o)[0]
            entries, names = struct.unpack_from('<QQ', head, o + 8)
            if not (len(known) <= n < 1 << 20 and 0x10000000 < entries < 1 << 40 and 0x10000000 < names < 1 << 40):
                continue
            # A hash table: its slots (twice the fields, the empty ones 0) are read whole.
            raw = self.p.read(names, n * 16) or self.p.read(names, n * 8)
            if not raw:
                continue
            table = {h: i for h, i in struct.iter_unpack('<II', raw) if h and i < n}
            if sum(h in table for h in hashes) < 0.9 * len(hashes):
                continue
            # Only the save's fields the game has too: a save may hold a few the running game does not (one written by
            # a later game version, then played on an older one), and looking one of those up in the table stopped the
            # whole search with a KeyError (seen on game 1.0.0, 2026-11-11). Only these are sampled.
            have = [(h, v) for h, v in known if h in table]
            if len(have) < 3:
                continue
            # The entries' size: how far on the first entry's vtable comes again.
            first = self.p.read(entries, 0x400)
            if not first:
                continue
            vt = first[:8]
            stride = next((k for k in range(8, 0x400, 8) if first[k:k + 8] == vt), None)
            if not stride:
                continue
            if typ.endswith('Array'):
                found = self._array_place(entries, stride, table, have, fmt, size)
                if found is not None:
                    return {'entries': entries, 'stride': stride, 'value': found, 'names': table, 'fmt': fmt,
                            'size': size, 'array': True}
                continue
            # The value's place: where the save's values are, in most of the entries.
            best = None
            for off in range(8, stride - size + 1, 1 if size == 1 else 4):
                hits = 0
                for h, v in have[:120]:
                    b = self.p.read(entries + table[h] * stride + off, size)
                    got = struct.unpack(fmt, b) if b else None
                    hits += got is not None and (got if _vec(fmt) else got[0]) == v
                if best is None or hits > best[0]:
                    best = (hits, off)
            # Some fields change as the game runs (Link's position, the time): four in ten agreeing is plenty, as
            # nowhere else in an entry agrees with more than a few.
            # A flag is a single byte, so it must agree nearly everywhere (the sample is half true, half false).
            need = (0.9 if size == 1 else 0.4) * min(120, len(have))
            if best and best[0] >= max(3, need):
                return {'entries': entries, 'stride': stride, 'value': best[1], 'names': table, 'fmt': fmt,
                        'size': size, 'count': n}
        return None

    def _array_place(self, entries, stride, table, known, fmt, size):
        """Where an array entry holds its (length, pointer): the place where the save's arrays' lengths are, with
        their elements behind the pointer (most of them; some change as the game runs)."""
        sample = known[:60]
        for off in range(8, stride - 16 + 1, 8):
            lengths = elems = 0
            for h, v in sample:
                b = self.p.read(entries + table[h] * stride + off, 16)
                if not b:
                    continue
                n, ptr = struct.unpack_from('<I4xQ', b)
                if n != len(v):
                    continue
                lengths += 1
                data = self.p.read(ptr, n * size) if n and 0x10000000 < ptr < 1 << 40 else b''
                got = [struct.unpack_from(fmt, data, i * size) for i in range(n)] if len(data) == n * size else None
                got = [g if _vec(fmt) else g[0] for g in got] if got is not None else None
                elems += got is not None and all(g == tuple(e) if isinstance(e, (tuple, list)) else g == e
                                                 for g, e in zip(got, v))
            if lengths >= 0.9 * len(sample) and elems >= max(2, 0.4 * len(sample)):
                return off
        return None

    def get_array(self, typ, h):
        """An array field's live elements (a list of numbers or tuples), or None if it cannot be read."""
        if typ not in self.types:
            self.types[typ] = self._find(typ)
        d = self.types[typ]
        if not d or h not in d['names']:
            return None
        b = self.p.read(d['entries'] + d['names'][h] * d['stride'] + d['value'], 32)
        if not b:
            return None
        n, ptr, n2, ptr2 = struct.unpack('<I4xQI4xQ', b)
        if n != n2 or not 0 < n <= 4096:
            return None
        size, fmt = d['size'], d['fmt']
        a, a2 = self.p.read(ptr, n * size), self.p.read(ptr2, n * size)
        if not a or a != a2:   # caught between the two writes
            return None
        out = [struct.unpack_from(fmt, a, i * size) for i in range(n)]
        return out if _vec(fmt) else [v[0] for v in out]

    def array_range(self, typ, h, start, count):
        """Elements start .. start + count of a long array field (Hero's Path's 153,600 points: get_array stops at 4096),
        read from the first copy with the second copy's same stretch beside it, or None if the field cannot be read or
        the two copies differ (caught between the game's two writes)."""
        if typ not in self.types:
            self.types[typ] = self._find(typ)
        d = self.types[typ]
        if not d or h not in d['names']:
            return None
        b = self.p.read(d['entries'] + d['names'][h] * d['stride'] + d['value'], 32)
        if not b:
            return None
        n, ptr, n2, ptr2 = struct.unpack('<I4xQI4xQ', b)
        if n != n2 or not 0 < n or not ptr or not ptr2:
            return None
        size, fmt = d['size'], d['fmt']
        start, count = max(0, start), max(0, min(count, n - start))
        a, a2 = self.p.read(ptr + start * size, count * size), self.p.read(ptr2 + start * size, count * size)
        if count and (not a or a != a2):
            return None
        out = [struct.unpack_from(fmt, a, i * size) for i in range(count)]
        return n, (out if _vec(fmt) else [v[0] for v in out])

    def array_places(self, typ, h):
        """(length, address of the elements, address of their second copy) of an array field, to write an element
        in both copies as the game keeps them; or None."""
        if typ not in self.types:
            self.types[typ] = self._find(typ)
        d = self.types[typ]
        if not d or h not in d['names']:
            return None
        b = self.p.read(d['entries'] + d['names'][h] * d['stride'] + d['value'], 32)
        if not b:
            return None
        n, ptr, n2, ptr2 = struct.unpack('<I4xQI4xQ', b)
        if n != n2 or not 0 < n <= 4096 or not ptr or not ptr2:
            return None
        return n, ptr, ptr2

    def _table(self, typ):
        """(entries, size of an entry, {name hash: index}) of a type's descriptor, told by its name table alone: the
        one that holds the names of the save's fields of that type (nine in ten of them, a save may hold a few the
        game does not). For the types _find does not read: those with a field or two (Vector2Array has one, the
        stamps' places; BinaryArray three), whose values are not matched against the save one by one."""
        if typ in self.tables:
            return self.tables[typ]
        want = set(self.sv.raw.get(typ, ()))
        head = self.p.read(self.mgr, DESCRIPTOR_SPAN)
        found = None
        if want and head:
            for o in range(0, DESCRIPTOR_SPAN - 24, 8):
                n = struct.unpack_from('<I', head, o)[0]
                entries, names = struct.unpack_from('<QQ', head, o + 8)
                # (as many fields as the save has of the type, or a few more: the game's own, not saved)
                if not (len(want) * 0.9 <= n <= len(want) * 1.25 + 16 and 0x10000 < entries < 1 << 47 and 0x10000 < names < 1 << 47):
                    continue
                raw = self.p.read(names, n * 16) or self.p.read(names, n * 8)
                if not raw:
                    continue
                table = {h: i for h, i in struct.iter_unpack('<II', raw[:len(raw) // 8 * 8]) if h and i < n}
                if sum(h in table for h in want) < max(1, 0.9 * len(want)):
                    continue
                first = self.p.read(entries, 0x400) or b''
                stride = next((k for k in range(8, len(first) - 7, 8) if first[k:k + 8] == first[:8]), None)
                if stride or n == 1:
                    found = (entries, stride or 0x80, table)
                    break
        if found:
            # (a search that found nothing is made again the next time: the game may only have been starting)
            self.tables[typ] = found
        return found

    def field_places(self, typ, h, length):
        """The addresses of an array field's copies, by its name, for any array type on any build: the (count,
        pointer) pairs in the field's entry whose count is length, in the order they stand. Two for the plain arrays
        (the array and its second copy, which the game writes together); four for a BinaryArray (per copy a list of
        (capacity, pointer) for each element, then the elements' sizes). [] if the field or the pairs are not found.
        Found 2026-11-12 on game 1.2.1: Vector2Array and BoolArray entries hold the pairs at + 0x28 and + 0x20, a
        BinaryArray's four from + 0x20; what is behind them equalled the save's stamps, pins and Autobuild history."""
        t = self._table(typ)
        if not t or h not in t[2]:
            return []
        entries, stride, table = t
        e = self.p.read(entries + table[h] * stride, stride)
        if not e:
            return []
        out, last = [], None
        for o in range(8, len(e) - 15, 8):
            n, hi, ptr = struct.unpack_from('<IIQ', e, o)
            if n == length and hi == 0 and 0x10000 < ptr < 1 << 47 and self.p.read(ptr, 1) is not None:
                if last is not None and o != last + 16:
                    break               # the pairs stand together; a later word that happens to look like one is not one
                out.append(ptr)
                last = o
        return out

    def read_many(self, typ, hashes):
        """{hash: value} for the fields of a scalar type named, from one read of all the type's entries (a Bool is
        24 bytes, 21,000 of them 0.5 MB); a field caught between the game's two writes, or not in the game, is left
        out. None if the type cannot be read."""
        if typ not in self.types:
            self.types[typ] = self._find(typ)
        d = self.types[typ]
        if not d or d.get('array') or 'count' not in d:
            return None
        block = self.p.read(d['entries'], d['count'] * d['stride'])
        if not block or len(block) < d['count'] * d['stride']:
            return None
        size, fmt, stride, off = d['size'], d['fmt'], d['stride'], d['value']
        # (the format's unpacker and whether it is a vector worked out once, not for each of the thousands of fields:
        # _vec looked at the format's every character for each, most of the live done refresh's time; a call of the
        # refresh's took 7.8 ms before and 3.0 after under the profiler, spike/liveprof.py cprof, 2026-12-18)
        unpack, vec, names = struct.Struct(fmt).unpack, _vec(fmt), d['names']
        out = {}
        for h in hashes:
            i = names.get(h)
            if i is None:
                continue
            a = i * stride + off
            v, copy = block[a:a + size], block[a + size:a + 2 * size]
            if v != copy:
                continue
            v = unpack(v)
            out[h] = v if vec else v[0]
        return out

    def object_flags(self, saved):
        """The per-object flags the game has set now (Bool64bitKey: most chests, Addison signs, Old map spots) as a set of
        64-bit keys, or None if the table cannot be found. Found 2026-11-11 by scanning memory for the game's list of all
        its keys (130,375 of them, from its data list): they sit sorted in one table of 16-byte entries (the key, then
        the reset rule and a few flag bytes), described in the manager like the other types (a count, then the entries'
        pointer; count at manager + 0xC58 in this build). A flag that is set has a byte in the entry's second half that
        is not 0 (byte 12 is 1, byte 14 is 2; unset entries have 0 there), so a reading is one 2 MB read. As with the
        other types nothing is taken as given: the table is the descriptor whose keys hold most of the player's save's set
        keys (`saved`), and the byte is the one non-zero, with one value, for few entries that are mostly the save's
        (_find_object_flags says why not "most of the save's"). Opening a chest
        showed in it within a second, and a blood moon's reset clears it, as the game's own map does."""
        import numpy as np
        d = self.types.get('Bool64bitKey')
        if not d:
            # A search that found nothing is not kept, so a save with more flags later can still find it; but it reads
            # up to some hundred MB, so it is tried again only after a wait that doubles each time, up to 10 minutes
            # (it ran every second before: audit 2026-11-17, M-5).
            now = time.monotonic()
            if len(saved) != self._flags_saved:
                # Another save (a new game has too few flags to find the table by): searched at once, from the first wait.
                self._flags_saved, self._flags_retry = len(saved), (0.0, 15.0)
            if now < self._flags_retry[0]:
                return None
            d = self._find_object_flags(saved)
            if not d:
                wait = min(600.0, self._flags_retry[1] * 2)
                self._flags_retry = (now + wait, wait)
                return None
            self.types['Bool64bitKey'] = d
        n, stride = d['count'], d['stride']
        raw = self.p.read(d['entries'], n * stride)
        if not raw or len(raw) < n * stride:
            return None
        rows = np.frombuffer(raw, dtype=np.uint8).reshape(n, stride)
        keys = rows[:, :8].copy().view('<u8').ravel()
        return set(int(k) for k in keys[rows[:, d['value']] != 0])

    def _find_object_flags(self, saved):
        import numpy as np
        if len(saved) < 20:
            return None
        want = np.array(sorted(saved), dtype=np.uint64)
        head = self.p.read(self.mgr, DESCRIPTOR_SPAN)
        if not head:
            return None
        for o in range(0, DESCRIPTOR_SPAN - 16, 8):
            n = struct.unpack_from('<I', head, o)[0]
            entries = struct.unpack_from('<Q', head, o + 8)[0]
            # The game's list has 130,375 keys on 1.4.3 (its data list): a count over 8 times that is not this table.
            if not (1000 <= n < 1 << 20 and 0x10000000 < entries < 1 << 40):
                continue
            for stride in (16, 24, 32):
                raw = self.p.read(entries, n * stride)
                if not raw or len(raw) < n * stride:
                    continue
                rows = np.frombuffer(raw, dtype=np.uint8).reshape(n, stride)
                keys = rows[:, :8].copy().view('<u8').ravel()
                if np.isin(want, keys).sum() < 0.9 * len(want):
                    continue
                # The byte that marks a set flag: non-zero for a few entries, with one value (1 or 2), and those
                # entries mostly the save's. It is not asked to hold most of the save's flags: a blood moon since the
                # save clears many of them in the game (2026-11-17, main recomp: 30 of a save's 106 cleared, 21 of
                # them the blood-moon kind, byte 8 = 88 not 80; none a chest or a sign), which an earlier rule (80% of
                # the save's set) took for a missing table. Opening chests since the save adds keys the save lacks,
                # so the save's must still be half of those set.
                for off in range(8, stride):
                    marked = rows[:, off] != 0
                    count = int(marked.sum())
                    if not 20 <= count <= n // 4 or len(np.unique(rows[marked, off])) != 1:
                        continue
                    hits = int(np.isin(keys[marked], want).sum())
                    # (and still a good part of the save's: 77 of 106 after that blood moon)
                    if hits >= 20 and hits >= 0.5 * count and hits >= 0.4 * len(want):
                        return {'entries': entries, 'stride': stride, 'count': n, 'value': off}
        return None

    def address(self, typ, h):
        """Where the field's value is in the game (its second byte or word follows it), or None if not found. For a
        caller that must read or write it again within a frame, without a lookup each time (the map's close,
        livedata.map_close_plan)."""
        if typ not in self.types:
            self.types[typ] = self._find(typ)
        d = self.types[typ]
        if not d or h not in d['names']:
            return None
        return d['entries'] + d['names'][h] * d['stride'] + d['value']

    def get_unsaved(self, typ, h):
        """The live value of a field the game does not save (its GameDataList entry's SaveFileIndex is -1:
        savefields.UNSAVED), or None. The game keeps no second copy of these: the word after the value holds the
        field's default (PlayerStatus.Stamina read 3000.0 there, then 1000.0, its default, with Link at rest, and
        Energy 48000.0 then 3000.0; 2026-12-18), so get()'s agreement of the two copies, which guards a saved field
        read between the game's two writes, refused every value but the default: that is why the stamina was taken
        for no field at all before (docs/RESEARCH.md "Link's stamina"). Scalars only: a word of 4 bytes or less is
        read whole."""
        a = self.address(typ, h)
        if a is None:
            return None
        d = self.types[typ]
        if _vec(d['fmt']):
            raise ValueError(f'{typ}: get_unsaved reads one scalar word')
        b = self.p.read(a, d['size'])
        return struct.unpack(d['fmt'], b)[0] if b else None

    def get(self, typ, h):
        """The field's live value (a number, or a tuple for a vector), or None if it cannot be read."""
        a = self.address(typ, h)
        if a is None:
            return None
        d = self.types[typ]
        b = self.p.read(a, 2 * d['size'])
        if not b:
            return None
        v, copy = b[:d['size']], b[d['size']:]
        if v != copy:          # caught between the two writes
            return None
        v = struct.unpack(d['fmt'], v)
        return v if _vec(d['fmt']) else v[0]
