// The game's icon pictures and layout parts (icon_parts.json): loading them and drawing a part's frame.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- images

const images = new Map();     // icon name -> {img, ok}
// Each kind's legend picture, drawn once (fitIcon draws it at 240 x 240 and reads every pixel back): the legend is rebuilt
// at every progress or live change, and drawing all of them again took 64 ms each time (measured in the page, 2026-11-17),
// a hitch several times a minute while playing. Drawn again when a picture or the fonts arrive (iconsArrived, main; legendIcon).
const legendCanvases = new Map();
const tinted = new Map();

// Pictures are drawn as the game's standard layout shader draws them: colour = lerp(black, white, texel) x vertex
// colour, alpha = lerp(black.a, white.a, texel.a) x vertex alpha (the pane's), no exponent. (The exponent some of the
// game's layout programs apply, pow(alpha x a, b), is its AlphaBoost user shader, bgsh/AlphaBoost_00.glsl in the
// layout archive, with a and b from the material's extended user data; the map icons' materials do not use it.)

let arrivedTimer = 0;
function iconsArrived() {
  if (typeof partCache !== 'undefined') clearPartCache();
  legendCanvases.clear();
  if (typeof stampBoxIcons !== 'undefined') stampBoxIcons.clear();
  if (typeof staminaPicturesArrived === 'function') staminaPicturesArrived();
  clearTimeout(arrivedTimer);
  arrivedTimer = setTimeout(() => { if (state.markers.length && typeof renderFilters === 'function') renderFilters(); }, 150);
  draw();
}

function icon(name) {
  let im = images.get(name);
  if (!im) {
    im = { img: new Image(), ok: false };
    // Pictures drawn from it so far (tinted copies, cached icons, the legend) were drawn without it: redone.
    im.img.onload = () => { im.ok = true; dropSprites(tinted); iconsArrived(); };
    im.img.src = `/assets/icons/${encodeURIComponent(name)}.png`;
    images.set(name, im);
  }
  return im.ok ? im.img : null;
}

// Colour as the game's UI does it: material colours are linear values and the picture is written out in sRGB, so
// (110, 90, 35), the place names' colour, shows as (176, 159, 104), as measured on the game's own map.
const SRGB = new Uint8ClampedArray(4096);           // linear 0..1 in 1/4095 steps -> sRGB byte
for (let i = 0; i < 4096; i++) {
  const l = i / 4095;
  SRGB[i] = Math.round(255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055));
}
const LINEAR = new Float32Array(256);               // sRGB byte -> linear 0..1
for (let i = 0; i < 256; i++) {
  const s = i / 255;
  LINEAR[i] = s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
}
const toSRGB = (l) => SRGB[Math.max(0, Math.min(4095, Math.round(l * 4095)))];

// A texture through a material, as the layout shader does it: lerp(black, white, texel) per channel, alpha too, in
// linear light. Colour textures ('~w', sRGB) are linearised first; masks ('~s') read white with their value as alpha;
// '~r' textures (the cloud noise) are linear values.
// alpha: the layer's alpha (pane and animation), multiplied into the picture's.
function tintMul(name, white, black = [0, 0, 0, 0], alpha = 1) {
  alpha = Math.round(Math.min(1, alpha) * 512) / 512;
  const key = `${name}|${white}|${black}|${alpha}`;
  let c = tinted.get(key);
  if (c) return c;
  const img = icon(name);
  if (!img) return null;
  c = document.createElement('canvas');
  c.width = img.width;
  c.height = img.height;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(img, 0, 0);
  const im = g.getImageData(0, 0, c.width, c.height), d = im.data;
  const srgbTex = name.endsWith('~w');
  const w = white.map((v) => v / 255), b = black.map((v) => v / 255);
  for (let i = 0; i < d.length; i += 4) {
    for (let k = 0; k < 3; k++) {
      const t = srgbTex ? LINEAR[d[i + k]] : d[i + k] / 255;
      d[i + k] = toSRGB(b[k] + (w[k] - b[k]) * t);
    }
    d[i + 3] = Math.round(255 * Math.min(1, (b[3] + (w[3] - b[3]) * (d[i + 3] / 255)) * alpha));
  }
  g.putImageData(im, 0, 0);
  if (tinted.size > 600) dropSprites(tinted);
  tinted.set(key, c);
  return c;
}

