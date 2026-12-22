"""The Game setup panel's answers and the report (Status tab, Copy report): which game runs, its folders
and programs, the saves chosen by hand, and everything the report carries to find a problem's cause."""
import os
import platform
import sys
import threading
import time
import totkfmt as t        # noqa: E402
import firstrun                     # noqa: E402
import appstate  # noqa: E402
import health  # noqa: E402
import livedata  # noqa: E402
import livegame  # noqa: E402


_SETUP_LOCK = threading.Lock()


def game_info():
    """What the panel's settings show: the game the app is using and where its data and saves are."""
    folder = appstate.game_root()
    g = t.game_of(folder) or {}
    romfs = os.path.join(folder, g['romfs']) if g.get('romfs') else g.get('pack')
    return {'name': g.get('name') or 'No game found', 'folder': folder, 'romfs': romfs, 'save': t.save_root(folder),
            'saves': len(t.save_files(folder)), 'exes': g.get('exes') or ([g['exe']] if g.get('exe') else []),
            'custom': bool(g.get('custom')), 'known': [x['name'] for x in t.GAMES] + [t.WEEPING['name']],
            'savesByHand': t.saves_override(folder) is not None,
            'running': livegame.LIVE.proc is not None, 'extra': t.load_config().get('exes', []), 'processes': running_programs(),
            'software': bool(t.load_config().get('software_drawing')),
            }


def game_hardware():
    '''The Game setup's "Use the graphics card again": drawing without it (totknotes.py, chosen where WebGL2 did not
    start) is turned off from the next start, as after a driver update.'''
    with t.editing_config() as cfg:
        had = bool(cfg.pop('software_drawing', None))
    return {'ok': had, 'note': 'Close TotK Notes and open it again to draw with the graphics card.' if had else ''}


def running_programs():
    '''The names of the running programs a player could mean by "the game": those not in Windows' own folder, once each.'''
    import memprobe as mp
    win = os.path.normcase(os.environ.get('SystemRoot', r'C:\Windows'))
    out = set()
    for pid, n in mp.processes():
        exe = mp.exe_path(pid)
        if exe and not os.path.normcase(exe).startswith(win):
            out.add(os.path.basename(exe))
    return sorted(out, key=str.lower)


def game_program(req):
    '''The settings' "Game program": adds or removes a program name the app takes for the game.'''
    t.add_program(req.get('name'), bool(req.get('remove')))
    return {'ok': True, 'extra': t.load_config().get('exes', [])}


def played_report(st):
    """The report's lines on the save the game plays: the slot shown and how it is known, and the evidence of the last
    match (savestate.SaveState.match_slot): the slot the game names, its play time, and each slot whose flags matched,
    with what the pick weighed (pick_slot), so that a wrong slot can be told from a report alone."""
    if st is None or livegame.LIVE.proc is None:
        return []

    def when(x):
        return time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(x)) if x else 'unknown'
    out = [f"save the game plays: slot {getattr(st, 'played', None)} ({getattr(st, 'played_how', None) or 'not known'})"]
    info = getattr(st, 'match_info', None)
    if info:
        out.append(f"  last match at {when(info['at'])}: slot {info['slot']} ({info['how']}"
                   + (f", {info['why']}" if info.get('why') else '') + "); the game names slot "
                   f"{info['named']}; its play time {info['play']}; "
                   + ('at the first sight of the game' if info['load_age'] is None else f"{info['load_age']:.0f} s after a load")
                   + f"; the game started {when(info['started'])}")
        for c in info['cands']:
            mine = ', by this run of the game' if info['started'] and c['mtime'] >= info['started'] else ''
            path = {True: 'goes on from it', False: 'another branch'}.get(c['on'], 'not known')
            if c.get('dist') is not None:
                path += f" ({c['dist']} points on)"
            out.append(f"  slot {c['slot']}: {c['off']} flags differ, play time {c['play']}, written {when(c['mtime'])}"
                       f"{mine}; Hero's Path: {path}")
    return out


