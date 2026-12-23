// The mouse and keyboard on the map, the layer buttons and switches, Follow Link.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- interaction

let drag = null;
canvas.addEventListener('mousedown', (e) => {
  if (e.button !== 0) return;          // the right button opens the stamp menu (stamps.js)
  finishMapChange(true);
  followEase = null;
  drag ={ x: e.clientX, y: e.clientY, cx: state.cx, cz: state.cz };
  canvas.classList.add('drag');
});
addEventListener('mouseup', (e) => {
  // A click (no drag) on an icon: the flash of light the game's map shows when an icon is chosen.
  if (drag && Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 4) {
    decideEffect();
    // A temple's or the Castle's icon opens its own map (dungeon.js), and a temple's its card over it too, for its
    // Travel (a travel point: state.travelOpen has it); any other icon its card (card.js), and a click on no icon
    // closes the card.
    const m = state.selected >= 0 ? state.markers[state.selected] : null;
    if (m && m.type === 'location' && typeof DUNGEONS !== 'undefined' && DUNGEONS.has(m.key)) {
      if (typeof closeCard === 'function') closeCard();
      const ld = state.linkDungeon;
      enterDungeon(m.key, ld && ld.key === m.key ? ld.floor : DUNGEONS.get(m.key).default);
      if (typeof openCard === 'function' && state.travelOpen[state.selected] != null) openCard();
    } else if (typeof openCard === 'function') openCard();
  }
  drag = null;
  canvas.classList.remove('drag');
});

// On the layer it was chosen on: the game plays it for a pin seen from another layer too, where the pin is the shown
// layer's small one (seen on the game, 2026-12-21: the map on the Depths, a surface pin chosen with A).
function decideEffect() {
  const m = state.selected >= 0 ? state.markers[state.selected] : null;
  if (m) addWarp(m.pos[0], m.pos[2], otherLayer(m) ? state.layer : m.layer, 'decide');
}
canvas.addEventListener('mousemove', (e) => {
  state.mouse = [e.clientX, e.clientY];
  if (drag) {
    const [dx, dz] = screenDelta(e.clientX - drag.x, e.clientY - drag.y);
    state.cx = drag.cx - dx;
    state.cz = drag.cz - dz;
    pauseFollow();
    inputAt = performance.now() / 1000;
    $('tip').hidden = true;
  } else {
    hoverAt(e.clientX, e.clientY);
  }
  draw();
});
canvas.addEventListener('mouseleave', () => { $('tip').hidden = true; state.mouse = null; state.selected = -1; draw(); });
canvas.addEventListener('wheel', (e) => {
  e.preventDefault();
  finishMapChange(true);
  followEase = null;
  inputAt = performance.now() / 1000;
  const [wx, wz] = toWorld(e.clientX, e.clientY);
  state.scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, state.scale * Math.exp(-e.deltaY * 0.0015)));
  if (following() && pinZoom.pin) pinZoom.off = true;      // your zoom, until Follow Link is clicked again
  // While the map follows Link it zooms on him; else on the mouse.
  if (!following()) {
    const [dx, dz] = screenDelta(e.clientX - mapView.w / 2, e.clientY - mapView.h / 2);
    state.cx = wx - dx;
    state.cz = wz - dz;
  }
  hoverAt(e.clientX, e.clientY);
  draw();
}, { passive: false });
addEventListener('resize', draw);

