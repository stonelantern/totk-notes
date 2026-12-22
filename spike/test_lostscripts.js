// Checks what the page does when a script it asked for does not come (prefs.js): it loads itself again after 1.5, 3 and 6
// seconds, says so in the app's log, then shows a card with a way to try again; never on its own for ever; and nothing at
// all when every script came, or for gl.js, which core.js looks after.
//
//   node spike/test_lostscripts.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadScript } = require('./jskit');

// One load of the page in a window whose session storage is `kept` (null: it has none), with these scripts lost.
function load(kept, lost) {
  const on = {}, seen = { logged: [], stops: [], reload: [], wait: null };
  const sessionStorage = {
    getItem: (k) => { if (!kept) throw new Error('no storage'); return k in kept ? kept[k] : null; },
    setItem: (k, v) => { if (!kept) throw new Error('no storage'); kept[k] = String(v); },
    removeItem: (k) => { if (!kept) throw new Error('no storage'); delete kept[k]; },
  };
  function Storage() {}
  Storage.prototype.setItem = Storage.prototype.removeItem = () => {};
  const window = { addEventListener: (name, f, capture) => { on[name] = { f, capture }; }, localStorage: null };
  loadScript('prefs.js', {
    window, sessionStorage, Storage, XMLHttpRequest: function () { return { open() {}, send() {}, status: 0 }; },
    fetch: (url, o) => { seen.logged.push([url, JSON.parse(o.body)]); return Promise.resolve(); },
    showStop: (...a) => seen.stops.push(a), location: { reload: () => seen.reload.push(1) }, setTimeout: (f, ms) => { seen.wait = ms; seen.go = f; },
  });
  for (const src of lost) on.error.f({ target: { tagName: 'SCRIPT', getAttribute: () => src } });
  on.error.f({ target: { tagName: 'IMG', getAttribute: () => 'tile.png' } });        // (a picture that fails is not a script)
  on.error.f({ target: undefined });
  seen.capture = on.error.capture === true;
  on.DOMContentLoaded.f();
  return seen;
}

const fine = load({}, []);
check('with every script there, nothing happens', !fine.logged.length && !fine.stops.length && fine.wait === null, fine);
check('a script\'s failure is listened for where it can be heard (it does not bubble)', fine.capture);
const kept = {}, waits = [];
for (let i = 0; i < 3; i++) { const r = load(kept, ['markers.js']); waits.push(r.wait); if (i === 0) { r.go(); check('one lost: the page is loaded again', r.reload.length === 1); check('... and the app\'s log says which', r.logged.length === 1 && r.logged[0][0] === '/api/pagelog' && r.logged[0][1].what === 'script' && /markers\.js/.test(r.logged[0][1].detail), r.logged); } }
check('three times, 1.5, 3 and 6 seconds apart', waits.join() === '1500,3000,6000', waits);
const last = load(kept, ['markers.js', 'card.js']);
check('then a card says so instead, with a way to try again', last.wait === null && last.stops.length === 1 && /markers\.js, card\.js/.test(last.stops[0][1]) && last.stops[0][2].length === 1, last.stops);
last.stops[0][2][0][1]();
check('trying again by hand starts the count anew', last.reload.length === 1 && load(kept, ['markers.js']).wait === 1500);
load(kept, []);
check('and so does a start with everything there', load(kept, ['markers.js']).wait === 1500);
check('gl.js alone is left to core.js', load({}, ['gl.js']).wait === null);
const none = load(null, ['markers.js']);
check('without storage to count in it never loads itself again', none.wait === null && none.stops.length === 1, none);
done();
