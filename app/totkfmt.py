"""Readers for the TotK formats the spike needs: the recomp's romfs, zstd with the game's dictionaries, SARC archives
and BYML v7. Stdlib only (Python 3.14's compression.zstd, or the backports.zstd package on older Pythons)."""
import glob
import json
import os
import re
import struct
import threading
import time

try:
    from compression import zstd
except ImportError:                 # Python before 3.14
    from backports import zstd

# Where TotK Notes keeps what it makes from the game's files: TOTK_NOTES_DATA (the packaged app sets it to
# %LOCALAPPDATA%\TotK Notes), else cache/ beside the scripts. WORK holds the importer's intermediate files.
DATA = os.environ.get('TOTK_NOTES_DATA') or os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'cache'))
WORK = os.path.join(DATA, 'work')
CONFIG = os.path.join(DATA, 'config.json')


def write_json(path, data, tries=20, **kw):
    """Writes path whole or not at all: to a file of its own beside it, then put in its place, so a crash or a full disk
    mid-write leaves the old file (written in place, a torn config.json lost the chosen game folder: audit 2026-11-17).
    Windows refuses the swap while another program has the file open (a virus scanner, the search indexer), so it is
    tried again for up to a second before the error is given (a bound on the wait, not a measured delay; tries: 1 for a
    caller that cannot wait and tries again itself)."""
    os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    tmp = f'{path}.{os.getpid()}-{threading.get_ident()}.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, **kw)
            f.flush()
            os.fsync(f.fileno())
        for i in range(tries):
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                if i == tries - 1:
                    raise
                time.sleep(0.05)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


# config.json is changed from several threads (the server's requests, the live reading, the first run) and the launcher,
# all in one process: every change is a read, an edit and a write under this lock, so that two changes at once do not
# lose one of them (editing_config). Readers take it too, so a read never meets the file mid-swap.
CONFIG_LOCK = threading.RLock()


def load_config():
    with CONFIG_LOCK:
        try:
            with open(CONFIG, encoding='utf-8') as f:
                cfg = json.load(f)
        except (OSError, ValueError):
            return {}
    return cfg if isinstance(cfg, dict) else {}


def save_config(cfg):
    with CONFIG_LOCK:
        write_json(CONFIG, cfg, indent=1)


class editing_config:
    """with editing_config() as cfg: change cfg; it is written when the block ends without an error, and only if it
    changed. The read, the change and the write happen under CONFIG_LOCK."""

    def __enter__(self):
        CONFIG_LOCK.acquire()
        try:
            self.cfg = load_config()
            self.before = json.dumps(self.cfg, sort_keys=True)
        except BaseException:
            CONFIG_LOCK.release()
            raise
        return self.cfg

    def __exit__(self, kind, value, tb):
        try:
            if kind is None and json.dumps(self.cfg, sort_keys=True) != self.before:
                save_config(self.cfg)
        finally:
            CONFIG_LOCK.release()
        return False


# The native builds of TotK 1.4.3 the app knows, told apart by their folders (both keep the game at its Switch
# addresses, guest = host, with the game's own code in memory; see gamecode.main_base). Both pack the game's files
# the same way (romfs.bin with an index.json of path, offset, size) and write the game's own save files.
#   totk-pc-recomp: totk.exe, romfs/, saves in profile/save/<user>/slot_0N, Autobuild pictures in profile/cache (another
#   player's in a folder of its own: _of_profile). RecompLauncher keeps the game in game/ inside the recomp's folder;
#   the setup from GitHub, run by hand, puts it straight into the empty folder the player names, and its own folder may be
#   deleted after (find_games finds both, game_at follows one into the other). Either way the setup keeps itself in
#   build-kit/ inside the game's (made_by_setup).
#   UltraTears (github.com/kuraeow/ultratears, checked with 0.3.1): UltraTears.exe, data/romfs/, saves in
#   userdata/save/<user>/slot_0N, its cache in userdata/cache.
GAMES = [
    {'name': 'TotK PC recomp', 'exe': 'totk.exe', 'romfs': 'romfs', 'save': ('profile', 'save'),
     'cache': ('profile', 'cache')},
    {'name': 'UltraTears', 'exe': 'ultratears.exe', 'romfs': os.path.join('data', 'romfs'), 'save': ('userdata', 'save'),
     'cache': ('userdata', 'cache')},
]


