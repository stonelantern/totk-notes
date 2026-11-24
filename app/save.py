"""Reader for TotK's progress.sav: a header, a hash table grouped by field type, then a data section that the
non-inline values point into. The field definitions (type, array sizes, enum values) come from GameDataList."""
import struct

TYPES = ['Bool', 'BoolArray', 'Int', 'IntArray', 'Float', 'FloatArray', 'Enum', 'EnumArray',
         'Vector2', 'Vector2Array', 'Vector3', 'Vector3Array', 'String16', 'String16Array',
         'String32', 'String32Array', 'String64', 'String64Array', 'Binary', 'BinaryArray',
         'UInt', 'UIntArray', 'Int64', 'Int64Array', 'UInt64', 'UInt64Array',
         'WString16', 'WString16Array', 'WString32', 'WString32Array', 'WString64', 'WString64Array',
         'Bool64bitKey']
MAGIC = 0x01020304


class Save:
    def __init__(self, data):
        self.d = data
        magic, self.version, self.data_off = struct.unpack_from('<III', data, 0)
        assert magic == MAGIC, hex(magic)
        # (type name) -> {hash: raw 32-bit slot}
        self.raw = {t: {} for t in TYPES}
        cur = None
        for i in range((self.data_off - 0x20) // 8):
            h, v = struct.unpack_from('<II', data, 0x20 + 8 * i)
            if h == 0:
                cur = TYPES[v]
                continue
            self.raw[cur][h] = v

    @classmethod
    def load(cls, path):
        with open(path, 'rb') as f:
            return cls(f.read())

    def u32(self, off):
        return struct.unpack_from('<I', self.d, off)[0]

    def get(self, type_name, h):
        """Decoded value of field h, or None if the save does not hold it."""
        if h not in self.raw[type_name]:
            return None
        v = self.raw[type_name][h]
        if type_name in ('Bool',):
            return bool(v)
        if type_name == 'Int':
            return struct.unpack('<i', struct.pack('<I', v))[0]
        if type_name == 'Float':
            return struct.unpack('<f', struct.pack('<I', v))[0]
        if type_name in ('UInt', 'Enum'):
            return v
        # Everything else lives in the data section.
        d = self.d
        if type_name in ('Int64', 'UInt64'):
            return struct.unpack_from('<q' if type_name == 'Int64' else '<Q', d, v)[0]
        if type_name == 'Vector2':
            return struct.unpack_from('<2f', d, v)
        if type_name == 'Vector3':
            return struct.unpack_from('<3f', d, v)
        if type_name.endswith('Array'):
            n = self.u32(v)
            base = v + 4
            el = type_name[:-5]
            if el == 'Bool':
                bits = d[base:base + (n + 7) // 8]
                return [bool(bits[i // 8] >> (i % 8) & 1) for i in range(n)]
            fmt = {'Int': 'i', 'UInt': 'I', 'Float': 'f', 'Enum': 'I', 'Int64': 'q', 'UInt64': 'Q'}.get(el)
            if fmt:
                return list(struct.unpack_from(f'<{n}{fmt}', d, base))
            if el == 'Vector2':
                return [struct.unpack_from('<2f', d, base + 8 * i) for i in range(n)]
            if el == 'Vector3':
                return [struct.unpack_from('<3f', d, base + 12 * i) for i in range(n)]
            return ('array', n, v)
        if type_name.startswith('String'):
            size = int(type_name[6:])
            s = d[v:v + size]
            return s[:s.find(b'\0')].decode('utf-8', 'replace') if b'\0' in s else s.decode('utf-8', 'replace')
        if type_name == 'Bool64bitKey':
            return v
        return ('raw', v)
