"""Checks memprobe.Proc.read with real ReadProcessMemory calls, on this very process: reads of a few bytes go through a
buffer kept for each size in each thread (memprobe.KEEP_UP_TO), so every read returns its own bytes, whatever the
reads that came after it, of the same size or not; two threads reading at once each get their own (ctypes lets
Python's lock go during the call, so a buffer shared by threads would mix them up); a read larger than the kept ones
returns every byte too; and a read of memory that is not there answers None. (The threads' check catches a shared
buffer by chance, when a switch lands inside a read: it did at once in the planted run of 2026-12-18, a buffer for all
threads; the other checks fail every time.)

  test_memread.py           runs every check; exit code 1 if one fails
"""
import ctypes
import os
import random
import threading

from testkit import check, done
import server  # noqa: F401  (puts app/ on the path)
import memprobe  # noqa: E402

SIZES = (1, 8, 12, 48, 4096, 4097, 65536)       # (4096 the largest kept, 4097 and up made for the read)


def main():
    rnd = random.Random(2026_12_18)
    data = bytes(rnd.getrandbits(8) for _ in range(1 << 18))
    block = ctypes.create_string_buffer(data, len(data))
    base = ctypes.addressof(block)
    p = memprobe.Proc(os.getpid())
    try:
        for size in SIZES:
            for off in (0, 3, 1000):
                got = p.read(base + off, size)
                if got != data[off:off + size]:
                    check(f'a read of {size} bytes at +{off}: its bytes', False, (len(got or b''), size))
                    break
            else:
                check(f'reads of {size} bytes: their bytes', True)
        lengths = range(100, 160)       # (more lengths than a thread keeps buffers for: memprobe.KEEP_SIZES)
        check('60 more lengths, past the sizes a thread keeps: their bytes',
              all(p.read(base + n, n) == data[n:2 * n] for n in lengths for _ in range(2)))
        first = p.read(base, 8)
        p.read(base + 8, 8)
        p.read(base + 16, 12)
        check('a read keeps its bytes after the next reads of the same size and others', first == data[:8], first)
        check('memory that is not there: None', p.read(16, 8) is None)

        wrong = []

        def reader(offs, size):
            for k in range(20000):
                off = offs[k % len(offs)]
                if p.read(base + off, size) != data[off:off + size]:
                    wrong.append((off, size))
                    return
        threads = [threading.Thread(target=reader, args=([rnd.randrange(0, 200000) for _ in range(50)], size))
                   for size in (8, 8, 12)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        check('three threads reading at once (two of the same size): each its own bytes', not wrong, wrong[:3])
    finally:
        p.close()
    done()


if __name__ == '__main__':
    main()
