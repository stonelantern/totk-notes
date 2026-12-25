// Draws the icons the map keeps as pictures (the Koroks, the Korok friends, the Bubbul gems, the cooking pots and the
// shield-surfing goals: gl.js iconPicture and iconAt, mapgl.js markerPicture and drawMarkersGL, markers.js markerSpec, plainSprite
// and shieldSprite) on a real graphics card at fractions of a pixel, as the map carries them along with Link, at four scalings of
// the screen. An icon must keep its light and its sharpness wherever it stands, stand exactly where its place is, at rest and on
// the move alike, and look as the same icon drawn ten times finer does when each pixel is given what the curve of Catmull and Rom
// weighs round its middle. The page's own code runs alone in a hidden browser (gpukit.js; without one only the Legend's icons are
// checked, and it says so), with icons made up here in the way of the game's: a thin dark outline, thin strokes, other colours
// hidden under the empty texels.
//
//   node spike/test_iconpicturesgpu.js        (spike/run_tests.py runs it with the others; with `show` it prints every number)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, cutParts, loadParts } = require('./jskit');
const { onCard } = require('./gpukit');

// The Koroks' part, as cache/icon_parts.json has it (layout units; Type 0 a Korok, 1 a friend; Select 1 under the cursor).
const KOROK = {
  layers: [{ name: 'P_Korok_00', tex: 'friend~w', x: 0, y: 0, w: 27, h: 27, alpha: 1, color: [241, 201, 101, 255], black: [14, 9, 0, 0], blend: 'normal', panes: ['P_Korok_00'], shown: [true],
             mat: { tex: ['friend~w'], wrap: [[4, 4]], srt: [[0, 0, 0, 1, 1]], gen: [[0, 0]], tev: [], proj: [], uv: [[0, 0, 1, 0, 0, 1, 1, 1]] } }],
  states: { Type: [{ P_Korok_00: { tex: 'korok~w' } }, { P_Korok_00: { tex: 'friend~w', x: 6, y: -2.5, w: 35.5, h: 28 } }],
            Select: [{}, { P_Korok_00: { w: 43.2, h: 43.2 } }] },
  loop: { length: 0, curves: {} } };
// The check mark of a done one: the Cave part without its stamp (markers.js checkSpec), here a white square to the lower right.
const MARK = { layers: [{ name: 'P_Kill_00', tex: 'mark~w', x: 12, y: -12, w: 14, h: 14, alpha: 1, color: [255, 255, 255, 255], black: [0, 0, 0, 0], blend: 'normal', panes: ['P_Kill_00'], shown: [true], mat: null }],
               states: {}, loop: { length: 0, curves: {} } };
const AROUND = { FAR_SCALE: 0.1, CAVE_CHECK: [], SHRINE_COLOR: [], SHRINE_FOUND: 2 };       // (what core.js TYPES asks of the page)

// The Legend draws the same looks on a canvas (markers.js drawMarker). Its Korok friend is the Korok with an x2 beside it
// (core.js legendBadge), which it had lost: a Korok's look was a picture from 2026-11-14 to 2026-12-22, and only a part gets one.
{
  const badges = [], M = loadParts(['core.js', 'images.js', 'markers.js'], ['TYPES', 'partOf', 'EVERY_LAYER', 'HOVER_GROW', 'checkSpec', 'markerSpec', 'drawMarker'], {
    ...AROUND, PARTS: { PaMapIconKorok_00: KOROK }, otherLayer: () => false, drawPartCached: (name, x, y, px, opts, key, queue) => queue.push({ c: name }),
    badgeSprite: (text, h, alpha) => { badges.push([text, h, alpha]); return { c: 'badge', half: 8 }; }, plainSprite: (t, s, alpha, finer) => ({ c: `${t.icon} ${s} ${finer}`, half: 40 }) });
  const drawn = (m) => { const queue = []; M.drawMarker(m, false, 0, 22, 22, 2, 0, 1, false, queue); return queue; };
  const friend = drawn({ type: 'korok', badge: { text: 'x2', dx: 6, dy: 7, h: 10 } }), gem = drawn({ type: 'bubbul' });
  const right = check('the Legend\'s Korok friend: the Korok, then its x2 to the lower right', friend.map((q) => q.c).join() === 'PaMapIconKorok_00,badge' &&
                      friend[1].x + 8 === 22 + 6 * 2 && friend[1].y + 8 === 22 + 7 * 2 && badges.join() === 'x2,20,1', [friend, badges]);
  if (!check('... and its Bubbul gem: the picture as fine as the screen', gem.length === 1 && gem[0].c === 'Item_CaveMasterMedal 60 1', gem) || !right) done();
}

