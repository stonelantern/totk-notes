// Checks how the player's pins are drawn with the game's pin part (app/web/markers.js pinPhase, pinFrames, notePins;
// iconparts.py PaAppMapPinBtn_00), 2026-11-30:
// - the colour is the part's Pattern frame (0 red to 5 light blue);
// - the 40 s LoopRandom starts at a frame of each pin's own, fixed (the same pin, the same phase) and spread out;
// - a pin placed while the app watches plays In (4 frames) then Sp (to frame 90) at the game's 30 frames a second,
//   then rests; a pin there at the first reading, or after the game loaded a save, plays nothing;
// - with the game's Stamp Box up (the marks' `box`, 1.4.0), a pin that comes is the box's preview, which the game's map
//   fades in with no rings: In alone; the rings (Sp alone, no second fade) when the box closes with it kept (the Set),
//   nothing when the box took it away (a cancel); a pin that comes back as the box closes (an Edit it cancelled) fades
//   in again with no rings; a Set during the preview's fade lets the fade go on; the app's own pin plays both at once;
//   where the box is not read (null), both at once as before (seen on the game, 2026-12-21: docs/RESEARCH.md "The Stamp
//   Box's choice and its Set").
//
//   node spike/test_pinlook.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const clock = { t: 0 };
const P = loadParts(['markers.js'], ['PIN_LOOP_FRAMES', 'PIN_IN_FRAMES', 'PIN_SP_FRAMES', 'pinPlaced', 'pinPreviews', 'pinKey', 'pinPhase',
                                     'pinFrames', 'pinsBefore', 'notePins'], { UI_FPS: 30, performance: { now: () => clock.t * 1000 } });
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
const m = pin(1, 50, 50), e0 = P.pinPlaced.get(P.pinKey(m)), t0 = e0 && e0.sp;
check('a pin that appeared is being placed: In and Sp from the same moment', e0 !== undefined && e0.at === e0.sp && P.pinPlaced.size === 1, e0);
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

// The game's Stamp Box. Frames are read at the app's clock (clock.t, seconds), as the page draws them.
const frames = (m) => P.pinFrames(m, clock.t + 1e-6);
const base = [live(0, 10, 10)];
clock.t = 100;
P.notePins(base, 7, false);                                   // (a save loaded: nothing placed; the baseline)
P.notePins(base, 7, true);                                    // the box opens with a stamp chosen: nothing new
const red = pin(0, 300, 300), redLive = live(0, 300, 300);
clock.t = 101;
P.notePins([...base, redLive], 7, true);                      // its choice moved onto a pin colour: the preview
check('a pin that comes with the box up: In alone', frames(red).In === 0 && frames(red).Sp === undefined, frames(red));
check('...a preview of the box', P.pinPreviews.has(P.pinKey(red)));
clock.t = 101 + 2 / 30;
check('...half way through its In, still no rings', frames(red).In === 2 && frames(red).Sp === undefined, frames(red));
clock.t = 101 + 10 / 30;
check('...its In done: resting, no rings', frames(red).In === undefined && frames(red).Sp === undefined, frames(red));
clock.t = 104;
P.notePins([...base, redLive], 7, true);                      // the box still up, nothing changed
check('...and none while the box stays up', frames(red).Sp === undefined && P.pinPreviews.has(P.pinKey(red)), frames(red));
clock.t = 105;
P.notePins([...base, redLive], 7, false);                     // Set: the box closes, the pin kept
check('the box closed with it kept (the Set): the rings', frames(red).Sp === 0, frames(red));
check('...without a second fade (no In)', frames(red).In === undefined, frames(red));
check('...and it is no longer a preview', !P.pinPreviews.has(P.pinKey(red)));
clock.t = 105 + 45 / 30;
check('...the rings go on to frame 90', frames(red).Sp === 45, frames(red));
clock.t = 105 + 91 / 30;
check('...then rest', frames(red).Sp === undefined && !P.pinPlaced.has(P.pinKey(red)), frames(red));

