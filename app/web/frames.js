// When the map is drawn: draw() and the frame loop (animate), the 30 fps / Unlocked setting, and Link's live
// readings interpolated between them.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- drawing

// A redraw asked for: done once, in the next frame. Once the frame loop runs (animate), it does it, so a frame is never
// drawn twice: Chrome showed a frame whose map was drawn twice (a mouse move's redraw on top of the loop's) as a mix of
// the two, every shrine's flash flaring white and its glow fading for that frame, a flicker while the mouse moved.
let pending = false, looping = false;
// Set while a frame is drawn by whatever on it plays an animation: frameAnimated for those that step at the game's
// UI_FPS (the icons' loops, their noise), frameSmooth for those that do not (a map change, a fast travel, an eased follow). animate()
// draws a frame again only when it would differ from the last one.
let frameAnimated = false, frameSmooth = false;
function draw() {
  if (pending) return;
  pending = true;
  if (!looping) requestAnimationFrame(() => { if (pending) { pending = false; render(); } });
}

// Link's glow pulses, so the map redraws continuously while he is on it. The game moves Link about every 13 ms,
// unevenly; readings come with the server's time of reading, and the arrow is drawn where Link was BEHIND seconds
// ago, interpolated between the readings around that moment, so it moves evenly at any display rate. 8 ms came out
// best on a recording of real play (spike/arrowsim.py on motion.tsv; both removed 2026-11-23 in the
// audit's research clean-up): as smooth as easing 12 ms toward the newest reading, with
// about 40% less lag. Turns go the short way round; a jump of over 60 units (fast travel) snaps.
const BEHIND = 0.008;
const readings = [];     // [{t (page clock, s), x, z, angle}], oldest first
let clockOffset = null;  // page clock minus server clock, from the fastest delivery seen

function addReading(res) {
  if (!res.pos || res.t == null) { readings.length = 0; return; }
  const now = performance.now() / 1000;
  const offset = now - res.t;
  // The smallest offset is the truest one (least delivery delay); a much larger one means the server restarted.
  if (clockOffset === null || offset < clockOffset || offset - clockOffset > 0.5) clockOffset = offset;
  const f = res.facing || [0, -1];
  const cam = res.camera ? Math.atan2(res.camera[0], -res.camera[1]) : null;
  const last = readings[readings.length - 1];
  if (res.warp == null && last && Math.hypot(res.pos[0] - last.x, res.pos[1] - last.y, res.pos[2] - last.z) > 60) {
    // Fast travel, where the game's warp state cannot be read: the warp where he left and where he arrives.
    linkLeaves(last.x, last.z, last.layer);
  }
  readings.push({ t: res.t + clockOffset, x: res.pos[0], y: res.pos[1], z: res.pos[2], angle: Math.atan2(f[0], -f[1]), cam,
                  layer: layerOf(res.pos) });
  if (readings.length > 64) readings.splice(0, readings.length - 64);
}

function wrapAngle(a) {
  return Math.atan2(Math.sin(a), Math.cos(a));
}

function interpolated(now) {
  if (!readings.length) return null;
  const t = now - BEHIND;
  let j = readings.length - 1;
  while (j > 0 && readings[j].t > t) j--;
  const a = readings[j], b = readings[j + 1];
  if (!b || t <= a.t) return { x: a.x, z: a.z, angle: a.angle, cam: a.cam };
  if (Math.hypot(b.x - a.x, b.z - a.z) > 60) return { x: b.x, z: b.z, angle: b.angle, cam: b.cam };
  const k = Math.min(1, (t - a.t) / (b.t - a.t));
  const turn = (p, q) => (p == null || q == null ? q : wrapAngle(p + wrapAngle(q - p) * k));
  return { x: a.x + (b.x - a.x) * k, z: a.z + (b.z - a.z) * k, angle: turn(a.angle, b.angle), cam: turn(a.cam, b.cam) };
}