# Weeping of the Empire (github.com/daniel-madrid-07/weeping-of-the-empire, commit 8c61da913): TotK 1.0.0, also
# totk.exe, but its folder holds no game files. The game is read from where its Builder extracted it, which a
# player.txt beside the program names (romfs=, overlay=, and env.TOTK_ROMFS_PACK=, the packed romfs.bin, whose index is
# romfs-index.json beside it; the romfs= folder itself is empty). Its saves are under %APPDATA%\nxrecomp\TotK-engine\
# userdata\save\slot_0N, with no user folder level (a 1.4.3 beta build would keep them in userdata-v143: not handled).
WEEPING = {'name': 'Weeping of the Empire', 'exe': 'totk.exe', 'users': False}


def player_file(root):
    """The key=value lines of the player.txt in root, as a dict ({} if there is none)."""
    out = {}
    try:
        with open(os.path.join(root or '', 'player.txt'), encoding='utf-8-sig') as f:
            for line in f:
                k, eq, v = line.strip().partition('=')
                if eq and not k.startswith('#'):
                    out[k.strip()] = v.strip().strip('"')
    except OSError:
        pass
    return out


def _weeping(root):
    pl = player_file(root)
    pack = pl.get('env.TOTK_ROMFS_PACK')
    index = os.path.join(os.path.dirname(pack), 'romfs-index.json') if pack else None
    if not (pack and os.path.isfile(pack) and os.path.isfile(index)) or not os.path.isfile(os.path.join(root, 'totk.exe')):
        return None
    data = os.path.join(os.environ.get('APPDATA', ''), 'nxrecomp', 'TotK-engine', 'userdata')
    overlay = pl.get('overlay')
    return dict(WEEPING, pack=pack, index=index, overlay=overlay if overlay and os.path.isdir(overlay) else None,
                save=(os.path.join(data, 'save'),), cache=(os.path.join(data, 'cache0'),))


# The recomp's own settings, totk.ini beside its program: "key = value" lines in any section, a key in any case, with or
# without totk_ before it, its last line with a value the one that counts, a value in double quotes or not, # and ; for comments
# (its setup reads the file so, "as runtime/cfg.c": build-kit/installer/ini.py, 2026-12-24). {file: ((time, size), {key: value})},
# read again when the file changes.
_INI = {}


def ini_value(root, key):
    """What the recomp's totk.ini in root sets key to, or None where it does not (the recomp's own default then holds)."""
    p = os.path.join(root or '', 'totk.ini')
    try:
        st = os.stat(p)
        stamp = (st.st_mtime_ns, st.st_size)
        if _INI.get(p, (None,))[0] != stamp:
            with open(p, encoding='utf-8-sig', errors='replace') as f:
                pairs = [line.partition('=') for line in f]          # (a comment's key has its # or ; in it: never asked for)
            got = {}
            for k, _, v in pairs:
                v = v.strip()
                v = v[1:-1] if len(v) > 1 and v[0] == v[-1] == '"' else v
                if v:
                    got[k.strip().lower().removeprefix('totk_')] = v
            _INI[p] = (stamp, got)
    except OSError:
        return None
    return _INI[p][1].get(key)


def _of_profile(root, parts):
    """The folder parts names (of GAMES: 'profile' and a folder in it) in the profile the recomp in root plays with. Since
    0.5.4 it keeps up to four players' saves apart (its menu: Game, Save profile): the one chosen is written into
    totk.ini as profile_dir (profile for Player 1, profile/player-2 to profile/player-4; the words in its program,
    2026-12-23) and the game starts again with it. (A folder given to one run alone, by --profile or TOTK_PROFILE_DIR, is
    not seen here: Game setup's Change... chooses its saves.)"""
    chosen = ini_value(root, 'profile_dir')
    if chosen and parts[0] == 'profile':
        return os.path.join(os.path.normpath(os.path.join(root or '', chosen)), *parts[1:])
    return os.path.join(root or '', *parts)


# What the recomp's setup leaves in a game folder. An early release was unpacked into the game's folder itself
# (TotK-Setup.exe and installer/ beside totk.exe); a setup run from a folder of its own leaves the record of what it built
# (totk-install.json, in every folder seen since 0.2.8), and since 0.5.0 a copy of itself in build-kit/.
SETUP_EXE = 'TotK-Setup.exe'
SETUP_MARKS = (SETUP_EXE, 'installer', 'totk-install.json', os.path.join('build-kit', 'installer'))


def made_by_setup(folder):
    """Whether folder is a game that valentderah's totk-pc-recomp's setup made (health.is_official)."""
    return bool(folder) and any(os.path.exists(os.path.join(folder, x)) for x in SETUP_MARKS)


