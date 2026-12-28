// The first-start tour (PLANNED.md "Before release", 2): a few short tips shown once, over the real panel and map,
// each pointing at the thing it is about (a ring round it, the rest dimmed). Skippable at any step; shown once (the
// setting totknotes.tourdone, kept by the server like every setting: prefs.js) and opened again from the gear's
// "Show the tour". Not in the compact window. Loaded last: it uses the panel's functions (setPane, setSetup).
'use strict';

const TOUR_DONE = 'totknotes.tourdone';
// Each tip: what it points at (a selector; none: the middle of the map), the panel tab to open first, its title and
// its words.
const TOUR = [
  { title: 'Welcome to TotK Notes',
    text: 'Your map of Hyrule, built from your own game and saves: what you have found and what is left. While the game ' +
          'runs, it follows Link live. Here is a quick look around.' },
  { at: '#followchip', title: 'Follow Link',
    text: 'While the game runs, the map stays on Link and changes layer with him. Drag the map to look around: it ' +
          'follows him again when he moves. This button turns following on or off.' },
  { title: 'The map',
    text: 'Hover over an icon for its name and what is left there; click it for more. Right-click the map for the ' +
          'Stamp Box: stamps and pins that go into your game.' },
  { at: '#ptabs button[data-pane="f"]', also: '.pane[data-pane="f"]', pane: 'f', title: 'Find',
    text: 'The nearest things you have not found yet, and a search for any place, kind or region. Click one to pin it: ' +
          'the map shows a walking route to what you pinned.' },
  { at: '#ptabs button[data-pane="n"]', also: '.pane[data-pane="n"] .books', pane: 'n', title: 'Notes',
    text: 'Your progress, and the game\'s own books from your save: each region, the Hyrule Compendium, your album, the ' +
          'Adventure Log, the character profiles and your achievements. Click a book to open it over the map.' },
  { at: '.pane[data-pane="n"] [data-view="autobuild"]', pane: 'n', title: 'Autobuild',
    text: 'Your builds as the game keeps them: favorites, schematics and history. "Copy code" or "QR" gives a code for ' +
          'a build that anyone with TotK Notes can use. Paste a code someone shared, or open their QR picture, then ' +
          '"Put it in the game": it goes into the Autobuild history as a favorite, ready to build. Save in the game to ' +
          'keep it.' },
  { at: '#ptabs button[data-pane="l"]', also: 'label:has(#undiscovered)', pane: 'l', title: 'Legend',
    text: 'Show or hide each kind of icon. "Show undiscovered" shows everything, also what you have not found yet.' },
  { at: '#opencompact', title: 'Compact window',
    text: 'A small window that follows Link and lists what is nearest. It stays on top of the game; "On top" in it turns ' +
          'that off.' },
  { at: '#ptabs button[data-pane="s"]', pane: 's', title: 'When something does not work',
    text: 'The Status tab shows what works with your game. "Copy report" puts everything needed to find the cause into ' +
          'one text, to send when you ask for help.' },
  { at: '#gearbtn', pane: 'f', title: 'The gear',
    text: 'Your game folder, your saves, and updates. You can take this tour again from there.' },
];

const tour = { step: -1, pane: null, el: null };

function tourStart() {
  if (COMPACT || tour.el) return;
  closeReleasePop();
  if (!$('gamesetup').hidden) setSetup(false);
  $('panel').classList.remove('hidden');
  tour.pane = document.querySelector('#ptabs button.on')?.dataset.pane || 'f';
  const el = document.createElement('div');
  el.id = 'tour';
  el.innerHTML = '<div id="tourring"></div><div id="tourcard" role="dialog" aria-live="polite">' +
    '<div class="tc-n"></div><b class="tc-t"></b><p class="tc-x"></p>' +
    '<div class="tc-a"><button class="btn tc-skip">Skip the tour</button><span></span>' +
    '<button class="btn tc-back">Back</button><button class="btn gold tc-next">Next</button></div></div>';
  document.body.appendChild(el);
  tour.el = el;
  el.querySelector('.tc-skip').onclick = () => tourEnd();
  el.querySelector('.tc-back').onclick = () => tourShow(tour.step - 1);
  el.querySelector('.tc-next').onclick = () => (tour.step === TOUR.length - 1 ? tourEnd() : tourShow(tour.step + 1));
  // The tour's layer covers the map and the panel: a click there does nothing (and takes no focus), so that a stray
  // click cannot change the tab or the map under a tip. The tour ends with one click on Skip or Done, or Esc.
  el.addEventListener('pointerdown', (e) => { if (!e.target.closest('#tourcard')) e.preventDefault(); });
  tourShow(0);
}

