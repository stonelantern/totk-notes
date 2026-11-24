"""The place Link is in, read from the running game's own location manager (docs/RESEARCH.md "The current place").

The game's LocationMgr (a component with the name 'LocationMgr') keeps a list of the places Link is inside now: the
game's LocationArea shapes (towns, caves, wells, shrine doors, towers, sky islands, lightroots' check points), up to
three at once, empty on open ground. The game's own query for its current location (SeqQueryGetCurrentLocation, the
getter at 0x1fb7758 in 1.4.3) answers with the first entry of that list, or with its default string when there is none.
It also keeps a base location (`MapArea_*` or `MapRegion_*`), set by the game when a load puts Link somewhere; it does
not follow him on foot, so it is only reported, never shown as where he is.

Measured on game 1.4.3 (the main recomp, 2026-11-14: Link in towns, caves, shrines, the sky and the Depths, and fast
travelling to ten places, the list logged five times a second). The layout of the object, from its start:
    +0x18  list head: next, prev (8 bytes each), count (u32 at +0x28)
    +0x38  the pool of entries: a pointer to +0x44
    +0x44  32 entries of 0x68 bytes: a string (a pointer to its own characters at +0xC, a capacity of 0x40 at +0x8),
           a flag byte at +0x54 and the list node (next, prev) at +0x58
    +0xD48 the base location: a string (a pointer to its characters, a capacity of 0x40 at +0xD50)
    +0x2929 the flag the getter tests: when it is set, entries whose own flag byte is 0 are skipped
The object is found in any build from the game's own code and data, and checked by its own structure:
- the string 'LocationMgr' in the program's read-only data, and the function that loads it (ADRP + ADD + RET: the class's
  name method), which is one of the slots of the class's vtable;
- the object's first word is the address of that vtable, a few slots before the name's slot (9 in 1.4.3): memory is
  searched for words up to SLOT_SPAN below the slot, and a hit is taken only if what it points to has the structure above
  (a list that is closed, entries at the pool's places, each name inside its own entry). Every place the method's
  address is found in the program's data is tried (a relocation table or a second vtable may hold it too). A game
  whose class differs does not pass, and says so in the report.
"""
import struct
import threading
import time


NAME = b'\0LocationMgr\0'
RET = 0xD65F03C0
SLOT_SPAN = 0x80              # memory is searched for words from this far below the slot up to it
BLOCK = 0x2930                # what is read at each poll: the object up to and with the getter's flag
HEAD, COUNT, POOL, ENTRIES, STRIDE, NODE, FLAG = 0x18, 0x28, 0x38, 0x44, 0x68, 0x58, 0x54
CAP_AT, CHARS_AT, CAPACITY, SLOTS = 0x8, 0xC, 0x40, 32
BASE_AT, BASE_CAP, GETTER_FLAG = 0xD48, 0xD50, 0x2929
RETRY = 10.0                  # seconds between searches while the object is not found (longer after each miss)
BAD_READS = 3                 # reads in a row that must fail the structure before the object is looked for again
MAX_SLOTS = 8                 # places in the program's data tried as the vtable's slot


def cstr(raw, at):
    """The text at `at` in `raw` up to its NUL (at most CAPACITY bytes), or None if it is not text."""
    if not 0 <= at < len(raw):
        return None
    end = raw.find(b'\0', at, at + CAPACITY)
    if end < 0:
        return None
    try:
        return raw[at:end].decode('ascii')
    except UnicodeDecodeError:
        return None


