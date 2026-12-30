// Talking to the server (getJSON, postJSON), the save's progress, the live readings and their stream, the
// panel's tabs, the status list, Game setup, and main(), which starts the page.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- polling

async function getJSON(url) {
  const r = await fetch(url, { cache: 'no-store' });
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
}

// Everything that changes something is a POST of a JSON object (the server refuses any other body: server.py
// Handler.read_json). The answer is read whatever its status, as the routes say what went wrong in it.
async function postJSON(url, body = {}) {
  const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
  return r.json();
}

async function pollProgress() {
  let res;
  try {
    const q = new URLSearchParams();
    if (state.slot !== '') q.set('slot', state.slot);
    if (state.version) q.set('v', state.version);
    res = await getJSON(`/api/progress?${q}`);
  } catch (e) {
    $('saveinfo').textContent = 'Server not reachable';
    return;
  }
  if (res.error) { $('saveinfo').textContent = res.error; return; }
  // A save that cannot be shown is not "Server not reachable", and its version is taken back, so the next poll tries
  // it again (before, one error and that update was never shown: the next poll said it was the same).
  const before = state.version;
  try {
    if (!res.same) {
      // The save's done flags and icon states; the game's own (noteDone) replace them while it can be read.
      savedDone = res.done; savedStates = res.states || ''; savedQuests = res.quests || []; savedBook = res.compendium || '';
      if (!liveDone.on) { setDone(res.done); state.states = savedStates; }
      // The game's own, live, while it runs (applyLive): the save's is only as new as its last save.
      if (!liveSeen) state.seen = res.seen || {};
      savedSeen = res.seen || {};
      // What the game's map shows by flag (server.py show_tests); the game's own while it runs.
      savedShown = res.shown || {};
      if (!liveDone.on) state.mapShown = savedShown;
      // Which icons the game's map would travel to now (importer.add_travel); the game's own while it runs.
      savedTravel = res.travel || {};
      if (!liveDone.on) state.travelOpen = savedTravel;
      // The tile variants the save calls for; tiles of other variants are fetched anew as they change.
      savedTiles = res.tiles || null;
      if (!liveDone.on) state.tileVariants = savedTiles;
      state.version = res.version;       // (before onProgress: the Hero's Path is loaded for it, heropath.js loadHeroPath)
      savedStats = res.stats;
      state.stats = mergedStats();
      savedQoff = res.qoff || {};
      if (!liveDone.on) { state.compendium = res.compendium || ''; state.quests = res.quests || []; state.qoff = savedQoff; }
      // The game's own (applyLive) while it runs: the save's is only as new as its last save.
      if (liveTracked == null) state.tracked = res.tracked == null ? -1 : res.tracked;
      state.profiles = res.profiles || '';
      // What the chests whose weapon the game upgrades give for this save (markers.js lootOf); the game's own, at its
      // live weapon level, while it runs (noteDone).
      savedLoot = res.loot || {};
      if (!liveDone.on) state.loot = savedLoot;
      state.dragonBook = res.dragon_book || {};
      state.pver = res.pver || [];
      // The save's stamps and pins, unless the game's own are being read live (stamps.js applyMarks, which goes back to
      // these once the game stops).
      state.stampsSaved = res.stamps || [];
      state.pinsSaved = res.pins || [];
      if (!(typeof marksLive !== 'undefined' && marksLive.on)) { state.stamps = state.stampsSaved; state.pins = state.pinsSaved; }
      // The save's R.I.P. and Last Location, unless the game's own are being read live (noteSpots).
      state.ripSaved = res.rip || null;
      state.lastLocationSaved = res.last_location || null;
      if (!spotsLive.on) { state.rip = state.ripSaved; state.lastLocation = state.lastLocationSaved; }
      // The save's medallions, until the game's own are read live (noteMedallions).
      state.medallionsSaved = res.medallions || [];
      if (medallionsLive.shown == null) state.medallions = state.medallionsSaved;
      state.horseSaved = res.horse || null;
      renderStats(state.stats);
      if (typeof onProgress === 'function') onProgress();
      renderSlots(res.slots, res.slot, res.played, res.played_how);
      renderFilters();
      draw();
    }
  } catch (e) {
    console.error(e);
    state.version = before;
    $('saveinfo').textContent = `The save could not be shown (${e && e.message ? e.message : e})`;
  }
}

// A reading without a position (or facing) while the game runs is usually one bad read, not Link leaving: the arrow
// keeps its last place and direction for up to HOLD seconds before it goes away.
const HOLD = 0.5;
let lastSeen = 0;

// Shrines: inside one the game moves Link into the shrine's own space (around the origin, about -98, 1, 36 at the
// entrance of Ishodag Shrine), and its map shows him at the shrine. Going in or out is an instant jump of hundreds of
// units; one that starts within SHRINE_REACH of a shrine is taken as going into that shrine, the next one as leaving
// (by its door or by fast travel). A jump that lands at a place one can fast travel to is fast travel, not going into
// a shrine: fast travel to a shrine puts Link at its entrance, and the next warp from there is not going in.
// The places one can travel to are the game's own warp points (state.warps, importer.py: every DgnObj_WarpPoint_*,
// where Link stands after a travel) and the medallions. Before 2026-11-24 they were the shrine, tower and lightroot
// icons only: a travel from beside a shrine to a temple's entrance (no icon of those kinds) was taken for going into
// that shrine, and Link was shown in it for SHRINE_WAIT seconds, his jump unseen by the travel (the player, Serutabomac
// Shrine to the Water Temple). No shrine's inside start is within reach of a warp point (checked on all 152).
// Not measured, chosen with room: a shrine's door is a few units from its marker, a jump into a shrine's own space is
// thousands of units long, and a fast travel lands within a few units of its place.
const SHRINE_REACH = 30, JUMP = 300, TRAVEL_REACH = 40;
const TRAVEL_TYPES = new Set(['shrine', 'tower', 'lightroot', 'medallion']);
function atTravelPoint(pos) {
  const near = (p) => Math.hypot(p[0] - pos[0], p[2] - pos[2]) < TRAVEL_REACH && Math.abs(p[1] - pos[1]) < 60;
  if (state.warps && state.warps.length) {
    return state.warps.some(near) || state.markers.some((m) => m.type === 'medallion' && near(m.pos));
  }
  return state.markers.some((m) => TRAVEL_TYPES.has(m.type) && near(m.pos));     // (data from before the warp points)
}
// The map's name and Link's position do not change in the same reading (game 1.1.0, 2026-11-13: going in, the name
// came 0.9 s before the position; coming out by the door, 4.7 s before; which comes first depends on which copy of
// the position the build is read by). In between, the position is the shrine's own under the world's name, or the
// world's under the shrine's: shown as it is, Link stood near the world's origin for those seconds and the map faded
// there and back. So the name alone does not take him out of a shrine: his position must have left it too (a jump,
// or a place by the shrine or at a travel point), and a jump from a shrine's side into nowhere one can travel to is
// going in before the name says so. Each waits SHRINE_WAIT seconds at most for the other.
const SHRINE_WAIT = 12;          // (not measured: longer than a shrine's loading screen has been seen to last)
let rawLast = null, insideShrine = null, shrineWait = null;     // shrineWait: {t, into: true when waiting for the name}
function placeLive(res) {
  if (!res.pos) return res;
  // (the layer the game has Link on, carried by his position: view.js layerOf)
  if (res.layer) res.pos.layer = res.layer;
  const prev = rawLast, now = performance.now() / 1000;
  rawLast = res.pos;
  const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const jumped = !!prev && far(res.pos, prev) > JUMP;
  const beside = () => (atTravelPoint(res.pos) ? null
    : state.markers.find((m) => m.type === 'shrine' && far(m.pos, prev) < SHRINE_REACH) || null);
  // The map the game says Link is on (livegame.Live.MAP): a shrine's own (Dungeon029 ...) or the world's (MainField).
  // When it is known it decides, also when the app starts with Link already inside a shrine; else his jumps do.
  if (res.map) {
    const named = res.map === 'MainField' ? null : state.markers.find((m) => m.type === 'shrine' && m.key === res.map) || insideShrine;
    if (named) {
      insideShrine = named;
      shrineWait = null;
    } else if (insideShrine) {
      const waited = shrineWait && now - shrineWait.t > SHRINE_WAIT;
      if (shrineWait && shrineWait.into) {
        if (waited) insideShrine = shrineWait = null;         // the name never came: it was not this shrine's door
      } else {
        shrineWait = shrineWait || { t: now };
        if (jumped || waited || far(res.pos, insideShrine.pos) < JUMP || atTravelPoint(res.pos)) insideShrine = shrineWait = null;
      }
    } else if (jumped) {
      insideShrine = beside();
      shrineWait = insideShrine ? { t: now, into: true } : null;
    }
  } else if (jumped) {
    insideShrine = insideShrine ? null : beside();
    shrineWait = null;
  }
  if (!insideShrine) return res;
  const pos = Object.assign(insideShrine.pos.slice(), { layer: insideShrine.layer });
  return { ...res, pos, layer: insideShrine.layer, camera: null, shrine: insideShrine.name };
}