// Curve value at a frame: hermite keys [frame, value, slope] (a jump is two keys on one frame).
function curveAt(keys, f) {
  if (f <= keys[0][0]) return keys[0][1];
  for (let i = 0; i + 1 < keys.length; i++) {
    const a = keys[i], b = keys[i + 1];
    if (a[0] <= f && f < b[0]) {
      const span = b[0] - a[0], s = (f - a[0]) / span;
      const h00 = 2 * s ** 3 - 3 * s ** 2 + 1, h10 = s ** 3 - 2 * s ** 2 + s;
      const h01 = -2 * s ** 3 + 3 * s ** 2, h11 = s ** 3 - s ** 2;
      return h00 * a[1] + h10 * span * a[2] + h01 * b[1] + h11 * span * b[2];
    }
  }
  return keys[keys.length - 1][1];
}

// Layout animations are authored at TotK's 30 frames a second.
const UI_FPS = 30;

// One layer's look: the layout's values, then the state frames, the options and the part's loop at `loopFrame`.
function layerLook(part, layer, opts, loopFrame) {
  const L = { color: layer.color.slice(), black: layer.black, alpha: layer.alpha, tex: layer.tex,
              x: layer.x, y: layer.y, w: layer.w, h: layer.h, srt: layer.noise ? layer.noise.srt.slice() : null,
              // Each texture's SRT (translate x, y, rotate, scale x, y), for the WebGL drawing (gl.js).
              srts: layer.mat ? layer.mat.srt.map((x) => x.slice()) : null };
  const vis = {}, moves = [];
  // Applied in the order the game's map plays them: the state picks (Type, Pattern, Color, ...) first, then In, which
  // the map plays as an icon appears and which wins where they disagree (the temple entrances' Color frames hide
  // their emblem's glows, their In frames show them, and the game's map shows them), then Select.
  const order = (a) => (a === 'Select' ? 2 : a === 'In' ? 1 : 0);
  const states = Object.entries(opts.frames || {}).sort((x, y) => order(x[0]) - order(y[0]));
  for (const [anim, f] of states) {
    const ch = part.states[anim] && part.states[anim][f] && part.states[anim][f][layer.name];
    if (!ch) continue;
    if (ch.vis) Object.assign(vis, ch.vis);
    if (ch.color) ch.color.forEach((v, i) => { if (v != null) L.color[i] = v; });
    if (ch.alpha !== undefined) L.alpha = ch.alpha;
    if (ch.alpha_mul !== undefined) L.alpha *= ch.alpha_mul;
    if (ch.tex) L.tex = ch.tex;
    if (ch.black) { L.black = L.black.slice(); ch.black.forEach((v, i) => { if (v != null) L.black[i] = v; }); }
    if (ch.tsrt && L.srts) {
      for (const [i, vals] of Object.entries(ch.tsrt)) {
        if (L.srts[i]) vals.forEach((v, k) => { if (v != null) L.srts[i][k] = v; });
      }
    }
    moves.push({ dx: ch.x !== undefined ? ch.x - layer.x : 0, dy: ch.y !== undefined ? ch.y - layer.y : 0,
                 fw: ch.w !== undefined && layer.w ? ch.w / layer.w : 1, fh: ch.h !== undefined && layer.h ? ch.h / layer.h : 1 });
  }
  // Several states can place the same picture (a Korok's Type picks the wider x2 picture and moves it off centre,
  // Select scales the whole icon by 1.6): sizes multiply, and each offset grows with the other states' scaling. Taking
  // the last state's values instead squashed the hovered x2 into the plain Korok's square.
  for (const m of moves) {
    const others = moves.filter((o) => o !== m);
    L.x += m.dx * others.reduce((s, o) => s * o.fw, 1);
    L.y += m.dy * others.reduce((s, o) => s * o.fh, 1);
    L.w *= m.fw;
    L.h *= m.fh;
  }
  // Shown when the picture and every pane above it are: each as the layout has it unless an animation switched it.
  L.visible = layer.panes.every((p, i) => (p in vis ? vis[p] : layer.shown[i]));
  if (opts.show && opts.show.includes(layer.name)) L.visible = true;
  if (opts.hide && opts.hide.includes(layer.name)) L.visible = false;
  if (opts.tex && opts.tex[layer.name]) L.tex = opts.tex[layer.name];
  if (opts.plain && opts.plain.includes(layer.name)) { L.color = [255, 255, 255, L.color[3]]; L.black = [0, 0, 0, 0]; }
  const curves = part.loop.curves[layer.name];
  if (curves && part.loop.length) {
    const f = loopFrame % part.loop.length;
    // A pane-alpha curve replaces the pane's own alpha (the exported alpha, as the map icons' parent panes are all
    // 255); state changes multiplied into it stay.
    if (curves.alpha) L.alpha = curveAt(curves.alpha, f) * (layer.alpha ? L.alpha / layer.alpha : 1);
    for (let i = 0; i < 4; i++) if (curves[`color${i}`]) L.color[i] = Math.round(curveAt(curves[`color${i}`], f));
    for (let i = 0; i < 5; i++) if (curves[`srt${i}`] && L.srt) L.srt[i] = curveAt(curves[`srt${i}`], f);
    if (L.srts) {
      for (let t = 0; t < L.srts.length; t++) {
        for (let i = 0; i < 5; i++) if (curves[`tsrt${t}_${i}`]) L.srts[t][i] = curveAt(curves[`tsrt${t}_${i}`], f);
      }
    }
    for (let i = 0; i < 4; i++) {
      if (curves[`black${i}`]) { if (L.black === layer.black) L.black = L.black.slice(); L.black[i] = Math.round(curveAt(curves[`black${i}`], f)); }
    }
    // A pane growing in the loop (the beam rings that pulse round a quest, the Attention rings): about the centre.
    if (curves.sx) { const k = curveAt(curves.sx, f); L.w *= k; L.x *= k; }
    if (curves.sy) { const k = curveAt(curves.sy, f); L.h *= k; L.y *= k; }
  }
  // The material colour's alpha is applied in tintMul, with the texture's.
  // The map's own fading (collectibles not yet found, other layers) is not the game's: applied when drawing.
  L.fade = opts.alpha == null ? 1 : opts.alpha;
  return L;
}

