// Map coordinates: world units to screen pixels and back.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- coordinates

// The canvas's size in CSS pixels, kept here: reading clientWidth makes the browser check its layout, which made
// toScreen, called for every icon, labels and rails each frame, take 15 times as long. Read again each frame
// (render) and whenever the canvas changes size.
const mapView = { w: canvas.clientWidth, h: canvas.clientHeight };
function measureView() { mapView.w = canvas.clientWidth; mapView.h = canvas.clientHeight; }
if (typeof ResizeObserver !== 'undefined') new ResizeObserver(measureView).observe(canvas);
// On a dungeon's map the view is turned as the dungeon's own scene lies (state.turn = [cos, sin] of the copy's turn,
// dungeon.js): what is on screen is the scene's (x, z), [[cos, -sin], [sin, cos]] times the world's (dungeonmaps.py
// to_texture).
function toScreen(x, z) {
  let dx = x - state.cx, dz = z - state.cz;
  const t = state.turn;
  if (t) { const lx = t[0] * dx - t[1] * dz; dz = t[1] * dx + t[0] * dz; dx = lx; }
  return [dx * state.scale + mapView.w / 2, dz * state.scale + mapView.h / 2];
}
function toWorld(sx, sy) {
  const [dx, dz] = screenDelta(sx - mapView.w / 2, sy - mapView.h / 2);
  return [dx + state.cx, dz + state.cz];
}
// A move on screen, in CSS pixels, as a move in the world.
function screenDelta(dx, dy) {
  let wx = dx / state.scale, wz = dy / state.scale;
  const t = state.turn;
  if (t) { const x = t[0] * wx + t[1] * wz; wz = -t[1] * wx + t[0] * wz; wx = x; }
  return [wx, wz];
}
// How much the view is turned: an angle measured in the world (0 north, clockwise) plus this is the one on screen.
function viewAngle() {
  return state.turn ? Math.atan2(state.turn[1], state.turn[0]) : 0;
}

// The game's icon layers, bottom to top: the order of the icon groups in the map's own layout (blyt/PaMapIcon_00.bflyt,
// N_*Root_00 panes: a pane later in the file is drawn over the earlier ones), each named by the part its icons are made
// of. Read from the game's file 2026-11-13: the shrines (Dungeon) lie over the stamps, caves, shops and Koroks and
// under the labs, the start points, the towers (the Cannon root holds PaMapIconTower), the medallions, the temples, the
// horse, the pins, the challenges and Link; a tower is over the labs and start points and under the rest. The pins' pane
// (Pa_Pin_00) comes before the dungeon check points, in the same root.
const ICON_LAYERS = ['PaMapIconDead_00', 'PaMapIconDragonTears_00', 'PaMapIconCave_00', 'PaMapIconBuilding_00',
  'PaMapIconFairyFountain_00', 'PaMapIconImportantShop_00', 'PaMapIconShop_00', 'PaMapIconKorok_00', 'PaMapIconZonauRelief_00',
  'PaMapIconRecycleBox_00', 'PaMapIconTargetArmor_00', 'PaMapIconTargetTreasure_00', 'PaMapIconStamp_00', 'PaMapIconDungeon_00',
  'PaMapIconLabo_00', 'PaMapIconStartPoint_00', 'PaMapIconTower_00', 'PaMapIconWarpMarker_00', 'PaMapIconDungeonLarge_00',
  'PaMapIconHorse_00', 'PaMapIconGerudoNest_00', 'PaMapIconGerudoChara_00', 'PaMapIconSage_00', 'pin',
  'PaMapIconDungeonCheckPoint_00', 'PaMapIconChallenge_00', 'PaMapIconFrontierPoint_00', 'PaMapIconMiniGameGoalPoint_00',
  'PaMapIconPlayer_00'];
// The layer a marker is drawn in: below every game icon for the app's own collectibles (the game has none), above them
// for anything else the app adds that is not an icon of the game's.
function layerRank(m, st) {
  if (m.type === 'chest' || m.type === 'bubbul') return -1;
  const t = TYPES[m.type];
  let part = null;
  if (m.type === 'location') { const pi = placeIcon(m); part = pi && pi.part; }
  else if (t.pin) part = 'pin';
  else if (t.part) part = partOf(m.type, st);
  const r = part ? ICON_LAYERS.indexOf(part) : -1;
  return r < 0 ? ICON_LAYERS.length : r;
}

// Markers in the order they are drawn: by the game's icon layers (ICON_LAYERS), and within a layer stamps under
// everything, as the game draws them (one on a shrine is hidden by it), then completed ones, then the rest; each group
// in the markers' own order.
function drawingOrder(list) {
  const groups = [[], [], [], []];
  for (const e of list) groups[(e[0].type === 'stamp' ? 2 : 0) + (e[1] ? 1 : 0)].push(e);
  const ranked = groups[3].concat(groups[2], groups[1], groups[0]).map((e) => [layerRank(e[0], e[2]), e]);
  ranked.sort((a, b) => a[0] - b[0]);       // (stable)
  return ranked.map((r) => r[1]);
}
// By height alone. Measured on the game's own markers (markers.json, 2026-11-23): the surface's lie between -122 and
// 933, the Depths' between -1,110 and -161, so -150 parts them exactly; the sky's start at 480, and 62 of its 431 lie
// below 950, which height alone takes for the surface (where it matters, the ground's heights decide: server
// mapmarks.ground_layer, and Hero's Path's own layer). Link's position as a live reading brings the layer the game has
// him on (pos.layer, set by main.js placeLive from the reading's layer: livedata.link_layer), which decides: on a low sky
// island the game's map is on the sky while his height is the surface's (2026-11-24, 907 up).
function layerOf(pos) {
  if (pos.layer) return pos.layer;
  if (pos[1] < -150) return 'depths';
  return pos[1] >= 950 ? 'sky' : 'surface';
}

// As the game shows them, four digits each: east and north (the world's z points south) truncated, height above
// the sea as (int)(height + 0.5), which rounds above the sea and rounds towards zero below it. Checked against the
// game at y 126.78 -> 0021, 125.49 -> 0019 and, in the Depths, -374.14 -> -0479.
function gameNum(v, round = false) {
  const n = round ? Math.trunc(v + 0.5) : Math.trunc(v);
  return (n < 0 ? '-' : '') + String(Math.abs(n)).padStart(4, '0');
}
function gameCoords(pos) {
  return `${gameNum(pos[0])}, ${gameNum(-pos[2])}, ${gameNum(pos[1] - SEA_LEVEL, true)}`;
}
