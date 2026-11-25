// Korok puzzles (PLANNED.md "Next features" 1 to 3): what a Korok's puzzle is, a picture of its object drawn from the
// game's model, a line between the two ends the map files link (a race's or a glide's start and its goal, where the
// Korok appears; a silhouette's stone block and the place it fits; a Korok to carry and its friend), the distances in
// its tooltip, and a line at the foot of the map while Link stands at a puzzle's start. The kinds are the game's own
// names (importer.py HIDE_TYPES), the objects and ends come from the first run (importer.py korok_puzzles). A line
// follows its Korok's icon: shown while the icon is (Show undiscovered, the legend, the zoom, Hide completed), gone once
// the Korok is found.
'use strict';

// Where a line or the hint starts: a Korok to carry sits where it is ('from', the Korok itself; its marker is the
// save's record, which can be far from it); a race's or a glide's start and a silhouette's block are the other end
// ('link'), and the line goes from there to the Korok.
const korokFrom = (m) => (m.puzzle === 'KorokCarry' ? m.from || m.pos : m.link);
const korokTo = (m) => (m.puzzle === 'KorokCarry' ? m.link : m.pos);
// What the tooltip calls a line's other end.
const KOROK_END = { TimeLimitRing: 'Its start', AirlyJump: 'Its start', SilhouettePazzle: 'Its stone block', KorokCarry: 'Its friend' };

// Each kind's words: the app's own, saying what the game's name for it says (importer.py HIDE_TYPES), checked against
// the objects the game places at those Koroks and their models (docs/RESEARCH.md 'Korok puzzles'). TimeLimitRing's
// goals have a time limit; AirlyJump's start is always 3 to 65 m above its goal. CeilingClipper and StickWall: what to
// do told by the player, who solved them in the game (2026-11-24; StickWall's object is a Korok platform,
// FldObj_KorokGoalBlock_A_01, on the side of a wall).
const KOROK_PUZZLES = {
  LiftUpRock: 'Under a rock: lift it.',
  LeafEffect: 'Look for swirling leaves nearby and go to them.',
  Diving: 'Dive into the water here.',
  TrackingFlower: 'Touch the yellow flower, then follow the flowers that appear.',
  TimeLimitRing: 'A race against the clock: touch the stump at its start, then reach the ring in time.',
  InvisibleKorok: 'An invisible Korok moves along a path here: find it.',
  MissingRock: 'A rock is missing from the pattern: put one in its place.',
  Offering: 'Offering plates: put the same fruit on the empty plate.',
  KorokTarget: 'Shoot all the targets around the pinwheel.',
  QuietlyTarget: 'Shoot the target.',
  QuietlyPot: 'A Korok in an acorn pot: break it.',
  AirlyJump: 'From the stump at its start, glide down onto the target stump.',
  JizoUnderTheRoof: 'Give the little statue a roof over its head.',
  RepairAbandonedBuilding: 'Repair the broken-down building.',
  EscapeFlower: 'A flower that runs away: catch it.',
  SilhouettePazzle: 'Stones outline a shape: put the matching stone block in it.',
  KorokCatch: 'Catch the Korok.',
  PetitKorokCatch: 'Catch the dandelion seed.',
  PullOutPlug: 'A Korok in a bottle: pull out the plug.',
  CeilingClipper: 'Use Ascend to rise up through the wooden log in the ceiling.',
  StickWall: 'Cling onto the Korok platform on the side of the wall.',
  ReturnPushRock: 'Push the rock back to its place by the forked stick.',
  BelRings: 'Ring the bell.',
  KorokCarry: 'Carry this Korok to its friend.',
};
// The puzzles Link starts somewhere else (korokHint).
const KOROK_HINTS = {
  TimeLimitRing: (way) => `At the start of a Korok race: the ring is ${way}.`,
  AirlyJump: (way) => `At the start of a Korok glide: the target is ${way}.`,
  KorokCarry: (way) => `A Korok to carry: its friend is ${way}.`,
};
const KOROK_AT_START = 6;          // m from a start (across and up) at which Link counts as standing there