def game_report():
    '''A text for the player to send when the app cannot read their game: what the app knows of it and of the running
    program (no paths outside the game's folders, no names of the player's).'''
    import memprobe as mp
    import applog
    import autolayout
    lines = ['TotK Notes report', time.strftime('%Y-%m-%d %H:%M:%S'),
             f'app version: {applog.version()} (data version {firstrun.VERSION}, layout search version {autolayout.VERSION}; '
             f'Python {sys.version.split()[0]}, Windows {platform.version()})']
    info = game_info()
    lines += [f"game: {info['name']}", f"folder: {info['folder']}", f"data: {info['romfs']}",
              f"saves: {info['save']} ({info['saves']} found)", f"programs: {', '.join(info['exes']) or 'none'}",
              f"added programs: {', '.join(info['extra']) or 'none'}"]
    stamp = firstrun.stamp()
    lines.append(f"app data: built by version {stamp.get('version')} (this app builds {firstrun.VERSION})"
                 + ''.join(f'; {k}: {v}' for k, v in (stamp.get('notes') or {}).items()))
    if appstate.SETUP is not None and (appstate.SETUP.error or not appstate.SETUP.done):
        # The first run's state while the setup page is up: the step it is at, or how it stopped.
        lines.append(f"setup: step {appstate.SETUP.step} of {len(firstrun.STEPS)} ({appstate.SETUP.name}); "
                     + (f'stopped: {appstate.SETUP.error}' if appstate.SETUP.error else 'running'))
    names, folders = t.game_pids()
    lines.append(f'running by name: {len(names)}; by folder: {len(folders)}')
    for pid in names + folders:
        lines.append(f'  pid {pid}: {mp.exe_path(pid)}')
        try:
            proc = mp.Proc(pid)
        except OSError:
            lines.append('    could not be opened (another user, or run as administrator)')
            continue
        try:
            import gamecode
            reader, base = gamecode.attach(proc)
            lines.append(f"    main module: {hex(base) if base is not None else 'not found at the addresses the app knows'}"
                         + (f' (in a memory window at {hex(reader.start)})' if isinstance(reader, mp.GuestProc) else ''))
            big = sorted((r for r in proc.regions(0, 1 << 47, set(range(0x200))) if r[1] >= 1 << 26), key=lambda r: r[0])
            lines.append('    big memory blocks (address, MB): ' + ', '.join(f'{hex(b)} {s >> 20}' for b, s, _ in big[:12]))
        finally:
            mp.k32.CloseHandle(proc.h)
    lines.append(f'attached: {livegame.LIVE.proc is not None}; build: {livegame.LIVE.build or livegame.LIVE.found}; blocked: {bool(livegame.LIVE.blocked)}')
    if livegame.LIVE.proc is not None:
        lines.append('version: ' + ("official (valentderah's totk-pc-recomp, game 1.4.3)" if health.is_official() else 'experimental'))
        rv = health.recomp_version(livegame.LIVE.folder) if livegame.LIVE.folder else None
        lines.append("recomp's own version file: " + (rv or "none"))
    if livegame.LIVE.loading is not None:
        lines += livegame.LIVE.loading.report()
        with livegame.LIVE_LOCK:
            lines += livedata.stamp_box_report()
    if livegame.LIVE.places is not None:
        lines += livegame.LIVE.places.report()
    if livegame.LIVE.areagrid is not None:
        lines += livegame.LIVE.areagrid.report()
    if livegame.LIVE.frametime is not None:
        lines += livegame.LIVE.frametime.report()
    auto = livegame.LIVE.auto
    if auto:
        # The layout the app worked out for a build it has no table for: what a row of builds.py would hold.
        lines.append(f"layout worked out by the app: build id {auto['build']}; state {auto['state']}; "
                     f"searches {auto['runs']}; other words taken: {', '.join(sorted(auto['switched'])) or 'none'}")
        lay = auto['layout']

        def hexed(x):
            if isinstance(x, (list, tuple)):
                return '[' + ', '.join(hexed(y) for y in x) + ']'
            return hex(x) if isinstance(x, int) and not isinstance(x, bool) else str(x)
        if lay:
            lines.append(f"  found: {', '.join(lay['found']) or 'nothing'}")
            lines += [f'  {k}: {hexed(v)}' for k, v in lay['profile'].items()]
    h = health._try('health', health.live_health, None)
    if (h or {}).get('guide'):
        lines.append("experimental version's steps (ok: done now, earlier: done in an earlier session, todo, off: cannot be done):")
        lines += [f"  {s['state']:7} {s['label']}" + (" (optional)" if s['optional'] else '') + (f": {s['note']}" if s['note'] else '')
                  for s in h['guide']]
    for r in (h or {}).get('rows', []):
        lines.append(f"  {r['state']:5} {r['label']}: {r['note']}")
    lines += played_report(appstate.STATE)
    # Fast travel the app made itself (fasttravel.py): whether it is on offer and every attempt of this run, which
    # is what a problem with it has to be findable from (docs/RESEARCH.md).
    try:
        import fasttravel
        ft = fasttravel.report()
        lines.append('fast travel from the map: ' + ('on offer' if not ft['why_not'] else 'not on offer (%s)' % ft['why_not']))
        two = ft.get('globals')
        lines.append(f"  places the game knows: {ft['names']}; the two words it borrows: "
                     + (', '.join(hex(v) for v in two) if two else ft.get('globals_why', '-')))
        for a in ft['attempts']:
            # (the reason code as the app gave it, not the player's sentence: several codes share one sentence)
            what = ('went through' + ('' if a.get('ms') is None else ' in %.1f ms' % a['ms'])) if a['ok']                 else 'refused: ' + (a.get('code') or a.get('why') or '?')
            lines.append('  %s pid %s %-12s %-22s %s%s' % (
                time.strftime('%H:%M:%S', time.localtime(a['at'])), a.get('pid'), a.get('key') or '-',
                a.get('name') or '-', what, ' (%s)' % a['detail'] if a.get('detail') else ''))
    except Exception as e:      # noqa: BLE001 (a report must never be the thing that fails)
        lines.append(f'fast travel from the map: could not be read ({e})')
    if health._FAILED:
        # Every reading that went wrong in this run of the game, with when (it may have been once, long ago).
        lines.append('readings that failed (the last time each):')
        lines += [f"  {k}: {v[0]} ({time.strftime('%H:%M:%S', time.localtime(v[1]))})" for k, v in sorted(health._FAILED.items())]
    log = applog.tail(40)
    if log:
        lines.append(f"the log's last {len(log)} lines (log.txt in the data folder):")
        lines += [f'  {line}' for line in log]
    # (the Windows user's name is not the app's to pass on)
    return applog.scrub('\n'.join(lines))


