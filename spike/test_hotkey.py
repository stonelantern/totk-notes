"""Checks the Compact window's hotkey (app/hotkey.py) and what a press does to the window (totknotes.compact_toggle):
- parse: the names the page writes ("Ctrl+Shift+M", "Ctrl+Num+") to Windows' modifier bits and key codes; a key that
  is not one, a modifier twice, and a key with no modifier (it would be taken from the game) refused, but for the keys
  no game control takes (F13-F24, Pause, Scroll Lock);
- Hotkey: a key really registered with Windows (Ctrl+Alt+Shift+F24, which no keyboard has, so nothing here presses it),
  a second program asking for the same key told it is taken, the key let go when turned off, and a press as Windows
  sends it (WM_HOTKEY to the registering thread) calling on_press;
- compact_toggle on a real window (off the screen, 10 x 10): shown without becoming the active window and put on top of
  the others, then hidden; with no window, nothing done.

    build/venv/Scripts/python.exe spike/test_hotkey.py
"""
import ctypes
import ctypes.wintypes as wt
import threading
import time

from testkit import check, done
import hotkey
import totknotes

# ---- parse
check('Ctrl+Shift+M', hotkey.parse('Ctrl+Shift+M') == (0x2 | 0x4, 0x4D), hotkey.parse('Ctrl+Shift+M'))
check('Alt+F5', hotkey.parse('Alt+F5') == (0x1, 0x74))
check('Win+1', hotkey.parse('Win+1') == (0x8, 0x31))
check("Ctrl+Num+ (a key with a '+' of its own)", hotkey.parse('Ctrl+Num+') == (0x2, 0x6B), hotkey.parse('Ctrl+Num+'))
check('F13 alone', hotkey.parse('F13') == (0, 0x7C))
check('Pause alone', hotkey.parse('Pause') == (0, 0x13))
for bad, why in (('M', 'a letter alone'), ('F5', 'an F key a game uses, alone'), ('Ctrl+Ctrl+M', 'a modifier twice'),
                 ('Ctrl+Shift', 'modifiers only'), ('Ctrl+Enter', 'a key not offered'), ('', 'nothing')):
    try:
        hotkey.parse(bad)
        check(f'refused: {why}', False, bad)
    except ValueError:
        check(f'refused: {why}', True)

# ---- registering with Windows
KEY = 'Ctrl+Alt+Shift+F24'
pressed = threading.Event()
a = hotkey.Hotkey(pressed.set)
b = hotkey.Hotkey(lambda: None)
ok, err = a.set(KEY)
check('registered', ok and a.keys == KEY, (ok, err))
ok2, err2 = b.set(KEY)
check('the same key for another: refused, saying why', not ok2 and 'already used' in err2 and b.keys == '', (ok2, err2))
r = a.set('M')
check('a key refused before Windows is asked, the one set kept', not r[0] and 'alone' in r[1] and a.keys == KEY, (r, a.keys))
# A press as Windows sends one: WM_HOTKEY with the hotkey's id to the thread that registered it.
ctypes.windll.user32.PostThreadMessageW(a._tid, hotkey.WM_HOTKEY, hotkey.HOTKEY_ID, 0)
check('a press calls on_press', pressed.wait(2))
check('turned off', a.set('') == (True, '') and a.keys == '')
ok3, err3 = b.set(KEY)
check('...and the key free for another', ok3, err3)
b.set('')
a.stop()
b.stop()

# ---- what a press does to the window
u = ctypes.windll.user32
u.CreateWindowExW.restype = wt.HWND
u.CreateWindowExW.argtypes = [wt.DWORD, wt.LPCWSTR, wt.LPCWSTR, wt.DWORD, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                              ctypes.c_int, wt.HWND, wt.HMENU, wt.HINSTANCE, wt.LPVOID]
u.GetWindowLongW.argtypes = [wt.HWND, ctypes.c_int]
# (a plain STATIC window, hidden, off every screen and off the taskbar: nothing shows; WS_EX_TOOLWINDOW, WS_POPUP)
hwnd = u.CreateWindowExW(0x80, 'STATIC', 'test window', 0x80000000, -32000, -32000, 10, 10, None, None, None, None)
check('a test window made', bool(hwnd))
before = u.GetForegroundWindow()
check('hidden: shown', totknotes.compact_toggle([hwnd]) == 'shown' and u.IsWindowVisible(hwnd))
time.sleep(0.2)
check('...not made the active window', u.GetForegroundWindow() == before and u.GetForegroundWindow() != hwnd)
check('...on top of the others', bool(u.GetWindowLongW(hwnd, -20) & 0x8))         # GWL_EXSTYLE, WS_EX_TOPMOST
check('shown: hidden', totknotes.compact_toggle([hwnd]) == 'hidden' and not u.IsWindowVisible(hwnd))
u.ShowWindow(hwnd, 6)                                                                 # SW_MINIMIZE
u.ShowWindow(hwnd, 0)
u.ShowWindow(hwnd, 7)                                                                 # SW_SHOWMINNOACTIVE
check('minimised: shown again', totknotes.compact_toggle([hwnd]) == 'shown' and not u.IsIconic(hwnd) and u.IsWindowVisible(hwnd))
u.DestroyWindow(hwnd)
check('no window: nothing done', totknotes.compact_toggle([]) is None)
done()
