// The map's frame drawn with WebGL (gl.js) when the browser has WebGL2: the tiles, the geoglyph drawings, Hero's Path,
// the place names, every icon, the warps and Link, all blended in linear light as the game's map is. The dragons'
// rails and pictures and the highlights stay on a 2D canvas laid over it (ctx, core.js).
'use strict';

// The page's ground colour behind the tiles (#0a0d0c), linear.
const MAP_BG = [10, 13, 12].map((v) => LINEAR[v]);

// ---- parts: each look's pictures prepared once per animation frame, then only placed for each marker

const partLooks = new Map();          // key -> [{q, dx, dy, panes, cone}]
let partLookCount = 0;

// The pictures of a part in a look (opts as drawPart's) at px CSS pixels per layout pixel, origin-relative. key names
// the look (null: not kept, for looks that change, as Link's turning arrow does not: turns are applied after). `waits`, on
// the list: a texture is still loading, and its picture left out.
function partLayers(name, px, opts, key) {
  const part = PARTS && PARTS[name];
  if (!part) return [];
  const frame = part.loop.length ? Math.floor((opts.time || 0) * UI_FPS) % part.loop.length : 0;
  if (part.loop.length) frameAnimated = true;
  const k = key && `${name}|${key}|${Math.round(px * 1000)}|${frame}`;
  if (k && partLooks.has(k)) return partLooks.get(k);
  const out = [];
  let complete = true;
  for (const layer of part.layers) {
    const L = layerLook(part, layer, opts, frame);
    if (!L.visible || L.alpha <= 0.002) continue;
    const w = L.w * px, h = L.h * px, dx = (L.x - L.w / 2) * px, dy = (-L.y - L.h / 2) * px;
    if (layer.blend === 'light') {
      out.push({ cone: L.tex, dx, dy, w, h, fade: L.alpha * L.fade, panes: layer.panes });
      continue;
    }
    const q = GLR.prepare(L, layer, w, h, px, layer.blend === 'add' || layer.blend === 'sub' ? layer.blend : 'normal');
    if (!q) { complete = false; continue; }
    out.push({ q, dx, dy, panes: layer.panes });
  }
  out.waits = !complete;
  if (k && complete) {
    if (++partLookCount > 40000) { partLooks.clear(); partLookCount = 0; }
    partLooks.set(k, out);
  }
  return out;
}

function turnOf(item, turns) {
  if (!turns) return 0;
  let a = 0;
  for (const [pane, angle] of Object.entries(turns)) if (angle != null && item.panes.includes(pane)) a += angle;
  return a;
}

// The view cone (blend 'light'): its own texture (white, the shape as alpha) through its material's blend, the map
// times (1 + alpha) in linear light (gl.js 'light'; images.js coneLight says how it was checked against the game).
function coneTexture(name) {
  return GLR.iconTexture(name);
}

// A part at (x, y): its pictures, each turned about (x, y) by the turns of the panes it hangs under.
function drawPartGL(name, x, y, px, opts, key = null) {
  for (const it of partLayers(name, px, opts, key)) {
    const a = turnOf(it, opts.turns);
    if (it.cone) {
      const e = coneTexture(it.cone);
      if (e) GLR.picture(e, x + it.dx, y + it.dy, it.w, it.h, { alpha: it.fade, angle: a, cx: x, cy: y, blend: 'light' });
      continue;
    }
    GLR.emit(it.q, x + it.dx, y + it.dy, a, x, y);
  }
}

// ---- the frame

function renderGL() {
  const w = mapView.w, h = mapView.h, dpr = devicePixelRatio, now = performance.now();
  // A dungeon's map (dungeon.js): the world's tiles under its background, its pictures, the markers on its floor,
  // Link; nothing else of the world's map (the lines, the labels, the towers' regions, the dragons), as the game's.
  const dg = !!state.dungeon;
  GLR.begin(w, h, dpr, MAP_BG);
  drawTilesGL(w, h);
  if (dg) dungeonDrawGL(w, h, now / 1000);
  if (!state.hideIcons && !dg) drawGeoglyphsGL();
  if (typeof drawHeroPathGL === 'function' && !dg) drawHeroPathGL();
  if (!state.hideIcons && !dg) drawKorokLinesGL();       // (the Korok puzzles' lines, under the icons: korok.js)
  // The pinned icons' rings under the icons, as the quest part draws its own (focus.js).
  if (!state.hideIcons && typeof drawFocusGL === 'function') drawFocusGL(now / 1000);
  if (!state.hideIcons && !dg) {
    drawLabelsGL(w, h);
  }
  if (!dg) drawTowerFxGL();
  if (typeof drawVoiceTold === 'function') drawVoiceTold(now / 1000);        // (the ring of the voice memory being told, under all the icons: voice.js)
  if (!state.hideIcons) {
    drawMarkersGL(w, h, now / 1000);
  }
  drawWarps(now / 1000);
  if (typeof drawVoicePulse === 'function') drawVoicePulse(now / 1000);      // (the voice memories' sensor, round Link's arrow: voice.js)
  drawLink(now);
  korokHint();
  GLR.end();

  // The 2D overlay: the dragons' rails and pictures, the highlights.
  const cw = Math.round(w * dpr), ch = Math.round(h * dpr);
  if (overlay.width !== cw || overlay.height !== ch) { overlay.width = cw; overlay.height = ch; }
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, cw, ch);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  if (!dg) drawDragons(w, h);
  if (typeof drawHighlights === 'function' && !dg) drawHighlights(w, h);      // (the Compendium's places, the route)
  if (typeof drawVoiceReach === 'function') drawVoiceReach(w, h);             // (a trial: voicereach.js)

  const m = state.mouse ? toWorld(...state.mouse) : [state.cx, state.cz];
  $('coords').textContent = `${gameNum(m[0])}, ${gameNum(-m[1])}`;
}

// ---- a Skyview Tower's reveal: the region the tower opens glows blue, then shows its map. This is the game's own
// map-opening effect (layout Pa_AppMapOpenEf_00 and its SkyOpen animation, served by /api/mapopen from the game's
// files): four pictures over the region, added to the map under a parent whose alpha runs 0 -> 255 in 8 frames, holds,
// and fades out by frame 74 (30 frames a second, 2.47 s):
//   P_CaptureShBg   (0, 72, 255) at alpha 180, the region's glow;
//   P_DummyMapOpenBg (0, 150, 255) at 255, the region itself;
//   P_DummyBorn     a grain of fibre pattern and scrolling noise, at alpha 0 -> 50 -> 40 of 255;
//   P_CaptureSh     (0, 72, 255), alpha 0 -> 235 -> 40 and growing to 1.15 times its size about the region's centre:
//                   the glow that spreads past the region's edge.
// How each is drawn is in drawTowerFxGL's notes below. The region is the game's own mask of the tower
// (UI/Map/MainFieldOpenMask: G_ for the ground; S_ for the sky, the islands only: the glow is on the sky islands), placed
// at the corner of the bounding box of the tiles that name the tower (tilestore.py open_masks). A tower opens the
// surface and the sky at once; each layer plays it when it is the one on view, its tiles keeping their old variant till
// then. (The game plays the surface's, then about 2.5 s after it ends turns its map to the sky and plays the sky's,
// SkyOpen: watched in its memory, 2026-11-16.)
let MAPOPEN = null;
getJSON('/api/mapopen').then((d) => { MAPOPEN = d; }, () => {});
const fxGroups = {};            // layer -> {t0, towers: Map(tower -> {box, img, done}), tiles: Map(cr -> {from, to, ready})}
const FX_SWAP = 8;              // the frame the region's glow covers it: the new variant is drawn from here
let MAPMASKS = null;            // {towers: {tower: {col, row, w, h, sky}}, tiles: {cr: [towers]}} (/api/openmasks)
getJSON('/api/openmasks').then((d) => { MAPMASKS = d; }, () => {});

