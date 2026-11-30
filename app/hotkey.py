"""The Compact window's hotkey (PLANNED.md "A hotkey to show and hide the Compact window"): a key the player chooses
(the gear's TotK Notes card, kept in config.json "compact_hotkey"), registered for the whole system with Windows'
RegisterHotKey, so it works while the game has the keyboard, fullscreen included. Windows then gives the key to the
app alone: the game does not see it.

RegisterHotKey belongs to the thread that calls it, and its WM_HOTKEY messages come to that thread's queue, so one
thread of its own registers, unregisters and waits for them (`Hotkey`); a change of key is handed to it as a message.
A key taken by another program (or by Windows) cannot be registered: `set` says so and the old one is let go.

A key is written as the page writes it: modifiers, then the key, joined by '+', as "Ctrl+Shift+M" (KEYS, MODS).
"""
import ctypes
import ctypes.wintypes as wt
import threading

MODS = {'Ctrl': 0x0002, 'Alt': 0x0001, 'Shift': 0x0004, 'Win': 0x0008}
MOD_NOREPEAT = 0x4000            # (held down, the key toggles once, not on every repeat)
WM_HOTKEY, WM_APP, WM_QUIT = 0x0312, 0x8000, 0x0012
HOTKEY_ID = 1

# The keys a hotkey can end with, by the names the page writes (web/main.js HOTKEY_CODES), and their virtual-key codes.
KEYS = {**{chr(c): c for c in range(ord('A'), ord('Z') + 1)},
        **{str(d): 0x30 + d for d in range(10)},
        **{f'F{n}': 0x6F + n for n in range(1, 25)},
        **{f'Num{d}': 0x60 + d for d in range(10)},
        'Space': 0x20, 'PageUp': 0x21, 'PageDown': 0x22, 'End': 0x23, 'Home': 0x24, 'Insert': 0x2D, 'Delete': 0x2E,
        'Pause': 0x13, 'ScrollLock': 0x91, 'Num*': 0x6A, 'Num+': 0x6B, 'Num-': 0x6D, 'Num.': 0x6E, 'Num/': 0x6F,
        ';': 0xBA, '=': 0xBB, ',': 0xBC, '-': 0xBD, '.': 0xBE, '/': 0xBF, '`': 0xC0, '[': 0xDB, '\\': 0xDC, ']': 0xDD,
        "'": 0xDE}
# Keys that make a hotkey alone, with no modifier: the ones no game control takes. Any other key needs at least one
# modifier, or the game could never be played with it (Windows gives a hotkey's key to the app alone).
BARE = {'Pause', 'ScrollLock', *(f'F{n}' for n in range(13, 25))}


def parse(text):
    """(modifier bits, virtual-key code) of "Ctrl+Shift+M"; ValueError, saying why, for anything else."""
    # The modifiers first, the rest the key (which may hold a '+' of its own: "Ctrl+Num+").
    parts, mods = str(text).split('+'), []
    while len(parts) > 1 and parts[0] in MODS:
        mods.append(parts.pop(0))
    key = '+'.join(parts)
    if key not in KEYS:
        raise ValueError(f'not a key the app can use: {key!r}')
    if len(set(mods)) != len(mods):
        raise ValueError(f'a modifier twice: {"+".join(mods)!r}')
    if not mods and key not in BARE:
        raise ValueError('a key alone would be taken from the game: hold Ctrl, Alt, Shift or Win with it')
    bits = 0
    for m in mods:
        bits |= MODS[m]
    return bits, KEYS[key]


class Hotkey:
    """One hotkey at a time, calling on_press (in a thread of its own, so a slow call does not hold the next press)."""

    def __init__(self, on_press):
        self.on_press = on_press
        self.keys = ''                       # the key registered now ('' none)
        self._u = ctypes.WinDLL('user32', use_last_error=True)
        self._k = ctypes.WinDLL('kernel32', use_last_error=True)
        self._u.GetMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT]
        self._u.PeekMessageW.argtypes = [ctypes.POINTER(wt.MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
        self._u.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
        self._u.RegisterHotKey.argtypes = [wt.HWND, ctypes.c_int, wt.UINT, wt.UINT]
        self._u.UnregisterHotKey.argtypes = [wt.HWND, ctypes.c_int]
        self._tid = None
        self._ready = threading.Event()
        self._lock = threading.Lock()        # (one change at a time)
        self._asked = None                   # the change asked for: (keys, event, [result])

    def _run(self):
        msg = wt.MSG()
        self._tid = self._k.GetCurrentThreadId()
        # (the thread's message queue is made by its first look at it: before it, a posted message would be lost)
        self._u.PeekMessageW(ctypes.byref(msg), None, WM_APP, WM_APP, 0)
        self._ready.set()
        while self._u.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                threading.Thread(target=self.on_press, daemon=True).start()
            elif msg.message == WM_APP and self._asked:
                keys, done, result = self._asked
                result.append(self._change(keys))
                done.set()
        if self.keys:
            self._u.UnregisterHotKey(None, HOTKEY_ID)

    def _change(self, keys):
        """In the thread: the old key let go, the new one registered. (ok, error)."""
        if self.keys:
            self._u.UnregisterHotKey(None, HOTKEY_ID)
            self.keys = ''
        if not keys:
            return True, ''
        bits, vk = parse(keys)
        if not self._u.RegisterHotKey(None, HOTKEY_ID, bits | MOD_NOREPEAT, vk):
            return False, f'{keys} is already used by another program or by Windows: choose another'
        self.keys = keys
        return True, ''

    def set(self, keys):
        """Registers keys ('' for none) in place of the key before. (ok, error); after a failure no key is set."""
        if keys:
            try:
                parse(keys)
            except ValueError as e:
                return False, str(e)
        with self._lock:
            if self._tid is None:
                threading.Thread(target=self._run, name='hotkey', daemon=True).start()
                if not self._ready.wait(5) or self._tid is None:
                    return False, 'the hotkey could not be set'
            done, result = threading.Event(), []
            self._asked = (keys, done, result)
            try:
                if not self._u.PostThreadMessageW(self._tid, WM_APP, 0, 0) or not done.wait(5):
                    return False, 'the hotkey could not be set'
                return result[0]
            finally:
                self._asked = None          # (a late message then changes nothing)

    def stop(self):
        if self._tid is not None:
            self._u.PostThreadMessageW(self._tid, WM_QUIT, 0, 0)