const lastFrame = { key: '', step: -1, step30: -1 };
// The Legend tab's "Frame rate" (the player's choice, 2026-11-17): '30' draws the map at most 30 times a second, the
// game's own UI rate (UI_FPS, the icons' animations); 'max' at the screen's refresh rate. Measured in play beside the
// game (audit 2026-11-17): with the map following Link it drew up to 123 frames a second at up to 74% of a core, where
// its icons alone need 30 (21-27%). Moving the map with the mouse (dragging, the wheel) is drawn at full rate either
// way for INPUT_SMOOTH seconds after the last move, so the map stays under the pointer.
const FPS_KEY = 'totknotes.fps', INPUT_SMOOTH = 0.25;
let fpsPref = (() => { try { return localStorage.getItem(FPS_KEY) === 'max' ? 'max' : '30'; } catch (e) { return '30'; } })();
let inputAt = -1;
function fpsUI() {
  for (const b of document.querySelectorAll('#fpsrow button')) b.classList.toggle('on', b.dataset.fps === fpsPref);
}
for (const b of document.querySelectorAll('#fpsrow button')) {
  b.onclick = () => {
    fpsPref = b.dataset.fps;
    try { localStorage.setItem(FPS_KEY, fpsPref); } catch (e) { /* not kept */ }
    fpsUI();
  };
}
fpsUI();
// Why each frame of the last few seconds was drawn (asked: a draw() call; view: the map moved or zoomed; link: Link's
// arrow moved or turned; smooth: a map change, a fast travel or an eased follow; animated: an icon animation's 30 a
// second), for the report: a window that redraws more often than it should says why (the 118 to 131 a second seen
// twice during the audit of 2026-11-17 could not be traced after the fact).
const frameWhy = { start: performance.now() / 1000, n: { asked: 0, view: 0, link: 0, smooth: 0, animated: 0 }, last: null };
// And how long each step of the frame loop took in the same seconds, counted by the millisecond (the last: that long or longer):
// a map that lags because the game in front leaves it no time on the graphics card shows in these alone, in steps of 50 ms and
// more (docs/RESEARCH.md "The map waits for the graphics card when the game fills it").
const STEP_MOST = 250, frameSteps = { n: new Uint32Array(STEP_MOST + 1), at: null, last: null };
function noteStep(t) {
  if (frameSteps.at != null) frameSteps.n[Math.min(STEP_MOST, Math.round((t - frameSteps.at) * 1000))]++;
  frameSteps.at = t;
}
// What half of them stay within, what 95 in 100 do, and the longest; the count begins anew.
function takeSteps() {
  const all = frameSteps.n.reduce((a, v) => a + v, 0), out = [0.5, 0.95, 1].map((share) => { let ms = 0, seen = frameSteps.n[0]; while (seen < all * share) seen += frameSteps.n[++ms]; return ms; });
  frameSteps.n.fill(0);
  return all ? out : null;
}
function noteFrame(why, t) {
  frameWhy.n[why]++;
  if (t - frameWhy.start >= 5) {
    const secs = t - frameWhy.start;
    frameWhy.last = Object.fromEntries(Object.entries(frameWhy.n).map(([k, v]) => [k, Math.round(v / secs)]));
    frameWhy.start = t;
    for (const k in frameWhy.n) frameWhy.n[k] = 0;
    frameSteps.last = takeSteps();
  }
}
// The report's line on the map's window: how often it was drawn in those seconds and why, and how evenly the browser let it.
function framesSaid() {
  const f = frameWhy.last, total = Object.values(f).reduce((a, v) => a + v, 0), why = Object.entries(f).filter(([, v]) => v).map(([k, v]) => `${k} ${v}`).join(', ');
  const [half, most, longest] = frameSteps.last || [];
  return `${total} frames a second (${why || 'none'})` + (frameSteps.last ? `; steps of ${half} ms, 95 in 100 within ${most}, the longest ${longest}${longest === STEP_MOST ? ' or more' : ''}` : '');
}
function animate() {
  looping = true;
  const t = performance.now() / 1000, held = stepMapChange(t);
  noteStep(t);
  if (state.live) {
    state.shown = interpolated(t) || state.shown;
    travelStep(t);
    resumeFollow();
    if (!held && following() && state.shown) {
      // (On a fast travel the arrow, and so the map, stays where he left until the map change: travelStep.)
      const lay = state.shown.layer || layerOf(state.live);
      // (on a dungeon's map its layer stays: dungeon.js shows the world's again when he leaves)
      if (lay !== state.layer && !state.dungeon) setLayer(lay);
      // From a pin the map shows first, it eases onto Link (as the auto-zoom eases its scale).
      const e = followEase, k = e ? Math.exp(-(t - e.t) / PIN_ZOOM_EASE) : 0;
      if (e && k < 0.002) followEase = null;
      state.cx = state.shown.x + (e ? e.dx * k : 0);
      state.cz = state.shown.z + (e ? e.dz * k : 0);
      if (e) frameSmooth = true;
      zoomToPin(t);
    }
    applyPan();
  } else {
    state.shown = null;
  }
  {
    // A frame is drawn when Link (or the map following him) moved or turned, when the view changed, and as often as
    // the game's own animation frames step (30 a second) while one plays on the map; not when nothing changed.
    // Also with the game closed: this was skipped then unless something asked for a redraw, which only the dragons'
    // poll (twice a second) and the live reading (once a second) did, so the shrines' flash and every other icon
    // animation moved about 3 times a second instead of 30 (the "lag with the game closed", found 2026-11-09).
    const s = state.shown, f = state.facing;
    measureView();
    const key = `${state.cx},${state.cz},${state.scale},${state.layer},${mapView.w}x${mapView.h}x${devicePixelRatio}|` +
      (s ? `${s.x},${s.z},${s.angle},${s.cam}` : f ? f.join() : '');
    const step = Math.floor(performance.now() / 1000 * UI_FPS);
    const step30 = Math.floor(t * UI_FPS);
    const capped = fpsPref === '30' && t - inputAt > INPUT_SMOOTH && step30 === lastFrame.step30;
    if (!capped && (pending || key !== lastFrame.key || frameSmooth || (frameAnimated && step !== lastFrame.step))) {
      lastFrame.step30 = step30;
      const view = key.slice(0, key.indexOf('|')) !== lastFrame.key.slice(0, lastFrame.key.indexOf('|'));
      noteFrame(pending ? 'asked' : view ? 'view' : key !== lastFrame.key ? 'link' : frameSmooth ? 'smooth' : 'animated', t);
      pending = false;
      lastFrame.key = key;
      lastFrame.step = step;
      frameAnimated = frameSmooth = false;
      // (an error in one frame's drawing must not stop the loop: the map would freeze with no word, and draw() would
      // never ask for a frame again while `looping` says the loop runs)
      try { render(); } catch (e) { console.error(e); toRelease.length = 0; }
    }
  }
  requestAnimationFrame(animate);
}
