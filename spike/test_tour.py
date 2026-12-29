"""Checks the first-start tour (app/web/tour.js) against the page: every element a tip points at, and every panel tab it
opens, is in index.html, so that renaming or moving one of them shows here, not as a tip pointing at nothing (the
tour then shows its card in the middle without a ring, which is easy to miss). The tours of the book's pages point at
what these draw: test_pagetour.js has them on the page itself.

  test_tour.py     runs every check; exit code 1 if one fails
"""
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from testkit import check, done  # noqa: E402

WEB = os.path.join(HERE, '..', 'app', 'web')


def main():
    tour = open(os.path.join(WEB, 'tour.js'), encoding='utf-8').read()
    page = open(os.path.join(WEB, 'index.html'), encoding='utf-8').read()
    ids = set(re.findall(r'\bid="([^"]+)"', page))
    panes = set(re.findall(r'data-pane="([^"]+)"', page))
    classes = {c for names in re.findall(r'\bclass="([^"]+)"', page) for c in names.split()}
    first = tour[tour.index('start: { seen:'):tour.index('voice: { seen:')]
    targets = re.findall(r"\b(?:at|also): '([^']+)'", first)
    check('the tour points at things', len(targets) >= 6, targets)
    for sel in targets:
        # Each name of the selector: an id, a class, or an attribute with its value.
        names = re.findall(r'#([\w-]+)', sel), re.findall(r'\.([a-z][\w-]*)', sel), re.findall(r'\[([\w-]+="[^"]+")\]', sel)
        gone = [i for i in names[0] if i not in ids] + [c for c in names[1] if c not in classes] + [a for a in names[2] if a not in page]
        check(f'{sel}: what it names is in the page', any(names) and not gone, gone)
    for p in re.findall(r"\bpane: '(\w+)'", tour):
        check(f'the tab a tip opens ({p}) is in the page', p in panes, p)
    check('the gear opens the tour again', 'tourbtn' in ids and "$('tourbtn')" in tour)
    check('the tour is loaded, after the panel it uses', page.find('src="tour.js"') > page.find('src="main.js"') > 0)
    done()


if __name__ == '__main__':
    main()