function evalCurve(keys, f) {
  if (!keys || !keys.length) return 0;
  if (f <= keys[0][0]) return keys[0][1];
  let i = keys.length - 1;
  while (i > 0 && keys[i][0] > f) i--;
  if (i === keys.length - 1) return keys[i][1];
  const [f0, v0, s0] = keys[i], [f1, v1, s1] = keys[i + 1], h = f1 - f0;
  if (h <= 0) return v1;
  const t = (f - f0) / h, t2 = t * t, t3 = t2 * t;
  return (2 * t3 - 3 * t2 + 1) * v0 + (t3 - 2 * t2 + t) * h * s0 + (-2 * t3 + 3 * t2) * v1 + (t3 - t2) * h * s1;
}

// A pane's value at frame f: its curve, else the pane's own.
function fxValue(pane, key, f) {
  const c = MAPOPEN.curves[pane];
  return c && c[key] ? evalCurve(c[key], f) : key === 'alpha' ? MAPOPEN.panes[pane].alpha : MAPOPEN.panes[pane].scale[key === 'sx' ? 0 : 1];
}

// Called when towers open live: next is the new tile variants, towers the names opened, tiles [layer, cr, from, to] the
// tiles whose variant changed. Each layer waits to play until it is the one on view, its tiles keeping their old variant.
function startTowerFx(next, towers, tiles) {
  if (!MAPOPEN || !MAPMASKS) return;
  for (const layer of ['surface', 'sky']) {
    if (fxGroups[layer]) fxRelease(fxGroups[layer]);
    const g = fxGroups[layer] = { t0: null, towers: new Map(), tiles: new Map() };
    for (const [l, cr, from, to] of tiles) if (l === layer) g.tiles.set(cr, { from, to, ready: false });
    for (const tw of towers) {
      const box = MAPMASKS.towers[tw];
      if (!box) continue;
      // The sky's mask comes in two for a tower whose region has a sky story flag: the one the region's sky tiles are in
      // (_A once the flag is true, as the tiles are named; tilestore.py).
      const ab = layer !== 'sky' || !box.sky.length ? ''
        : box.sky.every((cr) => /_A$/.test((next.sky || {})[cr] || '')) ? 'A' : 'B';
      const item = { box, img: new Image(), done: false };
      g.towers.set(tw, item);
      item.img.onload = item.img.onerror = () => { item.done = true; draw(); };
      item.img.src = `/tiles/${layer}/openmask/${Number(tw.slice(5))}.png?ab=${ab}`;
    }
  }
}

// The frame of a layer's reveal (null while it waits); starts it once the layer is on view and its masks are in.
function fxFrame(layer) {
  const g = fxGroups[layer];
  if (!g || !MAPOPEN) return null;
  if (g.t0 == null) {
    if (layer !== state.layer || ![...g.towers.values()].every((it) => it.done)) return null;
    g.t0 = performance.now();
  }
  const f = (performance.now() - g.t0) / 1000 * MAPOPEN.fps;
  if (f > MAPOPEN.frames) { fxRelease(g); delete fxGroups[layer]; return null; }
  return f;
}

// The variant a tile is drawn in while its reveal waits or has not yet been covered, or null.
function fxVariant(layer, cr) {
  const g = fxGroups[layer], it = g && g.tiles.get(cr);
  if (!it || !MAPOPEN) return null;
  const f = g.t0 == null ? -1 : (performance.now() - g.t0) / 1000 * MAPOPEN.fps;
  // Until the glow covers the tile, and a little longer while the new variant's pictures are still loading.
  return f < FX_SWAP || (!it.ready && f < FX_SWAP + 45) ? it.from : null;
}

// ---- How the game draws it, read from its own GPU work (the recomp's frame dump, 2026-11-16: the pictures of two
// frames, Finish frame 8 of the surface's reveal and the sky's, and the text log of the 123 frames between; docs/RESEARCH.md
// 'Tower reveal'). The effect is a part of the map's own layout, drawn in the map's pass into its floating-point
// target, so everything below is added in linear light with the panes' colours as they are (0, 72, 255 / 255 is
// 0.282 of green, not sRGB-decoded): over the map, green over blue in the glow is 0.27 to 0.28 in the game's frame.
// Its origin is the centre of the tower's mask, and it moves and scales with the map (in that frame by 2.2222 with the
// map's zoom, unchanged through the reveal). One layout unit is one pixel of the mask (135 to a 1000-unit section), so
// the mask's quad is the size of its bounding box of tiles, as the app places it.
//   - P_CaptureShBg (alpha 180) and P_CaptureSh (alpha and scale animated, grown about the mask's centre): a capture of
//     N_CaptureSh_00, whose one picture (P_DummyMapOpenSh_00) is the mask in white at the centre of a 1926 x 1605 target
//     (one pixel a layout unit at any game resolution: the same at 4K), made once as the reveal starts (Download's
//     first frame on the surface, SkyOpen's first on the sky), blurred and shrunk (fxFiltered), and drawn stretched
//     over each pane's 1920 x 1605.
//   - P_DummyMapOpenBg (0, 150, 255) at the mask's alpha: its texture FBMap_00 is the tower's mask (the game replaces it;
//     its second texture, CmnTexWallBoxPartsFiberB_00^r, is opaque, so the material's result is that colour flat).
//   - P_DummyBorn, the faint grain: fibre Sd_CmnTexWallBoxPartsFiberB_00^s (laid 1.8 times across the quad, repeating),
//     the mask (FBMap_00 again) and the noise Abstract04^w (0.4 times across, its V scrolled back by the FLTS curve),
//     added (the gl.js three-texture reading), so (0, 150, 255) x (2 + noise) at the fibre's alpha x the mask's. The
//     constant buffers of the game's draw give these SRTs; that the quad is the mask's (as for the two panes above,
//     which the frame places to 2 px) is inferred.
//   - every pane's alpha is clamped to 255 before it meets the parent's, which is clamped too: N_DownloadFinish's curve
//     overshoots to 297 and P_CaptureShBg is drawn at exactly 180 / 255 under it.
// The game draws the region names before the effect and the icons after: drawn here between the labels and the
// markers.

