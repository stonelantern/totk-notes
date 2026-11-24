// Checks the on-foot route (app/web/route.js) on made-up ground: the heights the page fetches (/api/heights, 100 x 100
// floats a tile) are made from a height function, and the expected times come from route.js's own rules and measured
// numbers (FOOT), worked out by hand here: flat ground is run at runSpeed, a slope is slower uphill, a wall drains
// stamina by the metre and one taller than the stamina lasts is not climbed, a drop of up to safeDrop is free, water
// is swum, and a stop that cannot be reached leaves the others' times (audit 2026-11-17 R-2).
//
//   node spike/test_route.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadScript } = require('./jskit');

let ground = () => 100;           // the height at (x, z); NaN where there is none
const fetches = [];
const R = loadScript('route.js', {
  fetch: async (url) => {
    fetches.push(url);
    const q = new URLSearchParams(url.split('?')[1]), col = +q.get('col'), row = +q.get('row');
    const a = new Float32Array(100 * 100);
    for (let zi = 0; zi < 100; zi++) for (let xi = 0; xi < 100; xi++) a[zi * 100 + xi] = ground(col * 1000 - 6000 + xi * 10, row * 1000 - 5000 + zi * 10);
    return { ok: true, arrayBuffer: async () => a.buffer };
  },
});
const F = R.FOOT, near = (a, b, eps = 1e-3) => Math.abs(a - b) < eps;
// Ground that is level along x but tilts 1 mm a metre along z: ground at exactly one height over 60 cells is what the
// route takes for water (the height maps hold a lake's surface), so the made-up land must not be. Walks along x are
// then exactly on the level.
const land = (x, z) => 100 + 0.001 * z;
const token = { cancel: false };

async function gridOf(fn, x0, z0, x1, z1, wheels = 1) {
  ground = fn;
  R.footTiles.clear();
  F.levels = Math.round(wheels * F.unitsPerWheel);
  return R.footGrid('surface', x0, z0, x1, z1);
}

async function walk(g, from, to, wheels = 1) {
  const a = R.footCell(g, from[0], from[1]), b = R.footCell(g, to[0], to[1]);
  return R.footSearch(g, a, new Map([[b, [0]]]), Math.round(wheels * F.unitsPerWheel), token);
}