function hoverAt(sx, sy) {
  const hits = [];
  for (const [m, done, , i] of visibleMarkers()) {
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    const r = iconSize(m.type) * 0.4;
    // (a place's tick as the Legend counts it: shown by the game's own flag counts, markers.js placeFound)
    if (Math.abs(x - sx) <= r && Math.abs(y - sy) <= r) {
      hits.push([m, m.type === 'location' ? placeFound(m, i) : done, Math.hypot(x - sx, y - sy), i]);
    }
  }
  const tip = $('tip');
  // The nearest icon under the mouse is the selected one.
  state.selected = hits.length ? hits.reduce((a, b) => (b[2] < a[2] ? b : a))[3] : -1;
  // (the icon whose card is open is left out: the card says it all, card.js; the others under the mouse stay)
  if (typeof cardShows === 'function') {
    for (let k = hits.length - 1; k >= 0; k--) if (cardShows(hits[k][0])) hits.splice(k, 1);
  }
  if (!hits.length) { tip.hidden = true; return; }
  hits.sort((a, b) => a[1] - b[1]);
  const rows = hits.slice(0, 8).map(([m, done, , i], k) =>
    `<div><span class="${done ? 'done' : 'todo'}">${done ? '✓' : '◇'}</span> ${escapeHtml(placeName(m))}</div>` +
    // (your own note on it, focus.js pinNote)
    (typeof pinNote === 'function' && pinNote(m) ? `<div class="pnote">✎ ${escapeHtml(pinNote(m))}</div>` : '') +
    (m.contents ? `<div class="more devs">${dispenserHtml(m, i)}</div>` : '') +
    (m.detail ? `<div class="more">${escapeHtml(m.detail)}</div>` : '') +
    (lootShown(m, done, i) ? lootHtml(m, i) : '') +
    // (a Korok's puzzle, the other end of its line, and where it is from Link, and for the first one under the mouse
    // its puzzle object's picture: korok.js)
    (m.type === 'korok' || m.type === 'korok_carry'
      ? (k === 0 ? korokPicture(m) : '') + korokTipRows(m).map((r) => `<div class="more">${escapeHtml(r)}</div>`).join('') : '') +
    (m.type === 'location' && typeof DUNGEONS !== 'undefined' && DUNGEONS.has(m.key) ? '<div class="more">Click: its map</div>' : ''));
  if (hits.length > 8) rows.push(`<div class="more">and ${hits.length - 8} more</div>`);
  rows.push(`<div class="more coord">${gameCoords(hits[0][0].pos)}</div>`);
  tip.innerHTML = rows.join('');
  tip.hidden = false;
  tip.style.left = `${Math.min(sx + 16, innerWidth - tip.offsetWidth - 10)}px`;
  tip.style.top = `${Math.min(sy + 16, innerHeight - tip.offsetHeight - 10)}px`;
}

// keep: a dungeon's map stays on view (dungeon.js sets its layer); else the world map is shown.
function setLayer(layer, keep = false) {
  if (!keep && state.dungeon && typeof leaveDungeon === 'function') leaveDungeon();
  state.layer = layer;
  for (const b of document.querySelectorAll('#layers button[data-layer]')) b.classList.toggle('on', b.dataset.layer === layer);
  preload(layer);
  renderFilters();
  draw();
}
for (const b of document.querySelectorAll('#layers button[data-layer]')) {
  b.onclick = () => { if (b.dataset.layer !== state.layer) pauseFollow(); setLayer(b.dataset.layer); };
}

$('hidedone').checked = state.hideDone;
$('hidedone').onchange = (e) => {
  state.hideDone = e.target.checked;
  try { localStorage.setItem('totknotes.hidedone', e.target.checked ? '1' : '0'); } catch (err) { /* not kept */ }
  togglesChanged();
};

// Hide completed and Show undiscovered also decide what Quick search finds: an open search is run again.
function togglesChanged() {
  if ($('search').value.trim()) runSearch();
  draw();
}

// The main window and the compact one show the same choices: what one keeps (the legend, Hide completed, Show
// undiscovered, the dragons' look, the pins) the other takes up the moment it changes (the browser tells every other
// page of the app when one changes its stored settings), as well as when it opens.
addEventListener('storage', (e) => {
  if (e.key === 'totknotes.types2') {
    state.enabled = loadPrefs();
    if (typeof renderFocusChip === 'function') renderFocusChip();     // (the pins shown or hidden: panel.js presets)
  } else if (e.key === 'totknotes.undiscovered') $('undiscovered').checked = state.showUndiscovered = loadFlag(e.key, false);
  else if (e.key === 'totknotes.hidedone') $('hidedone').checked = state.hideDone = loadFlag(e.key, false);
  else if (e.key === FPS_KEY) { fpsPref = e.newValue === 'max' ? 'max' : '30'; fpsUI(); return; }
  else if (e.key === 'totknotes.dragonlook') {
    dragonLookPref = e.newValue === 'pictures' ? 'pictures' : '3d';
    dragonLookUI();
  } else return;
  if (typeof labelLayout !== 'undefined') labelLayout.key = '';
  if (typeof renderFilters === 'function') renderFilters();
  togglesChanged();
});
$('undiscovered').checked = state.showUndiscovered;
$('undiscovered').onchange = (e) => {
  state.showUndiscovered = e.target.checked;
  try { localStorage.setItem('totknotes.undiscovered', e.target.checked ? '1' : '0'); } catch (err) { /* not kept */ }
  togglesChanged();
};
// Follow Link is a mode: moving the map, zooming out to look around or picking another layer pauses it. It picks up
// again by itself once Link moves: at once if he was standing still when the map was last touched, else after
// FOLLOW_DELAY seconds without touching it (so the map is not pulled away while he walks and you look around).
const FOLLOW_DELAY = 4, STILL = 0.6;
let followPause = null;          // {at (s), moving: whether Link was moving then}
let moveAnchor = null, lastMove = -Infinity;

