"""Starts TotK Notes: the local server, then the map in its own window (Windows' WebView2, through pywebview). Where
WebView2 cannot start, an app window of Edge, Chrome or Brave (with a separate profile) instead. The server stops once
its windows are closed. Without any of those it opens the default browser and keeps serving until this process is
stopped. Only one copy runs at a time: starting it again brings the running copy's window to the front.

The game folder is a native build's (totkfmt.GAMES: the recomp's, with romfs/ and totk.exe, or UltraTears', with
data/romfs/ and UltraTears.exe): the one chosen before (config.json in the data folder), else the folder of a running
game, else one picked in a folder dialog. The first run builds the app's data from that folder's game files
(firstrun.py), shown as a setup page in the same window. Saves and the live game follow whichever of them runs.

  totknotes.py [--port N] [--browser] [--chrome] [--choose]
      --browser  open in the default browser instead of an app window
      --chrome   an app window of Edge, Chrome or Brave instead of WebView2
      --choose   pick the game folder again
  totknotes.py --finish-update PID FOLDER
      the second half of an update, run by the new version's program (updates.py: the contract between versions)
"""
import ctypes
import ctypes.wintypes as wt
import os
import subprocess
import sys
import threading
import time
import webbrowser
import winreg

# Imported before anything below changes the environment: an update starts the new program with the environment this
# one started with (updates.START_ENV).
import updates  # noqa: E402
import hotkey  # noqa: E402

# numpy's linear algebra (OpenBLAS) with one thread, set before numpy (server.py sets it too) is first imported: with one thread for each of
# this PC's 24 cores it committed 792 MB at import, which nothing here needs (17 MB with one), and its threads made the
# little algebra the app does slower, not faster (50 inverses of 300 x 300: 4.2 s against 0.11 s; measured 2026-11-17).
os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
FROZEN = getattr(sys, 'frozen', False)
HERE = os.path.dirname(os.path.abspath(__file__))
if FROZEN:
    # Packaged: the data lives with the user, not beside the program (which may sit anywhere, read-only).
    os.environ.setdefault('TOTK_NOTES_DATA', os.path.join(os.environ.get('LOCALAPPDATA', HERE), 'TotK Notes'))
sys.path.insert(0, HERE)
import totkfmt as t  # noqa: E402
from gamesetup import game_folder, message  # noqa: E402

TITLE = 'TotK Notes'
# WebView2's arguments for drawing without the graphics card (config.json "software_drawing", webview_app).
SOFTWARE_ARGS = '--use-angle=swiftshader --enable-unsafe-swiftshader'
# And always: a voice memory found, and the sensor's chime, sound by themselves while the player is in the game. Without it
# the browser plays nothing until the window has been clicked once in its life (web/voice.js, voiceplay.js).
SOUND_ARGS = '--autoplay-policy=no-user-gesture-required'
MUTEX = 'Local\\TotKNotes.App'      # held while the app runs, so a second start finds the first
_mutex = None


def single_instance():
    """True if this is the only copy of the app running (it then holds the app's mutex until it exits); else brings
    the running copy's windows to the front and returns False."""
    global _mutex
    k32 = ctypes.WinDLL('kernel32', use_last_error=True)
    k32.CreateMutexW.restype = wt.HANDLE
    _mutex = k32.CreateMutexW(None, False, MUTEX)
    if ctypes.get_last_error() != 183:       # ERROR_ALREADY_EXISTS
        return True
    user32 = ctypes.windll.user32
    for hwnd in find_windows(TITLE, any_class=True) + find_windows(COMPACT_TITLE, prefix=True, any_class=True):
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, 9)       # SW_RESTORE
        user32.SetForegroundWindow(hwnd)
    return False


def app_browser():
    """Path of an installed Chromium browser that has --app windows, or None."""
    for exe in ('msedge.exe', 'chrome.exe', 'brave.exe'):
        for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
            try:
                with winreg.OpenKey(hive, rf'SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}') as k:
                    path = winreg.QueryValue(k, None)
            except OSError:
                continue
            if path and os.path.isfile(path.strip('"')):
                return path.strip('"')
    return None


COMPACT_TITLE = 'TotK Notes · Compact'      # the compact page's <title> (web/notes.js), to find its window by


def find_windows(title, prefix=False, any_class=False, hidden=False, own=False):
    """Visible top-level browser windows (Chromium's window class, or any with any_class) with this title, or
    starting with it; with hidden, hidden ones too; with own, only this program's."""
    user32, out = ctypes.windll.user32, []
    proc = ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    me = os.getpid()

    def each(hwnd, _):
        pid = wt.DWORD()
        if own:
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        if (hidden or user32.IsWindowVisible(hwnd)) and (not own or pid.value == me):
            buf, cls = ctypes.create_unicode_buffer(256), ctypes.create_unicode_buffer(64)
            user32.GetWindowTextW(hwnd, buf, 256)
            user32.GetClassNameW(hwnd, cls, 64)
            if (any_class or cls.value.startswith('Chrome_WidgetWin')) and \
                    (buf.value.startswith(title) if prefix else buf.value == title):
                out.append(hwnd)
        return True
    user32.EnumWindows(proc(each), 0)
    return out


