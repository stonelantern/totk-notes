"""Builds dist/TotK Notes/ (TotK Notes.exe and its files) and dist/TotK-Notes.zip, to share.

Needs Python 3.13 with the packages of requirements.txt (pinned, the versions it is built and tested with), and
mc_decode built from MeshCodec at MESHCODEC (tools/mc_decode/build.sh):

  py -3.13 -m venv build/venv
  build/venv/Scripts/python -m pip install -r requirements.txt
  tools/mc_decode/build.sh
  build/venv/Scripts/python build.py

The program holds no game data: on first run it asks for the recomp's folder (or takes it from a running totk.exe)
and builds its data from that folder's game files into %LOCALAPPDATA%/TotK Notes.
"""
import hashlib
import os
import shutil
import sys
import time
import subprocess
import zipfile

import PyInstaller.__main__

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, 'tools'))
sys.path.insert(1, os.path.join(ROOT, 'app'))
import notices  # noqa: E402
import updates  # noqa: E402    (its RELEASE: the version's number, kept in one place)

NAME = 'TotK Notes'
# The MeshCodec commit mc_decode is built from, whose source ships beside it (GPL-2.0): tools/mc_decode/build.sh checks it
# out, and a build from any other is stopped.
MESHCODEC = 'b3600954872dbc2893a1bcc9e851c1e364f303ab'
# What the build tools bring in but the program never runs: pywebview's and pythonnet's own PyInstaller hooks (in their
# packages, collected with them) import PyInstaller, and with it altgraph, pefile, pywin32-ctypes, packaging and
# setuptools. Left out, so they neither ship nor need a notice (tools/notices.py stops a build that ships something
# undescribed).
EXCLUDE = ['tkinter', 'PyInstaller', 'altgraph', 'pefile', 'ordlookup', 'win32ctypes', 'packaging', 'setuptools',
           '_distutils_hack', 'pkg_resources', 'pip',
           # lz4 is in this PC's venv for research (installed 2026-12-01) and nothing the app runs imports it, but a
           # library's optional import pulled it in, which tools/notices.py then rightly stopped.
           'lz4']
# The parts of MeshCodec's source that make mc_decode: all of them must be there, or the build stops (GPL-2.0: the
# program may only be shared with its complete source; before, a missing part was skipped silently, audit A62).
MC_SOURCE = ('src', 'LICENSE', 'README.md', 'CMakeLists.txt', os.path.join('lib', 'zstd', 'lib'),
             os.path.join('lib', 'zstd', 'LICENSE'), os.path.join('lib', 'zstd', 'COPYING'))


