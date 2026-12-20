// The Link card's stamina wheel: the game's own HUD wheel (PaStaminaGauge_00, exported by iconparts.py with its CURVES)
// drawn as the game draws it, from Link's stamina read live by name (livegame.Live.stamina, the stream's `stamina`,
// and the most he has, vals.maxStamina; 1,000 to a wheel), with what the HUD shows round it: the extra stamina's wheels
// (PaExtraStaminaGauge_00), the red stretch of a falling stamina and the flash when the wheel fills.
//
// Each ring is a picture (Stamina_00 to 02: the thick first wheel, the thinner second and third round it) run through
// the game's shader CircleGaugeThreshold_00, whose source ships in the game's layout archive (bgsh/): it shows the
// ring's picture over an arc of turns that its parameters give, the pictures' __CUS_ user data, which the wheel's
// animations set. The game sets Gauge to the stamina / 10 (a hundredth of a wheel a frame: wheel n fills from frame 100 n
// to 100 n + 100), GaugeMax to the most / 10 (the dark rings behind), IsRecovering to 1 while Link is out of breath (the
// rings turn dark red and pulse, its Loop), and at rest holds GaugeCharge at its last frame (no charge rings, and the
// green rings not capped: the layout's own cap of the first ring at 0.66 of a turn is lifted there).
// Checked against a frame of the game's own HUD (the recomp's frame dump at stamina 1,800 with 3,000 the most:
// docs/RESEARCH.md "Link's stamina"): the first wheel full, the second's arc from 12 o'clock counter-clockwise to 0.80 of
// a turn, the third dark, no cap and no charge.
//
// The rest, from the game's code and files (docs/RESEARCH.md "Link's stamina", 2026-12-19):
// - The extra stamina food and elixirs give (PlayerStatus.ExtraStamina, beyond the most) has yellow wheels of 1,000 of
//   their own: the game's code sets their Gauge to min(extra, 2,000) / 10 (0x20eab54 in 1.4.3), so two at most. The HUD
//   puts them at a pane of its own layout, 60 layout pixels left of the main wheel's centre while that wheel shows (the
//   part's `at`; when the main wheel is full the HUD hides it and moves them to the screen's top left, which the card,
//   whose wheel always shows, does not do). With a second wheel, the part's Pattern says which way they grow
//   (EXTRA_PATTERN).
// - A falling stamina shows a red stretch at the end of its arc, on the extra wheels too (GaugeSpeed: gaugeSpeed),
//   pulsing with the part's Loop.
// - The wheel flashes white when the stamina reaches the most from below (GaugeFull: the glow pictures, 120 layout
//   pixels across against the rings' 82, from opaque to clear over its 10 frames, a third of a second), but not while
//   Born plays (the part's `lengths`: 70 frames from the moment the most grows, a stamina vessel's new wheel).
// Not drawn: the charge look (a jump's cost shown on the wheel while the stamina cannot pay it), Born and Dead.
'use strict';

const STAMINA_PART = 'PaStaminaGauge_00';
const EXTRA_PART = 'PaExtraStaminaGauge_00';
// Which way the extra wheels grow beside the main wheel: the part's Pattern frame. Beside the main wheel the game uses 1,
// seen on the game (2026-12-19, the extra stamina set to 1,500: the yellow from -117 to -60 layout pixels from the main
// wheel's centre, the full first wheel stepped 38 further left and the half second at the place; 0 would have put the
// second at -22, over the main wheel's rings). At the screen's top left, where the card never puts them, it uses 0.
const EXTRA_PATTERN = 1;
// The extra stamina the HUD shows: two wheels of 1,000.
const EXTRA_MOST = 2000;
// The main wheel's rings on the card, in CSS pixels (the card's heart and rupee pictures are 18).
const STAMINA_CSS = 20;

// ---- the game's CircleGaugeThreshold_00 (bgsh/CircleGaugeThreshold_00.glsl), for one picture

