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
// left: the dungeon the player left by hand while Link stayed inside (not entered again until he leaves it); back: the
// world map's view to return to; res: the last live reading (for dungeonArrive).
const dungeonView = { left: null, back: null, res: null };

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

// The dungeon a point lies in seen from above (any height): for what has no true height.
function dungeonAtXZ(p) {
  for (const d of DUNGEONS.values()) {
    if (d.areas.some((s) => inShape(s, [p[0], s.c[1], p[2]]))) return d.key;
  }
  return null;
}

// The dungeon and floor a marker is on: the importer's (markers.json 'dungeon', 'floor'). The markers the page adds
// from the save and the game (stamps, pins, quests, medallions, the horse, R.I.P., the last location) have no true
// height (a stamp's is 0, a pin's the ground's or Link's), so each is on the dungeon its place lies in from above, on
// every floor (floor null).
const ADDED_KINDS = new Set(['stamp', 'pin', 'quest', 'questall', 'medallion', 'horse', 'rip', 'lastloc']);
function markerDungeon(m) {
  if (m.dungeon) return { key: m.dungeon, floor: m.floor };
  if (!ADDED_KINDS.has(m.type)) return null;
  const key = dungeonAtXZ(m.pos);
  return key ? { key, floor: null } : null;
}
// Whether the dungeon view shows a marker: one on the floor on view (or on every floor).
function dungeonShows(m) {
  const w = markerDungeon(m);
  return !!w && w.key === state.dungeon.key && (w.floor === null || w.floor === state.dungeon.floor);
}

// Before the view goes to a place (Find, the book, the Compendium, Hero's Path): on a dungeon's map, the floor it is
// on if it is in this dungeon, else back to the world map.
function dungeonGoTo(pos, m = null) {
  if (!state.dungeon) return;
  const w = m && m.dungeon ? { key: m.dungeon, floor: m.floor } : dungeonAt(pos);
  if (w && w.key === state.dungeon.key) showFloor(w.floor);
  else leaveDungeon();
}

// Where Link is: the game's own list of the places he is in (places.py; the sample's place.keys) where it names the
// dungeon, and its floor where it holds one ('LargeDungeonThunder_2F', a floor area's place); else his position in
// the dungeon's areas and floor areas (the same shapes the game's list is made from). Seen in the game (2026-11-24,
// Link in the Water Temple's 1F): the list held 'LargeDungeonWater', the dungeon's own place, which is also the
// Location of that temple's 1F floor areas; so a floor area named after the dungeon counts only when no floor's own
// place is in the list. A dungeon the list names is taken only where his position lies in its areas seen from above:
// the list and the position come from two reads, and a list a moment older than a fast travel would otherwise keep
// him in the dungeon he left.
function linkDungeon(res) {
  if (!res.pos) return null;
  const keys = (res.place && res.place.keys) || [];
  const geo = dungeonAt(res.pos);
  for (const k of keys) {
    const d = DUNGEONS.get(k);
    if (!d || !d.areas.some((s) => inShape(s, [res.pos[0], s.c[1], res.pos[2]]))) continue;
    const fa = d.floorAreas.find((s) => s.loc !== k && keys.includes(s.loc)) || d.floorAreas.find((s) => keys.includes(s.loc));
    const own = fa && fa.loc !== k;
    return { key: k, floor: own ? fa.n : geo && geo.key === k ? geo.floor : fa ? fa.n : d.default };
  }
  return geo;
}

