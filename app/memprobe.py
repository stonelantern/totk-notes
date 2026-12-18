"""Read-only probe of a running totk.exe. Guest addresses equal host addresses in the recomp, so the game's own
pointers can be followed as they are; the main module sits at 0x7000000000.

The research commands (info, find, watch, pointers ...) are spike/memprobe_cli.py.
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys
import threading

# Reads of a few bytes (a pointer, a position, a matrix: most of the live readings, 250 a second) go through a buffer
# kept for each size in each thread (Proc.read), not one made for every read: 2.9 us a read of 8 bytes instead of 3.8
# on the running game (40,000 reads, measured 2026-12-18). The bytes are copied out before the read returns, so the
# buffer is free again at once. Larger reads (the memory searches' chunks) make their own, and so does a size past the
# first KEEP_SIZES a thread has read (the live readings use a handful: 4, 8, 12, 32, 48, 160 and the loading screen's
# table of 728 bytes), so a thread that reads many lengths keeps no more than 128 KB.
KEEP_UP_TO, KEEP_SIZES = 4096, 32
_KEPT = threading.local()

MAIN_BASE = 0x7000000000
GUEST_LIMIT = 1 << 39
PROCESS_VM_READ = 0x0010
PROCESS_QUERY_INFORMATION = 0x0400
MEM_COMMIT = 0x1000
PAGE_RW = {0x04, 0x08, 0x40, 0x80}           # READWRITE, WRITECOPY, EXECUTE_READWRITE, EXECUTE_WRITECOPY
PAGE_READABLE = PAGE_RW | {0x02, 0x20}       # + READONLY, EXECUTE_READ

k32 = ctypes.WinDLL('kernel32', use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_uint64), ('AllocationBase', ctypes.c_uint64),
                ('AllocationProtect', wt.DWORD), ('PartitionId', wt.WORD), ('RegionSize', ctypes.c_uint64),
                ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD)]


k32.OpenProcess.restype = wt.HANDLE
k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.POINTER(MBI), ctypes.c_size_t]
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]


class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD),
                ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD),
                ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD),
                ('szExeFile', ctypes.c_wchar * 260)]


k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wt.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
k32.CloseHandle.argtypes = [wt.HANDLE]


def pid_of(name='totk.exe'):
    """The id of a running program by its file name, or None: Windows' own list of processes (a Toolhelp snapshot),
    about 9 ms and no new process. The app asked `tasklist` for this every 2 s while the game was not running: a new process each time,
    130 ms of work (measured 2026-11-09), which is what security software watches most closely."""
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)         # TH32CS_SNAPPROCESS
    if not snap or snap == wt.HANDLE(-1).value:
        return None
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() == name:
                return e.th32ProcessID
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return None


def processes():
    """[(pid, lower-case file name)] of every running program, from one snapshot."""
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    out = []
    if not snap or snap == wt.HANDLE(-1).value:
        return out
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append((e.th32ProcessID, e.szExeFile.lower()))
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def pid_of_any(names):
    """The first of several programs found running (lower-case file names), as (pid, name), from one snapshot; else
    (None, None)."""
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    if not snap or snap == wt.HANDLE(-1).value:
        return None, None
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            if e.szExeFile.lower() in names:
                return e.th32ProcessID, e.szExeFile.lower()
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return None, None


def find_pid(name='totk.exe'):
    import subprocess
    out = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {name}', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True, creationflags=0x08000000).stdout     # CREATE_NO_WINDOW
    for line in out.splitlines():
        cols = [c.strip('"') for c in line.split('","')]
        if cols and cols[0].lower() == name:
            return int(cols[1])
    sys.exit(f'{name} is not running')


def exe_path(pid):
    """Full path of a process's executable, or None."""
    h = k32.OpenProcess(0x1000, False, pid)        # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return None
    try:
        buf = ctypes.create_unicode_buffer(32768)
        n = wt.DWORD(len(buf))
        return buf.value if k32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else None
    finally:
        k32.CloseHandle(h)


