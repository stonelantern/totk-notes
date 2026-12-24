"""The game folder and its setup: finding it (the folder of a running game, the one chosen before, else a folder dialog),
and pointing the app to a game it does not know the layout of (the game's files and saves, found under the folder or
picked). Used by the launcher at start (totknotes.py) and by the settings in the panel (server.py game_choose)."""
import ctypes
import ctypes.wintypes as wt
import os

import totkfmt as t

TITLE = 'TotK Notes'


def message(text, error=False):
    ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10 if error else 0x40)


def running_game_folder():
    """The folder of a running game (the recomp's totk.exe or UltraTears.exe: totkfmt.GAMES), or None."""
    try:
        import memprobe
        pid, _ = memprobe.pid_of_any(t.game_exes())
        exe = memprobe.exe_path(pid) if pid else None
        if exe:
            return os.path.dirname(exe)
    except Exception:
        pass
    return None


class BROWSEINFO(ctypes.Structure):
    _fields_ = [('hwndOwner', wt.HWND), ('pidlRoot', ctypes.c_void_p), ('pszDisplayName', wt.LPWSTR),
                ('lpszTitle', wt.LPCWSTR), ('ulFlags', wt.UINT), ('lpfn', ctypes.c_void_p), ('lParam', wt.LPARAM),
                ('iImage', ctypes.c_int)]


def pick_folder(title):
    """A folder from Windows' folder dialog, or None if cancelled."""
    ole32, shell32 = ctypes.windll.ole32, ctypes.windll.shell32
    ole32.CoInitialize(None)
    name = ctypes.create_unicode_buffer(260)
    bi = BROWSEINFO(None, None, ctypes.cast(name, wt.LPWSTR), title, 0x0001 | 0x0040, None, 0, 0)  # FS dirs, new style
    shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
    pidl = shell32.SHBrowseForFolderW(ctypes.byref(bi))
    if not pidl:
        return None
    path = ctypes.create_unicode_buffer(32768)
    ok = shell32.SHGetPathFromIDListW(ctypes.c_void_p(pidl), path)
    ole32.CoTaskMemFree(ctypes.c_void_p(pidl))
    return path.value if ok else None


class OPENFILENAME(ctypes.Structure):
    _fields_ = [('lStructSize', wt.DWORD), ('hwndOwner', wt.HWND), ('hInstance', wt.HINSTANCE), ('lpstrFilter', ctypes.c_void_p),
                ('lpstrCustomFilter', ctypes.c_void_p), ('nMaxCustFilter', wt.DWORD), ('nFilterIndex', wt.DWORD),
                ('lpstrFile', ctypes.c_void_p), ('nMaxFile', wt.DWORD), ('lpstrFileTitle', ctypes.c_void_p),
                ('nMaxFileTitle', wt.DWORD), ('lpstrInitialDir', wt.LPCWSTR), ('lpstrTitle', wt.LPCWSTR), ('Flags', wt.DWORD),
                ('nFileOffset', wt.WORD), ('nFileExtension', wt.WORD), ('lpstrDefExt', wt.LPCWSTR), ('lCustData', wt.LPARAM),
                ('lpfnHook', ctypes.c_void_p), ('lpTemplateName', wt.LPCWSTR), ('pvReserved', ctypes.c_void_p),
                ('dwReserved', wt.DWORD), ('FlagsEx', wt.DWORD)]


def picked(text):
    """The full paths in what the file dialog writes: one path; or, for several, the folder and then each name, with a NUL
    between them. (Its end, two NULs, is already cut off.)"""
    parts = [p for p in text.split('\0') if p]
    return [os.path.join(parts[0], n) for n in parts[1:]] if len(parts) > 1 else parts


def pick_files(title, kinds):
    """The files chosen in Windows' file dialog (any number), or [] if it was cancelled. kinds: [(name, '*.mp3;*.ogg')]."""
    comdlg32 = ctypes.windll.comdlg32
    ctypes.windll.ole32.CoInitialize(None)
    listed = ctypes.create_unicode_buffer(''.join(f'{name}\0{ends}\0' for name, ends in kinds) + '\0')
    room = ctypes.create_unicode_buffer(1 << 19)       # (thousands of names: with too little room the dialog gives none)
    o = OPENFILENAME(lStructSize=ctypes.sizeof(OPENFILENAME), lpstrFilter=ctypes.addressof(listed), nFilterIndex=1,
                     lpstrFile=ctypes.addressof(room), nMaxFile=len(room), lpstrTitle=title,
                     # explorer's look, several files, they must exist, no "read only" box, the program's folder left as
                     # it is, not in Windows' list of recent files
                     Flags=0x80000 | 0x200 | 0x1000 | 0x800 | 0x4 | 0x8 | 0x02000000)
    if not comdlg32.GetOpenFileNameW(ctypes.byref(o)):
        if comdlg32.CommDlgExtendedError() == 0x3003:          # FNERR_BUFFERTOOSMALL
            raise ValueError('too many files at once: choose their folder instead')
        return []
    text = room[:]
    return picked(text[:text.index('\0\0')])