// The mask in a colour: white where the region is, made the colour (cached on the item).
function fxTinted(item, rgb) {
  const key = rgb.join();
  item.tint = item.tint || {};
  if (!item.tint[key]) {
    const c = document.createElement('canvas');
    c.width = item.img.naturalWidth; c.height = item.img.naturalHeight;
    const g = c.getContext('2d');
    g.fillStyle = `rgb(${key})`;
    g.fillRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = 'destination-in';
    g.drawImage(item.img, 0, 0);
    item.tint[key] = c;
  }
  return item.tint[key];
}

// The grain's fibre pattern (plain data) and noise (sRGB), from the game's layout texture bank (/api/effecttex).
const fxTex = {};
for (const [k, name] of [['fibre', 'Sd_CmnTexWallBoxPartsFiberB_00~s'], ['noise', 'Abstract04~w']]) {
  const img = new Image();
  img.onload = () => { fxTex[k] = img; };
  img.src = `/api/effecttex?name=${encodeURIComponent(name)}`;
}

// ---- the capture's filter. N_CaptureSh_00 carries user data CaptureOn RGBA8, CaptureScale 0.25 and MultiFilterFile
// GuideKey_00 (Pack/UIMultiFilter.pack, UI/MultiFilter.sarc), whose only active step is the blur, blur_num 7. In the
// game's log of the reveal's first frame: the capture drawn into a 1926 x 1605 RGBA8 target, 14 passes at that size
// (7 rounds of a horizontal then a vertical pass, each 4 bilinear samples at +-0.625 texel, weight 0.335329 written in
// the game's shader, and +-2.285 texel, the rest, 0.164671: the outer pair measured from an earlier dump's pictures,
// every pass reproduced within 0.17 of a level), each written at 8 bits, then one pass to the 482 x 401 target that the
// two panes draw. That last pass reads a texture of ONE level (the dump says levels 1), so it is one bilinear sample at
// each pixel's centre, not a mipmap's average: a simulation of the whole chain with that shrink matches the game's
// frame on both sides of the region within 0.01 to 0.03 of linear light, where a mipmapped shrink puts the glow 1 to
// 2 layout units to one side (2026-11-16).
const FX_CAPTURE = { w: 1926, h: 1605, small: [482, 401], pane: [1920, 1605] };
const FX_KERNEL = { inner: 0.625, wInner: 0.335329, outer: 2.285, rounds: 7 };
const FX_MASK_UNIT = 135;           // mask pixels (the effect's layout units) to a 1000-unit section
const fxFilter = { gl: null, losses: 0 };

// The filter's own WebGL 2 context; null where there is none. A lost context is not given back (nothing here waits for
// it), so a new one is made, twice at most; a shader that does not build is a failure too (the two panes then draw
// the mask itself).
function fxFilterInit() {
  if (fxFilter.gl && fxFilter.gl.isContextLost()) {
    fxFilter.gl = null;
    if (++fxFilter.losses > 2) fxFilter.failed = true;
  }
  if (fxFilter.gl) return fxFilter.gl;
  if (fxFilter.failed) return null;
  try {
    return fxFilterMake();
  } catch (e) {
    console.warn('tower reveal filter:', e);
    fxFilter.failed = true;
    return null;
  }
}

function fxFilterMake() {
  const c = document.createElement('canvas');
  const gl = c.getContext('webgl2', { premultipliedAlpha: false, alpha: true, antialias: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error('no WebGL 2');
  gl.disable(gl.DITHER);
  const vs = GL_FULLSCREEN_VS;
  const blur = `#version 300 es
    precision highp float;
    in vec2 vUv; uniform sampler2D uT; uniform vec2 uStep; uniform float uIn, uOut, uWIn, uWOut; out vec4 o;
    void main() {
      o = uWIn * (texture(uT, vUv - uStep * uIn) + texture(uT, vUv + uStep * uIn))
        + uWOut * (texture(uT, vUv - uStep * uOut) + texture(uT, vUv + uStep * uOut));
    }`;
  // The shrink: one bilinear sample at the pixel's centre, out in white with the capture's alpha. The capture was
  // uploaded top row first and readPixels gives the bottom row first, so the picture comes back top row first as drawn.
  const shrink = `#version 300 es
    precision highp float;
    in vec2 vUv; uniform sampler2D uT; out vec4 o;
    void main() { o = vec4(1.0, 1.0, 1.0, texture(uT, vUv).a); }`;
  const prog = (fs) => glProgram(gl, vs, fs);
  const tex = [], fbo = [];
  for (let i = 0; i < 2; i++) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, FX_CAPTURE.w, FX_CAPTURE.h);
    for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                          [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, k, v);
    const f = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    tex.push(t); fbo.push(f);
  }
  Object.assign(fxFilter, { gl, canvas: c, blur: prog(blur), shrink: prog(shrink), vao: gl.createVertexArray(), tex, fbo });
  return gl;
}

// The capture (a canvas of FX_CAPTURE's size) through the game's filter: an ImageData of 482 x 401, white (also where its
// alpha is 0: through a 2D canvas those pixels would turn black and darken the glow's filtered edge), its alpha the
// filtered capture; null without WebGL 2 or when its context was lost.
function fxFiltered(capture) {
  const gl = fxFilterInit();
  if (!gl) return null;
  const F = fxFilter, W = FX_CAPTURE.w, H = FX_CAPTURE.h;
  gl.bindTexture(gl.TEXTURE_2D, F.tex[0]);
  gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
  gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, capture);
  gl.bindVertexArray(F.vao);
  gl.disable(gl.BLEND);
  gl.useProgram(F.blur);
  const U = (n) => gl.getUniformLocation(F.blur, n);
  gl.uniform1i(U('uT'), 0);
  gl.uniform1f(U('uIn'), FX_KERNEL.inner);
  gl.uniform1f(U('uOut'), FX_KERNEL.outer);
  gl.uniform1f(U('uWIn'), FX_KERNEL.wInner);
  gl.uniform1f(U('uWOut'), (1 - 2 * FX_KERNEL.wInner) / 2);
  gl.viewport(0, 0, W, H);
  let src = 0;
  for (let r = 0; r < FX_KERNEL.rounds; r++) {
    for (const [sx, sy] of [[1 / W, 0], [0, 1 / H]]) {
      gl.bindFramebuffer(gl.FRAMEBUFFER, F.fbo[1 - src]);
      gl.bindTexture(gl.TEXTURE_2D, F.tex[src]);
      gl.uniform2f(U('uStep'), sx, sy);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
      src = 1 - src;
    }
  }
  const [sw, sh] = FX_CAPTURE.small;
  F.canvas.width = sw; F.canvas.height = sh;
  gl.bindTexture(gl.TEXTURE_2D, F.tex[src]);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(0, 0, sw, sh);
  gl.useProgram(F.shrink);
  gl.uniform1i(gl.getUniformLocation(F.shrink, 'uT'), 0);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  const px = new Uint8Array(sw * sh * 4);
  gl.readPixels(0, 0, sw, sh, gl.RGBA, gl.UNSIGNED_BYTE, px);
  return gl.isContextLost() ? null : new ImageData(new Uint8ClampedArray(px.buffer), sw, sh);
}