// The quest the game tracks, read live (livegame.Live.TRACKED): an Adventure Log index, -1 for none, null if unknown.
let liveTracked = null;

// The horse (livegame.Live.HORSE): the game's record of where it is moves with it while Link rides it (a second behind
// him), stays where he gets off and follows the horse as it runs on by itself. While Link is on it (livegame.Live.RIDING,
// the moment he mounts) the game's map shows no horse, as it does not while the horse is in a stable. A game build
// where that flag is not found falls back to the record moving next to him.
const horseLive = { pos: null, moved: 0, shown: null };
function noteHorse(res) {
  const h = res.horse, now = performance.now() / 1000;
  if (h && (!horseLive.pos || Math.hypot(h[0] - horseLive.pos[0], h[2] - horseLive.pos[2]) > 0.05)) horseLive.moved = now;
  horseLive.pos = h || null;
  const riding = res.riding != null ? res.riding
    : h && res.pos && now - horseLive.moved < 1.5 && Math.hypot(h[0] - res.pos[0], h[2] - res.pos[2]) < 8;
  // In a stable: the last save says no horse is out and the game's record has not moved since that save (taking the
  // horse out and riding it moves the record).
  const saved = state.horseSaved;
  // The game's own number of the horse that is out (server: Live.HORSE_OUT) where it can be read, live.
  const stabled = res.horseOut != null ? res.horseOut < 0
    : h && saved && !saved.out && saved.pos.length === 3 && Math.hypot(h[0] - saved.pos[0], h[2] - saved.pos[2]) < 1;
  // Not in the world although Link is near where it was (server: horse_now): put in the stable just now.
  const show = h && !riding && !stabled && !res.horseGone ? h : null;
  const key = show ? show.map((c) => c.toFixed(1)).join() : '';
  if (key !== horseLive.shown) {
    horseLive.shown = key;
    state.horse = show ? { pos: show, layer: layerOf(show) } : null;
    if (typeof updateQuestMarkers === 'function') updateQuestMarkers();
    draw();
  }
}

// The Travel Medallions (server: MEDALLIONS), live: shown the moment one is placed or moved. The last save's only while
// the game does not run, or before they were first read: while it runs and they cannot be read for a moment (a loading
// screen, a save loading: the server reads them only with Link in the world), the last ones read stay. They fell back
// to the save's at every loading screen before (the player's list of 2026-11-30, 11).
const medallionsLive = { shown: null };
function noteMedallions(res) {
  const list = res.medallions != null ? res.medallions : null;
  if (list == null && res.running && medallionsLive.shown != null) return;
  const key = list ? JSON.stringify(list) : null;
  if (key === medallionsLive.shown) return;
  medallionsLive.shown = key;
  state.medallions = list || state.medallionsSaved || [];
  if (typeof updateQuestMarkers === 'function') updateQuestMarkers();
  draw();
}

// The Last Location flag and the R.I.P. mark (server: live_spots), live: the flag follows the game as it moves it, not
// only when the game saves. The last save's only while the game does not run or before they were first read; a moment
// they cannot be read keeps the last ones (as the medallions).
const spotsLive = { on: false, shown: null };
function noteSpots(res) {
  if (!res.spots && res.running && spotsLive.on) return;
  const s = res.spots || null, key = JSON.stringify(s);
  if (key === spotsLive.shown) return;
  spotsLive.shown = key;
  spotsLive.on = !!s;
  state.lastLocation = s ? s.lastloc : state.lastLocationSaved || null;
  state.rip = s ? s.rip : state.ripSaved || null;
  if (typeof updateQuestMarkers === 'function') updateQuestMarkers();
  draw();
}

// Dispensers' items read live from the game (server.py live_seen); the save's until then, and again once the game stops
// (a moment they cannot be read while it runs keeps the last ones, as the medallions).
let liveSeen = false, savedSeen = {};
function noteSeen(res) {
  const on = !!res.seen;
  if (!on && res.running && liveSeen) return;
  if (on) {
    // Only when it differs, so the map and the lists are not made again for nothing.
    if (JSON.stringify(res.seen) !== JSON.stringify(state.seen)) { state.seen = res.seen; draw(); }
  } else if (liveSeen) state.seen = savedSeen;
  liveSeen = on;
}

// Every marker's done flag and icon state read live from the game (server.py live_done): a pickup shows as the game
// has it, not when it saves. state.done / state.states hold the live strings while liveDone.on, the save's (savedDone,
// savedStates) otherwise.
let savedDone = '', savedStates = '', savedQuests = [], savedBook = '', savedQoff = {}, savedShown = {}, savedTravel = {},
  savedLoot = {};
