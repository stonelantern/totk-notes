// The game's own maps of the temples and Hyrule Castle (app/dungeonmaps.py, docs/RESEARCH.md 'Dungeon maps'): the map
// a dungeon shows while Link is inside it, a floor at a time, with the chests and other markers inside on their floors.
// The map stays north up, as the game's: the game drew each picture round the dungeon's scene, which the world's copy
// turns (Fire and Wind 45 degrees, Lightning 90, Water 160, the Castle none), and its map draws the picture turned
// into the world's frame (the frame dump of 2026-11-24, docs/RESEARCH.md: the picture's pane at a turn of 160 degrees
// in the Water Temple, the background's pane, which is the world's, not turned).
'use strict';

const DUNGEONS = new Map();          // place (LargeDungeonFire) -> its map (dungeonmaps.build), from /api/markers
// left: the dungeon the player left by hand while Link stayed inside (not entered again until he leaves it); back: the
// world map's view to return to; res: the last live reading (for dungeonArrive); opened: when its map opened (the
// background's loop).
const dungeonView = { left: null, back: null, res: null, opened: 0 };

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
// Whether the dungeon view shows a marker. The game's dungeon map is drawn over the world's icons: two frame dumps of
// 2026-11-24 (Hyrule Castle's B3, the Water Temple's 1F) and the player's look showed the world's icons round the
// dungeon (Sepapa Shrine east of the Castle, Igoshon Shrine under the Water Temple) and the world's icons inside it on
// every floor (Serutabomac Shrine, in the Castle's B1 floor area, on its B3), the dungeon's own icon (its place, 'Water
// Temple Entrance') on its entrance floor only (importer.add_dungeons gives it that floor), and no place names. So:
// - a marker the importer put in this dungeon: on its floor, but for FLOORLESS kinds (the world's icons), on every one;
//   in another dungeon: not here (it is on that one's map);
// - the markers the page adds, inside this dungeon seen from above: on every floor (their height is not true);
// - anything else on the dungeon's layer (a world icon in no dungeon): only inside this one seen from above, on every
//   floor, but for the APP_KINDS. The game's map also shows the world's icons round the dungeon; the player wants
//   only what is inside (2026-11-30: the shrines and places round the Castle were noise on its map).
// What the game's map has no icon for (chests, Koroks, voice memories: the app's own kinds) keeps its floor, and outside the
// dungeon is not on its map at all (the player, 2026-11-24: the chests and Koroks round the Castle were not wanted there).
const FLOORLESS = new Set(['shrine']);
const APP_KINDS = new Set(['chest', 'korok', 'korok_carry', 'bubbul', 'addison', 'entrypin', 'voice']);
// Not on a dungeon's map at all: the chasms (the player, 2026-11-24: Hyrule Castle's, which the game's map there does
// not show).
const NOT_ON_DUNGEON_MAPS = new Set(['chasm']);
function dungeonShows(m) {
  const key = state.dungeon.key, d = DUNGEONS.get(key);
  if (NOT_ON_DUNGEON_MAPS.has(m.type)) return false;
  if (m.dungeon) return m.dungeon === key && (FLOORLESS.has(m.type) || m.floor === state.dungeon.floor);
  const w = markerDungeon(m);
  if (w) return w.key === key;
  // (inside this dungeon seen from above: its own areas only, as dungeonAtXZ tests them, so that each frame does not
  // go through every dungeon's)
  return !!d && m.layer === d.layer && !APP_KINDS.has(m.type) && d.areas.some((s) => inShape(s, [m.pos[0], s.c[1], m.pos[2]]));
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
  dungeonView.opened = performance.now() / 1000;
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

// ---- drawing, as the game's dungeon map layout (PaLargeDungeonMap_00) and its frame dump (2026-11-24, the Water
// Temple's map open, docs/RESEARCH.md 'Dungeon maps') have it, in its order: the world's map, the background over it,
// the outline (every floor's ground, dark) and the floor on view.
//   - The background, P_BG_00: the world's own pane (36000 x 30000 layout units, 3 a world unit, its middle the world's
//     origin, moved and zoomed with the map and never turned), alpha 245, material white (0, 2, 13) as it is (not an
//     sRGB colour: the dump's constant buffer holds 0, 0.00784, 0.05098, and its pixels reach 36 of 1023 of blue where
//     sRGB-decoded it would be 3), black (0, 0, 0, 0), one combiner stage Modulate / Modulate of the fibre pattern
//     (CmnTexWallBoxPartsFiberB_00^r, plain data) and the cloud (Cloud512_01^o, sRGB), each projected from the pane at
//     its own size through its SRT: the fibre at scale 2 (128 world units a repeat), the cloud at 0.5 (1024 / 3), its V
//     moved by the Loop animation's curve, 0 to 1 every 300 frames from frame 27. Fitted on the dump's pixels: the fibre
//     at correlation 0.81 anchored so and 0.005 anchored to the screen; the cloud best at 1024 / 3 (0.628, against
//     0.622 at 384 and less at 512), its light at 0.98 of the formula's. So the world's map shows through at 10 / 255
//     where the fibre is dark, as in the game. (A draw the dump shows between the tiles and the background, a 12 x 12
//     texture over the whole pane, is not drawn here: what it is was not found.)
//   - The pictures, P_Field_00: 3000 layout units square, the texture's middle at the scene's origin, size / k units
//     of the world across, turned by the copy's turn (the dump's pane: 0.54 x a turn of 160 degrees in the Water
//     Temple, its middle where dungeonmaps.to_texture puts the origin, to 0.01 layout units). The game drew the 2100
//     pixel `_L` pictures at the zoom it opened at; which zoom takes the 3000 ones was not found, and the app draws
//     those.
// Each picture is 3000 x 3000 (36 MB once decoded, as much again on the graphics card), so only what is drawn is
// loaded, and at most DUNGEON_KEEP of them are kept (the outline and the last floors looked at); leaving the map lets
// them all go.
const DUNGEON_KEEP = 3;
const DUNGEON_BG = { white: [0, 2 / 255, 13 / 255, 1], alpha: 245 / 255, fibre: 128, cloud: 1024 / 3, loop: 300, from: 27 };
const dungeonBgTex = {};
// (a texture the game's files do not give, as another build's bank might not: the material's colour flat, a white
// texture in its place, so that the world's map still lies dim under it as in the game, not at full light)
for (const [k, name, srgb] of [['fibre', 'CmnTexWallBoxPartsFiberB_00~r', false], ['cloud', 'Cloud512_01~o', true]]) {
  const img = new Image();
  img.onload = () => { dungeonBgTex[k] = { img, srgb }; draw(); };
  img.onerror = () => {
    console.warn(`dungeon map background: ${name} not found, drawn flat`);
    const c = document.createElement('canvas');
    c.width = c.height = 1;
    const g = c.getContext('2d');
    g.fillStyle = '#fff';
    g.fillRect(0, 0, 1, 1);
    dungeonBgTex[k] = { img: c, srgb: false };
    draw();
  };
  img.src = `/api/effecttex?name=${encodeURIComponent(name)}`;
}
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
// The background's texture coordinates at a world point: [fibre u, v, cloud u, v] (the cloud's V moved by t, the loop).
function dungeonBgUv(wx, wz, t) {
  const B = DUNGEON_BG;
  return [wx / B.fibre + 0.5, wz / B.fibre + 0.5, wx / B.cloud + 0.5, wz / B.cloud + 0.5 + t];
}
// The picture's turn on screen, about its middle: the inverse of to_texture's (x, z) -> [[c, -s], [s, c]] (x, z).
function dungeonPictureAngle(d) {
  return -Math.atan2(d.turn[1], d.turn[0]);
}
function dungeonDrawGL(w, h, now) {
  const d = DUNGEONS.get(state.dungeon.key);
  if (!d) return;
  dungeonFrame++;
  const B = DUNGEON_BG, fb = dungeonBgTex.fibre, cl = dungeonBgTex.cloud;
  if (fb && cl) {
    // (its loop's frame: the cloud moves a whole repeat in 10 s, so a frame is drawn at the UI's rate meanwhile)
    const f = ((now - dungeonView.opened) * UI_FPS + B.from) % B.loop, t = f / B.loop;
    const corners = [0, 0, w, 0, 0, h, w, h], uv0 = [], uv1 = [];
    for (let i = 0; i < 8; i += 2) {
      const [wx, wz] = toWorld(corners[i], corners[i + 1]);
      const u = dungeonBgUv(wx, wz, t);
      uv0.push(u[0], u[1]);
      uv1.push(u[2], u[3]);
    }
    GLR.material([GLR.pictureTexture(fb.img, 0, fb.srgb), GLR.pictureTexture(cl.img, 0, cl.srgb)], [1, 1], corners,
                 [uv0, uv1], B.white, [0, 0, 0, 0], B.alpha, 6, 'normal');
    frameAnimated = true;
  }
  const floor = d.floors.find((f) => f.n === state.dungeon.floor);
  const size = d.size / d.k * state.scale;
  const [x, y] = toScreen(d.origin[0], d.origin[2]);
  const angle = dungeonPictureAngle(d);
  for (const name of [d.outline, floor && floor.tex]) {
    if (!name) continue;
    const e = dungeonImg(name);
    const tex = e.ok ? tileTexture(e.img, true, GLR.pictureTexture) : null;
    if (tex) GLR.picture(tex, x - size / 2, y - size / 2, size, size, { angle, cx: x, cy: y });
  }
  if (dungeonImgs.size > DUNGEON_KEEP) releaseDungeonImgs(DUNGEON_KEEP);
}

// The dungeons, were they in before this file loaded (state.dungeonList). Since 2026-12-22 they are not: main() takes
// /api/markers' reply only once every script has loaded (main.js pageReady) and then calls setDungeons itself; kept for
// a page whose order changes.
setDungeons(state.dungeonList);
