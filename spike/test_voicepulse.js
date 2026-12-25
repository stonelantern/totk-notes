// Checks the pulse of the voice memories' sensor on the map (app/web/voice.js voicePulsePart and drawVoicePulse; the player's wish
// of 2026-12-24): the ring that opens round an icon clicked, frame for frame and without its streaks, in the green of the game's
// sensor, with a faint glow that grows, turns and goes with it; one ring a beat, a second 0.3 s after it once a memory is near, round Link
// wherever he goes, and none where his arrow is not (a temple he is not in, a fast travel). Then the same drawn on a real graphics
// card (gpukit.js; without one this part is not checked, and it says so): on each of the map's grounds it is green, and cannot be
// taken for the white ring of an icon clicked nor for the gold one of a pinned icon, and its glow fades to nothing before its
// picture ends. And the one round the sensor's icon on a page (voiceRingPicture), which no graphics card draws, is the map's own to
// the eye, pixel for pixel, and has its whole width on its canvas. (The ring round the icon of the memory being told:
// test_voicering.js.)
//
//   node spike/test_voicepulse.js        (spike/run_tests.py runs it with the others; with `show` it prints what was measured)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, loadParts, cutParts } = require('./jskit');
const { onCard } = require('./gpukit');

const near = (a, b, by) => Math.abs(a - b) <= by, same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
// The greens of the sensor's icon on the game's map (layout PaAppMapSensor_00, read from the game's files), as linear colours.
// Its glow has 64 of 255 of its picture's light there (P_Icon2_02's alpha), and that picture is at half where it is brightest.
const ICON = [15, 171, 72], ICON_GLOW = [23, 255, 42], ICON_LIGHT = 0.5 * 64 / 255;

// The part an icon clicked plays, in the way of the game's (PaMapIconBtnTemplate_00: 31 frames at 30 a second): the ring's two
// beams, turned opposite ways, and two streaks. A frame leaves out what is as the layout has it, as the game's 14th does the size.
const frame = (f) => {
  const k = Math.min(1, f / 23), w = 10.8 + 81 * (1 - Math.exp(-Math.max(0, f - 2) / 4)), size = f === 14 ? {} : { w, h: w };
  return { P_Effect_00: { alpha_mul: f < 1 ? 0 : f < 16 ? 1 + 0.1 * Math.sin(f / 5) : Math.max(0, (24 - f) / 8), color: [null, null, null, 170 + Math.round(85 * k)], black: [null, null, null, 64 + Math.round(136 * k)],
                          tsrt: { 0: [null, null, -1.5 * f, null, null], 1: [null, null, 1.5 * f, null, null] }, ...size },
           P_EfLine_01: { alpha_mul: f < 20 ? 1 : 0, w: 60 + 9 * f }, P_EfLine_02: { alpha_mul: 1 } };
};
const layer = (name, tex, w, h, color, black, more) => ({ name, tex, x: 0, y: 0, w, h, alpha: 1, color, black, blend: 'add', panes: [name, 'N_Size_00', 'RootPane'], shown: [true, true, true], ...more });
const mat = (tex, more) => ({ tex, wrap: tex.map(() => [4, 4]), srt: tex.map(() => [0, 0, 0, 1, 1]), gen: tex.map(() => [0, 0]), tev: tex.length > 1 ? [['Add', 'Replace']] : [], proj: [], uv: [[0, 0, 1, 0, 0, 1, 1, 1]], ...more });
const CLICK = {
  layers: [layer('P_Effect_00', 'beam~s', 86.42, 86.42, [90, 134, 255, 239], [0, 68, 255, 165], { mat: mat(['beam~s', 'beam~s'], { thr: 1 }), noise: { tex: 'beam~s', srt: [0, 0, 21, 1, 1], color: 'Add', alpha: 'Replace' } }),
           layer('P_EfLine_01', 'line~s', 60, 14, [255, 255, 255, 255], [0, 0, 0, 0], { mat: mat(['line~s']) }), layer('P_EfLine_02', 'line~s', 220, 9, [90, 134, 255, 255], [0, 0, 0, 0], { mat: mat(['line~s']) })],
  states: { Select: [{}, { P_Effect_00: { w: 129.63, h: 129.63 } }], DecideEffect: Array.from({ length: 31 }, (_, f) => frame(f)) },
  loop: { length: 0, curves: {} } };
