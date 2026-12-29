// The compact window, the notes over the map, and the Adventure Log's quests and Character Profiles.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- compact window

// ?compact=1: the map alone, following Link closer in, with the nearest things to find over it; "Keep on top" keeps
// the window above the game (totknotes.py sets it topmost; a borderless or windowed game, not exclusive fullscreen). It is
// on from the start (the player, 2026-12-25); once turned off here, the window opens without it but for the hotkey, which always has it on top.
const COMPACT = new URLSearchParams(location.search).has('compact');

if (COMPACT) {
  document.title = 'TotK Notes · Compact';
  document.body.classList.add('compact');
  $('panel').classList.add('hidden');
  $('compactbar').hidden = false;
  setFollow(true);
  state.scale = 0.9;
  const ON_TOP = 'totknotes.compacttop';                 // '0': turned off here (totknotes.py open_compact reads it too)
  let pinned = false, pressed = false;
  // The Compact window's hotkey shows the window on top (totknotes.py hotkey_pressed): the button says so.
  window.compactOnTop = (on) => {
    pinned = !!on;
    $('pin').classList.toggle('on', pinned);
    $('pin').textContent = pinned ? 'On top' : 'Keep on top';
  };
  const keepOnTop = (on) => postJSON(`/api/window/topmost?on=${on ? 1 : 0}`).catch(() => ({ ok: false }));
  const isOnTop = () => postJSON('/api/window/topmost').catch(() => ({ ok: false }));
  $('pin').onclick = async () => {
    const on = !pinned;
    pressed = true;
    window.compactOnTop(on);
    if (!(await keepOnTop(on)).ok) {
      window.compactOnTop(false);
      $('pin').textContent = 'Not available here';
      return;
    }
    try { localStorage.setItem(ON_TOP, on ? '1' : '0'); } catch (e) { /* not kept */ }
  };
  // The app's own window opens on top already; asked for here as well, since the answer says whether this window can be (a
  // browser's own is found by this page's title, which it takes a moment after the page does: hence the later tries). Turned off,
  // it can be on top all the same, where the hotkey showed it and the page was loaded again since: then the button says what is.
  // In a tab of an ordinary browser window nothing is done unasked, as that would put all its other tabs over the game too: only in the
  // app's own window (WebView2) or the popup below.
  const mine = !!(window.chrome && window.chrome.webview) || window.name === 'totknotes-compact';
  (async () => {
    const want = loadFlag(ON_TOP, true);
    for (const wait of !mine ? [] : want ? [0, 1000, 3000] : [0]) {
      await new Promise((ok) => setTimeout(ok, wait));
      if (pressed || pinned) return;
      if ((await (want ? keepOnTop(true) : isOnTop())).ok && !pressed) window.compactOnTop(true);
    }
  })();
  // (The Compass mode that was here, an arrow and a distance only, was taken out 2026-11-09: the player did not find
  // it useful.) Rows skipped with a right click come back with this button, as with the link in the main window.
  $('compactskip').onclick = () => { nearSkipped.clear(); saveNearSkipped(); };
  // The coordinates under the mouse sit just above the bar: at the top they ran into the layer buttons.
  $('compactbar').prepend($('coords'));
  // What plays of the voice memories (voiceplay.js) takes the bar's place while it does, its words over it: above the bar it
  // stood on Link, who is in the middle of this window's map.
  const told = document.createElement('div');
  told.id = 'voicestack';
  $('voicebar').before(told);
  told.append($('voicesub'), $('voicebar'));
}

// The app's own window opens it (totknotes.py, in its WebView2 window); else a popup window of the same browser (its
// own window, titled for totknotes.py to find when keeping it on top).
$('opencompact').onclick = async () => {
  const res = await postJSON('/api/window/compact').catch(() => ({ ok: false }));
  if (!res.ok) window.open('/?compact=1', 'totknotes-compact', 'popup,width=420,height=560');
};

// ---- the notes over the map

const book = { view: null, entries: null, cat: 'Creatures', missing: false, album: null, photo: -1, layer: null,
               qcat: 0, unstarted: false, profile: -1 };

for (const b of document.querySelectorAll('[data-view]')) b.onclick = () => openBook(b.dataset.view);
$('bookclose').onclick = closeBook;
$('book').onclick = (e) => { if (e.target === $('book')) closeBook(); };
addEventListener('keydown', (e) => {
  if ($('book').hidden) return;
  if (e.key === 'Escape') { if (book.photo >= 0) { book.photo = -1; renderBook(); } else closeBook(); }
  if (book.view === 'album' && book.photo >= 0 && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
    book.photo = (book.photo + (e.key === 'ArrowRight' ? 1 : -1) + book.album.length) % book.album.length;
    renderBook();
  }
});

