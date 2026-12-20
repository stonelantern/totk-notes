// Checks how the page takes the game's stamps and pins as they change (app/web/stamps.js noteMarks, askMarks, pollMarks,
// postMarks; main.js applyLive; 1.4.0 d): a live reading whose number for the marks changed asks for them at once, and
// the same number again does not; one request at a time, and one more once it is answered if they were asked for
// meanwhile, so that the newest reading is the last taken; a reply to a request made before one of the app's own
// changes was taken up is dropped (it may not have that change) and asked again; the poll every second goes on (what judges a mark's
// note gone counts its readings: focus.js pruneMarkNotes); and every live reading reaches noteMarks before applyLive can
// return.
//
//   node spike/test_marksnow.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const asked = [];                 // the requests under way: {url, answer(reply)}
const applied = [];               // what applyMarks was given: [reply, mine]
const timers = [];                // the delays setTimeout was asked for
const getJSON = (url) => new Promise((resolve) => asked.push({ url, answer: resolve }));
const fetch = async () => ({ json: async () => ({ ok: true, live: true, stamps: [], pins: [{ colour: 1 }] }) });
const S = loadParts(['stamps.js'], ['marksLive', 'askMarks', 'pollMarks', 'noteMarks', 'postMarks'],
                    { getJSON, fetch, document: { hidden: false },
                      applyMarks: (r, mine = false) => applied.push([r, mine]),
                      setTimeout: (fn, ms) => timers.push(ms) });
const settle = () => new Promise((r) => setImmediate(r));

(async () => {
  S.noteMarks({ marks: 5 });
  check('a reading with a new number for the marks asks for them at once', asked.length === 1 && asked[0].url === '/api/marks', asked.length);
  S.noteMarks({ marks: 5 });
  check('the same number again: not asked again', asked.length === 1, asked.length);
  S.noteMarks({ marks: 6 });
  check('another while a request is under way: not a second request at once', asked.length === 1, asked.length);
  asked[0].answer({ live: true, n: 'first' });
  await settle();
  check('the first reply is taken', applied.length === 1 && applied[0][0].n === 'first' && !applied[0][1], applied);
  check('...and the one asked for meanwhile is made once it is answered', asked.length === 2, asked.length);
  asked[1].answer({ live: true, n: 'second' });
  await settle();
  check('...and taken last', applied.length === 2 && applied[1][0].n === 'second', applied.map((a) => a[0].n));
  check('...and nothing more is asked', asked.length === 2 && !S.marksLive.asking, [asked.length, S.marksLive.asking]);

  // The number going away (the game closed, or the marks not read now) asks too: the reply says so.
  S.noteMarks({ marks: null });
  check('no number now: asked once', asked.length === 3, asked.length);
  asked[2].answer({ live: false });
  await settle();
  S.noteMarks({});
  check('...and a reading without one after it: not again', asked.length === 3, asked.length);

  // The app's own change (POST) taken up while a request made before it is under way: that request's reply is dropped.
  S.noteMarks({ marks: 7 });
  check('a new number: asked', asked.length === 4, asked.length);
  const err = await S.postMarks({ action: 'place' });
  check("the app's own change is taken up at once, as its own", err === '' && applied.length === 4 && applied[3][1] === true, applied.length);
  asked[3].answer({ live: true, n: 'from before the change' });
  await settle();
  check('...and the reply to the request made before it is dropped', applied.length === 4, applied.map((a) => a[0].n));
  check('...and asked again at once (the game may have changed them since)', asked.length === 5, asked.length);
  asked[4].answer({ live: true, n: 'after the change' });
  await settle();
  check('...a request made after it is taken', applied.length === 5 && applied[4][0].n === 'after the change', applied.map((a) => a[0].n));
  S.noteMarks({ marks: 8 });
  asked[5].answer({ live: true, n: 'next' });
  await settle();

  // The poll every second goes on, through the same one-at-a-time asking.
  const p = S.pollMarks();
  check('the poll asks for the marks', asked.length === 7, asked.length);
  asked[6].answer({ live: true, n: 'polled' });
  await p;
  check('...takes the reply', applied[applied.length - 1][0].n === 'polled');
  check('...and asks again a second later', timers[timers.length - 1] === 1000, timers);

  // applyLive hands every reading to noteMarks, before anything in it can return.
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'app', 'web', 'main.js'), 'utf8');
  const body = src.slice(src.indexOf('function applyLive(res) {'));
  const call = body.indexOf('noteMarks(res)'), ret = body.indexOf('return');
  check('every live reading reaches noteMarks, before applyLive can return', call > 0 && call < ret, [call, ret]);
  done();
})();