const SIDE = 114;                     // (the beam's picture, in its pixels, as the game's)

function inThePage() {
  const made = [], images = new Map([['beam~s', { img: { width: SIDE, height: SIDE }, ok: false }]]), drawn = [], before = JSON.stringify(CLICK);
  const canvas = () => { const c = { at: [], getContext: () => ({ set filter(v) { c.filter = v; }, drawImage: (...a) => c.at.push([c.filter, ...a.slice(1)]) }) }; made.push(c); return c; };
  const P = loadParts(['images.js', 'travel.js', 'voice.js'], ['UI_FPS', 'curveAt', 'layerLook', 'WARP_KINDS', 'VOICE_BEAT', 'VOICE_GREEN', 'VOICE_BLUR', 'VOICE_FAINT', 'voicePulsePart', 'voiceUnseen', 'drawVoicePulse'], {
    PARTS: null, images, icon: (name) => { const im = images.get(name); return im && im.ok ? im.img : null; }, document: { createElement: canvas }, voice: { pulses: [] }, draw: () => { P.asked++; }, asked: 0, frameAnimated: false, gone: false, linkWarpLook: () => (P.gone ? null : { scale: 1, alpha: 1 }),
    state: { live: [100, 200, 300], shown: { x: 110, z: 310 }, layer: 'surface', dungeon: null, linkDungeon: null }, toScreen: (x, z) => [x * 2, z * 2], PLAYER: { scale: 2.1 }, arrow: 2.1, playerScale: () => P.arrow, iconScale: () => 0.8, mapView: { w: 900, h: 700 },
    drawPart: (name, x, y, px, opts) => drawn.push({ name, x, y, px, opts }) });
  const at = (now) => { drawn.length = 0; P.frameAnimated = false; P.drawVoicePulse(now); return drawn.map((d) => d.opts.frames.DecideEffect); };

  // Until the game's files have come there is nothing to draw it from.
  P.voice.pulses = [10];
  check('no parts yet: nothing drawn, no error', at(10.2).length === 0);
  P.PARTS = { PaMapIconBtnTemplate_00: CLICK };
  check('... nor while the ring\'s picture loads, which the frames go on asking for', at(10.2).length === 0 && P.frameAnimated && P.voice.pulses.length === 1);
  images.get('beam~s').ok = true;
  check('with them: drawn', same(at(10.21), [6]) && drawn[0].name in P.PARTS, drawn);
  const part = P.PARTS[drawn[0].name], [glow, ring] = part.layers, look = (of, l, f) => P.layerLook(of, l, { frames: { DecideEffect: f, Select: 1 } }, 0);
  check('it is the glow and over it the ring, no streak', same(part.layers.map((l) => l.name), ['P_Glow', 'P_Effect_00']), part.layers.map((l) => l.name));

  // The ring: the click's in all but its colours, at every frame.
  const off = [], soft = [], room = made[0].width / SIDE;
  for (let f = 0; f <= 30; f++) {
    const a = look(CLICK, CLICK.layers[0], f), b = look(part, ring, f), g = look(part, glow, f), rest = ({ color, black, ...r }) => r;
    if (!same(rest(a), rest(b)) || a.color[3] !== b.color[3] || a.black[3] !== b.black[3]) off.push(f);
    if (!near(g.w, b.w * room, 1e-6) || !near(g.h, b.h * room, 1e-6) || g.x !== b.x || g.y !== b.y || !same(g.srts, b.srts) || !near(g.alpha, b.alpha * glow.alpha, 1e-9) || g.color[3] !== 255 || g.black[3] !== 0) soft.push([f, g, b]);
  }
  check('the ring grows, turns, breaks into dashes and goes as the click\'s does, at every one of its frames', off.length === 0, off);
  check('... and its glow with it, but for the dashes', soft.length === 0 && !glow.mat.thr && ring.mat.thr === 1, soft.slice(0, 2));
  // (the shader's colour is black + (white - black) x the beams: 1 where there is one of them, 2 where they cross)
  const shade = (beams) => [0, 1, 2].map((c) => ring.black[c] + (ring.color[c] - ring.black[c]) * beams);
  check('one beam of it is the green of the sensor\'s icon on the game\'s map, two are the green of that icon\'s glow', same(shade(1), ICON) && same(shade(2), ICON_GLOW), [shade(1), shade(2)]);
  check('... and its glow is that glow\'s green all through', same(glow.color.slice(0, 3), ICON_GLOW) && same(glow.black.slice(0, 3), ICON_GLOW), [glow.color, glow.black]);
  check('the glow\'s picture: the beam\'s, blurred by 3 of its pixels as the icon\'s is, with room for that all round', made.length === 1 && same(made[0].at, [['blur(3px)', (made[0].width - SIDE) / 2, (made[0].height - SIDE) / 2]]) && made[0].width >= SIDE + 2 * 9, [made.length, made[0]]);
  check('the click\'s own part is as it was', JSON.stringify(CLICK) === before);

  // When, and where.
  const beat = (pulses, from, to) => { P.voice.pulses = pulses.slice(); const out = []; for (let f = from; f <= to; f++) out.push(at(20 + (f + 0.5) / 30).join('+')); return out.join(' '); };
  const count = (a, b) => Array.from({ length: b - a + 1 }, (_, k) => a + k);
  check('in reach: one ring, its 30 frames in a second', beat([20], 0, 31) === `${count(0, 29).join(' ')}  `, beat([20], 0, 31));
  check('near: a second one 0.3 s after it', beat([20, 20.3], 0, 38) === count(0, 38).map((f) => [f, f - 9].filter((v) => v >= 0 && v <= 30).join('+')).join(' '), beat([20, 20.3], 0, 38));
  P.voice.pulses = [20, 20.3];
  check('over: none left, and the map is not drawn on for it', at(21.4).length === 0 && P.voice.pulses.length === 0 && !P.frameAnimated);
  const place = (more = {}) => { Object.assign(P.state, { live: [100, 200, 300], shown: { x: 110, z: 310 }, layer: 'surface', dungeon: null, linkDungeon: null }, more); P.voice.pulses = [20]; return at(20.3).length ? [drawn[0].x, drawn[0].y] : null; };
  check('it stands where Link\'s arrow does, and goes with it', same(place(), [220, 620]) && same(place({ shown: { x: 120, z: 330 } }), [240, 660]) && same(place({ shown: null }), [200, 600]), [place(), place({ shown: null })]);
  check('nobody knows where Link is: none', place({ live: null }) === null);
  const temple = { key: 'LargeDungeonWind' };
  check('a temple\'s map: only while he is in that one', place({ dungeon: temple }) === null && place({ dungeon: temple, linkDungeon: { key: 'LargeDungeonFire' } }) === null && same(place({ dungeon: temple, linkDungeon: { ...temple } }), [220, 620]));
  check('... and on another of its floors, or another layer\'s map, round his hollow arrow', same(place({ dungeon: { ...temple, floor: 1 }, linkDungeon: { ...temple, floor: 2 } }), [220, 620]) && same(place({ layer: 'sky', shown: { x: 110, z: 310, layer: 'surface' } }), [220, 620]));
  P.gone = true;
  check('gone in a fast travel, his arrow with him: none', place() === null);
  P.gone = false;
  place();
  const usual = drawn[0].px;
  P.arrow = 1.05;
  place();
  check('as large as the ring of an icon clicked, and smaller where his arrow is', near(usual, P.WARP_KINDS.decide.px(), 1e-9) && near(drawn[0].px, usual / 2, 1e-9), [usual, drawn[0].px]);
  check('all of it over before the next beat', 0.3 + 31 / 30 < P.VOICE_BEAT);
  // Where he is off the map in view the map is left still, as nothing of the ring is on it: 1.5 times the game's 91.8 across at its widest,
  // and as much larger as its glow's picture is (138 of 114), so 83.3 x 0.8 = 66.7 from its middle.
  const seenAt = (sx, sy) => { drawn.length = 0; P.state.shown = { x: sx / 2, z: sy / 2 }; P.voice.pulses = [9]; P.frameAnimated = false; P.drawVoicePulse(9.2); return [drawn.length, P.frameAnimated, P.voice.pulses.length].join(); };
  P.arrow = 2.1;
  const spots = [[450, 350], [-66, 350], [-68, 350], [450, -66], [450, -68], [966, 350], [968, 350], [450, 766], [450, 768]].map(([x, y]) => seenAt(x, y));
  check('... with him off the map in view: it goes on, but nothing is drawn, and the map is not drawn for it', spots.join(' ') === '1,true,1 1,true,1 0,false,1 1,true,1 0,false,1 1,true,1 0,false,1 1,true,1 0,false,1', spots);
}