// A noise layer (two textures, one TEV stage: colour Replace, alpha Modulate): its colour is the material colour
// times the second texture (the grey cloud Kumo64, opaque), scrolled by its texture transform and projected over
// the picture; its shape is the first texture's alpha.
// The cloud texture scrolls slowly (5 texture lengths per 400 frames), so each noise picture is refreshed 10 times a
// second into a canvas kept per layer, look and size; the flashes and pulses around it keep the game's 30.
const NOISE_FPS = 10;
const noiseCache = new Map();

function noiseCanvas(L, layer, wpx, hpx, key, time) {
  // The shape carries the alpha (material alpha x shape x layer alpha); the cloud the colour.
  const shape = tintMul(L.tex, [255, 255, 255, L.color[3]], [0, 0, 0, L.black[3]], L.alpha);
  const noise = tintMul(layer.noise.tex, [...L.color.slice(0, 3), 255], [...L.black.slice(0, 3), 255]);
  if (!shape || !noise || wpx < 1 || hpx < 1) return null;
  const tick = Math.floor(time * NOISE_FPS);
  frameAnimated = true;
  let e = noiseCache.get(key);
  if (!e) {
    const c = document.createElement('canvas');
    c.width = Math.ceil(wpx);
    c.height = Math.ceil(hpx);
    e = { c, tick: -1 };
    if (noiseCache.size > 400) dropSprites(noiseCache);
    noiseCache.set(key, e);
  }
  if (e.tick === tick) return e.c;
  e.tick = tick;
  const c = e.c, g = c.getContext('2d');
  const [tx, ty, , sx, sy] = L.srt;
  const pat = g.createPattern(noise, 'repeat');
  // Texture coordinates over the picture are (u, v) in 0..1, transformed to u * sx + tx, v * sy + ty.
  pat.setTransform(new DOMMatrix([c.width / (noise.width * sx), 0, 0, c.height / (noise.height * sy),
                                  -tx * c.width / sx, -ty * c.height / sy]));
  g.globalCompositeOperation = 'copy';
  g.fillStyle = pat;
  g.fillRect(0, 0, c.width, c.height);
  g.globalCompositeOperation = 'destination-in';
  g.drawImage(shape, 0, 0, c.width, c.height);
  return c;
}

