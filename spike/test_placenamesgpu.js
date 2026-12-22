// Draws the places' names on a real graphics card (markers.js labelLook and labelPicture, mapgl.js drawLabelsGL, gl.js
// nameTexture and nameLine) at fractions of a pixel, as the map carries them along with Link, at four scalings of the
// screen: a name must keep its light and its sharpness wherever it stands, stand exactly where its place is, and look as
// the same text drawn ten times finer does when each pixel is given what lies under it. The page's own code runs alone in
// a hidden browser (gpukit.js; without one nothing is checked, and it says so), with the fonts of this computer in place
// of the game's.
//
//   node spike/test_placenamesgpu.js        (spike/run_tests.py runs it with the others; which names get pictures, and when: test_placenames.js)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, cutParts } = require('./jskit');
const { onCard } = require('./gpukit');

const code = [
  fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'gl.js'), 'utf8'),
  // (the page around the names: one place at the world's middle, the map over it moved by the check)
  `var W = 300, H = 100, state = { markers: [], cx: 0, cz: 0, scale: 1, layer: 'surface', solo: null, enabled: { location: true } };
   var toRelease = [], fpsPref = '30', draw = () => {}, SCALE = 0.8333, STYLE = 'normal';
   var iconScale = () => SCALE, labelStyle = () => STYLE, labelPos = (m) => m.at;
   var toScreen = (x, z) => [(x - state.cx) * state.scale + W / 2, (z - state.cz) * state.scale + H / 2];`,
  cutParts(['markers.js', 'mapgl.js'], ['LABEL', 'LABEL_STYLES', 'labelLooks', 'labelLayout', 'labelPen', 'labelTexels', 'LABEL_TEXELS', 'labelLook', 'labelPicture',
                                        'dropLabelPicture', 'layoutLabels', 'TILE_UPLOAD_MS', 'tileUploads', 'LABEL_EDGE', 'labelFrame', 'drawLabelsGL']),
].join('\n');