async function openBook(view) {
  book.view = view;
  book.photo = -1;
  $('book').hidden = false;
  for (const b of document.querySelectorAll('#booktabs button')) b.classList.toggle('on', b.dataset.view === view);
  if (view === 'compendium' && !book.entries) await loadCompendium();
  if (view === 'album') book.album = (await getJSON('/api/album')).photos;
  if (view === 'autobuild') {
    book.autobuild = await getJSON('/api/autobuild').catch(() => null);
    abShown = abSignature(book.autobuild);
    $('bookbody').innerHTML = '';       // a page opened anew: its code bar empty, not the one left from last time
  }
  renderBook();
  abFollow();
  $('bookbody').scrollTop = 0;
}

function closeBook() {
  $('book').hidden = true;
  book.view = null;
  if (typeof voiceShow === 'function') voiceShow();     // (what plays goes on in the bar over the map)
  if (typeof tourDrawn === 'function') tourDrawn();
}

// What this session found, kind by kind (markers done now that were not), plus the quests completed, Compendium
// entries, places, rupees and play time, each against a baseline.
// While the game runs and its own data is read (liveDone), the session is the game's (asked 2026-11-10): the first
// reading of this run of the game is the baseline and the latest is compared with it, so a pickup counts at once and
// loading an older save takes the numbers back to what that save had (they are always measured from the baseline).
// When the game closes, the last reading stays as the summary of that session ("Last session", with when it ended)
// until the game starts again. Without the game, from saves as before: the first save read is the baseline. Kept in
// memory: a new run of the app starts a new session. Restart counts from now.
const session = { base: null, last: null, run: 0, baseRun: -1, ended: null, running: false, at: 0 };
function sessionTake() {
  const s = state.stats || {};
  const play = liveDone.on && state.livePlay != null ? state.livePlay : s.playtime;
  return { done: state.done, n: state.done.length, quests: s.quests ? s.quests[0] : 0,
           book: s.compendium ? s.compendium[0] : 0, rupees: s.rupees, play, places: s.places ? s.places[0] : 0 };
}

// The game starting (a new run: a new session once its data is read) or closing (the summary stays).
function sessionWatch() {
  const running = !!state.running;
  if (running !== session.running) {
    session.running = running;
    if (running) session.run++;
    else if (session.baseRun === session.run && session.last) session.ended = new Date();
    renderSession();
  } else if (running && liveDone.on && performance.now() - session.at > 20000) renderSession();   // the play time
}

function renderSession() {
  const sec = $('sessionsec');
  if (!state.markers.length || !state.done || !state.stats) return;
  session.at = performance.now();
  const live = liveDone.on && session.running;
  let b, now;
  if (live) {
    if (session.baseRun !== session.run || !session.base || session.base.n !== state.done.length) {
      session.base = sessionTake();
      session.baseRun = session.run;
      session.ended = null;
    }
    now = session.last = sessionTake();
    b = session.base;
  } else if (session.baseRun >= 0 && session.last) {
    // The game's session: closed (its summary), or its data not readable for a moment (loading another save).
    b = session.base;
    now = session.last;
  } else {
    if (!session.base || session.base.n !== state.done.length) session.base = sessionTake();
    b = session.base;
    now = sessionTake();
  }
  const rows = [], kinds = {};
  for (let i = 0; i < now.n; i++) {
    if (b.done[i] === '0' && now.done[i] === '1') {
      const k = kindOf(state.markers[i]);
      kinds[k] = (kinds[k] || 0) + 1;
    }
  }
  for (const [k, n] of Object.entries(kinds).sort((x, y) => y[1] - x[1])) rows.push([(TYPES[k] && TYPES[k].label) || k, `+${n}`]);
  const add = (name, d) => { if (d > 0) rows.push([name, `+${d.toLocaleString()}`]); };
  add('Quests completed', now.quests - b.quests);
  add('Compendium entries', now.book - b.book);
  add('Places visited', now.places - b.places);
  if (now.rupees != null && b.rupees != null && now.rupees !== b.rupees) {
    const d = now.rupees - b.rupees;
    rows.push(['Rupees', `${d > 0 ? '+' : '−'}${Math.abs(d).toLocaleString()}`]);
  }
  if (now.play != null && b.play != null) rows.push(['Played', hms(Math.max(0, now.play - b.play))]);
  sec.hidden = false;
  const fromGame = session.baseRun >= 0 && session.last, ended = fromGame && session.ended;
  sec.querySelector('h2').firstChild.textContent = ended ? 'Last session ' : 'This session ';
  $('session').innerHTML = rows.length ? rows.map(([k, v]) => `<dt>${escapeHtml(k)}</dt><dd>${escapeHtml(v)}</dd>`).join('')
    : `<dt>${fromGame ? 'Nothing new yet' : 'Nothing new in a save yet'}</dt><dd></dd>`;
  $('sessionnote').textContent = ended
    ? `The game closed at ${session.ended.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}. Chests, Addison signs and old map spots count once saved.`
    : fromGame ? 'From the running game. Chests, Addison signs and old map spots count once saved.'
    : 'Counted from saves: the game must save first.';
}
// Restart: counting from now (the game's latest reading, or the save shown).
$('sessionreset').onclick = () => {
  session.base = null;
  session.ended = null;
  if (!(liveDone.on && session.running)) { session.baseRun = -1; session.last = null; }
  renderSession();
};