// The view cone (P_Light_00, blend "light": Add, DestColor, SrcAlpha) is its material as the layout says: the texture
// reads as white with its value as alpha (the game's texture view swizzle 1, 1, 1, R), so the blend gives
// dest x (1 + alpha), alpha = the texture's x the pane's 200/255 x any fade, in linear light: the game draws the map into
// a floating-point linear target (r11g11b10f) and encodes it to sRGB at the end. Checked on a frame of the game's own
// map taken with the recomp's frame dump (2026-11-15, docs/RESEARCH.md 'The map's view cone'): over about 40,000 fan pixels away
// from Link's icon the formula with the layout's 0.7843 is within rms 1.08 levels of the game's picture (a free fit
// gives 0.794). The WebGL renderer blends it directly (gl.js 'light'); the 2D canvas, which draws on the map's own
// canvas, applies it to the pixels under the cone (coneLight).
const coneScratch = document.createElement('canvas');
function coneLight(g, img, alpha, x0, y0, wpx, hpx) {
  // The quad's box on the canvas, in device pixels (g's transform includes the part's turn and the device scale).
  const m = g.getTransform(), cw = g.canvas.width, ch = g.canvas.height;
  const xs = [], ys = [];
  for (const [x, y] of [[x0, y0], [x0 + wpx, y0], [x0, y0 + hpx], [x0 + wpx, y0 + hpx]]) {
    xs.push(m.a * x + m.c * y + m.e);
    ys.push(m.b * x + m.d * y + m.f);
  }
  const bx = Math.max(0, Math.floor(Math.min(...xs))), by = Math.max(0, Math.floor(Math.min(...ys)));
  const bw = Math.min(cw, Math.ceil(Math.max(...xs))) - bx, bh = Math.min(ch, Math.ceil(Math.max(...ys))) - by;
  if (bw <= 0 || bh <= 0) return;
  // The cone's alpha per pixel: the texture drawn with the same transform into a scratch canvas of the box's size.
  coneScratch.width = bw;
  coneScratch.height = bh;
  const s = coneScratch.getContext('2d', { willReadFrequently: true });
  s.setTransform(m.a, m.b, m.c, m.d, m.e - bx, m.f - by);
  s.drawImage(img, x0, y0, wpx, hpx);
  const a = s.getImageData(0, 0, bw, bh).data;
  const im = g.getImageData(bx, by, bw, bh), d = im.data;
  for (let i = 0; i < d.length; i += 4) {
    if (!a[i + 3]) continue;
    const k = 1 + alpha * a[i + 3] / 255;
    for (let c = 0; c < 3; c++) {
      const l = Math.min(1, LINEAR[d[i + c]] * k);
      d[i + c] = Math.round(255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055));
    }
  }
  g.putImageData(im, bx, by);
}

// Draws one layer on g (origin at the part's centre, `px` screen pixels per layout pixel) with its material's blend:
// "normal" source-alpha over, "add" source x alpha added, "light" (Add, DestColor, SrcAlpha: the view cone) the
// destination times (1 + alpha) in linear light (coneLight).
function drawLayer(g, L, layer, px, noiseKey = '', time = 0) {
  if (!L.visible || L.alpha <= 0.002) return;
  const wpx = L.w * px, hpx = L.h * px, x0 = (L.x - L.w / 2) * px, y0 = (-L.y - L.h / 2) * px;
  let img;
  if (layer.blend === 'light') {
    img = icon(L.tex);
    if (img) coneLight(g, img, L.alpha * L.fade, x0, y0, wpx, hpx);
    return;
  }
  img = layer.noise
    ? noiseCanvas(L, layer, wpx * devicePixelRatio, hpx * devicePixelRatio, `${noiseKey}|${layer.name}|${Math.round(px * 100)}`, time)
    : tintMul(L.tex, L.color, L.black, L.alpha);
  if (!img) return;
  g.globalCompositeOperation = layer.blend === 'add' ? 'lighter' : 'source-over';
  g.globalAlpha = L.fade;     // the layer's own alpha is in the picture already
  g.drawImage(img, x0, y0, wpx, hpx);
}

