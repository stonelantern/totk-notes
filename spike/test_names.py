"""Checks that every name the code takes from one of the app's modules (`mod.name`, `from mod import name`) is still
there, in app/ and in spike/. A static checker (pyflakes) does not see these, and a moved function was missed this
way: memprobe.refs_to went to spike/memprobe_cli.py with the research commands (audit step 9, 2026-11-23), and the
place Link is in stopped being found, since the search that called it caught every error and only kept "looking".

  test_names.py      runs the check; exit code 1 if a name is missing
"""
import ast
import glob
import importlib
import os
import sys

from testkit import check, done

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
sys.path.insert(0, os.path.join(ROOT, 'app'))
APP = {os.path.basename(f)[:-3] for f in glob.glob(os.path.join(ROOT, 'app', '*.py'))}


def missing(path):
    """[(line, module, name)] of the names path takes from the app's modules that those modules do not have."""
    tree = ast.parse(open(path, encoding='utf8').read())
    alias, out = {}, []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            alias.update({a.asname or a.name: a.name for a in n.names if a.name in APP})
        elif isinstance(n, ast.ImportFrom) and n.level == 0 and n.module in APP:
            mod = importlib.import_module(n.module)
            out += [(n.lineno, n.module, a.name) for a in n.names if a.name != '*' and not hasattr(mod, a.name)]
    for n in ast.walk(tree):
        if (isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in alias
                and not isinstance(n.ctx, ast.Store) and not hasattr(importlib.import_module(alias[n.value.id]), n.attr)):
            out.append((n.lineno, alias[n.value.id], n.attr))
    return out


for folder in ('app', 'spike'):
    gone = []
    for f in sorted(glob.glob(os.path.join(ROOT, folder, '*.py'))):
        gone += [f'{os.path.basename(f)}:{line} {mod}.{name}' for line, mod, name in missing(f)]
    check(f'{folder}/: every name taken from an app module is there', not gone, gone)
done()
