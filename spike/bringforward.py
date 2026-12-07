"""A supervised test of bringing the game's window to the front the way the app would when Travel is pressed
(the player asked for it, 2026-12-07), without touching the app: a small window with one button. Pressing the button
makes this process the foreground one -- the right Windows gives a program the player has just clicked, and the only
one under which SetForegroundWindow is allowed to move the front -- and the button then hands the front to the game's
own window with SetForegroundWindow alone: no AttachThreadInput, no synthesized keys (an Alt press is the usual trick
for getting round the foreground lock, and a lost release would leave the game seeing Alt held).

The first try of this (2026-12-01) called SetForegroundWindow from a script in the background, where Windows does
not allow it, and the game was afterwards found drawing but taking no input; a runaway key-press loop of another
script had run just before, so which of the two caused it was never separated (docs/RESEARCH.md "Withdrawn: the app
must not bring the game forward"). The player checks the game with their own keys after each press.

It logs, for each press: whether the game drew before, what SetForegroundWindow returned, which window is in front
after, and when the game started drawing (fasttravel.Game.drawing). Reads the game only; writes nothing into it.

  bringforward.py          opens the window (it does not take the focus when it opens)
"""
import ctypes
import os
import sys
import time
import tkinter as tk
from ctypes import wintypes as wt

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))

import fasttravel as ft      # noqa: E402

u32 = ctypes.windll.user32


def game_window(pid):
    """The game's own top-level window: the first visible one of that process with no owner or parent."""
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        owner = wt.DWORD()
        u32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and u32.IsWindowVisible(hwnd) and not u32.GetParent(hwnd) \
                and not u32.GetWindow(hwnd, 4):          # GW_OWNER
            found.append(hwnd)
        return not found
    u32.EnumWindows(each, 0)
    return found[0] if found else None


def front_pid():
    owner = wt.DWORD()
    u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), ctypes.byref(owner))
    return owner.value


def press(log):
    g = ft._open()
    try:
        hwnd = game_window(g.pid)
        before = g.drawing()
        mine = front_pid() == os.getpid()
        t0 = time.perf_counter()
        ok = u32.SetForegroundWindow(hwnd) if hwnd else 0
        drew_at = None
        while time.perf_counter() - t0 < 3.0:
            if g.drawing(within=0.04):
                drew_at = (time.perf_counter() - t0) * 1e3
                break
        line = ('game window %s; drawing before: %s; this window in front at the press: %s; SetForegroundWindow: %s; '
                'in front after: %s; drawing %s' % (
                    hex(hwnd) if hwnd else None, before, mine, ok,
                    'the game' if front_pid() == g.pid else 'pid %d' % front_pid(),
                    'from %.0f ms' % drew_at if drew_at is not None else 'not within 3 s'))
    except Exception as e:                   # noqa: BLE001
        line = 'failed: %s: %s' % (type(e).__name__, e)
    finally:
        g.close()
    print(time.strftime('%H:%M:%S'), line, flush=True)
    log.insert('end', time.strftime('%H:%M:%S ') + line + '\n')
    log.see('end')


def main():
    root = tk.Tk()
    root.withdraw()                          # built hidden, then shown without taking the focus from the player
    root.title('Bring the game forward (test)')
    root.geometry('560x220+60+60')
    tk.Button(root, text='Bring the game forward', command=lambda: press(log), height=2).pack(fill='x', padx=8, pady=8)
    log = tk.Text(root, height=8, wrap='word')
    log.pack(fill='both', expand=True, padx=8, pady=(0, 8))
    root.update_idletasks()
    frame = u32.GetParent(root.winfo_id()) or root.winfo_id()
    u32.ShowWindow(frame, 4)                 # SW_SHOWNOACTIVATE
    root.mainloop()


if __name__ == '__main__':
    main()