// A tower's glow picture (the filtered capture of its mask), made once; null where the filter cannot run (the two
// panes then draw the mask itself).
function fxGlow(item) {
  if (item.glow !== undefined) return item.glow;
  const cap = document.createElement('canvas');
  cap.width = FX_CAPTURE.w; cap.height = FX_CAPTURE.h;
  const mw = item.img.naturalWidth, mh = item.img.naturalHeight;
  cap.getContext('2d').drawImage(fxTinted(item, [255, 255, 255]), (FX_CAPTURE.w - mw) / 2, (FX_CAPTURE.h - mh) / 2);
  const out = fxFiltered(cap);
  if (!out && fxFilter.failed) item.glow = null;    // (after a lost context a new one is tried next frame)
  else if (out) item.glow = out;
  return out;
}

// Frees the GPU copies of a reveal's pictures.
function fxRelease(grp) {
  for (const it of grp.towers.values()) {
    GLR.release(it.img);
    if (it.glow) GLR.release(it.glow);
  }
}

const fxUnit = (v) => Math.min(1, Math.max(0, v));
const fxColor = (name) => [...MAPOPEN.panes[name].color.map((v) => v / 255), 1];

// Draws the reveal of the layer on view into the map's pass (renderGL).
function drawTowerFxGL() {
  const grp = fxGroups[state.layer], f = grp && !state.showUndiscovered ? fxFrame(state.layer) : null;
  if (f == null) return;
  frameSmooth = true;
  const parent = fxUnit(fxValue('N_DownloadFinish_00', 'alpha', f) / 255);
  const alpha = (name) => fxUnit(fxValue(name, 'alpha', f) / 255) * parent;
  const k = SECTION * state.scale / FX_MASK_UNIT;          // CSS pixels to a layout unit
  for (const it of grp.towers.values()) {
    if (!it.img.naturalWidth) continue;
    const [x0, y0] = toScreen(X0 + it.box.col * SECTION, Z0 + it.box.row * SECTION);
    const bw = it.box.w * SECTION * state.scale, bh = it.box.h * SECTION * state.scale;
    const cx = x0 + bw / 2, cy = y0 + bh / 2;
    // (the mask file itself: white in every pixel, its alpha the region, so its filtered edges keep their light)
    const mask = GLR.pictureTexture(it.img);
    const glow = fxGlow(it), gtex = glow && GLR.pictureTexture(glow);
    for (const name of ['P_CaptureShBg_00', 'P_CaptureSh_00', 'P_DummyMapOpenBg_00']) {
      const a = alpha(name), sx = fxValue(name, 'sx', f), sy = fxValue(name, 'sy', f);
      if (a <= 0) continue;
      const opts = { alpha: a, blend: 'add', tint: fxColor(name) };
      if (name !== 'P_DummyMapOpenBg_00' && gtex) {
        const pw = FX_CAPTURE.pane[0] * k * sx, ph = FX_CAPTURE.pane[1] * k * sy;
        GLR.picture(gtex, cx - pw / 2, cy - ph / 2, pw, ph, opts);
      } else {
        GLR.picture(mask, cx - bw * sx / 2, cy - bh * sy / 2, bw * sx, bh * sy, opts);
      }
    }
    const a = alpha('P_DummyBorn_00');
    if (a > 0 && fxTex.fibre && fxTex.noise) {
      const ty = evalCurve((MAPOPEN.curves.P_DummyBorn_00 || {}).noiseY, f);
      // A texture SRT about the centre (scale s, V moved back by t), at the quad's corners.
      const srt = (s, t) => { const lo = 0.5 - s / 2, hi = 0.5 + s / 2; return [lo, lo - t, hi, lo - t, lo, hi - t, hi, hi - t]; };
      GLR.material([GLR.pictureTexture(fxTex.fibre, 0, false), mask, GLR.pictureTexture(fxTex.noise)], [1, 0, 1],
        [x0, y0, x0 + bw, y0, x0, y0 + bh, x0 + bw, y0 + bh], [srt(1.8, 0), srt(1, 0), srt(0.4, ty)],
        fxColor('P_DummyBorn_00'), [0, 0, 0, 0], a, 3, 'add');
    }
  }
}

// Asks for the new variant's pictures of a tile that is to be revealed (as the tile and its pieces are drawn), so that
// the swap from the old one shows no blank; item.ready once all those are in.
// (Ready means on the GPU, not only loaded: the swap must not wait on an upload in the middle of the reveal.)
function fxWarm(item, c, r, first, level, sx, sy, size, w, h) {
  const cr = `${String(c).padStart(2, "0")}-${String(r).padStart(2, "0")}`;
  const up = (t) => t.ok && !!tileTexture(t.img);
  let ok = up(tileAt(`${state.layer}/${first}/${cr}|${item.to}`));
  if (level === 0) {
    const ps = size / PIECES;
    for (let j = 0; j < PIECES; j++) {
      for (let i = 0; i < PIECES; i++) {
        if (sx + i * ps + ps < 0 || sy + j * ps + ps < 0 || sx + i * ps > w || sy + j * ps > h) continue;
        ok = up(tileAt(`${state.layer}/0s/${cr}-${i}-${j}|${item.to}`)) && ok;
      }
    }
  }
  item.ready = ok;
}

// Map tiles go to the GPU a few at a time: uploading every tile a zoom brings in within one frame froze the map for up
// to 90 ms (measured 2026-11-23 in the browser pane: 86 uploads of 2.8 ms on average in one zoom step, a frame's
// uploads 90 of its 92.5 ms). A frame uploads tiles until TILE_UPLOAD_MS of uploading (the first one always), the
// rest wait for the next frames; meanwhile the coarser tile shows in their place, as while a tile loads. The coarser
// tile itself is never held back (the map would show a hole). The budget leaves a frame of the 30 fps limit (33 ms)
// room for the rest of its drawing; Unlocked, frames come at the display's rate, so less of it is spent. (The places' names
// take what is left of twice this: drawLabelsGL.)
const TILE_UPLOAD_MS = { '30': 12, max: 6 };
const tileUploads = { ms: 0, n: 0, waiting: false };
// (make: how the picture is put there; the temples' maps, drawn turned and at any size, take pictureTexture)
function tileTexture(img, must = false, make = GLR.mapTexture) {
  if (GLR.hasTexture(img)) return make(img);
  if (!must && tileUploads.n > 0 && tileUploads.ms >= TILE_UPLOAD_MS[fpsPref === 'max' ? 'max' : '30']) {
    tileUploads.waiting = true;
    return null;
  }
  const t0 = performance.now(), e = make(img);
  tileUploads.ms += performance.now() - t0;
  tileUploads.n++;
  return e;
}