// ---- drawn

const code = [
  fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'gl.js'), 'utf8'),
  `var W = 200, H = 200, PARTS = { PaMapIconBtnTemplate_00: ${JSON.stringify(CLICK)} }, images = new Map(), icon = (name) => { const im = images.get(name); return im && im.ok ? im.img : null; };
   var state = { live: [0, 0, 0], shown: { x: 0, z: 0 }, layer: 'surface', dungeon: null, linkDungeon: null }, voice = { pulses: [] }, draw = () => {}, frameAnimated = false, linkWarpLook = () => ({ scale: 1, alpha: 1 }), toScreen = () => [W / 2, H / 2], mapView = { w: W, h: H };
   var PLAYER = { scale: 2.1 }, playerScale = () => 2.1, iconScale = () => 1, drawPart = (...a) => drawPartGL(...a);
   var LINEAR = Array.from({ length: 256 }, (_, v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4)), toSRGB = (l) => { const v = Math.min(1, Math.max(0, l)); return Math.round(255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055)); };`,
  cutParts(['images.js', 'mapgl.js', 'travel.js', 'voice.js'], ['UI_FPS', 'curveAt', 'layerLook', 'partLooks', 'partLookCount', 'partLayers', 'turnOf', 'drawPartGL', 'WARP_KINDS', 'VOICE_GREEN', 'VOICE_BLUR', 'VOICE_FAINT', 'voicePulsePart', 'voiceUnseen', 'drawVoicePulse', 'VOICE_GROUND', 'voiceBeams', 'voiceBeam', 'voiceBeamAt', 'voiceRingPicture']),
].join('\n');

