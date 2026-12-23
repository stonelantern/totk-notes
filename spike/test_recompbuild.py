"""Checks how the status list's Game row and the report tell the recomp's kit from the program that runs (health.py
kit_versions, install_record, program_build, game_note and live_health's Game row; gamereport.py program_scan,
program_report and game_report; docs/RESEARCH.md "The recomp's VERSION and the program that runs"). On made-up recomp
folders laid out as totk-pc-recomp's setup leaves them (its installer's state.py, steps.py and layout.py, read
2026-12-22): VERSION at the top or in build-kit/, totk-install.json with the compile step's release, finish time (whole
seconds, UTC), length and the program's SHA-256, the release written into totk.exe after the game's version number,
and the DLLs beside it. The expected values come from those rules and this PC's folder, not from the app's constants.

  test_recompbuild.py     runs every check; exit code 1 if one fails
"""
import calendar
import contextlib
import hashlib
import json
import os
import time

from testkit import check, done, patched, scratch     # (testkit puts app/ on the path)
import appstate  # noqa: E402
import gamereport  # noqa: E402
import health  # noqa: E402
import livegame  # noqa: E402
import memprobe  # noqa: E402
import totkfmt  # noqa: E402

# This PC's main recomp (2026-12-22): totk.exe built by 0.2.8+f469c5a, whose compile step finished at this whole second
# after 303.7 s, the program written 0.15 s past it; the folder's kit since replaced by 0.5.3+63570a36 (2026-12-14).
BUILT, KIT, OTHER = '0.2.8+f469c5a', '0.5.3+63570a36', '0.4.0+7a37fc3c'
NEWER = '0.6.0+0a1b2c3d'           # a later release than any here (made up)
FINISHED = '2026-11-01T05:50:44Z'
AT = calendar.timegm(time.strptime(FINISHED, '%Y-%m-%dT%H:%M:%SZ'))
STEP = 303.7
KIT_AT = AT + 43 * 86400
PID = 4242


def day(x):
    return time.strftime('%Y-%m-%d', time.localtime(x))


def put(path, data, at):
    """Writes data (bytes or text) and gives the file the time at (a rewrite within one tick of the clock would
    otherwise keep the time the app's caches go by)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.encode('utf8'))
    os.utime(path, (at, at))


def blob(release):
    """What the recomp's build writes (build_game.py: rt_default_profile's path, rt_game_version 143 as a 32-bit word,
    rt_port_version), as in this PC's totk.exe."""
    return b'D:/Recomp Library/totk-pc-recomp/profile\x00\x00' + (143).to_bytes(4, 'little') + release.encode() + b'\x00' * 7


# Text that must not be taken for a release: versions with no commit, a commit with no version, a version not after a
# zero byte, a commit of capitals or longer than 40.
DECOYS = (b'\x00libopus 1.5.2\x00', b'\x001.4.3\x00', b'\x00https://x/+deadbeef0\x00', b'\x00v1.2.3+abcdef0\x00',
          b'\x001.2.3+ABCDEF0\x00', b'\x001.2.3+' + b'a' * 41 + b'\x00')


