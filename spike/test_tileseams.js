// Checks that the map's tiles and their zoom-0 pieces meet edge to edge (mapgl.js drawTilesGL, tileEdges, pieceEdge;
// gl.js GLR.rect): each one drawn from its own corner to the next one's, so that two neighbours share their edge to
// the last bit (no pixel left between them, none drawn by both) and each lies exactly where its part of the world is.
// Each used to be drawn a quarter pixel larger on every side with its picture stretched; the later one covered half a
// pixel of the one before, which cut the road west of the Jojon Shrine (it runs along the border x = 1000 between two
// tiles) and made it break up as the map followed Link (2026-12-21). Expected values come from the world's grid (12 x 10
// sections of 1000 units from -6000, -5000; four pieces a side) and the view, not from the page's own constants.
//
//   node spike/test_tileseams.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

// The view, as view.js has it: world to CSS pixels about the canvas's middle.
const state = { cx: 0, cz: 0, scale: 1, layer: 'surface' };
const W = 1400, H = 900;
const toScreen = (x, z) => [(x - state.cx) * state.scale + W / 2, (z - state.cz) * state.scale + H / 2];
const toWorld = (sx, sy) => [(sx - W / 2) / state.scale + state.cx, (sy - H / 2) / state.scale + state.cz];
// Every tile and piece loaded and on the GPU, but those named in `missing` (level|col|row), whose coarser tile shows in
// their place; each quad drawn is kept with what it shows.
let quads = [];
const missing = new Set();
const tex = (what) => ({ what });
const G = {
  state, toScreen, toWorld,
  X0: -6000, Z0: -5000, SECTION: 1000, COLS: 12, ROWS: 10, PIECES: 4, LEVELS: [3.0, 0.84, 0.3, 0.135, 0.027],
  levelFor: (s) => (s * 1.5 > 0.84 ? 0 : s * 1.5 > 0.3 ? 1 : 2),
  tile: (layer, level, c, r) => ({ ok: !missing.has(`${level}|${c}|${r}`), img: { what: ['tile', level, c, r] } }),
  piece: (layer, c, r, i, j) => ({ ok: true, img: { what: ['piece', c, r, i, j] } }),
  tileTexture: (img) => tex(img.what), fxGroups: {}, fxWarm: () => {}, evictTiles: () => {}, draw: () => {},
  drawDepthsCover: () => {}, tileFrame: 0, fpsPref: '30',
  GLR: {
    rect: (e, x0, y0, x1, y1) => quads.push({ what: e.what, x0, y0, x1, y1 }),
    picture: (e, x, y, w, h) => quads.push({ what: e.what, x0: x, y0: y, x1: x + w, y1: y + h }),
  },
};
const M = loadParts(['mapgl.js'], ['TILE_UPLOAD_MS', 'tileUploads', 'tileEdges', 'pieceEdge', 'drawTilesGL'], G);

// The world rectangle each quad should cover.
function worldBox(q) {
  const [kind] = q.what;
  if (kind === 'tile') { const [, , c, r] = q.what; return [-6000 + 1000 * c, -5000 + 1000 * r, -5000 + 1000 * c, -4000 + 1000 * r]; }
  const [, c, r, i, j] = q.what;
  const x = -6000 + 1000 * c + 250 * i, z = -5000 + 1000 * r + 250 * j;
  return [x, z, x + 250, z + 250];
}

// Views: the Jojon Shrine road at the player's far zoom (tiles) and near zooms (pieces), at sub-pixel offsets, and a
// view whose edges land on awkward fractions.
const views = [];
for (const [cx, cz, s] of [[1150, -340, 0.151], [1010, -480, 0.45], [1012, -500, 1.0], [1005, -495, 3.0], [-1234.567, 2345.678, 0.7731]]) {
  for (let k = 0; k < 5; k++) views.push([cx + k * 0.37, cz + k * 0.13, s]);
}
let placed = true, shared = true, overlap = false, gaps = false, drawn = 0, pieces = 0, coarser = 0;
const where = [];
// Each view twice: every tile loaded, then every other tile of the level asked for missing (its coarser one drawn).
for (const [cx, cz, s, holes] of views.flatMap((v) => [[...v, false], [...v, true]])) {
  Object.assign(state, { cx, cz, scale: s });
  missing.clear();
  const first = Math.max(G.levelFor(s), 1);
  if (holes) for (let c = 0; c < 12; c++) for (let r = 0; r < 10; r++) if ((c + r) % 2) missing.add(`${first}|${c}|${r}`);
  quads = [];
  M.drawTilesGL(W, H);
  drawn += quads.length;
  coarser += quads.filter((q) => q.what[0] === 'tile' && q.what[1] > first).length;
  // Each quad exactly where its part of the world is (within a millionth of a pixel: the same sums the page does).
  for (const q of quads) {
    const [x0, z0, x1, z1] = worldBox(q);
    const [ax, ay] = toScreen(x0, z0), [bx, by] = toScreen(x1, z1);
    if (Math.max(Math.abs(q.x0 - ax), Math.abs(q.y0 - ay), Math.abs(q.x1 - bx), Math.abs(q.y1 - by)) > 1e-6) {
      placed = false;
      if (where.length < 3) where.push({ view: [cx, cz, s], q, want: [ax, ay, bx, by] });
    }
  }
  // Neighbours of the same kind and level share their edge to the last bit, and none overlaps another.
  // (a tile shown from a coarser level is one of the grid's tiles all the same)
  const groups = new Map();
  for (const q of quads) {
    const g = q.what[0];
    if (!groups.has(g)) groups.set(g, []);
    groups.get(g).push(q);
    if (q.what[0] === 'piece') pieces++;
  }
  for (const list of groups.values()) {
    for (const a of list) {
      for (const b of list) {
        if (a === b) continue;
        const ix = Math.min(a.x1, b.x1) - Math.max(a.x0, b.x0), iy = Math.min(a.y1, b.y1) - Math.max(a.y0, b.y0);
        if (ix > 0 && iy > 0) overlap = true;
        // b just right of a (same row), or just below it (same column): their edges are one number
        const [ax0, az0] = worldBox(a), [bx0, bz0] = worldBox(b);
        const span = a.what[0] === 'tile' ? 1000 : 250;
        if (bz0 === az0 && bx0 === ax0 + span && b.x0 !== a.x1) { shared = false; if (b.x0 > a.x1) gaps = true; }
        if (bx0 === ax0 && bz0 === az0 + span && b.y0 !== a.y1) { shared = false; if (b.y0 > a.y1) gaps = true; }
      }
    }
  }
}
check('tiles and pieces are drawn, and coarser tiles where the level asked for is missing', drawn > 100 && pieces > 50 && coarser > 20,
      { drawn, pieces, coarser });
check('each tile and piece lies exactly on its part of the world (not enlarged)', placed, where);
check('neighbours share their edge exactly (the next one starts where one ends)', shared);
check('no two tiles or pieces of one level overlap', !overlap);
check('no gap between neighbours', !gaps);
done();
