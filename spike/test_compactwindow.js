// Checks the Compact window's "Keep on top" (app/web/notes.js, the page with ?compact=1): on from the start (the player,
// 2026-12-25), said only once the window is on top; turned off, it stays off the next time; the hotkey's window says "On
// top" without changing what was chosen, also after its page is loaded again; a window found late (a browser's, by its title) is asked
// for again, and where none can be kept on top nothing is said until its button is pressed; a tab of an ordinary browser window asks for
// nothing by itself. How the app's own window opens is
// spike/test_hotkey.py's.
//
//   node spike/test_compactwindow.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts, loadPage } = require('./jskit');

const turn = () => new Promise((ok) => setImmediate(ok));
const settle = async () => { for (let k = 0; k < 5; k++) await turn(); };

// The whole of notes.js in a made-up window: `kept` is its storage, `can` what the server answers to "on top", `stands` whether it says that
// the window is on top as it is. own: the window's own marks: WebView2's object in the app's, the name main window's popup is given.
const APPS = { chrome: { webview: {} } }, POPUP = { name: 'totknotes-compact', chrome: {} }, TAB = { name: '', chrome: { runtime: {} } };
function open(kept, can, { search = '?compact=1', own = APPS, stands = false } = {}) {
  const els = {}, asked = [], timers = [], held = [];
  const element = () => ({ hidden: false, textContent: '', classes: new Set(), style: {}, dataset: {},
    get classList() { const c = this.classes; return { add: (n) => c.add(n), remove: (n) => c.delete(n), contains: (n) => c.has(n), toggle: (n, on) => { if (on) c.add(n); else c.delete(n); } }; },
    prepend() {}, append() {}, before() {}, appendChild() {}, querySelectorAll: () => [], addEventListener() {} });
  const localStorage = { getItem: (k) => (k in kept ? kept[k] : null), setItem: (k, v) => { kept[k] = String(v); } };
  const w = { can, stands, ...own };
  loadPage(['notes.js'], {
    $: (id) => (els[id] = els[id] || element()), URLSearchParams, location: { search }, localStorage,
    loadFlag: loadParts(['core.js'], ['loadFlag'], { localStorage }).loadFlag,
    document: { title: '', body: element(), createElement: element, querySelectorAll: () => [], addEventListener() {} },
    addEventListener() {}, setInterval() {}, state: { markers: [] }, setFollow() {}, getJSON: async () => { throw new Error('no server here'); },
    setTimeout: (fn, ms) => { timers.push([ms, fn]); return timers.length; }, clearTimeout() {},
    postJSON: async (url) => {
      asked.push(url);
      if (w.hold) await new Promise((ok) => held.push(ok));
      return { ok: url === HOW ? w.stands : typeof w.can === 'function' ? w.can(asked.length) : w.can };
    },
    get window() { return w; },
  });
  const run = async () => { while (timers.length) { timers.shift()[1](); await settle(); } };       // (its waits, at once)
  return { w, els, asked, kept, timers, held, run, pin: els.pin, says: () => (els.pin.classes.has('on') ? 'lit ' : '') + els.pin.textContent };
}
const HOW = '/api/window/topmost', ON = '/api/window/topmost?on=1', OFF = '/api/window/topmost?on=0', KEY = 'totknotes.compacttop';

