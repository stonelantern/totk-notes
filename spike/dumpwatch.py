"""Catches a one-off UI animation in the recomp's frame dump (docs/RESEARCH.md 'Tower reveal'): watches a tower's map reveal in the
running game and sets the dump's own two numbers at the right moment, so that the frames of a reveal (which plays once
per tower, 2.5 s long) are logged and dumped without guessing a frame number.

The reveal part's animation controllers (Pa_AppMapOpenEf_00's Download, Finish, SkyOpen) are matched by their pai1 bytes,
as app/loadingfade.py matches the loading screen's, among the objects reachable from the UI manager's screens (they
exist before the reveal, depth 6 to 8); the recomp's present counter is gfx_counters' first word. totk.exe's vk_dump.c
compares the frame being recorded with dump_frame and log_from on every draw (read from its disassembly, 2026-11-16):
frames from log_from up to dump_frame are written to passes.txt as text (with constant buffers under TOTK_DUMP_UBO=1;
those of logged frames are partly overwritten by later draws, the projection and world rows held), dump_frame itself
with its pictures. Both are plain globals (symbols below, from llvm-nm of totk.exe; a rebuilt totk.exe needs them
looked up again). Writing them changes the recomp's dump setting, not the game's code.

Start the game with TOTK_DUMP=999999999 TOTK_DUMP_UBO=1 TOTK_DUMP_DIR=<dir> TOTK_FPS_LIMIT=60 (the dump armed, its frame
never reached), load a save at an un-activated tower, run this, then activate the tower:

  dumpwatch.py scout OUT.json            find and log the clocks (reads only)
  dumpwatch.py arm OUT.json KEY FRAME    log from the first clock reset (or Download's start), dump when KEY's frame
                                         reaches FRAME (finish 8, skyopen 16: the dumped frame's constants say which
                                         frame it really is, up to 2 earlier)
  dumpwatch.py warp OUT.json FRAME       dump when a fast travel's loading screen icon reaches FRAME of its Warp (0-45)
  dumpwatch.py now OUT.json              dump the next whole frame (the screen the player has up)

One dump per run of the game (the dump closes its files); logging slowed the game to about 4 frames a second.
"""
import ctypes
import json
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, '..', 'app'), HERE]
import memprobe as mp
import gamecode
import loadingfade as lf
import totkfmt as t

# totk.exe symbols (llvm-nm), image base 0x140000000.
IMAGE = 0x140000000
SYM_FRAMES = 0x14f4c2d98        # gfx_counters (its first word: presents)
SYM_DUMP = 0x150662f50          # vk_dump.c dump_frame (read by vk_dump_draw / pass_end / present)
SYM_FINISHED = 0x1506631bc
SYM_LOG = 0x150662f58          # vk_dump.c log_from: frames from here to dump_frame are logged as text

ANIMS = {'download': 'Pa_AppMapOpenEf_00_Download', 'finish': 'Pa_AppMapOpenEf_00_Finish',
         'skyopen': 'Pa_AppMapOpenEf_00_SkyOpen', 'mapin': 'AppMap_00_In'}
OBJECT_BYTES = 0x120
MAX_OBJECTS, MAX_DEPTH = 150000, 9


def module_base(pid):
    psapi = ctypes.WinDLL('psapi')
    h = mp.k32.OpenProcess(0x0410, False, pid)
    mods = (ctypes.c_void_p * 1024)()
    need = ctypes.c_ulong()
    psapi.EnumProcessModulesEx(h, mods, ctypes.sizeof(mods), ctypes.byref(need), 3)
    mp.k32.CloseHandle(h)
    return mods[0]


def write_u64(pid, addr, value):
    h = mp.k32.OpenProcess(0x0008 | 0x0020 | 0x0010 | 0x0400, False, pid)     # VM_OPERATION | VM_WRITE | VM_READ | QUERY
    buf = struct.pack('<Q', value)
    n = ctypes.c_size_t()
    ok = mp.k32.WriteProcessMemory(h, ctypes.c_void_p(addr), buf, 8, ctypes.byref(n))
    mp.k32.CloseHandle(h)
    return bool(ok) and n.value == 8


def files_mode(pid, host, a_frames, a_dump, a_log, a_fin, out, pattern, limit):
    """Logs from now; dumps two frames after the first file matching `pattern` is written (the Autobuild menu's build
    pictures, Draft_NNN.png, which the game draws again when they are missing), or after `limit` seconds."""
    import glob
    start = time.time()
    before = {p: os.path.getmtime(p) for p in glob.glob(pattern)}
    fr = host.u64(a_frames)
    ok = write_u64(pid, a_log, fr + 2)
    events = [f'LOG FROM frames {fr + 2} ({ok})']
    print(events[-1], flush=True)
    target = None
    while time.time() - start < limit:
        new = [p for p in glob.glob(pattern) if os.path.getmtime(p) > before.get(p, 0)]
        if new:
            fr = host.u64(a_frames)
            target = fr + 2
            events.append(f'{time.time() - start:.2f}s {os.path.basename(new[0])} written; frames {fr}, dump_frame -> {target}')
            break
        time.sleep(0.01)
    if target is None:
        target = host.u64(a_frames) + 2
        events.append(f'no file in {limit} s; dump_frame -> {target}')
    events[-1] += f' ({write_u64(pid, a_dump, target)})'
    print(events[-1], flush=True)
    while host.read(a_fin, 1) != b'\x01':
        time.sleep(0.2)
    print('dump finished', flush=True)
    with open(out, 'w') as f:
        json.dump({'events': events}, f)


