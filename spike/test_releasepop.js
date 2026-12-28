// The popup of a new release (main.js loadUpdate, maybeShowReleasePop, showReleasePop) in a hidden browser (gpukit.js; without one
// nothing is checked, and it says so), with the page's own style and made-up answers of /api/update: that it comes by itself, once,
// says that the version is not this one yet, and that its button gets it. The server's side: test_updates.py.
//
//   node spike/test_releasepop.js
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, cutParts } = require('./jskit');
const { onCard } = require('./gpukit');

const web = path.join(__dirname, '..', 'app', 'web');
const core = fs.readFileSync(path.join(web, 'core.js'), 'utf8');
const code = [
  `var COMPACT = false, tour = { el: null }, asked = [], setups = [], said = null, scrolled = 0;
   var $ = (id) => document.getElementById(id), setSetup = (on) => { setups.push(on); $('gamesetup').hidden = !on; };
   var getJSON = () => Promise.resolve(said), postJSON = (url) => { asked.push(url); return Promise.resolve({ ok: true }); };
   var renderUpdate = (u) => { lastUpdate = u; };`,
  core.slice(core.indexOf('function escapeHtml'), core.indexOf('\n}', core.indexOf('function escapeHtml')) + 2),
  cutParts(['main.js'], ['SHOWN_RELEASE', 'updateTimer', 'applyInline', 'renderNotes', 'closeReleasePop', 'showReleasePop', 'startUpdate', 'maybeShowReleasePop', 'loadUpdate']),
  `var STYLE = ${JSON.stringify(fs.readFileSync(path.join(web, 'style.css'), 'utf8'))};`,
].join('\n');

async function inPage() {
  document.head.append(Object.assign(document.createElement('style'), { textContent: STYLE }));
  document.body.innerHTML = '<button id="gearbtn"></button><div id="gamesetup" hidden></div><div id="appcard"></div>';
  $('appcard').scrollIntoView = () => { scrolled++; };
  const rest = () => new Promise((ok) => setTimeout(ok, 30)), out = {};
  const TEXT = '**What\'s new in 9.9.9**\n\n- **A thing:** you can now do it.\n- **Another:** it no longer goes wrong.\n\nYou have nothing to do.';
  const latest = (release, notes = TEXT) => ({ release, notes, size: 27500000 });
  const start = () => { closeReleasePop(); $('gamesetup').hidden = true; asked = []; setups = []; };     // (the app opened again)
  const shows = async (u) => { said = { release: '1.4.2', state: 'available', latest: latest('9.9.9'), byItself: false, result: null, got: 0, error: '', ...u }; loadUpdate(); await rest(); return $('rnpop'); };
  const seen = () => { const el = $('rnpop'); return el && { head: el.querySelector('h2').textContent, under: (el.querySelector('.rn-head small') || {}).textContent, items: el.querySelectorAll('li').length, buttons: [...el.querySelectorAll('button')].map((b) => b.textContent) }; };

  await shows({});
  out.found = seen();
  const r = $('rncard').getBoundingClientRect(), at = document.elementFromPoint(innerWidth / 2, innerHeight / 2);
  out.onTop = !!at.closest('#rncard') && r.width > 300 && r.top >= 0 && r.bottom <= innerHeight;
  out.dot = $('gearbtn').classList.contains('news');
  $('rnupdate').click();
  await rest();
  out.got = { asked: asked.join(), popup: !!$('rnpop'), setups: setups.join(), scrolled };
  start();
  out.again = !!(await shows({}));                                              // (the next start: seen already)
  out.next = !!(await shows({ latest: latest('9.9.10') }));                      // (another release)
  $('rndismiss').click();
  out.later = { popup: !!$('rnpop'), asked: asked.join() };

  const fresh = async (u) => { start(); localStorage.clear(); return !!(await shows(u)); };
  tour.el = {}; out.tour = await fresh({}); tour.el = null;
  out.afterTour = !!(await shows({}));                                           // (not lost: it comes at the next look)
  COMPACT = true; out.compact = await fresh({}); COMPACT = false;
  out.byItself = await fresh({ byItself: true });
  out.wordless = await fresh({ latest: latest('9.9.9', '  \n') });
  out.current = await fresh({ state: 'current', latest: latest('1.4.2') });       // (nothing new: no popup by itself)
  out.updated = await fresh({ state: 'current', latest: latest('1.4.2'), result: { ok: true, release: '1.4.2', error: '' } });
  out.updatedSays = seen();
  start();
  out.updatedAgain = !!(await shows({ state: 'current', latest: latest('1.4.2'), result: { ok: true, release: '1.4.2', error: '' } }));
  // The whole way: found, taken from the popup, opened again as the new version, and later once more.
  const found = await fresh({}), done_ = { release: '9.9.9', state: 'current', latest: latest('9.9.9'), result: { ok: true, release: '9.9.9', error: '' } };
  $('rnupdate').click();
  await rest();
  start();
  out.whole = [found, !!(await shows(done_)), seen()];
  start();
  out.whole.push(!!(await shows(done_)));
  start();
  out.whole.push(!!(await shows({ release: '9.9.9', latest: latest('9.9.10') })));
  out.failed = await fresh({ state: 'current', latest: latest('1.4.2'), result: { ok: false, release: '1.4.2', error: 'x' } });
  start(); showReleasePop({ release: '1.4.2', state: 'current', latest: latest('1.4.2'), result: null });      // ("What's new?" on the card)
  out.asked = seen();
  start(); showReleasePop({ release: '1.4.2', state: 'failed', latest: latest('9.9.9'), result: null });
  out.retry = seen();
  start(); await fresh({ latest: latest('9.9.9', `${TEXT}\n${'- **One more:** a line of it.\n'.repeat(200)}`) });
  const c = $('rncard').getBoundingClientRect(), b = $('rnupdate').getBoundingClientRect();
  out.long = c.top >= 0 && c.bottom <= innerHeight && b.bottom <= c.bottom && $('rncard').querySelector('.rn-body').scrollHeight > 3000;
  // Its bar, and that of everything else that scrolls, beside the panel's own (a tab's).
  const more = Object.assign(document.createElement('div'), { innerHTML: '<div class="pane"></div><div id="tourcard"></div><div class="viwords"><textarea></textarea></div><div class="vfwords"><textarea></textarea></div>' });
  document.body.append(more);
  const bar = (what) => getComputedStyle(document.querySelector(what)).scrollbarColor;
  out.bars = ['.pane', '#rncard .rn-body', '#tourcard', '.viwords textarea', '.vfwords textarea'].map(bar);
  return out;
}

