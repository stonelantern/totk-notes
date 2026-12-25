// Checks what the report says of the map's window (app/web/frames.js noteFrame, noteStep, framesSaid): how often it was drawn in
// its last seconds and why, and how evenly the browser let it, so that a map that waits for the graphics card, as beside a game
// that fills it (docs/RESEARCH.md "The map waits for the graphics card when the game fills it"), shows in a player's report alone.
//
//   node spike/test_framesteps.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

let now = 5000, drawn = 0;
const box = { width: 1200, height: 800 }, canvas = { getBoundingClientRect: () => box };
const F = loadParts(['view.js', 'frames.js'], ['mapView', 'measureView', 'pending', 'frameAnimated', 'lastFrame', 'frameWhy', 'STEP_MOST', 'noteStep', 'takeSteps', 'noteFrame', 'framesSaid', 'animate'], {
  canvas, devicePixelRatio: 1, performance: { now: () => now }, Uint32Array, UI_FPS: 30, fpsPref: 'max', INPUT_SMOOTH: 0.25, inputAt: -1, stepMapChange: () => false, requestAnimationFrame: () => {},
  render: () => { drawn++; F.frameAnimated = F.icons; }, icons: false, toRelease: [], console,
  state: { cx: 0, cz: 0, scale: 1, layer: 'surface', live: null, shown: null, facing: null } });
// The frame loop called after each of these waits (milliseconds), again and again for so many seconds, the map moving or at rest.
const play = (waits, seconds, moving = true) => { for (const end = now + seconds * 1000; now < end;) for (const w of waits) { now += w; if (moving) F.state.cx++; F.animate(); } return F.frameWhy.last && F.framesSaid(); };
const many = (n, ms) => Array(n).fill(ms), even = many(100, 1000 / 144);

let said = play(even, 4);
check('nothing to say before the first five seconds are over', said === null, said);
said = play(even, 7);
check('a map that moves evenly on a 144 Hz screen', said === '144 frames a second (view 144); steps of 7 ms, 95 in 100 within 7, the longest 7', said);
// (as measured beside the game: most steps are the screen's, one in nine waits for the card, one a second for longer: 76 a second)
said = play([...Array(9).fill([...many(8, 7), 53]).flat(), 99], 12);
check('one that waits for the graphics card', /^7[4-8] frames a second \(view 7[4-8]\); steps of 7 ms, 95 in 100 within 53, the longest 99$/.test(said), said);
said = play(many(20, 53), 12);
check('... and one that waits at every step', said === '19 frames a second (view 19); steps of 53 ms, 95 in 100 within 53, the longest 53', said);
F.icons = F.pending = true;
said = play(even, 12, false);
check('at rest, its icons\' 30 frames a second alone: the steps are the screen\'s still, those with nothing drawn too', /^(29|30) frames a second \(animated (29|30)\); steps of 7 ms, 95 in 100 within 7, the longest 7$/.test(said), said);
F.icons = false;
said = play([60000], 60);
check('back from a minimised window: a step without end', /the longest 250 or more$/.test(said), said);
said = play(even, 12);
check('... and forgotten with the next five seconds', said === '144 frames a second (view 144); steps of 7 ms, 95 in 100 within 7, the longest 7', said);
check('no more is kept of them than a count for each millisecond', F.frameSteps.n.length === 251 && drawn > 1000, [F.frameSteps.n.length, drawn]);
done();