// GLSL's smoothstep, and the case the shader meets at an arc's start of 0 (both edges 0): a hard edge there.
function gaugeSmooth(e0, e1, x) {
  if (e1 <= e0) return x < e0 ? 0 : 1;
  const k = Math.min(1, Math.max(0, (x - e0) / (e1 - e0)));
  return k * k * (3 - 2 * k);
}

// An arc's edge as the shader softens it: from x to x + 0.008 of a turn, or no softening where x + 0.008 is under 0.009.
function gaugeEdge(x) {
  const e = x + 0.008;
  const m = e >= 0.009 ? e : 0;
  return [Math.min(x, m), Math.max(x, m)];
}

// The arc a picture shows, from its parameters (u: {__CUS_Vec2_0: [x, y], ...}), as fractions of a turn counted from
// 12 o'clock counter-clockwise (the picture's texture coordinates run down it): from start to end, each edge softened.
//   c1 = clamp(Vec2_0.x - Vec2_0.y, Vec2_1), c2 = clamp(Vec2_2.x - Vec2_2.y, Vec2_3), end = c1 + step(1, Float_0) c2
function gaugeArc(u) {
  const clamp = (x, r) => Math.min(r[1], Math.max(r[0], x));
  const c1 = clamp(u.__CUS_Vec2_0[0] - u.__CUS_Vec2_0[1], u.__CUS_Vec2_1);
  const c2 = clamp(u.__CUS_Vec2_2[0] - u.__CUS_Vec2_2[1], u.__CUS_Vec2_3);
  const end = c1 + (u.__CUS_Float_0[0] >= 1 ? c2 : 0);
  return { start: gaugeEdge(c2), end: gaugeEdge(end) };
}

// How much of the picture shows at turn fraction f (1 inside the arc, 0 outside).
function gaugeAt(arc, f) {
  return Math.min(1 - gaugeSmooth(arc.end[0], arc.end[1], f), gaugeSmooth(arc.start[0], arc.start[1], f));
}

// A step curve (visibility): the value of the last key at or before f; the first key's before it.
function stepAt(keys, f) {
  let v = keys[0][1];
  for (const k of keys) {
    if (k[0] > f) break;
    v = k[1];
  }
  return v;
}

// ---- the wheels' pictures as the game has them

// The red stretch's frame (GaugeSpeed) as the game's code sets it each frame (the HUD's update, 0x212994c in 1.4.3):
// 30 x the fall of the Gauge frame in this frame x (the frame's length as the game's speed scales it / its length),
// kept between 1.4 and 10, and 0 while the stamina does not fall. The Gauge frame is the stamina / 10 and the frame lasts
// its length / 30 seconds, so from the reader's fall per second (livegame.stamina_fall) and the game's scaled frame
// length in frames of a 30-a-second clock (frametime.py, the stream's `scale`): fall x scale / 10. A sprint's 300 a second
// at 120 frames a second (scale 0.25) is 7.5, a stretch of 0.079 of a turn (measured on the game's HUD: 7.5 and 7.0,
// 2026-12-19); at 30 or 60 frames a second it is the longest, 10. No scale (the frame length not found): no stretch.
function gaugeSpeed(fall, scale) {
  if (!(fall > 0) || !(scale > 0)) return 0;
  return Math.min(10, Math.max(1.4, (fall * scale) / 10));
}

// The main wheel's animation frames for a stamina, the most and Link out of breath or not. fx: {speed: GaugeSpeed's
// frame, full: GaugeFull's while it plays}. (An export without those animations, made before them, leaves them out.)
function staminaFrames(part, now, max, tired, fx = {}) {
  const curves = { Gauge: now / 10, GaugeMax: max / 10, GaugeCharge: part.curves.GaugeCharge.length };
  if (part.curves.GaugeSpeed) curves.GaugeSpeed = fx.speed || 0;
  if (part.curves.GaugeFull) curves.GaugeFull = fx.full != null ? fx.full : part.curves.GaugeFull.length;
  return { curves, state: { IsRecovering: tired ? 1 : 0 } };
}

