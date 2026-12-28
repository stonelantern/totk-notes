"""Checks the Compact window's hotkey (app/hotkey.py) and what a press does to the window (totknotes.compact_toggle):
- parse: the names the page writes ("Ctrl+Shift+M", "Ctrl+Num+") to Windows' modifier bits and key codes; a key that
  is not one, a modifier twice, and a key with no modifier (it would be taken from the game) refused, but for the keys
  no game control takes (F13-F24, Pause, Scroll Lock);
- Hotkey: a key really registered with Windows (Ctrl+Alt+Shift+F24, which no keyboard has, so nothing here presses it),
  a second program asking for the same key told it is taken, the key let go when turned off, and a press as Windows
  sends it (WM_HOTKEY to the registering thread) calling on_press;
- compact_toggle on a real window (off the screen, 10 x 10): shown without becoming the active window and put on top of
  the others, then hidden; with no window, nothing done;
- how the app opens the window (totknotes.webview_app, on a made-up pywebview): on top of the game from the start, unless
  its "On top" was turned off before; by the hotkey always, and without the focus; and an open one put on top or taken off
  by Windows' own call, as pywebview's could stop the app for good, or asked how it stands. The button itself is
  spike/test_compactwindow.js's.

    build/venv/Scripts/python.exe spike/test_hotkey.py
"""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import threading
import time
import types

from testkit import check, done, patched, scratch
import owndesktop         # noqa: E402

# On a desktop of its own: on the player's, Windows quietly refuses "on top" to a program behind the one they are typing in, and
# says it worked (two runs of three, 2026-12-25). In the app the button or the hotkey is pressed, which gives it the right.
if not os.environ.get('TOTKNOTES_OWN_DESKTOP'):
    os.environ['TOTKNOTES_OWN_DESKTOP'] = '1'
    with scratch() as folder:
        said = os.path.join(folder, 'said.txt')
        code = owndesktop.run(60, said, [sys.executable, os.path.abspath(__file__)])
        with open(said, errors='replace') as f:
            print(f.read())
    sys.exit(code)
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
check('taken off, and put on top again: said as it stands, and asking changes nothing',
      [totknotes.set_topmost(None, [hwnd]), totknotes.set_topmost(False, [hwnd]), totknotes.set_topmost(None, [hwnd]), totknotes.set_topmost(None, [hwnd]),
       totknotes.set_topmost(True, [hwnd]), totknotes.set_topmost(None, [hwnd])] == [True, True, False, False, True, True] and bool(u.GetWindowLongW(hwnd, -20) & 0x8))
refused = types.SimpleNamespace(**{k: getattr(u, k) for k in ('GetWindowLongW',)}, SetWindowPos=lambda *a: 1)          # (as Windows does it, in silence)
totknotes.set_topmost(False, [hwnd])
with patched(totknotes, ctypes=types.SimpleNamespace(windll=types.SimpleNamespace(user32=refused))):
    check('Windows says it is done, and it is not: said as it is', totknotes.set_topmost(True, [hwnd]) is False and totknotes.set_topmost(False, [hwnd]) is True)
u.DestroyWindow(hwnd)
check('no window: nothing done', totknotes.compact_toggle([]) is None and totknotes.set_topmost(None, []) is False and totknotes.set_topmost(True, []) is False)
check('what the page asks for: on, off, or only how it stands', [totknotes.on_or_off(q) for q in ({'on': ['1']}, {'on': ['0']}, {})] == [True, False, None])


# ---- how the app opens it
class Event(list):
    def __iadd__(self, fn):
        self.append(fn)
        return self


class Window:
    def __init__(self, title, url, **kw):
        self.title, self.url, self.kw, self.said = title, url, kw, []
        self.events = types.SimpleNamespace(closed=Event(), shown=Event(), loaded=Event())
        windows.append(self)

    # (its thread waits for Python's lock, which the thread that sets this holds: totknotes.webview_app topmost)
    on_top = property(lambda self: None, lambda self, on: stopped.append(on))

    def evaluate_js(self, code):
        self.said.append(code)

    def restore(self):
        pass

    show = restore


windows, press, kept, stopped, asked, up = [], [], {}, [], [], {}
app = types.SimpleNamespace(WINDOWS={}, HOTKEY={}, CLOSE_WINDOWS=None, WEB='', prefs=lambda: dict(kept),
                            entry_url=lambda **q: 'http://127.0.0.1:1/?' + '&'.join(f'{k}={v}' for k, v in q.items()))