def meshcodec_checked(src):
    """Stops the build unless src is MeshCodec at MESHCODEC with every part of MC_SOURCE, and mc_decode is built."""
    if not os.path.isfile(os.path.join(ROOT, 'build', 'mc', 'mc_decode.exe')):
        sys.exit('build stopped: build/mc/mc_decode.exe is missing; run tools/mc_decode/build.sh')
    lack = [p for p in MC_SOURCE if not os.path.exists(os.path.join(src, p))]
    if lack:
        sys.exit(f'build stopped: MeshCodec source incomplete in {src} (missing {lack}); run tools/mc_decode/build.sh')
    try:
        head = subprocess.run(['git', '-C', src, 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError) as e:
        sys.exit(f'build stopped: cannot tell which MeshCodec commit {src} holds ({e})')
    if head != MESHCODEC:
        sys.exit(f'build stopped: MeshCodec in {src} is at {head}, not {MESHCODEC}: mc_decode and its source must match')
MODULES = ['server', 'tilestore', 'firstrun', 'actors', 'importer', 'iconparts', 'layout', 'tiles', 'save', 'totkfmt',
           'memprobe', 'tilerules', 'appicon', 'gamecode', 'dragonscan', 'compendium', 'areas', 'dragonmodel', 'bfres', 'adventure', 'livestamps', 'boolexp', 'autobuild', 'gamedata', 'partmodel', 'applog',
           'appstate', 'savefields', 'gamereport', 'savestate', 'livegame', 'gameassets', 'livedata', 'health', 'mapmarks',
           'updates', 'voicememories', 'voicefiles', 'voicematch', 'voicecheck', 'voiceread', 'voiceocr', 'bwav']


def write_version_info(path):
    """The program's version details (PyInstaller's --version-file, Windows' VS_VERSIONINFO): its name, publisher,
    description and the release number, updates.RELEASE."""
    v = tuple(int(x) for x in updates.RELEASE.split('.')) + (0,)
    # (FileDescription is the name Task Manager shows for the running program: the name alone)
    strings = {'CompanyName': 'stonelantern', 'FileDescription': NAME,
               'Comments': 'A live map and notebook for Tears of the Kingdom on PC',
               'FileVersion': updates.RELEASE, 'InternalName': NAME, 'OriginalFilename': f'{NAME}.exe',
               'ProductName': NAME, 'ProductVersion': updates.RELEASE,
               'LegalCopyright': 'MIT licence. A fan-made app, not affiliated with Nintendo.'}
    items = ',\n          '.join(f'StringStruct({k!r}, {s!r})' for k, s in strings.items())
    with open(path, 'w', encoding='utf-8') as f:
        f.write(f"""VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0,
                    date=(0, 0)),
  kids=[StringFileInfo([StringTable('040904B0', [
          {items}])]),
        VarFileInfo([VarStruct('Translation', [1033, 1200])])])
""")


def main():
    dist, work = os.path.join(ROOT, 'dist'), os.path.join(ROOT, 'build', 'pyinstaller')
    src = os.path.join(ROOT, 'build', 'third_party', 'MeshCodec')
    meshcodec_checked(src)
    sep = os.pathsep
    os.makedirs(work, exist_ok=True)
    version_file = os.path.join(work, 'version_info.txt')
    write_version_info(version_file)
    args = [os.path.join(ROOT, 'app', 'totknotes.py'), '--name', NAME, '--noconsole', '--noconfirm', '--clean',
            # Antivirus scanners flag PyInstaller programs more often when they are packed with UPX (never used here,
            # said outright so that a UPX on the PATH cannot change it) or carry no version details (the program's
            # name, publisher and version, shown in its Properties: write_version_info).
            '--noupx', '--version-file', version_file,
            '--icon', os.path.join(ROOT, 'app', 'web', 'app.ico'),   # the app's own icon (tools/make_icon.py)
            '--distpath', dist, '--workpath', work, '--specpath', work,
            '--paths', os.path.join(ROOT, 'app'),      # (spike/ is research only: nothing of it ships)
            '--add-data', f'{os.path.join(ROOT, "app", "web")}{sep}web',
            '--add-binary', f'{os.path.join(ROOT, "app", "astc.dll")}{sep}.',
            # The fast travel's arm and disarm (tools/armwatch/armwatch.c; fasttravel._armwatch finds it beside it).
            '--add-binary', f'{os.path.join(ROOT, "app", "armwatch.dll")}{sep}.',
            '--add-data', f'{os.path.join(ROOT, "app", "live_sigs.json")}{sep}.',
            # The voice memories' places and titles (voicememories.PLACES finds it beside the modules), and what a
            # memory is known by in the player's own recording (voicematch.py).
            '--add-data', f'{os.path.join(ROOT, "app", "voice_memories.json")}{sep}.',
            '--add-data', f'{os.path.join(ROOT, "app", "voice_prints.json")}{sep}.',
            # The MeshCodec helper (tools/mc_decode, GPL-2.0: a separate program, with its licence and source).
            '--add-binary', f'{os.path.join(ROOT, "build", "mc", "mc_decode.exe")}{sep}.',
            # (its source, MeshCodec's and the front end's, goes beside the program: mc_decode-source, below)
            # The app's window: pywebview (BSD-3-Clause) on Windows' WebView2, through pythonnet (MIT).
            '--collect-all', 'webview', '--collect-all', 'clr_loader', '--collect-all', 'pythonnet',
            '--hidden-import', 'clr']
    for m in MODULES:
        args += ['--hidden-import', m]
    for m in EXCLUDE:
        args += ['--exclude-module', m]
    PyInstaller.__main__.run(args)
    # mc_decode's complete source beside it, as its licence (GPL-2.0) asks: MeshCodec, its zstd, and main.cpp.
    dst = os.path.join(dist, NAME, 'mc_decode-source')
    shutil.rmtree(dst, ignore_errors=True)
    for part in MC_SOURCE:
        p, q = os.path.join(src, part), os.path.join(dst, 'MeshCodec', part)
        if os.path.isdir(p):
            shutil.copytree(p, q)
        else:
            os.makedirs(os.path.dirname(q), exist_ok=True)
            shutil.copy2(p, q)
    with open(os.path.join(dst, 'MeshCodec', 'COMMIT.txt'), 'w', encoding='utf-8') as f:
        f.write(f'https://github.com/dt-12345/MeshCodec at commit {MESHCODEC}\n')
    shutil.copytree(os.path.join(ROOT, 'tools', 'mc_decode'), os.path.join(dst, 'mc_decode'))
    # The build's version: the release number and the time it was made (applog.version reads it; the report carries it).
    with open(os.path.join(dist, NAME, 'version.txt'), 'w', encoding='utf-8') as f:
        f.write(f"{updates.RELEASE} ({time.strftime('%Y.%m.%d.%H%M')})\n")
    # The app's licence, the player's one page (README.txt), and the notices of what ships, made from the build's own
    # record of it (tools/notices.py: it stops the build when something ships undescribed or with no licence text).
    for f in ('LICENSE', 'README.txt'):
        shutil.copy2(os.path.join(ROOT, f), os.path.join(dist, NAME, f))
    notices.write(os.path.join(work, NAME, 'Analysis-00.toc'), os.path.join(dist, NAME, 'THIRD_PARTY_NOTICES.txt'), src)
    # An update replaces the program folder only while it holds nothing but TotK Notes' own entries (updates.KNOWN): a
    # build that ships a new one must add its name there first, or every update after it would be refused.
    other = [n for n in os.listdir(os.path.join(dist, NAME)) if n.lower() not in updates.KNOWN]
    if other:
        sys.exit(f'build stopped: the program folder ships {other}, which updates.KNOWN does not list')
    out = os.path.join(dist, 'TotK-Notes.zip')
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        base = os.path.join(dist, NAME)
        for d, _, names in os.walk(base):
            for n in names:
                full = os.path.join(d, n)
                z.write(full, os.path.join(NAME, os.path.relpath(full, base)))
    # Its SHA-256 beside it, published with the release as updates.ASSET + '.sha256': what the app checks a download
    # against where GitHub gives no digest of its own (updates.py, the contract between versions).
    h = hashlib.sha256()
    with open(out, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    with open(out + '.sha256', 'w', encoding='utf-8', newline='\n') as f:
        f.write(f'{h.hexdigest()}  {os.path.basename(out)}\n')
    print(f'{out}: {os.path.getsize(out) / 1e6:.1f} MB, release {updates.RELEASE}, sha256 {h.hexdigest()}')


if __name__ == '__main__':
    sys.exit(main())