// Runs in the page. `real`: the game's own beam, where this computer has it (a data: address).
async function inPage(real) {
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  if (!GLR.init(canvas)) return { none: String(GLR.failure) };
  const gl = canvas.getContext('webgl2'), MID = W / 2, linear = (v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4);
  // A beam as the game's: a circle 0.868 of its picture across and 5 of its 114 pixels wide, brighter and fainter round it.
  const paint = async (w, h, f) => { const im = new ImageData(w, h); for (let i = 0; i < w * h; i++) im.data.set([255, 255, 255, Math.round(255 * Math.max(0, Math.min(1, f(i % w + 0.5 - w / 2, Math.floor(i / w) + 0.5 - h / 2))))], 4 * i);
                                     return createImageBitmap(im, { premultiplyAlpha: 'none', colorSpaceConversion: 'none' }); };
  images.set('beam~s', { ok: true, img: await paint(114, 114, (x, y) => Math.min(1, Math.max(0, 3.2 - Math.abs(Math.hypot(x, y) - 49.5))) * (0.62 + 0.38 * Math.cos(2 * Math.atan2(y, x) + 0.6) + 0.12 * Math.cos(5 * Math.atan2(y, x)))) });
  images.set('line~s', { ok: true, img: await paint(64, 8, (x) => 1 - Math.abs(x) / 32) });
  const frame = (ground, f) => {
    GLR.begin(W, H, 1, ground.map(linear)); f(); GLR.end();
    const px = new Uint8Array(W * H * 4); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, px);
    return (x, y) => { const i = 4 * ((H - 1 - Math.floor(y)) * W + Math.floor(x)); return [px[i], px[i + 1], px[i + 2]]; };
  };
  const now = 50, pulse = (f) => () => { voice.pulses = [now - (f + 0.5) / 30]; drawVoicePulse(now); };
  // (the white ring: the click's own; the gold: the same in the colours of the pinned icons' ring, PaMapIconChallenge_00)
  const white = (f) => () => drawPartGL('PaMapIconBtnTemplate_00', MID, MID, 1, { frames: { DecideEffect: f, Select: 1 }, hide: ['P_EfLine_01', 'P_EfLine_02'], time: 0 });
  const pinned = JSON.parse(JSON.stringify(PARTS.PaMapIconBtnTemplate_00));
  Object.assign(pinned.layers[0], { color: [255, 229, 62, 239], black: [17, 9, 0, 165] });
  PARTS.pinned = pinned;
  const gold = (f) => () => drawPartGL('pinned', MID, MID, 1, { frames: { DecideEffect: f, Select: 1 }, hide: ['P_EfLine_01', 'P_EfLine_02'], time: 0 });
  const across = (f) => { const q = layerLook(PARTS.PaMapIconBtnTemplate_00, PARTS.PaMapIconBtnTemplate_00.layers[0], { frames: { DecideEffect: f, Select: 1 } }, 0); return q.w; };
  const sum = (c) => c[0] + c[1] + c[2], mean = (list) => list.reduce((a, b) => a + b, 0) / list.length;
  const round = (at, R, reach) => Array.from({ length: 360 }, (_, a) => { let best = [0, 0, 0]; for (let r = R - reach; r <= R + reach; r += 0.5) { const c = at(MID + r * Math.cos(a * Math.PI / 180), MID + r * Math.sin(a * Math.PI / 180)); if (sum(c) > sum(best)) best = c; } return best; });
  const colour = (list) => { const top = list.slice().sort((a, b) => sum(b) - sum(a)).slice(0, 200); return [0, 1, 2].map((k) => mean(top.map((c) => c[k]))); };
  const lab = (c) => { const [r, g, b] = c.map(linear), f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
    const X = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047), Y = f(0.2126 * r + 0.7152 * g + 0.0722 * b), Z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883); return [116 * Y - 16, 500 * (X - Y), 200 * (Y - Z)]; };
  const apart = (a, b) => { const p = lab(a), q = lab(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); };

  const out = { grounds: [] }, R = (f) => across(f) * 0.868 / 2;
  const GROUNDS = [['brown land', [72, 57, 16]], ['pale land', [125, 116, 84]], ['the Depths', [159, 145, 176]], ['the sky', [142, 143, 125]], ['black', [0, 0, 0]]];
  for (const [name, ground] of GROUNDS) {
    const g = colour(round(frame(ground, pulse(9)), R(9), 3)), w = colour(round(frame(ground, white(9)), R(9), 3)), y = colour(round(frame(ground, gold(9)), R(9), 3));
    out.grounds.push([name, g.map(Math.round), +apart(g, w).toFixed(1), +apart(g, y).toFixed(1), +apart(w, y).toFixed(1)]);
  }
  // Its glow, on black, where the faintest light shows: how bright it is outwards from the ring, and at the border of its picture.
  const black = frame([0, 0, 0], pulse(9)), light = (r) => mean(round(black, R(9) + r, 0).map((c) => c[1])), wide = across(9) * icon('VoicePulse~s').width / 114 / 2;
  out.fades = [4, 6, 8, 10, 12, 14, 17].map((r) => Math.round(light(r)));
  out.border = 0;
  for (let k = -wide; k <= wide; k += 1) for (const s of [-wide + 1.5, wide - 1.5]) out.border = Math.max(out.border, ...black(MID + k, MID + s), ...black(MID + s, MID + k));
  out.beyond = Math.max(...Array.from({ length: W }, (_, x) => (Math.abs(x + 0.5 - MID) > wide + 1 ? Math.max(...black(x, MID)) : 0)));
  // Alone: its light where it is brightest, and where the ring has broken up there is less of it. (Late in its time, by the ring drawn alone.)
  const [soft, ring] = PARTS.VoicePulse.layers, only = (l, f) => { PARTS.VoicePulse.layers = [l]; const at = frame([0, 0, 0], pulse(f)); PARTS.VoicePulse.layers = [soft, ring]; return round(at, R(f), 2).map((c) => linear(c[1])); };
  out.light = +(Math.max(...only(soft, 9)) / PARTS.VoicePulse.states.DecideEffect[9].P_Glow.alpha_mul).toFixed(3);
  const dashes = only(ring, 17), halo = only(soft, 17), gaps = halo.filter((_, a) => dashes[a] < 0.02), full = halo.filter((_, a) => dashes[a] > 0.3);
  out.broken = [gaps.length, full.length, +(mean(gaps) / mean(full)).toFixed(2)];
  // The ring of a page: laid on that page's ground by the browser, against the map's own on the same ground (once with the made-up beam, once
  // with the game's). How far any pixel is off, and all of them on the whole where either has a ring; how much there is of it; and its border.
  const N = 160;
  const compare = (which, GROUND = VOICE_GROUND['.vbhead']) => {
    const at = [N / 2, N / 2], big = layerLook(PARTS.VoicePulse, PARTS.VoicePulse.layers[0], { frames: { DecideEffect: 30, Select: 1 } }, 0).w, px = N / big, rows = [];
    for (const fs of which) {
      const map = frame(GROUND, () => { voice.pulses = []; for (const f of fs) drawPartGL('VoicePulse', MID, MID, px, { frames: { DecideEffect: f, Select: 1 }, time: 0 }); });
      const im = voiceRingPicture(N, fs, GROUND), one = document.createElement('canvas'), page = document.createElement('canvas');
      one.width = one.height = page.width = page.height = N;
      one.getContext('2d').putImageData(im, 0, 0);
      const c = page.getContext('2d', { willReadFrequently: true });
      c.fillStyle = `rgb(${GROUND})`; c.fillRect(0, 0, N, N); c.drawImage(one, 0, 0);
      const d = c.getImageData(0, 0, N, N).data;
      let most = 0, all = 0, n = 0, border = 0;
      for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
        const a = map(MID - at[0] + x, MID - at[1] + y), b = [0, 1, 2].map((k) => d[4 * (y * N + x) + k]), far = Math.max(...a.map((v, k) => Math.abs(v - b[k])));
        most = Math.max(most, far);
        if (Math.max(...a.map((v, k) => Math.abs(v - GROUND[k])), ...b.map((v, k) => Math.abs(v - GROUND[k]))) > 12) { all += far; n++; }
        if (!x || !y || x === N - 1 || y === N - 1) border = Math.max(border, im.data[4 * (y * N + x) + 3]);
      }
      rows.push([fs.join('+'), most, +(all / n).toFixed(2), n, border]);
    }
    return rows;
  };
  const STEPS = [[7], [9], [13], [17], [21], [15, 6], [23, 14]];
  out.page = compare(STEPS);
  out.foot = compare(STEPS, VOICE_GROUND['.vsensor']);
  // The same on the game's own picture, whose blurred beam's brightest point is the one number in the code measured on it.
  if (real) {
    const im = new Image(); im.src = real; await im.decode();
    const c = document.createElement('canvas'), n = c.width = c.height = im.width + 24, g = c.getContext('2d'); g.filter = 'blur(3px)'; g.drawImage(im, 12, 12);
    const d = g.getImageData(0, 0, n, n).data; let top = 0; for (let i = 3; i < d.length; i += 4) top = Math.max(top, d[i]);
    out.real = [im.width, +(top / 255 * soft.alpha).toFixed(3)];
    images.set('beam~s', { ok: true, img: im });
    delete PARTS.VoicePulse; partLooks.clear(); GLR.release && GLR.release(im); voiceBeams.clear(); voicePulsePart();
    out.pageReal = [VOICE_GROUND['.vbhead'], VOICE_GROUND['.vsensor']].map((ground) => compare(STEPS, ground));
  }
  out.error = gl.getError();
  return out;
}