// How far past the view, in units, the map's pictures are asked for and put on the GPU, so that they are there when Link
// brings them into view. Without it a new piece showed its blurrier stand-in for 31 to 37 ms (its picture already
// decoded on disk) or 164 ms (not yet), measured following at 30 units a second, 2026-12-21; at that speed 40 units
// are 1.3 seconds.
const MAP_AHEAD = 40;

// The map's tiles, each zoom level drawn as the one picture it is (gl.js mapCell). At the closest level the cells are the
// zoom-0 tiles' pieces, else the tiles; a cell whose own picture is not loaded shows its part of a coarser one.
function drawTilesGL(w, h) {
  const level = levelFor(state.scale), first = Math.max(level, 1), n = level === 0 ? PIECES : 1, cell = SECTION / n;
  const read = GLR.mapReading(Math.round(LEVELS[level] * cell), LEVELS[level] / (state.scale * devicePixelRatio));
  const [wx0, wz0] = toWorld(0, 0), [wx1, wz1] = toWorld(w, h);
  // The cells (counted along the whole map) that reach the view, or come within `by` units of it.
  const range = (by) => [Math.max(0, Math.floor((wx0 - by - X0) / cell)), Math.min(COLS * n - 1, Math.floor((wx1 + by - X0) / cell)),
                         Math.max(0, Math.floor((wz0 - by - Z0) / cell)), Math.min(ROWS * n - 1, Math.floor((wz1 + by - Z0) / cell))];
  const [a0, a1, b0, b1] = range(read.reach * cell);
  const c0 = Math.floor(a0 / n), c1 = Math.floor(a1 / n), r0 = Math.floor(b0 / n), r1 = Math.floor(b1 / n);
  const own = (a, b) => (level === 0 ? piece(state.layer, Math.floor(a / n), Math.floor(b / n), a % n, b % n) : tile(state.layer, level, a, b));
  tileFrame++;
  tileUploads.ms = tileUploads.n = 0;
  tileUploads.waiting = false;
  const xs = [], ys = [];                 // the cells' edges on screen, each worked out once: neighbours share it
  for (let a = a0; a <= a1 + 1; a++) xs.push(toScreen(X0 + a * cell, 0)[0]);
  for (let b = b0; b <= b1 + 1; b++) ys.push(toScreen(0, Z0 + b * cell)[1]);
  GLR.mapBegin();
  for (let r = r0; r <= r1; r++) {
    for (let c = c0; c <= c1; c++) {
      let stand;                          // the tile's coarser picture, looked for once a cell needs it
      const standIn = () => {
        for (let k = level + 1; k < LEVELS.length; k++) {
          const t = tile(state.layer, k, c, r), e = t.ok ? tileTexture(t.img, k > first) : null;
          if (e) return e;
        }
        return null;
      };
      for (let b = Math.max(b0, r * n); b <= Math.min(b1, r * n + n - 1); b++) {
        for (let a = Math.max(a0, c * n); a <= Math.min(a1, c * n + n - 1); a++) {
          const p = own(a, b), mine = p.ok ? tileTexture(p.img) : null;
          if (!mine && stand === undefined) stand = standIn();
          if (!mine && !stand) continue;
          GLR.mapCell(mine || stand, xs[a - a0], ys[b - b0], xs[a - a0 + 1], ys[b - b0 + 1], read,
                      [a === 0 ? 1 : 0, b === 0 ? 1 : 0, a === COLS * n - 1 ? 1 : 0, b === ROWS * n - 1 ? 1 : 0],
                      mine ? null : [(a - c * n) / n, (b - r * n) / n, 1 / n]);
        }
      }
      const cr = `${String(c).padStart(2, '0')}-${String(r).padStart(2, '0')}`;
      const fxItem = fxGroups[state.layer] && fxGroups[state.layer].tiles.get(cr);
      if (fxItem && !fxItem.ready) {
        const [sx, sy] = toScreen(X0 + c * SECTION, Z0 + r * SECTION);
        fxWarm(fxItem, c, r, first, level, sx, sy, SECTION * state.scale, w, h);
      }
    }
  }
  GLR.mapEnd(MAP_BG);
  // After what is in view: at the closest level the tiles that stand in for its pieces (and show on zooming out), and
  // the cells about to come into view (MAP_AHEAD).
  if (level === 0) for (let r = r0; r <= r1; r++) for (let c = c0; c <= c1; c++) { const t = tile(state.layer, first, c, r); if (t.ok) tileTexture(t.img); }
  const [p0, p1, q0, q1] = range(MAP_AHEAD);
  for (let b = q0; b <= q1; b++) {
    for (let a = p0; a <= p1; a++) {
      if (a >= a0 && a <= a1 && b >= b0 && b <= b1) continue;
      const t = own(a, b);
      if (t.ok) tileTexture(t.img);
    }
  }
  evictTiles();
  if (tileUploads.waiting) draw();       // (the tiles held back go up in the next frames)
  if (state.layer === 'depths' && !state.showUndiscovered) drawDepthsCover(c0, c1, r0, r1);
}