// The stats the save gives (savedStats) and the game's own over them while live (liveStats: counts, Korok seeds, places,
// Compendium, hearts, stamina, rupees, play time).
let savedStats = null, liveStats = null, savedTiles = null, liveTilesSeen = false, liveHp = null;
function mergedStats() {
  return savedStats && liveDone.on && liveStats ? Object.assign({}, savedStats, liveStats) : savedStats;
}
const liveDone = { on: false, ver: null, busy: false };
// state.done: one digit for each of state.markers, the importer's as the server gives them (the save's or the game's own),
// then the voice memories', which the app keeps itself, for all saves (voice.js). Called with none when only those changed.
let serverDone = '';
function setDone(bits = serverDone) {
  serverDone = bits;
  state.done = bits + (typeof voiceDone === 'function' ? voiceDone() : '');
}
function doneChanged() {
  if (typeof labelLayout !== 'undefined') labelLayout.key = '';
  renderFilters();
  if (typeof onProgress === 'function') onProgress();
  draw();
}
function noteDone(res) {
  if (res.dv == null) {
    if (liveDone.on) {
      liveDone.on = false; liveDone.ver = null;
      if (savedDone) { setDone(savedDone); state.states = savedStates; state.quests = savedQuests; state.compendium = savedBook; state.qoff = savedQoff; state.mapShown = savedShown; state.travelOpen = savedTravel; state.loot = savedLoot; }
      liveStats = null; state.stats = savedStats;
      liveTilesSeen = false;
      if (liveHp != null) { liveHp = null; if (typeof reloadHeroPath === 'function') reloadHeroPath(); }
      if (state.tileVariants !== savedTiles) { state.tileVariants = savedTiles; draw(); }
      if (savedStats) renderStats(savedStats);
      doneChanged();
    }
    return;
  }
  if (res.dv === liveDone.ver || liveDone.busy) return;
  liveDone.busy = true;
  getJSON('/api/live/done').then((d) => {
    liveDone.busy = false;
    // (state.markers also holds the quest, pin and stamp markers the page adds after the importer's: the strings do not.)
    if (d.ver == null || !d.done || !savedDone || d.done.length !== savedDone.length) { liveDone.ver = null; return; }
    liveDone.on = true; liveDone.ver = d.ver;
    setDone(d.done); state.states = d.states;
    if (d.shown) state.mapShown = d.shown;
    if (d.travel) state.travelOpen = d.travel;
    // What the upgraded chests hold at the game's live weapon level (server: live_done, levelsensor.py).
    if (d.loot) state.loot = d.loot;
    if (d.quests && d.quests.length === savedQuests.length) { state.quests = d.quests; state.qoff = d.qoff || {}; }
    if (d.compendium && d.compendium.length === savedBook.length) state.compendium = d.compendium;
    liveStats = d.stats || null; state.stats = mergedStats();
    // Hero's Path from the game's own memory, the new points since the last save included (server.py live_heropath).
    if (d.hp != null && d.hp !== liveHp && typeof useLiveHeroPath === 'function') {
      liveHp = d.hp;
      getJSON('/api/live/heropath' + liveHeroPathQuery()).then((r) => useLiveHeroPath(r), () => {});
    }
    // The map's tile variants from the live flags (a tower's region shows when it opens): only a change redraws.
    if (d.tiles && JSON.stringify(d.tiles) !== JSON.stringify(state.tileVariants)) {
      // The first live reading only catches up with the game (no reveal for what was opened before the page looked).
      setTileVariants(d.tiles, liveTilesSeen && !d.tiles_load); draw();
    }
    liveTilesSeen = !!d.tiles;
    if (state.stats) renderStats(state.stats);
    doneChanged();
  }, () => { liveDone.busy = false; });
}

// Which live features work with the running game (server.py live_health). The live readings were made on one game
// version, and another one, or a port built differently, may have some of them elsewhere: a line under the live row
// says how many do not work, and a click on it (or on the row, while the game runs) opens the list, one row a
// feature with why. The list is asked for only while it is open, every two seconds.
const HEALTH_WORDS = { ok: 'Working', read: 'Reads, not checked yet', wait: 'Waiting', off: 'Not available', bad: 'Problem' };
let healthOpen = false, healthTimer = 0;
// The experimental version's steps (server.py guide_of): the game is not the main recomp's 1.4.3, the one the app is made
// and checked on, so each part is confirmed by what the player does; the same rows below are what confirms them.
const GUIDE_DOTS = { ok: 'ok', earlier: 'ok', todo: 'read', off: 'off' };
function guideItems(ul, guide) {
  const head = (title, text) => {
    const li = document.createElement('li'), box = document.createElement('div'), b = document.createElement('b'), s = document.createElement('span');
    li.className = 'head'; s.className = 'why'; b.textContent = title; s.textContent = text;
    box.append(b, s); li.append(box); ul.append(li);
  };
  const need = guide.filter((s) => !s.optional), done = need.filter((s) => s.state === 'ok' || s.state === 'earlier').length;
  head('Experimental game version', 'The app is made and checked on valentderah\'s totk-pc-recomp with game 1.4.3. In this game it finds what it needs in the game\'s own '
    + (done === need.length
      ? `code and data, and all ${need.length} checks are done: what it found is confirmed. It stays experimental, as every version but that one does.`
      : `code and data, and a few quick things you do in the game confirm each part (${done} of ${need.length} checks done):`));
  // Each step says which row below it confirms, and that row carries the step's number (the player could not tell which
  // rows the checks were about, 2026-11-30); a step that is not counted says it may be skipped.
  need.forEach((s, n) => { s.n = n + 1; });
  for (const s of guide) {
    const li = document.createElement('li'), dot = document.createElement('span'), box = document.createElement('div');
    const name = document.createElement('b'), why = document.createElement('span');
    li.className = GUIDE_DOTS[s.state] || 'read'; li.title = s.state === 'earlier' ? 'Confirmed in an earlier session' : '';
    dot.className = 'dot'; why.className = 'why';
    name.textContent = s.optional ? s.label : `${s.n}. ${s.label}`;
    const what = s.rowLabel ? `Confirms "${s.rowLabel}" below` : '';
    why.textContent = [s.optional ? `Not counted (skip it if you have no horse). ${what}` : what, s.note].filter(Boolean).join('. ');
    box.append(name); if (why.textContent) box.append(why);
    li.append(dot, box); ul.append(li);
  }
  head('Details', '');
}
// The guide's step that a status row confirms (guideItems numbers them), for the row's own tag.
function guideStepOf(guide, key) {
  return (guide || []).find((s) => s.row === key) || null;
}
function renderHealth(h) {
  const ul = $('health');
  if (!healthOpen) return;
  ul.textContent = '';
  if (h.guide) guideItems(ul, h.guide);
  for (const r of h.rows || []) {
    const li = document.createElement('li'), dot = document.createElement('span'), box = document.createElement('div');
    const name = document.createElement('b'), why = document.createElement('span');
    li.className = r.state; li.title = HEALTH_WORDS[r.state] || '';
    dot.className = 'dot'; why.className = 'why';
    name.textContent = r.label; why.textContent = r.note;
    const step = h.guide && guideStepOf(h.guide, r.key);
    if (step) {
      const tag = document.createElement('small');
      tag.className = 'gstep';
      tag.textContent = step.optional ? 'optional check' : `check ${step.n}`;
      name.append(' ', tag);
    }
    box.append(name, why); li.append(dot, box); ul.append(li);
  }
  ul.hidden = !ul.children.length;
  $('healthnone').hidden = !ul.hidden;
}
function loadHealth() { getJSON('/api/live/health').then(renderHealth, () => {}); }
function toggleHealth(open) {
  healthOpen = open;
  clearInterval(healthTimer);
  if (open) { loadHealth(); healthTimer = setInterval(loadHealth, 2000); } else { $('health').hidden = true; $('healthnone').hidden = false; }
}