const code = [
  fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'gl.js'), 'utf8'),
  // (the page around the icons: markers at the world's middle, the map over them moved by the check. A window as wide as is a
  // whole number of the screen's pixels at every scaling, as view.js measureView sees to)
  `${Object.entries(AROUND).map(([k, v]) => `var ${k} = ${JSON.stringify(v)};`).join(' ')}
   var W = 88, H = 88, SCALE = 1, state = { markers: [], cx: 0, cz: 0, scale: 1, selected: -1 }, PARTS = { PaMapIconKorok_00: ${JSON.stringify(KOROK)}, PaMapIconCave_00: ${JSON.stringify(MARK)} };
   var files = {}, icon = (name) => files[name] || null, asked = 0, draw = () => { asked++; }, toRelease = [], frameAnimated = false;
   var iconScale = () => SCALE, visibleMarkers = () => state.markers.map((m, i) => [m, !!m.done, 0, i]), drawingOrder = (list) => list, otherLayer = () => false;
   var toScreen = (x, z) => [(x - state.cx) * state.scale + W / 2, (z - state.cz) * state.scale + H / 2], placeIcon = () => ({ group: 'minigame' });`,
  cutParts(['core.js', 'images.js', 'markers.js', 'mapgl.js'],
           ['TYPES', 'UI_FPS', 'curveAt', 'layerLook', 'partOf', 'EVERY_LAYER', 'iconSize', 'HOVER_GROW', 'checkSpec', 'markerSpec', 'shieldSprite', 'plainSprite', 'partLooks', 'partLookCount',
            'partLayers', 'turnOf', 'drawPartGL', 'specGen', 'markerLook', 'markerPictures', 'picturesMade', 'pictureFits', 'nextPicture', 'markerPicture', 'drawnPicture', 'drawPictures', 'drawMarkersGL']),
].join('\n');