def is_romfs(base):
    """Whether base is a folder of the game's files: the recomp's packed romfs (romfs.bin with index.json) or loose
    files (Pack/ZsDic.pack.zs). The one test of it (game_of and the games set up by hand used two copies)."""
    return (os.path.isfile(os.path.join(base, 'index.json')) and os.path.isfile(os.path.join(base, 'romfs.bin'))) \
        or os.path.isfile(os.path.join(base, 'Pack', 'ZsDic.pack.zs'))


def game_of(root):
    """Which of GAMES (or Weeping of the Empire, with the paths its player.txt gives) the folder root holds (its game
    files found), or None."""
    # A game the player pointed the app to comes first: a folder of loose game files has the layout of the first of GAMES too,
    # whatever program and saves it has (SkyboundTOTK: romfs/ beside SkyboundTOTK.exe, saves in user/save).
    c = _custom(root) if root else None
    if c:
        return c
    for g in GAMES:
        if is_romfs(os.path.join(root or '', g['romfs'])):
            return g
    return _weeping(root) if root else None


# ---- games the user pointed the app to by hand (the launcher's picker: totknotes.custom_setup)
#
# A recomp or version the app has no layout for is not left out: the player names where its game files and its saves are,
# and the app finds them there (the map is built from the game's files and the progress from the saves, neither of which
# depends on the version or the port). Each is an entry of config.json's "custom" list:
#   root   the folder the player chose; the game's program lives in it or below it
#   name   what the status list calls it
#   romfs  the folder of the game's files (romfs.bin and index.json, or the extracted Pack/ZsDic.pack.zs), or
#   pack, index   a packed romfs.bin and its index when that is not named index.json (as Weeping of the Empire's)
#   save   the folder the saves are under (<save>/[<user>/]slot_0N/progress.sav), users False when slots are directly in it
#   exes   the names of the game's program (found in root), which is how the running game is told from other programs
# What the live readings do on such a game is found by the signature search, as for any build the app has no layout for.
_CUSTOM = {'mtime': None, 'list': []}


def custom_games():
    """The entries of config.json's "custom" list (read again when the file changes)."""
    try:
        m = os.path.getmtime(CONFIG)
    except OSError:
        m = None
    if m != _CUSTOM['mtime']:
        lst = load_config().get('custom')
        _CUSTOM.update(mtime=m, list=[e for e in lst if isinstance(e, dict) and e.get('root')] if isinstance(lst, list) else [])
    return _CUSTOM['list']


def _within(path, root):
    try:
        a, b = (os.path.normcase(os.path.abspath(x)) for x in (path, root))
        return os.path.commonpath([a, b]) == b
    except ValueError:
        return False


def _romfs_ok(e):
    if e.get('romfs'):
        return is_romfs(e['romfs'])
    return os.path.isfile(e.get('pack') or '') and os.path.isfile(e.get('index') or '')


def _custom(root):
    """The game description (as GAMES') of a folder the player chose, or at or below one, if its game files are still there."""
    for e in custom_games():
        if _within(root, e['root']) and _romfs_ok(e):
            exes = e.get('exes') or []
            g = {'name': e.get('name') or 'Custom game', 'exe': (exes or [''])[0], 'exes': exes, 'custom': True,
                 'save': (e.get('save') or os.path.join(DATA, 'no-saves'),), 'cache': (os.path.join(DATA, 'custom-cache'),)}
            for k in ('romfs', 'pack', 'index'):
                if e.get(k):
                    g[k] = e[k]
            if e.get('users') is False:
                g['users'] = False
            return g
    return None


def add_custom(entry):
    """Remembers a game the player pointed the app to (replacing an earlier one for the same folder)."""
    with editing_config() as cfg:
        cfg['custom'] = [e for e in _entries(cfg) if e['root'] != entry['root']] + [entry]


def _entries(cfg):
    """config.json's "custom" list, with only the entries custom_games takes (a dict with a root): a hand-edited entry
    of another shape is dropped when the list is next written, rather than stopping the change."""
    lst = cfg.get('custom')
    return [e for e in lst if isinstance(e, dict) and e.get('root')] if isinstance(lst, list) else []


def forget_custom(root):
    """Drops the game pointed to by hand that covers root (and the chosen folder, if it is that game's)."""
    with editing_config() as cfg:
        gone = [e for e in _entries(cfg) if _within(root, e['root'])]
        cfg['custom'] = [e for e in _entries(cfg) if e not in gone]
        if any(_within(cfg.get('recomp') or '', e['root']) for e in gone):
            cfg.pop('recomp', None)
        if any(_within(cfg.get('last_game') or '', e['root']) for e in gone):
            cfg.pop('last_game', None)
    return len(gone)