// ---- the Depths' reveal: the map of the Depths shows only round the lightroots that are lit; the rest is the map
// screen's blue grid. Everything below is the game's own, nothing is fitted.
// THE FORMULA is the game's shader, read from its shader package (Shader/ApplicationPackage: AglShader.sharcb, the
// fragment shader of 9,109 SPIR-V lines once translated by the recomp's translator; found as the one without textures
// that takes a square root for each of 100 entries). With p the place on the map and every length in thousands of
// units, for the entries i = 0..99 of its table, each (x, y, rate, weight):
//     T[i] = max(0, K x exp(-rate[i] x distance(p, centre[i]))) x weight[i]
//     P = the sum of T[i] over the entries whose weight is 0.5 or more;  N = the sum over the others
//     B = min(0.5, 0.5 x length(clamp((|p.x| - 4.3) / 0.7, 0, 1), clamp((|p.y| - 3.3) / 0.7, 0, 1)))
//     output = 3 x (clamp(P + B - 0.5, 0, 1) - N x N)
// (B lets the map show more easily within 700 units of its 10 x 8 thousand unit border.)
// WHAT THE GAME PUTS INTO THE TABLE was read from the running game's memory (2026-11-10): the table exists only while
// the mask is drawn (when a save is loaded and when a lightroot is lit), so a watcher scanned the game's memory for
// rows of lightroot places and kept what it found: with 2 lightroots lit, with 3 (Claude lit Nihcayam in the game)
// and with all 120. The rules below rebuild all three captures entry for entry (4,641, 1,182 and 5,037 entries; every
// weight the same, every rate within 0.001%, which is the captures' own rounding):
//  - K = 1.09 (the table's row 201).
//  - The game draws the mask as 80 tiles of 1000 units, each with its own table: the entries whose 1000-unit cell is
//    in the 7 x 7 cells round the tile's. The cells are counted along the rows, 10 a row, and the game does not stop
//    at a row's end, so a tile at the west or east edge also takes cells of the far edge a row up or down (they are
//    too far to change anything, and are taken here too so that the tables are the same).
//  - A lightroot's entry sits at its LocationArea (the importer's `mask`). With nn its distance to the nearest other
//    lightroot, a LIT one has weight 1 and rate = 2 ln(2K) / (nn x PlusMetaballScale): alone, it would reveal a
//    circle that reaches half way to its nearest neighbour (K x exp(-rate x nn / 2) = 0.5, the formula's threshold),
//    times its scale. An UNLIT one has weight -1 and rate = 2 ln(2K) / (0.6 x nn x MinusMetaballScale): it keeps the
//    map dark round itself (the N x N above). 0.6 is the mask table's PearlDarkDumpRate (CorrelationDarkPearl is 0.6
//    as well; which of the two the game uses cannot be told apart). The scales are the importer's `ball`.
//  - One lightroot, Kato in the north-west corner, has the rate that the distance to the map's corner (-5000, -4000)
//    gives (674 units; its nearest lightroot is 847 away). Why is not known; the corner is taken as a neighbour here,
//    which changes nothing for the other 119.
//  - The table's 11 extra points (ExtendArrivalPointList, the importer's `depths.extend`: a place, a Radius and the
//    lightroots it belongs to) have weight 1 and rate = 2 ln(2K) x 10 / Radius. All 11 are there when every
//    lightroot is lit and none when their lightroots are not. A point of which only one lightroot is lit is not
//    there either: checked one step at a time on the point of Rikonasum, Sijnin, Ramobnukas and Eknupup (CheckPoint
//    5, 106, 108, 115; radius 9), loading a save after each lightroot was lit: with one, two and three of the four lit
//    it is absent, with all four it is there (2026-11-10 and -11; weight 1, rate 1.7318 as the rule gives, and each
//    new lightroot's own entry turned from -1 to +1 at the rule's rate, so every capture was the new state). So a
//    point is present once all of its lightroots are lit.
// The opacity is the output between 0 and 1. The grid is the game's LoadingGrid_00 (two 500-unit cells a picture,
// laid every 1000 units from the map's corner, as measured: its bright crosses 150 pixels apart at the 0.30 zoom and
// 67.5 at 0.135), added in the colour measured (33, 110, 207) over (0, 34, 50).
const DEPTHS_K = 1.09, DEPTHS_DUMP = 0.6, DEPTHS_CELL = 25, DEPTHS_COVER = 600, DEPTHS_MARGIN = 16;
// share: how much of the game's 10 x 8 tiles the mask shows, 0 to 1 (the Achievements page's "The Depths revealed").
const depths = { key: null, version: 0, mask: null, state: 'none', covers: new Map(), grid: null, share: 0 };

// The tables the game would hand its shader: for each of the 80 tiles (10 a row, from the north-west), the entries
// as x, y, rate, weight one after the other.
function depthsTables() {
  const C = 2 * Math.log(2 * DEPTHS_K), roots = [], lit = new Set();
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i];
    if (m.type !== 'lightroot') continue;
    const at = m.mask || [m.pos[0], m.pos[2]], on = state.states[i] === '1';
    if (on) lit.add(+m.key.slice(10));
    roots.push({ x: at[0] / 1000, y: at[1] / 1000, on, ball: m.ball || [1, 1] });
  }
  const entries = [];
  for (const a of roots) {
    let nn = Math.hypot(a.x + 5, a.y + 4);
    for (const b of roots) if (b !== a) nn = Math.min(nn, Math.hypot(a.x - b.x, a.y - b.y));
    entries.push(a.on ? [a.x, a.y, C / (nn * a.ball[0]), 1] : [a.x, a.y, C / (DEPTHS_DUMP * nn * a.ball[1]), -1]);
  }
  for (const e of (state.depths && state.depths.extend) || []) {
    if (e.links.every((no) => lit.has(no))) entries.push([e.pos[0] / 1000, e.pos[1] / 1000, 10 * C / e.radius, 1]);
  }
  const cells = new Map();                                 // a cell's number -> its entries
  for (const e of entries) {
    const k = (Math.floor(e[1]) + 4) * 10 + Math.floor(e[0]) + 5;
    if (!cells.has(k)) cells.set(k, []);
    cells.get(k).push(e);
  }
  const tiles = [];
  for (let t = 0; t < 80; t++) {
    const list = [];
    for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) for (const e of cells.get(t + dy * 10 + dx) || []) list.push(e[0], e[1], e[2], e[3]);
    tiles.push(Float64Array.from(list));
  }
  return tiles;
}

// The opacity of the Depths' map as a picture, a pixel per DEPTHS_CELL units, made again when a lightroot is lit.
function depthsMask() {
  let key = '', on = 0;
  for (let i = 0; i < state.markers.length; i++) {
    if (state.markers[i].type !== 'lightroot') continue;
    if (state.states[i] === '1') { on++; key += '1'; } else key += '0';
  }
  const grid = icon('LoadingGrid_00~s');
  key += grid ? 'g' : '-';
  if (key === depths.key) return;
  depths.key = key;
  depths.version++;
  dropSprites(depths.covers);
  depths.grid = null;
  if (grid) {
    const c = depths.grid = document.createElement('canvas');
    c.width = c.height = grid.width;
    const g = c.getContext('2d');
    g.fillStyle = 'rgb(33, 110, 207)';
    g.fillRect(0, 0, c.width, c.height);
    g.globalCompositeOperation = 'destination-in';
    g.drawImage(grid, 0, 0);
  }
  // With none lit the formula gives nothing anywhere (P = 0, and B alone stays under the threshold).
  if (!on) { depths.state = 'none'; depths.mask = null; depths.share = 0; return; }
  const tiles = depthsTables();
  const W = COLS * SECTION / DEPTHS_CELL, H = ROWS * SECTION / DEPTHS_CELL;
  const c = depths.mask || (depths.mask = document.createElement('canvas'));
  c.width = W; c.height = H;
  const g = c.getContext('2d'), im = g.createImageData(W, H), d = im.data;
  const clamp = (v) => (v < 0 ? 0 : v > 1 ? 1 : v);
  let whole = true, sum = 0, inside = 0;
  // The app's map is wider than the game's 10 x 8 tiles, which have no mask past them: there the mask's value at
  // the nearest place of the map's edge is used (with every lightroot lit the whole of the game's map shows, and so
  // does the app's).
  const half = DEPTHS_CELL / 2000, within = (v, m) => Math.max(-m + half, Math.min(m - half, v));
  for (let j = 0; j < H; j++) {
    const y0 = (Z0 + (j + 0.5) * DEPTHS_CELL) / 1000, y = within(y0, 4);
    const by = clamp((Math.abs(y) - 3.3) / 0.7);
    const row = (Math.floor(y) + 4) * 10;
    for (let i = 0; i < W; i++) {
      const x0 = (X0 + (i + 0.5) * DEPTHS_CELL) / 1000, x = within(x0, 5);
      const t = tiles[row + Math.floor(x) + 5];
      let P = 0, N = 0;
      for (let k = 0; k < t.length; k += 4) {
        const dx = x - t[k], dy = y - t[k + 1], e = t[k + 2] * Math.sqrt(dx * dx + dy * dy);
        if (e > 20) continue;                              // past that it adds under 0.000000003
        const v = DEPTHS_K * Math.exp(-e);
        if (t[k + 3] >= 0.5) P += v; else N -= v;
      }
      const bx = clamp((Math.abs(x) - 4.3) / 0.7);
      const B = Math.min(0.5, 0.5 * Math.hypot(bx, by));
      const a = Math.round(255 * clamp(3 * (clamp(P + B - 0.5) - N * N)));
      if (a < 255) whole = false;
      if (Math.abs(x0) < 5 && Math.abs(y0) < 4) { sum += a; inside++; }
      d[(j * W + i) * 4 + 3] = a;
    }
  }
  // 'all': the whole map shows, so no cover is drawn at all.
  depths.state = whole ? 'all' : 'some';
  depths.share = whole ? 1 : sum / (255 * Math.max(1, inside));
  if (whole) { depths.mask = null; return; }
  g.putImageData(im, 0, 0);
  depths.alpha = d;
}

