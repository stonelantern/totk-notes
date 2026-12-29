"""Whether Windows can read English off a picture on this PC, and having it add what that takes (for the voice memories, whose words
and pictures come off the player's film: voiceread.py). Windows' text recognition is there for the languages Windows was set up with.
One in Spanish, French or German reads English nearly as well with its own (226 of the 240 memories to the letter with the Spanish one, 239
with the English), but one in Japanese, Chinese, Korean or Russian, or one that parts were taken out of, may have none for Latin letters.
The sounds are found and played all the same.

English is a part of Windows that Windows adds to itself (Microsoft's Features on Demand). Its own tool for it, DISM, runs only as an
administrator: when the player presses the button, Windows asks them, and then downloads it from Microsoft. Nothing is changed without
that, and the language Windows is shown in stays. docs/RESEARCH.md "A Windows that reads no English"."""
import ctypes
import os
import threading
from ctypes import wintypes as wt

import voiceread

# The languages whose letters are not Latin: Windows' text recognition for one of these is not asked to read an English text, nor another's its.
OTHER_LETTERS = ('ja', 'ko', 'zh', 'ru', 'uk', 'bg', 'el', 'sr', 'ar', 'he', 'hi', 'th')

DISM = os.path.join(os.environ.get('SystemRoot') or r'C:\Windows', 'System32', 'Dism.exe')
ENGLISH = '/Online /Add-Capability /CapabilityName:Language.OCR~~~en-US~0.0.1.0 /NoRestart'
SETTINGS = 'ms-settings:regionlanguage'       # Windows' own page to add a language by hand, in Windows 10 and 11
REFUSED = 1223                                # what Windows gives where its question is answered with no, or not at all (ERROR_CANCELLED)
RESTART = 3010                                # DISM's answer for done, but for a restart of Windows; 0 is done
# How it can end but well (state()'s error), as the page has a text for each and the log says it. What else went wrong is said in Windows' words.
ENDS = {'refused': 'not allowed', 'restart': 'done, but Windows is to be restarted first', 'reopen': 'done, but not to be seen yet'}

_LOCK = threading.Lock()
_ADD = {'adding': False, 'error': ''}


def tag_for(lang):
    """What Windows reads a text of this language with ('en-US'): its own text recognition where it is there, for one in Latin letters else
    another's of that kind (it misses more, which the memory's code then shows); None where there is none."""
    tags = voiceread.languages()
    own = [x for x in tags if x.lower().startswith(lang)]
    return next(iter(own + [x for x in tags if lang not in OTHER_LETTERS and not x.lower().startswith(OTHER_LETTERS)]), None)


def state():
    """For the page: tag: what reads English here, None for nothing; own: whether that is the English one; can: whether this Windows has text
    recognition at all; adding: whether Windows is adding it now; error: why it could not, in words, or one of ENDS: 'refused' where the player
    (or who may not add to this Windows) said no, 'restart' where Windows wants a restart first, 'reopen' where this program does not see it yet."""
    tag = tag_for('en')
    with _LOCK:
        return {'tag': tag, 'own': bool(tag) and tag.lower().startswith('en'), 'can': voiceread.OcrEngine is not None, **_ADD}


def add():
    """Has Windows add its text recognition for English, on a thread of its own: state() says how that goes. False where it is at it already."""
    with _LOCK:
        if _ADD['adding']:
            return False
        _ADD.update(adding=True, error='')
    threading.Thread(target=_add, daemon=True, name='text recognition').start()
    return True


def _add():
    error = 'nothing was heard of it'
    try:
        code = run('runas', DISM, ENGLISH)
        error = '' if code in (0, RESTART) else f'its answer was 0x{code & 0xFFFFFFFF:08X}'
        if not error and not (tag_for('en') or '').lower().startswith('en'):
            error = 'restart' if code == RESTART else 'reopen'
    except OSError as e:
        error = 'refused' if e.winerror == REFUSED else e.strerror or str(e)
    finally:
        print(f"voice memories: Windows was asked to add its text recognition for English: {ENDS.get(error, error) or 'done'}")
        with _LOCK:
            _ADD.update(adding=False, error=error)


class _Execute(ctypes.Structure):
    """SHELLEXECUTEINFOW."""
    _fields_ = [('cbSize', wt.DWORD), ('fMask', wt.ULONG), ('hwnd', wt.HWND), ('lpVerb', wt.LPCWSTR), ('lpFile', wt.LPCWSTR),
                ('lpParameters', wt.LPCWSTR), ('lpDirectory', wt.LPCWSTR), ('nShow', ctypes.c_int), ('hInstApp', wt.HINSTANCE),
                ('lpIDList', ctypes.c_void_p), ('lpClass', wt.LPCWSTR), ('hkeyClass', wt.HKEY), ('dwHotKey', wt.DWORD),
                ('hIcon', wt.HANDLE), ('hProcess', wt.HANDLE)]


def run(verb, program, args, show=1):
    """Runs a program as Windows' shell does (verb 'runas': as an administrator, which Windows asks the player for) and waits for its end: its
    exit code. An OSError where it did not start, with winerror REFUSED where the player said no, or where its end cannot be known."""
    shell, kernel = ctypes.WinDLL('shell32', use_last_error=True), ctypes.WinDLL('kernel32', use_last_error=True)
    ole = ctypes.WinDLL('ole32')
    began = ole.CoInitializeEx(None, 0x2 | 0x4) >= 0              # (as Microsoft asks for before the shell is used on a thread of one's own)
    try:
        # (0x40: with the program's handle, to wait for it; 0x100: this thread has no window messages to wait with; 0x400: an error is for the
        # page to say, not for a window of Windows' own)
        what = _Execute(ctypes.sizeof(_Execute), 0x40 | 0x100 | 0x400, None, verb, program, args, None, show)
        if not shell.ShellExecuteExW(ctypes.byref(what)):
            raise ctypes.WinError(ctypes.get_last_error())
        handle, code = wt.HANDLE(what.hProcess), wt.DWORD()
        try:
            if kernel.WaitForSingleObject(handle, wt.DWORD(0xFFFFFFFF)) or not kernel.GetExitCodeProcess(handle, ctypes.byref(code)):
                raise ctypes.WinError(ctypes.get_last_error())
        finally:
            kernel.CloseHandle(handle)
        return code.value
    finally:
        if began:
            ole.CoUninitialize()


def settings():
    """Opens Windows' own page for its languages."""
    os.startfile(SETTINGS)
