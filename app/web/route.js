// The on-foot farming route (focus.js draws it): the fastest walk through the pinned icons for a player who has no
// way to cross a mountain but their legs and their stamina. It searches the ground the game's own map has (the height
// maps, `UI/Map/HeightMap`: a height every 10 units per layer, served by /api/heights as 100 x 100 floats a tile,
// NaN where there is no ground), at 20 units a cell, with a Dijkstra over (cell, stamina) states, in time (seconds):
//   * gentle ground is run at runSpeed, a little slower uphill (uphillSlow);
//   * a face steeper than walkSlope is climbed (up) at climbSpeed, draining stamina per metre climbed; a face taller
//     than the stamina lasts is not climbable, as a wall cannot be rested on, only ground that is level enough can;
//   * a drop steeper than that is a fall: a drop of 20 m or less (the game's own FallDamageStartHeight) is free fall,
//     a taller one is flown down with the paraglider, which drains stamina by the second;
//   * stamina comes back as the walk goes on and while standing on level ground;
//   * water (a big stretch of ground at exactly one height: the maps hold the water's surface, which is how lakes
//     show; rivers, which slope, do not) is swum slowly (1.56 m/s), which drains stamina by the second (30 a second:
//     a wheel in 33 s); swim strokes with the dash button and armor that speeds swimming are faster and not used.
// The speeds, the stamina costs and the free fall are MEASURED on the running game (2026-11-14, docs/RESEARCH.md 'The on-foot
// route's numbers': the player's position and the game's own live stamina at 54 readings a second while Link ran,
// dashed, climbed, swam, glided and fell); the fall damage's height is the game's own file (Life/DamageParameters in
// Player.pack). Stamina is counted in the game's own units, 1,000 to a wheel (PlayerStatus.MaxStamina is 3,000 for
// three wheels). Not measured: walkSlope (the steepest slope that is run and not climbed: the game's files hold no
// such number, it depends on the ground's material, and slopes of 45 degrees and more were run) is the route's own
// choice of where a face stops being ground, dash is not used (8.1 m/s, 300 a second), and the order below.
// The sky layer has no walking route; Ascend, Recall, devices, the horse and updrafts are not used. The order is the
// nearest-next start improved by 2-opt on the walking times between the stops (each leg timed from full stamina, as
// walking refills it); only FOOT.maxStops stops are walked to by search, the rest are joined straight (focus.js).
'use strict';

const WHEEL = 1000;     // the game's stamina units in one wheel

const FOOT = {
  cell: 20,              // search cell, units (map units are metres)
  runSpeed: 5.54,        // m/s on level ground (median of 11 half-second windows, 5.45 to 5.66 for 80% of them)
  // Running up a slope takes 1 + slope * uphillSlow times as long over the 3D distance: 0.32, a weighted least squares
  // fit to the 3D speed against the rise over run of the path run (5.47, 5.08, 4.69, 4.18, 3.94, 3.20 and 3.73 m/s at
  // slopes 0.2, 0.4, 0.6, 0.8, 1.0, 1.4 and 1.6, from 52, 23, 13, 7, 2, 1 and 2 half-second windows; 5.54 on the level).
  uphillSlow: 0.32,
  walkSlope: 0.84,       // rise over run (about 40 degrees) above which a face is climbed, not walked (the route's choice)
  climbSpeed: 0.60,      // m/s straight up a wall (median of 161 windows, 0.55 to 0.67 for 80%; no gear or food)
  climbDrain: 39.6,      // stamina per metre climbed (1,971 spent over 49.8 m): a wheel lasts 25.3 m of wall
  unitsPerWheel: 8,      // the search counts stamina in eighths of a wheel (125 game units each)
  swimSpeed: 1.56,       // m/s swum at full stick in still water, no dash, no gear (median 1.561 of 29 one-second windows,
                         // 1.52 to 1.76, over 28 s; the Zora helm and the swim button made it faster and are not used here)
  swimDrain: 30.0,       // stamina per second swum (median -29.98, -30.6 to -26.7 over those windows; the same with the helm on)
  regenPerSecond: 900,   // stamina per second regained while walking or standing (median 899.7 standing; a wheel in 1.1 s)
  glideDescent: 3.30,    // m/s down with the paraglider open (median of 22 windows, -3.30)
  glideForward: 10.7,    // m/s along while gliding (median 10.73 and 10.65)
  glideDrain: 28.0,      // stamina per second gliding (median -28.00)
  fallAccel: 29.0,       // m/s^2 in free fall (five falls, 28.8 to 29.7; terminal speed about 62 m/s)
  safeDrop: 20,          // m a fall may be without damage: the game's own FallDamageStartHeight (Player.pack)
  waterMin: 60,          // cells of level ground at one height that make water (about 24,000 square units)
  maxStops: 15,          // stops walked to by search
  maxPops: 3e6,          // search limit for one leg
  maxStates: 5e6,        // the box searched (cells x levels); a wider route is not searched
  margin: 600,           // units searched around the stops
};

