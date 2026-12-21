// Checks the smaller levels the map makes for an icon texture (gl.js glIconLevels; docs/RESEARCH.md "Icon textures'
// smaller levels"): each texel the area average of the ones it covers with the colour weighted by alpha (a texel counts
// as much as it shows), in linear light for an sRGB texture; a fully transparent texel takes its visible neighbours'
// colour; odd sizes covered by their share of each texel; the chain down to 1 x 1. And, where this PC has the game's
// files built (cache/icons), that the stamps' own texture gives no light rim round the symbol's dark outline at its
// second level: the yellow rim the player saw (2026-12-19) came from the browser averaging the colours alone, which
// brought in the white the texture keeps in its transparent texels from two texels out.
//
//   node spike/test_iconlevels.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { check, done, loadParts } = require('./jskit');

const { glIconLevels } = loadParts(['gl.js'], ['glIconLevels']);

// The sRGB curve, written out here from its definition (not taken from gl.js).
const lin = (b) => { const s = b / 255; return s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; };
const srgbByte = (l) => Math.round(255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055));

// A texture from rows of texels [r, g, b, a].
function tex(rows) {
  const h = rows.length, w = rows[0].length, data = new Uint8Array(w * h * 4);
  rows.forEach((row, y) => row.forEach((px, x) => data.set(px, 4 * (y * w + x))));
  return { w, h, data };
}
const texel = (lv, x, y) => Array.from(lv.data.slice(4 * (y * lv.w + x), 4 * (y * lv.w + x) + 4));
const near = (a, b, tol = 1) => a.length === b.length && a.every((v, i) => Math.abs(v - b[i]) <= tol);

const K = [0, 0, 0, 255], W = [255, 255, 255, 255], CLEAR_W = [255, 255, 255, 0], CLEAR_K = [0, 0, 0, 0];

// 1. An opaque black texel beside transparent white ones (the stamp's outline and its texture's hidden white): the
// half-covered texel below is black at half alpha. Averaging the colours alone would make it grey (yellow through the
// stamp's material).
{
  const t = tex([[K, CLEAR_W], [K, CLEAR_W]]);
  for (const srgb of [true, false]) {
    const lv = glIconLevels(t.w, t.h, t.data, srgb);
    check(`black beside hidden white: black at half alpha (${srgb ? 'sRGB' : 'linear'})`, near(texel(lv[0], 0, 0), [0, 0, 0, 128]), texel(lv[0], 0, 0));
  }
}

// 2. Opaque black and white averaged: in linear light for an sRGB texture (0.5 linear is byte 188), as bytes otherwise.
{
  const t = tex([[K, W], [K, W]]);
  const s = glIconLevels(t.w, t.h, t.data, true)[0], l = glIconLevels(t.w, t.h, t.data, false)[0];
  check('sRGB texture averaged in linear light', near(texel(s, 0, 0), [srgbByte(0.5), srgbByte(0.5), srgbByte(0.5), 255]), texel(s, 0, 0));
  check('linear texture averaged as values', near(texel(l, 0, 0), [128, 128, 128, 255]), texel(l, 0, 0));
}

// 3. A partly transparent texel weighs by its alpha: white at 1 and black at 1/3 (two texels transparent): alpha
// (1 + 1/3) / 4, colour (1 x 1 + 0 x 1/3) / (4/3) = 0.75 of white.
{
  const t = tex([[W, [0, 0, 0, 85]], [CLEAR_W, CLEAR_K]]);
  const a = Math.round(255 * (1 + 85 / 255) / 4);
  const s = glIconLevels(t.w, t.h, t.data, true)[0], l = glIconLevels(t.w, t.h, t.data, false)[0];
  check('colour weighted by alpha (sRGB)', near(texel(s, 0, 0), [srgbByte(0.75), srgbByte(0.75), srgbByte(0.75), a]), texel(s, 0, 0));
  check('colour weighted by alpha (linear)', near(texel(l, 0, 0), [191, 191, 191, a]), texel(l, 0, 0));
}