// Runs in the page. Colours are linear, 0 to 1, or 0 to 255 as the screen gets them.
async function inPage() {
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  if (!GLR.init(canvas)) return { none: String(GLR.failure) };
  const gl = canvas.getContext('webgl2');
  const G = [0.055, 0.035, 0.004], PALE = [0.62, 0.58, 0.5];            // (the ground: the map's own brown, about; and one the letters' dark edge shows on)
  const lin = Array.from({ length: 256 }, (_, v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  const srgb = (v) => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055), lum = (r, g, b) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
  let dpr = 1;
  Object.defineProperty(window, 'devicePixelRatio', { configurable: true, get: () => dpr });
  const frame = (f, ground = G) => {                        // the screen's pixels, from the top left
    GLR.begin(W, H, dpr, ground); f(); GLR.end();
    const w = canvas.width, h = canvas.height, px = new Uint8Array(w * h * 4), up = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    for (let y = 0; y < h; y++) up.set(px.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4);
    return { px: up, w, h };
  };
  const most = (A, B) => { let m = 0; for (let i = 0; i < A.px.length; i++) if (i % 4 < 3) m = Math.max(m, Math.abs(A.px[i] - B.px[i])); return m; };
  const pulse = (v) => 100 * (Math.max(...v) - Math.min(...v)) / (v.reduce((a, b) => a + b, 0) / v.length), spread = (v) => Math.max(...v) - Math.min(...v);
  const out = { light: [], sharp: [], place: [], stands: [], off: [], pale: [], weight: [], cut: 0, strips: 0 };

  // How much of each pixel lies under what is drawn on `big` (`fine` texels a pixel, the place at (ox, oy) on it) when the
  // place is at (px, py) on the screen: the average over a pixel's width, taken twice (a texel counts less the farther it
  // lies from the pixel's middle, down to nothing a whole pixel away). Green and red, for a screen w x h.
  const under = (big, fine, ox, oy, px, py, w, h) => {
    const bw = big.width, bh = big.height, d = big.getContext('2d').getImageData(0, 0, bw, bh).data, res = new Float64Array(w * h * 2), rows = new Float64Array(w * bh * 2);
    const near = (p, o, at, n) => { const c = (at + 0.5 - p) * fine + o, a = []; for (let t = Math.max(0, Math.floor(c - fine)); t < Math.min(n, c + fine); t++) { const k = 1 - Math.abs(t + 0.5 - c) / fine; if (k > 0) a.push(t, k / fine); } return a; };
    for (let x = 0; x < w; x++) { const a = near(px, ox, x, bw); if (a.length) for (let y = 0; y < bh; y++) for (let i = 0; i < a.length; i += 2) { const s = 4 * (y * bw + a[i]); rows[2 * (y * w + x)] += a[i + 1] * d[s + 1] / 255; rows[2 * (y * w + x) + 1] += a[i + 1] * d[s] / 255; } }
    for (let y = 0; y < h; y++) { const a = near(py, oy, y, bh); for (let i = 0; i < a.length; i += 2) for (let x = 0; x < 2 * w; x++) res[y * w * 2 + x] += a[i + 1] * rows[a[i] * w * 2 + x]; }
    return res;
  };
  // The name's lines as the map's rules have them (markers.js LABEL, LABEL_STYLES), drawn `fine` times finer than the
  // screen: letters green over their dark edge in red, blurred by the scale's pixels (a canvas's blur is twice that).
  const drawnBig = (name, style, fine) => {
    const st = LABEL_STYLES[style], k = SCALE, per = dpr * fine, below = (st.below || 0) * k, lines = [];
    const line = (font, texts, gap, y, color) => {
      const c = document.createElement('canvas'), ox = 150 * per, oy = 50 * per; c.width = 2 * ox; c.height = 2 * oy;
      const g = c.getContext('2d', { willReadFrequently: true }); g.fillStyle = '#000'; g.fillRect(0, 0, c.width, c.height); g.setTransform(per, 0, 0, per, ox, oy);
      g.font = font; g.textBaseline = 'middle'; g.fillStyle = '#0f0'; g.shadowColor = '#f00'; g.shadowBlur = 2 * k * fine;
      const wide = texts.map((t) => g.measureText(t).width); let x = -(wide.reduce((a, b) => a + b, 0) + gap * (texts.length - 1)) / 2;
      texts.forEach((t, i) => { g.fillText(t, x, y); x += wide[i] + gap; });
      lines.push({ c, ox, oy, color });
    };
    line(`${st.size * k}px NTLG, Rodin, sans-serif`, [name], 0, below, LABEL.color);
    if (st.ancientSize) line(`${st.ancientSize * k}px Hylian, sans-serif`, name.toUpperCase().split(' '), st.ancientSize * k * 0.5, below + st.ancientDy * k, LABEL.ancient);
    return lines;
  };

  const STEPS = 8, spots = Array.from({ length: STEPS }, (_, q) => [q / STEPS + 0.03, (q * 3 % STEPS) / STEPS + 0.05]);        // (of a pixel)
  for (const [ratio, list] of [[1, [['Crenel Peak', 'normal'], ['Lookout Landing', 'city']]], [1.25, [['Mabe Village Ruins', 'small']]],
                               [1.5, [['Crenel Peak', 'normal'], ['Mabe Village Ruins', 'small'], ['Lookout Landing', 'city'], ['Hyrule Field', 'big']]], [2, [['Mabe Village Ruins', 'small']]]]) {
    dpr = ratio;
    for (const [name, style] of list) {
      STYLE = style; state.markers = [{ type: 'location', layer: 'surface', name, at: [0, 0] }]; labelLayout.key = '';
      const light = [], sharp = [], dx = [], dy = [];
      for (const [fx, fy] of spots) {
        state.cx = -fx / dpr; state.cz = -fy / dpr;
        const f = frame(() => drawLabelsGL(W, H)), L = new Float64Array(f.w * f.h), g = lum(lin[f.px[0]], lin[f.px[1]], lin[f.px[2]]); let t = 0, s = 0, mx = 0, my = 0;
        for (let i = 0; i < L.length; i++) L[i] = lum(lin[f.px[4 * i]], lin[f.px[4 * i + 1]], lin[f.px[4 * i + 2]]) - g;
        for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w; x++) { const v = L[y * f.w + x]; t += v; mx += v * x; my += v * y; if (x) s += (v - L[y * f.w + x - 1]) ** 2; if (y) s += (v - L[(y - 1) * f.w + x]) ** 2; }
        light.push(t); sharp.push(s); dx.push(mx / t + 0.5 - (W / 2 * dpr + fx)); dy.push(my / t + 0.5 - (H / 2 * dpr + fy));
      }
      const what = `${name} at ${ratio}`;
      out.light.push([what, pulse(light)]); out.sharp.push([what, pulse(sharp)]); out.place.push([what, Math.max(spread(dx), spread(dy))]);
      // against the text drawn ten times finer
      const big = drawnBig(name, style, 10); let bx = 0, by = 0, bt = 0;
      for (const [q, ground] of [[1, G], [6, PALE]]) {
        let sum = 0, n = 0, got = 0, due = 0; state.cx = -spots[q][0] / dpr; state.cz = -spots[q][1] / dpr;
        const f = frame(() => drawLabelsGL(W, H), ground), want = new Float64Array(f.w * f.h * 3), left = new Float64Array(f.w * f.h).fill(1);
        for (const l of big) { const u = under(l.c, 10, l.ox, l.oy, W / 2 * dpr + spots[q][0], H / 2 * dpr + spots[q][1], f.w, f.h);
          for (let i = 0; i < left.length; i++) { left[i] -= u[2 * i] + u[2 * i + 1]; for (let c = 0; c < 3; c++) want[3 * i + c] += u[2 * i] * l.color[c] / 255 + u[2 * i + 1] * LABEL.shadow[c] / 255; } }
        for (let i = 0; i < left.length; i++) { const v = [0, 1, 2].map((c) => want[3 * i + c] + ground[c] * left[i]), w = ground === G ? lum(...v) - lum(...G) : 0; bt += w; bx += w * (i % f.w) - w * spots[q][0]; by += w * Math.floor(i / f.w) - w * spots[q][1];
          got += lum(lin[f.px[4 * i]], lin[f.px[4 * i + 1]], lin[f.px[4 * i + 2]]) - lum(lin[f.px[0]], lin[f.px[1]], lin[f.px[2]]); due += lum(...v) - lum(...ground);
          if (left[i] < 0.98) { n++; for (let c = 0; c < 3; c++) sum += Math.abs(srgb(v[c]) - f.px[4 * i + c]) / 3; } }
        (ground === G ? out.off : out.pale).push([what, sum / n]);
        out.weight.push([`${what}${ground === G ? '' : ', pale ground'}`, 100 * (got / due - 1)]);
      }
      const avg = (v) => v.reduce((a, b) => a + b, 0) / v.length;
      out.stands.push([what, Math.hypot(avg(dx) - (bx / bt + 0.5 - W / 2 * dpr), avg(dy) - (by / bt + 0.5 - H / 2 * dpr))]);
    }
  }

  // The window made higher: the lower of two names has no time left for a picture of its own at first (the upper one's and the
  // tiles took it), and shows its last one at the size it has now. Against its own, a frame later.
  { dpr = 1.5; STYLE = 'normal'; state.cx = state.cz = 0; state.markers = [['Crenel Peak', -30], ['Hyrule Field', 20]].map(([name, z]) => ({ type: 'location', layer: 'surface', name, at: [0, z] })); labelLayout.key = '';
    const was = SCALE, low = (f) => { const L = []; for (let i = 4 * f.w * Math.round(53 * dpr); i < f.px.length; i += 4) L.push(f.px[i], f.px[i + 1], f.px[i + 2]); return L; }, light = (L) => L.reduce((t, v, i) => t + lin[v] - lin[L[i % 3]], 0);
    for (let i = 0; i < 3; i++) frame(() => drawLabelsGL(W, H)); SCALE = was * 1.12; tileUploads.ms = 1e6;
    const own = () => [...labelLooks.values()].filter((e) => e.k === SCALE && e.picture).length, a = low(frame(() => drawLabelsGL(W, H))), n1 = own(), b = low(frame(() => drawLabelsGL(W, H))), n2 = own();
    let sum = 0, n = 0; for (let i = 0; i < a.length; i++) if (Math.abs(a[i] - a[i % 3]) > 2 || Math.abs(b[i] - b[i % 3]) > 2) { sum += Math.abs(a[i] - b[i]); n++; }
    out.standin = { off: sum / n, light: 100 * (light(a) / light(b) - 1), own: [n1, n2] }; SCALE = was; tileUploads.ms = 0; }

  // Every strip of a name's picture has nothing left at its border: no letter's edge is cut off.
  const fb = gl.createFramebuffer();
  for (const [ratio, k] of [[1, 0.6], [1, 1.4], [1.25, 0.8], [1.5, 0.8333], [2, 1.4]]) for (const style in LABEL_STYLES) for (const name of ['Jf', 'Yiga Clan Hideout', 'Popla Foothills Excavation Site', '|']) {
    dpr = ratio; const e = labelLook(name, k, style), p = labelPicture(e), px = new Uint8Array(e.w * e.h * 4);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, p.tex, 0); gl.readPixels(0, 0, e.w, e.h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    for (const l of e.lines) { let ink = 0; for (let y = 0; y < l.h; y++) for (let x = 0; x < l.w; x++) { const i = 4 * ((l.row + y) * e.w + x), v = Math.max(px[i], px[i + 1]); ink = Math.max(ink, v); if (!x || !y || x === l.w - 1 || y === l.h - 1) out.cut = Math.max(out.cut, v); } if (ink > 60) out.strips++; }
  }
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  // Let go of, they leave the card.
  const held = [...labelLooks.values()].filter((e) => e.picture).map((e) => e.picture.tex); for (const e of labelLooks.values()) dropLabelPicture(e); for (const c of toRelease.splice(0)) GLR.release(c);
  out.held = [held.length, held.filter((t) => gl.isTexture(t)).length, labelTexels];

  // A block of letters' green with an edge of red round it, against what the rule gives: at each pixel's middle, the
  // average over a pixel's width taken twice of what lies there (its integral across a straight border: `ramp`).
  const n = GLR.NAME_FINER, block = document.createElement('canvas'); block.width = 60 * n; block.height = 40 * n;
  { const g = block.getContext('2d'); g.fillStyle = '#000'; g.fillRect(0, 0, 60 * n, 40 * n); g.fillStyle = '#f00'; g.fillRect(4 * n, 4 * n, 52 * n, 32 * n); g.fillStyle = '#0f0'; g.fillRect(10 * n, 9 * n, 40 * n, 22 * n); }
  const ramp = (t) => (t <= -1 ? 0 : t >= 1 ? 1 : t < 0 ? (t + 1) ** 2 / 2 : 1 - (1 - t) ** 2 / 2), over = (p, a, b) => ramp(p - a) - ramp(p - b);
  const LETTERS = [0.5, 0.2, 0.05], EDGE = [0.02, 0.3, 0.4], white = document.createElement('canvas'); white.width = white.height = 4; white.getContext('2d').fillStyle = '#fff'; white.getContext('2d').fillRect(0, 0, 4, 4);
  out.block = 0; out.inside = 0; out.midframe = 0;
  for (const ratio of [1, 1.5]) for (let q = 0; q < 5; q++) {
    dpr = ratio; const X = 31 + q * 0.2, Y = 22 + q * 0.6 % 1;            // (the block's corner, in the screen's pixels)
    const line = (e) => GLR.nameLine(e, X / dpr, Y / dpr, 0, 60 * n, 40 * n, n * dpr, [...LETTERS, 1], [...EDGE, 0]), f = frame(() => line(GLR.nameTexture(block)));
    for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w; x++) {
      const px = x + 0.5 - X, py = y + 0.5 - Y, a = over(px, 10, 50) * over(py, 9, 31), all = over(px, 4, 56) * over(py, 4, 36);
      for (let c = 0; c < 3; c++) { const d = Math.abs(f.px[4 * (y * f.w + x) + c] - srgb(LETTERS[c] * a + EDGE[c] * (all - a) + G[c] * (1 - all))); out.block = Math.max(out.block, d); if ((a > 0.9999 || all < 0.0001) || (a < 0.0001 && all > 0.9999)) out.inside = Math.max(out.inside, d); }
    }
    // The same with the picture made in the middle of a frame, between other things drawn: the frame must not notice.
    const e = GLR.nameTexture(block), bar = (x, tint) => GLR.picture(GLR.pictureTexture(white), x, 10, 25, 60, { tint });
    const before = frame(() => { bar(20, [0.6, 0.1, 0.1, 1]); line(e); bar(90, [0.1, 0.1, 0.7, 0.5]); });
    out.midframe = Math.max(out.midframe, most(before, frame(() => { bar(20, [0.6, 0.1, 0.1, 1]); line(GLR.nameTexture(block)); bar(90, [0.1, 0.1, 0.7, 0.5]); })));
  }
  while (gl.getError()) out.error = true;
  return out;
}

