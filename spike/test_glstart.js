// Checks how the map's start handles a failure (app/web/core.js, from `const GL_ON` to the graphics reset): gl.js that
// never ran (the window did not get it, seen 2026-12-07 at a start beside the running game) is tried three times,
// 1.5, 3 and 6 s apart, and then says so with no graphics advice; WebGL2 that would not start is tried once more and
// then gets the graphics card's card, as before. Each failure goes to the log, a missing gl.js with what the window got
// for it. The block is run as the page has it, cut out of core.js by its first and last lines, in a made-up window.
//
//   node spike/test_glstart.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const { check, done } = require('./jskit');

const src = fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'core.js'), 'utf8');
const from = src.indexOf('const GL_ON = '), to = src.indexOf('// A graphics reset');
if (from < 0 || to < from) throw new Error('core.js: the map start block (const GL_ON ... // A graphics reset) moved; update the check');
const block = src.slice(from, to);

// One start of the page: glr is gl.js's GLR (undefined: it never ran), stored the window's retry count (null: none,
// 'throw': no storage). Returns what the page did.
async function start(glr, stored, timing = { responseStatus: 0, transferSize: 0, decodedBodySize: 0, duration: 3 }) {
  const out = { stops: [], timers: [], reloads: 0, logs: [], asked: [], store: stored };
  const storage = {
    getItem: (k) => { if (out.store === 'throw') throw new Error('no storage'); return k === 'totknotes.glretry' ? out.store : null; },
    setItem: (k, v) => { if (out.store === 'throw') throw new Error('no storage'); out.store = v; },
    removeItem: () => { if (out.store === 'throw') throw new Error('no storage'); out.store = null; },
  };
  const ctx = vm.createContext({
    console, Promise, Number, String, JSON, Math, Infinity,
    canvas: { after() {} },
    document: { createElement: () => ({ getContext: () => ({}) }) },
    sessionStorage: storage,
    location: { reload: () => { out.reloads++; } },
    setTimeout: (fn, ms) => out.timers.push([fn, ms]),
    performance: { getEntriesByType: () => (timing ? [{ name: 'http://127.0.0.1:47231/gl.js', ...timing }] : []) },
    fetch: async (url, opt) => {
      out.asked.push(url);
      if (url === 'gl.js') out.glAsk = opt;
      if (url === '/api/pagelog') { out.logs.push(JSON.parse(opt.body)); return {}; }
      return { status: 200, text: async () => 'x'.repeat(31966) };
    },
    showStop: (title, text, buttons = [], note = '') => out.stops.push({ title, text, buttons, note }),
    $: () => ({}),
    postJSON: async () => ({}),
  });
  if (glr !== undefined) ctx.GLR = glr;
  vm.runInContext(block, ctx, { filename: 'core.js' });
  for (let i = 0; i < 5; i++) await new Promise((r) => setImmediate(r));      // (the log's promises)
  return out;
}

const gpu = () => ({ init: () => false, failure: 'webgl2 context not created' });

(async () => {
  // gl.js never ran: three tries, 1.5, 3 and 6 s apart, each one logged with what the window got for it.
  for (const [stored, wait] of [[null, 1500], ['1', 3000], ['2', 6000]]) {
    const p = await start(undefined, stored);
    check(`gl.js missing, start ${Number(stored || 0) + 1}: tries again after ${wait / 1000} s`,
          p.timers.length === 1 && p.timers[0][1] === wait && p.stops.length === 1 && p.stops[0].title === 'Starting the map',
          { timers: p.timers.map((t) => t[1]), stops: p.stops.map((s) => s.title) });
    p.timers[0][0]();
    check('  the retry loads the page again, the count kept', p.reloads === 1 && p.store === String(Number(stored || 0) + 1),
          { reloads: p.reloads, store: p.store });
  }
  let p = await start(undefined, null);
  const log = p.logs[0] && p.logs[0].detail;
  check('the log says gl.js did not run, what the window got (status 0: no answer) and what the server says now',
        p.logs.length === 1 && p.logs[0].what === 'webgl' && /gl\.js did not run/.test(log) && /status 0/.test(log)
        && /asked again: status 200, 31966 characters/.test(log) && /\(start 1\)/.test(log), p.logs);
  check('  it asks for gl.js afresh, past the window\'s cache',
        p.asked.includes('gl.js') && p.glAsk && p.glAsk.cache === 'no-store', { asked: p.asked, opt: p.glAsk });
  p = await start(undefined, null, null);
  check('  no timing entry for it: said so', /no request for it seen/.test(p.logs[0] && p.logs[0].detail), p.logs);

  // The tries used up: the card says what happened, without the graphics card's advice or its button.
  p = await start(undefined, '3');
  const card = p.stops[0] || {};
  check('gl.js missing after three tries: no more retries, the card "The map did not load"',
        p.timers.length === 0 && p.stops.length === 1 && card.title === 'The map did not load', p.stops.map((s) => s.title));
  check('  not blamed on the graphics card, and only Try again offered',
        /not the graphics card/.test(card.text) && !/driver/.test(card.text + card.note)
        && card.buttons.map((b) => b[0]).join() === 'Try again', card);
  card.buttons[0][1]();
  check('  Try again starts the count anew and loads the page', p.store === null && p.reloads === 1, { store: p.store, reloads: p.reloads });

  // WebGL2 that would not start: once more, then the graphics card's card, as before; its failure in the log.
  p = await start(gpu(), null);
  check('WebGL2 would not start: tried once more after 1.5 s', p.timers.length === 1 && p.timers[0][1] === 1500,
        p.timers.map((t) => t[1]));
  check('  its own failure in the log', p.logs.length === 1 && p.logs[0].detail === 'webgl2 context not created (start 1)'
        && !p.asked.includes('gl.js'), p.logs);
  p = await start(gpu(), '1');
  check('  then the card "The map cannot be drawn", with drawing without the graphics card',
        p.timers.length === 0 && p.stops.length === 1 && p.stops[0].title === 'The map cannot be drawn'
        && p.stops[0].buttons.map((b) => b[0]).join() === 'Try again,Draw without the graphics card', p.stops);

  // The map drawn: no card, the count cleared, nothing logged.
  p = await start({ init: () => true, failure: '' }, '2');
  check('the map drawn: no card, the count cleared, nothing logged',
        p.stops.length === 0 && p.timers.length === 0 && p.store === null && p.logs.length === 0, p);

  // The map drawn, without an ornament its driver refused (gl.js setup): nothing on the screen for it, but the report has it.
  p = await start({ init: () => true, failure: 'no ring round it: the driver\'s words' }, null);
  check('the map drawn without a ring that the driver refused: no card, no new try, and the log says which',
        p.stops.length === 0 && p.timers.length === 0 && p.logs.length === 1 && p.logs[0].what === 'webgl' && /^no ring round it: the driver's words/.test(p.logs[0].detail), p);

  // No storage: a reload would not see the count, so no retry at all.
  p = await start(undefined, 'throw');
  check('no storage: the card at once, no retry, the log without a start number',
        p.timers.length === 0 && p.stops[0] && p.stops[0].title === 'The map did not load'
        && p.logs.length === 1 && !/\(start/.test(p.logs[0].detail), { stops: p.stops, logs: p.logs });
  done();
})();
