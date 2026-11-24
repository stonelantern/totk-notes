"""Drives the running game for testing, with the user's permission: holds keys (as scan codes, through SendInput, only
while the game window is in front) and takes screenshots of the game window.

The recomp's default keyboard layout (runtime/input_map.o, `defaults`): W A S D left stick, arrow keys right stick
(camera; on the map, zoom), M Minus (the map), Left Shift B, E A, Space X, Tab Plus, 1-4 the d-pad.

  gamectl.py shot OUT.png            screenshot of the game window
  gamectl.py hold KEY SECONDS        hold a key (w, a, s, d, up, down, left, right, m, lshift, e, space, tab, 1-4, f12, mouse_l)
  gamectl.py tap KEY                 press and release a key
  gamectl.py front                   bring the game window to the front
"""
import ctypes
import ctypes.wintypes as wt
import struct
import sys
import time
import zlib

user32 = ctypes.WinDLL('user32', use_last_error=True)
gdi32 = ctypes.WinDLL('gdi32')
user32.SetProcessDPIAware()

# Scan codes (set 1); the arrows are extended keys.
SCAN = {'w': 0x11, 'a': 0x1E, 's': 0x1F, 'd': 0x20, 'm': 0x32, 'e': 0x12, 'space': 0x39, 'tab': 0x0F,
        'q': 0x10, 'r': 0x13, 'z': 0x2C, 'x': 0x2D, 'c': 0x2E, 'f': 0x21, 'enter': 0x1C, 'lshift': 0x2A, '1': 0x02, '2': 0x03, '3': 0x04, '4': 0x05, 'f12': 0x58,   # F12: RenderDoc's capture key
        'up': (0x48, True), 'down': (0x50, True), 'left': (0x4B, True), 'right': (0x4D, True)}


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [('wVk', wt.WORD), ('wScan', wt.WORD), ('dwFlags', wt.DWORD), ('time', wt.DWORD),
                ('dwExtraInfo', ctypes.c_size_t)]


class INPUT(ctypes.Structure):
    class _U(ctypes.Union):
        _fields_ = [('ki', KEYBDINPUT), ('pad', ctypes.c_byte * 32)]
    _anonymous_ = ('u',)
    _fields_ = [('type', wt.DWORD), ('u', _U)]


def game_window():
    """The totk.exe window (the largest visible top-level window of that process)."""
    import subprocess
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq totk.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True, creationflags=0x08000000).stdout
    pids = {int(l.split('","')[1]) for l in out.splitlines() if l.lower().startswith('"totk.exe"')}
    found = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def cb(hwnd, _):
        pid = wt.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if pid.value in pids and user32.IsWindowVisible(hwnd):
            r = wt.RECT()
            user32.GetClientRect(hwnd, ctypes.byref(r))
            found.append((r.right * r.bottom, hwnd))
        return True
    user32.EnumWindows(cb, 0)
    if not found:
        sys.exit('totk.exe has no visible window')
    return max(found)[1]


def in_front(hwnd):
    return user32.GetForegroundWindow() == hwnd


def front():
    """Brings the game window to the front (an Alt tap first: Windows lets a process that just had input do so)."""
    hwnd = game_window()
    if in_front(hwnd):
        return True
    for down in (True, False):
        inp = INPUT(type=1)
        inp.ki = KEYBDINPUT(0x12, 0, 0 if down else 0x0002, 0, 0)
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    user32.ShowWindow(hwnd, 9)
    user32.SetForegroundWindow(hwnd)
    time.sleep(0.3)
    return in_front(hwnd)


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [('dx', wt.LONG), ('dy', wt.LONG), ('mouseData', wt.DWORD), ('dwFlags', wt.DWORD), ('time', wt.DWORD),
                ('dwExtraInfo', ctypes.c_size_t)]


def key(name, down):
    if name == 'mouse_l':        # the Y button's default key
        inp = INPUT(type=0)
        ctypes.memmove(ctypes.byref(inp, 8), ctypes.byref(MOUSEINPUT(0, 0, 0, 0x0002 if down else 0x0004, 0, 0)),
                       ctypes.sizeof(MOUSEINPUT))
        user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        return
    sc = SCAN[name]
    ext = isinstance(sc, tuple)
    sc = sc[0] if ext else sc
    flags = 0x0008 | (0x0001 if ext else 0) | (0 if down else 0x0002)    # SCANCODE, EXTENDEDKEY, KEYUP
    inp = INPUT(type=1)
    inp.ki = KEYBDINPUT(0, sc, flags, 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def hold(name, seconds):
    hwnd = game_window()
    if not in_front(hwnd):
        sys.exit('the game window is not in front: no keys sent')
    key(name, True)
    try:
        end = time.time() + seconds
        while time.time() < end:
            if not in_front(hwnd):
                print('the game window lost focus: key released early')
                break
            time.sleep(0.02)
    finally:
        key(name, False)


def shot(path):
    """Screenshot of the game window's client area, from the screen (the window must be visible)."""
    hwnd = game_window()
    r = wt.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(r))
    pt = wt.POINT(0, 0)
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    w, h = r.right, r.bottom
    sdc = user32.GetDC(0)
    mdc = gdi32.CreateCompatibleDC(sdc)
    bmp = gdi32.CreateCompatibleBitmap(sdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    gdi32.BitBlt(mdc, 0, 0, w, h, sdc, pt.x, pt.y, 0x00CC0020)
    hdr = struct.pack('<IiiHHIIiiII', 40, w, -h, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.create_string_buffer(hdr), 0)
    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(0, sdc)
    bgra = buf.raw
    rgb = bytearray(w * h * 3)
    rgb[0::3], rgb[1::3], rgb[2::3] = bgra[2::4], bgra[1::4], bgra[0::4]
    raw = b''.join(b'\0' + bytes(rgb[y * w * 3:(y + 1) * w * 3]) for y in range(h))

    def chunk(tag, body):
        return struct.pack('>I', len(body)) + tag + body + struct.pack('>I', zlib.crc32(tag + body))
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
                chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
    return w, h, in_front(hwnd)


if __name__ == '__main__':
    cmd = sys.argv[1:]
    if cmd[:1] == ['front']:
        print(front())
    elif cmd[:1] == ['shot']:
        print(shot(cmd[1]))
    elif cmd[:1] == ['hold']:
        hold(cmd[1], float(cmd[2]))
    elif cmd[:1] == ['tap']:
        hold(cmd[1], 0.08)
    else:
        sys.exit(__doc__)