// The extra wheels' frames: Gauge at the extra / 10 (at most EXTRA_MOST), at rest (GaugeCharge at its last frame), the
// red stretch's frame and the Pattern.
function extraFrames(part, extra, pattern, speed) {
  const curves = { Gauge: Math.min(extra, EXTRA_MOST) / 10, GaugeCharge: part.curves.GaugeCharge.length };
  if (part.curves.GaugeSpeed) curves.GaugeSpeed = speed || 0;
  return { curves, state: { Pattern: pattern } };
}

// Each picture of a part at these frames (fr: {curves: {anim: frame}, state: {anim: frame}}): its layer, whether it
// shows, its alpha, its material colours (0..255, linear values), the arc it shows (null: a picture without the shader,
// shown whole) and its centre (x, y: layout pixels from the part's centre, y up; an animation may move it). loopFrame:
// the frame of the part's Loop (the pulses), any count (taken modulo its length).
function gaugeLooks(part, fr, loopFrame) {
  const vis = {}, paneAlpha = {};
  for (const [an, f] of Object.entries(fr.curves)) {
    for (const [pane, ch] of Object.entries(part.curves[an].panes)) {
      if (ch.vis) vis[pane] = !!stepAt(ch.vis, f);
      if (ch.alpha) paneAlpha[pane] = curveAt(ch.alpha, f);
    }
  }
  return part.layers.map((layer) => {
    const color = layer.color.slice(), black = layer.black.slice();
    const u = {};
    for (const [k, v] of Object.entries(layer.user || {})) u[k] = v.slice();
    let dx = 0, dy = 0;
    for (const [an, f] of Object.entries(fr.curves)) {
      const ch = part.curves[an].layers[layer.name];
      if (!ch) continue;
      for (const [name, keys] of Object.entries(ch)) {
        if (name.startsWith('user:')) {
          const [, key, i] = name.split(':');
          if (u[key]) u[key][+i] = curveAt(keys, f);
        } else if (name.startsWith('color')) color[+name.slice(5)] = curveAt(keys, f);
        else if (name.startsWith('black')) black[+name.slice(5)] = curveAt(keys, f);
        else if (name === 'dx') dx = curveAt(keys, f);
        else if (name === 'dy') dy = curveAt(keys, f);
      }
    }
    const v = { ...vis };
    for (const [an, f] of Object.entries(fr.state)) {
      const ch = part.states[an] && part.states[an][f] && part.states[an][f][layer.name];
      if (ch && ch.vis) Object.assign(v, ch.vis);
    }
    const loop = part.loop.curves[layer.name];
    if (loop && part.loop.length) {
      const f = loopFrame % part.loop.length;
      for (let i = 0; i < 4; i++) if (loop[`color${i}`]) color[i] = curveAt(loop[`color${i}`], f);
    }
    // An animated pane alpha (the flash's N_Glow_00) replaces that pane's in the product that makes the picture's.
    let alpha = layer.alpha;
    if (layer.reach && layer.reach.some(([p]) => p in paneAlpha)) {
      alpha = layer.reach.reduce((m, [p, a]) => m * (p in paneAlpha ? Math.min(1, Math.max(0, paneAlpha[p])) : a), 1);
    }
    const visible = layer.panes.every((p, i) => (p in v ? v[p] : layer.shown[i]));
    return { layer, visible, alpha, color, black, arc: layer.user ? gaugeArc(u) : null, x: layer.x + dx, y: layer.y + dy };
  });
}

// The main wheel's pictures for a stamina, the most, out of breath or not, the Loop's frame and fx (staminaFrames).
function staminaLooks(part, now, max, tired, loopFrame, fx) {
  return gaugeLooks(part, staminaFrames(part, now, max, tired, fx), loopFrame);
}