(async () => {
  let c = open({}, true);
  check('nothing said before the answer', c.says() === '', c.says());
  check('asked for with no wait', c.timers.length === 1 && c.timers[0][0] === 0, c.timers.map((x) => x[0]));
  await c.run();
  check('opened: on top, and the button says so', c.asked.join() === ON && c.says() === 'lit On top', [c.asked, c.says()]);
  check('...with nothing kept: the player has chosen nothing', !(KEY in c.kept), c.kept);

  c.pin.onclick();
  check('pressed: off, said at once', c.says() === 'Keep on top', c.says());
  await settle();
  check('...asked of the window, and kept', c.asked[1] === OFF && c.kept[KEY] === '0' && c.says() === 'Keep on top', [c.asked, c.kept]);

  c = open(c.kept, true);
  await c.run();
  check('opened again: left as it was, off', c.asked.join() === HOW && c.says() === '' && c.kept[KEY] === '0', [c.asked, c.says()]);
  c.asked.length = 0;
  c.w.compactOnTop(true);
  check('the hotkey put it on top: the button says so, what was chosen stays', c.says() === 'lit On top' && c.kept[KEY] === '0', [c.says(), c.kept]);
  c.pin.onclick();
  await settle();
  check('...and one press takes it off', c.asked.join() === OFF && c.says() === 'Keep on top', [c.asked, c.says()]);
  c.pin.onclick();
  await settle();
  check('pressed again: on, and kept', c.asked[1] === ON && c.kept[KEY] === '1' && c.says() === 'lit On top', [c.asked, c.kept]);
  c = open(c.kept, true);
  await c.run();
  check('...on the next time', c.asked.join() === ON && c.says() === 'lit On top', [c.asked, c.says()]);

  // Turned off, shown on top by the hotkey, and its page loaded again: Windows says how it stands.
  c = open({ [KEY]: '0' }, true, { stands: true });
  await c.run();
  check('turned off, but on top by the hotkey, and loaded again: the button says what is, and what was chosen stays', c.asked.join() === HOW && c.says() === 'lit On top' && c.kept[KEY] === '0', [c.asked, c.says(), c.kept]);
  c.pin.onclick();
  await settle();
  check('...and one press takes it off', c.asked[1] === OFF && c.says() === 'Keep on top' && c.kept[KEY] === '0', [c.asked, c.says()]);

  // A browser's own window, found by its title a moment after the page has begun.
  c = open({}, (n) => n >= 2, { own: POPUP });
  const waits = [];
  while (c.timers.length) { const [ms, fn] = c.timers.shift(); waits.push(ms); fn(); await settle(); }
  check('not found at first: asked again a second later', c.asked.length === 2 && waits.slice(0, 2).join() === '0,1000' && c.says() === 'lit On top', [c.asked, waits, c.says()]);

  // A tab of an ordinary browser window, whose other tabs would go over the game with it.
  for (const kept of [{}, { [KEY]: '0' }, { [KEY]: '1' }]) {
    c = open(kept, true, { own: TAB, stands: true });
    await c.run();
    check(`a tab, ${KEY in kept ? `with ${kept[KEY]} kept` : 'with nothing kept'}: nothing by itself`, c.asked.length === 0 && c.says() === '', [c.asked, c.says()]);
  }
  c.pin.onclick();
  await settle();
  check('...only at a press', c.asked.join() === ON && c.says() === 'lit On top', [c.asked, c.says()]);

  // One that cannot be done.
  c = open({}, false);
  await c.run();
  check('a window that cannot be: three tries, and the button as it was', c.asked.length === 3 && c.says() === '' && !(KEY in c.kept), [c.asked, c.says()]);
  c.pin.onclick();
  await settle();
  check('...pressed: says it is not available, and keeps nothing', c.says() === 'Not available here' && !(KEY in c.kept), [c.says(), c.kept]);

  // Pressed while the page's own question is on its way: the player's press counts.
  c = open({}, true);
  c.w.hold = true;
  c.timers.shift()[1]();
  await settle();
  c.w.hold = false;
  c.pin.onclick();
  await settle();
  c.pin.onclick();
  await settle();
  check('(its answer is still to come)', c.held.length === 1 && c.asked.join() === [ON, ON, OFF].join(), [c.held.length, c.asked]);
  c.held[0]();
  await settle();
  check('turned off before the first answer came: stays off', c.says() === 'Keep on top' && c.kept[KEY] === '0', [c.says(), c.kept, c.asked]);

  c = open({}, true, { search: '' });
  await c.run();
  check('the main window asks for nothing', c.asked.length === 0, c.asked);
  done();
})();