function following() {
  return state.follow && !followPause;
}

function linkMoving(now = performance.now() / 1000) {
  return now - lastMove < 0.5;
}

function noteLinkPosition(pos) {
  if (!pos) return;
  if (!moveAnchor || Math.hypot(pos[0] - moveAnchor[0], pos[1] - moveAnchor[1], pos[2] - moveAnchor[2]) > 0.5) {
    moveAnchor = pos.slice();
    lastMove = performance.now() / 1000;
  }
}

function pauseFollow() {
  finishMapChange(true);
  followEase = null;
  if (!state.follow) return;
  const now = performance.now() / 1000;
  followPause = { at: now, moving: linkMoving(now) };
  followUI();
}

function resumeFollow(force = false) {
  if (!followPause) return;
  const now = performance.now() / 1000;
  if (!force && (drag || !linkMoving(now) || now - followPause.at < (followPause.moving ? FOLLOW_DELAY : STILL))) return;
  if (!force && typeof voiceGuiding === 'function' && voiceGuiding()) return;     // (a listening journey has the map: voiceplay.js)
  followPause = null;
  followUI();
}

// Following Link with icons pinned (focus.js), the map zooms so that the nearest pinned icon on his layer stays in
// view: out while it is far, in as he nears it, up to NEAREST_SCALE (the map's nearest zoom level, where icons stand
// apart), easing there over about PIN_ZOOM_EASE seconds. Zooming by hand (the mouse wheel) leaves the zoom to you
// until Follow Link is clicked again or the pins change.
const PIN_ZOOM_EASE = 0.3;
const pinZoom = { off: false, pin: null, checked: 0, last: 0, cover: { left: 0, top: 0, bottom: 0 } };

// How much of the map's edges the page covers (the side panel, the bar of layers and the pins' chip at the top, the
// compact window's list at the bottom), in CSS pixels, so a pin is kept where it can be seen.
function mapCover() {
  const box = canvas.getBoundingClientRect(), out = { left: 0, top: 0, bottom: 0 };
  const over = (id) => { const e = $(id); return e && !e.hidden && e.offsetParent !== null ? e.getBoundingClientRect() : null; };
  const panel = !$('panel').classList.contains('hidden') && over('panel');
  if (panel && panel.right > box.left) out.left = panel.right - box.left;
  for (const id of ['layers', 'focuschip']) {
    const r = over(id);
    if (r && r.bottom > box.top) out.top = Math.max(out.top, r.bottom - box.top);
  }
  const bar = over('compactbar');
  if (bar && bar.top < box.bottom) out.bottom = box.bottom - bar.top;
  return out;
}
function zoomToPin(now) {
  const dt = Math.min(0.1, Math.max(0, now - pinZoom.last));
  pinZoom.last = now;
  if (pinZoom.off || typeof focusActive !== 'function' || !focusActive()) { pinZoom.pin = null; return; }
  const s = state.shown;
  // The nearest pinned icon, looked for again five times a second (the icons shown, so the legend's and Hide
  // completed's choices count: a Korok pinned "not collected" drops out once found and the next one is taken).
  if (now - pinZoom.checked > 0.2) {
    pinZoom.checked = now;
    pinZoom.cover = mapCover();
    pinZoom.pin = null;
    let best = Infinity;
    for (const [m, done] of visibleMarkers()) {
      if (!isFocused(m, done) || otherLayer(m)) continue;        // (a pin on another layer is not zoomed to here)
      const d = Math.hypot(m.pos[0] - s.x, m.pos[2] - s.z);
      if (d < best) { best = d; pinZoom.pin = m; }
    }
  }
  const m = pinZoom.pin;
  if (!m) return;
  // Link stays in the middle: the icon (and its ring) must fit between him and the edge on its side, less what the
  // page covers there.
  // (dx, dz: the icon from Link as on screen)
  const [ix, iy] = toScreen(m.pos[0], m.pos[2]), [lx, ly] = toScreen(s.x, s.z);
  const pad = iconSize(m.type) + 24, c = pinZoom.cover, dx = (ix - lx) / state.scale, dz = (iy - ly) / state.scale;
  const room = (half, cover) => Math.max(40, half - cover - pad);
  const fit = Math.min(room(mapView.w / 2, dx < 0 ? c.left : 0) / Math.max(1, Math.abs(dx)),
                       room(mapView.h / 2, dz < 0 ? c.top : c.bottom) / Math.max(1, Math.abs(dz)));
  const target = Math.min(NEAREST_SCALE, Math.max(MIN_SCALE, fit));
  const step = Math.log(target / state.scale) * (1 - Math.exp(-dt / PIN_ZOOM_EASE));
  state.scale = Math.abs(Math.log(target / state.scale)) < 0.002 ? target : state.scale * Math.exp(step);
}