// The grid over what is not revealed, a picture per map section: the grid, with the revealed part cut out of it.
// null for a section that shows whole.
function depthsCover(c, r) {
  const id = c + r * COLS;
  if (depths.covers.has(id)) return depths.covers.get(id);
  const n = SECTION / DEPTHS_CELL, W = COLS * n;
  let whole = depths.state === 'some';
  if (whole) {
    const d = depths.alpha;
    for (let j = 0; j < n && whole; j++) for (let i = 0; i < n; i++) if (d[((r * n + j) * W + c * n + i) * 4 + 3] < 255) { whole = false; break; }
  }
  let cv = null;
  if (!whole) {
    // (with DEPTHS_MARGIN more pixels all round, as the picture runs on into the next sections: so that it is smoothed
    // across their border, on which no line shows)
    const G = DEPTHS_MARGIN, S = DEPTHS_COVER;
    cv = document.createElement('canvas');
    cv.width = cv.height = S + 2 * G;
    const g = cv.getContext('2d');
    g.fillStyle = 'rgb(0, 34, 50)';
    g.fillRect(0, 0, cv.width, cv.height);
    if (depths.grid) {
      g.globalCompositeOperation = 'lighter';
      for (const y of [G - S, G, G + S]) for (const x of [G - S, G, G + S]) g.drawImage(depths.grid, x, y, S, S);
    }
    if (depths.state === 'some') {
      // The mask's pixels of this section and two more all round: past the margin, so that the cut runs on there too.
      const k = S / n;
      g.globalCompositeOperation = 'destination-out';
      g.drawImage(depths.mask, c * n - 2, r * n - 2, n + 4, n + 4, G - 2 * k, G - 2 * k, S + 4 * k, S + 4 * k);
    }
  }
  depths.covers.set(id, cv);
  return cv;
}

function drawDepthsCover(c0, c1, r0, r1) {
  depthsMask();
  if (depths.state === 'all') return;
  for (let r = r0; r <= r1; r++) {
    for (let c = c0; c <= c1; c++) {
      const cv = depthsCover(c, r);
      if (!cv) continue;
      // The covers are see-through where the map fades in, so nothing may be drawn twice: each runs from its corner to the
      // next one's, the same number for both. (Until 2026-12-21 both were rounded to whole pixels, so the edge of what is
      // revealed shook by up to half a pixel against the map while the map moved.)
      const [sx, sy] = toScreen(X0 + c * SECTION, Z0 + r * SECTION), [ex, ey] = toScreen(X0 + (c + 1) * SECTION, Z0 + (r + 1) * SECTION);
      GLR.mapCover(GLR.pictureTexture(cv, depths.version), sx, sy, ex, ey, DEPTHS_MARGIN / (DEPTHS_COVER + 2 * DEPTHS_MARGIN));
    }
  }
}

// The geoglyph drawings exactly as the game's layout draws them: the pane's colour (linear (255, 252, 198)) and its
// Zoom alpha (80 / 255) over the texture's alpha, blended in linear light.
function drawGeoglyphsGL() {
  const part = PARTS && PARTS.PaMapIconDragonTears_00;
  if (!part || (state.solo ? state.solo !== 'tears' : !state.enabled.tears)) return;
  const pane = part.layers.find((l) => l.name === 'P_Geoglyph_00');
  const zoom = part.states.Zoom || [];
  const level = mapLevel();
  const z = zoom[Math.min(level, zoom.length - 1)];
  const alpha = (pane ? pane.alpha : 1) * (z && z.P_Geoglyph_00 && z.P_Geoglyph_00.alpha_mul != null ? z.P_Geoglyph_00.alpha_mul : 1);
  if (alpha <= 0) return;
  const col = pane ? pane.color : [255, 252, 198, 255];
  const tint = [col[0] / 255, col[1] / 255, col[2] / 255, col[3] / 255];
  for (const [m] of visibleMarkers()) {
    const g = m.glyph;
    if (!g) continue;
    const e = GLR.iconTexture(g.tex);
    if (!e) continue;
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    const size = GLYPH_TEX / (g.scale ? g.scale[level === 2 ? 0 : 1] : 1.28) * iconScale();
    GLR.picture(e, x + (-0.5 - g.a) * size, y + (-0.5 - g.b) * size, size, size,
                { alpha, tint, angle: (g.rot || 0) * Math.PI / 180, cx: x, cy: y });
  }
}

// The places' names (markers.js labelLook), each where its place comes, to the fraction of a pixel. A zoom that brings many into
// view makes their pictures over a few frames: 70 of them in one held up a 4K window for 100 ms (2026-12-22).
// A frame spends twice TILE_UPLOAD_MS on them and the tiles together, the tiles first. Until a name's own is made, the picture
// it had at another size is shown at this one.
const LABEL_EDGE = [...LABEL.shadow.map((v) => v / 255), 0];
let labelFrame = 0;
function drawLabelsGL(w, h) {
  if (state.solo ? state.solo !== 'location' : !state.enabled.location) return;
  const most = 2 * TILE_UPLOAD_MS[fpsPref === 'max' ? 'max' : '30'] - tileUploads.ms;
  let ms = 0, made = 0, waiting = false;
  labelFrame++;
  for (const [, e, px, pz] of layoutLabels(iconScale())) {
    const [x, y] = toScreen(px, pz);
    if (x + e.box[2] < 0 || x + e.box[0] > w || y + e.box[3] < 0 || y + e.box[1] > h) continue;
    if (!e.picture && (!made || ms < most)) {
      const t0 = performance.now();
      labelPicture(e);
      ms += performance.now() - t0;
      made++;
    }
    const own = !!e.picture, p = own ? e : e.was;
    if (!own) waiting = true;
    if (!p || !p.picture) continue;
    p.drawn = labelFrame;
    const per = own ? p.per : p.per * p.k / e.k;           // (its texels a CSS pixel as shown)
    for (const l of p.lines) GLR.nameLine(p.picture, x + l.left / per, y + l.top / per, l.row, l.w, l.h, per, l.color, LABEL_EDGE);
  }
  if (waiting) draw();
  if (labelTexels <= LABEL_TEXELS) return;
  for (const e of labelLooks.values()) for (const p of [e, e.was]) if (p && p.drawn !== labelFrame) dropLabelPicture(p);
}