// The panel's tabs (Find, Notes, Legend, Status): the one open is kept in the browser; the Status list is asked for (every
// two seconds) only while its tab is open.
const PTAB_KEY = 'totknotes.ptab';
function setPane(p, remember = true) {
  for (const b of document.querySelectorAll('#ptabs button')) b.classList.toggle('on', b.dataset.pane === p);
  for (const s of document.querySelectorAll('.pane')) s.classList.toggle('on', s.dataset.pane === p);
  if (remember) { try { localStorage.setItem(PTAB_KEY, p); } catch (e) { /* not kept */ } }
  // (the compact window shares the remembered tab but has no panel: it never asks for the list)
  toggleHealth(p === 's' && !new URLSearchParams(location.search).has('compact'));
}
for (const b of document.querySelectorAll('#ptabs button')) b.onclick = () => setPane(b.dataset.pane);
setPane((() => { try { const p = localStorage.getItem(PTAB_KEY); return ['f', 'n', 'l', 's'].includes(p) ? p : 'f'; } catch (e) { return 'f'; } })(), false);
function noteHealth(res) {
  const n = res.running ? res.health || 0 : 0, line = $('healthline');
  // (res.blocked: the game runs but its memory is not readable: the line says so, there is no list to open.)
  // Without Link's position nothing live works: say so plainly (the map itself still shows the save).
  const text = res.denied ? "Live tracking is blocked: start the game and the app the same way (both as the same user, or both as administrator)"
    : res.blocked ? "Live tracking doesn't work with this recomp (its memory can't be read); the map shows your save"
    : res.running && res.noLink ? "Live tracking doesn't work with this game version or recomp; the map shows your save"
    // (once every check is done the line goes: the Status tab still says experimental, guideItems)
    : res.running && res.experimental && res.experimental.done < res.experimental.total
      ? `Experimental game version: ${res.experimental.done} of ${res.experimental.total} checks done`
        + (n ? `; ${n} live feature${n > 1 ? 's' : ''} not working` : '')
    : n ? `${n} live feature${n > 1 ? 's' : ''} not working with this game` : '';
  if (line.textContent !== text) { line.textContent = text; line.hidden = !text; }
  $('livestate').parentNode.classList.toggle('can', !!res.running);
}
$('healthline').onclick = () => setPane('s');
$('livestate').parentNode.onclick = (e) => { if (!e.target.closest('#opencompact')) setPane('s'); };

// The game setup (server.py game_info / game_choose / game_saves / game_forget), shown in the panel's place by the gear:
// cards for the game, the saves and the program, each with what the app found and a way to change it, so that a game the
// app does not know, or saves kept elsewhere, need no command. A change takes effect when the app is started again, since
// the map is built from one game's files and its saves.
function gameCard(ok, title, tag, hand, name, path, warn, buttons, more = '') {
  return `<div class="gc"><div class="gh"><i class="gi2${ok ? '' : ' no'}"></i><b>${title}</b><span class="tag${hand ? ' hand' : ''}">${tag}</span></div>` +
    `<div class="gn">${escapeHtml(name)}</div>${path ? `<div class="gp">${escapeHtml(path)}</div>` : ''}` +
    `${warn ? `<div class="gp warn">${warn}</div>` : ''}${buttons ? `<div class="ga">${buttons}</div>` : ''}${more}</div>`;
}
function renderGame(g) {
  const none = !g.saves, hand = !!g.savesByHand;
  const slots = `${g.saves} save${g.saves === 1 ? '' : 's'} found`;
  const exes = (g.exes || []).join(', ');
  $('gamecards').innerHTML =
    gameCard(true, 'Game', g.custom ? 'set by you' : 'found', g.custom, g.name, g.folder || 'none', '',
      '<button class="btn" id="gamechoose" title="Pick the game folder: a recomp the app knows, or any folder with the game\'s files and your saves">Choose game folder…</button>' +
      (g.custom ? '<button class="btn" id="gameforget" title="Forget the files and saves you pointed the app to">Forget this setup</button>' : ''),
      '<div class="gs">A new game folder is used the next time the app starts.</div>') +
    gameCard(!none, 'Saves', hand ? 'set by you' : 'automatic', hand, none ? 'No save found yet' : slots, g.save, none ? 'The map shows the game without your progress until the game has saved.' : '',
      '<button class="btn" id="gamesaves" title="Choose the folder your saves are in (slot_01\\progress.sav in it, perhaps under a user folder)">Change…</button>' +
      (hand ? '<button class="btn" id="gamesavesreset" title="Look for the saves in the game\'s own place again">Use the automatic place</button>' : '')) +
    gameCard(!!g.running, 'Program', g.running ? 'running' : 'not running', false, exes || 'unknown', '', g.running ? '' : 'Start the game, or name its program below.', '',
      '<div class="gin"><input id="gameprog" list="gameprocs" placeholder="Program name, e.g. MyGame.exe" spellcheck="false" autocomplete="off" ' +
      'title="If the app does not find the running game by itself, name its program (the list shows what runs now)"><datalist id="gameprocs"></datalist>' +
      '<button class="btn" id="gameprogadd">Add</button></div><ul id="gameprogs"></ul>' +
      '<div class="gs">For a recomp the app does not find by itself. The list shows what runs now.</div>') +
    (g.software ? '<div class="gf">The map is drawn without the graphics card (chosen when it could not be drawn). ' +
                  '<button class="btn" id="gamehardware">Use the graphics card again</button></div>' : '');
  renderPrograms(g);
}
function loadGame() { getJSON('/api/game').then(renderGame, () => { $('gamenote').textContent = 'Could not read the game setup.'; }); }
async function gameAction(url, button) {
  const note = $('gamenote');
  button.disabled = true;
  note.textContent = url.endsWith('choose') || url.endsWith('saves') ? 'Answer the dialogs that opened (they may be behind this window)…' : '';
  try {
    const res = await postJSON(url);
    note.textContent = res.ok && res.folder ? res.note || `Saved: ${res.folder}. Close and reopen TotK Notes to use it.` : res.note || '';
  } catch (e) { note.textContent = 'Could not do that.'; }
  loadGame();
}
let gameTimer = 0;
function setSetup(on) {
  $('panel').classList.toggle('setup', on);
  $('gamesetup').hidden = !on;
  $('gearbtn').title = on ? 'Back to the panel' : 'Game setup: which game and saves the app uses';
  clearInterval(gameTimer);
  if (!on) hotkeyListening = false;
  if (on) {
    loadGame();
    loadUpdate();
    loadHotkey();
    // (the running state follows the game; not while a field is being typed in)
    gameTimer = setInterval(() => { if (!$('gamecards').contains(document.activeElement)) loadGame(); }, 3000);
  }
}
$('gearbtn').onclick = () => setSetup(!$('panel').classList.contains('setup'));
$('gamecards').addEventListener('click', (e) => {
  const b = e.target.closest('button, a');
  if (!b) return;
  if (b.id === 'gamechoose') gameAction('/api/game/choose', b);
  else if (b.id === 'gameforget') gameAction('/api/game/forget', b);
  else if (b.id === 'gamesaves') gameAction('/api/game/saves', b);
  else if (b.id === 'gamesavesreset') gameAction('/api/game/saves/reset', b);
  else if (b.id === 'gamehardware') gameAction('/api/game/hardware', b);
  else if (b.id === 'gameprogadd') gameProgram($('gameprog').value, false);
});
// (the setup's last line, after every card: index.html #gamehelp)
$('togstatus').onclick = () => { setSetup(false); setPane('s'); };

