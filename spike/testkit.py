"""What the offline checks share (spike/test_*.py; spike/run_tests.py runs them all).

- The import paths: app/ (everything the app ships, since 2026-11-23) and spike/ (research and the tests), by module
  name; no module is in both.
- check(name, ok, got) prints one line per check and keeps the failures; done() prints the count and exits 1 if one
  failed.
- scratch(): a folder for one check's files, named totknotes-test-* and always removed after it (tests had left 160 of
  them in %TEMP%, audit T-4).
- patched(obj, name=value, ...): sets module or object attributes for a block and puts the old ones back after it,
  also when the block fails (tests had replaced shipped modules' functions for good, audit T-4).
- save_bytes(fields, flags): a progress.sav made from scratch, laid out as the game writes one (see save_bytes).
- Memory: a made-up process's memory, read as memprobe.Proc reads a game's.
"""
import contextlib
import os
import shutil
import struct
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, '..'))
APP = os.path.join(ROOT, 'app')
PATHS = [APP, HERE]
for _p in reversed(PATHS):
    if _p not in sys.path:
        sys.path.insert(0, _p)
# (into a pipe Python writes in Windows' old code page: a name of other letters, printed by a check, ended the whole test)
sys.stdout.reconfigure(errors='backslashreplace')

FAILED = []


def check(name, ok, got=None):
    print(('ok    ' if ok else 'FAIL  ') + name + ('' if ok else f': {got!r}'))
    if not ok:
        FAILED.append(name)
    return ok


def done():
    print(f'\n{len(FAILED)} check(s) failed' if FAILED else '\nno problems')
    sys.exit(1 if FAILED else 0)


@contextlib.contextmanager
def scratch():
    """A new empty folder, removed with everything in it when the block ends."""
    tmp = tempfile.mkdtemp(prefix='totknotes-test-')
    try:
        yield tmp
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


_MISSING = object()


@contextlib.contextmanager
def patched(obj, **attrs):
    """obj's attributes set to attrs for the block, then put back as they were: an attribute obj did not hold itself
    (a method of its class, a class's inherited one) is removed again, so the class's shows through as before, and a
    class's own classmethod or staticmethod goes back as that, not as the bound function getattr gives."""
    # A name obj does not have is refused: setting it would change nothing the code reads (a module's function moved to
    # another module, the test patching the old place), and the check would pass while testing nothing.
    missing = [k for k in attrs if not hasattr(obj, k)]
    if missing:
        raise AttributeError(f'{getattr(obj, "__name__", obj)!r} has no {missing}: patching it would change nothing')
    own = vars(obj)
    # (a property of the class cannot be removed from the object: its value is put back through it instead)
    old = {k: own[k] if k in own else getattr(obj, k) if isinstance(getattr(type(obj), k, None), property) else _MISSING
           for k in attrs}
    try:
        for k, v in attrs.items():
            setattr(obj, k, v)
        yield obj
    finally:
        for k, v in old.items():
            if v is _MISSING:
                with contextlib.suppress(AttributeError):
                    delattr(obj, k)
            else:
                setattr(obj, k, v)


# ---- a made-up save

# The types of a progress.sav's table in the order the game writes their groups (each group opened by (0, its index)),
# and its magic: read off a real slot (2026-11-23), and kept here apart from save.py's own.
SAVE_TYPES = ['Bool', 'BoolArray', 'Int', 'IntArray', 'Float', 'FloatArray', 'Enum', 'EnumArray',
              'Vector2', 'Vector2Array', 'Vector3', 'Vector3Array', 'String16', 'String16Array',
              'String32', 'String32Array', 'String64', 'String64Array', 'Binary', 'BinaryArray',
              'UInt', 'UIntArray', 'Int64', 'Int64Array', 'UInt64', 'UInt64Array',
              'WString16', 'WString16Array', 'WString32', 'WString32Array', 'WString64', 'WString64Array',
              'Bool64bitKey']
SAVE_MAGIC = 0x01020304

