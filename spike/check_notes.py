"""Checks that the project's notes were brought up to date at the last release. Notes had gone on calling work open
that was done and tested (the player found it, 2026-12-17: CLAUDE.md said fast travel was "not yet checked" on the
recomp 0.5.2 ten days after it was, PLANNED.md still listed the release build's Travel as left after 1.2.0 was out,
and its list of releases stopped at 1.1.1). The rule itself is in CLAUDE.md ("Notes never go stale"); this check
covers the part a script can see without reading prose: every release must leave these in step with
`updates.RELEASE`.

- CHANGELOG.md: its newest release heading is RELEASE (an "Unreleased" section may sit above it).
- PLANNED.md "Release roadmap": the Released list has RELEASE, and every numbered item of a version up to RELEASE
  says it was released.
- CLAUDE.md "Where things stand (date)": the date is not older than RELEASE's date in CHANGELOG.md, and its
  "Released: ..." sentence lists RELEASE.
- README.md, the public front page: each picture and link of it that is not a web address leads to a file here, or to one of its headings.

  check_notes.py        prints the problems found; exit code 1 if there is one
"""
import os
import re
import sys

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')


def read(name):
    with open(os.path.join(ROOT, name), encoding='utf-8') as f:
        return f.read()


def version(text):
    """'1.2.0' -> (1, 2, 0), for comparing release numbers."""
    return tuple(int(n) for n in text.split('.'))


def section(text, heading):
    """The lines of the '## ' section whose heading starts with `heading`, up to the next '## ' heading, or None."""
    m = re.search(r'^## ' + re.escape(heading) + r'.*$', text, re.M)
    if not m:
        return None
    end = re.search(r'^## ', text[m.end():], re.M)
    return text[m.start():m.end() + end.start()] if end else text[m.start():]


def check(updates_py, changelog, planned, claude):
    """The problems found in the four files' texts (a list of sentences; empty when the notes are in step)."""
    problems = []
    m = re.search(r"^RELEASE\s*=\s*'(\d+\.\d+\.\d+)'", updates_py, re.M)
    if not m:
        return ["app/updates.py: no RELEASE = 'X.Y.Z' line found"]
    release = m.group(1)

    # CHANGELOG.md: the release headings are "## X.Y.Z (YYYY-MM-DD...", newest first.
    heads = re.findall(r'^## (\d+\.\d+\.\d+) \((\d{4}-\d{2}-\d{2})', changelog, re.M)
    released_on = None
    if not heads:
        problems.append('CHANGELOG.md: no release heading "## X.Y.Z (YYYY-MM-DD)" found')
    elif heads[0][0] != release:
        problems.append(f'CHANGELOG.md: the newest release heading is {heads[0][0]}, but app/updates.py RELEASE is '
                        f'{release}')
    else:
        released_on = heads[0][1]

    road = section(planned, 'Release roadmap')
    if road is None:
        problems.append('PLANNED.md: no "## Release roadmap" section')
    else:
        listed = re.search(r'^\*\*Released:\*\*\s*$(.*)', road, re.M | re.S)
        if not listed:
            problems.append('PLANNED.md "Release roadmap": no "**Released:**" list')
        elif not re.search(r'^- ' + re.escape(release) + r' \(', listed.group(1), re.M):
            problems.append(f'PLANNED.md "Release roadmap": the Released list has no "- {release} (" entry')
        # The plan's numbered items: "3. **1.2.0, released 2026-12-07:** ..."; "1.1.x" and the like name no one
        # release and are left alone.
        for number, ver, head in re.findall(r'^(\d+)\. \*\*(\d+\.\d+\.\d+)\b([^*]*)\*\*', road, re.M):
            if version(ver) <= version(release) and 'released' not in head:
                problems.append(f'PLANNED.md "Release roadmap": item {number} ({ver}) does not say it was released')

    stand = section(claude, 'Where things stand')
    if stand is None:
        problems.append('CLAUDE.md: no "## Where things stand (YYYY-MM-DD)" section')
    else:
        d = re.match(r'## Where things stand \((\d{4}-\d{2}-\d{2})\)', stand)
        if not d:
            problems.append('CLAUDE.md: the "Where things stand" heading carries no date (YYYY-MM-DD)')
        elif released_on and d.group(1) < released_on:
            problems.append(f'CLAUDE.md: "Where things stand" is dated {d.group(1)}, before the release of {release} '
                            f'({released_on}): bring it up to date')
        # The release must be in its "Released: ..." sentence: the section also names the next version ("next:
        # 1.3.0"), which a plain search would take for the current one.
        said = re.search(r'Released:(.*?)\.(?=\s)', stand, re.S)
        if not said:
            problems.append('CLAUDE.md: "Where things stand" has no "Released: ..." sentence')
        elif not re.search(r'(?<![\d.])' + re.escape(release) + r'(?![\d.]*\d)', said.group(1)):
            problems.append(f'CLAUDE.md: "Where things stand" does not list the current release {release} under '
                            f'"Released:"')
    return problems


def there(path):
    """Whether the repository has this file, its name spelled exactly so (GitHub tells capitals apart, Windows does not)."""
    folder, name = os.path.split(os.path.join(ROOT, path))
    return os.path.isdir(folder) and name in os.listdir(folder)


def front_page(readme):
    """The pictures and links of README.md that lead nowhere (a heading's address is its words, as GitHub makes it)."""
    heads = {re.sub(r'[^\w\- ]', '', h.lower()).replace(' ', '-') for h in re.findall(r'^#+ (.+)$', readme, re.M)}
    aims = re.findall(r'\]\(([^)\s]+)\)', readme) + re.findall(r'(?:src|href)="([^"]+)"', readme)
    return [f'README.md: {a} leads nowhere' for a in aims
            if not a.startswith('http') and (a[1:] not in heads if a[0] == '#' else not there(a.split('#')[0]))]


if __name__ == '__main__':
    probs = check(read(os.path.join('app', 'updates.py')), read('CHANGELOG.md'), read('PLANNED.md'), read('CLAUDE.md'))
    probs += front_page(read('README.md'))
    for p in probs:
        print(p)
    print(f'{len(probs)} problems' if probs else 'no problems')
    sys.exit(1 if probs else 0)
