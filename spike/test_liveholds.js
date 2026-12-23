// Checks how the page keeps the game's live medallions, Last Location and R.I.P., and the dispensers' items
// (app/web/main.js noteMedallions, noteSpots, noteSeen): the save's while the game does not run or before they were
// first read; the game's as soon as they are; and, while the game runs, the last ones read through a moment they
// cannot be (a loading screen, a save loading), not the save's (the player's list of 2026-11-30, 11: they fell back to
// the save's at every loading screen). Once the game stops, the save's again.
//
//   node spike/test_liveholds.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const saved = { medallions: [{ pos: [1, 2, 3] }], lastloc: { pos: [9, 9, 9] }, rip: { pos: [8, 8, 8] }, seen: { 4: '01' } };
const state = { medallions: saved.medallions, medallionsSaved: saved.medallions, lastLocationSaved: saved.lastloc,
  ripSaved: saved.rip, lastLocation: saved.lastloc, rip: saved.rip, seen: saved.seen };
const P = loadParts(['main.js'], ['medallionsLive', 'noteMedallions', 'spotsLive', 'noteSpots', 'liveSeen', 'noteSeen'], {
  state, updateQuestMarkers: () => {}, draw: () => {},
});
P.savedSeen = saved.seen;

const live = { medallions: [{ pos: [5, 5, 5] }], spots: { lastloc: { pos: [7, 7, 7] }, rip: null }, seen: { 4: '11' } };
function reading(running, readable) {
  const r = { running, medallions: readable ? live.medallions : null, spots: readable ? live.spots : null,
    seen: readable ? live.seen : null };
  P.noteMedallions(r); P.noteSpots(r); P.noteSeen(r);
}
const shows = (what) => JSON.stringify(what);

reading(true, false);
check('the game running, nothing read yet: the save\'s medallions', shows(state.medallions) === shows(saved.medallions));
check('... the save\'s Last Location', shows(state.lastLocation) === shows(saved.lastloc));
check('... the save\'s dispenser items', shows(state.seen) === shows(saved.seen));
reading(true, true);
check('read live: the game\'s medallions', shows(state.medallions) === shows(live.medallions));
check('... the game\'s Last Location and R.I.P.', shows(state.lastLocation) === shows(live.spots.lastloc) && state.rip === null);
check('... the game\'s dispenser items', shows(state.seen) === shows(live.seen));
reading(true, false);
check('a loading screen (not readable, the game running): the medallions stay the game\'s',
  shows(state.medallions) === shows(live.medallions), state.medallions);
check('... the Last Location and R.I.P. stay the game\'s', shows(state.lastLocation) === shows(live.spots.lastloc) && state.rip === null,
  [state.lastLocation, state.rip]);
check('... the dispenser items stay the game\'s', shows(state.seen) === shows(live.seen), state.seen);
reading(false, false);
check('the game stopped: the save\'s medallions', shows(state.medallions) === shows(saved.medallions), state.medallions);
check('... the save\'s Last Location and R.I.P.', shows(state.lastLocation) === shows(saved.lastloc) && shows(state.rip) === shows(saved.rip));
check('... the save\'s dispenser items', shows(state.seen) === shows(saved.seen), state.seen);

// The stamps and pins (app/web/stamps.js applyMarks): the same rule, and the save's pins once the game stops (none
// showed without the game before).
const ms = { stamps: [], pins: [], stampsSaved: [{ pos: [1, 1], layer: 'surface', symbol: 2 }],
  pinsSaved: [{ pos: [3, 4], y: 5, layer: 'surface', colour: 1 }], running: true };
