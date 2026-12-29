// The tours: a few short tips over the real page, each pointing at the thing it is about (a ring round it, the rest dimmed).
// The first-start one (PLANNED.md "Before release", 2) goes over the panel and the map. A page of the book with much to it has one
// of its own, which opens the first time that page does (the player, 2026-12-28): so far the Voice Memories. Each is skippable at any step,
// comes by itself once (its setting `seen`, kept by the server like every other: prefs.js) and can be taken again: the first from the
// gear's "Show the tour", a page's with the ? beside the book's x. Not in the compact window. Loaded last: they use the panel's and the
// book's functions (setPane, setSetup, book).
// A tour for another page is one more list here under the page's name (its button's data-view), pointing at what that page draws.
'use strict';

// Each tip: what it points at (a selector; none: the middle of the map), the panel tab to open first, its title and
// its words.
const TOURS = { start: { seen: 'totknotes.tourdone', steps: [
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
          'Adventure Log, the character profiles and your achievements. The Voice Memories are here too. Click a book to open it ' +
          'over the map.' },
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
] }, voice: { seen: 'totknotes.tourdone.voice', steps: [
  { at: '.vmwhos', title: 'Voice Memories',
    text: 'The 240 places of Nintendo\'s own app where Zelda (on the surface), Rauru (in the sky) or Master Kohga (in the Depths) has ' +
          'something to tell. You find them by going there in the game. Press a name for their list.' },
  { at: '.vsensor', title: 'The sensor',
    text: 'Turn it on and play. It chimes once when a memory is within 100 meters and twice when it is within 40, and a ring round Link ' +
          'on the map shows each chime. When you reach what the memory is about, it is found, and its voice plays if you have added it.' },
  { at: '.vmlist .vmrow', title: 'What you have found',
    text: 'A memory you find gets its title here, stays on the map and plays again whenever you like, in all your saves. ??? is one you ' +
          'have not found yet. To see all of them, turn on "Show undiscovered" in the Legend.' },
  { at: '[data-vm="files"]', title: 'The voices',
    text: 'The recordings are Nintendo\'s, so they are not in the app: you add your own. One video of the official app\'s screen is ' +
          'enough. The app finds each memory in it, with its sound, its words and its picture. Finding the places works without it.' },
  { at: '[data-vm="journey"]', title: 'Listen in order',
    text: 'Plays the ones you have found one after another, while the map goes to each place. To see this tour again, press the ? at ' +
          'the top of this page.' },
] } };

const tour = { id: 'start', step: -1, pane: null, el: null };

function tourStart(id = 'start') {
  if (COMPACT || tour.el || !TOURS[id]) return;           // (no such tour: the ? pressed while the book turns to a page without one)
  closeReleasePop();
  tour.id = id;
  if (id === 'start') {
    if (!$('gamesetup').hidden) setSetup(false);
    $('panel').classList.remove('hidden');
    tour.pane = document.querySelector('#ptabs button.on')?.dataset.pane || 'f';
  }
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
  el.querySelector('.tc-next').onclick = () => (tour.step === TOURS[id].steps.length - 1 ? tourEnd() : tourShow(tour.step + 1));
  // The tour's layer covers the map and the panel: a click there does nothing (and takes no focus), so that a stray
  // click cannot change the tab or the map under a tip. The tour ends with one click on Skip or Done, or Esc.
  el.addEventListener('pointerdown', (e) => { if (!e.target.closest('#tourcard')) e.preventDefault(); });
  tourShow(0);
}

function tourShow(i) {
  const steps = TOURS[tour.id].steps, s = steps[i], el = tour.el;
  if (!s) return;
  tour.step = i;
  if (s.pane) setPane(s.pane, false);
  // (the target, or what goes with it, may be further down than a small window shows)
  if (s.also || tour.id !== 'start') document.querySelector(s.also || s.at)?.scrollIntoView({ block: 'nearest' });
  el.querySelector('.tc-n').textContent = `${i + 1} of ${steps.length}`;
  el.querySelector('.tc-t').textContent = s.title;
  el.querySelector('.tc-x').textContent = s.text;
  el.querySelector('.tc-back').hidden = i === 0;
  el.querySelector('.tc-next').textContent = i === steps.length - 1 ? 'Done' : 'Next';
  tourPlace();
  el.querySelector('.tc-next').focus();
}

