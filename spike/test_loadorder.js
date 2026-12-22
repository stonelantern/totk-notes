// Checks the page's load order (index.html): main() starts as main.js loads, with the scripts after it still to come,
// so what it starts must wait for them (main.js pageReady), and a frame asked for before they have come must not reach
// them (2026-12-22: with a script slow to come the page stopped on "The map's data did not load: COMPACT is not
// defined", the frames threw on focusActive and renderGL, the live stream's handler on sessionWatch;
// spike/loadorder.py shows it on the real page, each script after main.js held back). A script that never comes must
// not leave the page waiting with no word.
//
//   node spike/test_loadorder.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, loadParts, cutParts } = require('./jskit');
const { declaredNames, stop } = require('./jsnames');

const WEB = path.join(__dirname, '..', 'app', 'web');
const order = [...fs.readFileSync(path.join(WEB, 'index.html'), 'utf8').matchAll(/<script src="([^"]+)"><\/script>/g)].map((m) => m[1]);
const later = order.slice(order.indexOf('main.js') + 1);

// Code without its comments and strings, for finding the names it uses (a template string's ${...} is code: kept).
function bare(code) {
  let out = '';
  for (let k = 0; k < code.length; k++) {
    const c = code[k], n = code[k + 1];
    if (c === '/' && n === '/') { const e = code.indexOf('\n', k); k = e < 0 ? code.length : e - 1; continue; }
    if (c === '/' && n === '*') { const e = code.indexOf('*/', k + 2); k = e < 0 ? code.length : e + 1; continue; }
    if (c === '"' || c === "'") { for (k++; k < code.length && code[k] !== c; k++) if (code[k] === '\\') k++; out += ' '; continue; }
    if (c === '`') {
      for (k++; k < code.length && code[k] !== '`'; k++) {
        if (code[k] === '\\') { k++; continue; }
        if (code[k] === '$' && code[k + 1] === '{') {
          let depth = 1, e = k + 2;
          for (; e < code.length && depth; e++) depth += code[e] === '{' ? 1 : code[e] === '}' ? -1 : 0;
          out += ' ' + bare(code.slice(k + 2, e - 1)) + ' ';
          k = e - 1;
        }
      }
      out += ' ';
      continue;
    }
    out += c;
  }
  return out;
}

// What a promise has done after the microtasks it can run without a timer: null (waiting), 'went on' or 'stopped: why'.
async function outcome(p) {
  let got = null;
  p.then(() => { got = 'went on'; }, (e) => { got = `stopped: ${e.message}`; });
  for (let i = 0; i < 10; i++) await Promise.resolve();
  return got;
}