// Runs in the page. Colours are linear, 0 to 1, or 0 to 255 as the screen gets them.
async function inPage() {
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  if (!GLR.init(canvas)) return { none: String(GLR.failure) };
  const gl = canvas.getContext('webgl2'), nap = (ms) => new Promise((ok) => setTimeout(ok, ms));
  const G = [0.04, 0.024, 0.002], PALE = [0.62, 0.58, 0.5];               // (the ground: the map's own brown, about; and one a dark outline shows on)
  const lin = Array.from({ length: 256 }, (_, v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4));
  const srgb = (v) => 255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055), lum = (r, g, b) => 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const avg = (v) => v.reduce((a, b) => a + b, 0) / v.length, spread = (v) => Math.max(...v) - Math.min(...v), pulse = (v) => 100 * spread(v) / avg(v), cut = (v) => Math.max(0, Math.min(1, v));
  // (counted: the pictures made anew, and the textures the card holds)
  let dpr = 1, made = 0, held = 0;
  Object.defineProperty(window, 'devicePixelRatio', { configurable: true, get: () => dpr });
  const make = GLR.iconPicture, create = gl.createTexture.bind(gl), drop = gl.deleteTexture.bind(gl);
  GLR.iconPicture = (...a) => { made++; return make(...a); };
  gl.createTexture = () => { held++; return create(); };
  gl.deleteTexture = (t) => { held--; drop(t); };
  const frame = (f, ground = G) => {                        // the screen's pixels, from the top left
    GLR.begin(W, H, dpr, ground); f(); GLR.end();
    for (const c of toRelease.splice(0)) GLR.release(c);    // (as markers.js render does)
    const w = canvas.width, h = canvas.height, px = new Uint8Array(w * h * 4), up = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    for (let y = 0; y < h; y++) up.set(px.subarray((h - 1 - y) * w * 4, (h - y) * w * 4), y * w * 4);
    return { px: up, w, h };
  };
  const map = (ground) => frame(() => drawMarkersGL(W, H, 0), ground);
  const most = (A, B) => { let m = 0; for (let i = 0; i < A.px.length; i++) if (i % 4 < 3) m = Math.max(m, Math.abs(A.px[i] - B.px[i])); return m; };
  const white = document.createElement('canvas'); white.width = white.height = 4;
  { const g = white.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 4, 4); }

  // ---- the made-up icons: f(x, y), 0 to 1 across, is a point's colour and alpha; an empty texel keeps its colour under alpha 0
  const raw = {}, paint = async (name, n, f) => {
    const im = new ImageData(n, n), d = im.data;
    for (let i = 0; i < n * n; i++) {
      let a = 0, v; const s = [0, 0, 0];
      for (let q = 0; q < 16; q++) {
        v = f((i % n + (q % 4 + 0.5) / 4) / n, (Math.floor(i / n) + (Math.floor(q / 4) + 0.5) / 4) / n);
        a += v[3]; for (let c = 0; c < 3; c++) s[c] += v[c] * v[3];
      }
      for (let c = 0; c < 3; c++) d[4 * i + c] = Math.round(255 * (a ? s[c] / a : v[c]));
      d[4 * i + 3] = Math.round(255 * a / 16);
    }
    raw[name] = { d, n };
    return createImageBitmap(im, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  };
  const toLine = (x, y, [ax, ay, bx, by]) => {
    const ux = bx - ax, uy = by - ay, t = cut(((x - ax) * ux + (y - ay) * uy) / (ux * ux + uy * uy));
    return Math.hypot(x - ax - t * ux, y - ay - t * uy);
  };
  // (white where d < 0, dark up to `line` outside it and in the hole, white again but hidden beyond)
  const inked = (d, hole, line) => { const v = d < 0 && hole > 0 ? 1 : 0; return d < line ? [v, v, v, 1] : [1, 1, 1, 0]; };
  const seed = (x, y, k, line) => {
    const X = x / k, Y = y / k, body = Math.hypot((X - 0.5) / 1.15, Y - 0.6) - 0.3, stalk = toLine(X, Y, [0.42, 0.12, 0.45, 0.4]) - 0.05;
    return inked(k * Math.min(body, stalk), Math.hypot((X - 0.42) / 1.4, Y - 0.52) - 0.11, line);
  };
  const X2 = [[0.5, 0.6, 0.66, 0.9], [0.66, 0.6, 0.5, 0.9], [0.74, 0.62, 0.82, 0.55], [0.82, 0.55, 0.9, 0.62], [0.9, 0.62, 0.74, 0.9], [0.74, 0.9, 0.92, 0.9]];
  const ART = {
    'korok~w': [72, (x, y) => seed(x, y, 1, 0.045)],
    'friend~w': [80, (x, y) => { const d = Math.min(...X2.map((l) => toLine(x, y, l))) - 0.028; return d < 0.035 ? inked(d, 1, 0.035) : seed(x, y, 0.8, 0.035); }],
    // (a bright stone, and six thin leaves with ribs; bright magenta hides beside them)
    Item_CaveMasterMedal: [128, (x, y) => {
      const X = x - 0.5, Y = y - 0.5, r = Math.hypot(X, Y), leaf = r < 0.48 && Math.abs(Math.sin(3 * Math.atan2(Y, X))) * r < 0.05;
      return r < 0.17 ? (X * 2 + Y > 0 ? [0.55, 0.85, 1, 1] : [0.85, 1, 1, 1]) : !leaf ? [1, 0, 1, 0] : Math.sin(r * 90) > 0.2 ? [0.95, 0.95, 0.75, 1] : [0.35, 0.4, 0.3, 1];
    }],
    Item_Item_CookSet: [128, (x, y) => {
      const X = (x - 0.5) / 0.42, Y = (y - 0.55) / 0.3, rim = Math.hypot(X, (Y + 0.5) * 2.4);
      return rim < 1 ? (rim > 0.86 ? [0.75, 0.6, 0.35, 1] : [0.12, 0.08, 0.05, 1]) : Math.hypot(X, Y) < 1 && Y > -0.5 ? [0.35, X > 0.2 ? 0.37 : 0.27, 0.15, 1] : [0, 1, 0, 0];
    }],
    'IconShield_72x72~s': [72, (x, y) => { const d = Math.abs(x - 0.5) + Math.abs(y - 0.5); return [1, 1, 1, d < 0.24 || (d > 0.32 && d < 0.44) ? 1 : 0]; }],
  };

  // ---- what each pixel is due: the icon drawn FINE times finer than the screen, weighed by the curve round the pixel's middle
  const FINE = 10, curve = (d) => { const x = Math.abs(d); return x < 1 ? (9 * x ** 3 - 15 * x ** 2 + 6) / 6 : x < 2 ? (-3 * x ** 3 + 15 * x ** 2 - 24 * x + 12) / 6 : 0; };
  // (a part's picture: its texture read between its texels, in linear light, through its two colours; x, y, w, h in layout units)
  const fromTexture = (name, x, y, w, h) => {
    const per = SCALE * dpr * FINE, { d, n } = raw[name], fw = Math.round(w * per), fh = Math.round(h * per), p = new Float32Array(fw * fh * 4);
    const [W1, W0] = [[241, 201, 101], [14, 9, 0]].map((c) => c.map((v) => v / 255)), inside = (t) => Math.max(0, Math.min(n - 1, t));
    const at = (tx, ty, c) => { const v = d[4 * (inside(ty) * n + inside(tx)) + c]; return c < 3 ? lin[v] : v / 255; };
    for (let j = 0; j < fh; j++) for (let i = 0; i < fw; i++) {
      const tx = (i + 0.5) / fw * n - 0.5, ty = (j + 0.5) / fh * n - 0.5, ix = Math.floor(tx), iy = Math.floor(ty), u = tx - ix, v = ty - iy, o = 4 * (j * fw + i);
      const s = [0, 1, 2, 3].map((c) => (at(ix, iy, c) * (1 - u) + at(ix + 1, iy, c) * u) * (1 - v) + (at(ix, iy + 1, c) * (1 - u) + at(ix + 1, iy + 1, c) * u) * v);
      for (let c = 0; c < 3; c++) p[o + c] = (W0[c] + (W1[c] - W0[c]) * s[c]) * s[3];
      p[o + 3] = s[3];
    }
    return { p, w: fw, h: fh, x: (x - w / 2) * per, y: (-y - h / 2) * per };
  };
  const fromCanvas = ({ c }) => {                           // (the app's own pictures: a canvas's colours, times their alpha)
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, p = new Float32Array(d.length);
    for (let i = 0; i < d.length; i += 4) { p[i + 3] = d[i + 3] / 255; for (let k = 0; k < 3; k++) p[i + k] = lin[d[i + k]] * p[i + 3]; }
    return { p, w: c.width, h: c.height, x: -c.width / 2, y: -c.height / 2 };
  };
  const due = (f, px, py, w, h, ground) => {                // the icon's place at (px, py) of the screen's w x h pixels
    const shares = (n, o, m) => Array.from({ length: n }, (_, i) => {
      const c = (i + 0.5 - o) * FINE, k = [];
      for (let t = Math.max(0, Math.ceil(c - 2 * FINE - 0.5)); t < Math.min(m, c + 2 * FINE - 0.5); t++) k.push([t, curve((t + 0.5 - c) / FINE) / FINE]);
      return k;
    });
    const X = shares(w, px + f.x / FINE, f.w), Y = shares(h, py + f.y / FINE, f.h), rows = new Float32Array(w * f.h * 4), res = new Float32Array(w * h * 4);
    for (let i = 0; i < w; i++) for (const [t, k] of X[i]) for (let j = 0; j < f.h; j++) for (let c = 0; c < 4; c++) rows[4 * (j * w + i) + c] += k * f.p[4 * (j * f.w + t) + c];
    for (let j = 0; j < h; j++) for (const [t, k] of Y[j]) for (let i = 0; i < 4 * w; i++) res[4 * j * w + i] += k * rows[4 * t * w + i];
    const rgb = new Float64Array(w * h * 3), ink = new Uint8Array(w * h);
    for (let i = 0; i < w * h; i++) {                       // (colour and alpha end between 0 and 1, as any picture's)
      const a = cut(res[4 * i + 3]); ink[i] = a > 0.01 ? 1 : 0;
      for (let c = 0; c < 3; c++) rgb[3 * i + c] = cut(res[4 * i + c]) + ground[c] * (1 - a);
    }
    return { rgb, ink, w, h };
  };
  const linear = (f) => ({ rgb: Float64Array.from({ length: f.w * f.h * 3 }, (_, i) => lin[f.px[4 * Math.floor(i / 3) + i % 3]]), w: f.w, h: f.h });
  // An icon's light over the ground, the squares of its steps from pixel to pixel added up, and where its light's middle is.
  const look = ({ rgb, w, h }) => {
    const L = new Float64Array(w * h), g = lum(...G); let t = 0, s = 0, mx = 0, my = 0;
    for (let i = 0; i < L.length; i++) L[i] = lum(rgb[3 * i], rgb[3 * i + 1], rgb[3 * i + 2]) - g;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const v = L[y * w + x]; t += v; mx += v * (x + 0.5); my += v * (y + 0.5);
      if (x) s += (v - L[y * w + x - 1]) ** 2;
      if (y) s += (v - L[(y - 1) * w + x]) ** 2;
    }
    return { light: t, sharp: s, x: mx / t, y: my / t };
  };

  // Each kind: its marker, what it looks like, and (where it is looked at) under the cursor.
  const KINDS = {
    Korok: [{ type: 'korok' }, () => fromTexture('korok~w', 0, 0, 27, 27), () => fromTexture('korok~w', 0, 0, 43.2, 43.2)],
    friend: [{ type: 'korok_carry' }, () => fromTexture('friend~w', 6, -2.5, 35.5, 28)],
    gem: [{ type: 'bubbul' }, () => fromCanvas(plainSprite(TYPES.bubbul, 30 * SCALE, 1, FINE)), () => fromCanvas(plainSprite(TYPES.bubbul, 30 * 1.4 * SCALE, 1, FINE))],
    pot: [{ type: 'cookpot' }, () => fromCanvas(plainSprite(TYPES.cookpot, 34 * SCALE, 1, FINE))],
    shield: [{ type: 'location', icon: 'MiniGameGoal' }, () => fromCanvas(shieldSprite(36 * SCALE, 1, FINE)), () => fromCanvas(shieldSprite(36 * 1.4 * SCALE, 1, FINE))],
  };
  const put = (...list) => { state.markers = list.map(([kind, x = 0]) => ({ ...KINDS[kind][0], pos: [x, 0, 0] })); };
  const go = ([fx, fy]) => { state.cx = -fx / dpr; state.cz = -fy / dpr; };             // (the map moved: the markers so many pixels right and down)
  const out = { light: [], sharp: [], place: [], stands: [], weight: [], steps: [], off: [], pale: [], remade: 0, behind: 0, rest: 0, midframe: 0, cut: 0, pictures: 0, block: 0, inside: 0 };

  // Its files still loading, an icon is not drawn, nor half of it kept, nor the check mark of a done one beside nothing (under
  // the cursor neither: the first look): a Korok of two pictures, whose second one comes later. Then it has its check mark.
  { const was = PARTS, two = JSON.parse(JSON.stringify(PARTS)), layers = two.PaMapIconKorok_00.layers; layers.push({ ...layers[0], name: 'P_Two_00', x: 15, mat: null, tex: 'friend~w' }); PARTS = two;
    put(['Korok'], ['gem', 20]); state.markers[0].done = true; files['mark~w'] = await paint('mark~w', 8, () => [1, 1, 1, 1]);
    const none = frame(() => {}), kept = [], seen = [];
    state.selected = 0; seen.push(most(map(), none) > 40 ? 1 : 0); state.selected = -1;
    for (const name of [null, 'korok~w', 'friend~w', 'Item_CaveMasterMedal']) {
      if (name) { files[name] = await paint(name, ...ART[name]); specGen++; }           // (as images.js clearPartCache counts it)
      seen.push(most(map(), none) > 40 ? 1 : 0); kept.push(markerPictures.size);
    }
    const marked = map(); state.markers[0].done = false; seen.push(most(marked, map()) > 40 ? 1 : 0);
    out.loading = [kept.join(''), seen.join('')]; PARTS = was; markerPictures.clear(); partLooks.clear(); specGen++; }
  for (const name in ART) if (!files[name]) files[name] = await paint(name, ...ART[name]);

  // The app's own pictures look as chosen (core.js TYPES, markers.js shieldSprite): the shield gold, a black line round it, a light
  // glow; a gem in a light halo; a pot over a dark shadow. (What is measured below is only that they stay so.)
  { const at = ({ c, half }, x, y) => { const [i, j] = [x, y].map((v) => Math.floor((half + v) * c.width / (2 * half))); return [...c.getContext('2d').getImageData(i, j, 1, 1).data]; };
    const shield = shieldSprite(36, 1, 4), gem = plainSprite(TYPES.bubbul, 30, 1, 4), pot = plainSprite(TYPES.cookpot, 34, 1, 4);
    out.own = [at(shield, 0, 0), at(shield, 16.2, 0), at(shield, 10, 10), at(gem, 7.8, 4.5), at(pot, 0, 13.5)]; }

  // At each scaling (100 to 125% and 150 to 200% with the icons as large as before, 125 to 150% both change), every kind at eight
  // fractions of a pixel; two of them, and a third on pale ground, against what the pixels are due.
  const spots = Array.from({ length: 8 }, (_, q) => [q / 8 + 0.03, (q * 3 % 8) / 8 + 0.05]), fb = gl.createFramebuffer();
  for (const [ratio, k] of [[1, 1], [1.25, 1], [1.5, 0.8333], [2, 0.8333]]) {
    dpr = ratio; SCALE = k;
    for (const kind in KINDS) for (const hovered of ratio === 1.5 && KINDS[kind][2] ? [0, 1] : [0]) {
      put([kind]); state.selected = hovered ? 0 : -1; made = 0;
      const what = `${kind}${hovered ? ' under the cursor' : ''} at ${100 * ratio}%`, fine = KINDS[kind][1 + hovered](), mx = W / 2 * dpr, my = H / 2 * dpr;
      const from = (v, s) => ({ ...v, x: v.x - mx - s[0], y: v.y - my - s[1] }), of = (list, key) => list.map((v) => v[key]), note = (key, v) => out[key].push([what, v]);
      const seen = spots.map((s) => { go(s); return from(look(linear(map())), s); }), ideal = [];
      out.remade = Math.max(out.remade, made - 1);
      for (const [q, ground] of [[1, G], [4, G], [6, PALE]]) {
        go(spots[q]);
        const f = map(ground), want = due(fine, mx + spots[q][0], my + spots[q][1], f.w, f.h, ground); let sum = 0, n = 0;
        for (let i = 0; i < f.w * f.h; i++) if (want.ink[i]) { n++; for (let c = 0; c < 3; c++) sum += Math.abs(srgb(want.rgb[3 * i + c]) - f.px[4 * i + c]) / 3; }
        note(ground === G ? 'off' : 'pale', sum / n);
        if (ground === G) ideal.push(from(look(want), spots[q]));
      }
      const than = (key) => 100 * (avg(of(seen, key)) / avg(of(ideal, key)) - 1), aside = (key) => avg(of(seen, key)) - avg(of(ideal, key));
      note('light', pulse(of(seen, 'light'))); note('sharp', pulse(of(seen, 'sharp'))); note('place', Math.max(spread(of(seen, 'x')), spread(of(seen, 'y'))));
      note('stands', Math.hypot(aside('x'), aside('y'))); note('weight', than('light')); note('steps', than('sharp'));
    }
    state.selected = -1;
    // Nothing of a picture is left at its border: no icon's edge or glow is cut off.
    for (const { e, dpr: own } of markerPictures.values()) {
      const per = own * GLR.ICON_FINER, w = Math.round(e.w * per), h = Math.round(e.h * per), px = new Uint8Array(w * h * 4); let ink = 0;
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, e.tex, 0);
      gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      for (let i = 0; i < w * h; i++) { const v = px[4 * i + 3], x = i % w; ink = Math.max(ink, v); if (!x || i < w || x === w - 1 || i >= w * (h - 1)) out.cut = Math.max(out.cut, v); }
      if (ink > 200) out.pictures++;
    }
  }

  // The map at rest shows an icon where it stood on the move, every pixel of it the same.
  dpr = 1.5;
  for (const kind in KINDS) { put([kind]); go([0.37, 0.61]); map(); const moving = map(); await nap(220); out.rest = Math.max(out.rest, most(moving, map())); }

  // The window made higher: one picture a frame is made anew, and the other icon (right) shows its last one at the size it has
  // now, another frame asked for; then its own. Those replaced leave the card, and nothing they were made of stays there.
  { put(['Korok', -20], ['gem', 20]); go([0, 0]); map(); map(); map();
    const theirs = () => state.markers.map((m) => (markerPictures.get(m._look.spec.key) || { e: {} }).e.tex), old = theirs(), before = held;
    SCALE *= 1.12;
    const seen = [], [a, b, c] = [0, 1, 2].map(() => {
      made = asked = 0; const f = map(), p = []; seen.push([made, asked ? 1 : 0].join(''));
      for (let i = 0; i < f.w * f.h; i++) if (i % f.w >= f.w / 2) p.push(f.px[4 * i], f.px[4 * i + 1], f.px[4 * i + 2]);
      return p;
    });
    const light = (p) => p.reduce((t, v, i) => t + lin[v] - lin[p[i % 3]], 0), there = a.map((_, i) => i).filter((i) => Math.abs(b[i] - b[i % 3]) > 2);
    out.drag = { seen: seen.join(), off: avg(there.map((i) => Math.abs(a[i] - b[i]))), light: 100 * (light(a) / light(b) - 1), then: Math.max(...b.map((v, i) => Math.abs(v - c[i]))),
                 card: [...[old, theirs()].map((l) => l.filter((t) => gl.isTexture(t)).length), held - before].join() };
    SCALE /= 1.12;
    // ... and dragged on, another height in every frame: four looks, one of them under the cursor, take turns, so none is
    // more than three frames behind.
    put(['Korok', -25], ['gem'], ['pot', 25], ['shield']); state.selected = 3; map(); map();
    const keys = state.markers.map((m, i) => markerSpec(m, false, 0, SCALE, 0, 1, i === 3).key), pictures = () => keys.map((key) => markerPictures.get(key)), since = [0, 0, 0, 0];
    let last = pictures();
    for (let f = 1; f <= 9; f++) {
      SCALE *= 1.01; map();
      const now = pictures(); now.forEach((p, i) => { since[i] = p === last[i] ? since[i] + 1 : 0; out.behind = Math.max(out.behind, since[i]); }); last = now;
    }
    SCALE /= 1.01 ** 9; state.selected = -1; }

  // A done icon's check mark goes with it: what is drawn over the icon hides both (a found gem's stood on the portrait that lay on
  // the gem, 2026-12-25), and on what the icon is drawn over both show. (Here in the list's own order; the map's: test_voicering.js.)
  { const was = PARTS, [square] = PARTS.PaMapIconCave_00.layers, plate = (w) => ({ ...PARTS.PaMapIconCave_00, layers: [{ ...square, name: 'P_Plate_00', x: 0, y: 0, w, h: w, color: [20, 40, 200, 255] }] });
    PARTS = { ...PARTS, PaMapIconTower_00: plate(70), PaMapIconTargetTreasure_00: plate(20) }; specGen++; dpr = 1; go([0, 0]);
    const kinds = { ...KINDS, plate: [{ type: 'tower' }], spot: [{ type: 'oldmap' }] }, still = () => { map(); map(); return map(); };
    const mark = (i, ...list) => { state.markers = list.map((kind) => ({ ...kinds[kind][0], pos: [0, 0, 0] })); const plain = still(); state.markers[i].done = true; return most(plain, still()); };
    out.marks = ['Korok', 'friend', 'gem', 'shield', 'spot'].map((kind) => [kind, mark(0, kind, 'plate'), mark(1, 'plate', kind)]);
    PARTS = was; partLooks.clear(); specGen++; }

  // A picture made in the middle of a frame, between other things drawn: the frame must not notice.
  { const bar = (x, tint) => GLR.picture(GLR.pictureTexture(white), x, 10, 12, 60, { tint }), all = () => { bar(15, [0.6, 0.1, 0.1, 1]); drawMarkersGL(W, H, 0); bar(60, [0.1, 0.1, 0.7, 0.5]); };
    for (const kind in KINDS) {
      put([kind]); map(); const before = frame(all); markerPictures.clear(); partLooks.clear(); made = 0;
      out.midframe = Math.max(out.midframe, most(before, frame(all)), made === 1 ? 0 : 999);
    } }

  // Two blocks of one picture, one red and half see-through, one green to its upper right, against what the curve gives them: its
  // integral across a straight border (`ramp`), that share of each block's colour, and the ground through what is left.
  { const near = (x) => 0.375 * x ** 4 - 2.5 / 3 * x ** 3 + x, far = (x) => -0.125 * x ** 4 + 2.5 / 3 * x ** 3 - 2 * x * x + 2 * x;
    const ramp = (x) => (x < 0 ? 1 - ramp(-x) : 0.5 + (x < 1 ? near(x) : near(1) + far(Math.min(2, x)) - far(1))), over = (p, a, b) => ramp(p - a) - ramp(p - b);
    const RED = [0.55, 0.05, 0.02, 0.5], GREEN = [0.03, 0.5, 0.1, 0.9];
    for (const ratio of [1, 1.5]) for (const ground of [G, PALE]) for (let q = 0; q < 5; q++) {
      dpr = ratio;
      // (the place, in the screen's pixels; from it red reaches 14 right and 9 down, green 14 to 23 right and 11 up)
      const X = 31 + q * 0.2, Y = 42 + q * 0.6 % 1, u = 1 / dpr, block = (x, y, w, h, tint) => GLR.picture(GLR.pictureTexture(white), x, y, w * u, h * u, { tint });
      const f = frame(() => GLR.iconAt(make([0, -11 * u, 23 * u, 9 * u], (x, y) => { block(x, y, 14, 9, RED); block(x + 14 * u, y - 11 * u, 9, 11, GREEN); }), X * u, Y * u), ground);
      for (let y = 0; y < f.h; y++) for (let x = 0; x < f.w; x++) {
        const px = x + 0.5 - X, py = y + 0.5 - Y, r = over(px, 0, 14) * over(py, 0, 9) * RED[3], g = over(px, 14, 23) * over(py, -11, 0) * GREEN[3];
        const flat = [0, 14, 23].every((v) => Math.abs(px - v) > 2) && [-11, 0, 9].every((v) => Math.abs(py - v) > 2);
        for (let c = 0; c < 3; c++) {
          const d = Math.abs(f.px[4 * (y * f.w + x) + c] - srgb(cut(r * RED[c] + g * GREEN[c]) + ground[c] * (1 - cut(r + g))));
          out.block = Math.max(out.block, d); if (flat) out.inside = Math.max(out.inside, d);
        }
      }
    } }
  out.half = GLR.format !== gl.SRGB8_ALPHA8;                                            // (known once a frame is drawn)
  while (gl.getError()) out.error = true;
  return out;
}