const noted = [];
const fetching = { during: null };
const M = loadParts(['stamps.js'], ['marksLive', 'applyMarks', 'postMarks'], {
  fetch: () => { fetching.during = M.marksLive.posting; return Promise.resolve({ json: () => ({ ok: true, live: true, stamps: [], pins: [] }) }); },
  state: ms, marksLost: () => {}, updateQuestMarkers: () => {}, renderFilters: () => {}, draw: () => {},
  notePins: (pins, loaded, box, mine) => noted.push({ box, mine }), pinsBefore: null,
});
const marks = { live: true, loaded: null, stamps: [{ pos: [9, 9], layer: 'sky', symbol: 0, slot: 3 }],
  pins: [{ pos: [7, 7], y: 1, layer: 'surface', colour: 4, slot: 0 }] };
M.applyMarks(marks);
check('marks read live: the game\'s pins and stamps', shows(ms.pins) === shows(marks.pins) && shows(ms.stamps) === shows(marks.stamps));
M.applyMarks({ live: false });
check('not readable while the game runs: they stay the game\'s', shows(ms.pins) === shows(marks.pins), ms.pins);
ms.running = false;
M.applyMarks({ live: false });
check('the game stopped: the save\'s pins', shows(ms.pins) === shows(ms.pinsSaved), ms.pins);
check('... and the save\'s stamps', shows(ms.stamps) === shows(ms.stampsSaved), ms.stamps);
ms.running = true;
M.applyMarks(marks);
check('the game read again: its own once more', shows(ms.pins) === shows(marks.pins), ms.pins);
// A pin the app places itself is its own however it first comes (markers.js notePins never takes it for the game's
// Stamp Box's preview): in the reply to its change, and in a reading taken while that change is under way.
M.applyMarks({ ...marks, box: true });
check("a reading with the game's box up: its state passed on, not the app's own", noted.at(-1).box === true && noted.at(-1).mine === false, noted.at(-1));
M.applyMarks({ ...marks, box: true }, true);
check("the reply to the app's own change: its own", noted.at(-1).mine === true, noted.at(-1));
M.marksLive.posting = 1;
M.applyMarks({ ...marks, box: true });
check("a reading taken while the app's own change is under way: its own too", noted.at(-1).mine === true, noted.at(-1));
M.marksLive.posting = 0;
(async () => {
  const err = await M.postMarks({ action: 'pin', pos: [1, 2], layer: 'surface', colour: 0 });
  check("the app's own change counted while it is under way, and not after", err === '' && fetching.during === 1
        && M.marksLive.posting === 0, [err, fetching.during, M.marksLive.posting]);
})();

// What the upgraded chests hold (main.js noteDone): the game's, at its live weapon level, while what is found is read
// live; the save's again once it is not.
(async () => {
  const ds = { loot: { 0: ['saved'] }, stats: null };
  const reply = { ver: 1, done: '01', states: '00', loot: { 0: ['live'] }, stats: { weapon_level: 3 } };
  const D = loadParts(['main.js'], ['savedDone', 'savedStats', 'mergedStats', 'liveDone', 'serverDone', 'setDone', 'doneChanged', 'noteDone'], {
    state: ds, renderFilters: () => {}, draw: () => {}, renderStats: () => {},
    getJSON: () => Promise.resolve(reply),
  });
  D.savedDone = '00'; D.savedLoot = { 0: ['saved'] }; D.savedStats = {};
  D.noteDone({ dv: 1 });
  for (let i = 0; i < 5; i++) await Promise.resolve();
  check('live: the game\'s chest contents', shows(ds.loot) === shows(reply.loot), ds.loot);
  check('live: what is found is the game\'s', ds.done === '01', ds.done);
  D.noteDone({ dv: null });
  check('live off: the save\'s chest contents again', shows(ds.loot) === shows({ 0: ['saved'] }), ds.loot);
  check('live off: what is found is the save\'s again', ds.done === '00', ds.done);
  // The voice memories' own digits stand after the server's, and a change of only those keeps the server's.
  D.voiceDone = () => '10';
  D.setDone('01');
  check('the voice memories come after the server\'s', ds.done === '0110', ds.done);
  D.voiceDone = () => '11';
  D.setDone();
  check('one found: the server\'s as they were', ds.done === '0111', ds.done);
  done();
})();
