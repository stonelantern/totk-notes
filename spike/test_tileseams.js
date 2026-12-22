// Checks how the map is cut into the cells gl.js draws as one picture (mapgl.js drawTilesGL; the drawing itself:
// test_tilesgpu.js): each lies exactly on its part of the world and shares its edges with its neighbours to the last bit;
// every cell that reaches into the view is drawn, by the half texel it goes past its border too; the map's ends, and only
// they, are marked as having no neighbour; a cell not loaded shows its own part of the coarser picture; and what is about
// to come into view is asked for before it does. Expected values come from the world's grid (12 x 10 sections of 1000 units
// from -6000, -5000, four pieces a side at the closest level) and the game's five resolutions.
//
//   node spike/test_tileseams.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const state = { cx: 0, cz: 0, scale: 1, layer: 'surface', showUndiscovered: false };
const W = 1400, H = 900, DPR = 1.5, RES = [3.0, 0.84, 0.3, 0.135, 0.027];
const toScreen = (x, z) => [(x - state.cx) * state.scale + W / 2, (z - state.cz) * state.scale + H / 2];
const toWorld = (sx, sy) => [(sx - W / 2) / state.scale + state.cx, (sy - H / 2) / state.scale + state.cz];
const levelFor = (s) => { let best = 0; RES.forEach((r, i) => { if (r >= s * DPR) best = i; }); return best; };
let cells = [], order = '', asked = new Set(), missing = () => false;
const REACH = 0.004;                                       // of a cell's side: any figure does, the cells' own is gl.js's
const get = (what) => { asked.add(what.join('|')); return { ok: !missing(what), img: { what } }; };
const G = {
  state, toScreen, toWorld, levelFor, X0: -6000, Z0: -5000, SECTION: 1000, COLS: 12, ROWS: 10, PIECES: 4, LEVELS: RES,
  devicePixelRatio: DPR, tileFrame: 0, fpsPref: '30', fxGroups: {}, fxWarm() {}, evictTiles() {}, draw() {}, drawDepthsCover() {},
  tile: (layer, level, c, r) => get(['tile', level, c, r]), piece: (layer, c, r, i, j) => get(['piece', c, r, i, j]),
  performance: { now: () => 0 }, MAP_BG: [0, 0, 0],
  GLR: {
    hasTexture: () => true, mapTexture: (img) => img, mapReading: () => ({ reach: REACH }),
    mapBegin: () => { order += '('; }, mapEnd: (bg) => { order += bg === G.MAP_BG ? ')' : '?'; },
    mapCell: (e, x0, y0, x1, y1, read, rim, part) => { order += '.'; cells.push({ what: e.what, x0, y0, x1, y1, read, rim, part }); },
  },
};
const M = loadParts(['mapgl.js'], ['TILE_UPLOAD_MS', 'tileUploads', 'tileTexture', 'MAP_AHEAD', 'drawTilesGL'], G);

