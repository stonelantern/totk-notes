// The game's own maps of the temples and Hyrule Castle (app/dungeonmaps.py, docs/RESEARCH.md 'Dungeon maps'): the map
// a dungeon shows while Link is inside it, a floor at a time, with the chests and other markers inside on their floors.
// The view is the dungeon's own: the game drew each map round the dungeon's scene, which the world's copy turns
// (Fire and Wind 45 degrees, Lightning 90, Water 160, the Castle none), so the map is turned the same way here
// (view.js toScreen, state.turn) and every marker, Link and the mouse follow it.
'use strict';

const DUNGEONS = new Map();          // place (LargeDungeonFire) -> its map (dungeonmaps.build), from /api/markers
// The dungeon map layout's background (PaLargeDungeonMap_00, P_BG_00: material colour (0, 2, 13), alpha 245 over the
// map), in linear light for the GL renderer.
const DUNGEON_BG = [0, 2, 13].map((v) => LINEAR[v]);
// entered: whether the view came in because Link went in (it goes back out when he leaves); left: the dungeon the
// player left by hand while Link stayed inside (not entered again until he leaves it); back: the world map's view to
// return to.
const dungeonView = { entered: false, left: null, back: null, linkKey: null };

function setDungeons(list) {
  DUNGEONS.clear();
  for (const d of list || []) DUNGEONS.set(d.key, d);
}

// ---- where a point is: dungeonmaps.py inside / distance / locate, for Link and for what the player adds (stamps)
function shapeLocal(s, p) {
  const d = [p[0] - s.c[0], p[1] - s.c[1], p[2] - s.c[2]], m = s.m;
  return [m[0] * d[0] + m[1] * d[1] + m[2] * d[2], m[3] * d[0] + m[4] * d[1] + m[5] * d[2], m[6] * d[0] + m[7] * d[1] + m[8] * d[2]];
}
function inShape(s, p) {
  const [lx, ly, lz] = shapeLocal(s, p);
  if (Math.abs(ly) > s.h[1]) return false;
  return s.cyl ? Math.hypot(lx, lz) <= s.h[0] : Math.abs(lx) <= s.h[0] && Math.abs(lz) <= s.h[2];
}
function shapeDistance(s, p) {
  const [lx, ly, lz] = shapeLocal(s, p);
  const oy = Math.max(0, Math.abs(ly) - s.h[1]);
  if (s.cyl) return Math.hypot(Math.max(0, Math.hypot(lx, lz) - s.h[0]), oy);
  return Math.hypot(Math.max(0, Math.abs(lx) - s.h[0]), oy, Math.max(0, Math.abs(lz) - s.h[2]));
}
// {key, floor} of a point inside a dungeon's copy, else null: the floor area it is in (of two, the one whose bottom
// is higher), else the nearest.
function dungeonAt(p) {
  for (const d of DUNGEONS.values()) {
    if (!d.areas.some((s) => inShape(s, p))) continue;
    let hit = null, near = null;
    for (const s of d.floorAreas) {
      if (inShape(s, p)) {
        const bottom = s.c[1] - s.h[1];
        if (!hit || bottom > hit[0]) hit = [bottom, s.n];
      } else {
        const dist = shapeDistance(s, p);
        if (!near || dist < near[0]) near = [dist, s.n];
      }
    }
    return { key: d.key, floor: (hit || near || [0, d.default])[1] };
  }
  return null;
}

// The dungeon and floor a marker is on: the importer's (markers.json 'dungeon', 'floor'), or for what the player adds
// on the map (stamps, pins), worked out from its place (kept: they do not move).
const addedWhere = new WeakMap();
function markerDungeon(m) {
  if (m.dungeon) return { key: m.dungeon, floor: m.floor };
  const t = TYPES[m.type];
  if (m.type !== 'stamp' && !(t && t.pin)) return null;
  if (!addedWhere.has(m)) addedWhere.set(m, dungeonAt(m.pos));
  return addedWhere.get(m);
}
// Whether the dungeon view shows a marker: one on the floor on view.
function dungeonShows(m) {
  const w = markerDungeon(m);
  return !!w && w.key === state.dungeon.key && w.floor === state.dungeon.floor;
}

// Where Link is: the game's own list of the places he is in (places.py; the sample's place.keys) where it names the
// dungeon, and its floor where it holds one ('LargeDungeonThunder_2F', a floor area's place); else his position in
// the dungeon's areas and floor areas (the same shapes the game's list is made from; whether the list holds the
// dungeons' places has not been seen in the game yet).
function linkDungeon(res) {
  if (!res.pos) return null;
  const keys = (res.place && res.place.keys) || [];
  const geo = dungeonAt(res.pos);
  for (const k of keys) {
    const d = DUNGEONS.get(k);
    if (!d) continue;
    const fa = d.floorAreas.find((s) => keys.includes(s.loc));
    return { key: k, floor: fa ? fa.n : geo && geo.key === k ? geo.floor : d.default };
  }
  return geo;
}