// Each texel's turn fraction, as the shader works it out from the texture coordinates: atan(x, y) of uv x 2 - 1, from
// -pi at 12 o'clock round the left, plus pi, over 2 pi.
const gaugeTurns = new Map();
function turnsOf(w, h) {
  const key = `${w}x${h}`;
  let t = gaugeTurns.get(key);
  if (!t) {
    t = new Float32Array(w * h);
    for (let y = 0; y < h; y++) {
      for (let x = 0; x < w; x++) {
        const px = ((x + 0.5) / w) * 2 - 1, py = ((y + 0.5) / h) * 2 - 1;
        t[y * w + x] = (Math.atan2(px, py) + Math.PI) / (2 * Math.PI);
      }
    }
    gaugeTurns.set(key, t);
  }
  return t;
}

let gaugeAcc = new Float32Array(0);

// The texels where a picture has some alpha (a ring and its soft edges: 1,000 to 2,000 of the 6,724), kept per picture.
const gaugeCovered = new Map();
function coveredTexels(name, tex) {
  const key = `${name}|${tex.w}x${tex.h}`;
  let c = gaugeCovered.get(key);
  if (!c) {
    const list = [];
    for (let i = 0; i < tex.a.length; i++) if (tex.a[i]) list.push(i);
    c = Int32Array.from(list);
    gaugeCovered.set(key, c);
  }
  return c;
}

// Pictures put together as the game's UI target has them: each over the ones before it in linear light (colour =
// lerp(black, white, k), alpha = min(k, texel alpha) x the picture's alpha, k the arc, 1 for a picture without the
// shader), on one grid of texels (its sums kept in one buffer, made larger when needed). pictures: [{look (gaugeLooks), ox, oy: the part's centre in layout pixels, room: whether
// it takes room on the card}] in drawing order. The grid is the first drawn picture's texels (one a layout pixel on
// 1.4.3, the rings and the glows alike); a picture of another density is left out (the extra wheels' glows, 50 pixels of
// 60 texels, which the game keeps transparent anyway), as are added ones ('add': none of them shows). alphaOf(texture name) gives the
// picture's {w, h, a: alpha bytes}, or null while it is not loaded (then null: drawn later). Returns {w, h, data: RGBA
// bytes in sRGB with straight alpha, unit: texels a layout pixel, box: the grid's [left, top, right, bottom] in layout
// pixels (y up), room: the same for the pictures that take room}, or null when nothing shows.
function composeGauges(pictures, alphaOf) {
  const live = pictures.filter((p) => p.look.visible && p.look.alpha > 0.002 && p.look.layer.blend !== 'add');
  if (!live.length) return null;
  const texs = live.map((p) => alphaOf(p.look.layer.tex));
  if (texs.some((t) => !t)) return null;
  const unit = texs[0].w / live[0].look.layer.w;
  const drawn = [];
  live.forEach((p, k) => {
    const t = texs[k], L = p.look;
    if (Math.abs(t.w / L.layer.w - unit) > 1e-3 || Math.abs(t.h / L.layer.h - unit) > 1e-3) return;
    // (texel columns from the left, rows from the top: y down from here)
    drawn.push({ L, t, room: p.room, x0: Math.round((L.x + p.ox) * unit - t.w / 2), y0: Math.round(-(L.y + p.oy) * unit - t.h / 2) });
  });
  const left = Math.min(...drawn.map((d) => d.x0)), top = Math.min(...drawn.map((d) => d.y0));
  const w = Math.max(...drawn.map((d) => d.x0 + d.t.w)) - left, h = Math.max(...drawn.map((d) => d.y0 + d.t.h)) - top;
  const n = w * h * 4;
  if (gaugeAcc.length < n) gaugeAcc = new Float32Array(n);
  else gaugeAcc.fill(0, 0, n);
  const acc = gaugeAcc;
  // A wheel took 0.49 ms in the app's page, 0.40 over the texels some picture covers (2026-12-18). With the extra wheels
  // (2026-12-19, the browser pane, 400 drawings each): the card's whole drawing 0.38 ms for the rings alone, 0.59 ms with
  // two extra wheels and both red stretches, the flash 0.63 ms a frame for its 10 frames. Drawn only when what it shows
  // changes and at most UI_FPS times a second (showStamina): 1.1% to 1.8% of a core while the stamina moves, nothing
  // otherwise.
  for (const d of drawn) {
    const turns = turnsOf(d.t.w, d.t.h);
    const cw = d.L.color.slice(0, 3).map((c) => c / 255), cb = d.L.black.slice(0, 3).map((c) => c / 255);
    const a = d.t.a, tw = d.t.w, base = (d.y0 - top) * w + d.x0 - left;
    for (const i of coveredTexels(d.L.layer.tex, d.t)) {
      const s = d.L.arc ? gaugeAt(d.L.arc, turns[i]) : 1;
      const sa = Math.min(s, a[i] / 255) * d.L.alpha;
      if (sa <= 0) continue;
      const j = 4 * (base + Math.floor(i / tw) * w + (i % tw)), k = 1 - sa;
      acc[j] = (cb[0] + (cw[0] - cb[0]) * s) * sa + acc[j] * k;
      acc[j + 1] = (cb[1] + (cw[1] - cb[1]) * s) * sa + acc[j + 1] * k;
      acc[j + 2] = (cb[2] + (cw[2] - cb[2]) * s) * sa + acc[j + 2] * k;
      acc[j + 3] = sa + acc[j + 3] * k;
    }
  }
  const out = new Uint8ClampedArray(n);
  for (let j = 0; j < n; j += 4) {
    const al = acc[j + 3];
    if (al <= 0) continue;
    out[j] = toSRGB(acc[j] / al);
    out[j + 1] = toSRGB(acc[j + 1] / al);
    out[j + 2] = toSRGB(acc[j + 2] / al);
    out[j + 3] = Math.round(al * 255);
  }
  const boxOf = (list) => [Math.min(...list.map((d) => d.x0)) / unit, -Math.min(...list.map((d) => d.y0)) / unit,
                           Math.max(...list.map((d) => d.x0 + d.t.w)) / unit, -Math.max(...list.map((d) => d.y0 + d.t.h)) / unit];
  const roomy = drawn.filter((d) => d.room);
  return { w, h, data: out, unit, box: boxOf(drawn), room: roomy.length ? boxOf(roomy) : null };
}