// TotK Notes itself, the last card (server.py /api/update, updates.py): its version, the check for a newer release
// on GitHub, and the update in one click. The check is made once a start, at the first call (from main, 3 s in) while
// the setting is on; nothing about the player is sent. The gear shows a dot while an update is waiting, or after one
// that did not finish. With "Auto Update" (off by default) the server goes on to update as soon as that check
// finds a new version: the setup is then opened, so that the player sees why the app closes.
const UPDATE_CHECK = 'totknotes.updatecheck', UPDATE_AUTO = 'totknotes.autoupdate';
const SHOWN_RELEASE = 'totknotes.shownrelease', SHOWN_UPDATE = 'totknotes.shownupdate';
let updateTimer = 0, lastUpdate = null;

// Markdown renderer for release notes: HTML is escaped first, then a strict whitelist of inline patterns
// (## headers, **bold**, - bullets, ---, https:// links only) is applied; nothing else is interpreted.
function applyInline(s) {
  s = s.replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');
  // Link pattern uses new RegExp so jskit can extract the function (the character class [^)\n]
  // has an unbalanced ) that confuses the bracket counter in jskit.js statementEnd).
  s = s.replace(new RegExp("\\[([^\\]\\n]+)\\]\\((https://[^\\s()]+)\\)", 'g'),
    (_, text, url) => `<a href="#" class="extlink" data-url="${url}">${text}</a>`);
  return s;
}
function renderNotes(md) {
  if (!md || !md.trim()) return '';
  const lines = escapeHtml(md).split('\n');
  const out = [];
  let inList = false;
  for (const raw of lines) {
    const line = raw.trimEnd();
    if (/^---+$/.test(line)) { if (inList) { out.push('</ul>'); inList = false; } out.push('<hr>'); continue; }
    const hm = line.match(/^(#{2,3}) (.+)/);
    if (hm) { if (inList) { out.push('</ul>'); inList = false; } out.push(`<h${hm[1].length}>${applyInline(hm[2])}</h${hm[1].length}>`); continue; }
    const lm = line.match(/^- (.+)/);
    if (lm) { if (!inList) { out.push('<ul>'); inList = true; } out.push(`<li>${applyInline(lm[1])}</li>`); continue; }
    if (inList && /^\s/.test(line) && line.trim()) { out[out.length - 1] = out[out.length - 1].replace(/<\/li>$/, ` ${applyInline(line.trim())}</li>`); continue; }
    if (inList) { out.push('</ul>'); inList = false; }
    if (!line.trim()) { out.push(''); continue; }
    out.push(`<p>${applyInline(line)}</p>`);
  }
  if (inList) out.push('</ul>');
  return out.join('\n');
}

// Release notes popup: shown by itself once for each release when it is found (it can be got from here), and once at the new version's
// first start after the app got it, whether by itself ("Auto Update") or from here: that it worked, and what is new. The two are kept
// apart (SHOWN_*), else the first would keep the second from ever coming. Also opened by "What's new?" in the gear's TotK Notes card.
// u: /api/update's answer.
function closeReleasePop() { const el = $('rnpop'); if (el) el.remove(); }
function showReleasePop(u) {
  if ($('rnpop')) return;
  const l = u.latest, rel = escapeHtml(l.release), out = ['available', 'failed'].includes(u.state);
  const head = out ? `TotK Notes ${rel} is out` : u.result && u.result.ok ? `TotK Notes was updated to ${rel}` : "What's new in TotK Notes " + rel;
  const el = document.createElement('div');
  el.id = 'rnpop';
  el.innerHTML = '<div class="rndim"></div><div id="rncard">' +
    `<div class="rn-head"><h2>${head}</h2>` +
    `${out ? `<small>You have ${escapeHtml(u.release)}. Your notes, settings and map stay as they are.</small>` : ''}</div>` +
    (l.notes.trim() ? `<div class="rn-body">${renderNotes(l.notes)}</div>` : '') +
    `<div class="rn-foot">${out ? `<button class="btn on" id="rnupdate" title="Downloads it, closes TotK Notes and opens the new version">Update to ${rel}</button>` : ''}` +
    `<button class="btn" id="rndismiss">${out ? 'Later' : 'Got it'}</button><span></span>` +
    '<a href="#" class="extlink" data-url="https://github.com/stonelantern/totk-notes/releases">All releases ↗</a></div>' +
    '</div>';
  document.body.appendChild(el);
  el.querySelector('.rndim').onclick = closeReleasePop;
  el.querySelector('#rndismiss').onclick = closeReleasePop;
  // (the gear's card says how far it is, and if it did not work, why)
  if (out) el.querySelector('#rnupdate').onclick = () => { closeReleasePop(); setSetup(true); startUpdate(); $('appcard').scrollIntoView({ block: 'nearest' }); };
  el.querySelectorAll('.extlink').forEach(a => { a.onclick = (e) => { e.preventDefault(); window.open(a.dataset.url, '_blank'); }; });
  el.addEventListener('pointerdown', (e) => { if (!e.target.closest('#rncard')) e.preventDefault(); });
  try { localStorage.setItem(out ? SHOWN_RELEASE : SHOWN_UPDATE, l.release); } catch (e) { /* (not kept) */ }
}
const startUpdate = () => postJSON('/api/update/install').then(loadUpdate, loadUpdate);
function maybeShowReleasePop(u) {
  const l = u.latest, got = u.state === 'current' && !!u.result && u.result.ok && !!l && u.result.release === l.release;
  if (!(got || (u.state === 'available' && !u.byItself)) || COMPACT || tour.el) return;
  if (!l || !l.notes || !l.notes.trim()) return;
  let shown;
  try { shown = localStorage.getItem(got ? SHOWN_UPDATE : SHOWN_RELEASE); } catch (e) { /* */ }
  if (shown === l.release) return;
  showReleasePop(u);
}
function loadUpdate() {
  getJSON('/api/update').then((u) => {
    $('gearbtn').classList.toggle('news', u.state === 'available' || !!(u.result && !u.result.ok));
    if (u.byItself && ['downloading', 'closing'].includes(u.state) && $('gamesetup').hidden) setSetup(true);
    if (!$('gamesetup').hidden) renderUpdate(u);
    maybeShowReleasePop(u);
    clearTimeout(updateTimer);
    if (['checking', 'downloading'].includes(u.state)) updateTimer = setTimeout(loadUpdate, u.state === 'checking' ? 1500 : 400);
  }, () => {});
}
function renderUpdate(u) {
  lastUpdate = u;
  const l = u.latest, r = u.result, mb = (n) => (n / 1e6).toFixed(1);
  const btn = (id, text, title) => `<button class="btn" id="${id}" title="${title}">${text}</button>`;
  const check = btn('updatenow', 'Check now', 'Ask GitHub for the newest version now');
  const whatsNew = l && l.notes.trim() ? `<div class="gs">${btn('releasenotes', "What's new?", `See what changed in ${escapeHtml(l.release)}`)}</div>` : '';
  // Each state's tag, warning, buttons, and what comes under them (a note, the release's notes).
  const say = (text) => `<div class="gs">${text}</div>`;
  const rel = l ? escapeHtml(l.release) : '';
  const [tag, warn, buttons, more] = {
    source: ['from the source', '', '', say('Running from the source: update it with git.')],
    off: ['not checked', '', check, ''],
    checking: ['checking…', '', '', ''],
    current: ['up to date', '', check, whatsNew],
    none: ['not checked', '', check, say('No release was found on GitHub.')],
    offline: ['not checked', `Could not check for updates (${escapeHtml(u.error)}).`, check, ''],
    available: [`${rel} is out`, '', btn('updateinstall', `Update to ${rel}`, 'Download it, close TotK Notes and open the new version (your data and settings stay)'), whatsNew],
    downloading: ['updating…', '', '', say(l ? `Downloading ${rel}: ${mb(u.got)} of ${mb(l.size)} MB` : '')],
    closing: ['updating…', '', '', say(`TotK Notes closes now and opens again as ${rel}.`)],
    failed: ['update failed', `The update to ${rel} did not work: ${escapeHtml(u.error)}`, btn('updateinstall', 'Try again', 'Download the new version again'), whatsNew],
  }[u.state] || ['', '', check, ''];
  const done = !r ? '' : r.ok ? (r.release === u.release ? `<div class="gs">Updated to ${escapeHtml(r.release)}.</div>` : '')
    : `<div class="gp warn">The update to ${escapeHtml(r.release)} did not finish: ${escapeHtml(r.error)}</div>`;
  // (one setting for all that the app asks of GitHub by itself: from the source that is the pictures of the voice memories alone, voicepictures.py)
  const on = u.state !== 'source', asks = on ? 'Check for updates<small>Asks GitHub for the newest version when the app starts, and gets the pictures of the voice memories from there, once.</small>'
    : 'Pictures of the voice memories<small>Gets them from GitHub, once, when the app starts.</small>';
  let check1 = true, auto = false;
  try {
    check1 = localStorage.getItem(UPDATE_CHECK) !== '0';
    auto = localStorage.getItem(UPDATE_AUTO) === '1';
  } catch (e) { /* (no storage: the defaults) */ }
  $('appcard').innerHTML = gameCard(u.state !== 'available' && u.state !== 'failed', 'TotK Notes', tag, false, `Version ${u.release}`, '',
    warn, buttons, more + done +
    `<label class="sw gsw"><input type="checkbox" id="updatecheck"${check1 ? ' checked' : ''}><u></u><span>${asks}</span></label>` +
    (on ? `<label class="sw gsw${check1 ? '' : ' off'}"><input type="checkbox" id="updateauto"${auto && check1 ? ' checked' : ''}${check1 ? '' : ' disabled'}><u></u>` +
          '<span>Auto Update<small>When the app starts and finds a new version, it updates right away: it closes and opens ' +
          'again as the new version a few seconds later. Off: it asks you first.</small></span></label>' : '') +
    // (PLANNED.md "Before release", 3: the app's About, here)
    '<div class="gs gabout">A fan-made app, not affiliated with, endorsed or sponsored by Nintendo. The map is built on ' +
    'this PC from your own copy of the game: the app ships none of its files.</div>');
}
$('appcard').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.id === 'releasenotes') { if (lastUpdate && lastUpdate.latest) showReleasePop(lastUpdate); return; }
  b.disabled = true;
  if (b.id === 'updateinstall') startUpdate(); else postJSON('/api/update/check').then(loadUpdate, loadUpdate);
});
addEventListener('keydown', (e) => { if (e.key === 'Escape') closeReleasePop(); });
$('appcard').addEventListener('change', (e) => {
  if (e.target.id === 'updateauto') {
    try { localStorage.setItem(UPDATE_AUTO, e.target.checked ? '1' : '0'); } catch (err) { /* (not kept) */ }
    return;
  }
  if (e.target.id !== 'updatecheck') return;
  try { localStorage.setItem(UPDATE_CHECK, e.target.checked ? '1' : '0'); } catch (err) { /* (not kept) */ }
  if (e.target.checked) postJSON('/api/update/check').then(loadUpdate, loadUpdate);
  else loadUpdate();
});