def game_exes():
    """The names (lower case) of the programs the app takes for the game: those of GAMES, Weeping of the Empire, any
    game the player pointed it to, and the programs the player added by name (config.json "exes")."""
    names = {g['exe'].lower() for g in GAMES} | {WEEPING['exe']}
    for e in custom_games():
        names.update(x.lower() for x in e.get('exes') or [])
    names.update(str(x).lower() for x in load_config().get('exes', []))
    return names


def add_program(name, remove=False):
    """Adds (or removes) a program name the player says is the game; the names are kept in config.json. A bare file name
    ending in .exe, else ValueError."""
    name = (name or '').strip()
    if not re.fullmatch(r'[\w .()\-]{1,100}\.exe', name, re.I):
        raise ValueError('A program name ends in .exe (for example MyGame.exe)')
    with editing_config() as cfg:
        lst = [x for x in cfg.get('exes') or [] if str(x).lower() != name.lower()]
        cfg['exes'] = lst if remove else lst + [name]


_PIDS = {'t': 0.0, 'v': []}


def game_pids():
    """(by name, by folder): the pids of the running programs the app takes for the game by their names (game_exes), and
    those found by where their program lives: under a folder the app knows the game by (one pointed to by hand, the
    chosen one, the one that ran last), as a launcher that starts the game under another name would. The folder search
    asks Windows for the path of every program, so it is repeated every few seconds only; the app's own programs are
    left out."""
    import memprobe as mp
    names, procs = game_exes(), mp.processes()
    by_name = [p for p, n in procs if n in names]
    now = time.time()
    if now - _PIDS['t'] > 6.0:
        cfg = load_config()
        roots = [e['root'] for e in custom_games()] + [r for r in (cfg.get('recomp'), cfg.get('last_game')) if r]
        found = []
        for pid, n in procs:
            if pid == os.getpid() or n in names or n.startswith('python') or n.startswith('totk notes'):
                continue
            exe = mp.exe_path(pid)
            if exe and any(_within(exe, r) for r in roots):
                found.append(pid)
        _PIDS.update(t=now, v=found)
    alive = {p for p, _ in procs}
    return by_name, [p for p in _PIDS['v'] if p in alive and p not in by_name]


def _walk(path, depth, limit=4000):
    """(folder, its names) for path and the folders under it, breadth first, to depth levels down."""
    queue, seen = [(path, 0)], 0
    while queue and seen < limit:
        d, n = queue.pop(0)
        try:
            names = os.listdir(d)
        except OSError:
            continue
        seen += 1
        yield d, names
        if n < depth:
            queue.extend((os.path.join(d, a), n + 1) for a in sorted(names)
                         if not a.startswith('.') and os.path.isdir(os.path.join(d, a)))


def find_romfs(path, depth=4):
    """{'romfs': folder} or {'pack': file, 'index': file} for the game's files in or under path (the nearest), or None."""
    for d, names in _walk(path, depth):
        low = {n.lower() for n in names}
        if 'romfs.bin' in low and 'index.json' in low:
            return {'romfs': d}
        if 'romfs.bin' in low and 'romfs-index.json' in low:
            return {'pack': os.path.join(d, 'romfs.bin'), 'index': os.path.join(d, 'romfs-index.json')}
        if os.path.isfile(os.path.join(d, 'Pack', 'ZsDic.pack.zs')):
            return {'romfs': d}
    return None


def find_saves(path, depth=5):
    """{'save': folder, 'users': False or None} for the saves in or under path (a folder with slot_0N\\progress.sav in
    it, or a user folder of them: the folder named 'save' holds the slots itself, any other is a user's), or None."""
    for d, names in _walk(path, depth):
        for n in sorted(names):
            if n.lower().startswith('slot_0') and os.path.isfile(os.path.join(d, n, 'progress.sav')):
                if os.path.basename(d).lower() in ('save', 'saves'):
                    return {'save': d, 'users': False}
                return {'save': os.path.dirname(d), 'users': None}
    return None


def find_exes(path):
    """The names of the programs (.exe) in path, else in the folders just under it, but for installers, launchers and
    the like: the game's program is among them."""
    skip = ('unins', 'setup', 'launcher', 'crash', 'update', 'redist', 'vc_', 'dxsetup', 'install')
    for depth in (0, 1):
        out = []
        for d, names in _walk(path, depth):
            out += [n for n in names if n.lower().endswith('.exe') and not any(s in n.lower() for s in skip)]
        if out:
            return sorted(set(out))
    return []


def _names(path):
    """The names in the folder path, in order; none where it cannot be looked into (that folder alone is then passed over)."""
    try:
        return sorted(os.listdir(path))
    except OSError:
        return []