const footTiles = new Map();            // 'layer|col|row' -> Float32Array(100 * 100) | null, or a promise while loading
async function footTile(layer, col, row) {
  const key = `${layer}|${col}|${row}`;
  if (!footTiles.has(key)) {
    footTiles.set(key, fetch(`/api/heights?layer=${layer}&col=${col}&row=${row}`)
      .then((r) => (r.ok ? r.arrayBuffer() : null))
      .then((b) => (b ? new Float32Array(b) : null), () => null)
      .then((a) => { footTiles.set(key, a); return a; }));
  }
  return footTiles.get(key);
}

// The ground over a box (x0..x1, z0..z1 in units) at FOOT.cell: {x0, z0, W, H, h: Float32Array (NaN: none), flat: Uint8Array}.
async function footGrid(layer, x0, z0, x1, z1) {
  const c = FOOT.cell;
  x0 = Math.max(-6000, Math.floor(x0 / c) * c); z0 = Math.max(-5000, Math.floor(z0 / c) * c);
  x1 = Math.min(6000 - c, Math.ceil(x1 / c) * c); z1 = Math.min(5000 - c, Math.ceil(z1 / c) * c);
  const W = Math.round((x1 - x0) / c) + 1, H = Math.round((z1 - z0) / c) + 1;
  if (W * H * (FOOT.levels + 1) > FOOT.maxStates) return null;
  const need = [];
  for (let col = Math.floor((x0 + 6000) / 1000); col <= Math.floor((x1 + 6000) / 1000); col++)
    for (let row = Math.floor((z0 + 5000) / 1000); row <= Math.floor((z1 + 5000) / 1000); row++) need.push([col, row]);
  const tiles = new Map();
  await Promise.all(need.map(async ([col, row]) => tiles.set(col * 100 + row, await footTile(layer, col, row))));
  const h = new Float32Array(W * H).fill(NaN), step = c / 10;
  for (let j = 0; j < H; j++) {
    const z = z0 + j * c, row = Math.floor((z + 5000) / 1000), zi = Math.min(99, Math.floor((z + 5000 - row * 1000) / 10));
    for (let i = 0; i < W; i++) {
      const x = x0 + i * c, col = Math.floor((x + 6000) / 1000), t = tiles.get(col * 100 + row);
      if (t) h[j * W + i] = t[zi * 100 + Math.min(99, Math.floor((x + 6000 - col * 1000) / 10))];
    }
  }
  // Level enough to stand and rest on: no neighbour a steep face away.
  const flat = new Uint8Array(W * H);
  for (let j = 0; j < H; j++) for (let i = 0; i < W; i++) {
    const v = h[j * W + i];
    if (v !== v) continue;
    let ok = 1;
    for (let dj = -1; dj <= 1 && ok; dj++) for (let di = -1; di <= 1; di++) {
      const ii = i + di, jj = j + dj;
      if ((!di && !dj) || ii < 0 || jj < 0 || ii >= W || jj >= H) continue;
      const u = h[jj * W + ii];
      if (u === u && Math.abs(u - v) / (c * Math.hypot(di, dj)) > FOOT.walkSlope) { ok = 0; break; }
    }
    flat[j * W + i] = ok;
  }
  // Water: connected cells (4 ways) whose neighbours are all at exactly their height, in a body of waterMin or more.
  const water = new Uint8Array(W * H), lvl = new Uint8Array(W * H), queue = new Int32Array(W * H);
  for (let j = 1; j < H - 1; j++) for (let i = 1; i < W - 1; i++) {
    const k = j * W + i, v = h[k];
    if (v === v && Math.abs(h[k - 1] - v) < 0.01 && Math.abs(h[k + 1] - v) < 0.01 && Math.abs(h[k - W] - v) < 0.01 && Math.abs(h[k + W] - v) < 0.01) lvl[k] = 1;
  }
  const seen = new Uint8Array(W * H);
  for (let k0 = 0; k0 < W * H; k0++) {
    if (!lvl[k0] || seen[k0]) continue;
    let qh = 0, qt = 0;
    queue[qt++] = k0; seen[k0] = 1;
    while (qh < qt) {
      const k = queue[qh++], i = k % W;
      for (const nk of [i > 0 ? k - 1 : -1, i < W - 1 ? k + 1 : -1, k - W, k + W]) {
        if (nk < 0 || nk >= W * H || !lvl[nk] || seen[nk] || Math.abs(h[nk] - h[k]) >= 0.01) continue;
        seen[nk] = 1; queue[qt++] = nk;
      }
    }
    if (qt >= FOOT.waterMin) for (let q = 0; q < qt; q++) water[queue[q]] = 1;
  }
  return { x0, z0, W, H, h, flat, water, step };
}