(async () => {
  const got = await onCard(code, inPage, 30, 1, {});
  if (got.none || got.threw) { check('the page runs', false, got); done(); }
  const is = (name, a, b) => check(name, JSON.stringify(a) === JSON.stringify(b), a);
  is('a new release comes up by itself, says it is not here yet, and offers it', got.found,
    { head: 'TotK Notes 9.9.9 is out', under: 'You have 1.4.2. Your notes, settings and map stay as they are.', items: 2, buttons: ['Update to 9.9.9', 'Later'] });
  check('... in the middle of the window, over everything', got.onTop);
  check('... with the dot on the gear', got.dot);
  is('Update gets it, and the gear\'s card, which says how far it is, is opened', got.got, { asked: '/api/update/install', popup: false, setups: 'true', scrolled: 1 });
  check('the same release does not come up again', !got.again);
  check('the one after it does', got.next);
  is('Later closes it and gets nothing', got.later, { popup: false, asked: '' });
  check('not over the first-start tour', !got.tour);
  check('... but after it', got.afterTour);
  check('not in the Compact window', !got.compact);
  check('not where "Auto Update" gets it by itself', !got.byItself);
  check('not for a release without a text', !got.wordless);
  check('nothing new: no popup', !got.current);
  check('after an update made by itself, what is new comes up once', got.updated && !got.updatedAgain);
  is('... as what it was updated to', got.updatedSays, { head: 'TotK Notes was updated to 1.4.2', items: 2, buttons: ['Got it'] });
  is('found, taken from its popup and opened again: said that it worked, once, and the next release comes up again', got.whole, [true, true, { head: 'TotK Notes was updated to 9.9.9', items: 2, buttons: ['Got it'] }, false, true]);
  check('not after one that failed', !got.failed);
  is('"What\'s new?" of the version that runs', got.asked, { head: 'What\'s new in TotK Notes 1.4.2', items: 2, buttons: ['Got it'] });
  is('"What\'s new?" after an update that did not work: it can be tried again', got.retry && got.retry.buttons, ['Update to 9.9.9', 'Later']);
  check('a long text scrolls inside it, its buttons in view', got.long);
  // (a white bar beside a dark text, in every version up to 1.5.0: seen in the real update of 2026-12-28)
  check('its bar and that of all that scrolls are the panel\'s own, no white one', got.bars[0] === 'rgba(234, 226, 200, 0.22) rgba(0, 0, 0, 0)' && got.bars.every((x) => x === got.bars[0]), got.bars);
  done();
})();