// Where the tip's card goes beside its target (r), in a window of W x H: right of it, else below it, above it or left of it, where it has
// room; where none has (a small window), at the top or the bottom, whichever hides less of it.
function tourSpot(r, cw, ch, W, H) {
  const edge = 12, x = Math.max(edge, Math.min(W - cw - edge, r.left)), y = Math.max(edge, Math.min(H - ch - edge, r.top));
  if (r.right + 19 + cw <= W - edge) return [r.right + 19, y];
  if (r.bottom + 17 + ch <= H - edge) return [x, r.bottom + 17];
  if (r.top - 17 - ch >= edge) return [x, r.top - 17 - ch];
  if (r.left - 19 - cw >= edge) return [r.left - 19 - cw, y];
  const low = Math.max(edge, H - ch - edge), over = (top) => Math.min(top + ch, r.bottom) - Math.max(top, r.top);
  return [x, over(edge) < over(low) ? edge : low];
}

// The ring round the step's target (and what goes with it: the open tab's list, the Show undiscovered switch), and
// the card beside it; in the middle of the map where it points at nothing.
function tourPlace() {
  if (!tour.el) return;
  const s = TOURS[tour.id].steps[tour.step], ring = $('tourring'), card = $('tourcard');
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
  const [x, y] = tourSpot(r, cw, card.offsetHeight, W, H);
  card.style.left = `${Math.round(x)}px`;
  card.style.top = `${Math.round(y)}px`;
}

// (seen: false where the page went away under its tour, which then comes again)
function tourEnd(seen = true) {
  if (!tour.el) return;
  tour.el.remove();
  tour.el = null;
  loadUpdate();                                            // (the popup of a new version, or of one just put in, does not come over a tour: now it can)
  if (tour.id === 'start') setPane(tour.pane || 'f', false);
  if (!seen) return;
  try { localStorage.setItem(TOURS[tour.id].seen, '1'); } catch (e) { /* (not kept: shown again next time) */ }
}
// Whether a tour has been shown already. (No storage: none comes by itself.)
function tourSeen(id) {
  try { return localStorage.getItem(TOURS[id].seen) === '1'; } catch (e) { return true; }
}

// The book's page was drawn, or drawn anew (book.js renderBook), or the book was closed: the ring goes to where its things are now, and a
// page whose tour was never shown begins it once all it points at is there: not while the page is loading, nor on a page within it, as where
// a recording is added.
function tourDrawn() {
  const t = TOURS[book.view], there = !!t && !$('book').hidden && t.steps.every((s) => document.querySelector(s.at));
  $('booktour').hidden = !there;
  if (tour.el && tour.id !== 'start' && (!there || tour.id !== book.view)) tourEnd(false);
  else if (tour.el) tourPlace();
  else if (there && !$('rnpop') && !tourSeen(book.view)) tourStart(book.view);
}

addEventListener('resize', tourPlace);
addEventListener('scroll', tourPlace, true);              // (of anything: what the ring is round may have moved)
// (before any other key handler of the page: Esc ends the tour, and not the book under it)
addEventListener('keydown', (e) => {
  if (!tour.el) return;
  if (e.target.closest && e.target.closest('input, textarea')) return;     // (keys typed in a field are the field's)
  if (e.key === 'Escape') tourEnd();
  else if (e.key === 'ArrowRight') $('tourcard').querySelector('.tc-next').click();
  else if (e.key === 'ArrowLeft') tourShow(tour.step - 1);
  else return;
  e.preventDefault();
  e.stopPropagation();
}, true);
$('tourbtn').onclick = (e) => { e.preventDefault(); tourStart(); };
$('booktour').onclick = () => tourStart(book.view);

// The first start: once the map is drawn (its icons in), a moment after, so that the panel has filled. Not where the
// map cannot be drawn (no WebGL2: the page says so instead), and not if the icons have not come in 2 minutes (the
// page then shows its own error); the gear's link still opens it. Who has the book open by then gets it once that is closed: it points at what the
// book lies over.
(function tourFirst() {
  if (tourSeen('start') || COMPACT || !GL_ON) return;
  const until = Date.now() + 120000;
  let clear = 0;                                       // (looks in a row that found the map free: the fourth is 1.5 s after the first)
  const wait = setInterval(() => {
    // (the icons' list is empty until /api/markers has answered; a new version's popup is read first)
    clear = state.markers.length && !tour.el && $('book').hidden && !$('rnpop') ? clear + 1 : 0;
    if (clear < 4 && Date.now() <= until) return;
    clearInterval(wait);
    if (clear && !tourSeen('start')) tourStart();      // (not where the player has had it meanwhile, from the gear)
  }, 500);
})();
