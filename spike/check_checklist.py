"""Checks Features and Test Checklist.html: that its DATA list is valid JavaScript of the shape the page expects, with
no browser or node needed. Run it after every edit of the checklist (CLAUDE.md): a row with an apostrophe that is not
escaped, a row missing its comma or a stray backslash ends the script at that line and the page shows no checklist.

  check_checklist.py        prints the problems found (and the row count); exit code 1 if there is one
"""
import os
import re
import sys

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'Features and Test Checklist.html')


# The flags a row may carry: g = needs the game running, risk = may misbehave (the page shows both).
FLAGS = {'g', 'risk'}

def read_string(s, i):
    """The JS string literal starting at s[i] (a ' quote): (its text as written, index after it) or raises ValueError."""
    if s[i] != "'":
        raise ValueError('a string must start with an apostrophe')
    j = i + 1
    while j < len(s):
        c = s[j]
        if c == '\\':
            if j + 1 >= len(s) or s[j + 1] in '\r\n':
                raise ValueError('a backslash at the end of the line')
            j += 2
        elif c == "'":
            return s[i + 1:j], j + 1
        elif c in '\r\n':
            raise ValueError('the string is not closed on its line')
        else:
            j += 1
    raise ValueError('the string is not closed')


def check(text=None):
    text = open(PATH, encoding='utf8').read() if text is None else text
    problems, ids = [], {}
    lines = text.splitlines()
    start = next((i for i, l in enumerate(lines) if l.startswith('const DATA = [')), None)
    if start is None:
        return ['no "const DATA = [" line'], 0
    end = next((i for i in range(start + 1, len(lines)) if lines[i] == '];'), None)
    if end is None:
        return ['the DATA list is not closed by a line "];"'], 0
    rows, inside = 0, None          # (inside: the line of the section a row is in, None between sections)
    for n in range(start + 1, end):
        line = lines[n]
        if not line.strip() or line.strip().startswith('//'):
            continue
        at = f'line {n + 1}'
        if line == ' ]],':
            if inside is None:
                problems.append(f'{at}: closes a section that is not open')
            inside = None
            continue
        # a section: [title, description, [ ; a row: [id, title, how to test, flags],
        section = line.startswith(" ['") and line.endswith(', [')
        if not section and not line.startswith("  ['"):
            problems.append(f'{at}: neither a section, a row nor the end of a section')
            continue
        try:
            i, fields = line.index('[') + 1, []
            while True:
                text_, i = read_string(line, i)
                fields.append(text_)
                if line[i:i + 2] == ', ':
                    i += 2
                    if line[i] == '[' and section:
                        break
                    continue
                break
            if line[i:] != ('[' if section else '],'):
                problems.append(f'{at}: after the last string comes {line[i:i + 20]!r}, not {"[" if section else "],"!r}')
                continue
        except (ValueError, IndexError) as e:
            problems.append(f'{at}: {e}')
            continue
        if section:
            if len(fields) != 2:
                problems.append(f'{at}: a section has a title and a description')
            if inside is not None:
                problems.append(f'{at}: a section starts while the one on line {inside} is not closed by " ]],"')
            inside = n + 1
            continue
        if inside is None:
            problems.append(f'{at}: a row outside any section')
        rows += 1
        if len(fields) not in (3, 4):
            problems.append(f'{at}: {len(fields)} strings (an id, a title, how to test, optional flags)')
            continue
        # A row's flags are words of FLAGS; flags that slipped into the text (an escaped quote where the text was
        # meant to end: share2 showed a literal "', 'risk g" and lost its game-running tag, audit T-5) are refused.
        if len(fields) == 4 and not set(fields[3].split()) <= FLAGS:
            problems.append(f'{at}: flags {fields[3]!r} are not words of {sorted(FLAGS)}')
        if any(re.search(r"\\'\s*,\s*\\'", f) for f in fields[1:3]):
            problems.append(f"{at}: a text holds " + r"\', \'" + ": flags or a field that slipped into it (an escaped quote?)")
        if not re.fullmatch(r'[A-Za-z0-9_]+', fields[0]):
            problems.append(f'{at}: odd id {fields[0]!r}')
        if fields[0] in ids:
            problems.append(f'{at}: id {fields[0]!r} is also on line {ids[fields[0]]} (ticks are kept by id)')
        ids[fields[0]] = n + 1
    if inside is not None:
        problems.append(f'the section on line {inside} is never closed by " ]],"')
    return problems, rows


if __name__ == '__main__':
    # (the checklist is kept on the maintainer's PC only, .gitignore: a clone has none, and nothing to check)
    if not os.path.isfile(PATH):
        print('no checklist here (not in the repository); nothing to check')
        sys.exit(0)
    probs, rows = check()
    for p in probs:
        print(p)
    print(f'{rows} rows;', f'{len(probs)} problems' if probs else 'no problems')
    sys.exit(1 if probs else 0)