function onProgress() {
  renderSession();
  updateQuestMarkers();
  loadHeroPath();
  // (Not the Autobuild page: it follows the game by itself, abFollow. Written again here, every change of the save's
  // progress emptied its code bar a few seconds after a code was pasted: found 2026-11-13.)
  // (nor the voice memories': voice.js draws it again when they change)
  if (book.view && !['album', 'autobuild', 'voice'].includes(book.view)) renderBook();
}

// ---- the Adventure Log and the Character Profiles (app/adventure.py; their progress: state.quests, state.profiles)

let ADVENTURE = null;
getJSON('/api/adventure').then((d) => { ADVENTURE = d; updateQuestMarkers(); renderFilters(); draw(); }).catch(() => {});

// A quest's step: the index of its Step_ value (0 NotReady, 1 Ready: not taken on yet; the last Complete). dests: the
// places the step points to that are still on the game's map. A step can point to several at once, each taken off by
// its own flag (Regional Phenomena: the four regions, each gone once its sage is done; the server's qoff has one digit
// per place, 1 = off). Only the first place was used before, so that quest pointed at Eldin whatever was done.
function questStep(i) {
  const q = ADVENTURE.quests[i], v = (state.quests || [])[i] || 0;
  const step = q.steps.find((s) => s.name === q.values[v]);
  const off = (state.qoff || {})[i] || '';
  const all = step ? step.dests || (step.dest ? [{ pos: step.dest }] : []) : [];
  return { q, v, done: v === q.values.length - 1, started: v >= 2, step, dests: all.filter((d, k) => off[k] !== '1') };
}

// Each quest under way where its current step points (the step's destination), as markers after the save's own.
function updateQuestMarkers() {
  if (!ADVENTURE || !state.markers.length) return;
  const add = [], add_ = (m) => add.push(m);
  const keep = state.markers.filter((m) => !['quest', 'questall', 'stamp', 'pin', 'rip', 'lastloc', 'medallion', 'horse', 'entrypin'].includes(m.type));
  if (state.rip) add_({ type: 'rip', name: 'R.I.P.', layer: state.rip.layer, pos: state.rip.pos });
  if (state.horse) add_({ type: 'horse', name: 'Horse', layer: state.horse.layer, pos: state.horse.pos });
  // (its key, Medallion<i>, is what its card's Travel asks the server for: livedata.travel_to)
  for (const md of state.medallions || []) {
    add_({ type: 'medallion', name: 'Travel Medallion', layer: md.layer, pos: md.pos, ...(md.i != null ? { key: `Medallion${md.i}` } : {}) });
  }
  if (state.lastLocation) {
    add_({ type: 'lastloc', name: 'Last Location', layer: state.lastLocation.layer, pos: state.lastLocation.pos });
  }
  ADVENTURE.quests.forEach((q, i) => {
    const s = questStep(i);
    if (!s.started || s.done || !s.step) return;
    for (const d of s.dests) {
      const p = d.pos, layer = p[1] < -100 ? 'depths' : p[1] >= 950 ? 'sky' : 'surface';
      add.push({ type: i === state.tracked ? 'quest' : 'questall', name: q.name, layer, pos: p, quest: i,
                 detail: `${q.cat_name} · ${firstLine(s.step.text)}` });
    }
  });
  // The player's stamps, drawn by their symbol (the marker's state: the stamp part's Pattern frame), and pins.
  for (const s of state.stamps || []) {
    add.push({ type: 'stamp', name: STAMP_NAMES[s.symbol] || 'Stamp', layer: s.layer, pos: [s.pos[0], 0, s.pos[1]],
               stamp: s.symbol, slot: s.slot });
  }
  for (const p of state.pins || []) {
    add.push({ type: 'pin', name: PIN_NAMES[p.colour] || 'Pin', layer: p.layer, pos: [p.pos[0], p.y, p.pos[1]],
               pin: p.colour, slot: p.slot });
  }
  // The Compendium places pinned (focus.js focus.entries), once the Compendium is in (updateEntryPins).
  // (focus.js and compendium.js load after this file: a reading that comes before them has no pinned entries yet)
  const entries = typeof focus !== 'undefined' ? focus.entries : {};
  for (const [actor, which] of Object.entries(entries)) {
    const e = typeof compendiumByActor !== 'undefined' && compendiumByActor && compendiumByActor.get(actor);
    if (!e) continue;
    const places = which === 'all' ? e.places : which.map((k) => e.places[k]).filter(Boolean);
    for (const p of places) add.push({ type: 'entrypin', name: e.name, layer: p[3], pos: [p[0], p[1], p[2]], actor });
  }
  state.markers = keep.concat(add);
  nameAreas();                                  // (the area each of them is in: search.js)
}