def parse(raw, root):
    """The reading from the bytes of the object read at `root` (BLOCK bytes), or None if they are not the object:
    {'places': [{'key', 'on'} ...] in the list's order, 'here': the first the game's getter would take (its key) or
    None, 'base': the base location or None}."""
    if raw is None or len(raw) < BLOCK:
        return None
    u64 = lambda o: struct.unpack_from('<Q', raw, o)[0]
    head = root + HEAD
    count = struct.unpack_from('<I', raw, COUNT)[0]
    if count > SLOTS or u64(POOL) != root + ENTRIES:
        return None
    flag = raw[GETTER_FLAG]
    places, node = [], u64(HEAD)
    for _ in range(count):
        rel = node - (root + ENTRIES + NODE)
        if rel < 0 or rel % STRIDE or rel // STRIDE >= SLOTS:
            return None
        entry = ENTRIES + rel                       # (the entry's offset in the object)
        if u64(entry) != root + entry + CHARS_AT or struct.unpack_from('<I', raw, entry + CAP_AT)[0] != CAPACITY:
            return None
        key = cstr(raw, entry + CHARS_AT)
        if key is None:
            return None
        places.append({'key': key, 'on': bool(raw[entry + FLAG])})
        node = u64(entry + NODE)                    # (the node's next)
    if node != head:
        return None                                 # the list is not closed after `count` entries
    # The base location: a string whose characters are inside the object (empty during a load).
    base = None
    ptr = u64(BASE_AT)
    if ptr and struct.unpack_from('<I', raw, BASE_CAP)[0] == CAPACITY and 0 <= ptr - root < BLOCK:
        base = cstr(raw, ptr - root)
    here = next((p['key'] for p in places if not flag or p['on']), None)
    return {'places': places, 'here': here, 'base': base or None}


def names_of(folder):
    """{key: the game's text} for every place name (LocationMsg/Location), from the game's own files in `folder`;
    raises OSError / KeyError / ValueError."""
    import totkfmt as t
    mals = t.sarc_files(t.RomFS.shared(folder).read('Mals/USen.Product.142.sarc.zs'))
    return dict(t.msbt(mals['LocationMsg/Location.msbt']))