// A direction and distance in words: "73 m north-east, 12 m below", "6.4 km west" (north is -z; heights within 2 m are
// not said).
function wayTo(from, to) {
  const dx = to[0] - from[0], dz = to[2] - from[2], dy = to[1] - from[1];
  const d = Math.round(Math.hypot(dx, dz));
  const dirs = ['north', 'north-east', 'east', 'south-east', 'south', 'south-west', 'west', 'north-west'];
  const dir = dirs[Math.round(((Math.atan2(dx, -dz) * 180 / Math.PI) + 360) % 360 / 45) % 8];
  const up = Math.abs(dy) < 2 ? '' : `, ${Math.round(Math.abs(dy))} m ${dy > 0 ? 'above' : 'below'}`;
  const far = d >= 1000 ? `${(d / 1000).toFixed(1)} km` : `${d} m`;
  return d < 2 ? `here${up}` : `${far} ${dir}${up}`;
}

// The tooltip's lines for a Korok: its puzzle, the other end of its line, and where it is from Link.
function korokTipRows(m) {
  const rows = [];
  if (m.puzzle && KOROK_PUZZLES[m.puzzle]) rows.push(KOROK_PUZZLES[m.puzzle]);
  // (from the Korok: a carried one is where it sits, 'from'; the others are the marker)
  const at = m.puzzle === 'KorokCarry' ? korokFrom(m) : m.pos;
  if (m.link && KOROK_END[m.puzzle]) rows.push(`${KOROK_END[m.puzzle]}: ${wayTo(at, m.link)}.`);
  if (state.live && layerOf(state.live) === m.layer) rows.push(`From Link: ${wayTo(state.live, m.pos)}.`);
  return rows;
}

// The picture of a Korok's puzzle object (m.obj, an actor the first run found at it; for a dive, m.scene: the ring of
// pads it floats over, each model where the map places it), drawn from the game's models by the Autobuild renderer
// (build3d.js, as the game draws its build pictures), once per object (per ring) and kept. The tooltip shows it once
// drawn: the first hover asks for it and the tooltip is filled again when it is ready.
const KOROK_ONE = [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0];
const korokPics = new Map();         // obj or ring -> data URL ('' if it cannot be drawn), or the promise while it is drawn
function korokPicture(m) {
  if (m.fx) return korokEffect(m);
  if (!(m.obj || m.scene) || typeof build3dPicture !== 'function') return '';
  const parts = m.scene ? m.scene.map(([actor, mm]) => ({ actor, m: mm })) : [{ actor: m.obj, m: KOROK_ONE }];
  const key = m.scene ? JSON.stringify(m.scene) : m.obj;
  const got = korokPics.get(key);
  if (typeof got === 'string') return got ? `<img class="kpic" src="${got}" alt="">` : '';
  if (!got) {
    // A model with a shape whose colour cannot be had would be drawn plain white, which is not how the game shows it:
    // no picture then. (The Korok rocks' colour is a layer of the ground's texture array, which partmodel.py exports
    // since 2026-11-24.)
    const actors = [...new Set(parts.map((p) => p.actor))];
    korokPics.set(key, Promise.all(actors.map((a) => getJSON(`/api/autobuild/part?a=${encodeURIComponent(a)}`)))
      .then((infos) => (infos.every((info) => info && info.shapes && info.shapes.every((sh) => sh.albedo))
        ? build3dPicture(`korok:${key}`, parts) : ''))
      .then((url) => {
        korokPics.set(key, url || '');
        try {
          if (url && state.mouse && !$('tip').hidden) hoverAt(...state.mouse);
        } catch (e) { /* (the tooltip is filled again at the next mouse move) */ }
      }, () => korokPics.delete(key)));       // (the server not reached: asked again at the next hover)
  }
  return '';
}

// The swirling leaves and the invisible Korok are effects, not objects: their picture is the effect's own textures
// (m.fx: [[texture, frames], ...], importer.py from app/korokfx.py; /assets/effects/<texture>.png), side by side: the
// leaf, the sparkle and, for the invisible Korok, the glow. A texture of several frames (the sparkle's three) is played
// as a loop, KOROK_FX_FRAME seconds a frame: the emitter's own speed is not read (an approximation, the only one here).
const KOROK_FX_FRAME = 0.12;
function korokEffect(m) {
  const url = (n) => `/assets/effects/${encodeURIComponent(n).replace(/[()']/g, (c) => `%${c.charCodeAt(0).toString(16)}`)}.png`;
  return '<div class="kfx">' + m.fx.map(([n, frames]) => (frames > 1
    ? `<span class="kfxa" style="background-image:url('${url(n)}');background-size:${frames * 100}% 100%;` +
      `animation-timing-function:steps(${frames}, jump-none);animation-duration:${(frames * KOROK_FX_FRAME).toFixed(2)}s"></span>`
    : `<img src="${url(n)}" alt="" onerror="this.remove()">`)).join('') + '</div>';
}