def game_folder(choose=False):
    """The recomp's folder, asking for it if needed; None if the user gives up."""
    cfg = t.load_config()
    if not choose:
        for cand in (os.environ.get('TOTK_RECOMP'), cfg.get('recomp'), running_game_folder()):
            found = t.game_at(cand)
            if found:
                return found
    while True:
        path = pick_folder('Choose the Tears of the Kingdom game folder (the recomp\'s, with totk.exe, or UltraTears\')')
        if path is None:
            return None
        # The game's own folder, the recomp's whose game is in it (RecompLauncher's), or a folder that either is in.
        games = t.find_games(path)
        if len(games) > 1:
            message(f'There is more than one game in\n{path}\n\n' + '\n'.join(games) + '\n\nChoose the folder of the one you play.')
            continue
        if games:
            found = games[0]
            g = t.game_of(found)
            # Game files laid out like a known recomp's, but not its program: another recomp that only looks the same
            # (the saves and the running game would be looked for in the wrong places), so the player may say where they are.
            if g in t.GAMES and not t.has_program(found):
                if ask(f"The folder\n{found}\nhas game files like {g['name']}'s but not its program ({g['exe']}), so it "
                       'may be another recomp. Do you want to point the app to its files, saves and program yourself?') \
                        and custom_setup(found):
                    return found
            return found
        # The setup downloaded from GitHub is a folder of its own, and it puts the game into another one the player names: there
        # is no game here to point the app to by hand, which is what the question below would lead to.
        if os.path.isfile(os.path.join(path, t.SETUP_EXE)):
            message(f'This is the folder of the recomp\'s setup, not of the game:\n{path}\n\nChoose the folder you had the setup install '
                    'the game in: it has a "romfs" folder in it. If the setup has not installed the game yet, do that first.')
            continue
        # Not a layout the app knows (the recomp's "romfs" folder next to totk.exe, UltraTears' "data\\romfs", Weeping of the
        # Empire's player.txt): the player can say where the game's files and saves are.
        if ask(f'The app does not know how the game in\n{path}\nis laid out.\n\nDo you want to point it to the game\'s files '
               'and your saves yourself? (The map and your progress work that way; the live position only on a game the '
               'app can read.)'):
            found = custom_setup(path)
            if found:
                return found
        else:
            message(f'No game files found in\n{path}\n\nChoose the game\'s folder: the recomp\'s has a "romfs" folder '
                    'next to totk.exe, UltraTears\' a "data\\romfs" folder next to UltraTears.exe, Weeping of the Empire\'s a '
                    'player.txt next to totk.exe.', error=True)


def ask(text):
    """A yes/no question in a Windows message box."""
    return ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x24) == 6


def custom_setup(path):
    """Records the game in path for the app, with the game's files and the saves found under it, else where the player
    points (a game laid out in a way the app does not know: totkfmt.custom_games). Returns path, or None if given up."""
    data = t.find_romfs(path)
    if data is None:
        p = pick_folder("Choose the folder that holds the game's data files (it has Pack\\ZsDic.pack.zs in it, or romfs.bin "
                        'with index.json)')
        data = t.find_romfs(p) if p else None
        if data is None:
            if p:
                message(f"No game data files found in\n{p}\n\nThey are the game's romfs: a folder with Pack\\ZsDic.pack.zs, "
                        'or a romfs.bin with its index.json.', error=True)
            return None
    saves = t.find_saves(path)
    if saves is None:
        p = pick_folder('Choose the folder that holds your saves (it has slot_01\\progress.sav in it, perhaps under a user '
                        'folder). Cancel if the game has no save yet.')
        saves = t.find_saves(p) if p else None
        if p and saves is None:
            message(f'No save (slot_01\\progress.sav) found in\n{p}\n\nThe map will show the game without your progress '
                    'until the game has saved.', error=True)
    exes = t.find_exes(path)
    entry = dict({'root': path, 'name': 'Custom game (' + (os.path.basename(path.rstrip('\\/')) or path) + ')',
                  'exes': exes}, **data, **(saves or {}))
    where = data.get('romfs') or data.get('pack')
    if not ask(f"The game's files: {where}\nYour saves: {(saves or {}).get('save') or 'none found'}\nThe game's program: "
               f"{', '.join(exes) or 'not found (the live position will not work)'}\n\nUse these?"):
        return None
    t.add_custom(entry)
    return path