const blue = pin(1, 400, 400), blueLive = live(1, 400, 400);
clock.t = 110;
P.notePins([...base, redLive], 7, true);                      // the box opens again
P.notePins([...base, redLive, blueLive], 7, true);            // a blue preview
P.notePins([...base, redLive], 7, false);                     // cancel: the box closes and takes it away
check('a cancel (the box closed, its preview gone): nothing plays', !P.pinPlaced.has(P.pinKey(blue)) && P.pinPreviews.size === 0);
P.notePins([...base, redLive, blueLive], 7, false);           // (a pin set with the box closed: the scope)
check('a pin that comes with the box closed: In and Sp together', frames(blue).In === 0 && frames(blue).Sp === 0, frames(blue));

const green = pin(3, 500, 500), greenLive = live(3, 500, 500);
clock.t = 120;
P.notePins([...base, redLive, blueLive], 7, true);
P.notePins([...base, redLive, blueLive, greenLive], 7, true, true);
check("the app's own pin with the box up: In and Sp together", frames(green).In === 0 && frames(green).Sp === 0, frames(green));
check('...not a preview', !P.pinPreviews.has(P.pinKey(green)));

const yellow = pin(2, 600, 600), yellowLive = live(2, 600, 600), purple = pin(4, 600, 600), purpleLive = live(4, 600, 600);
clock.t = 130;
P.notePins([...base, yellowLive], 8, true);                   // (another save; the box up)
P.notePins([...base, purpleLive], 8, true);                    // the box's choice moved from yellow to purple there
check('the choice moved on: the new colour is the preview, the old one is not', P.pinPreviews.has(P.pinKey(purple))
      && !P.pinPreviews.has(P.pinKey(yellow)) && !P.pinPlaced.has(P.pinKey(yellow)));
P.notePins([...base, purpleLive], 8, null);                    // the box no longer read
check('the box no longer read: no Set taken from it, no preview kept', frames(purple).Sp === undefined && P.pinPreviews.size === 0, frames(purple));
const lightBlue = pin(5, 700, 700), lightBlueLive = live(5, 700, 700);
P.notePins([...base, purpleLive, lightBlueLive], 8, null);
check('where the box is not read: In and Sp together, as before', frames(lightBlue).In === 0 && frames(lightBlue).Sp === 0, frames(lightBlue));

// Edit pin, another colour, cancel: the game's arrays lose the pin to the box's preview and get it back as the box
// closes, where its map fades it in again with no rings.
const ed = pin(4, 800, 800), edLive = live(4, 800, 800), edTo = pin(5, 800, 800), edToLive = live(5, 800, 800);
clock.t = 140;
P.notePins([...base, edLive], 9, false);                      // (another save: the pin there)
P.notePins([...base, edLive], 9, true);                       // its menu, then Edit pin: the box up
P.notePins([...base, edToLive], 9, true);                     // another colour chosen: the preview takes its place
clock.t = 141;
P.notePins([...base, edLive], 9, false);                      // cancel: the box closes, the pin back
check("an Edit cancelled: the pin back fades in, with no rings", frames(ed).In === 0 && frames(ed).Sp === undefined, frames(ed));
check('... and the preview it had gone, nothing playing for it', !P.pinPlaced.has(P.pinKey(edTo)) && P.pinPreviews.size === 0);
// A Set within the preview's fade: the fade goes on under the rings.
const quick = pin(1, 900, 900), quickLive = live(1, 900, 900);
clock.t = 150;
P.notePins([...base], 10, true);
P.notePins([...base, quickLive], 10, true);                   // the preview at 150
clock.t = 150 + 2 / 30;
P.notePins([...base, quickLive], 10, false);                  // Set two frames into its fade
check('a Set two frames into the fade: the fade goes on (In 2) with the rings starting', frames(quick).In === 2 && frames(quick).Sp === 0, frames(quick));
done();