class Places:
    """The current places of one run of the game. poll() at every reading; see the module's docstring."""

    def __init__(self, proc, base, folder):
        self.proc, self.base, self.folder = proc, base, folder
        self.status = 'preparing'       # 'preparing', 'looking' (the object is not found yet), 'ready', 'unsupported'
        self.why = ''
        self.slots = []                 # the offsets of the program's words that hold the name method's address
        self.root = None                # where the object is
        self.names = {}                 # key -> the game's text
        self.names_why = ''             # why there are none, if they could not be read
        self.bad = 0                    # reads in a row that failed the structure
        self.tried = 0.0
        self.searching = False
        self.misses = 0                 # searches in a row that found nothing
        self.error = ''                 # what stopped the last search, if it failed (for the report)
        self.seen = None               # when a reading last gave a place (the structure held, and it was in use)
        self.last = None
        threading.Thread(target=self._prepare, daemon=True).start()

    # ---- finding it

    def _prepare(self):
        import gamecode
        import memprobe as mp
        try:
            if isinstance(self.proc, mp.GuestProc):
                return self._give_up("this port keeps the game's memory with 32-bit addresses: not read")
            ins = gamecode.text_of(self.proc, self.base)
            if ins is None or not len(ins):
                return self._give_up("the game's code could not be read")
            string = self._string_at()
            if string is None:
                return self._give_up("the name 'LocationMgr' was not found in the game's data")
            self.slots = self._slots(ins, string)
            if not self.slots:
                return self._give_up("the class's name method was not found in the game's code and data")
            del ins
            if self.folder:
                try:
                    self.names = names_of(self.folder)
                except Exception as e:      # (the names are only the text: the places are still read)
                    self.names_why = f"the place names could not be read ({e.__class__.__name__}: {e})"
        except Exception as e:      # (whatever it was: this thread must end with a reason, not silently)
            return self._give_up(f"the game's code or data could not be read ({e.__class__.__name__}: {e})")
        self.status, self.why = 'looking', 'the location manager has not been found yet'

    def _give_up(self, why):
        self.status, self.why = 'unsupported', why

    def _module(self):
        """The program's memory as chunks (offset, bytes), from the start to the end of its bss (MOD0's)."""
        import gamecode
        m = gamecode.mod0(self.proc, self.base)
        extent = m[3] if m else 0
        if not 0 < extent < 1 << 30:        # (no header, or a garbage one: nothing read)
            return
        for off in range(0, extent, 1 << 24):
            n = min(1 << 24, extent - off)
            chunk = self.proc.read(self.base + off, n)
            if chunk:
                yield off, chunk
                continue
            # (one page that cannot be read fails the whole read: the piece is read again a MB at a time, so one
            # page does not lose 16 MB of the program)
            for sub in range(off, off + n, 1 << 20):
                part = self.proc.read(self.base + sub, min(1 << 20, off + n - sub))
                if part:
                    yield sub, part

    def _string_at(self):
        """The program offset of 'LocationMgr' (a whole C string), or None."""
        for off, chunk in self._module():
            i = chunk.find(NAME)
            if i >= 0:
                return off + i + 1
        return None

    def _slots(self, ins, string):
        """The offsets of the program's words that hold the name method's address (as the program's offset or as an
        address in the game): the vtable's slot, and perhaps others. The method loads the string and returns (ADRP x0,
        ADD x0, RET). Empty if the method is not found exactly once."""
        import gamecode
        methods = [i * 4 for i, k in gamecode.sites(ins, string)
                   if k == i + 1 and int(ins[i]) & 31 == 0 and int(ins[k]) & 31 == 0
                   and i + 2 < len(ins) and int(ins[i + 2]) == RET]
        if len(methods) != 1:
            return []
        needles = {struct.pack('<Q', methods[0]), struct.pack('<Q', self.base + methods[0])}
        out = []
        for off, chunk in self._module():
            for nd in needles:
                i = chunk.find(nd)
                while i >= 0 and len(out) < MAX_SLOTS:
                    if (off + i) % 8 == 0 and off + i not in out:
                        out.append(off + i)
                    i = chunk.find(nd, i + 1)
        return sorted(out)          # (the needles are a set: the order must not depend on it)

    def _search(self):
        """Looks through the game's memory for the object (the words just below the name's slot, in writable memory,
        3 to 4 seconds), takes the first that has the structure."""
        import memprobe as mp
        targets = [self.base + slot for slot in self.slots]
        for root, _ in mp.refs_to(self.proc, targets, SLOT_SPAN):      # (the word is the object's first)
            if parse(self.proc.read(root, BLOCK), root) is not None:
                return root
        return None

    # ---- reading it

    def poll(self):
        """The reading ({'places', 'here', 'name', 'base', 'baseName'}), or None where it cannot be read now."""
        if self.status in ('preparing', 'unsupported'):
            return None
        now = time.time()
        root = self.root
        raw = self.proc.read(root, BLOCK) if root else None
        got = parse(raw, root) if raw else None
        if got is None:
            # (a read that lands while the game changes the list can fail the structure once: the object is let go only
            # after BAD_READS in a row, and the last reading stands until then)
            if root and self.bad + 1 < BAD_READS:
                self.bad += 1
                return self.last
            self.bad = 0
            if self.root == root:                   # (not one a search has just found)
                self.root = None
            self.status, self.why = 'looking', 'the location manager has not been found yet'
            # (a search reads all of the game's writable memory: it is asked for again less and less often while it
            # finds nothing, up to every minute, as at a title screen where the manager may not exist yet)
            if not self.searching and now - self.tried > RETRY * (1 + min(self.misses, 5)):
                self.tried, self.searching = now, True
                threading.Thread(target=self._find, daemon=True).start()
            return None
        self.bad = 0
        self.status, self.why = 'ready', ''
        if got['places']:
            self.seen = self.seen or now
        text = self.names.get
        out = dict(got, name=text(got['here']) if got['here'] else None,
                   baseName=text(got['base']) if got['base'] else None)
        out['places'] = [dict(p, name=text(p['key'])) for p in got['places']]
        self.last = out
        return out

    def _find(self):
        try:
            self.root, self.error = self._search(), ''
        except Exception as e:     # (a read that failed halfway: tried again after RETRY; kept for the report, since
            self.root = None       # a search that fails every time would otherwise only ever say it is looking)
            self.error = f'{e.__class__.__name__}: {e}'
        finally:
            self.misses = 0 if self.root else self.misses + 1
            self.searching = False

    def report(self):
        lines = [f"places (the game's own list of the places Link is in): {self.status}" + (f' ({self.why})' if self.why else '')
                 + (f'; the last search failed: {self.error}' if self.error else '')]
        if self.status == 'ready':
            lines.append(f"  location manager at {self.root:#x}; names known: {len(self.names)}"
                         + (f" ({self.names_why})" if self.names_why else '') + "; "
                         f"a place seen in the list: {'yes' if self.seen else 'not yet'}")
        return lines