// Every icon: those of one look together, picture by picture, so each texture is bound once for all of them; done
// ones under the rest; the hovered one last, whole, above everything.
// Each marker's look (markerSpec) and the key its group is drawn under, kept on the marker until what they depend on
// changes: its state, done or not, the icons' size, or the pictures (specGen, counted up as pictures arrive). Only the
// time is set again each frame, for the animations.
let specGen = 0;
function markerLook(m, done, st, k, time) {
  // (a pin being placed changes look each frame: its In and Sp frames, markers.js pinFrames; a kind shown on every
  // layer changes with the layer shown: otherLayer)
  const sig = `${specGen}|${done ? 1 : 0}|${st}|${k}|${otherLayer(m) ? 1 : 0}` +
              (TYPES[m.type].pinPart ? `|${m.pin}` + (pinPlaced.size ? JSON.stringify(pinFrames(m)) : '') : '');
  let c = m._look;
  if (!c || c.sig !== sig) {
    const spec = markerSpec(m, done, st, k, time);
    if (!spec) return null;                    // (no icon: a kind drawn elsewhere, a place without one)
    c = m._look = { sig, spec, key: `${spec.part}|${spec.key}|${spec.px}` };
  }
  if (c.spec.opts) c.spec.opts.time = time + (c.spec.phase || 0);     // (a pin's loop from its own frame: pinPhase)
  return c;
}

// The icons kept as pictures (gl.js iconPicture says which and why), one for each look (markerSpec's key) at the size it was
// last drawn in. While the window's height is dragged the icons have a new size every frame, and the pictures of all five
// kinds took 19 ms of each (2026-12-22): one a frame is made anew, the one made longest ago, and the other looks show the one
// they have, stretched, until their turn comes.
const markerPictures = new Map();         // key -> {e, px, dpr, n: its number, counting every picture made}
let picturesMade = 0, pictureTurn = null; // (the one to make anew in this frame: nextPicture, drawMarkersGL)
const pictureFits = (p, spec) => p.px === spec.px && p.dpr === devicePixelRatio;
function nextPicture(specs) {
  let next = null;
  for (const spec of specs) {
    const p = markerPictures.get(spec.key);
    if (p && !pictureFits(p, spec) && (!next || p.n < next.n)) next = p;
  }
  return next;
}
function markerPicture(spec) {
  const had = markerPictures.get(spec.key);
  if (had && pictureFits(had, spec)) return had;
  if (had && had !== pictureTurn) { draw(); return had; }
  const e = drawnPicture(spec);
  if (!e) return had;                     // (its files are still loading: asked again as they arrive, images.js iconsArrived)
  if (had) toRelease.push(had.e);
  const p = { e, px: spec.px, dpr: devicePixelRatio, n: ++picturesMade };
  markerPictures.set(spec.key, p);
  return p;
}
function drawnPicture(spec) {
  if (spec.sprite) {
    const sp = spec.sprite(GLR.ICON_FINER);
    if (!sp) return null;
    const left = -sp.half, right = left + sp.c.width / (devicePixelRatio * GLR.ICON_FINER);
    const e = GLR.iconPicture([left, left, right, right],
                              (x, y) => GLR.picture(GLR.pictureTexture(sp.c), x + left, y + left, right - left, right - left));
    GLR.release(sp.c);
    return e;
  }
  const items = partLayers(spec.part, spec.px, spec.opts, spec.key);
  if (!items.length || items.waits) return null;
  const box = [Math.min(...items.map((it) => it.dx)), Math.min(...items.map((it) => it.dy)),
               Math.max(...items.map((it) => it.dx + it.q.w)), Math.max(...items.map((it) => it.dy + it.q.h))];
  return GLR.iconPicture(box, (x, y) => { for (const it of items) GLR.emit(it.q, x + it.dx, y + it.dy, 0, 0, 0); });
}
// These icons' places ([x, y, x, y ...]) with a look's picture at each; false while it has none.
function drawPictures(spec, at) {
  const p = markerPicture(spec);
  if (p) for (let i = 0; i < at.length; i += 2) GLR.iconAt(p.e, at[i], at[i + 1], spec.px / p.px);
  return !!p;
}

function drawMarkersGL(w, h, time) {
  const k = iconScale();
  const groups = new Map();
  let hovered = null;
  // Stamps under everything, as the game draws them (one on a shrine is hidden by it), then done ones, then the rest.
  const list = drawingOrder(visibleMarkers());
  for (const [m, done, st, i] of list) {
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    const s = iconSize(m.type);
    if (x < -s || y < -s || x > w + s || y > h + s) continue;
    if (i === state.selected) { hovered = [m, done, st, x, y]; continue; }
    const look = markerLook(m, done, st, k, time);
    if (!look) continue;
    const { spec, key } = look;
    let g = groups.get(key);
    if (!g) { g = { spec, at: [] }; groups.set(key, g); }
    g.at.push(x, y);
  }
  const looks = Array.from(groups.values(), (g) => g.spec);
  const over = hovered && markerSpec(hovered[0], hovered[1], hovered[2], k, time, 1, true);
  if (over) looks.push(over);
  pictureTurn = nextPicture(looks);
  const drawParts = (spec, at) => {
    for (const it of partLayers(spec.part, spec.px, spec.opts, spec.key)) {
      if (it.cone) continue;
      for (let i = 0; i < at.length; i += 2) GLR.emit(it.q, at[i] + it.dx, at[i + 1] + it.dy, 0, 0, 0);
    }
  };
  for (const { spec, at } of groups.values()) {
    if (spec.sprite || spec.crisp) {
      if (!drawPictures(spec, at)) continue;       // (still loading: no check mark beside nothing)
    } else drawParts(spec, at);
    // (the check marks of done icons go with them, as the ones inside the game's own icons do, so an icon of another look that
    // covers one covers its mark: drawn last, over every icon, a found gem's stood on the portrait that lay on the gem: the
    // player, 2026-12-25)
    if (spec.check) drawParts(spec.check, at);
  }
  if (over) {
    const x = hovered[3], y = hovered[4], c = over.check;
    if (over.sprite || over.crisp) {
      if (!drawPictures(over, [x, y])) return;
    } else drawPartGL(over.part, x, y, over.px, over.opts, over.key);
    if (c) drawPartGL(c.part, x, y, c.px, c.opts, c.key);
  }
}
