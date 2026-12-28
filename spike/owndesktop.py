"""Runs a program on a Windows desktop of its own (CreateDesktop, never switched to), for tests with real windows: they are
never seen, and can never take the focus from what the player does. A window that is only made hidden does take it, for
about 20 ms each: WinForms shows and activates it first (7 times in one test, 2026-12-25).

  python owndesktop.py SECONDS OUTPUT_FILE PROGRAM [ARGS...]

What the program prints goes to OUTPUT_FILE. It ends after SECONDS at most, with everything it started (a job object:
WebView2's own processes too), and leaves with the program's exit code (2 when it was stopped). The line printed at the end
says how often the window in front on the player's screen changed meanwhile, and how often to one of the program's.

A program that looks for windows finds those of its own desktop alone, so a test of the app beside the running game
still reads the game (by its process), but does not see the game's window or the player's copy of the app. The app's launcher
holds a name for the whole PC (totknotes.py `Local\\TotKNotes.App`): a test calls `webview_app`, not `main`."""
import ctypes
import ctypes.wintypes as wt
import msvcrt
import os
import subprocess
import sys
import time

user32, kernel32 = ctypes.WinDLL('user32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
GENERIC_ALL, STARTF_USESTDHANDLES, CREATE_SUSPENDED, CREATE_NO_WINDOW = 0x10000000, 0x100, 0x4, 0x08000000
KILL_ON_JOB_CLOSE, EXTENDED_LIMITS, STILL_RUNNING = 0x2000, 9, 0x102


class Startup(ctypes.Structure):            # STARTUPINFOW
    _fields_ = [('cb', wt.DWORD), ('reserved', wt.LPWSTR), ('desktop', wt.LPWSTR), ('title', wt.LPWSTR),
                *[(n, wt.DWORD) for n in ('x', 'y', 'width', 'height', 'columns', 'rows', 'fill', 'flags')],
                ('show', wt.WORD), ('reserved2', wt.WORD), ('reserved3', ctypes.c_void_p),
                ('stdin', wt.HANDLE), ('stdout', wt.HANDLE), ('stderr', wt.HANDLE)]


class Started(ctypes.Structure):            # PROCESS_INFORMATION
    _fields_ = [('process', wt.HANDLE), ('thread', wt.HANDLE), ('pid', wt.DWORD), ('tid', wt.DWORD)]


for f in (user32.CreateDesktopW, user32.GetForegroundWindow, kernel32.CreateJobObjectW, kernel32.OpenProcess):
    f.restype = wt.HANDLE


def ours(hwnd, job):
    """Whether this window belongs to the program or to something it started."""
    pid, inside = wt.DWORD(), wt.BOOL()
    user32.GetWindowThreadProcessId(wt.HWND(hwnd), ctypes.byref(pid))
    process = kernel32.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    kernel32.IsProcessInJob(wt.HANDLE(process), wt.HANDLE(job), ctypes.byref(inside))
    kernel32.CloseHandle(wt.HANDLE(process))
    return bool(inside.value)


def run(seconds, output, args):
    name = f'totknotes-test-{os.getpid()}'
    desktop = user32.CreateDesktopW(name, None, None, 0, GENERIC_ALL, None)
    if not desktop:
        raise ctypes.WinError(ctypes.get_last_error())
    job = kernel32.CreateJobObjectW(None, None)
    limits = (ctypes.c_byte * 144)()                                  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION, its LimitFlags
    ctypes.c_uint32.from_buffer(limits, 16).value = KILL_ON_JOB_CLOSE
    if not kernel32.SetInformationJobObject(wt.HANDLE(job), EXTENDED_LIMITS, limits, len(limits)):
        raise ctypes.WinError(ctypes.get_last_error())
    with open(output, 'w') as out:
        handle = msvcrt.get_osfhandle(out.fileno())
        os.set_handle_inheritable(handle, True)
        si, pi = Startup(cb=ctypes.sizeof(Startup), desktop=name, flags=STARTF_USESTDHANDLES, stdout=handle, stderr=handle), Started()
        line = ctypes.create_unicode_buffer(subprocess.list2cmdline(args))
        if not kernel32.CreateProcessW(None, line, None, None, True, CREATE_SUSPENDED | CREATE_NO_WINDOW, None, None,
                                       ctypes.byref(si), ctypes.byref(pi)):
            raise ctypes.WinError(ctypes.get_last_error())
    kernel32.AssignProcessToJobObject(wt.HANDLE(job), wt.HANDLE(pi.process))      # (before it runs: all it starts is in it)
    kernel32.ResumeThread(wt.HANDLE(pi.thread))
    front, changes, own, start, running = user32.GetForegroundWindow(), 0, 0, time.time(), True
    while running and time.time() - start < seconds:
        running = kernel32.WaitForSingleObject(wt.HANDLE(pi.process), 20) == STILL_RUNNING
        now = user32.GetForegroundWindow()
        if now != front:
            front, changes = now, changes + 1
            own += ours(now, job)
    code = wt.DWORD(2)
    if not running:
        kernel32.GetExitCodeProcess(wt.HANDLE(pi.process), ctypes.byref(code))
    print(f'{"stopped" if running else f"exit code {code.value}"} after {time.time() - start:.0f} s; the window in front on the '
          f"player's screen changed {changes} times, {own} to one of the program's")
    for h in (job, pi.thread, pi.process):                            # (the job's last handle: ends what still runs in it)
        kernel32.CloseHandle(wt.HANDLE(h))
    user32.CloseDesktop(wt.HANDLE(desktop))
    return code.value


if __name__ == '__main__':
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    sys.exit(run(float(sys.argv[1]), sys.argv[2], sys.argv[3:]))
