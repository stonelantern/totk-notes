// Pinning a Compendium entry's places, and showing them on the map.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- pinning a Compendium entry's places (focus.js focus.entries)

// The Compendium, fetched once: for the book, the pinned places and Quick search, in either window.
let compendiumByActor = null, compendiumLoading = null;
function loadCompendium() {
  if (!compendiumLoading) {
    compendiumLoading = (book.entries ? Promise.resolve({ entries: book.entries }) : getJSON('/api/compendium')).then((res) => {
      book.entries = res.entries;
      compendiumByActor = new Map(res.entries.map((e) => [e.actor, e]));
      return res.entries;
    }).catch(() => { compendiumLoading = null; return []; });
  }
  return compendiumLoading;
}
function entryName(actor) {
  const e = compendiumByActor && compendiumByActor.get(actor);
  return e ? e.name : actor;
}
function entryPinCount(e) {
  const which = focus.entries[e.actor];
  return !which ? 0 : which === 'all' ? e.places.length : which.length;
}

// The pinned places made into markers again (pinned or unpinned here or in the other window).
function updateEntryPins() {
  const make = () => { updateQuestMarkers(); renderFocusChip(); draw(); };
  if (Object.keys(focus.entries).length && !compendiumByActor) loadCompendium().then(make);
  else make();
}

// Pin nearest: the place nearest Link on his layer; without him, nearest the map's centre on the layer shown, else
// on any layer. Pin all: every place, as the legend's Pin all. Either closes the book and shows the map.
function pinEntry(e, how) {
  if (how === 'none') delete focus.entries[e.actor];
  else if (how === 'all') {
    focus.entries[e.actor] = 'all';
    const near = nearestToLink(e.places.map((p) => [p[0], p[2], p[3]]));
    if (near) followToPin(near[2], [near[0], near[1]]);
  }
  else {
    const from = state.live || [state.cx, 0, state.cz], layer = state.live ? layerOf(state.live) : state.layer;
    const dist = (p) => Math.hypot(p[0] - from[0], p[2] - from[2]);
    let best = -1;
    for (const sameLayer of [true, false]) {
      e.places.forEach((p, k) => {
        if ((!sameLayer || p[3] === layer) && (best < 0 || dist(p) < dist(e.places[best]))) best = k;
      });
      if (best >= 0) break;
    }
    const which = focus.entries[e.actor];
    if (which !== 'all') focus.entries[e.actor] = [...new Set([...(which || []), best])];
    const p = e.places[best];
    // Following Link, the auto-zoom takes it in (followToPin); else the map goes to it.
    if (!followToPin(p[3], [p[0], p[2]])) {
      pauseFollow();
      if (p[3] !== state.layer) setLayer(p[3]);
      state.cx = p[0];
      state.cz = p[2];
      state.scale = Math.max(state.scale, 0.6);
    }
  }
  focusChanged();
  if (how === 'none') { renderBook(); return; }
  closeBook();
}

// The pinned places' dots: the gold dot this map shows an entry's places with (drawHighlights), under the pins' ring.
function drawEntryPins() {
  if (state.hideIcons || !Object.keys(focus.entries).length) return;
  const s = 7 * iconScale();
  ctx.save();
  ctx.lineWidth = 2;
  ctx.fillStyle = 'rgba(255, 228, 138, .35)';
  ctx.strokeStyle = 'rgba(255, 240, 190, .95)';
  const w = canvas.clientWidth, h = canvas.clientHeight;
  for (const m of state.markers) {
    if (m.type !== 'entrypin' || m.layer !== state.layer) continue;
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    if (x < -s || y < -s || x > w + s || y > h + s) continue;
    ctx.beginPath();
    ctx.arc(x, y, s, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

// ---- a Compendium entry's places on the map

let highlight = null;     // {name, places}

function showPlaces(e) {
  highlight = { name: e.name, places: e.places };
  closeBook();
  // The layer with most of them, and the one nearest Link (or the map's centre) in the middle.
  const by = {};
  for (const p of e.places) by[p[3]] = (by[p[3]] || 0) + 1;
  const layer = Object.keys(by).sort((a, b) => by[b] - by[a])[0];
  if (layer !== state.layer) setLayer(layer);
  const from = state.live || [state.cx, 0, state.cz];
  const near = e.places.filter((p) => p[3] === layer)
    .sort((a, b) => Math.hypot(a[0] - from[0], a[2] - from[2]) - Math.hypot(b[0] - from[0], b[2] - from[2]))[0];
  pauseFollow();
  if (near) { state.cx = near[0]; state.cz = near[2]; }
  const hl = $('highlight');
  hl.hidden = false;
  hl.innerHTML = `${escapeHtml(e.name)}: ${e.places.length} placed · <u>clear</u>`;
  hl.onclick = () => { highlight = null; hl.hidden = true; draw(); };
  draw();
}

function drawHighlights() {
  if (!state.solo) drawEntryPins();
  if (typeof drawRoute === 'function') drawRoute();
  if (!highlight || state.solo) return;
  const s = 7 * iconScale();
  ctx.save();
  ctx.lineWidth = 2;
  for (const p of highlight.places) {
    if (p[3] !== state.layer) continue;
    const [x, y] = toScreen(p[0], p[2]);
    ctx.beginPath();
    ctx.arc(x, y, s, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(255, 228, 138, .35)';
    ctx.fill();
    ctx.strokeStyle = 'rgba(255, 240, 190, .95)';
    ctx.stroke();
  }
  ctx.restore();
}

// The legend is drawn again as the save changes, so an entry can go without its mouseleave: leaving the list ends it.
$('filters').addEventListener('mouseleave', () => { if (state.solo) { state.solo = null; draw(); } });