// ---- the Compact window's hotkey (the gear's card; app/hotkey.py, totknotes.py): a key the player chooses, pressed
// in the game, shows or hides the Compact window over it without taking the keyboard from the game. Kept by the
// launcher (config.json), so this card asks the server what it is (/api/hotkey).
// The keys a hotkey can end with, by the browser's code for them: the names hotkey.py KEYS knows.
const HOTKEY_CODES = {
  Space: 'Space', PageUp: 'PageUp', PageDown: 'PageDown', End: 'End', Home: 'Home', Insert: 'Insert', Delete: 'Delete',
  Pause: 'Pause', ScrollLock: 'ScrollLock', NumpadMultiply: 'Num*', NumpadAdd: 'Num+', NumpadSubtract: 'Num-',
  NumpadDecimal: 'Num.', NumpadDivide: 'Num/', Semicolon: ';', Equal: '=', Comma: ',', Minus: '-', Period: '.',
  Slash: '/', Backquote: '`', BracketLeft: '[', Backslash: '\\', BracketRight: ']', Quote: "'",
};
function hotkeyName(e) {
  const c = e.code || '';
  // A letter by the letter the key makes (Windows registers letters by the keyboard's layout: on an AZERTY one the
  // key in QWERTY's Q place is A), the rest by the key's place (the number row's keys are 0-9 on every layout).
  const letter = typeof e.key === 'string' && /^[a-z]$/i.test(e.key) ? e.key.toUpperCase() : null;
  const key = /^Key[A-Z]$/.test(c) ? letter || c.slice(3) : /^Digit\d$/.test(c) ? c.slice(5) : /^F\d{1,2}$/.test(c) ? c
    : /^Numpad\d$/.test(c) ? `Num${c.slice(6)}` : HOTKEY_CODES[c];
  if (!key) return null;
  return [e.ctrlKey && 'Ctrl', e.altKey && 'Alt', e.shiftKey && 'Shift', e.metaKey && 'Win', key].filter(Boolean).join('+');
}
let hotkeyListening = false;
function loadHotkey() {
  getJSON('/api/hotkey').then(renderHotkey, () => {});
}
function renderHotkey(h) {
  const tag = !h.available ? 'not here' : h.on ? escapeHtml(h.keys) : h.keys ? 'not set' : 'off';
  const name = hotkeyListening ? 'Press the keys now (Esc: cancel)' : h.keys ? `Hotkey: ${h.keys}` : 'No hotkey';
  const buttons = !h.available ? ''
    : `<button class="btn" id="hotkeyset" title="Then press the keys: Ctrl, Alt, Shift or Win with a letter, a number or an F key">${h.keys ? 'Change…' : 'Set a hotkey…'}</button>` +
      (h.keys ? '<button class="btn" id="hotkeyoff" title="No hotkey: the key goes back to the game">Turn off</button>' : '');
  $('hotkeycard').innerHTML = gameCard(!!h.on, 'Compact window', tag, false, name, '', h.error ? escapeHtml(h.error) : '', buttons,
    `<div class="gs">${h.available
      ? 'Press it in the game to show or hide the Compact window over it: the game keeps the keyboard and stays fullscreen ' +
        '(a borderless or windowed one). While set, the game does not get that key.'
      : 'Only in the app\'s own window: not when TotK Notes runs in a browser.'}</div>`);
}
function setHotkey(keys) {
  hotkeyListening = false;
  postJSON(`/api/window/hotkey?keys=${encodeURIComponent(keys)}`).then(loadHotkey, loadHotkey);
}
$('hotkeycard').addEventListener('click', (e) => {
  const b = e.target.closest('button');
  if (!b) return;
  if (b.id === 'hotkeyoff') setHotkey('');
  if (b.id === 'hotkeyset') {
    hotkeyListening = true;
    b.blur();
    loadHotkey();
  }
});
// (in the capture phase, before any other key handler of the page: the keys pressed are the hotkey, nothing else)
addEventListener('keydown', (e) => {
  if (!hotkeyListening) return;
  e.preventDefault();
  e.stopPropagation();
  if (e.key === 'Escape') { hotkeyListening = false; loadHotkey(); return; }
  const keys = hotkeyName(e);
  if (keys) setHotkey(keys);        // (a modifier alone: waited past, for the key that goes with it)
}, true);

