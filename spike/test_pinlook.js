// Checks how the player's pins are drawn with the game's pin part (app/web/markers.js pinPhase, pinFrames, notePins;
// iconparts.py PaAppMapPinBtn_00), 2026-11-30:
// - the colour is the part's Pattern frame (0 red to 5 light blue);
// - the 40 s LoopRandom starts at a frame of each pin's own, fixed (the same pin, the same phase) and spread out;
// - a pin placed while the app watches plays In (4 frames) then Sp (to frame 90) at the game's 30 frames a second,
//   then rests; a pin there at the first reading, or after the game loaded a save, plays nothing.
//
//   node spike/test_pinlook.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const P = loadParts(['markers.js'], ['PIN_LOOP_FRAMES', 'PIN_IN_FRAMES', 'PIN_SP_FRAMES', 'pinPlaced', 'pinKey', 'pinPhase',
                                     'pinFrames', 'pinsBefore', 'notePins'], { UI_FPS: 30, performance: { now: () => 0 } });
const pin = (colour, x, z) => ({ type: 'pin', pin: colour, layer: 'surface', pos: [x, 100, z] });
const live = (colour, x, z) => ({ colour, layer: 'surface', pos: [x, z], y: 100 });

// (the Legend draws the kind from a marker at no place: panel.js legendIconDrawn; it threw, audit 2026-11-30)
check('a pin at no place (the Legend\'s): red, at the loop\'s start, not being placed',
      JSON.stringify(P.pinFrames({ type: 'pin' }, 0)) === '{"Pattern":0}' && P.pinPhase({ type: 'pin' }) === 0);
check('the colour is the Pattern frame', P.pinFrames(pin(3, 0, 0), 0).Pattern === 3 && P.pinFrames({ ...pin(0, 0, 0), pin: undefined }, 0).Pattern === 0);
const ph = [0, 1, 2, 3, 4, 5].map((c) => P.pinPhase(pin(c, 100 * c, 7)));
check('each pin\'s loop phase is within the loop (40 s)', ph.every((p) => p >= 0 && p < 40), ph);
check('...the same pin keeps its phase', P.pinPhase(pin(2, 200, 7)) === ph[2]);
check('...and pins do not share one', new Set(ph.map((p) => p.toFixed(3))).size === 6, ph);

// placing, a second apart readings
P.notePins([live(0, 10, 10)], 5);
check('the first reading: nothing is being placed', P.pinPlaced.size === 0);
P.notePins([live(0, 10, 10), live(1, 50, 50)], 5);
const m = pin(1, 50, 50), t0 = P.pinPlaced.get(P.pinKey(m));
check('a pin that appeared is being placed', t0 !== undefined && P.pinPlaced.size === 1);
const at = (frame) => P.pinFrames(m, t0 + frame / 30 + 1e-6);
check('frame 0: In and Sp start', at(0).In === 0 && at(0).Sp === 0);
check('frame 2: half way through In', at(2).In === 2 && at(2).Sp === 2);
check('frame 20: In done, Sp at 20', at(20).In === 4 && at(20).Sp === 20, at(20));
check('frame 90: the last of Sp', at(90).Sp === 90);
const after = at(91);
check('after it: resting (no In or Sp), and no longer being placed', after.In === undefined && after.Sp === undefined && P.pinPlaced.size === 0, after);
P.notePins([live(0, 10, 10), live(1, 50, 50), live(2, 90, 90)], 6);
check('a pin that appeared as the game loaded a save: not placed', P.pinPlaced.size === 0);
P.notePins([live(0, 10, 10), live(1, 50, 50), live(2, 90, 90), live(3, 0, 0)], 6);
check('...the next one after it is', P.pinPlaced.has(P.pinKey(pin(3, 0, 0))));
done();