const bad = { place: [], shared: [], twice: [], left: [], rim: [], part: [], order: [], ahead: [], far: [] };
let drawn = 0, stood = 0;
const views = [];
for (const v of [[1150, -340, 0.151], [1010, -480, 0.45], [1012, -500, 1.0], [1005, -495, 3.0], [-1234.567, 2345.678, 0.7731], [0, 0, 0.045],
                 [-5990, -4995, 2], [5990, 4995, 2], [-5990, 4995, 0.4], [1000 - W / 2, -500 - H / 2, 1.0], [1000 + W / 2, -500 + H / 2, 1.0]]) {
  // (the last two: the view's edge falls just short of a border, or just past it, at some of these steps)
  for (let k = 0; k < 6; k++) for (const holes of [false, true]) views.push([v[0] + (k - 2.5) * 0.37, v[1] + (k - 2.5) * 0.23, v[2], holes]);
}
for (const [cx, cz, s, holes] of views) {
  Object.assign(state, { cx, cz, scale: s });
  const level = levelFor(s), side = level === 0 ? 250 : 1000, nx = 12000 / side, nz = 10000 / side, at = (list, x) => list.length < 3 && list.push(x);
  missing = !holes ? () => false : (w) => (level === 0 ? w[0] === 'piece' && (w[1] + w[2] + w[3] + w[4]) % 2 : w[0] === 'tile' && w[1] === level && (w[2] + w[3]) % 2) === 1;
  cells = []; order = ''; asked = new Set();
  M.drawTilesGL(W, H);
  drawn += cells.length;
  const [wx0, wz0] = toWorld(0, 0), [wx1, wz1] = toWorld(W, H), seen = new Map();
  for (const q of cells) {
    // which cell of the grid it is, from where it was put, and what it should show
    const a = Math.round(((q.x0 - W / 2) / s + cx + 6000) / side), b = Math.round(((q.y0 - H / 2) / s + cz + 5000) / side), key = `${a}|${b}`;
    const [x0, y0] = toScreen(-6000 + a * side, -5000 + b * side), [x1, y1] = toScreen(-6000 + (a + 1) * side, -5000 + (b + 1) * side);
    if (Math.max(Math.abs(q.x0 - x0), Math.abs(q.y0 - y0), Math.abs(q.x1 - x1), Math.abs(q.y1 - y1)) > 1e-6) at(bad.place, { view: [cx, cz, s], q });
    if (seen.has(key)) at(bad.twice, key);
    seen.set(key, q);
    if (q.rim.join() !== [a === 0, b === 0, a === nx - 1, b === nz - 1].map(Number).join()) at(bad.rim, { a, b, rim: q.rim });
    const c = Math.floor(a * side / 1000), r = Math.floor(b * side / 1000), i = a - c * 1000 / side, j = b - r * 1000 / side;
    const mine = level === 0 ? ['piece', c, r, i, j] : ['tile', level, c, r];
    if (missing(mine)) {
      stood++;
      const want = level === 0 ? [i / 4, j / 4, 1 / 4] : [0, 0, 1];
      if (q.what.join() !== ['tile', Math.max(level + 1, 1), c, r].join() || !q.part || q.part.join() !== want.join()) at(bad.part, { mine, what: q.what, part: q.part, want });
    } else if (q.what.join() !== mine.join() || q.part) at(bad.part, { mine, what: q.what, part: q.part });
  }
  for (const [key, q] of seen) {
    const [a, b] = key.split('|').map(Number), right = seen.get(`${a + 1}|${b}`), below = seen.get(`${a}|${b + 1}`);
    if ((right && right.x0 !== q.x1) || (below && below.y0 !== q.y1)) at(bad.shared, key);
  }
  for (let a = 0; a < nx; a++) for (let b = 0; b < nz; b++) {
    const x = -6000 + a * side, z = -5000 + b * side, g = REACH * side, name = level === 0 ? `piece|${a >> 2}|${b >> 2}|${a & 3}|${b & 3}` : `tile|${level}|${a}|${b}`;
    const gap = Math.max(x - wx1, wx0 - (x + side), z - wz1, wz0 - (z + side));        // how far it is from the view
    if (gap < g - 1e-6 && !seen.has(`${a}|${b}`)) at(bad.left, { view: [cx, cz, s], a, b });
    // (40 units: 1.3 seconds at 30 units a second, where a piece took up to 0.16 seconds to come in)
    if (gap < 39.9 && !asked.has(name)) at(bad.ahead, { view: [cx, cz, s], name, gap });
    if (gap > side && asked.has(name)) at(bad.far, { name, gap });
  }
  if (!/^\(\.+\)$/.test(order)) at(bad.order, order.slice(0, 60));
}
check('cells are drawn, and coarser pictures where theirs is missing', drawn > 1000 && stood > 300, { drawn, stood });
check('each cell lies exactly on its part of the world', !bad.place.length, bad.place);
check('neighbours share their edges to the last bit', !bad.shared.length, bad.shared);
check('no cell is drawn twice', !bad.twice.length, bad.twice);
check('every cell that reaches into the view is drawn, past its border too', !bad.left.length, bad.left);
check('the map\'s ends, and only they, have no neighbour', !bad.rim.length, bad.rim);
check('each shows its own picture, or its own part of the coarser one', !bad.part.length, bad.part);
check('all of them are summed in one go, on the map\'s own ground', !bad.order.length, bad.order);
check('what is within 40 units of the view is asked for already', !bad.ahead.length, bad.ahead);
check('nothing more than a cell away is', !bad.far.length, bad.far);
done();