// Draws a layout part straight onto ctx, centred at (x, y). opts: frames {anim: frame}, hide/show [layer names],
// tex {layer: texture}, alpha, time (s), and turns {pane name: radians} for the layers under a pane the game turns
// (the player's arrow under N_PlayerRotate_00, his view cone under P_Light_00).
function drawPart(name, x, y, px, opts) {
  if (ctx === overlay.getContext('2d')) { drawPartGL(name, x, y, px, opts); return; }
  const part = PARTS && PARTS[name];
  if (!part) return;
  const loopFrame = (opts.time || 0) * UI_FPS;
  // (the look's own key for a noise layer's kept picture, as drawPartCached's: without one every look of a part shared
  // the first one drawn, and the Stamp Box's six pins all had the red pin's glow, 2026-12-18; so would two pins' cards)
  const look = `${name}|${JSON.stringify(opts.frames || {})}|${(opts.hide || []).join()}|${(opts.show || []).join()}`;
  for (const layer of part.layers) {
    const L = layerLook(part, layer, opts, loopFrame);
    if (!L.visible) continue;
    ctx.save();
    ctx.translate(x, y);
    for (const [pane, angle] of Object.entries(opts.turns || {})) {
      if (angle != null && layer.panes.includes(pane)) ctx.rotate(angle);
    }
    drawLayer(ctx, L, layer, px, look, opts.time || 0);
    ctx.restore();
  }
}

// Markers: the same part in the same state looks the same everywhere, so it is drawn once per look, size and
// animation frame, in runs of consecutive layers that share a blend (normal, add), and each run is copied onto the
// map with that blend. Parts without a loop are drawn once for good.
const partCache = new Map();

// Two groups per part, normal layers then added ones, so a marker costs two copies; the added glows end up above
// the normal pictures they sit between in the layout, which on these icons are the emblem and frame they surround.
function partRuns(part) {
  if (!part.runs) {
    // (a 'sub' layer, the map pin's darkening pulse, has no 2D canvas operation: left out here, drawn by gl.js only)
    const normal = part.layers.filter((l) => l.blend !== 'add' && l.blend !== 'sub'), add = part.layers.filter((l) => l.blend === 'add');
    part.runs = [{ blend: 'normal', layers: normal }, { blend: 'add', layers: add }].filter((r) => r.layers.length);
    // Big enough for every state: the Korok's x2 picture (Type frame 1) is larger and off centre.
    // States combine (see layerLook), so the reach is each animation's largest offset and growth taken together.
    let r = 0;
    for (const l of part.layers) {
      let dx = 0, dy = 0, fw = 1, fh = 1;
      for (const frames of Object.values(part.states)) {
        let ax = 0, ay = 0, aw = 1, ah = 1;
        for (const f of frames) {
          const ch = f[l.name];
          if (!ch) continue;
          if (ch.x !== undefined) ax = Math.max(ax, Math.abs(ch.x - l.x));
          if (ch.y !== undefined) ay = Math.max(ay, Math.abs(ch.y - l.y));
          if (ch.w !== undefined && l.w) aw = Math.max(aw, ch.w / l.w);
          if (ch.h !== undefined && l.h) ah = Math.max(ah, ch.h / l.h);
        }
        dx += ax; dy += ay; fw *= aw; fh *= ah;
      }
      // The loop's growth too (the pulsing rings).
      const lc = part.loop.curves[l.name];
      if (lc && lc.sx) fw *= Math.max(1, ...lc.sx.map((k) => k[1]));
      if (lc && lc.sy) fh *= Math.max(1, ...lc.sy.map((k) => k[1]));
      r = Math.max(r, Math.abs(l.x) + dx * fw + l.w * fw / 2, Math.abs(l.y) + dy * fh + l.h * fh / 2);
    }
    part.radius = r;
  }
  return part.runs;
}

// The added layers of a look, summed as the game's GPU sums them: in linear light (its render target is sRGB). Each
// layer is drawn alone, turned into linear light x alpha, and added up; the total goes back to sRGB once, as an
// opaque picture that 'lighter' then adds to the map. Summing in sRGB instead makes stacked glows (a hovered
// shrine has ten) far too bright: three glows of 0.1 make 1.05 there, 0.56 in linear light.
// 'lighter' then adds in sRGB, though, where a faint glow counts for far more than in linear light (linear 0.003 is 10
// levels in sRGB): what is added is the glow's step up, in linear light, from what lies under it: the part's own
// pictures where they are (under, the normal run's canvas), else a typical map colour, ADD_BASE (not measured: a
// mid brown of the map's land, picked by eye; it only shades the faint edge of a glow over empty canvas).
const addScratch = document.createElement('canvas');
const ADD_BASE = [72, 58, 18];