// The programs the player named as the game (server.py game_program).
function renderPrograms(g) {
  const ul = $('gameprogs'), dl = $('gameprocs');
  ul.textContent = ''; dl.textContent = '';
  for (const name of g.extra || []) {
    const li = document.createElement('li'), x = document.createElement('button');
    li.textContent = name; x.textContent = '×'; x.title = 'Remove';
    x.onclick = () => gameProgram(name, true);
    li.append(x); ul.append(li);
  }
  for (const name of g.processes || []) { const o = document.createElement('option'); o.value = name; dl.append(o); }
}
async function gameProgram(name, remove) {
  const note = $('gamenote');
  try {
    const res = await postJSON('/api/game/program', { name, remove });
    note.textContent = res.ok ? (remove ? 'Removed.' : 'Added. The app looks for it from now on.') : res.note || 'Not a program name.';
  } catch (e) { note.textContent = 'Could not do that.'; }
  loadGame();
}

// The report (server.py game_report): the Status tab's Copy report, the one place for it. When the clipboard is not
// allowed, the text is shown to copy by hand.
$('reportbtn').onclick = async () => {
  const b = $('reportbtn'), box = $('gamereporttext');
  b.textContent = 'Making the report…';
  let text = '';
  try { text = (await getJSON('/api/game/report')).text; } catch (e) { b.textContent = 'Could not make the report'; }
  if (text && frameWhy.last) {
    // The map window's own part, over the last seconds it was drawn in (frames.js).
    text += `\nmap window: ${framesSaid()}; WebGL ${GLR.format === 0x8C43 ? 'sRGB target' : 'float target'}`;      // (0x8C43: SRGB8_ALPHA8, gl.js resize)
  }
  if (text) {
    try { await navigator.clipboard.writeText(text); box.hidden = true; b.textContent = 'Copied: paste it where you send it'; }
    catch (e) { box.hidden = false; box.value = text; box.select(); b.textContent = 'Select the text and copy it'; }
  }
  setTimeout(() => { b.textContent = 'Copy report'; }, 5000);
};

// Whether the app can make the game fast travel now (the reading's `travel`, the status row's answer): kept on its own,
// since state.live is Link's position alone. The card read state.live.travel, which never existed, so from 2026-12-01
// to 2026-12-07 no card ever showed Travel; its checks had set state.live to a made-up {travel: true} (card.js canTravelTo).
function noteTravel(res) {
  state.canTravel = !!(res && res.running && res.travel);
}

function applyLive(res) {
  res = placeLive(res);
  noteTravel(res);
  noteHealth(res);
  noteSeen(res);
  noteDone(res);
  noteHorse(res);
  noteMedallions(res);
  noteSpots(res);
  // (the map's stamps and pins: asked for at once when the reading's number for them changes, stamps.js)
  if (typeof noteMarks === 'function') noteMarks(res);
  if (typeof noteVoice === 'function') noteVoice(res);
  liveTracked = res.tracked == null ? null : res.tracked;
  if (liveTracked != null && liveTracked !== state.tracked) {
    state.tracked = liveTracked;
    if (typeof updateQuestMarkers === 'function') updateQuestMarkers();
    draw();
  }
  const now = performance.now() / 1000;
  if (!res.pos && res.running && state.live && now - lastSeen < HOLD) return;
  if (res.pos) lastSeen = now;
  noteLinkPosition(res.pos);
  noteWarp(res);
  if (res.pos && !res.facing) res.facing = state.facing;
  addReading(res);
  // (after the two that see a fast travel begin: through one, the map stays on the place he left, dungeon.js)
  if (typeof noteDungeon === 'function') noteDungeon(res);
  noteLoad(res);
  state.running = res.running;
  // The game's play time counter, read live once a second (the session's Played: heropath.js).
  if (res.vals && res.vals.playtime != null) state.livePlay = res.vals.playtime;
  state.live = res.pos;
  state.facing = res.facing;
  $('livestate').className = 'dot' + (res.pos ? ' on' : '');
  $('livetext').textContent = res.pos ? 'Link' : res.denied ? "Game running, but Windows won't let the app open it" : res.blocked ? "Game running, but the app can't read it" : res.starting ? 'Game starting…' : !res.running ? 'Game not running'
    : res.support === 'missing' ? "Game running; Link isn't found in this game version"
    : res.learning ? 'Game running; working out this game version (load a save)' : 'Game running, no position yet';
  // The place Link is in (nearby.js placeLine: a shrine's name, else the region), the coordinates under it.
  const place = res.pos && typeof placeLine === 'function' ? placeLine(res) : '';
  if (place && typeof PLACE_TITLES !== 'undefined' && PLACE_TITLES[placeSource] && $('place').title !== PLACE_TITLES[placeSource]) $('place').title = PLACE_TITLES[placeSource];
  if ($('placename').textContent !== place) {
    $('placename').textContent = place;
    $('placehy').innerHTML = place.split(' ').map((w) => `<span>${escapeHtml(w)}</span>`).join('');
    $('place').hidden = !place;
  }
  const where = res.pos ? gameCoords(res.pos).replace(/, /g, ' · ') : '';
  if ($('livecoord').textContent !== where) $('livecoord').textContent = where;
  // Rupees and hearts read live (server.py live_values), a compact line under the coordinates, and the play time in the
  // card's top row; the save's numbers in the stats list below stay as they are.
  const v = res.pos && res.vals;
  // (the game's own heart, rupee and clock pictures, tinted)
  const vt = v ? [v.hearts != null ? `<div title="Hearts"><i class="gi heart"></i>${v.hearts}${v.maxHearts != null ? `<small>/${v.maxHearts}</small>` : ''}</div>` : '',
    v.rupees != null ? `<div title="Rupees"><i class="gi rupee"></i>${v.rupees.toLocaleString()}</div>` : ''].join('') : '';
  if ($('livevals').dataset.html !== vt) { $('livevals').dataset.html = vt; $('livevals').innerHTML = vt; }
  // Link's stamina: the game's own wheel after the heart (stamina.js), read 30 times a second.
  if (typeof noteStamina === 'function') noteStamina($('livevals'), v && res.stamina, v && v.maxStamina);
  const pt = v && v.playtime != null ? `<i class="gi clock"></i>${hms(v.playtime)}` : '';
  if ($('liveplay').dataset.html !== pt) { $('liveplay').dataset.html = pt; $('liveplay').innerHTML = pt; $('liveplay').hidden = !pt; }
  if (!res.pos) draw();
  if (typeof onLive === 'function') onLive();
}