def save_bytes(fields, flags=()):
    """A progress.sav as the game writes one (checked on a real slot, 2026-11-23): a 0x20-byte header (magic
    0x01020304, a version, the data section's offset), then a table of (hash, value) pairs, 8 bytes each, grouped by
    type in save.TYPES' order, each group opened by (0, the type's index) and every type's group there even when empty;
    then the data section, the types in the same order, which the table's values point into for the types that do not
    fit in the slot (vectors, 64-bit numbers, strings, arrays: an array is its length then its elements, a BoolArray's
    elements one bit each); the per-object flags (Bool64bitKey, one field) last, their 64-bit keys to the end of the
    file. fields: {type: {hash: value}}, the values as save.Save.get gives them; flags: the 64-bit keys.
    The type order and the magic are written here as the game has them, not taken from save.py: a reader whose
    constants went wrong would otherwise read its own made-up saves right and every real one wrong."""
    inline = {'Bool': lambda v: int(bool(v)), 'Int': lambda v: v & 0xFFFFFFFF, 'UInt': int, 'Enum': int,
              'Float': lambda v: struct.unpack('<I', struct.pack('<f', v))[0]}
    elem = {'Int': 'i', 'UInt': 'I', 'Float': 'f', 'Enum': 'I', 'Int64': 'q', 'UInt64': 'Q'}
    table = []
    data = bytearray()
    later = []          # (table index, the bytes the slot points to)
    for ti, typ in enumerate(SAVE_TYPES):
        table.append((0, ti))
        if typ == 'Bool64bitKey':
            table.append((0x12345678, 0))
            later.append((len(table) - 1, b''.join(struct.pack('<Q', k) for k in flags) + b'\0' * 8))
            continue
        for h, v in (fields.get(typ) or {}).items():
            if typ in inline:
                table.append((h, inline[typ](v)))
                continue
            if typ in ('Int64', 'UInt64'):
                raw = struct.pack('<q' if typ == 'Int64' else '<Q', v)
            elif typ in ('Vector2', 'Vector3'):
                raw = struct.pack(f'<{typ[-1]}f', *v)
            elif typ.startswith('String') and not typ.endswith('Array'):
                size = int(typ[6:])
                raw = v.encode()[:size - 1].ljust(size, b'\0')
            elif typ == 'BoolArray':
                bits = bytearray((len(v) + 7) // 8)
                for i, b in enumerate(v):
                    bits[i // 8] |= bool(b) << (i % 8)
                raw = struct.pack('<I', len(v)) + bytes(bits)
            elif typ.endswith('Array') and typ[:-5] in elem:
                raw = struct.pack(f'<I{len(v)}{elem[typ[:-5]]}', len(v), *v)
            elif typ in ('Vector2Array', 'Vector3Array'):
                n = int(typ[6])
                raw = struct.pack('<I', len(v)) + b''.join(struct.pack(f'<{n}f', *e) for e in v)
            else:
                raise ValueError(f'save_bytes cannot write a {typ}')
            table.append((h, 0))
            later.append((len(table) - 1, raw))
    data_off = 0x20 + 8 * len(table)
    for i, raw in later:
        table[i] = (table[i][0], data_off + len(data))
        data += raw
        data += b'\0' * (-len(data) % 4)
    head = struct.pack('<III', SAVE_MAGIC,0x49E946, data_off).ljust(0x20, b'\0')
    return head + b''.join(struct.pack('<II', h, v) for h, v in table) + bytes(data)


# ---- a made-up process

class Memory:
    """Memory as regions {base: bytearray}; read, u64 and regions as memprobe.Proc has them, put to fill it."""

    def __init__(self, regions):
        self.mem = {base: bytearray(size) for base, size in regions.items()}

    def _at(self, addr, size):
        for base, buf in self.mem.items():
            if base <= addr and addr + size <= base + len(buf):
                return buf, addr - base
        return None, 0

    def read(self, addr, size):
        buf, o = self._at(addr, size)
        # (a read that runs off the end of a region fails as a whole, as ReadProcessMemory does)
        return None if buf is None else bytes(buf[o:o + size])

    def u64(self, addr):
        b = self.read(addr, 8)
        return struct.unpack('<Q', b)[0] if b else None

    def regions(self, lo=0, hi=1 << 47, prot=None):
        for base, buf in self.mem.items():
            if lo <= base < hi:
                yield base, len(buf), 4

    def put(self, addr, data):
        buf, o = self._at(addr, len(data))
        if buf is None:
            raise ValueError(f'nothing at {addr:#x} for {len(data)} bytes')
        buf[o:o + len(data)] = data

    def close(self):
        pass


def must_have(obj, *names):
    """Stops a check that would set names obj does not have (as patched does), for checks that set them directly."""
    missing = [k for k in names if not hasattr(obj, k)]
    if missing:
        raise AttributeError(f'{getattr(obj, "__name__", obj)!r} has no {missing}: setting it would change nothing')