def game_choose():
    """The settings' "Choose game folder": the folder dialog (and, for a game the app does not know, the questions about
    its files and saves: gamesetup.game_folder), then remembered. It is used the next time the app starts, since the
    map is built from one game's files."""
    if not _SETUP_LOCK.acquire(blocking=False):
        return {'ok': False, 'note': 'A folder dialog is already open.'}
    try:
        import gamesetup
        folder = gamesetup.game_folder(True)
        if folder is None:
            return {'ok': False, 'note': 'Nothing changed.'}
        with t.editing_config() as cfg:
            cfg['recomp'] = cfg['last_game'] = folder      # (the game that ran last is shown until one runs: not before the new one)
        return {'ok': True, 'folder': folder}
    finally:
        _SETUP_LOCK.release()


def game_saves(reset=False):
    """The Game setup's Saves: "Change..." asks for the folder the saves are in (slot_01\\progress.sav in it, perhaps under a
    user folder) and remembers it for the game the app is using; "Use the automatic place" forgets it. The progress polls read the
    folder each time, so it is used at once (the game folder is the one that waits for a restart)."""
    folder = appstate.game_root()
    if reset:
        had = t.clear_saves(folder)
        return {'ok': had, 'note': 'The saves are looked for in the game\'s own place again (restart the app if the progress does not change).' if had
                else 'No saves folder had been chosen.'}
    if not _SETUP_LOCK.acquire(blocking=False):
        return {'ok': False, 'note': 'A folder dialog is already open.'}
    try:
        import gamesetup
        p = gamesetup.pick_folder('Choose the folder that holds your saves (it has slot_01\\progress.sav in it, perhaps under a '
                                  'user folder)')
        if not p:
            return {'ok': False, 'note': 'Nothing changed.'}
        found = t.chosen_saves(p)
        if found is None:
            return {'ok': False, 'note': f'No save (slot_01\\progress.sav) found in {p}'}
        t.set_saves(folder, found)
        return {'ok': True, 'folder': found['save'], 'note': 'Saved. The app uses it from now on; restart it if the progress does not change.'}
    finally:
        _SETUP_LOCK.release()


def game_forget():
    """Forgets the game that was pointed to by hand (its files and saves) that the app is using."""
    n = t.forget_custom(appstate.game_root())
    return {'ok': bool(n), 'note': 'Forgotten. Restart the app to choose again.' if n else 'This game was not set up by hand.'}
