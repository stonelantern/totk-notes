"""Runs every offline check of the project in one go: each spike/test_*.py, check_checklist.py and check_notes.py, each in a Python
of its own (several change the server module's state), with the Python running this one (build/venv's: the tests need
its numpy), and each spike/test_*.js with node (build/tools/node/node.exe, the portable one, else node on PATH; with
neither they are listed as SKIP, and counted apart). Prints one line per file and the failing files' last lines.

  run_tests.py           all of them; exit code 1 if any fails
  run_tests.py http      only the files whose name contains "http"
"""
import glob
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
NODE = os.path.join(HERE, '..', 'build', 'tools', 'node', 'node.exe')


def node():
    return NODE if os.path.isfile(NODE) else shutil.which('node')


def main():
    only = sys.argv[1] if len(sys.argv) > 1 else ''
    files = (sorted(glob.glob(os.path.join(HERE, 'test_*.py')))
             + [os.path.join(HERE, 'check_checklist.py'), os.path.join(HERE, 'check_notes.py')]
             + sorted(glob.glob(os.path.join(HERE, 'test_*.js'))))
    files = [f for f in files if only in os.path.basename(f)]
    failed, skipped, js = [], [], node()
    for f in files:
        start = time.perf_counter()
        run = [sys.executable, f] if f.endswith('.py') else [js, f] if js else None
        if run is None:
            skipped.append(f)
            print(f'SKIP  {os.path.basename(f):26}          node not found (build/tools/node or PATH)')
            continue
        try:
            r = subprocess.run(run, capture_output=True, text=True, encoding='utf-8', errors='replace',
                               timeout=600, cwd=HERE)
            code, out = r.returncode, (r.stdout + r.stderr).strip()
        except subprocess.TimeoutExpired:
            code, out = 'timeout', ''
        took = time.perf_counter() - start
        print(f"{'ok  ' if code == 0 else 'FAIL'}  {os.path.basename(f):26} {took:5.1f} s  {out.splitlines()[-1] if out else ''}")
        if code != 0:
            failed.append(f)
            for line in out.splitlines()[-12:]:
                print('        ' + line)
    ran = len(files) - len(skipped)
    print(f'{ran - len(failed)} of {ran} passed' + (f'; {len(skipped)} skipped (no node)' if skipped else ''))
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