// 4. One red texel in a 4 x 4 of transparent white: the level below has it at a quarter alpha, and the three fully
// transparent texels beside it take its colour (bilinear sampling within the level then mixes in no white); the last
// level is red at a sixteenth.
{
  const R = [255, 0, 0, 255];
  const rows = [0, 1, 2, 3].map((y) => [0, 1, 2, 3].map((x) => (x === 0 && y === 0 ? R : CLEAR_W)));
  const lv = glIconLevels(4, 4, tex(rows).data, true);
  check('red at a quarter alpha', near(texel(lv[0], 0, 0), [255, 0, 0, 64]), texel(lv[0], 0, 0));
  check('transparent neighbours take the visible colour',
        [[1, 0], [0, 1], [1, 1]].every(([x, y]) => near(texel(lv[0], x, y), [255, 0, 0, 0])),
        [[1, 0], [0, 1], [1, 1]].map(([x, y]) => texel(lv[0], x, y)));
  check('red at a sixteenth on the last level', near(texel(lv[1], 0, 0), [255, 0, 0, 16]), texel(lv[1], 0, 0));
  check('transparent texels far from any colour are black', (() => {
    const t8 = [];
    for (let y = 0; y < 8; y++) t8.push([0, 1, 2, 3, 4, 5, 6, 7].map((x) => (x === 0 && y === 0 ? R : CLEAR_W)));
    const l8 = glIconLevels(8, 8, tex(t8).data, true)[0];      // 4 x 4: the red at (0, 0), its neighbours red
    return near(texel(l8, 3, 3), [0, 0, 0, 0]);
  })(), null);
}

// 5. Odd sizes: 5 x 5 halves to 2 x 2, each texel covering 2.5 of the ones above it in each direction. With only the
// middle column opaque, both halves cover half of it: alpha 0.5 / 2.5 = 0.2 each. 3 x 3 goes to one texel, the mean.
{
  const rows = [0, 1, 2, 3, 4].map(() => [0, 1, 2, 3, 4].map((x) => (x === 2 ? W : CLEAR_W)));
  const lv = glIconLevels(5, 5, tex(rows).data, false);
  check('5 x 5 halves to 2 x 2', lv[0].w === 2 && lv[0].h === 2, [lv[0].w, lv[0].h]);
  check('odd size: each half covers half the middle column', near(texel(lv[0], 0, 0), [255, 255, 255, 51]) &&
        near(texel(lv[0], 1, 1), [255, 255, 255, 51]), [texel(lv[0], 0, 0), texel(lv[0], 1, 1)]);
  const r3 = [0, 1, 2].map((y) => [0, 1, 2].map((x) => (x + y === 0 ? W : CLEAR_W)));
  const l3 = glIconLevels(3, 3, tex(r3).data, false);
  check('3 x 3 to one texel: the mean', l3.length === 1 && near(texel(l3[0], 0, 0), [255, 255, 255, Math.round(255 / 9)]), l3.map((l) => texel(l, 0, 0)));
}

// 5b. An opaque texture stays opaque, white stays white, on every level, at every size up to 130 and some not square:
// the area each texel covers lies within the level above (the review of 2026-12-21 found 29 to 14 reading past it).
{
  const bad = [];
  const sizes = [];
  for (let n = 1; n <= 130; n++) sizes.push([n, n]);
  sizes.push([58, 29], [29, 58], [71, 56], [61, 84], [384, 117], [3, 1], [1, 7]);
  for (const [w, h] of sizes) {
    const lv = glIconLevels(w, h, new Uint8Array(w * h * 4).fill(255), true);
    for (const l of lv) if (!l.data.every((v) => v === 255)) { bad.push(`${w}x${h}->${l.w}x${l.h}`); break; }
  }
  check('opaque white stays opaque white on every level', bad.length === 0, bad.slice(0, 8));
}

// 6. The chain: down to 1 x 1, each level half the one above, rounded down (as WebGL needs for a complete texture).
{
  const lv = glIconLevels(72, 72, new Uint8Array(72 * 72 * 4), true);
  check('72 x 72: six levels to 1 x 1', JSON.stringify(lv.map((l) => l.w)) === '[36,18,9,4,2,1]', lv.map((l) => l.w));
  const nr = glIconLevels(4, 2, new Uint8Array(4 * 2 * 4), false);
  check('4 x 2: 2 x 1, then 1 x 1', JSON.stringify(nr.map((l) => [l.w, l.h])) === '[[2,1],[1,1]]', nr.map((l) => [l.w, l.h]));
}