async function main() {
  // The heap the search runs on gives its keys back smallest first.
  const heap = new R.FootHeap(), keys = [5, 1, 9, 3, 3, 7, 0, 2];
  keys.forEach((k, i) => heap.push(k, i));
  const out = [];
  while (heap.n) out.push(keys[heap.pop()]);
  check('the heap: smallest first', out.join() === [...keys].sort((a, b) => a - b).join(), out);

  // Flat ground: the distance at runSpeed.
  let g = await gridOf(land, -300, -300, 300, 300);
  check('the ground comes from the game\'s height tiles', g && fetches.some((u) => u.startsWith('/api/heights?layer=surface')), fetches[0]);
  let r = await walk(g, [-100, 0], [100, 0]);
  check('flat ground: 200 m at runSpeed', r && near(r.seconds, 200 / F.runSpeed), r && r.seconds);
  check('... in a straight line of cells', r && r.cells.length === 11, r && r.cells.length);
  r = await walk(g, [0, 0], [100, 100]);
  check('a diagonal: its length at runSpeed', r && near(r.seconds, Math.hypot(100, 100) / F.runSpeed, 0.01), r && r.seconds);

  // A slope of 0.2: uphill takes (1 + 0.2 uphillSlow) times as long over the 3D distance; downhill is not slowed.
  g = await gridOf((x) => 100 + 0.2 * x, -300, -300, 300, 300);
  const step = Math.hypot(20, 4) / F.runSpeed;
  r = await walk(g, [-100, 0], [100, 0]);
  check('uphill at slope 0.2', r && near(r.seconds, 10 * step * (1 + 0.2 * F.uphillSlow)), r && r.seconds);
  r = await walk(g, [100, 0], [-100, 0]);
  check('downhill at slope 0.2: not slowed', r && near(r.seconds, 10 * step), r && r.seconds);

  // A ridge 30 m high across the whole box: climbing it takes 30 x climbDrain = 1,188 of stamina, more than a wheel
  // (1,000) holds; the 30 m drop on its far side is more than safeDrop, so it is glided.
  const ridge = (x, z) => land(x, z) + (x >= 0 && x < 40 ? 30 : 0);
  g = await gridOf(ridge, -200, -200, 200, 200);
  check('a wall taller than one wheel lasts: not climbed with one', (await walk(g, [-100, 0], [100, 0], 1)) === null);
  r = await walk(g, [-100, 0], [100, 0], 2);
  check('... but with two', r !== null && r.seconds > 30 / F.climbSpeed, r && r.seconds);
  // The same ridge with a gap in it: walked around with one wheel.
  g = await gridOf((x, z) => (z >= 120 && z < 180 ? land(x, z) : ridge(x, z)), -200, -200, 200, 200);
  r = await walk(g, [-100, 0], [100, 0], 1);
  const through = r && r.cells.filter((c) => { const x = g.x0 + (c % g.W) * F.cell; return x >= 0 && x < 40; })
    .map((c) => g.z0 + ((c / g.W) | 0) * F.cell);
  check('a wall with a gap: walked around through the gap', r && through.length && through.every((z) => z >= 120 && z < 180), through);

  // Drops: up to safeDrop (20 m) is a free fall and needs no stamina; a taller one is glided, which does. On one row
  // of cells made by hand, so that every step down is exactly the drop and straight: a diagonal step is 28 m long, so
  // the route takes a face of up to 23.8 m as a slope it walks there (walkSlope over the step's length; noted
  // 2026-11-23, not changed by the tests).
  for (const [drop, wheels, ok, what] of [[20, 0, true, 'a 20 m drop with no stamina: a free fall'],
                                          [20.5, 0, false, 'a 20.5 m drop with no stamina: not taken (it must be glided)'],
                                          [20.5, 1, true, 'a 20.5 m drop with stamina: glided']]) {
    const W = 21, H = 1, h = new Float32Array(W * H);
    for (let k = 0; k < W * H; k++) h[k] = 100 + (k % W < 10 ? drop : 0);
    const cliff = { x0: 0, z0: 0, W, H, h, flat: new Uint8Array(W * H).fill(1), water: new Uint8Array(W * H) };
    r = await R.footSearch(cliff, 2, new Map([[18, [0]]]), Math.round(wheels * F.unitsPerWheel), token);
    check(what, (r !== null) === ok, r && r.seconds);
  }

  // Water: a lake (one height, 20 x 20 cells) on ground that slopes a little; its cells whose four neighbours are
  // all at its height are water, swum at swimSpeed, which drains stamina.
  g = await gridOf((x, z) => (x >= 0 && x < 400 && z >= 0 && z < 400 ? 50 : 52 + 0.01 * x + 0.02 * z), -200, -200, 600, 600);
  const water = g.water.reduce((n, w) => n + w, 0);
  check('water: the lake\'s inner cells', water === 18 * 18, water);
  check('sloping ground is no water', !g.water[R.footCell(g, -100, -100)]);
  r = await walk(g, [100, 100], [120, 100]);
  check('a cell swum at swimSpeed', r && near(r.seconds, 20 / F.swimSpeed), r && r.seconds);
  check('a swimmer with no stamina left goes nowhere', (await walk(g, [100, 100], [120, 100], 0)) === null);

  // Every stop's time from one place (all): one that cannot be reached leaves the others' (audit R-2: one unreachable
  // stop threw every time away).
  g = await gridOf((x, z) => (x >= 200 && x < 300 ? NaN : land(x, z)), -300, -300, 500, 300);
  const from = R.footCell(g, -100, 0), goals = new Map([[R.footCell(g, 0, 0), [0]], [R.footCell(g, 100, 0), [1]], [R.footCell(g, 400, 0), [2]]]);
  const times = await R.footSearch(g, from, goals, 8, token, true);
  check('all: the stops reached, without the one past a gap in the ground', times && times.size === 2 && near(times.get(0), 100 / F.runSpeed)
        && near(times.get(1), 200 / F.runSpeed) && !times.has(2), times && [...times]);

  // The whole route: stops along a line, out of order, from its start: walked in order; the one past the gap is a
  // straight leg that is not counted.
  ground = (x, z) => (x >= 400 && x < 500 ? NaN : land(x, z));
  R.footTiles.clear();
  const stops = [300, 100, 200].map((x) => ({ pos: [x, 100, 0] }));
  let route = await R.footRoute('surface', stops, [0, 0], 1, token);
  check('the route: nearest first, then on', route && route.order.join() === '1,2,0', route && route.order);
  check('... its time the whole walk at runSpeed', route && near(route.seconds, 300 / F.runSpeed) && route.gaps === 0, route && route.seconds);
  check('... each leg drawn as a straight line on flat ground', route && route.legs.every((l) => l.pts.length === 2), route && route.legs.map((l) => l.pts.length));
  route = await R.footRoute('surface', [...stops, { pos: [600, 100, 0] }], [0, 0], 1, token);
  check('a stop that cannot be walked to: a straight leg, not counted', route && route.gaps === 1 && route.legs[3].gap
        && near(route.seconds, 300 / F.runSpeed), route && { gaps: route.gaps, s: route.seconds });
  check('the sky has no walking route', (await R.footRoute('sky', stops, [0, 0], 1, token)) === null);
  check('a cancelled route stops', (await R.footRoute('surface', stops, [0, 0], 1, { cancel: true })) === null);

  // The drawing's simplification: a point off a straight line by less than 12 units goes, a corner stays.
  const pts = R.footSimplify([[0, 0], [10, 0.1], [20, 0], [20, 30], [20, 60]]);
  check('simplify: the near-straight points go, the corner stays', JSON.stringify(pts) === '[[0,0],[20,0],[20,60]]', pts);
}

main().then(done, (e) => { console.log('FAIL  ' + (e && e.stack || e)); process.exit(1); });