function tourShow(i) {
  if (i < 0 || i >= TOUR.length) return;
  tour.step = i;
  const s = TOUR[i], el = tour.el;
  if (s.pane) setPane(s.pane, false);
  // (what goes with the target may be further down the panel than a small window shows)
  if (s.also) document.querySelector(s.also)?.scrollIntoView({ block: 'nearest' });
  el.querySelector('.tc-n').textContent = `${i + 1} of ${TOUR.length}`;
  el.querySelector('.tc-t').textContent = s.title;
  el.querySelector('.tc-x').textContent = s.text;
  el.querySelector('.tc-back').hidden = i === 0;
  el.querySelector('.tc-next').textContent = i === TOUR.length - 1 ? 'Done' : 'Next';
  tourPlace();
  el.querySelector('.tc-next').focus();
}

// The ring round the step's target (and what goes with it: the open tab's list, the Show undiscovered switch), and
// the card beside it: right of the panel, or below the layer bar; in the middle of the map where it points at nothing.
function tourPlace() {
  if (!tour.el) return;
  const s = TOUR[tour.step], ring = $('tourring'), card = $('tourcard');
  const box = (sel) => {
    const e = sel && document.querySelector(sel);
    const r = e && e.getBoundingClientRect();
    return r && r.width && r.height ? r : null;
  };
  const W = innerWidth, H = innerHeight, cw = Math.min(340, W - 24);
  const a = box(s.at), b = a && (box(s.also) || a);
  // The target with what goes with it, kept on the screen (the panel's list may reach below it).
  const r = a && { left: Math.max(4, Math.min(a.left, b.left)), top: Math.max(4, Math.min(a.top, b.top)),
                   right: Math.min(W - 4, Math.max(a.right, b.right)), bottom: Math.min(H - 4, Math.max(a.bottom, b.bottom)) };
  card.style.width = `${cw}px`;
  card.style.maxHeight = `${H - 24}px`;      // (a very short window: the card scrolls rather than leaving the screen)
  ring.classList.toggle('none', !r);
  if (!r) {
    card.style.left = `${Math.round((W - cw) / 2)}px`;
    card.style.top = `${Math.round(H * 0.3)}px`;
    return;
  }
  const pad = 5;
  Object.assign(ring.style, { left: `${r.left - pad}px`, top: `${r.top - pad}px`,
                              width: `${r.right - r.left + 2 * pad}px`, height: `${r.bottom - r.top + 2 * pad}px` });
  const ch = card.offsetHeight;
  let x = r.right + pad + 14, y = r.top;
  if (x + cw > W - 12) { x = Math.max(12, Math.min(W - cw - 12, r.left)); y = r.bottom + pad + 12; }
  card.style.left = `${Math.round(x)}px`;
  card.style.top = `${Math.round(Math.max(12, Math.min(H - ch - 12, y)))}px`;
}

function tourEnd() {
  if (!tour.el) return;
  tour.el.remove();
  tour.el = null;
  setPane(tour.pane || 'f', false);
  try { localStorage.setItem(TOUR_DONE, '1'); } catch (e) { /* (not kept: shown again next time) */ }
}

addEventListener('resize', tourPlace);
addEventListener('keydown', (e) => {
  if (!tour.el) return;
  if (e.target.closest && e.target.closest('input, textarea')) return;     // (keys typed in a field are the field's)
  if (e.key === 'Escape') tourEnd();
  else if (e.key === 'ArrowRight') $('tourcard').querySelector('.tc-next').click();
  else if (e.key === 'ArrowLeft') tourShow(tour.step - 1);
  else return;
  e.preventDefault();
});
$('tourbtn').onclick = (e) => { e.preventDefault(); tourStart(); };

// The first start: once the map is drawn (its icons in), a moment after, so that the panel has filled. Not where the
// map cannot be drawn (no WebGL2: the page says so instead), and not if the icons have not come in 2 minutes (the
// page then shows its own error); the gear's link still opens it.
(function tourFirst() {
  let seen = '1';
  try { seen = localStorage.getItem(TOUR_DONE); } catch (e) { /* (no storage: never shown by itself) */ }
  if (seen === '1' || COMPACT || !GL_ON) return;
  const until = Date.now() + 120000;
  const wait = setInterval(() => {
    if (Date.now() > until) clearInterval(wait);
    if (!state.markers.length) return;      // (an empty list until /api/markers has answered)
    clearInterval(wait);
    setTimeout(tourStart, 1500);
  }, 500);
})();
