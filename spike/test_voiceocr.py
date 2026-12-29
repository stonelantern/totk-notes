"""Checks how the app finds what Windows reads English with, and has Windows add it (app/voiceocr.py): which text recognition reads which
language, for what a PC may have; what Windows is asked for when the player presses the button, that it is asked once at a time, and what is
said of each way it can end; and the start of a program by Windows' shell, its end waited for and its answer read, on harmless ones. What
would add something to Windows, or open its settings, is replaced.

  test_voiceocr.py     runs every check; exit code 1 if one fails
"""
import contextlib
import ctypes
import io
import os
import threading
import time

from testkit import check, done, patched
import voiceocr
import voiceread


def windows(*tags, can=True):
    """A Windows that has text recognition for these languages (can: for any at all)."""
    return patched(voiceread, languages=lambda: list(tags), OcrEngine=object if can else None)


def check_reading():
    for have, want in {('en-US', 'es-ES'): {'en': 'en-US', 'es': 'es-ES', 'fr': 'en-US', 'ja': None}, ('es-MX', 'en-GB'): {'en': 'en-GB', 'es': 'es-MX'},
                       ('ja', 'de-DE'): {'en': 'de-DE', 'de': 'de-DE', 'ja': 'ja', 'ko': None}, ('ja', 'zh-Hans-CN', 'ko', 'ru', 'el-GR', 'ar-SA'): {'ja': 'ja', 'zh': 'zh-Hans-CN', 'en': None, 'es': None, 'ru': 'ru'},
                       (): {'en': None, 'ja': None}}.items():
        with windows(*have):
            got = {x: voiceocr.tag_for(x) for x in want}
        check(f'read with ({", ".join(have) or "nothing"})', got == want, got)
    for have, can, want in ((('en-US', 'es-MX'), True, ('en-US', True, True)), (('es-MX',), True, ('es-MX', False, True)), (('ja',), True, (None, False, True)), ((), True, (None, False, True)), ((), False, (None, False, False))):
        with windows(*have, can=can):
            s = voiceocr.state()
        check(f'said of it ({", ".join(have) or "nothing"}{"" if can else ", and no text recognition at all"})', s == dict(zip(('tag', 'own', 'can'), want), adding=False, error=''), s)


def added(end, after=(), before=()):
    """The button pressed, on a Windows whose tool ends so (its answer, or an error): what it was asked, what was said while it ran, after a
    second press meanwhile, and at the end; and the log."""
    have, asked, go, seen = list(before), [], threading.Event(), []

    def run(*a):
        asked.append(a)
        go.wait(10)
        have[:] = after
        if isinstance(end, BaseException):
            raise end
        return end
    with patched(voiceread, languages=lambda: list(have), OcrEngine=object), patched(voiceocr, run=run), patched(threading, excepthook=lambda e: None), \
            contextlib.redirect_stdout(io.StringIO()) as log:
        seen += [voiceocr.add(), voiceocr.state(), voiceocr.add()]
        go.set()
        till = time.monotonic() + 10
        while voiceocr.state()['adding'] and time.monotonic() < till:
            time.sleep(0.005)
        seen.append(voiceocr.state())
    return asked, seen, log.getvalue().strip()


def check_adding():
    asked, (first, during, second, after), log = added(0, ('en-US',))
    check('the button: Windows\' own tool, as an administrator (Windows asks the player), for its text recognition for English and nothing else',
          asked == [('runas', os.path.join(os.environ['SystemRoot'], 'System32', 'Dism.exe'), '/Online /Add-Capability /CapabilityName:Language.OCR~~~en-US~0.0.1.0 /NoRestart')], asked)
    check('... that tool is there', os.path.isfile(voiceocr.DISM), voiceocr.DISM)
    check('... said while it runs, and pressed twice it runs once', (first, second) == (True, False) and during['adding'] and not during['own'], (first, during, second))
    check('... done: English is read', after == {'tag': 'en-US', 'own': True, 'can': True, 'adding': False, 'error': ''} and log == 'voice memories: Windows was asked to add its text recognition for English: done', (after, log))
    for name, end, have, want in (
            ('done, but for a restart of Windows; English is read all the same', 3010, ('en-US',), ''), ('done, but this program does not see it yet', 0, (), 'reopen'),
            ('... with another language there', 0, ('es-MX',), 'reopen'), ('... and Windows wants a restart', 3010, (), 'restart'), ('the player says no to Windows, or nobody answers', ctypes.WinError(1223), (), 'refused'),
            ('a PC that may not get it from Microsoft', 0x800F0954, (), 'its answer was 0x800F0954'), ('... the same as a negative number', 0x800F0954 - (1 << 32), (), 'its answer was 0x800F0954'),
            ('no such tool: in Windows\' words', ctypes.WinError(2), (), ctypes.FormatError(2)), ('anything else', RuntimeError('x'), (), 'nothing was heard of it')):
        _, seen, log = added(end, have, have)
        said = {'': 'done', 'refused': 'not allowed', 'restart': 'done, but Windows is to be restarted first', 'reopen': 'done, but not to be seen yet'}.get(want, want)
        check(name, seen[3]['error'] == want and not seen[3]['adding'], seen[3])
        check('... and the log has it, for a player\'s report', log == f'voice memories: Windows was asked to add its text recognition for English: {said}', log)
    asked, seen, _ = added(0, ('en-US',))
    check('pressed again after an error: asked again, and that error is gone', len(asked) == 1 and seen[1]['error'] == '' and seen[3]['error'] == '', seen)


def check_run():
    cmd = os.path.join(os.environ['SystemRoot'], 'System32', 'cmd.exe')
    check('a program run by the shell: its answer', [voiceocr.run('open', cmd, f'/c exit {n}', 0) for n in (0, 7)] == [0, 7])
    check('... a negative one, as DISM\'s errors are', voiceocr.run('open', cmd, '/c exit -2146498220', 0) == 0x800F0954, voiceocr.run('open', cmd, '/c exit -2146498220', 0))
    began = time.monotonic()
    got = voiceocr.run('open', cmd, '/c ping -n 2 127.0.0.1 >nul & exit 5', 0)
    check('... waited for to its end', got == 5 and time.monotonic() - began > 0.5, (got, time.monotonic() - began))
    try:
        got = voiceocr.run('open', os.path.join(os.environ['SystemRoot'], 'System32', 'no such program.exe'), '', 0)
    except OSError as e:
        got = e.winerror
    check('... one there is none of: an error, and no window of Windows\' about it', got == 2, got)
    real = ctypes.WinDLL

    class Shell:                        # (says that it has started something, and gives nothing to wait for)
        ShellExecuteExW = staticmethod(lambda what: 1)
    with patched(ctypes, WinDLL=lambda name, **k: Shell if name == 'shell32' else real(name, **k)):
        try:
            got = voiceocr.run('open', cmd, '/c exit 0', 0)
        except OSError as e:
            got = e.winerror
    check('... started, but its end cannot be known: an error, not "done"', got == 6, got)
    opened = []
    with patched(os, startfile=opened.append):
        voiceocr.settings()
    check('Windows\' own page for its languages', opened == ['ms-settings:regionlanguage'], opened)


if __name__ == '__main__':
    check_reading()
    check_adding()
    check_run()
    done()