def play(**kw):
    """In pywebview's place: what the player does while the windows are up."""
    def opened(how):
        n = len(windows)
        how()
        return windows[-1] if len(windows) == n + 1 else None

    def close(w):
        for fn in w.events.closed:
            fn()

    button = lambda: app.WINDOWS['compact']({})     # noqa: E731
    w = opened(button)
    check('the Compact window opens on top of the game', w and w.kw['on_top'] is True and w.kw['focus'] is True and w.kw['hidden'] is False and 'compact=1' in w.url,
          w and w.kw)
    check('pressed while it is open: no second one', opened(button) is None)
    with patched(totknotes, find_windows=lambda title, **k: [77] if title == totknotes.COMPACT_TITLE and k.get('own') and k.get('hidden') else []):
        check('its button turns that off, and on again: this app\'s own window', app.WINDOWS['topmost']({'on': ['0']}) is True and app.WINDOWS['topmost']({'on': ['1']}) is True
              and asked == [(77, -2), (77, -1)], asked)
        check('...asked only how it stands: said, and left so', app.WINDOWS['topmost']({}) is True and len(asked) == 2, asked)
    check('...never by pywebview, whose way can stop the app for good', not stopped, stopped)
    kept['totknotes.compacttop'] = '0'              # (the page keeps it: web/notes.js, prefs.js)
    close(w)
    check('no window: nothing to keep on top', app.WINDOWS['topmost']({'on': ['1']}) is False and len(asked) == 2, asked)
    w = opened(button)
    check('opened again: as it was left, not on top', w and w.kw['on_top'] is False and w.kw['focus'] is True, w and w.kw)
    close(w)
    w = opened(press[0])
    check('by the hotkey: on top all the same, hidden until its page is there, without the focus',
          w and w.kw['on_top'] is True and w.kw['focus'] is False and w.kw['hidden'] is True, w and w.kw)
    for fn in w.events.loaded:
        fn()
    check('...and its button is told', any('compactOnTop(true)' in s for s in w.said), w.said)
    close(w)
    # Pressed again before its page is there: the window is shown then, and its page's coming does not take it away again.
    did = []
    for already in (False, True):
        w = opened(press[0])
        with patched(totknotes, find_windows=lambda title, **k: [77], compact_toggle=lambda hwnds: did.append(hwnds)):
            up.update(shown=already)
            for fn in w.events.loaded:
                fn()
            up.clear()
        close(w)
    check('...shown once its page is there, if it is not already', did == [[77]], did)
    # A double click on the button: two requests at once.
    n, slow = len(windows), threading.Barrier(2)

    def both():
        slow.wait()
        button()
    twice = [threading.Thread(target=both) for _ in range(2)]
    with patched(sys.modules['webview'], create_window=lambda *a, **k: time.sleep(0.05) or Window(*a, **k)):
        for th in twice:
            th.start()
        for th in twice:
            th.join(5)
    check('the button pressed twice at once: one window', len(windows) == n + 1 and not any(th.is_alive() for th in twice), len(windows) - n)
    close(windows[-1])
    kept['totknotes.compacttop'] = '1'
    w = opened(button)
    check('turned on again: on top the next time', w and w.kw['on_top'] is True, w and w.kw)


class Keys:
    keys = ''

    def __init__(self, on_press):
        press.append(on_press)

    def stop(self):
        pass


def placed(hwnd, after, *_):
    asked.append((hwnd, after.value - (1 << 64) if after.value > 1 << 63 else after.value))       # (HWND_TOPMOST is -1, HWND_NOTOPMOST -2)
    return 1


env = dict(os.environ)
real = sys.modules.get('webview')
sys.modules['webview'] = types.SimpleNamespace(create_window=Window, start=play)
try:
    # (Windows' calls as they are, but for the one that puts a window over the others)
    windll = types.SimpleNamespace(user32=types.SimpleNamespace(SetWindowPos=placed, **{k: getattr(u, k) for k in (
        'IsIconic', 'ShowWindow', 'EnumWindows', 'GetWindowThreadProcessId', 'GetWindowTextW', 'GetClassNameW', 'LoadImageW', 'SendMessageW')},
        IsWindowVisible=lambda hwnd: up['shown'] if hwnd == 77 and up else u.IsWindowVisible(hwnd),
        GetWindowLongW=lambda hwnd, which: 0x8 if (hwnd, which) == (77, -20) and asked[-1:] == [(77, -1)] else 0))
    with patched(totknotes.t, load_config=lambda: {}), patched(totknotes.hotkey, Hotkey=Keys), \
            patched(totknotes, ctypes=types.SimpleNamespace(**{k: getattr(ctypes, k) for k in (
                'WINFUNCTYPE', 'byref', 'create_unicode_buffer', 'WinDLL', 'get_last_error')}, windll=windll)):
        check('the windows were up', totknotes.webview_app(app) is True)
finally:
    os.environ.clear()
    os.environ.update(env)
    if real is None:
        del sys.modules['webview']
    else:
        sys.modules['webview'] = real
done()