function setFollow(on) {
  state.follow = on;
  followPause = null;
  pinZoom.off = false;
  if (!on) { finishMapChange(true); followEase = null; }
  if (on && state.live) goToLink();
  followUI();
}

// A pin made from the quick search or the Compendium (asked 2026-11-10): with Follow Link on and Link in the game, the
// map goes back to following him (ending a pause from moving the map) and its auto-zoom (zoomToPin) takes in the
// nearest pin, the new one when it is nearest, instead of the map jumping to it. Only for a pin on Link's layer: one
// on another layer cannot be shown while following him, so the map still goes to that one. Returns whether it did.
// With the pin's place (at: [x, z]) out of view, the map first shows it as the loading screen changes maps (asked
// 2026-11-10), holds it to the end of that animation, and then eases back onto Link while the auto-zoom takes both in.
function followToPin(layer, at) {
  if (!state.follow || !state.live || layer !== layerOf(state.live)) return false;
  followPause = null;
  pinZoom.off = false;
  pinZoom.checked = 0;          // the nearest pin looked for again at the next frame
  followUI();
  if (at) {
    const [x, y] = toScreen(at[0], at[1]);
    if (state.layer !== layer || x < 0 || y < 0 || x > mapView.w || y > mapView.h) {
      startMapChange({ skip: MAP_CHANGE.hold, to: () => ({ cx: at[0], cz: at[1], scale: state.scale, layer }),
        onEnd: (cut) => {
          if (cut || !state.live) return;
          followEase = { dx: at[0] - state.live[0], dz: at[1] - state.live[2], t: performance.now() / 1000 };
        } });
    }
  }
  draw();
  return true;
}

// The chip in the layer bar is Follow Link's one switch: off, following, or paused (it follows again by itself).
function followUI() {
  const chip = $('followchip');
  $('layers').classList.toggle('following', following());
  chip.classList.toggle('on', following());
  chip.classList.toggle('paused', !!followPause);
  chip.textContent = !state.follow ? 'Follow Link' : followPause ? 'Paused' : 'Following Link';
  chip.title = !state.follow ? 'Keep the map, and its layer, on Link'
    : followPause ? 'Paused while you look around: it follows Link again when he moves. Click to follow now.'
    : 'The map and its layer follow Link. Move the map or pick a layer to look around; it follows him again when he moves. Click to stop.';
}
$('followchip').onclick = () => {
  pinZoom.off = false;
  if (followPause) { resumeFollow(true); goToLink(); return; }
  setFollow(!state.follow);
  // (the user's own choice is kept; until there is one, Follow Link is on)
  try { localStorage.setItem('totknotes.follow', state.follow ? '1' : '0'); } catch (e) { /* not kept */ }
};
followUI();
$('toggle').onclick = () => $('panel').classList.toggle('hidden');

function centerOnLink() {
  if (typeof dungeonGoTo === 'function') dungeonGoTo(state.live);
  const where = layerOf(state.live);
  if (where !== state.layer) setLayer(where);
  state.cx = state.live[0];
  state.cz = state.live[2];
  draw();
}