// The wheels' pixels as the game draws them: the main wheel (its rings' texels: 82 x 82 on 1.4.3, more with the flash's
// glow) and, with more.extra ({part, value, pattern, speed}), the extra wheels drawn over it at their place (the
// part's `at`). more.fx: the main wheel's GaugeSpeed and GaugeFull (staminaFrames). Only the main wheel's dark rings and
// the extra wheels take room (`room`): the flash's glow reaches past them for its third of a second.
function staminaPixels(part, alphaOf, now, max, tired, loopFrame, more = {}) {
  const pictures = staminaLooks(part, now, max, tired, loopFrame, more.fx)
    .map((look) => ({ look, ox: 0, oy: 0, room: look.layer.panes.includes('N_Base_00') }));
  const ex = more.extra;
  if (ex && ex.part && ex.part.curves && ex.value > 0) {
    const at = ex.part.at || [0, 0];
    for (const look of gaugeLooks(ex.part, extraFrames(ex.part, ex.value, ex.pattern, ex.speed), loopFrame)) {
      pictures.push({ look, ox: at[0], oy: at[1], room: true });
    }
  }
  return composeGauges(pictures, alphaOf);
}

// ---- the card

// A ring picture's {w, h, a: alpha bytes}, read once it has loaded (its value is the alpha: masks read white).
const gaugeAlphas = new Map();
function gaugeAlpha(name) {
  let t = gaugeAlphas.get(name);
  if (t) return t;
  const img = icon(name);
  if (!img) return null;
  const c = document.createElement('canvas');
  c.width = img.width;
  c.height = img.height;
  const g = c.getContext('2d', { willReadFrequently: true });
  g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, c.width, c.height).data;
  const a = new Uint8Array(c.width * c.height);
  for (let i = 0; i < a.length; i++) a[i] = d[4 * i + 3];
  t = { w: c.width, h: c.height, a };
  gaugeAlphas.set(name, t);
  return t;
}