def has_program(root):
    """Whether the game in root has its program there: game files alone may be another recomp's that only looks the same, or a
    copy. A game the player pointed to by hand has been asked about already (its program may be a folder further in)."""
    g = game_of(root)
    return bool(g) and (bool(g.get('custom')) or os.path.isfile(os.path.join(root, g['exe'])))


def _games_of(path):
    """The games that path is the folder of: path itself; else the one in its folder called game, which is where RecompLauncher
    has the recomp's setup put it; else those one deeper there (Weeping of the Empire's own setup keeps its program in
    game\\<its date and commit>, so there may be an older one beside it)."""
    if game_of(path):
        return [path]
    if not os.path.isdir(os.path.join(path, 'game')):       # (asked for by name: listing each folder of a big one took 2.4 s)
        return []
    # (spelled as it is on the disk: the app's data are built again for a folder spelled another way, firstrun.plan)
    sub = os.path.join(path, next((a for a in _names(path) if a.lower() == 'game'), 'game'))
    return [sub] if game_of(sub) else [d for d in (os.path.join(sub, b) for b in _names(sub)) if game_of(d)]


def find_games(path):
    """The games that a folder the player names may stand for: those it is the folder of (_games_of), whatever copies lie beside
    them (backup\\); else those of the folders just under it, by name: a launcher's library, or any folder of games. Several
    mean that only the player can say which: until 2026-12-24 the first by name was taken, which in a library of many
    games was whichever came first. Game files without their program count only where there is nothing else."""
    if not path or not os.path.isdir(path):
        return []
    under = (os.path.join(path, a) for a in _names(path))
    found = _games_of(path) or [g for d in under if os.path.isdir(d) for g in _games_of(d)]
    return [g for g in found if has_program(g)] or found


def game_at(path):
    """The game folder path names: itself for as long as its game files are there, else the one now inside it, where a recomp's
    folder that held the game holds it in a folder of its own today (RecompLauncher's game/: the player's own folder after
    0.5.4, 2026-12-23). None when there is none inside it either, or several, or game files without their program (gamesetup asks)."""
    if not path or is_recomp(path):
        return path or None
    found = find_games(path)
    return found[0] if len(found) == 1 and has_program(found[0]) else None


def save_files(root):
    """The progress.sav of every save slot of root's game (<save folder>/[<user>/]slot_0N/progress.sav), sorted."""
    g = game_of(root) or GAMES[0]
    base = save_root(root)
    over = saves_override(root)
    pat = ('slot_0*',) if (over['users'] is False if over else g.get('users') is False) else ('*', 'slot_0*')
    return sorted(glob.glob(os.path.join(base, *pat, 'progress.sav')))


def is_recomp(root):
    """Whether root holds a native TotK build's game files (GAMES: packed as romfs.bin with index.json, or extracted)."""
    return game_of(root) is not None


def save_root(root):
    """The folder of root's game's saves (<user>/slot_0N/progress.sav under it)."""
    over = saves_override(root)
    if over:
        return over['save']
    g = game_of(root) or GAMES[0]
    return _of_profile(root, g['save'])


# The saves folder the player chose for a game folder (the panel's Game setup: Saves, Change...), kept in config.json's
# "saves": {game folder: {"save": the folder, "users": False when slot_0N is directly in it}}. Only for a folder that still
# holds saves; the automatic place (the game's own layout, GAMES) is used when none is chosen or it is gone. A game that has
# moved (game_at) begins with the automatic place: its new folder's own settings say where its saves are (_of_profile).
def _same(a, b):
    return os.path.normcase(os.path.abspath(a or '')) == os.path.normcase(os.path.abspath(b or ''))


def saves_override(root):
    if not root:
        return None
    for k, v in (load_config().get('saves') or {}).items():
        if _same(k, root) and isinstance(v, dict) and v.get('save') and os.path.isdir(v['save']):
            return {'save': v['save'], 'users': v.get('users')}
    return None


def chosen_saves(path):
    """find_saves for a folder the player chose as the saves': the folder itself when the slots are directly in it, whatever it is
    called (find_saves takes a folder not named save or saves for a user's and gives its parent, whose other folders' slots would be
    mixed in: a backup folder's neighbours), else what is under it."""
    try:
        if any(n.lower().startswith('slot_0') and os.path.isfile(os.path.join(path, n, 'progress.sav')) for n in os.listdir(path)):
            return {'save': path, 'users': False}
    except OSError:
        return None
    return find_saves(path)