def wait_for_windows():
    """Returns once the app's windows (titled TotK Notes...) have all been closed. The browser process cannot be
    waited on: Edge often hands a new window to an Edge already running and exits at once."""
    start, seen, gone = time.time(), False, 0
    while True:
        if find_windows(TITLE, prefix=True):
            seen, gone = True, 0
        elif seen:
            gone += 1
            if gone >= 3:         # a page reloading is untitled for a moment
                return
        elif time.time() - start > 90:
            return                # never showed up: nothing to serve
        time.sleep(1)


def set_topmost(on, hwnds=None):
    """Keeps the compact window (the browser's with its title, or the windows given) above other windows (the game's
    included, unless it runs exclusive fullscreen); with None for `on`, only says whether it is. True where it stands as asked:
    Windows can refuse it to a program behind the one being typed in, and says it worked."""
    if hwnds is None:
        hwnds = find_windows(COMPACT_TITLE, prefix=True)
    if on is None:
        return any(ctypes.windll.user32.GetWindowLongW(hwnd, -20) & 0x8 for hwnd in hwnds)       # GWL_EXSTYLE, WS_EX_TOPMOST
    for hwnd in hwnds:
        # HWND_TOPMOST / HWND_NOTOPMOST; SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE
        ctypes.windll.user32.SetWindowPos(hwnd, wt.HWND(-1 if on else -2), 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0010)
    return bool(hwnds) and set_topmost(None, hwnds) == on


def compact_toggle(hwnds):
    """The Compact window's hotkey (hotkey.py), for its open window(s): hidden when it shows, shown when hidden or
    minimised. Never made the active window, so the game keeps the keyboard and stays fullscreen, and shown on top of
    every window (the game's included, unless it runs exclusive fullscreen), as it would be no use under it. Returns
    what it did: 'shown', 'hidden', or None with no window."""
    u = ctypes.windll.user32
    if not hwnds:
        return None
    showing = any(u.IsWindowVisible(h) and not u.IsIconic(h) for h in hwnds)
    for h in hwnds:
        if showing:
            u.ShowWindow(h, 0)                                      # SW_HIDE
        else:
            u.ShowWindow(h, 4)                                      # SW_SHOWNOACTIVATE (a minimised one restored)
            # HWND_TOPMOST; SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_SHOWWINDOW
            u.SetWindowPos(h, wt.HWND(-1), 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0010 | 0x0040)
    return 'hidden' if showing else 'shown'


def on_or_off(q):
    """What POST /api/window/topmost asks for: ?on=1, ?on=0, or None without it (only how the window stands)."""
    return q['on'][0] == '1' if q.get('on') else None


def window_hooks(server):
    """The page's /api/window/... calls: keep the compact window on top."""
    server.WINDOWS.update(topmost=lambda q: set_topmost(on_or_off(q)))


def close_app_windows():
    """Closes the app windows of Edge, Chrome or Brave (for an update: server.close_app). By the app's own two titles
    only: a browser's ordinary window shows "TotK Notes - Google Chrome" and the like, and must not be closed with all
    its other tabs (the default-browser mode has no such hook: the program just ends)."""
    for hwnd in find_windows(TITLE) + find_windows(COMPACT_TITLE, prefix=True):
        ctypes.windll.user32.PostMessageW(hwnd, 0x0010, 0, 0)       # WM_CLOSE


def set_window_icon(title, path, prefix=False):
    """Gives the app's windows (WebView2's, which show their program's icon, Python's when run from source) the icon
    at path, big and small."""
    user32 = ctypes.windll.user32
    user32.LoadImageW.restype = wt.HANDLE
    if not os.path.isfile(path):
        return
    for hwnd in find_windows(title, prefix=prefix, any_class=True):
        for which, size in ((1, 0), (0, 16)):          # ICON_BIG at its default size, ICON_SMALL at 16
            h = user32.LoadImageW(None, path, 1, size, size, 0x10 | (0x40 if not size else 0))
            if h:
                user32.SendMessageW(hwnd, 0x80, which, h)  # WM_SETICON