// Link's position as a stream of server-sent events; the browser reconnects by itself if the server restarts.
function streamLive() {
  const es = new EventSource('/api/live/stream');
  es.onmessage = (e) => applyLive(JSON.parse(e.data));
  es.onerror = () => { state.live = null; state.canTravel = false; draw(); };
}

// Every icon picture made ready for drawing soon after the page opens, a few at a time between frames. A picture is
// only unpacked and sent to the graphics card the first time it is drawn, and the pictures of the effects (the flash
// of an icon chosen, the look of the icon under the mouse, the warps, the pins' ring) are not drawn until then: the
// first click on an icon after opening the map stuttered while its flash's pictures were made ready (reported
// 2026-11-09; a first hover and click took 10 ms a frame against 3 afterwards in a browser, more in the app's window).
const warmed = new Set();
function warmTextures() {
  const names = [...images.keys()].filter((n) => !warmed.has(n));
  let k = 0;
  const step = () => {
    const t0 = performance.now();
    // At most 3 ms of it per turn, so no frame is held up by the warming itself.
    while (k < names.length && performance.now() - t0 < 3) {
      const im = images.get(names[k]);
      if (im && im.ok) { GLR.iconTexture(names[k]); warmed.add(names[k]); }
      k++;
    }
    if (k < names.length) setTimeout(step, 30);
  };
  step();
}

// Every script of the page has run. main() starts as main.js loads, with 16 scripts of index.html still to come, and
// what it starts (the frame loop, the live stream, the polls and their replies) reaches their names: with a script slow
// to come, the page stopped on "The map's data did not load: COMPACT is not defined" (notes.js), and the live stream's
// handler threw on sessionWatch (2026-12-22, each script after main.js held back a second: spike/loadorder.py). Its
// first requests still go out at once; only what follows them waits. Measured on five loads of a test server's page:
// the scripts had all run 36 to 89 ms before the markers came in four, and 14 ms after them in the first load after the
// server started (as the app's own start is), where main() waited those 14 ms.
const pageLoaded = new Promise((ok) => {
  if (document.readyState !== 'loading') ok();
  else document.addEventListener('DOMContentLoaded', () => ok(), { once: true });
});
// A script that never comes would leave main() waiting with no word, the page never filling (the audit's rule at the
// foot of this file): after PAGE_WAIT_MS it stops as a failed request does, on the card with its Try again. The
// longest start seen is 31 s, every script after main.js held back a second (spike/loadorder.py); a normal one has them
// all in 0.1 to 0.3 s.
const PAGE_WAIT_MS = 60000;
function pageReady() {
  let timer;
  const late = new Promise((ok, no) => {
    timer = setTimeout(() => no(new Error('a script of the page had not come after a minute')), PAGE_WAIT_MS);
  });
  return Promise.race([pageLoaded, late]).finally(() => clearTimeout(timer));
}

async function main() {
  preload(state.layer);
  PARTS = await getJSON('/assets/icon_parts.json');
  for (const p of Object.values(PARTS)) {
    for (const l of p.layers) {
      icon(l.tex);
      // Every texture of the material too, not only the first. The flash of an icon chosen has a layer with a second
      // one (P_EfLine_02: Ohtasan_Elec) that no icon at rest uses, so it was first asked for at the first click, and
      // a picture arriving rebuilds the legend (iconsArrived): 230 ms in which the window stood still, measured in
      // the app's own window 2026-11-10 (a frame's drawing was under 2 ms throughout, which is why warming the
      // textures alone had not helped).
      for (const tex of (l.mat && l.mat.tex) || []) icon(tex);
      if (l.noise) icon(l.noise.tex);
    }
    for (const frames of Object.values(p.states)) for (const f of frames) for (const ch of Object.values(f)) if (ch.tex) icon(ch.tex);
  }
  for (const t of Object.values(TYPES)) {
    if (t.icon) icon(t.icon);
    for (const tex of Object.values(t.tex || {})) icon(tex);
  }
  const [res, voices] = await Promise.all([getJSON('/api/markers'), getJSON('/api/voice').catch(() => null)]);
  await pageReady();          // (from here on main() reaches the scripts after this one)
  state.markers = res.markers;
  state.depths = res.depths || { extend: [] };
  state.dungeonList = res.dungeons || [];
  state.warps = res.warps || [];
  // (dungeon.js is here by now, pageReady; not if it was lost, and prefs.js then loads the page again)
  if (typeof setDungeons === 'function') setDungeons(state.dungeonList);
  if (voices && typeof takeVoice === 'function') {
    takeVoice(voices);
    state.markers = state.markers.concat(voiceMarkers());      // (after the temples' maps: each says which it is in)
  }
  state.finishedTiles = res.finished || null;
  setDone('0'.repeat(res.markers.length));
  renderFilters();
  await pollProgress();
  applyLive(await getJSON('/api/live'));
  if (state.live) centerOnLink();
  draw();
  requestAnimationFrame(animate);
  setInterval(pollProgress, 3000);
  pollDragons();
  if (typeof Dragon3D !== 'undefined') {
    Dragon3D.init().then(() => { dragonLookUI(); draw(); });
    requestAnimationFrame(dragonFrame);
  }
  streamLive();
  // Legend icons need the icon images, which arrive after the first render.
  setTimeout(renderFilters, 800);
  setTimeout(warmTextures, 1200);
  setTimeout(warmTextures, 6000);     // the pictures that had not arrived yet the first time
  if (!COMPACT) setTimeout(loadUpdate, 3000);     // (the update check: after the map's own start)
  watchFonts();
}

// The places' names and the legend's pictures are measured and drawn once: what was done before the game's fonts arrived is
// done again. The names as each of their two arrives: were one of them to fail, text in the other would stay as it was
// measured without it, its words over each other or cut off.
function watchFonts() {
  const names = ['30px NTLG', '20px Hylian'].map((font) => document.fonts.load(font).then(() => {
    remeasureLabels();
    draw();
  }, (e) => console.error(e)));
  Promise.all([...names, document.fonts.ready]).then(() => {
    legendCanvases.clear();
    renderFilters();
    draw();
  });
}

// One request that fails at the start (the server busy, a file missing) left a page that never filled, with no word
// (audit 2026-11-17): it is said, with a way to try again.
if (GL_ON) {
  main().catch((e) => {
    console.error(e);
    if (typeof lostScripts !== 'undefined' && lostScripts.length) return;        // (prefs.js loads the page again)
    showStop("The map's data did not load", `${e && e.message ? e.message : e}`, [['Try again', () => location.reload()]],
             'If it keeps happening, close TotK Notes and open it again.');
  });
}