// 7. The stamps' own texture (the game's files built on this PC): on the levels below the first, a fully transparent
// texel beside the symbol is no lighter than the visible texels around it (bilinear sampling mixes its colour into the
// edge, the alpha coming from the visible one alone, so a lighter one shows as a rim). Averaging only the colours, the
// browser's way, gives those texels the hidden white.
const PNG = path.join(__dirname, '..', 'cache', 'icons', 'MapIconWeapon_72x72~w.png');
function readPng(file) {
  const b = fs.readFileSync(file);
  const w = b.readUInt32BE(16), h = b.readUInt32BE(20), ch = b[25] === 6 ? 4 : 3;
  const parts = [];
  for (let i = 8; i < b.length;) {
    const n = b.readUInt32BE(i);
    if (b.toString('latin1', i + 4, i + 8) === 'IDAT') parts.push(b.subarray(i + 8, i + 8 + n));
    i += 12 + n;
  }
  const raw = zlib.inflateSync(Buffer.concat(parts)), stride = w * ch, out = new Uint8Array(w * h * 4);
  let prev = new Uint8Array(stride);
  for (let y = 0; y < h; y++) {
    const f = raw[y * (stride + 1)], cur = new Uint8Array(stride);
    for (let x = 0; x < stride; x++) {
      const v = raw[y * (stride + 1) + 1 + x], a = x >= ch ? cur[x - ch] : 0, up = prev[x], c = x >= ch ? prev[x - ch] : 0;
      const p = a + up - c, pa = Math.abs(p - a), pb = Math.abs(p - up), pc = Math.abs(p - c);
      cur[x] = (v + [0, a, up, (a + up) >> 1, pa <= pb && pa <= pc ? a : pb <= pc ? up : c][f]) & 255;
    }
    for (let x = 0; x < w; x++) out.set([cur[x * ch], cur[x * ch + 1], cur[x * ch + 2], ch === 4 ? cur[x * ch + 3] : 255], 4 * (y * w + x));
    prev = cur;
  }
  return { w, h, data: out };
}
// How much lighter (sRGB levels) the fully transparent texels beside visible ones are than the lightest visible texel
// around them, at most, and how many such texels a level has.
function rim(lv) {
  let worst = -255, n = 0;
  for (let y = 0; y < lv.h; y++) {
    for (let x = 0; x < lv.w; x++) {
      const q = texel(lv, x, y);
      if (q[3] > 0) continue;
      let light = -1;
      for (let dy = -1; dy <= 1; dy++) {
        for (let dx = -1; dx <= 1; dx++) {
          const xx = x + dx, yy = y + dy;
          if (xx < 0 || yy < 0 || xx >= lv.w || yy >= lv.h) continue;
          const p = texel(lv, xx, yy);
          if (p[3] > 0) light = Math.max(light, p[0]);
        }
      }
      if (light < 0) continue;
      n++;
      worst = Math.max(worst, q[0] - light);
    }
  }
  return { worst, n };
}
// A level made by averaging the colours alone, from the texture's own bytes (hidden colours included), in linear light.
function plainLevel(t) {
  const w = t.w >> 1, h = t.h >> 1, data = new Uint8Array(w * h * 4);
  for (let y = 0; y < h; y++) {
    for (let x = 0; x < w; x++) {
      const s = [0, 0, 0, 0];
      for (const [dx, dy] of [[0, 0], [1, 0], [0, 1], [1, 1]]) {
        const j = 4 * ((2 * y + dy) * t.w + 2 * x + dx);
        for (let c = 0; c < 3; c++) s[c] += lin(t.data[j + c]) / 4;
        s[3] += t.data[j + 3] / 4;
      }
      data.set([srgbByte(s[0]), srgbByte(s[1]), srgbByte(s[2]), Math.round(s[3])], 4 * (y * w + x));
    }
  }
  return { w, h, data };
}
if (fs.existsSync(PNG)) {
  const t = readPng(PNG);
  // (the texture as the 2D canvas gives it to gl.js: a texel with no alpha has lost its colour there)
  const seen = t.data.slice();
  for (let i = 0; i < seen.length; i += 4) if (!seen[i + 3]) seen[i] = seen[i + 1] = seen[i + 2] = 0;
  const lv = glIconLevels(t.w, t.h, seen, true), p1 = plainLevel(t), p2 = plainLevel(p1);
  const r1 = rim(lv[0]), r2 = rim(lv[1]), q1 = rim(p1), q2 = rim(p2);
  check('the stamp texture has an outer edge on its second and third levels', r1.n > 20 && r2.n > 10, [r1.n, r2.n]);
  // (a weighted average of its visible neighbours: never lighter than the lightest of them, but for rounding)
  check('no light rim at the stamp\'s outer edge (second level)', r1.worst <= 1, r1.worst);
  check('no light rim at the stamp\'s outer edge (third level)', r2.worst <= 1, r2.worst);
  check('averaging the colours alone does give one (the check can tell)', q1.worst >= 100 && q2.worst >= 100, [q1.worst, q2.worst]);
} else {
  console.log('SKIP  stamp texture: cache/icons not built on this PC');
}

done();