def set_saves(root, found):
    """Remembers where the saves of the game in root are (found: find_saves' answer for the folder the player chose)."""
    with editing_config() as cfg:
        cfg['saves'] = {k: v for k, v in (cfg.get('saves') or {}).items() if not _same(k, root)}
        cfg['saves'][root] = {'save': found['save'], 'users': found.get('users')}


def clear_saves(root):
    with editing_config() as cfg:
        had = any(_same(k, root) for k in (cfg.get('saves') or {}))
        cfg['saves'] = {k: v for k, v in (cfg.get('saves') or {}).items() if not _same(k, root)}
    return had


def cache_root(root):
    g = game_of(root) or GAMES[0]
    return _of_profile(root, g['cache'])


# The recomp's folder: TOTK_RECOMP, else the one chosen on first run (config.json), or where its game is now (game_at).
RECOMP = os.environ.get('TOTK_RECOMP') or load_config().get('recomp') or ''
RECOMP = game_at(RECOMP) or RECOMP


# ---- the recomp's RomFS

_REV = re.compile(r'\.Product\.\d+\.')


def _files_under(base):
    """(its path under base with forward slashes, its full path, its size) of every file under base.

    From the folders' own listings (os.scandir), which on Windows carry each file's size: os.walk with os.path.getsize
    and os.path.relpath asked Windows about every file again and worked each path out from its parts, 24 s for the
    304,207 loose game files of SkyboundTOTK at every start of the app (2026-11-13; the listings alone take about
    a second). Folders reached through a link or a junction are not gone into, as os.walk does not (one that leads
    back up would never end)."""
    todo = [(base, '')]
    while todo:
        folder, rel = todo.pop()
        try:
            entries = os.scandir(folder)
        except OSError:
            continue
        with entries:
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False):
                        if not (e.is_symlink() or getattr(e, 'is_junction', lambda: False)()):
                            todo.append((e.path, rel + e.name + '/'))
                    elif e.is_file():
                        yield rel + e.name, e.path, e.stat().st_size
                except OSError:
                    continue

class RomFS:
    """The game's files under <recomp>/romfs: packed (romfs.bin and its index.json, as totk-pc-recomp keeps them) or
    extracted to plain files. Files in <recomp>/romfs-patches replace their originals, as they do for the game."""

    def __init__(self, root=None):
        root = root or RECOMP
        g = game_of(root) or GAMES[0]
        # (Weeping of the Empire names its packed files; the others keep them under <folder>/<romfs>/.)
        base = os.path.join(root, g['romfs']) if 'romfs' in g else os.path.dirname(g['pack'])
        self.lock = threading.Lock()
        self.bin = None
        index = g.get('index') or os.path.join(base, 'index.json')
        if os.path.isfile(index):
            with open(index, encoding='utf-8') as f:
                self.files = {e['path']: (e['offset'], e['size']) for e in json.load(f)['files']}
            self.bin = open(g.get('pack') or os.path.join(base, 'romfs.bin'), 'rb')
        else:
            self.files = {rel: (full, size) for rel, full, size in _files_under(base)}
        self.patches = {}
        # The recomp's romfs-patches (and Weeping of the Empire's overlay, its fixes to the game's files).
        for pdir in (os.path.join(root, 'romfs-patches'), g.get('overlay')):
            for rel, full, size in _files_under(pdir) if pdir else ():
                if rel != 'manifest.tsv':
                    self.patches[rel] = full
                    self.files.setdefault(rel, (full, size))
        self._dicts = None
        # The game's files are named by the revision of their data (GameData/GameDataList.Product.<n>.byml.zs: 140 in
        # TotK 1.4.x, 100 in 1.0.0; Mals/USen.Product.142.sarc.zs in 1.4.3), and the code asks for 1.4.3's names: a name
        # that is not there is looked for with another revision number (the revision of each file kind is the game's).
        self._revs = {}
        for p in self.files:
            if '.Product.' in p:
                self._revs.setdefault(_REV.sub('.Product.N.', p), p)

    _SHARED, _SHARED_LOCK = {}, threading.Lock()

    @classmethod
    def shared(cls, root=None):
        """One RomFS per game folder for the whole app (its reads are thread-safe). Each made its own before: the map
        tiles', the loading screen's, the places' and the area grid's, each parsing the 300,000-entry index (about
        100 MB while it is read, and 130 MB kept per copy; measured 2026-11-17)."""
        key = os.path.normcase(os.path.abspath(root or RECOMP or '.'))
        with cls._SHARED_LOCK:
            r = cls._SHARED.get(key)
            if r is None:
                r = cls._SHARED[key] = cls(root)
            return r

    def raw(self, path):
        if path not in self.files and '.Product.' in path:
            path = self._revs.get(_REV.sub('.Product.N.', path), path)
        if path in self.patches:
            with open(self.patches[path], 'rb') as f:
                return f.read()
        off, size = self.files[path]
        if isinstance(off, str):
            with open(off, 'rb') as f:
                return f.read()
        with self.lock:
            self.bin.seek(off)
            return self.bin.read(size)

    def find(self, prefix='', suffix=''):
        return sorted(p for p in self.files if p.startswith(prefix) and p.endswith(suffix))

    def _load_dicts(self):
        pack = sarc_files(zstd.decompress(self.raw('Pack/ZsDic.pack.zs')))
        self._dicts = {name: zstd.ZstdDict(data) for name, data in pack.items()}

    def read(self, path):
        """File contents, decompressed when the name ends in .zs."""
        data = self.raw(path)
        if not path.endswith('.zs'):
            return data
        if self._dicts is None:
            self._load_dicts()
        if path.endswith('.bcett.byml.zs'):
            d = self._dicts['bcett.byml.zsdic']
        elif path.endswith('.pack.zs'):
            d = self._dicts['pack.zsdic']
        else:
            d = self._dicts['zs.zsdic']
        return zstd.decompress(data, zstd_dict=d)