// The nearest cell with ground to (x, z), or -1.
function footCell(g, x, z) {
  const c = FOOT.cell, ci = Math.round((x - g.x0) / c), cj = Math.round((z - g.z0) / c);
  for (let r = 0; r <= 12; r++)
    for (let dj = -r; dj <= r; dj++) for (let di = -r; di <= r; di++) {
      if (Math.max(Math.abs(di), Math.abs(dj)) !== r) continue;
      const i = ci + di, j = cj + dj;
      if (i >= 0 && j >= 0 && i < g.W && j < g.H && g.h[j * g.W + i] === g.h[j * g.W + i]) return j * g.W + i;
    }
  return -1;
}

// A binary min-heap of (time, state).
class FootHeap {
  constructor() { this.k = new Float64Array(1 << 16); this.v = new Int32Array(1 << 16); this.n = 0; }
  push(key, val) {
    if (this.n === this.k.length) {
      const k = new Float64Array(this.n * 2), v = new Int32Array(this.n * 2);
      k.set(this.k); v.set(this.v); this.k = k; this.v = v;
    }
    let i = this.n++;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (this.k[p] <= key) break;
      this.k[i] = this.k[p]; this.v[i] = this.v[p]; i = p;
    }
    this.k[i] = key; this.v[i] = val;
  }
  pop() {
    const top = this.v[0], key = this.k[this.n - 1], val = this.v[this.n - 1];
    this.n--;
    let i = 0;
    for (;;) {
      let c = 2 * i + 1;
      if (c >= this.n) break;
      if (c + 1 < this.n && this.k[c + 1] < this.k[c]) c++;
      if (this.k[c] >= key) break;
      this.k[i] = this.k[c]; this.v[i] = this.v[c]; i = c;
    }
    this.k[i] = key; this.v[i] = val;
    return top;
  }
}

const FOOT_DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]];

