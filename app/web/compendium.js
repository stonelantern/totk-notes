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
      if (typeof dungeonGoTo === 'function') dungeonGoTo(p);
      if (p[3] !== state.layer && !state.dungeon) setLayer(p[3]);
      state.cx = p[0];
      state.cz = p[2];
      state.scale = Math.max(state.scale, 0.6);
    }
  }
  focusChanged();
  if (how === 'none') { renderBook(); return; }
  closeBook();
}

// A pinned entry's picture on the map: its own Compendium picture in a round frame with a soft glow, drawn as the dragons'
// pictures are (dragons.js dragonSprite), the glow in the gold of the pins' rings. The picture is the page's
// /assets/compendium/<actor>.png (the game's own, from the first run); until it has come, the place is the gold dot.
// A picture that could not be read is asked for again after ENTRY_RETRY ms, three times in all (it stayed a dot until
// the page was reloaded when its first request failed, for example while the data was being built, 2026-11-30).
const ENTRY_PIN_SIZE = 36;                     // CSS pixels across at a 1080-pixel-high window (iconScale): a little over half a dragon's 64
const ENTRY_GLOW = [255, 228, 138];
const ENTRY_RETRY = 10000;
const entryPictures = new Map();               // actor -> Image (loading, loaded, or .failed: when it failed)
const entrySprites = new Map();                // actor|size -> {c, half}
function entrySprite(actor, s) {
  const key = `${actor}|${Math.round(s * 10)}`;
  if (entrySprites.has(key)) return entrySprites.get(key);
  let img = entryPictures.get(actor);
  if (img && img.failed && img.tries < 3 && performance.now() - img.failed > ENTRY_RETRY) img = null;
  if (!img) {
    const tries = ((entryPictures.get(actor) || {}).tries || 0) + 1;
    const im = img = new Image();
    im.tries = tries;
    im.onload = () => draw();
    // (a redraw once it may be asked again, so that a still map does not keep the dot; three tries, then the dot)
    im.onerror = () => { im.failed = performance.now(); if (tries < 3) setTimeout(draw, ENTRY_RETRY + 50); };
    img.src = `/assets/compendium/${encodeURIComponent(actor)}.png`;
    entryPictures.set(actor, img);
  }
  if (img.failed || !img.complete || !img.naturalWidth) return null;
  const dpr = devicePixelRatio, half = Math.ceil(s / 2 + 14), rad = s / 2;
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(half * 2 * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, half * dpr, half * dpr);
  const [r, gr, b] = ENTRY_GLOW;
  g.shadowColor = `rgba(${r}, ${gr}, ${b}, .8)`;
  g.shadowBlur = 11;
  g.fillStyle = '#000';
  for (let i = 0; i < 2; i++) { g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.fill(); }
  g.shadowColor = 'transparent';
  g.fillStyle = 'rgba(0, 0, 0, .75)';
  g.beginPath(); g.arc(0, 0, rad + 1, 0, Math.PI * 2); g.fill();
  g.save();
  g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.clip();
  g.drawImage(img, -rad, -rad, s, s);
  g.restore();
  const sp = { c, half };
  entrySprites.set(key, sp);
  return sp;
}

// The pinned places (drawHighlights), under the pins' ring: each its entry's picture (entrySprite), or the gold dot
// this map showed them with while the picture has not come (or there is none). "Show where it is placed" draws its
// places the same way (drawHighlights; the player, 2026-11-30: every way of showing an entry shows its picture).
function drawEntryPins() {
  // (focus.js loads after this file, and a frame can be drawn before it has come, an icon's picture arriving: nothing
  // is pinned yet then)
  if (state.hideIcons || typeof focusActive !== 'function' || !focusActive() || !Object.keys(focus.entries).length) return;
  const s = ENTRY_PIN_SIZE * iconScale(), dot = 7 * iconScale();
  ctx.save();
  ctx.lineWidth = 2;
  ctx.fillStyle = 'rgba(255, 228, 138, .35)';
  ctx.strokeStyle = 'rgba(255, 240, 190, .95)';
  const w = mapView.w, h = mapView.h;
  for (const m of state.markers) {
    if (m.type !== 'entrypin' || m.layer !== state.layer) continue;
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    if (x < -s || y < -s || x > w + s || y > h + s) continue;
    const sp = m.actor && entrySprite(m.actor, s);
    if (sp) {
      ctx.drawImage(sp.c, x - sp.half, y - sp.half, sp.half * 2, sp.half * 2);
      continue;
    }
    ctx.beginPath();
    ctx.arc(x, y, dot, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
  }
  ctx.restore();
}

// ---- a Compendium entry's places on the map

let highlight = null;     // {name, places}

function showPlaces(e) {
  highlight = { name: e.name, places: e.places, actor: e.actor };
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
  if (near && typeof dungeonGoTo === 'function') dungeonGoTo(near);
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
  const s = 7 * iconScale(), ps = ENTRY_PIN_SIZE * iconScale(), w = mapView.w, h = mapView.h;
  ctx.save();
  ctx.lineWidth = 2;
  for (const p of highlight.places) {
    if (p[3] !== state.layer) continue;
    const [x, y] = toScreen(p[0], p[2]);
    if (x < -ps || y < -ps || x > w + ps || y > h + ps) continue;
    const sp = highlight.actor && entrySprite(highlight.actor, ps);
    if (sp) {
      ctx.drawImage(sp.c, x - sp.half, y - sp.half, sp.half * 2, sp.half * 2);
      continue;
    }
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
