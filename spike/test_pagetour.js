// The tours (tour.js) in a hidden browser (gpukit.js; without one nothing is checked, and it says so): the app's page as index.html has it,
// with its style, the book's own opening and drawing and the voice memories' scripts, and made-up memories. That a page's tour comes by itself
// the first time the page opens and never again, that the ? brings it back and Esc ends it alone, and that each tip, of the first start's tour
// too, lies in the window beside what it is about, in windows of several sizes; and when the first start's comes. (What that points at: test_tour.py.)
//
//   node spike/test_pagetour.js
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, cutParts } = require('./jskit');
const { onCard } = require('./gpukit');

const web = (name) => fs.readFileSync(path.join(__dirname, '..', 'app', 'web', name), 'utf8');
const html = web('index.html'), notes = web('notes.js').replace(/\r\n/g, '\n'), tours = web('tour.js');
// (the first start's own wait, to be begun again: it runs once as the file loads)
const first = tours.slice(tours.indexOf('(function tourFirst'), tours.indexOf('})();', tours.indexOf('(function tourFirst')) + 2);
// (the book's keys, as notes.js has them)
const keys = notes.slice(notes.indexOf("addEventListener('keydown'"), notes.indexOf('\n});', notes.indexOf("addEventListener('keydown'")) + 4);

const code = [
  `document.head.append(Object.assign(document.createElement('style'), { textContent: ${JSON.stringify(web('style.css'))} }));
   document.body.innerHTML = ${JSON.stringify(html.slice(html.indexOf('>', html.indexOf('<body')) + 1, html.indexOf('<script src')))};
   var COMPACT = false, GL_ON = true, UI_FPS = 30, panes = [], kept = {}, asked = [];
   var $ = (id) => document.getElementById(id), toggleHealth = (on) => { panes.push(on); }, setSetup = () => {}, closeReleasePop = () => $('rnpop')?.remove();
   var getJSON = (url) => { asked.push(url); return Promise.reject(new Error('no server')); }, postJSON = async () => ({ ok: true });
   var asks = [], loadUpdate = () => { asks.push(!!tour.el); }, setInterval = ((real) => (fn, ms) => real(fn, ms === 500 ? 50 : ms))(window.setInterval);      // (its looks at the map: ten times as often)
   var state = { markers: [], live: null, layer: 'surface', showUndiscovered: false, enabled: { voice: true }, running: false, cx: 0, cz: 0, scale: 1 };
   var canvas = document.createElement('canvas'), drag = null, card = { m: null }, mapView = { w: 1000, h: 600 }, focus = { icons: new Set() };
   var WARP_KINDS = { decide: { anim: 'DecideEffect', frames: 30, extra: {} } };
   var draw = () => {}, iconsArrived = draw, setDone = draw, doneChanged = draw, finishMapChange = draw, pauseFollow = draw, setLayer = draw, focusChanged = draw, toFront = draw, abFollow = draw, wireBook = draw;
   var focusKeeps = () => true, keyOf = (m) => m.vid, regionsHtml = () => '<h3>Regions</h3>', layerOf = () => 'surface', variant = () => '', regionOf = () => 'A place';`,
  cutParts(['core.js'], ['X0', 'LEVELS', 'MIN_SCALE']),               // (X0's line holds the others of its kind)
  web('core.js').slice(web('core.js').indexOf('function escapeHtml'), web('core.js').indexOf('\n}', web('core.js').indexOf('function escapeHtml')) + 2),
  cutParts(['notes.js'], ['book', 'openBook', 'closeBook']), keys,
  cutParts(['book.js'], ['renderBook', 'bookDraw']), cutParts(['main.js'], ['PTAB_KEY', 'setPane']),
  ...['voice.js', 'voiceplay.js', 'voicemedia.js', 'voicepic.js', 'voiceimport.js', 'voicefix.js', 'tour.js'].map(web), `var firstStart = ${first};`,
].join('\n;');