// The cheapest walk from cell `src` to any cell in `goals` (a Map cell -> [stop index...]: stops that share a cell all
// count), starting with `full` stamina units. Returns {goal (stop index), seconds, cells: [cell...]} or null. With
// `all`, a Map stop index -> seconds of every stop reached: where some cannot be reached (no way, or the search's
// bound), those it did reach (before, one unreachable stop threw every time away: audit 2026-11-17 R-2). Yields to
// the page now and then (async).
async function footSearch(g, src, goals, full, token, all = false) {
  const { W, H, h, flat } = g, S = full + 1, N = W * H * S;
  if (!g.dist || g.dist.length !== N) { g.dist = new Float32Array(N); g.parent = new Int32Array(N); g.stamp = new Int32Array(N); g.run = 0; }
  const run = ++g.run, dist = g.dist, parent = g.parent, stamp = g.stamp, heap = new FootHeap(), c = FOOT.cell;
  const s0 = src * S + full;
  dist[s0] = 0; parent[s0] = -1; stamp[s0] = run; heap.push(0, s0);
  const U = WHEEL / FOOT.unitsPerWheel;                      // game stamina units in one of the search's units
  const climbU = FOOT.climbDrain / U, regenU = FOOT.regenPerSecond / U;
  let pops = 0;
  const times = all ? new Map() : null;
  const wanted = all ? [...goals.values()].reduce((k, list) => k + list.length, 0) : 0;
  while (heap.n) {
    const st = heap.pop();
    const cell = (st / S) | 0, s = st - cell * S;
    // The popped key is the state's best time, kept in dist (the heap may hold older, larger entries).
    const t = dist[st];
    if (stamp[st] === -run) continue;                // settled already
    stamp[st] = -run;
    if (all && goals.has(cell)) {
      for (const i of goals.get(cell)) if (!times.has(i)) times.set(i, t);
      if (times.size === wanted) return times;
    } else if (goals.has(cell)) {
      const cells = [];
      for (let x = st; x !== -1; x = parent[x]) { const cc = (x / S) | 0; if (!cells.length || cells[cells.length - 1] !== cc) cells.push(cc); }
      return { goal: goals.get(cell)[0], seconds: t, cells: cells.reverse() };
    }
    if (++pops > FOOT.maxPops) return all ? times : null;
    if (pops % 60000 === 0) { await new Promise((r) => setTimeout(r)); if (token.cancel) return all ? times : null; }
    const ci = cell % W, cj = (cell / W) | 0, hh = h[cell];
    const relax = (ns, nt) => {
      if (stamp[ns] === run && dist[ns] <= nt) return;
      if (stamp[ns] === -run) return;
      dist[ns] = nt; parent[ns] = st; stamp[ns] = run; heap.push(nt, ns);
    };
    // Rest where the ground is level enough to stand (not in water, where swimming drains stamina): a unit of stamina
    // back for the time it takes.
    if (flat[cell] && !g.water[cell] && s < full) relax(st + 1, t + 1 / regenU);
    for (let k = 0; k < 8; k++) {
      const ni = ci + FOOT_DIRS[k][0], nj = cj + FOOT_DIRS[k][1];
      if (ni < 0 || nj < 0 || ni >= W || nj >= H) continue;
      const nc = nj * W + ni, nh = h[nc];
      if (nh !== nh) continue;
      const d = k < 4 ? c : c * Math.SQRT2, dh = nh - hh, slope = dh / d;
      let time, ns = s;
      if (g.water[nc] || g.water[cell]) {                    // swum: it drains stamina by the second
        time = Math.hypot(d, g.water[nc] && g.water[cell] ? 0 : dh) / FOOT.swimSpeed;
        const cost = Math.round(time * FOOT.swimDrain / U);
        if (cost > s) continue;                              // (a swimmer with none left sinks)
        ns = s - cost;
      } else if (slope > FOOT.walkSlope) {                         // a wall up
        const need = Math.ceil(dh * climbU);
        if (need > s) continue;
        // (the half of the cell's run time added for getting onto and off the wall is the route's own choice, not a
        // measurement: the climb itself is measured, FOOT.climbSpeed)
        ns = s - need; time = dh / FOOT.climbSpeed + d / FOOT.runSpeed * 0.5;
      } else if (slope < -FOOT.walkSlope) {                 // a drop
        const drop = -dh;
        if (drop > FOOT.safeDrop) {                         // flown down with the paraglider, opened at the top
          const secs = drop / FOOT.glideDescent, cost = Math.round(secs * FOOT.glideDrain / U);
          if (cost > s) continue;
          ns = s - cost;
          time = Math.max(secs, d / FOOT.glideForward);
        } else {                                            // free fall, over the ledge at running pace
          time = Math.max(Math.sqrt(2 * drop / FOOT.fallAccel), d / FOOT.runSpeed);
        }
      } else {                                              // walked
        time = Math.hypot(d, dh) / FOOT.runSpeed * (1 + Math.max(0, slope) * FOOT.uphillSlow);
        ns = Math.min(full, s + Math.floor(time * regenU));
      }
      relax(nc * S + ns, t + time);
    }
  }
  return all ? times : null;
}