def warp_mode(proc, base, exe, host, pid, a_frames, a_dump, a_fin, out, at):
    """Dumps the frame at which the fast travel loading screen's player icon (PaLoadingFadeMapIconPlayer_00) is at
    frame `at` of its Warp (45 frames, 30 a second), read by the app's own loadingfade.Screen; no text log (logging
    slows the game to a crawl and would stretch the animation). The dumped frame's constant buffers say which frame it
    really was (the reading and the present counter are a game frame or two apart)."""
    scr = lf.Screen(proc, base, os.path.dirname(exe))
    events, start = [], time.time()
    print('waiting for a fast travel', flush=True)
    while True:
        r = scr.poll()
        w = r.get('warp') if r and r.get('on') else None
        if w is not None and w >= at:
            fr = host.u64(a_frames)
            ok = write_u64(pid, a_dump, fr + 1)
            events.append(f'{time.time() - start:.2f}s warp frame {w:.2f}; presents {fr}, dump_frame -> {fr + 1} ({ok})')
            print(events[-1], flush=True)
            break
        time.sleep(0.004)
    while host.read(a_fin, 1) != b'\x01':
        time.sleep(0.2)
    print('dump finished', flush=True)
    with open(out, 'w') as f:
        json.dump({'events': events}, f)


def main():
    mode, out = sys.argv[1], sys.argv[2]
    arm_key, arm_frame = (sys.argv[3], float(sys.argv[4])) if mode == 'arm' else (None, None)
    # (arm: an optional fifth argument names the clock whose start begins the log, e.g. mapin: the map screen's In)
    log_key = sys.argv[5] if mode == 'arm' and len(sys.argv) > 5 else None
    pid = mp.find_pid('totk.exe')
    host = mp.Proc(pid)
    proc, base = gamecode.attach(host)
    exe = mp.exe_path(pid)
    hb = module_base(pid)
    a_frames, a_dump, a_fin = hb + SYM_FRAMES - IMAGE, hb + SYM_DUMP - IMAGE, hb + SYM_FINISHED - IMAGE
    a_log = hb + SYM_LOG - IMAGE
    print('log_from', host.u64(a_log), flush=True)
    f0 = host.u64(a_frames)
    time.sleep(0.5)
    f1 = host.u64(a_frames)
    dump = host.u64(a_dump)
    print(f'exe {exe} base {hb:#x}; frames {f0} -> {f1} in 0.5 s; dump_frame {dump}', flush=True)
    # (both globals must hold what this totk.exe's dump gives them before anything is written: a rebuilt program has
    # other addresses, and a write there would land in some other global of the running game)
    if mode in ('arm', 'files', 'warp', 'now') and not (dump and dump > f1 + 100000):
        sys.exit('dump_frame is not the far-away value the game was started with: not armed')
    if mode in ('arm', 'files') and host.u64(a_log) != 0:
        sys.exit('log_from is not 0 (no TOTK_DUMP_LOG): its address may be another global in this build; not armed')
    if mode == 'files':
        return files_mode(pid, host, a_frames, a_dump, a_log, a_fin, out, sys.argv[3],
                          float(sys.argv[4]) if len(sys.argv) > 4 else 180.0)
    if mode == 'now':
        # (the screen as it is: the player has it up and says so; two presents ahead, so the frame is a whole one)
        fr = host.u64(a_frames)
        print(f'presents {fr}, dump_frame -> {fr + 2} ({write_u64(pid, a_dump, fr + 2)})', flush=True)
        while host.read(a_fin, 1) != b'\x01':
            time.sleep(0.2)
        print('dump finished', flush=True)
        return
    if mode == 'warp':
        return warp_mode(proc, base, exe, host, pid, a_frames, a_dump, a_fin, out, float(sys.argv[3]))

    files = t.sarc_files(t.RomFS(os.path.dirname(exe)).read(lf.ARCHIVE))
    secs = {k: lf.pai1_of(files[f'anim/{n}.bflan']) for k, n in ANIMS.items()}
    heads = {}
    for k, s in secs.items():
        heads.setdefault(s[:0x10], []).append(k)

    scr = lf.Screen(proc, base, os.path.dirname(exe))
    while scr.status in ('preparing', 'looking'):
        scr.poll()
        time.sleep(0.3)
    if scr.status != 'ready':
        sys.exit(f'UI manager not found: {scr.why}')
    print('UI manager found', flush=True)

    def screens():
        mgr = proc.u64(scr.var)
        table = proc.u64(mgr + lf.MGR_TABLE)
        count = struct.unpack('<I', proc.read(mgr + lf.MGR_COUNT, 4))[0]
        return mgr, list(struct.unpack(f'<{count}Q', proc.read(table, 8 * count)))

    def crawl(s, skip):
        t0 = time.perf_counter()
        order, depth, parent, found = [s], {s: 0}, {}, []
        i = 0
        while i < len(order) and len(order) < MAX_OBJECTS:
            a = order[i]
            i += 1
            data = proc.read(a, OBJECT_BYTES)
            if not data or len(data) < OBJECT_BYTES:
                continue
            q = struct.unpack_from('<Q', data, lf.CTL_ANIM)[0]
            if 0x10000 < q < 1 << 47:
                head = proc.read(q, 0x10)
                for k in heads.get(head, ()) if head else ():
                    if proc.read(q, len(secs[k])) == secs[k]:
                        found.append((k, a))
            if depth[a] >= MAX_DEPTH:
                continue
            for p in struct.unpack_from(f'<{OBJECT_BYTES // 8}Q', data):
                if 0x10000 < p < 1 << 47 and not p & 7 and p not in depth and p not in skip:
                    depth[p] = depth[a] + 1
                    parent[p] = a
                    order.append(p)
        res = []
        for k, a in found:
            chain, b = [], a
            while b != s:
                up = parent[b]
                words = struct.unpack(f'<{OBJECT_BYTES // 8}Q', proc.read(up, OBJECT_BYTES))
                chain.append(8 * words.index(b))
                b = up
            res.append({'key': k, 'ctl': a, 'path': chain[::-1], 'depth': depth[a]})
        return res, len(order), time.perf_counter() - t0

    log = {'events': [], 'samples': [], 'found': []}
    crawled, ctls, armed, logging, prev_sky = {}, [], False, False, {}
    t_start = time.perf_counter()
    last_save = 0
    try:
        while True:
            now = time.perf_counter() - t_start
            mgr, ss = screens()
            for idx, s in enumerate(ss):
                if s and crawled.get(idx) != s and not ctls:
                    crawled[idx] = s
                    skip = set(ss) | {mgr}
                    skip.discard(s)
                    res, n, dt = crawl(s, skip)
                    msg = f'{now:7.2f}s screen {idx} {s:#x}: {n} objects in {dt:.2f}s, {len(res)} controllers'
                    print(msg, flush=True)
                    log['events'].append(msg)
                    if res:
                        for r in res:
                            r['screen'] = idx
                            print('   ', r['key'], hex(r['ctl']), 'depth', r['depth'], 'path', r['path'], flush=True)
                        log['found'] += res
                        ctls = res
            if ctls:
                fr = host.u64(a_frames)
                row = {'t': round(now, 4), 'frames': fr}
                for c in ctls:
                    b = proc.read(c['ctl'] + lf.CTL_FRAME, 8)
                    f, st = struct.unpack('<fI', b) if b else (None, None)
                    row[f"{c['key']}@{c['ctl']:x}"] = [round(f, 3) if f is not None else None, st]
                    # Logging from the moment the reveal's clocks reset (SkyOpen 74 -> 0, about 2 s before Download), or
                    # from Download's start if that was missed.
                    # With a log key (mapin: the map screen's own In, which opens it before the reveal), from the moment
                    # that clock plays instead.
                    started = (c['key'] == log_key and st == 1 and prev_sky.get(c['key']) is not None
                               and f != prev_sky[c['key']]) if log_key else (
                        prev_sky.get(c['key']) is not None and prev_sky[c['key']] > 1 and f is not None and f < 1)
                    if mode == 'arm' and not logging and f is not None and (
                            started or (c['key'] == 'download' and st == 1)):
                        target = fr + 2
                        ok = write_u64(pid, a_log, target)
                        logging = True
                        msg = f'LOG FROM {now:.3f}s: {c["key"]} frame {f:.2f}, frames {fr}, log_from -> {target} ({ok})'
                        print(msg, flush=True)
                        log['events'].append(msg)
                    if f is not None:
                        prev_sky[c['key']] = f
                    if mode == 'arm' and not armed and logging and c['key'] == arm_key and f is not None and arm_frame <= f < arm_frame + 30 and st == 1:
                        target = fr + 2
                        ok = write_u64(pid, a_dump, target)
                        armed = True
                        msg = f'ARMED at {now:.3f}s: {c["key"]} frame {f:.2f}, frames {fr}, dump_frame -> {target} ({ok})'
                        print(msg, flush=True)
                        log['events'].append(msg)
                        log['armed'] = {'frames': fr, 'target': target, 'anim_frame': f}
                log['samples'].append(row)
                # A screen freed or remade: look again.
                si = ctls[0]['screen']
                if ss[si] != crawled.get(si):
                    log['events'].append(f'{now:.2f}s screen {si} changed')
                    ctls = []
                time.sleep(0.004)
            else:
                time.sleep(0.05)
            if now - last_save > 2:
                last_save = now
                with open(out, 'w') as f:
                    json.dump(log, f)
            if armed and mode == 'arm' and host.read(a_fin, 1) == b'\x01':
                print('dump finished', flush=True)
                break
    except KeyboardInterrupt:
        pass
    finally:
        with open(out, 'w') as f:
            json.dump(log, f)


main()