let staminaEl = null, staminaShown = '', staminaFull = null, staminaFailed = false, staminaDrawnAt = -Infinity;
// The last reading ({now, max}: the flash plays when the stamina reaches the most from below), when the flash began
// (performance.now(), null when none plays), when the most last grew (Born), the last call (the flash's ticks draw it
// again) and the tick's timer.
let staminaLast = null, staminaFlash = null, staminaGrew = null, staminaArgs = null, staminaTimer = null;
// Shows the wheel in the card's vitals line (box), after the heart: st is the stream's {now, tired, extra, fall,
// extraFall, scale}, max the most stamina (both null while the game's values are not read: no wheel then). A reading
// without the stamina while the rest is read keeps the wheel as it was, as the card's other live values are kept. The
// wheel's element is kept and moved back in when the line's other values are written again, and drawn only when what
// it shows changes and the line is on screen (not in the Compact window, whose panel is hidden). Never throws: the live
// reading it is called from goes on to the map (an error is logged once).
function noteStamina(box, st, max) {
  try {
    staminaArgs = [box, st, max];
    showStamina(box, st, max);
  } catch (e) {
    if (!staminaFailed) console.error('the stamina wheel', e);
    staminaFailed = true;
    if (staminaEl) staminaEl.remove();
  }
}

// The wheel drawn again from the last reading: the flash's frames at the UI's pace while it plays (the stamina, full, no
// longer changes, so no new reading comes to draw it), and a drawing put off to keep to that pace.
function staminaTick() {
  staminaTimer = null;
  if (staminaArgs) noteStamina(...staminaArgs);
}

function showStamina(box, st, max) {
  // (the most as the stamina's own reading has it, at its pace, where it does: livegame.Live.stamina)
  if (st && st.max > 0) max = st.max;
  const part = typeof PARTS !== 'undefined' && PARTS && PARTS[STAMINA_PART];
  if (!max || !part || !part.curves) {
    if (staminaEl) staminaEl.remove();
    staminaLast = staminaFlash = null;
    return;
  }
  if (!st) return;
  const now = Math.min(st.now, max);
  // GaugeFull plays when the wheel's Gauge rises to the most, but not while Born plays (the most grew).
  if (staminaLast && max > staminaLast.max) staminaGrew = performance.now();
  const born = part.lengths && part.lengths.Born ? part.lengths.Born : 0;
  const bornPlays = staminaGrew != null && ((performance.now() - staminaGrew) / 1000) * UI_FPS < born;
  if (part.curves.GaugeFull && staminaLast && staminaLast.max === max && staminaLast.now < max && now >= max && !bornPlays) {
    staminaFlash = performance.now();
  }
  staminaLast = { now, max };
  if (box.offsetParent === null && box.getClientRects().length === 0) return;
  if (!staminaEl) {
    staminaEl = document.createElement('div');
    staminaEl.className = 'stam';
    staminaEl.innerHTML = '<canvas></canvas><span></span>';
  }
  if (staminaEl.parentNode !== box) box.insertBefore(staminaEl, box.firstElementChild ? box.firstElementChild.nextSibling : null);
  let full = null;
  if (staminaFlash != null) {
    full = ((performance.now() - staminaFlash) / 1000) * UI_FPS;
    if (!(full >= 0 && full < part.curves.GaugeFull.length)) full = staminaFlash = null;
  }
  const xpart = typeof PARTS !== 'undefined' && PARTS[EXTRA_PART];
  const extra = xpart && xpart.curves && st.extra > 0 ? Math.min(st.extra, EXTRA_MOST) : 0;
  const speed = gaugeSpeed(st.fall, st.scale), xspeed = extra ? gaugeSpeed(st.extraFall, st.scale) : 0;
  const wheels = (x) => (x / 1000).toFixed(x % 1000 ? 1 : 0);
  const text = `${wheels(now)}<small>/${wheels(max)}</small>`;
  if (staminaEl.lastChild.innerHTML !== text) staminaEl.lastChild.innerHTML = text;
  staminaEl.title = `Stamina: ${wheels(now)} of ${wheels(max)} wheels${st.extra > 0 ? `, ${wheels(st.extra)} extra` : ''}`
    + `${st.tired ? ', out of breath' : ''}`;
  // The Loop's pulses run while something pulses: out of breath, a red stretch.
  const pulsing = st.tired || speed > 0 || xspeed > 0;
  const loopFrame = pulsing ? Math.floor((performance.now() / 1000) * UI_FPS) : 0;
  const key = `${now}|${max}|${st.tired}|${loopFrame}|${devicePixelRatio}|${extra}|${speed}|${xspeed}|${full}`;
  // The readings come with every change of Link's position, the Loop's frames at the UI's pace: what is drawn changes up
  // to 60 times a second while a stretch pulses. Drawn at most UI_FPS times a second, a drawing put off to the next tick.
  const wait = staminaDrawnAt + 1000 / UI_FPS - performance.now();
  if (key !== staminaShown && wait > 0) {
    if (!staminaTimer) staminaTimer = setTimeout(staminaTick, wait);
  } else if (key !== staminaShown) {
    staminaDrawnAt = performance.now();
    const px = staminaPixels(part, gaugeAlpha, now, max, !!st.tired, loopFrame,
                             { fx: { speed, full }, extra: extra ? { part: xpart, value: extra, pattern: EXTRA_PATTERN, speed: xspeed } : null });
    if (px) {
      drawStamina(px, part);
      staminaShown = key;
    }
    // (no pixels: the rings' pictures still loading, drawn at the next reading)
  }
  if (staminaFlash != null && !staminaTimer) staminaTimer = setTimeout(staminaTick, 1000 / UI_FPS);
}

