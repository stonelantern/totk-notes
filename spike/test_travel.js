// Checks how the page follows a fast travel's loading screen (app/web/travel.js: noteLoad, changeStart, warpIconLook), the
// shipped functions cut out of frames.js (jskit.loadParts) and fed made-up live readings. What they must do is what
// the page's scripts say they do: each animation's start is the reading's time minus its frame / 30; a frame that goes back is
// the animation played again, not a new start; one reading without the screen's frames does not close it, LOAD_WAIT
// seconds of them do (audit 2026-11-17 R-1: a travel that waited for a close that never came kept the arrow hidden);
// the map change starts where the game's counter says, else TRAVEL.change frames after the Warp, and never after the
// screen's Out.
//
//   node spike/test_travel.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

let clock = 100;                // the page's clock, seconds
const A = loadParts(['core.js', 'images.js', 'frames.js', 'travel.js'], ['UI_FPS', 'PARTS', 'clockOffset', 'loadClock', 'LOAD_WAIT', 'LOAD_SPAN', 'TRAVEL',
                               'noteLoad', 'changeStart', 'warpIconLook'], { performance: { now: () => clock * 1000 } });
const near = (a, b) => a != null && Math.abs(a - b) < 1e-9;
const c = A.loadClock;

check('the timings are the game\'s 30 frames a second', A.UI_FPS === 30 && A.TRAVEL.change === 23.4, [A.UI_FPS, A.TRAVEL]);

// No clock offset yet: the screen's state is followed, its frames' times wait for one.
A.noteLoad({ load: { on: false }, t: 50 });
check('no screen: nothing open', c.ok && !c.on && !c.closed);
A.clockOffset = 50;             // the page's clock is the server's plus 50 s
A.noteLoad({ load: { on: true, warp: 0, change: null, out: null }, t: 50 });
check('a screen opens at the reading\'s time on the page\'s clock', c.on && c.opened === 100 && !c.closed, c);
check('its Warp starts at that time less its frame', near(c.warp0, 100), c.warp0);
A.noteLoad({ load: { on: true, warp: 30, change: null, out: null }, t: 51 });
check('a later reading at the frame due: the same start', near(c.warp0, 100), c.warp0);
A.noteLoad({ load: { on: true, warp: 45, change: null, out: null }, t: 51.4 });
// (frame 45 at 101.4 s says the Warp began at 99.9, 0.1 s earlier: the start moves 0.3 of the way, to 99.97)
check('a reading that disagrees moves the start part of the way', near(c.warp0, 100 - 0.1 * 0.3), c.warp0);
const before = c.warp0;
A.noteLoad({ load: { on: true, warp: 5, change: null, out: null }, t: 52 });
check('a frame that goes back is the animation played again, not a new start', c.warp0 === before && c.frame.warp0 === 45, c);
A.noteLoad({ load: { on: true, warp: 45, change: 0, out: null }, t: 52 });
check('a frame that stays (played to its end) is not read again', c.warp0 === before, c.warp0);
check('the map change starts when its counter says', near(c.change0, 102), c.change0);
check('changeStart: the game\'s counter', near(A.changeStart(), 102), A.changeStart());

// One reading without the frames does not end the travel; LOAD_WAIT seconds of them do (R-1).
clock = 103;
A.noteLoad({ load: null, t: 53 });
check('one reading lost: still open', c.on && !c.closed && !c.ok, c);
clock = 103 + A.LOAD_WAIT - 0.5;
A.noteLoad({ load: null, t: 55 });
check('lost for less than LOAD_WAIT: still open', c.on && !c.closed);
A.noteLoad({ load: { on: true, warp: 45, change: 30, out: null }, t: 55.5 });
check('the frames back: the wait starts again', c.on && c.lostAt == null && c.ok, c.lostAt);
clock = 110;
A.noteLoad({ load: null, t: 60 });
clock = 110 + A.LOAD_WAIT;
A.noteLoad({ load: null, t: 63 });
check('lost for LOAD_WAIT seconds: closed, at the page\'s time', !c.on && c.closed && c.closedAt === 110 + A.LOAD_WAIT, c);

// A new screen: a new travel, with fresh starts.
A.noteLoad({ load: { on: true, warp: 3, change: null, out: null }, t: 70 });
check('the next screen is a new travel', c.on && !c.closed && c.opened === 120 && near(c.warp0, 120 - 0.1) && c.change0 == null, c);
check('changeStart: no counter for the map change, TRAVEL.change frames after the Warp',
      near(A.changeStart(), 120 - 0.1 + 23.4 / 30), A.changeStart());
A.noteLoad({ load: { on: true, warp: 20, change: null, out: 6 }, t: 70.3 });
check('changeStart: never after the screen\'s Out', near(c.out0, 70.3 + 50 - 0.2) && near(A.changeStart(), c.out0), [c.out0, A.changeStart()]);
A.noteLoad({ load: { on: false }, t: 71 });
check('the screen closes at the reading\'s time', !c.on && c.closed && c.closedAt === 121, c);
A.noteLoad({ load: null, t: 72 });
check('no frames with no screen open: nothing changes', c.closed && c.closedAt === 121);

// The pan's way: from the two map panes, once the Warp is at its frame 20 (before it they may hold the last travel's).
A.noteLoad({ load: { on: true, warp: 10, pan: [[0, 0], [30, 40]] }, t: 80 });
check('the pan\'s way is not taken before the Warp\'s frame 20', c.dir === null);
A.noteLoad({ load: { on: true, warp: 20, pan: [[0, 0], [30, 40]] }, t: 80.33 });
check('then: the new map\'s pane\'s way', c.dir && near(c.dir.x, 0.6) && near(c.dir.y, 0.8), c.dir);

// The loading screen icon's In, from the game's own animation (PARTS): its size and alpha by frame, interpolated.
check('no animation read: full size', JSON.stringify(A.warpIconLook(3)) === '{"scale":1,"alpha":1}');
A.PARTS = { PaLoadingFadeMapIconPlayer_00: { states: { In: [{ P_IconL_01: { w: 0, alpha: 0 } }, { P_IconL_01: { w: 36, alpha: 0.5 } },
                                                            { P_IconL_01: { w: 72, alpha: 1 } }] } } };
const look = A.warpIconLook(0.5);
check('the In between its frames', near(look.scale, 0.25) && near(look.alpha, 0.25), look);
check('past its end: full size', JSON.stringify(A.warpIconLook(5)) === '{"scale":1,"alpha":1}');

done();