(async () => {
  check('the page loads scripts after main.js (what this check is about)', order.includes('main.js') && later.length > 0, order);
  // The names the scripts after main.js declare at their top level, the engine's own list (jsnames.js), and which
  // script declares each.
  const lateNames = new Map();
  for (const f of later) {
    const r = await declaredNames(fs.readFileSync(path.join(WEB, f), 'utf8'), f);
    if (r.error) check(`${f} parses`, false, r.error);
    for (const n of r.names) if (!lateNames.has(n)) lateNames.set(n, f);
  }
  check(`the scripts after main.js declare their names (${lateNames.size})`, lateNames.size > 200, lateNames.size);
  const lateUsed = (code) => [...new Set([...code.matchAll(/(?<![\w$.])[A-Za-z_$][\w$]*/g)].map((m) => m[0]))]
    .filter((name) => lateNames.has(name)).map((name) => `${name} (${lateNames.get(name)})`);

  // 1. main() reaches no name of a later script before it has waited for them.
  const main = bare(cutParts('main.js', ['main']));
  const at = main.indexOf('await pageReady()');
  check('main() waits for the page\'s scripts once, in its code (await pageReady())', at > 0 && main.indexOf('await pageReady()', at + 1) < 0, at);
  if (at > 0) {
    check('before that wait, main() uses no name a script after main.js declares', lateUsed(main.slice(0, at)).length === 0,
          lateUsed(main.slice(0, at)));
    check('(after it, it does: without the wait they are reached before they come)', lateUsed(main.slice(at)).length > 0);
  }

  // 2. The wait: over once the page's scripts have run (DOMContentLoaded), at once if they had already; a script that
  // never comes stops it (main().catch then shows the card with its Try again) after longer than the longest start seen,
  // 31 s with every script after main.js held back a second (spike/loadorder.py).
  const heard = {}, timers = [], cleared = [];
  const fake = (readyState) => ({
    document: { readyState, addEventListener: (name, f) => { heard[name] = f; } },
    setTimeout: (f, ms) => { timers.push({ f, ms }); return timers.length; },
    clearTimeout: (id) => { cleared.push(id); },
  });
  const parts = ['pageLoaded', 'PAGE_WAIT_MS', 'pageReady'];
  let P = loadParts('main.js', parts, fake('loading'));
  let ready = P.pageReady();
  check('while the page loads, main() waits', (await outcome(ready)) === null);
  check('... until the page\'s scripts have run (DOMContentLoaded)', typeof heard.DOMContentLoaded === 'function');
  if (heard.DOMContentLoaded) heard.DOMContentLoaded();
  check('... and goes on then', (await outcome(ready)) === 'went on');
  check('... its watch for a script that never comes ended then', timers.length === 1 && cleared.includes(1), { timers: timers.length, cleared });
  for (const readyState of ['interactive', 'complete']) {
    P = loadParts('main.js', parts, fake(readyState));
    check(`once the page has loaded (${readyState}), it does not wait`, (await outcome(P.pageReady())) === 'went on');
  }
  timers.length = cleared.length = 0;
  P = loadParts('main.js', parts, fake('loading'));
  ready = P.pageReady();
  check('a script that never comes: the wait is watched, longer than the longest start seen (31 s)',
        timers.length === 1 && timers[0].ms > 31000, timers.map((t) => t.ms));
  if (timers.length) timers[0].f();
  const stopped = await outcome(ready);
  check('... and stops main() when its time is up, saying why', /^stopped: .*script/.test(stopped || ''), stopped);

  // 3. A frame asked for before the renderer (mapgl.js) has come: nothing drawn, nothing thrown; drawn once it has.
  let measured = 0, drew = 0, threw = null;
  const R = loadParts('markers.js', ['render'], { measureView: () => { measured++; }, toRelease: [], GLR: { release() {} } });
  try { R.render(); } catch (e) { threw = e.message; }
  check('a frame asked for before mapgl.js has come does not throw', threw === null, threw);
  R.renderGL = () => { drew++; };
  R.render();
  check('... and once it has, the frame is drawn', drew === 1 && measured === 1, { drew, measured });

  // 4. The Compendium's pinned places in a frame drawn before focus.js has come: nothing pinned yet, nothing thrown.
  const calls = [];
  const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : (...a) => calls.push(k)), set: (t, k, v) => { t[k] = v; return true; } });
  const E = loadParts('compendium.js', ['ENTRY_PIN_SIZE', 'drawEntryPins'], {
    state: { hideIcons: false, layer: 'surface', markers: [{ type: 'entrypin', layer: 'surface', pos: [10, 0, 20], actor: 'Dummy' }] },
    ctx, mapView: { w: 400, h: 300 }, iconScale: () => 1, toScreen: () => [100, 100], entrySprite: () => null });
  threw = null;
  try { E.drawEntryPins(); } catch (e) { threw = e.message; }
  check('the pinned places in a frame drawn before focus.js has come: nothing thrown', threw === null, threw);
  check('... nor drawn', calls.length === 0, calls);
  E.focusActive = () => true;
  E.focus = { entries: { Dummy: 'all' } };
  E.drawEntryPins();
  check('once focus.js has come, a pinned place is drawn (its dot, the picture not come)', calls.includes('arc') && calls.includes('fill'), calls);
  stop();
  done();
})();