// ---- entering and leaving
function enterDungeon(key, floor) {
  const d = DUNGEONS.get(key);
  if (!d) return;
  if (!state.dungeon) dungeonView.back = { cx: state.cx, cz: state.cz, scale: state.scale, layer: state.layer };
  state.dungeon = { key, floor: d.floors.some((f) => f.n === floor) ? floor : d.default };
  state.turn = d.turn;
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
  const tip = $('tip');
  if (tip) tip.hidden = true;            // (the tooltip of the icon clicked)
  draw();
}
function leaveDungeon() {
  if (!state.dungeon) return;
  if (state.linkDungeon && state.linkDungeon.key === state.dungeon.key) dungeonView.left = state.dungeon.key;
  state.dungeon = null;
  state.turn = null;
  if (typeof releaseDungeonImgs === 'function') releaseDungeonImgs(0);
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

// Called with each live reading (main.js applyLive). While the map follows Link it shows where he is, as the game's
// does: his dungeon's map, on his floor when he changes floor (a floor picked by hand stays till then), and the world
// map when he is in none, unless the player left his dungeon's map by hand (World map), till he leaves it. While
// Follow Link is off or paused (the player looking about, a dungeon opened from its icon), the map stays as it is.
// Through a fast travel the map and Link's arrow stay where he left (travel.js) until the loading screen's map change
// goes over to where he arrived, at its black (frame 70: stepMapChange calls dungeonArrive), or until the travel ends
// where the map does not change: so his place is taken only then (arrive: dungeonArrive's call). Taken at once, a travel
// from the Castle into the Water Temple showed the temple's map round the Castle's spot, no picture and no Link, and
// played the map change over it (reported 2026-11-24).
function travelHolds() {
  return typeof travel !== 'undefined' && !!travel && !travel.arrived;
}
function noteDungeon(res, arrive = false) {
  dungeonView.res = res;
  if (!arrive && travelHolds()) return;
  const was = state.linkDungeon;
  const now = linkDungeon(res);
  state.linkDungeon = now;
  if (!now || dungeonView.left !== now.key) dungeonView.left = null;
  const changed = (was && was.key) !== (now && now.key) || (was && was.floor) !== (now && now.floor);
  if (following()) {
    const want = now && dungeonView.left !== now.key ? now : null;
    if (want && (!state.dungeon || state.dungeon.key !== want.key)) {
      enterDungeon(want.key, want.floor);
      return;
    }
    if (want && changed && state.dungeon.floor !== want.floor) {
      showFloor(want.floor);
      return;
    }
    if (!want && state.dungeon) {
      leaveDungeon();
      return;
    }
  }
  if (changed) floorTabs();
}
// Where the fast travel's hold ends (travel.js stepMapChange, travelStep): Link's place from the last reading.
function dungeonArrive() {
  if (typeof travel !== 'undefined' && travel) travel.arrived = true;
  if (dungeonView.res) noteDungeon(dungeonView.res, true);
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
// Each picture is 3000 x 3000 (36 MB once decoded, as much again on the graphics card), so only what is drawn is
// loaded, and at most DUNGEON_KEEP of them are kept (the outline and the last floors looked at); leaving the map lets
// them all go.
const DUNGEON_KEEP = 3;
const dungeonImgs = new Map();         // texture -> {img, ok, used}
let dungeonFrame = 0;
function dungeonImg(name) {
  let e = dungeonImgs.get(name);
  if (!e) {
    e = { img: new Image(), ok: false, used: 0 };
    e.img.onload = () => { e.ok = true; draw(); };
    e.img.src = `/assets/dungeons/${encodeURIComponent(name)}.png`;
    dungeonImgs.set(name, e);
  }
  e.used = dungeonFrame;
  return e;
}
function releaseDungeonImgs(keep) {
  const old = [...dungeonImgs.entries()].sort((a, b) => a[1].used - b[1].used);
  for (const [name, e] of old.slice(0, Math.max(0, old.length - keep))) {
    GLR.release(e.img);
    e.img.onload = null;
    e.img.src = '';
    dungeonImgs.delete(name);
  }
}
function dungeonDrawGL() {
  const d = DUNGEONS.get(state.dungeon.key);
  if (!d) return;
  dungeonFrame++;
  const floor = d.floors.find((f) => f.n === state.dungeon.floor);
  const size = d.size / d.k * state.scale;
  const [x, y] = toScreen(d.origin[0], d.origin[2]);
  for (const name of [d.outline, floor && floor.tex]) {
    if (!name) continue;
    const e = dungeonImg(name);
    const tex = e.ok ? tileTexture(e.img, true) : null;
    if (tex) GLR.picture(tex, x - size / 2, y - size / 2, size, size);
  }
  if (dungeonImgs.size > DUNGEON_KEEP) releaseDungeonImgs(DUNGEON_KEEP);
}

// The dungeons, if /api/markers answered before this file was loaded (main.js keeps them in state.dungeonList).
setDungeons(state.dungeonList);