# ---- SARC

def sarc_files(data):
    assert data[:4] == b'SARC', data[:4]
    hdr_size, bom = struct.unpack_from('<HH', data, 4)
    assert bom == 0xFEFF, 'big-endian SARC not supported'
    data_off = struct.unpack_from('<I', data, 0xC)[0]
    sfat = hdr_size
    assert data[sfat:sfat + 4] == b'SFAT'
    sfat_hdr, count = struct.unpack_from('<HH', data, sfat + 4)
    nodes = sfat + sfat_hdr
    sfnt = nodes + count * 16
    assert data[sfnt:sfnt + 4] == b'SFNT'
    names = sfnt + struct.unpack_from('<H', data, sfnt + 4)[0]
    out = {}
    for i in range(count):
        _, attr, start, end = struct.unpack_from('<IIII', data, nodes + i * 16)
        if attr & 0x01000000:
            n = names + (attr & 0xFFFFFF) * 4
            name = data[n:data.index(b'\0', n)].decode('utf-8')
        else:
            name = f'{i:04}'
        out[name] = data[data_off + start:data_off + end]
    return out


# ---- BYML (either byte order, versions 2-7)

class Byml:
    def __init__(self, data):
        assert data[:2] in (b'YB', b'BY'), data[:2]
        self.d = data
        self.e = '<' if data[:2] == b'YB' else '>'
        self.bo = 'little' if self.e == '<' else 'big'
        self.version, keys, strs, root = struct.unpack_from(self.e + 'HIII', data, 2)
        self.keys = self._strtab(keys) if keys else []
        self.strs = self._strtab(strs) if strs else []
        self.root = self._node(data[root], root) if root else None

    def _strtab(self, off):
        d = self.d
        assert d[off] == 0xC2
        n = int.from_bytes(d[off + 1:off + 4], self.bo)
        out = []
        for i in range(n):
            s = off + struct.unpack_from(self.e + 'I', d, off + 4 + 4 * i)[0]
            out.append(d[s:d.index(b'\0', s)].decode('utf-8'))
        return out

    def _value(self, t, raw):
        """A node of type t whose 4-byte slot holds raw."""
        d = self.d
        if t == 0xA0: return self.strs[raw]
        if t == 0xA1:
            n = struct.unpack_from(self.e + 'I', d, raw)[0]
            return bytes(d[raw + 4:raw + 4 + n])
        if t == 0xA2:
            n, _align = struct.unpack_from(self.e + 'II', d, raw)
            return bytes(d[raw + 8:raw + 8 + n])
        if t in (0xC0, 0xC1, 0x20, 0x21): return self._node(t, raw)
        if t == 0xD0: return bool(raw)
        if t == 0xD1: return struct.unpack('<i', struct.pack('<I', raw))[0]
        if t == 0xD2: return struct.unpack('<f', struct.pack('<I', raw))[0]
        if t == 0xD3: return raw
        if t == 0xD4: return struct.unpack_from(self.e + 'q', d, raw)[0]
        if t == 0xD5: return struct.unpack_from(self.e + 'Q', d, raw)[0]
        if t == 0xD6: return struct.unpack_from(self.e + 'd', d, raw)[0]
        if t == 0xFF: return None
        raise ValueError(f'BYML node type {t:#x}')

    def _node(self, t, off):
        d = self.d
        assert d[off] == t, (hex(d[off]), hex(t), off)
        n = int.from_bytes(d[off + 1:off + 4], self.bo)
        if t == 0xC0:
            types = d[off + 4:off + 4 + n]
            vals = off + 4 + ((n + 3) & ~3)
            return [self._value(types[i], struct.unpack_from(self.e + 'I', d, vals + 4 * i)[0]) for i in range(n)]
        if t == 0xC1:
            out = {}
            for i in range(n):
                e = off + 4 + 8 * i
                k = int.from_bytes(d[e:e + 3], self.bo)
                out[self.keys[k]] = self._value(d[e + 3], struct.unpack_from(self.e + 'I', d, e + 4)[0])
            return out
        if t in (0x20, 0x21):
            # Hash dicts: n (key, value) pairs then n type bytes. 0x20 has 32-bit keys, 0x21 64-bit keys.
            ks = 4 if t == 0x20 else 8
            es = ks + 4
            types = off + 4 + es * n
            out = {}
            for i in range(n):
                e = off + 4 + es * i
                k = int.from_bytes(d[e:e + ks], self.bo)
                out[k] = self._value(d[types + i], struct.unpack_from(self.e + 'I', d, e + ks)[0])
            return out
        raise ValueError(f'BYML container type {t:#x}')