async function inPage() {
  const nap = (ms) => new Promise((ok) => setTimeout(ok, ms)), out = { spots: [] };
  // (the ring where it goes to, not on its way there; and no sound: nothing plays here)
  document.head.append(Object.assign(document.createElement('style'), { textContent: '#tourring { transition: none !important; }' }));
  const size = async (width, height) => {
    await kit('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
    for (let i = 0; i < 200 && (innerWidth !== width || innerHeight !== height); i++) await nap(10);
    await new Promise((ok) => requestAnimationFrame(() => setTimeout(ok)));                 // (the page is told of it by then)
  };
  const memories = Array.from({ length: 240 }, (_, i) => ({ id: `m${i}`, vid: `m${i}`, who: i < 150 ? 'Zelda' : i < 185 ? 'Rauru' : 'Kohga', no: i + 1, title: `A made-up title ${i}`,
                                                             found: 0, pos: [i, 0, i], layer: 'surface', area: 'A place' }));
  const key = (k, on = document.body) => { on.dispatchEvent(new KeyboardEvent('keydown', { key: k, bubbles: true, cancelable: true })); return nap(20); };
  const now = () => ({ tour: tour.el ? `${tour.id} ${tour.step + 1}` : '', says: tour.el ? $('tourcard').querySelector('.tc-t').textContent : '', book: !$('book').hidden, again: !$('booktour').hidden });
  const open = async (view) => { await openBook(view); await nap(20); return now(); };
  const took = async (fn) => { fn(); await nap(20); return now(); };
  const seen = () => localStorage.getItem(TOURS.voice.seen);
  await size(1400, 900);

  out.closed = now();
  out.loading = await open('voice');                                       // (its list not there yet)
  voice.list = memories; renderBook(); await nap(20);
  out.first = now();
  out.stands = seen();
  out.redrawn = await took(renderBook);                                     // (a memory found meanwhile: drawn anew under its tour)
  out.next = [await key('ArrowRight'), now(), await key('ArrowLeft'), now()].filter(Boolean);
  out.typed = [await key('ArrowRight', $('bookbody').querySelector('input[type=range]')), now()].pop();
  out.esc = [await key('Escape'), now(), seen()].slice(1);
  out.escAgain = [await key('Escape'), now()].pop();
  out.second = await open('voice');
  out.other = await open('regions');
  await open('voice');
  out.asked = await took(() => $('booktour').click());
  for (let i = 1; i < TOURS.voice.steps.length; i++) $('tourcard').querySelector('.tc-next').click();
  out.last = [now(), $('tourcard').querySelector('.tc-next').textContent, $('tourcard').querySelector('.tc-n').textContent];
  out.done = await took(() => $('tourcard').querySelector('.tc-next').click());
  out.panes = panes.length;

  // Skipped at once: seen as well. Gone with its page: not seen, and there again the next time.
  localStorage.clear(); closeBook();
  await open('voice');
  out.skip = [await took(() => $('tourcard').querySelector('.tc-skip').click()), seen()];
  localStorage.clear(); closeBook();
  await open('voice');
  out.gone = [await took(closeBook), seen(), await open('voice')];
  tourEnd(); localStorage.clear(); closeBook();
  // Not over the popup of a new release, not in the Compact window, not on the page where a recording is added, not under the first start's.
  document.body.append(Object.assign(document.createElement('div'), { id: 'rnpop' }));
  out.popup = await open('voice'); $('rnpop').remove();
  COMPACT = true; out.compact = await open('voice'); COMPACT = false;
  vimp.open = true; out.within = await open('voice'); vimp.open = false; closeBook();
  tourStart(); out.start = await open('voice'); tourEnd();
  out.startSeen = [localStorage.getItem(TOURS.start.seen), seen(), panes.length];
  tourEnd(); localStorage.clear(); closeBook();

  // What the ring is round moves: the ? pressed far down the list, the page drawn anew with less above it, another size of the window.
  const next = () => $('tourcard').querySelector('.tc-next').click();
  const round = () => {
    const t = document.querySelector(TOURS[tour.id].steps[tour.step].at).getBoundingClientRect(), r = $('tourring').getBoundingClientRect(), b = $('bookbody').getBoundingClientRect();
    return Math.abs(r.left - t.left + 5) < 2 && Math.abs(r.top - t.top + 5) < 2 && Math.abs(r.right - t.right - 5) < 2 && t.top >= b.top && t.bottom <= b.bottom;
  };
  await open('voice'); tourEnd();
  $('bookbody').scrollTop = 1e6; await nap(20);
  out.far = [$('bookbody').scrollTop > 500];
  $('booktour').click(); await nap(20);
  out.far.push(round());
  next(); next(); next(); await nap(20);
  const was = $('tourring').getBoundingClientRect().top;
  voice.list = memories.map((m, i) => ({ ...m, ...(i ? {} : { sound: 1 }) })); renderBook(); await nap(20);
  out.moved = [was - $('tourring').getBoundingClientRect().top > 20, round()];
  await size(1000, 650);
  out.resized = round();

  // Where each tip goes: with nothing found and no sound, and with a recording in and some found.
  for (const [w, h] of [[1400, 900], [1920, 1080], [1000, 650], [820, 560], [700, 430]]) {
    for (const full of [false, true]) {
      await size(w, h);
      voice.list = memories.map((m, i) => ({ ...m, found: full && i < 40 ? 1e9 + i : 0, ...(full ? { sound: 1, words: 1, exact: 1 } : {}) }));
      closeBook(); if (tour.el) tourEnd(); localStorage.clear();
      if (full) await open('voice'); else tourStart();
      for (const own of full ? [true] : [false, true]) {
        if (own && !full) { tourEnd(); await open('voice'); }
        for (let i = 0; i < TOURS[tour.id].steps.length; i++) {
          if (i) $('tourcard').querySelector('.tc-next').click();
          await nap(20);
          const s = TOURS[tour.id].steps[i], el = s.at && document.querySelector(s.at), t = el && el.getBoundingClientRect(), r = $('tourring').getBoundingClientRect(), c = $('tourcard').getBoundingClientRect();
          const x = el && t.left + t.width / 2, y = el && t.top + t.height / 2, clear = !el || !document.elementFromPoint(x, y).closest('#tourcard');
          $('tour').style.display = 'none';
          const top = el && document.elementFromPoint(x, y);
          $('tour').style.display = '';
          out.spots.push({ at: `${w} x ${h}${full ? ', a recording in' : ''}, ${tour.id} ${i + 1}`, clear, small: w < 800, there: !s.at || !!el,
                           ring: !el || (r.left <= t.left && r.top <= t.top && r.right >= t.right && r.bottom >= t.bottom && (!!s.also || (r.width < t.width + 20 && r.height < t.height + 20))),
                           inside: c.left >= 0 && c.top >= 0 && c.right <= w && c.bottom <= h, whole: $('tourcard').scrollHeight <= $('tourcard').clientHeight + 1,
                           gap: el ? Math.max(c.left - r.right, r.left - c.right, c.top - r.bottom, r.top - c.bottom) : 0, shows: !el || (!!top && (el.contains(top) || top.contains(el))), top: top && `${top.tagName}.${top.className}` });
        }
      }
    }
  }

  // The ? pressed as the book turns to a page without a tour, whose own is not drawn yet. And a tour's end asks after a new version, whose popup waits for it.
  if (tour.el) tourEnd(); await size(1400, 900); closeBook();
  await open('voice'); if (tour.el) tourEnd();
  book.view = 'album'; out.turning = await took(() => $('booktour').click());
  book.view = 'voice'; closeBook();
  asks.length = 0; tourEnd(); out.asks = [asks.length]; tourStart(); out.asks.push(asks.length); tourEnd(); out.asks.push(...asks);

  // The first start's tour: once the icons are there and nothing lies over the map, however long that takes.
  const up = () => (tour.el ? tour.id : ''), rest = async (ms) => { await nap(ms); return up(); }, till = async () => { for (let i = 0; i < 300 && up() !== 'start'; i++) await nap(10); return up(); };
  const fresh = () => { if (tour.el) tourEnd(); $('rnpop')?.remove(); closeBook(); localStorage.clear(); };
  fresh(); out.icons = [await rest(400)];
  await open('voice'); state.markers = [{}]; out.icons.push(await rest(400));             // (the page's own tour is up as the icons come)
  tourEnd(); out.icons.push(await rest(400));                                            // (... and the book still open after it)
  closeBook(); out.icons.push(await rest(90), await till());
  fresh(); firstStart(); await nap(130);                                                 // (the page is opened just before it would have come: the wait begins anew)
  await open('voice'); out.late = [await rest(400)]; tourEnd(); closeBook(); out.late.push(await rest(120), await till());
  fresh(); document.body.append(Object.assign(document.createElement('div'), { id: 'rnpop' }));
  firstStart(); out.after = [await rest(400)]; $('rnpop')?.remove(); out.after.push(await till());
  fresh(); firstStart(); tourStart(); tourEnd(); out.had = [await rest(500)];            // (taken from the gear meanwhile)
  firstStart(); out.had.push(await rest(500));                                           // (seen at an earlier start)
  return out;
}

(async () => {
  const got = await onCard(code, inPage, 40, 1, {});
  if (got.none || got.threw) { check('the page runs in the browser', false, got); done(); }
  const is = (name, v, want) => check(name, JSON.stringify(v) === JSON.stringify(want), v);
  const page = { tour: '', says: '', book: true, again: true }, at = (n, says) => ({ tour: `voice ${n}`, says, book: true, again: true });
  is('with the book closed there is no tour, and no ? for one', got.closed, { tour: '', says: '', book: false, again: false });
  is('the page still loading: not yet', got.loading, { tour: '', says: '', book: true, again: false });
  is('the page there for the first time: its tour comes by itself', got.first, at(1, 'Voice Memories'));
  is('it is not marked as seen while it shows', got.stands, null);
  is('the page drawn anew leaves it where it is', got.redrawn, at(1, 'Voice Memories'));
  is('the arrows go on and back', got.next, [at(2, 'The sensor'), at(1, 'Voice Memories')]);
  is('an arrow pressed on the volume is the volume\'s', got.typed, at(1, 'Voice Memories'));
  is('Esc ends the tour alone, and it is seen', got.esc, [page, '1']);
  is('Esc once more closes the book', got.escAgain, { tour: '', says: '', book: false, again: false });
  is('it does not come again by itself', got.second, page);
  is('a page without a tour has no ?', got.other, { tour: '', says: '', book: true, again: false });
  is('the ? shows it again', got.asked, at(1, 'Voice Memories'));
  is('to its last tip', got.last, [at(5, 'Listen in order'), 'Done', '5 of 5']);
  is('Done ends it', got.done, page);
  is('the panel\'s tab stays as it is', got.panes, 0);
  is('skipped at its first tip: seen', got.skip, [page, '1']);
  is('its page closed under it: it ends, and comes the next time', got.gone, [{ tour: '', says: '', book: false, again: false }, null, at(1, 'Voice Memories')]);
  is('not over the popup of a new release', got.popup, page);
  is('not in the Compact window', got.compact, page);
  is('not on the page where a recording is added', got.within, { tour: '', says: '', book: true, again: false });
  is('under the first start\'s tour it waits', got.start.tour, 'start 1');
  is('and that one is kept apart from it', got.startSeen, ['1', null, 1]);
  is('pressed far down the list, it goes to what its first tip is about', got.far, [true, true]);
  is('the page drawn anew with less above it: the ring goes along', got.moved, [true, true]);
  is('and with the window\'s size', got.resized, true);
  is('every tip was looked at', got.spots.length, 5 * (10 + 5 + 5));
  for (const [what, says] of [['there', 'what the tip is about is on the page'], ['ring', 'the ring is round what the tip is about'], ['inside', 'the tip is in the window'], ['whole', 'its words are all to be seen'],
                              ['clear', 'it does not hide what it is about'], ['shows', 'nor does anything else']]) {
    is(`in every window: ${says}`, got.spots.filter((s) => !s[what]).map((s) => `${s.at} (${s.top})`), []);
  }
  is('the ? pressed while the book turns to a page without a tour: nothing', got.turning.tour, '');
  is('a tour\'s end, and nothing else here, asks after a new version once it is gone', got.asks, [0, 0, false]);
  is('the first start\'s tour: not without the icons, not over a page\'s own tour nor over the book, then a moment after', got.icons, ['', 'voice', '', '', 'start']);
  is('... a page opened just before it: a moment after that', got.late, ['voice', '', 'start']);
  is('... after a new version\'s popup', got.after, ['', 'start']);
  is('... not again where the player had it, now or at an earlier start', got.had, ['', '']);
  is('and it lies right beside it, in all but the smallest', got.spots.filter((s) => !(s.gap >= 0 && s.gap <= 16) && !s.small).map((s) => `${s.at} ${s.gap}`), []);
  done();
})();