// The whole route: stops [{pos: [x, y, z], ...}] (at most FOOT.maxStops) from start [x, z]. Resolves to {order: [stop
// index], legs: [{pts: [[x, z]...], seconds, gap}], seconds (walked legs only), gaps (legs with no walking way)} or
// null (nothing to search: the layer has no walking, or the box is too wide). Cancelled through token.cancel.
async function footRoute(layer, stops, start, wheels, token) {
  if (layer === 'sky' || !stops.length) return null;
  FOOT.levels = Math.max(1, Math.round(wheels * FOOT.unitsPerWheel));
  const xs = [start[0], ...stops.map((m) => m.pos[0])], zs = [start[1], ...stops.map((m) => m.pos[2])];
  const g = await footGrid(layer, Math.min(...xs) - FOOT.margin, Math.min(...zs) - FOOT.margin,
                           Math.max(...xs) + FOOT.margin, Math.max(...zs) + FOOT.margin);
  if (!g || token.cancel) return null;
  const n = stops.length, toWorld = (cell) => [g.x0 + (cell % g.W) * FOOT.cell, g.z0 + ((cell / g.W) | 0) * FOOT.cell];
  const cellOf = stops.map((m) => footCell(g, m.pos[0], m.pos[2]));
  const startCell = footCell(g, start[0], start[1]);
  if (startCell < 0) return null;
  // Walking times from the start (row n) and from each stop to every other stop, each from full stamina; BIG where
  // there is no way.
  const BIG = 1e6, T = Array.from({ length: n + 1 }, () => new Array(n).fill(BIG));
  const goalsOf = (skip) => {
    const m = new Map();
    stops.forEach((_, i) => { if (i !== skip && cellOf[i] >= 0) m.set(cellOf[i], [...(m.get(cellOf[i]) || []), i]); });
    return m;
  };
  for (let a = 0; a <= n; a++) {
    const from = a === n ? startCell : cellOf[a];
    if (from < 0) continue;
    const goals = goalsOf(a === n ? -1 : a);
    if (!goals.size) continue;
    const times = await footSearch(g, from, goals, FOOT.levels, token, true);
    if (token.cancel) return null;
    if (times) for (const [b, t] of times) T[a][b] = t;
  }
  const cost = (order) => { let c = 0, prev = n; for (const b of order) { c += T[prev][b]; prev = b; } return c; };
  // Nearest next, then 2-opt on the open path (the times differ by direction, so a path is costed whole).
  let order = [];
  {
    const left = new Set(stops.map((_, i) => i));
    let prev = n;
    while (left.size) {
      let bi = -1, bt = Infinity;
      for (const b of left) if (T[prev][b] < bt) { bt = T[prev][b]; bi = b; }
      if (bi < 0) bi = [...left][0];
      order.push(bi); left.delete(bi); prev = bi;
    }
  }
  let best = cost(order), improved = true, rounds = 0;
  while (improved && rounds++ < 30) {
    improved = false;
    for (let i = 0; i < n - 1; i++) for (let j = i + 1; j < n; j++) {
      const cand = order.slice(0, i).concat(order.slice(i, j + 1).reverse(), order.slice(j + 1)), c = cost(cand);
      if (c < best - 1e-6) { order = cand; best = c; improved = true; }
    }
  }
  // The legs in that order, with their lines.
  const legs = [];
  let total = 0, gaps = 0, cur = startCell, curPos = start;
  for (const next of order) {
    let pts, seconds, gap = false;
    const before = legs.length ? order[legs.length - 1] : n;
    const res = T[before][next] < BIG && cur >= 0 && cellOf[next] >= 0
      ? await footSearch(g, cur, new Map([[cellOf[next], [next]]]), FOOT.levels, token) : null;
    if (token.cancel) return null;
    if (res) {
      seconds = res.seconds;
      pts = footSimplify([curPos, ...res.cells.map(toWorld), [stops[next].pos[0], stops[next].pos[2]]]);
      total += seconds;
    } else {                                              // not reachable on foot: a straight leg, not counted
      pts = [curPos, [stops[next].pos[0], stops[next].pos[2]]];
      seconds = 0; gap = true; gaps++;
    }
    legs.push({ pts, seconds, gap });
    curPos = [stops[next].pos[0], stops[next].pos[2]];
    if (cellOf[next] >= 0) cur = cellOf[next];
  }
  return { order, legs, seconds: total, gaps };
}

// Ramer-Douglas-Peucker on [x, z] points, 12 units, to keep the drawing cheap.
function footSimplify(pts, eps = 12) {
  if (pts.length < 3) return pts;
  const keep = new Uint8Array(pts.length);
  keep[0] = keep[pts.length - 1] = 1;
  const stack = [[0, pts.length - 1]];
  while (stack.length) {
    const [a, b] = stack.pop();
    let bi = -1, bd = eps;
    const [ax, az] = pts[a], dx = pts[b][0] - ax, dz = pts[b][1] - az, len = Math.hypot(dx, dz) || 1;
    for (let i = a + 1; i < b; i++) {
      const d = Math.abs((pts[i][0] - ax) * dz - (pts[i][1] - az) * dx) / len;
      if (d > bd) { bd = d; bi = i; }
    }
    if (bi >= 0) { keep[bi] = 1; stack.push([a, bi], [bi, b]); }
  }
  return pts.filter((_, i) => keep[i]);
}
