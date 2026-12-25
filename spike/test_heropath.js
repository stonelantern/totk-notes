// Checks how the page puts the server's Hero's Path replies together (app/web/heropath.js mergeHeroPath, cut out of the
// shipped file): a whole path, new points after the page's newest (which the server sends again), a full ring dropping
// its oldest, and replies that do not follow from what the page holds (then null: the page asks for the whole path).
// The server's side is spike/test_heropath.py. And that its bar comes up in front of an icon's card.
//
//   node spike/test_heropath.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const X = loadParts('heropath.js', ['mergeHeroPath']);
const pts = (...xs) => xs.flatMap((x) => [x, 0, 1]);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

let m = X.mergeHeroPath(null, { epoch: 1, first: 0, from: 0, points: pts(1, 2, 3) });
check('a whole path: taken as it is', m && same(m.points, pts(1, 2, 3)) && m.first === 0, m);
const have = { points: pts(1, 2, 3), first: 0, epoch: 1 };
m = X.mergeHeroPath(have, { epoch: 1, first: 0, from: 2, points: pts(30, 4, 5) });
check('new points: the newest again (rewritten) and the rest after it', m && same(m.points, pts(1, 2, 30, 4, 5)) && m.first === 0, m);
m = X.mergeHeroPath({ points: pts(5, 6, 7, 8), first: 10, epoch: 2 }, { epoch: 2, first: 12, from: 13, points: pts(8, 9, 10) });
check('a full ring: the oldest dropped, the new added', m && same(m.points, pts(7, 8, 9, 10)) && m.first === 12, m);
check('another reading: asked for whole', X.mergeHeroPath(have, { epoch: 2, first: 0, from: 2, points: pts(3) }) === null);
check('nothing held: asked for whole', X.mergeHeroPath(null, { epoch: 1, first: 0, from: 2, points: pts(3) }) === null);
check('a reply past what the page holds: asked for whole', X.mergeHeroPath(have, { epoch: 1, first: 0, from: 5, points: pts(9) }) === null);
check('a reply whose oldest is before the page\'s: asked for whole',
      X.mergeHeroPath({ points: pts(5, 6), first: 10, epoch: 1 }, { epoch: 1, first: 8, from: 11, points: pts(6) }) === null);

// Its bar at the map's foot, asked for at every frame: in front of an open card where it comes up (card.js toFront), and only then.
{
  let bar = null, front = 0;
  const B = loadParts('heropath.js', ['heroPathBar'], { $: () => bar, updateHeroBar() {}, toFront: (el) => { if (el === bar) front++; },
    document: { createElement: () => ({ hidden: false, querySelector: () => ({ addEventListener() {} }), querySelectorAll: () => [] }), body: { appendChild: (el) => { bar = el; } } } });
  B.heroPathBar(false);
  check('the path off: no bar', bar === null);
  for (let i = 0; i < 3; i++) B.heroPathBar(true);
  check('on: its bar comes up in front, once', bar && bar.hidden === false && front === 1, front);
  B.heroPathBar(false);
  check('off again: gone', bar.hidden === true && front === 1, front);
  B.heroPathBar(true);
  check('... and on: in front again', bar.hidden === false && front === 2, front);
}
done();
