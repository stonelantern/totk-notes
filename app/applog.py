"""The app's log: a small file in the data folder (log.txt, kept to LOG_BYTES, with LOG_KEEP older ones beside it) that
holds what the app prints (each build step's time, an Autobuild part that could not be exported, a reading that failed),
every error's traceback, and anything that would end a thread or the program. The shipped program has no console
(PyInstaller --noconsole, pythonw), so before this all of it went nowhere (audit 2026-11-17, 5.5). The report
(gamereport.game_report) carries its last lines; the whole report goes through `scrub`, which takes the player's own
folder names, login and this run's server key out.

  applog.start(folder)     sends print() and errors to <folder>/log.txt from here on
"""
import logging
import logging.handlers
import os
import re
import sys
import sysconfig
import threading
import time
import traceback

LOG_BYTES = 1 << 20       # 1 MB a file: about 10,000 lines, days of normal use
LOG_KEEP = 2              # older files kept (log.txt.1, log.txt.2): 3 MB at most in all
MESSAGE_CHARS = 400       # of an error's message in one line (mc_decode's own words come after its exit code)
PATH = None
_LOG = logging.getLogger('totknotes')
_CONSOLE = None           # the console stderr there was before start (None in the shipped program)
_STDLIB = os.path.normcase(sysconfig.get_paths()['stdlib'])


class _Stream:
    """What print() and tracebacks write to: each whole line goes to the log, and on to the console if there is one.
    The part of a line not yet ended is kept per thread: print() writes its text and its newline in two calls, and two
    threads printing at once must not make one line of the two."""

    encoding, errors = 'utf-8', 'replace'

    def __init__(self, level, console):
        self.level, self.console, self.local = level, console, threading.local()

    def write(self, s):
        if self.console is not None:
            try:
                self.console.write(s)
            except (OSError, ValueError):
                pass
        part = getattr(self.local, 'part', '') + s
        *lines, self.local.part = part.split('\n')
        for line in lines:
            if line.strip():
                _LOG.log(self.level, line.rstrip())
        return len(s)

    def flush(self):
        if self.console is not None:
            try:
                self.console.flush()
            except (OSError, ValueError):
                pass

    def isatty(self):
        return False

    def __getattr__(self, name):
        # (fileno and the like: the console's where there is one, else what a file without one would say)
        if self.console is not None:
            return getattr(self.console, name)
        raise AttributeError(name)


class _Handler(logging.handlers.RotatingFileHandler):
    """The log file. A line it cannot write (the file held by another program as it is renamed for a new one: a virus
    scanner, the search indexer) is dropped, said only on the console there was before: written to stderr as logging
    does by default, it would come back here and try the same file again without end."""

    def handleError(self, record):
        if _CONSOLE is not None:
            try:
                _CONSOLE.write(f'(log line not written: {sys.exc_info()[1]!r})\n')
            except (OSError, ValueError):
                pass


def start(folder):
    """Logs to folder/log.txt from now on (once; a second call does nothing)."""
    global PATH, _CONSOLE
    if PATH is not None:
        return PATH
    os.makedirs(folder, exist_ok=True)
    PATH = os.path.join(folder, 'log.txt')
    handler = _Handler(PATH, maxBytes=LOG_BYTES, backupCount=LOG_KEEP, encoding='utf-8', delay=True)
    handler.setFormatter(logging.Formatter('%(asctime)s %(threadName)s %(levelname)s %(message)s', '%Y-%m-%d %H:%M:%S'))
    _LOG.addHandler(handler)
    _LOG.setLevel(logging.INFO)
    _LOG.propagate = False
    _CONSOLE = sys.stderr
    sys.stdout = _Stream(logging.INFO, sys.stdout)
    sys.stderr = _Stream(logging.ERROR, sys.stderr)

    def unhandled(kind, value, tb):
        _LOG.critical('the program stopped on an error', exc_info=(kind, value, tb))

    def thread_unhandled(args):
        if args.exc_type is not SystemExit:
            _LOG.error('a thread (%s) stopped on an error', args.thread.name if args.thread else '?',
                       exc_info=(args.exc_type, args.exc_value, args.exc_traceback))
    sys.excepthook = unhandled
    threading.excepthook = thread_unhandled
    _LOG.info('---- TotK Notes started (pid %d, %s)', os.getpid(), time.strftime('%Y-%m-%d %H:%M:%S'))
    return PATH


def scrub(text):
    """text with the player's own folders written as %USERPROFILE% (and the like), in every form a path takes in it
    (single or doubled backslashes, as an error's repr of a file name has them, or slashes; any letter case), their
    Windows login as <user>, and this run's server key as <key>: what the report carries goes to other people."""
    names = [(os.environ.get(v), f'%{v}%') for v in ('LOCALAPPDATA', 'APPDATA', 'USERPROFILE')]
    names.append((os.path.expanduser('~'), '%USERPROFILE%'))
    for real, alias in names:
        if real and len(real) > 3:
            for form in (real, real.replace('\\', '/'), real.replace('\\', '\\\\')):
                text = re.sub(re.escape(form), alias.replace('\\', '\\\\'), text, flags=re.IGNORECASE)
    login = os.environ.get('USERNAME')
    if login and len(login) > 2:
        text = re.sub(re.escape(login), '<user>', text, flags=re.IGNORECASE)
    return re.sub(r'(key[=:]\s*)[\w-]{16,}', r'\1<key>', text)


def tail(lines=40):
    """The log's last lines, for the report (scrubbed)."""
    if PATH is None:
        return []
    try:
        with open(PATH, encoding='utf-8', errors='replace') as f:
            out = f.readlines()[-lines:]
    except OSError:
        return []
    return [scrub(line.rstrip('\n')) for line in out]


def version():
    """The app's version: its release number and the time its build was made, "1.0.0 (2026.11.24.1530)" (version.txt
    beside the program, written by build.py), or "source (1.0.0)" when it runs from the scripts."""
    if not getattr(sys, 'frozen', False):
        import updates
        return f'source ({updates.RELEASE})'
    try:
        with open(os.path.join(os.path.dirname(sys.executable), 'version.txt'), encoding='utf-8') as f:
            return f.read().strip() or 'unknown'
    except OSError:
        return 'unknown'


def _ours(filename):
    """Whether a traceback line is in the app's own code. Run from the scripts every file has its full path: not Python's
    library nor a package's. In the shipped program (PyInstaller) the names are relative: the app's modules are bare
    file names (server.py), a package's have its folder (numpy\\...), and the library's own top-level modules are known
    by name (sys.stdlib_module_names)."""
    if os.path.isabs(filename):
        f = os.path.normcase(filename)
        return not f.startswith(_STDLIB) and 'site-packages' not in f
    stem = os.path.splitext(os.path.basename(filename))[0]
    return '\\' not in filename and '/' not in filename and stem not in sys.stdlib_module_names


def describe(e):
    """An error in one line: its kind, its message, and the deepest line of the app's own code it came from, e.g.
    "KeyError: 'Struct' at adventure.py:97"."""
    where = ''
    for fr in reversed(traceback.extract_tb(e.__traceback__)):
        if _ours(fr.filename):
            where = f' at {os.path.basename(fr.filename)}:{fr.lineno}'
            break
    msg = str(e)
    return f'{type(e).__name__}{": " + msg[:MESSAGE_CHARS] if msg else ""}{where}'


def note(what, err):
    """One error written to the log with its traceback (for errors that are caught and carried on from)."""
    _LOG.error('%s', what, exc_info=(type(err), err, err.__traceback__))