def program(release=BUILT, size=300_000, where=None):
    """A made-up program: bytes of every value, the decoys, and the release written at `where` (3/4 in by default)."""
    body = bytearray((bytes(range(256)) * (size // 256 + 1))[:size])
    for i, d in enumerate(DECOYS):
        body[1000 + 200 * i:1000 + 200 * i + len(d)] = d
    if release:
        b = blob(release)
        at = size * 3 // 4 if where is None else where
        body[at:at + len(b)] = b
    return bytes(body)


def record(data, release=BUILT, finished=FINISHED, seconds=STEP, **over):
    rec = {'format': 1, 'release': release, 'inputs': {},
           'steps': {'extract': {'key': '73cf', 'release': release, 'finished': finished, 'seconds': 421.3},
                     'compile': {'key': '9476', 'release': release, 'finished': finished, 'seconds': seconds,
                                 'exe_sha256': hashlib.sha256(data).hexdigest()}},
           'version': '1.4.3', 'lang': 'en-US'}
    rec.update(over)
    return json.dumps(rec, indent=1)


def recomp(tmp, name, data=None, exe_at=AT + 0.15, version=KIT, kit=None, rec=True):
    """A made-up recomp folder: (folder, its totk.exe, the program's bytes)."""
    folder = os.path.join(tmp, name)
    data = program() if data is None else data
    exe = os.path.join(folder, 'totk.exe')
    put(exe, data, exe_at)
    if version is not None:
        put(os.path.join(folder, 'VERSION'), version + '\n', KIT_AT)
    if kit is not None:
        put(os.path.join(folder, 'build-kit', 'VERSION'), kit + '\n', KIT_AT - 86400)
    if rec:
        put(os.path.join(folder, 'totk-install.json'), record(data) if rec is True else rec, AT + 540)
    put(os.path.join(folder, 'SDL3.dll'), b'S' * 2848, AT - 4000)
    put(os.path.join(folder, 'libopus-0.dll'), b'O' * 491, AT - 4000)
    put(os.path.join(folder, 'TotK-Setup.exe'), b'kit', KIT_AT)
    return folder, exe, data


def game_row(folder, exe):
    """The status list's Game row for a game running from exe in folder (live_health on a made-up sample)."""
    with contextlib.ExitStack() as s:
        s.enter_context(patched(livegame.LIVE, proc=object(), pid=PID, folder=folder, found='same'))
        s.enter_context(patched(memprobe, exe_path=lambda pid: exe if pid == PID else None))
        s.enter_context(patched(totkfmt, game_of=lambda f: totkfmt.GAMES[0] if f == folder else None))
        s.enter_context(patched(health, _FAILED={}, _HEALTH=dict(health._HEALTH, pid=PID, rows=(0.0, None), got=set(),
                                                                 sample={'pos': None, 'map': None, 'dv': None, 'vals': None})))
        rows = health.live_health()['rows']
    return next((r for r in rows if r['key'] == 'game'), {'note': 'no Game row'})


def main():
    with contextlib.ExitStack() as s:
        tmp = s.enter_context(scratch())
        # (the made-up game is experimental to the app, whose guide keeps its steps done in GUIDE_FILE)
        s.enter_context(patched(appstate, GUIDE_FILE=os.path.join(tmp, 'guide.json')))
        s.enter_context(patched(health, _RECORDS={}, _RECOMP_SEEN={}, _FAILED={}))
        s.enter_context(patched(gamereport, _SCANS={}))

        # This PC's case: the kit replaced by 0.5.3+63570a36, the program still 0.2.8+f469c5a's build.
        folder, exe, data = recomp(tmp, 'main')
        b = health.program_build(exe)
        check("the program's release from the recomp's record", b and b['built'] == BUILT, b)
        check('the kit (VERSION) is another release: behind', b and b['behind'] is True, b)
        row = game_row(folder, exe)
        check('the Game row: the game, its folder and its program',
              row['state'] == 'ok' and row['note'].startswith(f'TotK PC recomp in {folder}; totk.exe was built by the recomp'), row)
        check('... the release that built it and the day', f"totk.exe was built by the recomp's {BUILT} on {day(AT + 0.15)}" in row['note'], row['note'])
        check('... and the kit updated without building it', f'updated to {KIT} without building it again' in row['note'], row['note'])
        rep = '\n'.join(gamereport.program_report(exe, 'the program that runs'))
        check("the report: the program's size, time and SHA-256",
              f"the program that runs: totk.exe, {len(data):,} bytes, written {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(AT + 0.15))}; "
              f'SHA-256 {hashlib.sha256(data).hexdigest()};' in rep, rep)
        check('... the release written in it (and no decoy)', f"the recomp's release written in it: {BUILT}\n" in rep, rep)
        check("... the record's build, its finish time and the program being it",
              f'built the program with {BUILT}, finished 2026-11-01 05:50:44 UTC after {STEP} s' in rep
              and 'the program is that build' in rep and f'the last setup to finish here: {BUILT}' in rep, rep)
        check("... the kit's version file and time, a later release than the program's build",
              f"the recomp's kit: {KIT} (VERSION, written {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(KIT_AT))}): "
              "a later release than the program's build" in rep, rep)
        check('... updated without building it', 'the recomp was updated without building the program again' in rep, rep)
        check('... the DLLs beside it, by name', 'beside it: libopus-0.dll, 491 bytes' in rep and '; SDL3.dll, 2,848 bytes' in rep
              and 'TotK-Setup' not in rep, rep)

        # The kit that built it: nothing to say beyond the release.
        folder, exe, data = recomp(tmp, 'current', version=BUILT)
        b = health.program_build(exe)
        check('a kit of the release that built the program: not behind', b and b['built'] == BUILT and b['behind'] is False, b)
        row = game_row(folder, exe)
        check('... its row names the build and no update', row['note'].endswith(f"was built by the recomp's {BUILT} on {day(AT + 0.15)}"), row['note'])
        check('... its report too', f'{BUILT} (VERSION, written' in '\n'.join(gamereport.program_report(exe))
              and '): the release that built the program' in '\n'.join(gamereport.program_report(exe)))

        # The record is about the program written while its compile step ran: from its start (the finish less its
        # length) to the end of its whole second, give or take FAT's 2 s file times.
        folder, exe, data = recomp(tmp, 'times')
        for at, fits, what in ((AT + 0.15, True, 'written 0.15 s past the record\'s second (as here)'),
                               (AT + 1 + 2 - 0.1, True, 'at the end of its second, give or take 2 s'),
                               (AT + 1 + 2 + 0.5, False, 'later'),
                               (AT - STEP - 2 + 0.1, True, 'at the step\'s start, give or take 2 s'),
                               (AT - STEP - 2 - 0.5, False, 'before the step'),
                               (AT + 3600, False, 'an hour later (built by hand after the setup)')):
            os.utime(exe, (at, at))
            b = health.program_build(exe)
            check(f'a program {what}: ' + ('the record\'s build' if fits else 'not the record\'s'),
                  b and (b['built'] == BUILT) == fits, (at - AT, b and b['built']))
        row = game_row(folder, exe)
        check('... the row of one the record is not about: the dates, no verdict (a step run again copies in an older link)',
              row['note'].endswith(f"totk.exe of {day(AT + 3600)}, older than the recomp's version file ({KIT} of {day(KIT_AT)}); "
                                   f"the recomp's setup built {BUILT} on {day(AT)}"), row['note'])
        os.utime(exe, (KIT_AT + 60, KIT_AT + 60))
        row = game_row(folder, exe)
        check('... and one newer than the version file',
              row['note'].endswith(f"totk.exe of {day(KIT_AT + 60)}; the recomp's setup built {BUILT} on {day(AT)}; "
                                   f"the recomp's version file says {KIT}"), row['note'])
        no_seconds = recomp(tmp, 'noseconds', rec=record(program(), seconds=None, finished=None))[1]
        check('a record with no finish time nor length: not taken (its span is not known)', health.program_build(no_seconds)['built'] is None)
        rep = '\n'.join(gamereport.program_report(no_seconds))
        check('... and the report leaves them out', f'built the program with {BUILT}, finish time not said, CPU level' in rep
              and 'None' not in rep, rep)

        # The same time, another program (copied over the folder's): the row goes by the times, the report's SHA-256
        # tells; the release written in it names its build.
        folder, exe, data = recomp(tmp, 'replaced')
        other = program(OTHER, size=310_000)
        put(exe, other, AT + 0.15)
        rep = '\n'.join(gamereport.program_report(exe))
        check("another program at the record's time: the report says it is not that build",
              f"the program is not that build: the record's SHA-256 is {hashlib.sha256(data).hexdigest()}" in rep, rep)
        check('... and names the release written in it', f"the recomp's release written in it: {OTHER}" in rep, rep)

        # The kit's version: at the top (a release unpacked into the folder) first, else build-kit/'s (the setup's copy).
        folder, exe, data = recomp(tmp, 'kitcopy', version=None, kit=KIT)
        check("build-kit/VERSION where the top has none", health.recomp_version(folder) == KIT, health.recomp_version(folder))
        check('... in the report with its file', f'{KIT} (build-kit/VERSION, written' in '\n'.join(gamereport.program_report(exe)))
        folder, exe, data = recomp(tmp, 'bothkits', version=KIT, kit=BUILT)
        check('both: the top\'s first', health.recomp_version(folder) == KIT and health.program_build(exe)['behind'] is True,
              health.recomp_version(folder))
        put(os.path.join(folder, 'VERSION'), 'TotK-Setup 1.0\n', KIT_AT + 5)    # (read again: its time changed)
        check('a version file of another form is not a version', health.recomp_version(folder) == BUILT, health.recomp_version(folder))

        # A later release's setup run from another folder writes only build-kit/ (and the program): an older release
        # unpacked at the top is then left behind, and the program is not behind it.
        newer = program(NEWER)
        folder, exe, data = recomp(tmp, 'leftover', data=newer, version=KIT, kit=NEWER,
                                   rec=record(newer, release=NEWER))
        b = health.program_build(exe)
        check('a later setup run from elsewhere: built by it, not behind the older release at the top',
              b['built'] == NEWER and b['behind'] is False, b)
        row = game_row(folder, exe)
        check('... the row names the build, and no update', row['note'].endswith(f"was built by the recomp's {NEWER} on {day(AT + 0.15)}"),
              row['note'])
        rep = '\n'.join(gamereport.program_report(exe))
        check('... the report: the top\'s release earlier, build-kit\'s the one that built it',
              f"{KIT} (VERSION, written {time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(KIT_AT))}): an earlier release than the program's build" in rep
              and f'{NEWER} (build-kit/VERSION, written ' in rep and '): the release that built the program' in rep
              and 'updated without' not in rep, rep)
        # A later setup that copied its kit but did not get to build (cancelled, failed): behind build-kit/'s release.
        folder, exe, data = recomp(tmp, 'kitahead', version=None, kit=NEWER)
        b = health.program_build(exe)
        check("a kit copied by a later setup that did not build: behind it", b['built'] == BUILT and b['behind'] is True
              and b['kit'][1] == NEWER, b)
        check('... the row says so', game_row(folder, exe)['note'].endswith(
            f"built by the recomp's {BUILT} on {day(AT + 0.15)}: the recomp was updated to {NEWER} without building it again (its setup does that)"))
        folder, exe, data = recomp(tmp, 'twoahead', version=KIT, kit=NEWER)
        check('two later kits: the row names the latest', f'updated to {NEWER} without' in game_row(folder, exe)['note'])
        check('no folder: no version', health.recomp_version(None) is None and health.recomp_version('') is None)

        # No record (another recomp, a program built by hand): the file times.
        folder, exe, data = recomp(tmp, 'norecord', rec=False)
        b = health.program_build(exe)
        check('no record: the build is not said', b['record'] is None and b['built'] is None, b)
        row = game_row(folder, exe)
        check('... a version file newer than the program: the row says the program is older',
              row['note'].endswith(f"totk.exe of {day(AT + 0.15)}, older than the recomp's version file ({KIT} of {day(KIT_AT)})"), row['note'])
        rep = '\n'.join(gamereport.program_report(exe))
        check("... the report goes by the release written in the program", "a later release than the program's build" in rep
              and 'totk-install.json): none' in rep, rep)
        os.utime(exe, (KIT_AT + 60, KIT_AT + 60))
        row = game_row(folder, exe)
        check('... a version file older than the program: not older, the version said',
              row['note'].endswith(f"totk.exe of {day(KIT_AT + 60)}; the recomp's version file says {KIT}"), row['note'])
        folder, exe, data = recomp(tmp, 'bare', data=program(None), version=None, rec=False)
        row = game_row(folder, exe)
        check('nothing of the recomp: the program and its date only', row['note'].endswith(f'in {folder}; totk.exe of {day(AT + 0.15)}'), row['note'])
        rep = '\n'.join(gamereport.program_report(exe))
        check('... the report: no release, record nor kit', "written in it: none" in rep and 'totk-install.json): none' in rep
              and "the recomp's kit: no version file" in rep and 'than the program' not in rep, rep)
        os.utime(os.path.join(folder, 'totk.exe'), (AT, AT))
        put(os.path.join(folder, 'VERSION'), KIT + '\n', KIT_AT)
        check('... with a newer version file and no release written in it: the file is newer than the program',
              f'{KIT} (VERSION, written {time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(KIT_AT))}): newer than the program file'
              in '\n'.join(gamereport.program_report(exe)))

        # A file time Windows cannot put in local time (before 1970): said, never raised (the status list and the
        # report would be lost).
        old = -400 * 86400
        os.utime(exe, (old, old))
        try:
            row, rep = game_row(folder, exe), '\n'.join(gamereport.program_report(exe))
            check('a program dated before 1970: the row and the report say an unknown day',
                  row['note'].endswith('totk.exe of an unknown day, older than the recomp\'s version file '
                                       f'({KIT} of {day(KIT_AT)})') and 'written an unknown day;' in rep, (row['note'], rep))
        except Exception as e:      # noqa: BLE001
            check('a program dated before 1970: the row and the report say an unknown day', False, repr(e))

        # Records this app does not read.
        for name, text, why in (('format2', record(program(), format=2), 'format 2, this app reads 1'),
                                ('broken', '{"format": 1, "steps": {', 'unreadable (JSONDecodeError)'),
                                ('nocompile', json.dumps({'format': 1, 'release': BUILT, 'steps': {}}), 'it has no finished compile step')):
            folder, exe, data = recomp(tmp, name, rec=text)
            rec = health.install_record(folder)
            check(f'a record {why}: not used', rec == {'why': why} and health.program_build(exe)['built'] is None, rec)
            check('... and the report says why', f'(totk-install.json): not read, {why}' in '\n'.join(gamereport.program_report(exe)))
        check('a record read again when it changes', health.install_record(folder) == {'why': 'it has no finished compile step'})
        put(os.path.join(folder, 'totk-install.json'), record(data), AT + 600)
        check('... and taken then', (health.install_record(folder) or {}).get('release') == BUILT, health.install_record(folder))
        # A record that cannot be opened (the setup replacing it, a scanner holding it; here a folder in its place): said,
        # and tried again at the next call rather than kept for the run.
        folder = os.path.join(tmp, 'locked')
        os.makedirs(os.path.join(folder, 'totk-install.json'))
        check('a record that cannot be opened: said', health.install_record(folder) == {'why': 'unreadable (PermissionError)'},
              health.install_record(folder))
        check('... and not kept', os.path.join(folder, 'totk-install.json') not in health._RECORDS)

        # The scan: a release cut by the border between two reads is found whole, wherever the border falls: this PC's,
        # and the longest the recomp's forms give (a dev build's "-dev", a whole 40-letter commit, 61 bytes with its
        # zero bytes; layout.py: "0.1.0-dev+973c626").
        with patched(gamereport, SCAN_CHUNK=4096):
            for release in (BUILT, '1000.2000.3000-dev+0123456789abcdef0123456789abcdef01234567'):
                missed = []
                plus = len(blob(release)) - len(release) - 7 + release.index('+')     # the '+' in the blob
                for border in range(-70, 30):
                    at = 2 * 4096 + border - plus
                    data = program(release, size=4 * 4096, where=at)
                    exe = os.path.join(tmp, 'border', f'{len(release)}-{border}.exe')
                    put(exe, data, AT)
                    got = gamereport.program_scan(exe)
                    if got.get('releases') != [release] or got.get('sha256') != hashlib.sha256(data).hexdigest():
                        missed.append((border, got))
                check(f'a release of {len(release) + 2} bytes across the border of two reads: found whole, every place, '
                      'and the SHA-256 is the file\'s', not missed, missed[:3])

        # Kept by the file's path, size and time: read once a run, again when the program changes.
        exe = os.path.join(tmp, 'kept.exe')
        put(exe, program(BUILT), AT)
        first = gamereport.program_scan(exe)
        put(exe, program(OTHER), AT)
        check('the scan is kept while the size and time stay', gamereport.program_scan(exe) is first)
        put(exe, program(OTHER), AT + 1)
        check('... and made again when the time changes', gamereport.program_scan(exe)['releases'] == [OTHER])
        check('a program that is not there: said, not raised', 'why' in gamereport.program_scan(os.path.join(tmp, 'none.exe'))
              and gamereport.program_report(os.path.join(tmp, 'none.exe')) == ['program: none.exe, could not be read'])

        # The whole report: the program that runs, or with the game closed the program in the game's folder.
        folder, exe, data = recomp(tmp, 'report')
        with patched(totkfmt, game_pids=lambda: ([], []), game_of=lambda f: totkfmt.GAMES[0] if f == folder else None), \
                patched(appstate, game_root=lambda: folder):
            with patched(livegame.LIVE, proc=object(), pid=PID, folder=folder, found='same'), \
                    patched(memprobe, exe_path=lambda pid: exe if pid == PID else None):
                rep = gamereport.game_report()
            check('the report on a running game: its program, the release in it and the kit',
                  f'the program that runs: totk.exe, {len(data):,} bytes' in rep and f'written in it: {BUILT}' in rep
                  and f"the recomp's kit: {KIT}" in rep and 'without building the program again' in rep, rep[-1500:])
            with patched(livegame.LIVE, proc=None):
                rep = gamereport.game_report()
            check("the report with the game closed: the game folder's program",
                  f"the game folder's program (the game is not running): totk.exe, {len(data):,} bytes" in rep
                  and f'written in it: {BUILT}' in rep, rep[-1500:])

            def refused(pid):
                raise OSError(5, 'Access is denied')
            # A game running that the app could not open (run as administrator): its program is the one that runs.
            with patched(livegame.LIVE, proc=None), patched(totkfmt, game_pids=lambda: ([PID], [])), \
                    patched(memprobe, exe_path=lambda pid: exe if pid == PID else None, Proc=refused):
                rep = gamereport.game_report()
            check('the report on a game the app could not open: the program that runs',
                  f'the program that runs: totk.exe, {len(data):,} bytes' in rep and "the game folder's program" not in rep, rep[-1500:])
    done()


if __name__ == '__main__':
    main()