def webview_app(server):
    """The map in a window of its own: Windows' WebView2 (the Edge engine every Windows 10 and 11 PC has), through
    pywebview. Returns once the window is closed; False if WebView2 could not be started (nothing was shown).
    Each window opens on server.entry_url: the page with this run's key, which the server swaps for a cookie."""
    try:
        import webview
    except Exception:
        return False
    shown = {}

    def on_top_said(w):
        """The compact page's Keep on top button set to on (web/notes.js compactOnTop): the hotkey put it on top."""
        try:
            w.evaluate_js("typeof compactOnTop === 'function' && compactOnTop(true)")
        except Exception:       # (a window closing meanwhile: nothing to tell)
            pass

    def open_compact(focus=True):
        # On top of the game, unless its "On top" was turned off before (web/notes.js, kept with the page's settings).
        # By the hotkey (focus False) on top in any case, and not made the active window, so that the game keeps the keyboard.
        # pywebview's own focus=False is not enough: its window is shown by WinForms' Show and its browser given the
        # focus once shown (winforms.py on_shown), which made it the active window (seen 2026-11-30). So it is made
        # hidden and shown here, without activation, once its page has loaded (once: not again on a reload).
        on_top = not focus or server.prefs().get('totknotes.compacttop') != '0'
        w = webview.create_window(COMPACT_TITLE, server.entry_url(compact=1), width=420, height=560, background_color='#0a0d0c',
                                  focus=focus, on_top=on_top, hidden=not focus)
        w.events.closed += lambda: shown.pop('compact', None)
        w.events.shown += lambda: set_window_icon(COMPACT_TITLE, icon_path)
        if not focus:
            first = []

            def loaded():
                if first:
                    return
                first.append(1)
                # (pressed again before its page was there, it is shown already)
                if not showing():
                    compact_toggle(compact_hwnds())
                set_window_icon(COMPACT_TITLE, icon_path)
                on_top_said(w)
            w.events.loaded += loaded
        shown['compact'] = w

    pressing = threading.Lock()              # (one press at a time, of the button or the hotkey: two quick ones would otherwise both open a window)

    def compact(q):
        """The compact window (the page's "Compact window" button): opened, or brought back if already open."""
        with pressing:
            w = shown.get('compact')
            if w is None:
                open_compact()
            else:
                w.restore()
                w.show()
        return True

    def hotkey_pressed():
        """The Compact window opened where there is none (without taking the keyboard), else shown or hidden."""
        with pressing:
            w = shown.get('compact')
            if w is None:
                open_compact(focus=False)
                return
            if compact_toggle(compact_hwnds()) == 'shown':
                on_top_said(w)

    def compact_hwnds():
        return find_windows(COMPACT_TITLE, prefix=True, any_class=True, hidden=True, own=True)

    def showing():
        return any(ctypes.windll.user32.IsWindowVisible(h) for h in compact_hwnds())

    def main_closed():
        """The main window closed: a Compact window hidden by the hotkey goes with it (else the app would keep running
        with nothing on the screen); a shown one stays, as before, and the app ends when it is closed."""
        w = shown.get('compact')
        if w is not None and not showing():
            w.destroy()

    keys = hotkey.Hotkey(hotkey_pressed)

    def set_hotkey(q):
        """The gear's "Compact window hotkey" (POST /api/window/hotkey?keys=Ctrl+Shift+M, keys= for none): registered
        and kept in config.json; what came of it in server.HOTKEY, which the card shows."""
        want = q.get('keys', [''])[0]
        ok, error = keys.set(want)
        if ok:
            with t.editing_config() as cfg:
                if want:
                    cfg['compact_hotkey'] = want
                else:
                    cfg.pop('compact_hotkey', None)
        server.HOTKEY.update(keys=keys.keys if ok else t.load_config().get('compact_hotkey', ''), on=bool(keys.keys), error=error)
        return ok

    saved = t.load_config().get('compact_hotkey') or ''
    server.HOTKEY.update(available=True, keys=saved, on=False, error='')
    if saved:
        # (taken by another program since: kept, and the card says so; set again from the card)
        ok, error = keys.set(saved)
        server.HOTKEY.update(on=ok, error=error)

    def topmost(q):
        """The compact page's Keep on top. Never by pywebview's `on_top` once the window is open: that sets the window's
        property from this thread while it holds Python's lock, and waits there for the window's own thread, which waits
        for the lock whenever the page asks for something: the whole app stood still for good (docs/RESEARCH.md "The
        Compact window on top"). Windows' own call is made without the lock."""
        return set_topmost(on_or_off(q), compact_hwnds())

    def software(q):
        """The page's "Draw without the graphics card" (web/core.js, where WebGL2 did not start): kept in config.json, used
        from the next start (WebView2 reads its arguments once, when it starts). False when it is on already: then it did
        not help either."""
        with t.editing_config() as cfg:
            if cfg.get('software_drawing'):
                return False
            cfg['software_drawing'] = True
        return True

    server.WINDOWS.update(compact=compact, topmost=topmost, software=software, hotkey=set_hotkey)
    # (for an update: webview.start returns once every window is gone, and main with it)
    server.CLOSE_WINDOWS = lambda: [w.destroy() for w in list(shown.values())]
    # (after any the player set themselves)
    args = [os.environ.get('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', ''), SOUND_ARGS]
    if t.load_config().get('software_drawing'):
        # SwiftShader, Chromium's own software renderer: WebGL2 with float render targets without the graphics card
        # (checked on this PC, 2026-11-17: ANGLE on SwiftShader, EXT_color_buffer_float there).
        # (the Game setup's "Use the graphics card again" turns it off: gamereport.game_hardware)
        args.append(SOFTWARE_ARGS)
    os.environ['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = ' '.join(a for a in args if a)
    # The windows' icon: the program's own (app/web/app.ico, tools/make_icon.py), the player's choice over the game's
    # Travel Medallion marker the first run used to make (2026-11-24).
    icon_path = os.path.join(server.WEB, 'app.ico')
    # (TOTKNOTES_TEST_HIDDEN=1: the update's end-to-end test, spike/update_e2e.py, starts the program while the player
    # may be playing; its window must not show or take the focus)
    shown['main'] = webview.create_window(TITLE, server.entry_url(), width=1400, height=900, background_color='#0a0d0c',
                                          hidden=os.environ.get('TOTKNOTES_TEST_HIDDEN') == '1')

    shown['main'].events.shown += lambda: set_window_icon(TITLE, icon_path)
    shown['main'].events.closed += main_closed
    try:
        # Not private, so the window's own cache and storage outlive a page reload. The settings themselves are kept
        # by the server (prefs.json, web/prefs.js), as the port and with it the page's storage may change between starts
        # (server.APP_PORT, when another program holds it).
        webview.start(gui='edgechromium', private_mode=False, storage_path=os.path.join(t.DATA, 'webview'))
    except Exception:
        server.WINDOWS.clear()
        server.CLOSE_WINDOWS = None
        keys.stop()
        server.HOTKEY.update(available=False, on=False)
        return False
    keys.stop()
    return True


def ended(server):
    """The windows are closed. Closed for an update, the program ends at once: the new version waits for it, and an
    end through Python's own shutdown (with .NET's and WebView2's) could take long or hang."""
    if server.CLOSING:
        os._exit(0)


def main():
    args = sys.argv[1:]
    if args[:1] == ['--finish-update']:
        # The new version finishing an update: it must not take the app's place (the old one may still hold it), its
        # log or the game; it starts the app itself once the folders are swapped.
        updates.finish(args[1:])
        return
    if not single_instance():
        return
    # Everything printed and every error from here on goes to the data folder's log.txt (the program has no console).
    import applog
    applog.start(t.DATA)
    folder = game_folder('--choose' in args)
    if folder is None:
        # (the player gave up at the folder dialog: say what the app needs, so that it does not just vanish)
        message('TotK Notes was not started: it needs a Tears of the Kingdom game folder to read.\n\n'
                "It builds its map from the game's own files, so it needs the folder of a TotK PC recomp (the one with totk.exe "
                'and a romfs folder next to it), of UltraTears, or of another recomp whose game files you can point it to.'
                '\n\nOpen TotK Notes again to choose the folder.')
        return
    with t.editing_config() as cfg:
        if folder != cfg.get('recomp'):
            cfg['recomp'] = cfg['last_game'] = folder      # the game that ran last is shown until one runs: not before the new one
    # Everything below reads the game folder from here.
    os.environ['TOTK_RECOMP'] = folder
    t.RECOMP = folder
    import server
    port = int(args[args.index('--port') + 1]) if '--port' in args else 0
    server.serve(port)
    updates.started()       # (an update's new program waits for this; the old folder is removed after it)
    server.voicepictures.at_start(server.prefs)
    url = server.entry_url()
    if '--browser' not in args and '--chrome' not in args and webview_app(server):
        return ended(server)
    exe = None if '--browser' in args else app_browser()
    profile = os.path.join(t.DATA, 'browser-profile')
    window_hooks(server)
    if exe:
        server.CLOSE_WINDOWS = close_app_windows
        # (started in the data folder: a browser that stays running in the background would otherwise keep the program
        # folder as its working folder, and an update could not rename it)
        subprocess.Popen([exe, f'--app={url}', f'--user-data-dir={profile}', '--window-size=1400,900',
                          '--no-first-run', '--no-default-browser-check', SOUND_ARGS], cwd=t.DATA)
        wait_for_windows()
        return ended(server)
    webbrowser.open(url)
    print(f'TotK Notes on {url} (Ctrl+C to stop)')
    try:
        while True:
            time.sleep(3600)
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