(async () => {
  inThePage();
  const file = path.join(__dirname, '..', 'cache', 'icons', 'G_Beam~s.png'), real = fs.existsSync(file) ? `data:image/png;base64,${fs.readFileSync(file).toString('base64')}` : '';
  const r = await onCard(code, `() => (${inPage})(${JSON.stringify(real)})`);
  if (!check('the map\'s drawing starts (its shaders compile)', !r.none, r.none) || !check('the page ran it', !r.threw, r.threw)) done();
  if (process.argv[2] === 'show') console.log(r);
  check('no graphics error', r.error === 0, r.error);
  check('green on every ground: more of it than of red and of blue', r.grounds.every(([, [R, G, B]]) => G > R + 25 && G > B + 15), r.grounds);
  // (a difference of 2 is just seen side by side; the white and the gold ring are 7 apart on the Depths' pale ground, 47 on the brown land)
  check('... and not to be taken for the ring of an icon clicked, nor of one pinned', r.grounds.every(([, , w, y]) => w >= 20 && y >= 20), r.grounds);
  check('its glow: as faint as the one round the sensor\'s icon on the game\'s map', near(r.light, ICON_LIGHT, 0.012), [r.light, ICON_LIGHT]);
  check('... strongest at the ring, fading outwards to nothing', r.fades[0] > 40 && r.fades.every((v, k) => !k || v < r.fades[k - 1] || v === 0) && r.fades.at(-1) <= 1, r.fades);
  check('... before its picture ends: no square round the ring', r.border <= 1 && r.beyond === 0, [r.border, r.beyond]);
  check('... and less of it where the ring has broken up', r.broken[0] >= 10 && r.broken[1] >= 60 && r.broken[2] < 0.8, r.broken);
  if (r.real) check('... and as faint on the game\'s own picture of the ring', r.real[0] === SIDE && near(r.real[1], ICON_LIGHT, 0.003), r.real);
  else console.log('SKIP  the glow of the game\'s own picture (no cache/icons on this computer)');
  // (drawn smaller than its picture, at frames 6 to 9, a graphics card reads it from a smaller copy of the picture, and the page's own does not)
  const alike = (rows) => rows.length === 7 && rows.every(([frames, most, mean, n, border]) => n > 2500 && mean <= 2 && border === 0 && (/\b[6-9]\b/.test(frames) || most <= 4));
  check('the ring round the sensor\'s icon on the sheet: the map\'s own on that ground, and none of it cut off', alike(r.page), r.page);
  check('... on the book\'s page', alike(r.foot), r.foot);
  if (r.real) check('... with the game\'s own picture too, on either', r.pageReal.every(alike), r.pageReal);
  done();
})();
