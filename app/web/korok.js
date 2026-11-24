// Korok puzzles (PLANNED.md "Next features" 1 to 3): what a Korok's puzzle is, a line between the two ends the map
// files link (a race's or a glide's start and its goal, where the Korok appears; a Korok to carry and its friend), the
// distances in its tooltip, and a line at the top of the map while Link stands at a puzzle's start. The kinds and ends
// come from the first run (importer.py korok_puzzles: only where the game's own objects and links prove them; a Korok
// whose puzzle they do not prove has no line and no words). A line follows its Korok's icon: shown while the icon is
// (Show undiscovered, the legend, the zoom, Hide completed), gone once the Korok is found.
'use strict';

// Where a line or the hint starts: a Korok to carry sits where it is ('from', the Korok itself; its marker is the
// save's record, which can be far from it), a race's or a glide's start is the other end ('link').
const korokFrom = (m) => (m.puzzle === 'carry' ? m.from || m.pos : m.link);
const korokTo = (m) => (m.puzzle === 'carry' ? m.link : m.pos);

// Each kind's words, the app's own (the game names no kinds). race: the goal has a time limit (TimeLimit); glide: the
// start is always higher than the goal (3 to 65 m).
const KOROK_PUZZLES = {
  rock: 'Under a rock: lift it.',
  bottle: 'A Korok in a bottle: pull out the plug.',
  target: 'Shoot the target.',
  pinwheel: 'Shoot the targets around the pinwheel.',
  stones: 'Complete the circle of stones.',
  pattern: 'Complete the pattern of rocks.',
  plate: 'Offering plates: put the same fruit on the empty plate.',
  race: 'A race against the clock, from its start to the goal.',
  glide: 'From its start, high up, land on the goal below.',
  carry: 'Carry this Korok to its friend.',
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
  if (m.link) rows.push(m.puzzle === 'carry' ? `Its friend: ${wayTo(korokFrom(m), m.link)}.` : `Its start: ${wayTo(m.pos, m.link)}.`);
  if (state.live && layerOf(state.live) === m.layer) rows.push(`From Link: ${wayTo(state.live, m.pos)}.`);
  return rows;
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
      if (m.puzzle === 'carry' && !state.showUndiscovered) continue;
      const start = korokFrom(m), end = korokTo(m);
      if (Math.hypot(start[0] - live[0], start[2] - live[2]) > KOROK_AT_START || Math.abs(start[1] - live[1]) > KOROK_AT_START) continue;
      text = m.puzzle === 'carry' ? `A Korok to carry: its friend is ${wayTo(live, end)}.`
        : m.puzzle === 'race' ? `At the start of a Korok race: the goal is ${wayTo(live, end)}.`
          : `At the start of a Korok glide: the goal is ${wayTo(live, end)}.`;
      break;
    }
  }
  if (text === korokHintText) return;
  korokHintText = text;
  const el = $('korokhint');
  el.textContent = text;
  el.hidden = !text;
}