// ---- entering and leaving
function enterDungeon(key, floor, byLink = false) {
  const d = DUNGEONS.get(key);
  if (!d) return;
  if (!state.dungeon) dungeonView.back = { cx: state.cx, cz: state.cz, scale: state.scale, layer: state.layer };
  state.dungeon = { key, floor: d.floors.some((f) => f.n === floor) ? floor : d.default };
  state.turn = d.turn;
  dungeonView.entered = byLink;
  if (d.layer && d.layer !== state.layer) setLayer(d.layer, true);
  const here = state.linkDungeon && state.linkDungeon.key === key;
  if (!here) {
    // (Link elsewhere: the map shows the dungeon, not him)
    if (typeof pauseFollow === 'function' && following()) pauseFollow();
    state.cx = d.origin[0];
    state.cz = d.origin[2];
  }
  // The whole map in view: its 3000 pixels are size / k units of the world.
  const units = d.size / d.k;
  state.scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, Math.min(mapView.w, mapView.h) / units));
  floorTabs();
  if (typeof preloadDungeon === 'function') preloadDungeon(d);
  draw();
}
function leaveDungeon() {
  if (!state.dungeon) return;
  if (state.linkDungeon && state.linkDungeon.key === state.dungeon.key) dungeonView.left = state.dungeon.key;
  state.dungeon = null;
  state.turn = null;
  const b = dungeonView.back;
  dungeonView.back = null;
  if (b) {
    if (b.layer !== state.layer) setLayer(b.layer, true);
    if (!following()) { state.cx = b.cx; state.cz = b.cz; }
    state.scale = b.scale;
  }
  floorTabs();
  draw();
}
function showFloor(n) {
  if (!state.dungeon || state.dungeon.floor === n) return;
  state.dungeon.floor = n;
  floorTabs();
  draw();
}

// Called with each live reading (main.js applyLive): the map turns to a dungeon's when Link goes in (as the game's
// does), follows him from floor to floor while it follows him, and turns back when he leaves.
function noteDungeon(res) {
  const was = state.linkDungeon;
  const now = linkDungeon(res);
  state.linkDungeon = now;
  const changed = (was && was.key) !== (now && now.key) || (was && was.floor) !== (now && now.floor);
  if (!now) dungeonView.left = null;
  if (now && (!was || was.key !== now.key) && dungeonView.left !== now.key && following()) {
    enterDungeon(now.key, now.floor, true);
  } else if (!now && was && state.dungeon && dungeonView.entered && state.dungeon.key === was.key) {
    leaveDungeon();
  } else if (now && state.dungeon && state.dungeon.key === now.key && following() && was && was.floor !== now.floor) {
    showFloor(now.floor);
  } else if (changed) {
    floorTabs();
  }
}

// ---- the floor tabs: as the game's map has them (AppMap_00 N_MapFloorTab_00, the top floor first; their names the
// game's own, LayoutMsg/AppMap_00 Floor_B1F "B1"), the one Link is on marked.
function floorTabs() {
  const box = $('floors'), d = state.dungeon && DUNGEONS.get(state.dungeon.key);
  document.body.classList.toggle('indungeon', !!d);
  box.hidden = !d;
  $('dungeonbar').hidden = !d;
  if (!d) return;
  $('dungeonname').textContent = d.name;
  const link = state.linkDungeon && state.linkDungeon.key === d.key ? state.linkDungeon.floor : null;
  const html = d.floors.map((f) => `<button data-floor="${f.n}" class="${f.n === state.dungeon.floor ? 'on' : ''}` +
    `${f.n === link ? ' link' : ''}" title="${escapeHtml(d.name)} · ${escapeHtml(f.label)}">${escapeHtml(f.label)}</button>`).join('');
  if (box.dataset.html !== html) {
    box.dataset.html = html;
    box.innerHTML = html;
    for (const b of box.querySelectorAll('button')) b.onclick = () => showFloor(+b.dataset.floor);
  }
}
$('dungeonback').onclick = () => leaveDungeon();

// ---- drawing: the outline (every floor's ground, dark) and the floor on view over it, each 3000 pixels square, the
// texture's middle at the scene's origin, size / k units of the world across.
const dungeonImgs = new Map();
function dungeonImg(name) {
  let e = dungeonImgs.get(name);
  if (!e) {
    e = { img: new Image(), ok: false };
    e.img.onload = () => { e.ok = true; draw(); };
    e.img.src = `/assets/dungeons/${encodeURIComponent(name)}.png`;
    dungeonImgs.set(name, e);
  }
  return e;
}
function preloadDungeon(d) {
  if (d.outline) dungeonImg(d.outline);
  for (const f of d.floors) dungeonImg(f.tex);
}
function dungeonDrawGL() {
  const d = DUNGEONS.get(state.dungeon.key);
  if (!d) return;
  const floor = d.floors.find((f) => f.n === state.dungeon.floor);
  const size = d.size / d.k * state.scale;
  const [x, y] = toScreen(d.origin[0], d.origin[2]);
  for (const name of [d.outline, floor && floor.tex]) {
    if (!name) continue;
    const e = dungeonImg(name);
    const tex = e.ok ? tileTexture(e.img, true) : null;
    if (tex) GLR.picture(tex, x - size / 2, y - size / 2, size, size);
  }
}