// The markers with a line, found once the markers are in (their indices into state.markers).
let korokLinked = null;
function korokLinks() {
  if (!korokLinked || korokLinked.from !== state.markers) {
    korokLinked = { from: state.markers, at: [] };
    state.markers.forEach((m, i) => { if (m.link && (m.type === 'korok' || m.type === 'korok_carry')) korokLinked.at.push(i); });
  }
  return korokLinked.at;
}

// The lines, under the icons, through the same line masks as Hero's Path (gl.js pathBegin ... pathEnd): made again
// only when the set of lines shown changes, and not drawn at all while none crosses the view (the mask's blur passes
// are then skipped; with 150 lines in view a frame took 2.01 ms against 2.00 without them, measured 2026-11-24 at
// 1400 x 900, 1.5x). The game draws no such lines, so their look is the app's own: gold, apart from Hero's Path's
// green (heropath.js, the game's colours).
const KOROK_LINE = { width: 2.5, bg: [40, 26, 0], fg: [235, 190, 70], glow: [255, 196, 40], glowAlpha: 0.45, blur: 2.5 };
let korokLineKey = '';
function drawKorokLinesGL() {
  const shown = [];
  const w = canvas.clientWidth, h = canvas.clientHeight;
  let inView = false;
  for (const i of korokLinks()) {
    const s = markerShown(i);
    if (!s || s[1]) continue;
    shown.push(i);
    if (!inView) {
      const m = state.markers[i], [ax, ay] = toScreen(korokFrom(m)[0], korokFrom(m)[2]), [bx, by] = toScreen(korokTo(m)[0], korokTo(m)[2]);
      inView = Math.max(ax, bx) >= 0 && Math.min(ax, bx) <= w && Math.max(ay, by) >= 0 && Math.min(ay, by) <= h;
    }
  }
  if (!shown.length || !inView) return;
  const key = shown.join(',');
  if (key !== korokLineKey) {
    const segs = new Float32Array(5 * shown.length);
    shown.forEach((i, k) => {
      const m = state.markers[i];
      const a = korokFrom(m), b = korokTo(m);
      segs.set([a[0], a[2], b[0], b[2], 0], 5 * k);
    });
    GLR.setLines('korok', segs);
    korokLineKey = key;
  }
  const lin = (c, a = 1) => [c[0] / 255 * a, c[1] / 255 * a, c[2] / 255 * a];
  const L = KOROK_LINE;
  GLR.pathBegin();
  GLR.pathLines('korok', state.cx, state.cz, state.scale, L.width * iconScale(), [0, 1, 0, 0]);
  GLR.pathLines('korok', state.cx, state.cz, state.scale, (L.width + 2) * iconScale(), [1, 0, 0, 0]);
  GLR.pathEnd(lin(L.bg), lin(L.fg), lin(L.glow, L.glowAlpha), L.blur * iconScale());
}

// While Link stands at the start of a puzzle not yet solved (a race's or a glide's start, a Korok to carry): what to
// do and where to, at the foot of the map. Only for a kind the legend shows. A race's or glide's start does not wait
// for Show undiscovered (the game shows him the start's object and, once started, the goal); a Korok to carry does,
// as the game never shows where its friend is.
let korokHintText = '';
function korokHint() {
  let text = '';
  const live = state.live;
  if (live) {
    const layer = layerOf(live);
    for (const i of korokLinks()) {
      const m = state.markers[i];
      if (m.layer !== layer || state.done[i] === '1') continue;
      if (state.solo ? state.solo !== m.type : !state.enabled[m.type]) continue;
      if (m.puzzle === 'KorokCarry' && !state.showUndiscovered) continue;
      if (!KOROK_HINTS[m.puzzle]) continue;
      const start = korokFrom(m), end = korokTo(m);
      if (Math.hypot(start[0] - live[0], start[2] - live[2]) > KOROK_AT_START || Math.abs(start[1] - live[1]) > KOROK_AT_START) continue;
      text = KOROK_HINTS[m.puzzle](wayTo(live, end));
      break;
    }
  }
  if (text === korokHintText) return;
  korokHintText = text;
  const el = $('korokhint');
  el.textContent = text;
  el.hidden = !text;
}
