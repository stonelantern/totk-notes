// The arm, the watch and the disarm of the app's fast travel (app/fasttravel.py _armed), in one call with no Python
// in it; and the look at whether the game is drawing (watch_change), for the same reason. Build (from the project folder; the app loads app/armwatch.dll):
//   clang -O2 -shared -o app/armwatch.dll tools/armwatch/armwatch.c
// (the recomp's own clang does: <recomp folder>\llvm\bin\clang.exe)
//
// Why it exists (docs/RESEARCH.md "The disarm outside Python", 2026-12-07): the game calls the armed target once a
// frame, and the disarm has to land within one frame of the call or the game is asked to travel twice. In Python the
// disarm waits for Python's lock, and a thread of the app's own that runs a long C call holding it (the place and pin
// searches after the app attaches to the game, a page loading) kept it waiting 47 and 68 ms: 2 calls of 600 came twice.
// ctypes lets the lock go for the length of a call into a DLL, so here nothing of Python's can hold the disarm up.
//
// The contract (fasttravel.ArmWatch mirrors the structure):
//   writes `armed` at target_at (the arm), then reads watch_size bytes at watch_at until they equal watch_value
//   (fire_when_equal) or differ from it (not), or deadline_ms has passed; once the call is seen, writes hit_value at
//   hit_at if `hit` (the research canary points its argument at a second word there) and waits hold_ms (its
//   control); then writes `harmless` at target_at (the disarm), always, whatever happened before it.
// Returns 1 fired, 0 not within the deadline, or a negative error: -5 watch_size is not 4 or 8 (nothing is written),
// -1 the arm was not written (nothing is armed),
// -2 a read failed (disarmed all the same), -3 the hit's write failed (disarmed all the same), -4 the disarm failed
// (the game may still be armed: the caller must unwind and say so). t_fire_ms and t_disarm_ms are counted from the
// moment before the arm.
#include <windows.h>
#include <stdint.h>

typedef struct {
    uint64_t target_at, armed, harmless;
    uint64_t watch_at, watch_value;
    uint32_t watch_size, fire_when_equal;
    uint64_t hit_at, hit_value;
    uint32_t hit, _pad;
    double deadline_ms, hold_ms;
    double t_fire_ms, t_disarm_ms;
} ArmWatch;

static double since(LARGE_INTEGER t0, LARGE_INTEGER f) {
    LARGE_INTEGER t;
    QueryPerformanceCounter(&t);
    return (double)(t.QuadPart - t0.QuadPart) * 1000.0 / (double)f.QuadPart;
}

static int put(HANDLE h, uint64_t at, uint64_t value) {
    SIZE_T n = 0;
    return WriteProcessMemory(h, (LPVOID)(uintptr_t)at, &value, 8, &n) && n == 8;
}

// Whether the 4-byte word at `at` changes within `within_ms`: reads it without a pause until it does. The game's
// per-frame counter moves only during a short part of each frame, so the look has to be continuous for two frames
// (fasttravel.Game.drawing); in Python, other threads holding its lock in the server's first seconds spaced the reads
// out until they all fell between those parts (2026-12-07). Returns 1 changed, 0 not, -2 a read failed.
__declspec(dllexport) int watch_change(HANDLE reader, uint64_t at, double within_ms) {
    LARGE_INTEGER f, t0;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&t0);
    uint32_t first = 0, v = 0;
    SIZE_T n = 0;
    if (!ReadProcessMemory(reader, (LPCVOID)(uintptr_t)at, &first, 4, &n) || n != 4) return -2;
    do {
        if (!ReadProcessMemory(reader, (LPCVOID)(uintptr_t)at, &v, 4, &n) || n != 4) return -2;
        if (v != first) return 1;
    } while (since(t0, f) < within_ms);
    return 0;
}

__declspec(dllexport) int arm_watch(HANDLE reader, HANDLE writer, ArmWatch *a) {
    LARGE_INTEGER f, t0;
    QueryPerformanceFrequency(&f);
    QueryPerformanceCounter(&t0);
    a->t_fire_ms = a->t_disarm_ms = -1.0;
    if (a->watch_size != 4 && a->watch_size != 8) return -5;
    if (!put(writer, a->target_at, a->armed)) return -1;
    int result = 0;
    uint64_t mask = a->watch_size == 8 ? ~0ULL : 0xFFFFFFFFULL;
    for (;;) {
        uint64_t v = 0;
        SIZE_T n = 0;
        if (!ReadProcessMemory(reader, (LPCVOID)(uintptr_t)a->watch_at, &v, a->watch_size, &n) || n != a->watch_size) {
            result = -2;
            break;
        }
        int equal = (v & mask) == (a->watch_value & mask);
        if (equal == (a->fire_when_equal != 0)) {
            a->t_fire_ms = since(t0, f);
            result = 1;
            if (a->hit && !put(writer, a->hit_at, a->hit_value)) result = -3;
            if (a->hold_ms > 0) {
                double until = since(t0, f) + a->hold_ms;
                while (since(t0, f) < until) Sleep(1);
            }
            break;
        }
        if (since(t0, f) >= a->deadline_ms) break;
    }
    if (!put(writer, a->target_at, a->harmless)) return -4;
    a->t_disarm_ms = since(t0, f);
    return result;
}