class Proc:
    def __init__(self, pid):
        self.h = k32.OpenProcess(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION, False, pid)
        if not self.h:
            # (an error the app can catch: it called sys.exit before, which the server had to catch as SystemExit)
            raise OSError(f'OpenProcess failed: {ctypes.get_last_error()}')

    def close(self):
        """Lets the process go (the handle stayed open after the game exited before, one per run of the game)."""
        if self.h:
            k32.CloseHandle(wt.HANDLE(self.h))
            self.h = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def read(self, addr, size):
        if size <= KEEP_UP_TO:
            bufs = getattr(_KEPT, 'bufs', None)
            if bufs is None:
                bufs = _KEPT.bufs = {}
            kept = bufs.get(size)
            if kept is None:
                kept = (ctypes.create_string_buffer(size), ctypes.c_size_t())
                if len(bufs) < KEEP_SIZES:
                    bufs[size] = kept
            buf, n = kept
        else:
            buf, n = ctypes.create_string_buffer(size), ctypes.c_size_t()
        if not k32.ReadProcessMemory(self.h, addr, buf, size, ctypes.byref(n)):
            return None
        return buf.raw if n.value == size else buf.raw[:n.value]

    def u64(self, addr):
        b = self.read(addr, 8)
        return struct.unpack('<Q', b)[0] if b else None

    def regions(self, lo=0, hi=GUEST_LIMIT, prot=PAGE_RW):
        addr, mbi = lo, MBI()
        while addr < hi and k32.VirtualQueryEx(self.h, addr, ctypes.byref(mbi), ctypes.sizeof(mbi)):
            if mbi.State == MEM_COMMIT and (mbi.Protect & 0xFF) in prot and not mbi.Protect & 0x100:
                yield mbi.BaseAddress, mbi.RegionSize, mbi.Protect
            addr = mbi.BaseAddress + mbi.RegionSize


class GuestProc:
    """A game whose memory is one window of the host's (SkyboundTOTK: 4 GiB committed in one piece at host
    0x100000000000, the game's 32-bit addresses counted from its start, 2026-11-12): reads take the game's own
    addresses, as its pointers hold them, so that everything written for a game that keeps guest = host works on it
    unchanged. Made by gamecode.attach."""

    def __init__(self, proc, start, size):
        self.p, self.h, self.start, self.size = proc, proc.h, start, size

    def close(self):
        self.p.close()
        self.h = None

    def read(self, addr, size):
        if addr < 0 or addr + size > self.size:
            return None
        return self.p.read(self.start + addr, size)

    def u64(self, addr):
        b = self.read(addr, 8)
        return struct.unpack('<Q', b)[0] if b else None

    def regions(self, lo=0, hi=GUEST_LIMIT, prot=PAGE_RW):
        for b, n, pr in self.p.regions(self.start + max(lo, 0), self.start + min(hi, self.size), prot):
            yield b - self.start, n, pr


def main_regions(p):
    """Readable regions of the main module: from MAIN_BASE up to the first gap."""
    out, addr = [], MAIN_BASE
    for base, size, prot in p.regions(MAIN_BASE, MAIN_BASE + (1 << 31), PAGE_READABLE):
        if base != addr:
            break
        out.append((base, size, prot))
        addr = base + size
    return out


# (Used by places.py to find the location manager. It sat among the research commands for a day, 2026-11-23,
# and the place search failed without a word: spike/test_names.py now checks every such name.)
def refs_to(p, targets, span):
    """(address, value) of every 8-aligned u64 in writable memory that points into [t - span, t] for a target t.
    Searches for the values' upper six bytes with bytes.find, a few seconds per distinct 64 KiB prefix."""
    prefixes = set()
    for t in targets:
        prefixes.update(range((t - span) >> 16, (t >> 16) + 1))
    needles = [struct.pack('<Q', pre << 16)[2:] for pre in prefixes]
    tset = sorted(targets)
    import bisect
    out = []
    for base, size, _ in p.regions():
        for off in range(0, size, 1 << 24):
            chunk = p.read(base + off, min(1 << 24, size - off))
            if not chunk:
                continue
            for nd in needles:
                i = chunk.find(nd)
                while i >= 0:
                    if (i - 2) % 8 == 0:
                        v = struct.unpack_from('<Q', chunk, i - 2)[0]
                        k = bisect.bisect_left(tset, v)
                        if k < len(tset) and tset[k] - v <= span:
                            out.append((base + off + i - 2, v))
                    i = chunk.find(nd, i + 1)
    return out