// Puts the pixels on the card: the main wheel's rings at STAMINA_CSS pixels, everything else at the same scale round
// them. The element's room in the line is the pixels' `room` (the main wheel's rings and the extra wheels): the canvas
// reaches past it by negative margins (the flash's glow), so the line does not move while the wheel flashes.
function drawStamina(px, part) {
  const ring = part.layers.find((l) => l.panes.includes('N_Base_00'));
  const k = STAMINA_CSS / (ring ? ring.w : 82);
  const [gl, gt, gr, gb] = px.box, [rl, rt, rr, rb] = px.room || px.box;
  const c = staminaEl.firstChild;
  const cw = (gr - gl) * k, ch = (gt - gb) * k;
  const style = `width:${cw.toFixed(2)}px;height:${ch.toFixed(2)}px;margin:${((rt - gt) * k).toFixed(2)}px `
    + `${((rr - gr) * k).toFixed(2)}px ${((gb - rb) * k).toFixed(2)}px ${((gl - rl) * k).toFixed(2)}px`;
  if (c.getAttribute && c.getAttribute('style') !== style) c.setAttribute('style', style);
  const wd = Math.max(1, Math.round(cw * devicePixelRatio)), hd = Math.max(1, Math.round(ch * devicePixelRatio));
  if (c.width !== wd) c.width = wd;
  if (c.height !== hd) c.height = hd;
  const full = staminaFull || (staminaFull = document.createElement('canvas'));
  if (full.width !== px.w || full.height !== px.h) {
    full.width = px.w;
    full.height = px.h;
  }
  full.getContext('2d').putImageData(new ImageData(px.data, px.w, px.h), 0, 0);
  const g = c.getContext('2d');
  // (high quality: the browser's default skips texels when a picture is shrunk to less than half its size)
  g.imageSmoothingQuality = 'high';
  g.clearRect(0, 0, wd, hd);
  g.drawImage(full, 0, 0, wd, hd);
}

// New pictures (a rebuilt cache): the rings' alphas are read again.
function staminaPicturesArrived() {
  gaugeAlphas.clear();
  gaugeCovered.clear();
  staminaShown = '';
}