(async () => {
  const r = await onCard(code, inPage);
  if (!check('the map\'s drawing starts (its shaders compile)', !r.none, r.none)) done();
  if (!check('the page ran it', !r.threw, r.threw)) done();
  const worst = (list) => list.reduce((a, b) => (b[1] > a[1] ? b : a)), under = (list, most) => list.every((v) => v[1] <= most);
  if (process.argv[2] === 'show') for (const k of ['light', 'sharp', 'place', 'stands', 'off', 'pale', 'weight']) console.log(k.padEnd(7), r[k].map((v) => `${v[0]} ${v[1].toFixed(3)}`).join(', '));
  if (process.argv[2] === 'show') console.log({ cut: r.cut, strips: r.strips, held: r.held, block: r.block, inside: r.inside, midframe: r.midframe, standin: r.standin });
  check('no graphics error', !r.error);
  check('a name keeps its light at every fraction of a pixel (every scaling of the screen; % between least and most)', under(r.light, 0.5), worst(r.light));
  // (the squares of the steps from pixel to pixel, added up: 3 to 9 in this check, more with a picture twice as fine as the
  // screen or as fine as it, which is how they were drawn until 2026-12-22)
  check('... and its sharpness (%)', under(r.sharp, 12), worst(r.sharp));
  // (the screen's own rounding to 8 bits moves the middle of a name's light by a few hundredths)
  check('it goes exactly where its place goes (pixels)', under(r.place, 0.1), worst(r.place));
  check('it stands where the text drawn ten times finer does (pixels)', under(r.stands, 0.35), worst(r.stands));
  check('it looks as that does, each pixel given what lies under it (levels of 255, on average)', under(r.off, 6), worst(r.off));
  check('... and on pale ground, where its dark edge shows', under(r.pale, 3.5), worst(r.pale));
  // (1 to 5% more in this check, 0 to 5 with the browser's text contrast set from 0 to 1 and its gamma from 1 to 2.2, as a
  // computer's settings may have them: it draws small letters a little bolder than large ones)
  const range = r.weight.map((v) => v[1]);
  check('... and weighs as much in all, on both (% more or less light)', Math.min(...range) >= -1 && Math.max(...range) <= 6.5, r.weight);
  check('its picture made for another size stands in for its own as well as may be (levels on average, % of its light)', r.standin.own.join() === '1,2' && r.standin.off <= 12 && Math.abs(r.standin.light) <= 5, r.standin);
  check('no letter\'s edge is cut off at the border of its strip', r.cut === 0 && r.strips >= 100, [r.cut, r.strips]);
  check('a block of letters and its edge come out as the rule gives them, at any fraction of a pixel', r.block <= 10, r.block);
  check('... their insides and the ground round them in their exact colours', r.inside <= 1.5, r.inside);
  check('a picture made in the middle of a frame leaves the frame as it was', r.midframe === 0, r.midframe);
  check('pictures let go of leave the card', r.held[0] >= 20 && r.held[1] === 0 && r.held[2] === 0, r.held);
  done();
})();