def byml(data):
    return Byml(data).root


# ---- MSBT (game text, UTF-16LE)

def msbt(data):
    """{label: text} of an MSBT file, with control tags (0x0E ... / 0x0F ...) removed."""
    assert data[:8] == b'MsgStdBn', data[:8]
    assert data[8:10] == b'\xff\xfe', 'big-endian MSBT not supported'
    nsec = struct.unpack_from('<H', data, 0x0E)[0]
    off = 0x20
    labels, texts = {}, []
    for _ in range(nsec):
        magic = data[off:off + 4]
        size = struct.unpack_from('<I', data, off + 4)[0]
        body = off + 0x10
        if magic == b'LBL1':
            nb = struct.unpack_from('<I', data, body)[0]
            for b in range(nb):
                count, boff = struct.unpack_from('<II', data, body + 4 + 8 * b)
                p = body + boff
                for _ in range(count):
                    n = data[p]
                    name = data[p + 1:p + 1 + n].decode('utf-8')
                    labels[name] = struct.unpack_from('<I', data, p + 1 + n)[0]
                    p += 1 + n + 4
        elif magic == b'TXT2':
            n = struct.unpack_from('<I', data, body)[0]
            offs = [struct.unpack_from('<I', data, body + 4 + 4 * i)[0] for i in range(n)] + [size]
            for i in range(n):
                texts.append(_msbt_text(data[body + offs[i]:body + offs[i + 1]]))
        off = body + ((size + 15) & ~15)
    return {name: texts[i] for name, i in labels.items() if i < len(texts)}


def _msbt_text(raw):
    out, i = [], 0
    while i + 1 < len(raw):
        c = struct.unpack_from('<H', raw, i)[0]
        if c == 0:
            break
        if c == 0x0E:       # tag: group, type, parameter size, parameters
            size = struct.unpack_from('<H', raw, i + 6)[0]
            i += 8 + size
            continue
        if c == 0x0F:       # closing tag: group, type
            i += 6
            continue
        out.append(chr(c))
        i += 2
    return ''.join(out)


# ---- names

def murmur3_32(data, seed=0):
    """MurmurHash3 x86 32-bit: the hash TotK keys GameData fields with."""
    if isinstance(data, str):
        data = data.encode('utf-8')
    c1, c2, h, n = 0xCC9E2D51, 0x1B873593, seed, len(data)
    for i in range(0, n - n % 4, 4):
        k = int.from_bytes(data[i:i + 4], 'little')
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        h ^= (k * c2) & 0xFFFFFFFF
        h = ((h << 13) | (h >> 19)) & 0xFFFFFFFF
        h = (h * 5 + 0xE6546B64) & 0xFFFFFFFF
    tail = data[n - n % 4:]
    if tail:
        k = int.from_bytes(tail, 'little')
        k = (k * c1) & 0xFFFFFFFF
        k = ((k << 15) | (k >> 17)) & 0xFFFFFFFF
        h ^= (k * c2) & 0xFFFFFFFF
    h ^= n
    h ^= h >> 16
    h = (h * 0x85EBCA6B) & 0xFFFFFFFF
    h ^= h >> 13
    h = (h * 0xC2B2AE35) & 0xFFFFFFFF
    return h ^ (h >> 16)