function addLinear(run, part, opts, frame, px, look, half, under) {
  const out = run.c, W = out.width, H = out.height;
  if (addScratch.width !== W || addScratch.height !== H) { addScratch.width = W; addScratch.height = H; }
  const g = addScratch.getContext('2d', { willReadFrequently: true });
  const sum = new Float32Array(W * H * 3);
  for (const layer of run.layers) {
    const L = layerLook(part, layer, opts, frame);
    if (!L.visible || L.alpha <= 0.002) continue;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.globalCompositeOperation = 'source-over';
    g.globalAlpha = 1;
    g.clearRect(0, 0, W, H);
    g.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, half * devicePixelRatio, half * devicePixelRatio);
    // Drawn as a plain picture here: drawLayer's 'lighter' on an empty canvas is the same.
    drawLayer(g, L, layer, px, look, opts.time || 0);
    const d = g.getImageData(0, 0, W, H).data;
    for (let i = 0, k = 0; i < d.length; i += 4, k += 3) {
      const a = d[i + 3];
      if (!a) continue;
      const af = a / 255;
      sum[k] += LINEAR[d[i]] * af;
      sum[k + 1] += LINEAR[d[i + 1]] * af;
      sum[k + 2] += LINEAR[d[i + 2]] * af;
    }
  }
  const og = out.getContext('2d');
  og.setTransform(1, 0, 0, 1, 0, 0);
  const im = og.createImageData(W, H), o = im.data;
  // The part's normal pictures, drawn again on a canvas kept in memory: reading back the one on the GPU stalls it.
  let u = null;
  if (under) {
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, W, H);
    g.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, half * devicePixelRatio, half * devicePixelRatio);
    for (const layer of under.layers) drawLayer(g, layerLook(part, layer, opts, frame), layer, px, look, opts.time || 0);
    g.globalCompositeOperation = 'source-over';
    g.globalAlpha = 1;
    u = g.getImageData(0, 0, W, H).data;
  }
  for (let i = 0, k = 0; i < o.length; i += 4, k += 3) {
    if (!(sum[k] || sum[k + 1] || sum[k + 2])) continue;
    const ua = u ? u[i + 3] / 255 : 0;
    let add = [0, 0, 0];
    for (let c = 0; c < 3; c++) {
      const base = ua ? Math.round(ADD_BASE[c] + (u[i + c] - ADD_BASE[c]) * ua) : ADD_BASE[c];
      add[c] = toSRGB(Math.min(1, LINEAR[base] + sum[k + c])) - base;
    }
    // Stored as colour over its largest channel with that as alpha: 'lighter' adds colour x alpha, which is the same
    // sum, and on a transparent canvas (the legend) the glow shows instead of a black square.
    const a = Math.max(add[0], add[1], add[2]);
    if (a <= 0) continue;
    for (let c = 0; c < 3; c++) o[i + c] = Math.round(add[c] * 255 / a);
    o[i + 3] = a;
  }
  og.putImageData(im, 0, 0);
}

// The animation loops are long (Dungeon: 1200 frames) but repeat far sooner in what they show (a shrine's flash every
// 30 frames, its hovered glows' scroll every 400): each frame drawn is kept under what its layers look like, so a
// loop is drawn once per look and after that only copied. The frames kept are capped at PART_PIXELS pixels, the
// least recently used let go first.
const PART_PIXELS = 24e6;
let partPixels = 0;

function frameSignature(part, opts, frame, time) {
  let sig = '';
  for (const layer of part.layers) {
    const L = layerLook(part, layer, opts, frame);
    if (!L.visible || L.alpha <= 0.002) { sig += '-|'; continue; }
    sig += `${L.alpha.toFixed(3)},${L.x.toFixed(1)},${L.y.toFixed(1)},${L.w.toFixed(1)},${L.h.toFixed(1)},${L.tex},${L.color}`;
    if (layer.noise) sig += `,${L.srt.map((v) => v.toFixed(3))},${Math.floor(time * NOISE_FPS)}`;
    sig += '|';
  }
  return sig;
}

