// The Link card's stamina wheel: the game's own HUD wheel (PaStaminaGauge_00, exported by iconparts.py with its CURVES)
// drawn as the game draws it, from Link's stamina read live by name (livegame.Live.stamina, the stream's `stamina`,
// and the most he has, vals.maxStamina; 1,000 to a wheel).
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
// Not drawn: the red stretch the HUD puts at the end of the arc while Link sprints (GaugeSpeed: the game's code sets its
// frame, 10 at that moment), the flash when the wheel fills (GaugeFull) and the extra stamina food gives, which has a
// wheel of its own (PaExtraStaminaGauge_00).
'use strict';

const STAMINA_PART = 'PaStaminaGauge_00';
// The card's wheel, in CSS pixels (the card's heart and rupee pictures are 18).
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

// ---- the wheel's pictures as the game has them

// The animations' frames for a stamina, the most and Link out of breath or not.
function staminaFrames(part, now, max, tired) {
  return { curves: { Gauge: now / 10, GaugeMax: max / 10, GaugeCharge: part.curves.GaugeCharge.length },
           state: { IsRecovering: tired ? 1 : 0 } };
}

// Each picture of the wheel: its layer, whether it shows, its alpha, its material colours (0..255, linear values) and
// the arc it shows. loopFrame: the frame of the part's Loop (the out-of-breath rings' pulse).
function staminaLooks(part, now, max, tired, loopFrame) {
  const fr = staminaFrames(part, now, max, tired);
  const vis = {};
  for (const [an, f] of Object.entries(fr.curves)) {
    for (const [pane, ch] of Object.entries(part.curves[an].panes)) if (ch.vis) vis[pane] = !!stepAt(ch.vis, f);
  }
  return part.layers.map((layer) => {
    const color = layer.color.slice(), black = layer.black.slice();
    const u = {};
    for (const [k, v] of Object.entries(layer.user || {})) u[k] = v.slice();
    for (const [an, f] of Object.entries(fr.curves)) {
      const ch = part.curves[an].layers[layer.name];
      if (!ch) continue;
      for (const [name, keys] of Object.entries(ch)) {
        if (name.startsWith('user:')) {
          const [, key, i] = name.split(':');
          if (u[key]) u[key][+i] = curveAt(keys, f);
        } else if (name.startsWith('color')) color[+name.slice(5)] = curveAt(keys, f);
        else if (name.startsWith('black')) black[+name.slice(5)] = curveAt(keys, f);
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
    const visible = layer.panes.every((p, i) => (p in v ? v[p] : layer.shown[i]));
    return { layer, visible, alpha: layer.alpha, color, black, arc: layer.user ? gaugeArc(u) : null };
  });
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

// The texels where any of these pictures has some alpha (the rings and their soft edges, 4,290 of the 6,724), kept per
// set of pictures and their size: the same few sets over and over.
const gaugeCovered = new Map();
function coveredTexels(names, alphas) {
  const key = `${names.join('|')}|${alphas[0].length}`;
  let c = gaugeCovered.get(key);
  if (!c) {
    const list = [];
    for (let i = 0; i < alphas[0].length; i++) if (alphas.some((a) => a[i])) list.push(i);
    c = Int32Array.from(list);
    gaugeCovered.set(key, c);
  }
  return c;
}

// The wheel's pixels as the game draws them, one per texel of the rings' pictures (82 x 82 on 1.4.3, drawn at that many
// layout pixels; they share the part's centre and size, so one texel grid serves them all): RGBA bytes in sRGB with
// straight alpha, the pictures put over one another in linear light as the game's UI target is (colour = lerp(black,
// white, k), alpha = min(k, texel alpha) x the picture's alpha, k the arc). alphaOf(texture name) gives the picture's
// {w, h, a: alpha bytes}, or null while it is not loaded (then null: drawn later). Pictures in another box than the
// first's, or of another texel size, are left out (none at rest: the glows are transparent).
function staminaPixels(part, alphaOf, now, max, tired, loopFrame) {
  const looks = staminaLooks(part, now, max, tired, loopFrame).filter((L) => L.visible && L.alpha > 0.002 && L.arc);
  if (!looks.length) return null;
  const box = looks[0].layer;
  const same = looks.filter((L) => L.layer.w === box.w && L.layer.h === box.h && L.layer.x === box.x && L.layer.y === box.y);
  const texs = same.map((L) => alphaOf(L.layer.tex));
  if (texs.some((t) => !t)) return null;
  const w = texs[0].w, h = texs[0].h;
  const drawn = same.filter((L, k) => texs[k].w === w && texs[k].h === h);
  const alphas = texs.filter((t) => t.w === w && t.h === h).map((t) => t.a);
  const turns = turnsOf(w, h);
  const out = new Uint8ClampedArray(w * h * 4);
  const lin = drawn.map((L) => ({ w: L.color.slice(0, 3).map((c) => c / 255), b: L.black.slice(0, 3).map((c) => c / 255) }));
  // Only the texels some picture covers: a wheel took 0.49 ms in the app's page, 0.40 this way (2026-12-18; it is drawn
  // only when what it shows changes, up to 30 times a second while the stamina moves: about 1% of a core then, nothing
  // otherwise). (Writing the shader's arithmetic out in the loop made it 0.28 ms; one copy of it was kept instead.)
  for (const i of coveredTexels(drawn.map((L) => L.layer.tex), alphas)) {
    let r = 0, g = 0, bl = 0, a = 0;
    for (let k = 0; k < drawn.length; k++) {
      const ta = alphas[k][i];
      if (!ta) continue;
      const s = gaugeAt(drawn[k].arc, turns[i]);
      const sa = Math.min(s, ta / 255) * drawn[k].alpha;
      if (sa <= 0) continue;
      const c = lin[k];
      r = (c.b[0] + (c.w[0] - c.b[0]) * s) * sa + r * (1 - sa);
      g = (c.b[1] + (c.w[1] - c.b[1]) * s) * sa + g * (1 - sa);
      bl = (c.b[2] + (c.w[2] - c.b[2]) * s) * sa + bl * (1 - sa);
      a = sa + a * (1 - sa);
    }
    if (a <= 0) continue;
    out[4 * i] = toSRGB(r / a);
    out[4 * i + 1] = toSRGB(g / a);
    out[4 * i + 2] = toSRGB(bl / a);
    out[4 * i + 3] = Math.round(a * 255);
  }
  return { w, h, data: out };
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

let staminaEl = null, staminaShown = '', staminaFull = null, staminaFailed = false;
// Shows the wheel in the card's vitals line (box), after the heart: st is the stream's {now, tired, extra}, max the
// most stamina (both null while the game's values are not read: no wheel then). A reading without the stamina while
// the rest is read keeps the wheel as it was, as the card's other live values are kept. The wheel's element is kept
// and moved back in when the line's other values are written again, and drawn only when what it shows changes and
// the line is on screen (not in the Compact window, whose panel is hidden). Never throws: the live reading it is
// called from goes on to the map (an error is logged once).
function noteStamina(box, st, max) {
  try {
    showStamina(box, st, max);
  } catch (e) {
    if (!staminaFailed) console.error('the stamina wheel', e);
    staminaFailed = true;
    if (staminaEl) staminaEl.remove();
  }
}

function showStamina(box, st, max) {
  const part = typeof PARTS !== 'undefined' && PARTS && PARTS[STAMINA_PART];
  if (!max || !part || !part.curves) {
    if (staminaEl) staminaEl.remove();
    return;
  }
  if (!st) return;
  if (box.offsetParent === null && box.getClientRects().length === 0) return;
  if (!staminaEl) {
    staminaEl = document.createElement('div');
    staminaEl.className = 'stam';
    staminaEl.innerHTML = '<canvas></canvas><span></span>';
  }
  if (staminaEl.parentNode !== box) box.insertBefore(staminaEl, box.firstElementChild ? box.firstElementChild.nextSibling : null);
  const now = Math.min(st.now, max);
  const wheels = (x) => (x / 1000).toFixed(x % 1000 ? 1 : 0);
  const text = `${wheels(now)}<small>/${wheels(max)}</small>`;
  if (staminaEl.lastChild.innerHTML !== text) staminaEl.lastChild.innerHTML = text;
  staminaEl.title = `Stamina: ${wheels(now)} of ${wheels(max)} wheels${st.tired ? ', out of breath' : ''}`;
  const loopFrame = st.tired ? Math.floor((performance.now() / 1000) * UI_FPS) % part.loop.length : 0;
  const key = `${now}|${max}|${st.tired}|${loopFrame}|${devicePixelRatio}`;
  if (key === staminaShown) return;
  const px = staminaPixels(part, gaugeAlpha, now, max, !!st.tired, loopFrame);
  if (!px) return;            // (the rings' pictures still loading: drawn at the next reading)
  staminaShown = key;
  const c = staminaEl.firstChild;
  const side = Math.round(STAMINA_CSS * devicePixelRatio);
  if (c.width !== side) c.width = c.height = side;
  const full = staminaFull || (staminaFull = document.createElement('canvas'));
  if (full.width !== px.w || full.height !== px.h) {
    full.width = px.w;
    full.height = px.h;
  }
  full.getContext('2d').putImageData(new ImageData(px.data, px.w, px.h), 0, 0);
  const g = c.getContext('2d');
  // (high quality: the browser's default skips texels when a picture is shrunk to less than half its size)
  g.imageSmoothingQuality = 'high';
  g.clearRect(0, 0, side, side);
  g.drawImage(full, 0, 0, side, side);
}

// New pictures (a rebuilt cache): the rings' alphas are read again.
function staminaPicturesArrived() {
  gaugeAlphas.clear();
  gaugeCovered.clear();
  staminaShown = '';
}