(async () => {
  const r = await onCard(code, inPage);
  if (!check('the map\'s drawing starts (its shaders compile)', !r.none, r.none)) done();
  if (!check('the page ran it', !r.threw, r.threw)) done();
  const worst = (list) => list.reduce((a, b) => (Math.abs(b[1]) > Math.abs(a[1]) ? b : a)), under = (list, most) => list.length >= 23 && list.every((v) => Math.abs(v[1]) <= most);
  if (process.argv[2] === 'show') {
    for (const k of ['light', 'sharp', 'place', 'stands', 'weight', 'steps', 'off', 'pale']) console.log(k.padEnd(7), r[k].map((v) => `${v[0]} ${v[1].toFixed(2)}`).join(', '));
    console.log(Object.fromEntries(Object.entries(r).filter(([, v]) => !Array.isArray(v) || typeof v[0] === 'string')));
  }
  check('no graphics error', !r.error, 'one or more');
  check('an icon is not drawn, nor half of it kept, nor its check mark, while its files load (pictures kept, seen or not, as each file comes)', r.loading.join() === '0012,000111', r.loading);
  const [gold, line, glow, halo, shadow] = r.own, light = ([R, G, B, A]) => R > 225 && G > 200 && B > 110 && B < 200 && A > 20 && A < 230;
  check('the app\'s own pictures: a gold shield, a black line round it, a glow; a gem\'s light halo; a pot\'s dark shadow',
        gold[0] > 220 && gold[1] > 180 && gold[2] < 130 && gold[3] === 255 && Math.max(...line.slice(0, 3)) < 40 && line[3] > 180 && light(glow) && light(halo) &&
        Math.max(...shadow.slice(0, 3)) < 20 && shadow[3] > 20 && shadow[3] < 200, r.own);
  // (the limits stand between what this check gives, with a graphics card and without, and what it gives of pictures made another
  // way: the steps' pulse is 10 to 11, 16 with pictures three times finer than the screen, 27 with twice, 181 as fine as it)
  check('an icon keeps its light at every fraction of a pixel (every scaling of the screen; % between least and most)', under(r.light, 1), worst(r.light));
  check('... and its sharpness (%)', under(r.sharp, 14), worst(r.sharp));
  check('it goes exactly where its place goes (pixels)', under(r.place, 0.1), worst(r.place));
  check('it stands where the icon drawn ten times finer does (pixels)', under(r.stands, 0.1), worst(r.stands));
  // (1.8 to 2.3, and 2.2 to 2.9 on pale ground; 5 and 4 weighed by the plain average, 8 and 8 in the names' way)
  check('it looks as that does, each pixel given what the curve weighs round its middle (levels of 255, on average)', under(r.off, 2.8), worst(r.off));
  check('... and on pale ground, where a dark outline shows', under(r.pale, 3.5), worst(r.pale));
  check('... with as much light in all (% more or less)', under(r.weight, 2.5), worst(r.weight));
  // (up to 8 less: read between the picture's texels; 14 less by the plain average, 36 in the names' way)
  check('... and as sharp (% more or less)', under(r.steps, 10), worst(r.steps));
  check('the map at rest shows it where it stood on the move', r.rest === 0, r.rest);
  check('its picture is made once, not anew as the map moves', r.remade === 0, r.remade);
  check('the window made higher: one picture a frame is made anew, and a frame more asked for while one waits', r.drag.seen === '11,10,00' && r.drag.then === 0, r.drag);
  check('... and dragged on, another height every frame, each of four looks has its turn (frames behind)', r.behind === 3, r.behind);
  check('... the one that waits shows its last picture as large (levels on average, % of its light)', r.drag.off <= 8 && Math.abs(r.drag.light) <= 5, r.drag);
  check('... and pictures replaced leave the card, with all they were made of (of the old, of the new, more textures than before)', r.drag.card === '0,2,0', r.drag);
  check('a done icon\'s check mark: on whatever the icon lies on', r.marks.length === 5 && r.marks.every(([, , on]) => on > 40), r.marks);
  check('... and hidden with it by what lies on the icon', r.marks.every(([, under]) => under === 0), r.marks);
  check('a picture made in the middle of a frame leaves the frame as it was', r.midframe === 0, r.midframe);
  check('no icon\'s edge or glow is cut off at the border of its picture', r.cut === 0 && r.pictures >= 20, [r.cut, r.pictures]);
  // (a card that cannot draw into half floats does it in 8 bits: 8 levels off where 5 are, along the edges)
  check('two blocks come out as the curve gives them, at any fraction of a pixel', r.block <= (r.half ? 6 : 9), r.block);
  check('... their insides and the ground round them in their exact colours', r.inside <= 1.5, r.inside);
  done();
})();