// Draws a part at (x, y), or with `queue`, adds its pictures to it for the caller's own passes ({c, x, y, s, add}).
function drawPartCached(name, x, y, px, opts, look, queue = null) {
  const part = PARTS && PARTS[name];
  if (!part) return;
  const runs = partRuns(part);
  const animated = part.loop.length > 0;
  const frame = animated ? Math.floor((opts.time || 0) * UI_FPS) % part.loop.length : 0;
  if (animated) frameAnimated = true;
  const key = `${look}|${Math.round(px * 100)}`;
  let entry = partCache.get(key);
  if (!entry) {
    const half = Math.ceil(part.radius * px) + 2;
    entry = { frame: -1, half, size: Math.ceil(half * 2 * devicePixelRatio), frames: new Map(), current: null };
    partCache.set(key, entry);
  }
  if (entry.frame !== frame) {
    // A new frame of the loop (30 times a second at most): drawn only if nothing drawn before looks like it.
    entry.frame = frame;
    const sig = animated ? frameSignature(part, opts, frame, opts.time || 0) : '';
    let canvases = entry.frames.get(sig);
    if (!canvases) {
      canvases = runs.map((run) => {
        const c = document.createElement('canvas');
        c.width = c.height = entry.size;
        return { blend: run.blend, c, layers: run.layers };
      });
      for (const run of canvases) {
        const g = run.c.getContext('2d');
        // (high quality: the browser's default skips texels when a picture is shrunk to less than half its size, which gave
        // the Koroks' small picture stair-stepped edges where the hovered one, larger, was smooth)
        g.imageSmoothingQuality = 'high';
        g.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, entry.half * devicePixelRatio, entry.half * devicePixelRatio);
        if (run.blend === 'add') addLinear(run, part, opts, frame, px, look, entry.half, runs.find((r) => r.blend === 'normal'));
        else for (const layer of run.layers) drawLayer(g, layerLook(part, layer, opts, frame), layer, px, look, opts.time || 0);
      }
      entry.frames.set(sig, canvases);
      partPixels += entry.size * entry.size * canvases.length;
      trimPartCache(key);
    }
    entry.current = canvases;
  }
  // Most recently used last.
  partCache.delete(key);
  partCache.set(key, entry);
  const s = entry.half * 2;
  for (const { blend, c } of entry.current) {
    if (queue) { queue.push({ c, x: x - entry.half, y: y - entry.half, s, add: blend === 'add' }); continue; }
    ctx.globalCompositeOperation = blend === 'add' ? 'lighter' : 'source-over';
    ctx.drawImage(c, x - entry.half, y - entry.half, s, s);
  }
  ctx.globalCompositeOperation = 'source-over';
}

function trimPartCache(keep) {
  for (const [key, e] of partCache) {
    if (partPixels <= PART_PIXELS) break;
    if (key === keep) continue;
    for (const cs of e.frames.values()) partPixels -= e.size * e.size * cs.length;
    dropTextures(e);
    partCache.delete(key);
  }
}

// A picture cache let go of: the textures made from its canvases are freed on the graphics card, once the frame being
// drawn is out (a picture of it may be waiting in the frame's batch: render). The garbage collector frees them only
// when it frees the canvases, and it cannot see how much they hold there (audit 2026-11-17).
const toRelease = [];
function dropTextures(v) {
  if (!v) return;
  if (v instanceof HTMLCanvasElement || v instanceof HTMLImageElement) { toRelease.push(v); return; }
  if (v instanceof Map) { for (const x of v.values()) dropTextures(x); return; }
  if (Array.isArray(v)) { for (const x of v) dropTextures(x); return; }
  if (typeof v === 'object') for (const k of ['c', 'frames', 'current']) if (v[k]) dropTextures(v[k]);
}
function dropSprites(map) {
  dropTextures(map);
  map.clear();
}

function clearPartCache() {
  if (typeof specGen !== 'undefined') specGen++;
  dropSprites(partCache);
  partPixels = 0;
}

function partOf(type, st) {
  const t = TYPES[type];
  return typeof t.part === 'function' ? t.part(st) : t.part;
}
