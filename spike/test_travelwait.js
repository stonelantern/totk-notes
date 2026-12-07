// Checks the card's side of a travel that waits for the game (app/web/card.js waitForGame; the server's side is
// livedata._wait_for_game, checked by spike/test_fasttravel.py). The game can pause whenever its window is not in front
// (assume_focus = 0), and a click on the app does that, so the server waits for the player to click the game. What
// must hold here: the card says so and its Travel becomes Cancel at once; the countdown changes only the message line
// (a whole re-render twice a second would wipe a note being typed); the card closes when Link went and says why when
// he did not; an answer that is not this wait's is not taken for it; and the card of another place is left alone.
//
//   node spike/test_travelwait.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const timers = [];
let replies = [], renders = 0, closed = 0, down = false;
const msg = { textContent: '', hidden: true };
const focus = { icons: new Set(), route: false };
const state = { live: [0, 0, 0], canTravel: true, travelOpen: { 0: '1', 1: '1' } };
const TYPES = { shrine: {}, lightroot: {} };
const C = loadParts(['card.js'], ['card', 'cardActions', 'canTravelTo', 'waitForGame', 'cardShowsKey'], {
  TYPES, focus, state,
  markerKey: (m) => m.key, noteAllowed: () => false, pinNote: () => '',
  setTimeout: (fn) => timers.push(fn),
  fetch: () => (down ? Promise.reject(new Error('no server')) : Promise.resolve({ json: () => replies.shift() })),
  renderCard: () => { renders++; },
  closeCard: () => { closed++; },
});
const shrine = { type: 'shrine', key: 'Dungeon133', layer: 'surface', pos: [0, 0, 0] };
C.card.m = shrine;
C.card.key = 'k133';
C.card.el = { hidden: false, querySelector: (q) => (q === '.cmsg' ? msg : null) };

// Runs the card's queued polls, each with the server's next reply, until none is left.
async function settle() {
  while (timers.length) {
    timers.shift()();
    for (let i = 0; i < 5; i++) await Promise.resolve();
  }
}

(async () => {
  const acts = () => C.cardActions(shrine, true, 0).map((a) => a[0]).filter((a) => a.startsWith('travel')).join(',');
  check('before: Travel', acts() === 'travel');
  C.waitForGame('Dungeon133', 7, 'Click the game to travel there.');
  check('waiting: the card says so at once', C.card.said && C.card.said.text === 'Click the game to travel there.' && renders === 1);
  check('  and Travel is now Cancel', acts() === 'travelcancel');
  state.canTravel = false;
  check('  Cancel stays while the app cannot offer Travel (the game paused, its row not ok)', acts() === 'travelcancel');
  state.canTravel = true;
  check('  the card of another place keeps its Travel', C.cardActions({ type: 'shrine', key: 'Dungeon001' }, true, 1).some((a) => a[0] === 'travel'));

  replies = [{ waiting: true, n: 7, left: 41.2 }];
  timers.shift()();
  for (let i = 0; i < 5; i++) await Promise.resolve();
  check('the countdown changes only the message line', msg.textContent === 'Click the game to travel there. (42 s)' && renders === 1,
        `${msg.textContent} / ${renders}`);
  replies = [{ waiting: true, going: true, n: 7, left: 0 }, { waiting: false, n: 7, last: { n: 7, ok: true } }];
  timers.shift()();
  for (let i = 0; i < 5; i++) await Promise.resolve();
  check('once the game is clicked: Travelling..., no longer a countdown', msg.textContent === 'Travelling...', msg.textContent);
  await settle();
  check('Link went: the card closes, and the wait is over', closed === 1 && C.card.wait === null && acts() === 'travel');

  C.waitForGame('Dungeon133', 8, 'Click the game to travel there.');
  replies = [{ waiting: false, n: 8, last: { n: 8, ok: false, why: 'Close the inventory first, then press Travel.' } }];
  await settle();
  check('refused after the click: the card says why, and Travel is back',
        C.card.said.text === 'Close the inventory first, then press Travel.' && closed === 1 && acts() === 'travel');

  C.waitForGame('Dungeon133', 9, 'Click the game to travel there.');
  replies = [{ waiting: false, n: 10, last: { n: 10, ok: true } }];
  await settle();
  check('an outcome numbered for another wait is not taken for this one', closed === 1
        && C.card.said.text === 'It did not go through. Link has not moved.', C.card.said.text);

  C.waitForGame('Dungeon133', 11, 'Click the game to travel there.');
  C.card.m = { type: 'shrine', key: 'Dungeon001' };
  replies = [{ waiting: false, n: 11, last: { n: 11, ok: true } }];
  const before = renders;
  await settle();
  check('the card now shows another place: its card is not closed or written over', closed === 1 && renders === before);
  check('  and the wait is over all the same', C.card.wait === null);

  C.card.m = shrine;
  C.waitForGame('Dungeon133', 12, 'Click the game to travel there.');
  down = true;                       // (every request now fails, as with the server gone)
  let tries = 0;
  for (; tries < 200 && timers.length; tries++) {
    timers.shift()();
    for (let j = 0; j < 5; j++) await Promise.resolve();
  }
  down = false;
  check('the server gone: the card stops asking after a while and says so',
        timers.length === 0 && tries < 200 && C.card.wait === null && /lost touch/.test(C.card.said.text), `${tries} ${C.card.said.text}`);
  done();
})();
