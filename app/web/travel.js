// Fast travel on the game's own loading-screen clock: the warps, the loading screen's frames (noteLoad), the
// travel's steps and the map change.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// Warps, with the game's own effects (each a part's animation, only its effect panes drawn):
//  link: fast travel, the Warp of PaLoadingFadeMapIconPlayer_00, the player icon of the loading screen's map, where
//        the game plays it (45 frames at 30 a second: a white streak spreading sideways, a fainter one inside it, and
//        a broken ring that grows and turns), drawn at the size that makes that part's arrow (72 layout pixels) Link's
//        arrow as this map draws it (48 at playerScale());
//  hero: Hero's Path playback where the path jumps, the Warp of the figure's own part, PaMapIconPlayerDLC_00 (the
//        same, its inner streak green);
//  decide: an icon chosen (clicked), the DecideEffect of PaMapIconBtnTemplate_00, the template at the centre of
//        every map icon (30 frames: a pale streak and a blue ring), at its Select size, as when a shrine is chosen.
const WARP_KINDS = {
  link: { part: 'PaLoadingFadeMapIconPlayer_00', anim: 'Warp', frames: 45, show: ['P_EfLine_12', 'P_EfLine_13', 'P_Effect_06'],
          px: () => playerScale() * 48 / 72 * iconScale() },
  hero: { part: 'PaMapIconPlayerDLC_00', anim: 'Warp', frames: 45, show: ['P_EfLine_12', 'P_EfLine_13', 'P_Effect_06'],
          px: () => iconScale() },
  decide: { part: 'PaMapIconBtnTemplate_00', anim: 'DecideEffect', frames: 30, show: ['P_Effect_00', 'P_EfLine_01', 'P_EfLine_02'],
            px: () => iconScale(), extra: { Select: 1 } },
};
const warps = [];

function addWarp(x, z, layer, kind = 'link', t0 = null) {
  warps.push({ x, z, layer, kind, t0: t0 == null ? performance.now() / 1000 : t0 });
  if (warps.length > 12) warps.shift();
  draw();
}

function drawWarps(now) {
  for (let i = warps.length - 1; i >= 0; i--) {
    const w = warps[i], k = WARP_KINDS[w.kind], part = PARTS && PARTS[k.part];
    const f = Math.floor((now - w.t0) * UI_FPS);
    if (!part || f > k.frames) { warps.splice(i, 1); continue; }
    if (w.layer !== state.layer) continue;
    if (!k.hide) k.hide = part.layers.map((l) => l.name).filter((n) => !k.show.includes(n));
    const [x, y] = toScreen(w.x, w.z);
    drawPart(k.part, x, y, k.px(), { frames: { [k.anim]: Math.max(0, f), ...(k.extra || {}) }, time: now, hide: k.hide });
  }
  // Played to its end even when nothing else moves.
  if (warps.length) draw();
}

// Link through fast travel, from the game's warp state (server: Live.WARP). That word is 1 while the game holds Link
// in one of its scenes: dissolving after Travel is confirmed and forming where he arrives, but also while he talks to
// someone (every word of his that changes with it changes the same way in a conversation). So a scene is taken for
// fast travel only once Link has been moved: when, after one started, he is more than 60 units from where he was a
// reading before (nothing but the game moving him goes that far between two readings) or on another map (a shrine). The warp then plays where he left, his arrow stays hidden through the loading screen,
// and when he forms where he travelled to the warp plays there and his arrow comes as the loading screen's In does.
// Hidden at most AWAY_MAX seconds, in case the end is missed. A conversation never moves him, so it shows nothing.
const linkWarp = { phase: null, t: 0, last: false, at: null, inT: -1, outT: -1, scene: null, prev: null, readable: false };
const AWAY_MAX = 45;

function noteWarp(res) {
  if (res.warp == null || !res.pos) return;
  linkWarp.readable = true;
  const now = performance.now() / 1000, rising = res.warp && !linkWarp.last;
  linkWarp.last = res.warp;
  if (rising && linkWarp.phase === 'away') {
    // He forms in the world: on a fast travel the loading screen's clock has brought him in already (travelStep), and
    // the travel on its timers waits for this (it is told here that he has formed).
    if (travel) travel.formed = true;
    else linkArrives(res.pos[0], res.pos[2], layerOf(res.pos), now);
  } else if (rising && !linkWarp.phase) {
    linkWarp.scene = { x: res.pos[0], y: res.pos[1], z: res.pos[2], layer: layerOf(res.pos), map: res.map, t: now };
  }
  const sc = linkWarp.scene, prev = linkWarp.prev;
  linkWarp.prev = { x: res.pos[0], y: res.pos[1], z: res.pos[2], map: res.map };
  if (sc && !linkWarp.phase && prev) {
    // (height counts: a fast travel to a light root straight below a shrine moves him 0 units across the map and the
    // map's name may stay the same, 2026-11-13)
    if (Math.hypot(res.pos[0] - prev.x, res.pos[1] - prev.y, res.pos[2] - prev.z) > 60 || (res.map && prev.map && res.map !== prev.map)) {
      // The map changes as the loading screen's does only when it has somewhere to go: going into a shrine or out
      // of its door leaves Link where he was on the map (inside one he is shown at the shrine: placeLive), and the
      // game shows no map on that loading screen either (asked 2026-11-13). Told here, from where the scene began
      // and where he is now, both as the map shows them; a fast travel out of a shrine goes far and fades.
      const far = Math.hypot(res.pos[0] - sc.x, res.pos[1] - sc.y, res.pos[2] - sc.z) > 60 || layerOf(res.pos) !== sc.layer;
      // Going into a shrine or out of it plays no warp (asked 2026-11-13): the game shows no map there, and Link's
      // arrow stays where the map shows him; only a travel that goes far plays them.
      if (far) linkLeaves(sc.x, sc.z, sc.layer, far);
      linkWarp.scene = null;
    } else if (!res.warp && now - sc.t > AWAY_MAX) {
      linkWarp.scene = null;
    }
  }
  if (linkWarp.phase && now - linkWarp.t > AWAY_MAX) { linkWarp.phase = null; linkWarp.inT = now; }
}

// The loading screen's own frame counters, where the game's can be read (server: loadingfade.py, `load` of the live
// reading): null where they cannot, {on: false} while the game has no loading screen, {on: true, st, warp, change, out}
// while it has one: the frames (30 a second) of the player icon's Warp, the map change and the screen's Out, null
// until each begins. Each animation's start on the page's clock is worked out from the frame it is at (the reading's
// time minus frame / 30, kept as the readings come), so the page follows the game's frames and not a delay.
const loadClock = { ok: false, on: false, opened: null, closed: false, closedAt: -1, warp0: null, change0: null, out0: null, frame: {},
                    dir: null, lay: null };
const LOAD_WAIT = 3;      // seconds a travel waits for the loading screen's frames before it goes on its timers (the screen
                          // is made a second before the game moves Link; a teleport with none must not hide the arrow long)
const LOAD_SPAN = 20;     // the screen is this travel's if it opened at most this long before Link's jump (the jump comes
                          // between 0.5 and 6 s after the game's word falls, the screen opens a second before it)

function noteLoad(res) {
  const ld = res.load, c = loadClock;
  c.ok = !!ld;
  if (!ld) {
    // The screen's frames cannot be read now (the reading lost them, the game closed): a screen that was open counts as
    // closed, so a travel that followed its frames ends (it waited for c.closed, which never came: the arrow stayed
    // hidden and the map redrew at full speed until the page reloaded, audit 2026-11-17 R-1). The next screen is a new one.
    // Only once they have been missing for LOAD_WAIT seconds: a single lost reading (loadingfade.poll gives none for
    // one read that failed) must not end a travel that follows the frames while the game's screen is still up.
    const now = performance.now() / 1000;
    if (c.on) {
      if (c.lostAt == null) c.lostAt = now;
      else if (now - c.lostAt >= LOAD_WAIT) {
        c.on = false;
        c.closed = true;
        c.closedAt = now;
        c.lostAt = null;
      }
    }
    return;
  }
  c.lostAt = null;
  if (ld.lay) c.lay = ld.lay;       // the layout's size (its root pane's), the unit of the pan
  if (ld.on && !c.on) c.dir = null;         // (a screen opening is a new travel's)
  if (ld.on && ld.pan && !c.dir && ld.warp != null && ld.warp >= 20) {
    // (not before the Warp's frame 20: the game sets the panes about its frame 16, and until then they may hold the last travel's)
    // The way the game pans this travel, from its two map panes: the new map's pane starts at plus 50 units along the
    // unit vector of Link's move (layout units, y up) and the old one's goes to minus that. Only the way is taken
    // (it stays the same through the pan): see panOf for the rest.
    const [p0, p1] = ld.pan, n0 = Math.hypot(p0[0], p0[1]), n1 = Math.hypot(p1[0], p1[1]);
    if (n1 > 10) c.dir = { x: p1[0] / n1, y: p1[1] / n1 };
    else if (n0 > 10) c.dir = { x: -p0[0] / n0, y: -p0[1] / n0 };
  }
  if (res.t == null || clockOffset == null) return;
  const at = res.t + clockOffset;       // the page's clock at the reading
  if (ld.on) {
    if (!c.on) {
      c.on = true;
      c.opened = at;
      c.closed = false;
      c.warp0 = c.change0 = c.out0 = null;
      c.frame = {};
      c.dir = null;
    }
    for (const [key, f] of [['warp0', ld.warp], ['change0', ld.change], ['out0', ld.out]]) {
      // (only while its frame moves: one that has played to its end stays at it)
      if (f == null || c.frame[key] === f) continue;
      // (a frame that goes back is the animation played again, not a new start: after a long load the loading screen's
      // icon warps in again once its map change is over, its Warp running from 0 a second time, SkyboundTOTK 2026-11-13;
      // taken for a start it put Link's arrow back on the map for a moment, hidden again as the replay moved the start)
      if (c.frame[key] != null && f < c.frame[key]) continue;
      c.frame[key] = f;
      const start = at - f / UI_FPS;
      c[key] = c[key] == null ? start : c[key] + (start - c[key]) * 0.3;
    }
  } else if (c.on) {
    c.on = false;
    c.closed = true;
    c.closedAt = at;
  }
}

// The loading screen icon's In at a time from its start (frames, fractional): {scale, alpha} of its arrow.
function warpIconLook(f) {
  const st = PARTS && PARTS.PaLoadingFadeMapIconPlayer_00 && PARTS.PaLoadingFadeMapIconPlayer_00.states.In;
  if (!st || f >= st.length - 1) return { scale: 1, alpha: 1 };
  const at = (i) => {
    const c = st[Math.max(0, Math.min(st.length - 1, i))].P_IconL_01 || {};
    return [c.w != null ? c.w / 72 : 1, c.alpha != null ? c.alpha : c.alpha_mul != null ? c.alpha_mul : 1];
  };
  const i = Math.floor(Math.max(0, f)), k = Math.max(0, f) - i, a = at(i), b = at(i + 1);
  return { scale: a[0] + (b[0] - a[0]) * k, alpha: a[1] + (b[1] - a[1]) * k };
}

// Link's arrow through a warp: null when hidden, else {scale, alpha}.
function linkWarpLook(now) {
  const n = () => (PARTS && PARTS.PaLoadingFadeMapIconPlayer_00 ? PARTS.PaLoadingFadeMapIconPlayer_00.states.In.length - 1 : 12);
  if (linkWarp.phase) {
    const f = n() - (now - linkWarp.outT) * UI_FPS;
    if (f <= 0) return null;
    draw();
    return warpIconLook(f);
  }
  const f = (now - linkWarp.inT) * UI_FPS;
  if (f < n()) { draw(); return warpIconLook(f); }
  return { scale: 1, alpha: 1 };
}

// Fast travel on the loading screen's own clock. Where the game's frame counters can be read (loadClock: the icon's
// Warp, the map change, the screen's Out) the travel follows them exactly: the icon goes when the game's Warp begins,
// the map changes as the game's MapChange does (the old map to frame 30, black at 70, the new one in by 110; where its
// counter does not move, from 23.4 frames after the Warp: changeStart), what is left of it when the screen's Out begins
// is played in the Out's frames so that the map is changed and panned as the screen goes (stepMapChange), and the travel
// ends when the screen closes; checked against pictures of
// the game window, whose darkest picture fell within 0.03 s of the counter's frame 70 in four travels (2026-11-13).
// Where they cannot be read the travel runs on the timers below, from the moment Link's position jumps (what the app
// sees): TRAVEL.out frames after it the icon's Warp plays and it goes, TRAVEL.change frames after that the map change
// starts, and when it has played its 140 frames the travel ends. TRAVEL.change is the game's: its MapChange began
// 23.3 to 23.4 frames after its Warp in four travels read from the counters (0.78 s; 21 to 24 in four more read
// slowly). TRAVEL.out, 12 frames, is what one recording of 2026-11-10 gave and is a guess: the Warp began 1.0 to 2.2 s
// after the screen opened in eight travels while the app's jump comes 0.5 to 0.9 s after it, so no delay after the
// jump is right for them all (up to 1.2 s apart), which is why the counters are read.
// The map follows the screen's fade only with Follow Link on; the arrow and the warps keep this timing either way.
const TRAVEL = { out: 12, change: 23.4 };
const FORM_WAIT = 15;       // seconds a travel on its timers waits for the game's word that Link has formed, after they end
const TRAVEL_MAX = 120;     // seconds after which a travel ends whatever the game says: over five times the timers' longest
                            // wait (TRAVEL, MAP_CHANGE and FORM_WAIT together come to about 21 s), so never a real one
let travel = null;          // {t0, from: {x, z, layer, angle, cam}, out, changed, far: whether the map has to go far, faded,
                            //  arrived: his new place (a dungeon's map) taken, dungeon.js dungeonArrive}

// Where the map change begins on the page's clock: where the game's counter for it is read, by it; where it is not (a
// build whose MapChange counter does not move, Weeping of the Empire: it read 0 on every travel), TRAVEL.change frames
// after the Warp, as it began in every build that was read (23.3 to 23.4 on 1.4.3, 23 to 24.5 on 1.1.0); and never
// after the screen's Out, which the whole change is then fitted into (see stepMapChange).
function changeStart() {
  const c = loadClock;
  let t = c.change0 != null ? c.change0 : c.warp0 != null ? c.warp0 + TRAVEL.change / UI_FPS : null;
  if (t != null && c.out0 != null && c.out0 < t) t = c.out0;
  return t;
}

function linkLeaves(x, z, layer, far = true) {
  const s = state.shown;
  // (a loading screen long closed is not this travel's)
  if (loadClock.closed && performance.now() / 1000 - loadClock.closedAt > 2) loadClock.opened = null;
  travel = { t0: performance.now() / 1000, begun: performance.now() / 1000, from: { x, z, layer, angle: s ? s.angle : 0, cam: s ? s.cam : null },
             out: false, changed: false, far };
  linkWarp.phase = 'away';
  linkWarp.t = travel.t0;
  linkWarp.outT = travel.t0 + TRAVEL.out / UI_FPS;     // the arrow full size until its In plays backwards
  draw();
}

function linkArrives(x, z, layer, now) {
  addWarp(x, z, layer);
  linkWarp.phase = null;
  linkWarp.inT = now;
}

// One frame of a fast travel: the warp out, the map change, the warp in, each on time. While he is away the arrow
// stays where he left (it shrinks there and is then hidden), and so does the map when it follows him.
function travelStep(now) {
  const tr = travel;
  if (!tr) return;
  // Where the game's own frames can be read (loadClock), the travel follows them: the icon goes when the game's Warp
  // begins, the map changes when its MapChange does, the screen ends when the game's closes. It waits for the screen
  // up to LOAD_WAIT seconds from Link's jump and goes on the timers below if none comes (and where the frames cannot
  // be read: those are approximate, TRAVEL).
  const c = loadClock;
  const mine = c.opened != null && c.opened >= tr.t0 - LOAD_SPAN && (c.ok || tr.framed);
  // (once a travel has followed the frames it goes on with them: one reading lost must not end it on the timers)
  const exact = !tr.timers && (c.ok || tr.framed) && (mine || now - tr.t0 < LOAD_WAIT);
  if (exact) tr.wasExact = true;
  else if (tr.wasExact && !tr.timers) {
    // No screen came in LOAD_WAIT seconds: the timers begin now, as a travel begins on them.
    tr.timers = true;
    tr.t0 = now - TRAVEL.out / UI_FPS;
  }
  if (exact && mine && c.warp0 != null) tr.framed = true;
  if (exact && mine && c.warp0 != null) { tr.t0 = c.warp0 - TRAVEL.out / UI_FPS; linkWarp.outT = c.warp0; }
  else if (exact) linkWarp.outT = now + 1;       // the arrow stays until the game's icon goes
  const f = (now - tr.t0) * UI_FPS;
  if (!tr.out && (exact ? mine && c.warp0 != null : f >= TRAVEL.out)) {
    tr.out = true;
    addWarp(tr.from.x, tr.from.z, tr.from.layer, 'link', exact ? c.warp0 : null);
  }
  const cs = exact && mine ? changeStart() : null;
  if (!tr.changed && (exact ? cs != null && now >= cs : f >= TRAVEL.out + TRAVEL.change)) tr.changed = true;
  if (exact && tr.mc && tr.mc === mapChange) {
    // The map change keeps the game's frames, and is over as the screen's Out ends: where the load ended before the
    // change had played (the Out came at its frame 30 on 1.1.0), what is left of it is played in the Out's 30 frames.
    if (cs != null) mapChange.t0 = cs;
    if (c.out0 != null && !mapChange.squeeze) mapChange.squeeze = { t: c.out0, f0: Math.max(0, (c.out0 - mapChange.t0) * UI_FPS) };
  }
  if (tr.changed && !tr.faded) {
    // The map changes when it has somewhere to go: told by where he is now, where that can be read (by what was
    // known as he left, where not). Looked at until the travel ends, since the place he goes to may come seconds
    // after the scene that began it: a fast travel from inside a shrine, where the map's name changes first.
    const lv = state.live;
    const far = lv ? layerOf(lv) !== tr.from.layer || Math.hypot(lv[0] - tr.from.x, lv[2] - tr.from.z) > 60 : tr.far;
    if (far && following()) {
      tr.faded = true;
      startMapChange({ to: linkView, follow: true, from: tr.from, skip: cs != null ? (now - cs) * UI_FPS : 0 });
      tr.mc = mapChange;
    }
  }
  // On the timers he comes back when they end AND the game says he has formed (a loading that outlasts them, as on a slow
  // recomp, would show his arrow before the screen is gone); where that word cannot be read, or does not come within
  // FORM_WAIT seconds more, when they end.
  const timersEnd = TRAVEL.out + TRAVEL.change + MAP_CHANGE.end;
  // (and in any case after TRAVEL_MAX: a bound so that no lost word can keep the arrow hidden, not a timing)
  if (now - tr.begun > TRAVEL_MAX ||
      (exact ? mine && c.closed : f >= timersEnd && (tr.formed || !linkWarp.readable || f >= timersEnd + FORM_WAIT * UI_FPS))) {
    travel = null;
    if (typeof dungeonArrive === 'function') dungeonArrive();     // (his dungeon's map, if he went into one)
    if (state.live) linkArrives(state.live[0], state.live[2], layerOf(state.live), now);
    else { linkWarp.phase = null; linkWarp.inT = now; }
    return;
  }
  // Until the map change has gone over to the new spot (its frame 70); by then the arrow is long hidden.
  if (!tr.changed || (mapChange && !mapChange.toView)) state.shown = { ...tr.from };
  frameSmooth = true;
}

// The loading screen's map change (LoadingFade_00_MapChange, 140 frames at 30 a second). The screen shows two captures
// of the map, each centred on Link (its one player icon, Pa_IconPlayer_00, stands at the middle of N_Map_00 over
// both), over the black P_BG_00: the old one (P_CaptureMap_00) stays to frame 30 and fades out by 70, the new one
// (P_CaptureMap_01) fades in from 70 to 110 (Hermite keys with flat ends: smoothstep), and the screen holds to 140;
// then the icon warps in (as recorded: TRAVEL above). The map does the same when it has to go far while following
// Link (asked 2026-11-10): fast travel (travelStep),
// the Follow Link chip with Link out of view, and a pin from the quick search or the Compendium (the map shows the
// pin, then eases back to Link and the auto-zoom takes both in). The fade is the canvas's own opacity over #map's
// black, so it costs no drawing. Moving the map by hand ends it at once.
const MAP_CHANGE = { hold: 30, out: 70, in: 110, end: 140 };
const OUT_FRAMES = 30;      // the loading screen's Out (LoadingFade_00_Out)
let mapChange = null;
let followEase = null;      // {dx, dz, t}: the map easing from a pin back onto Link

function startMapChange(o) {
  if (mapChange) finishMapChange(true);
  mapChange = {
    t0: performance.now() / 1000 - (o.skip || 0) / UI_FPS,
    view: { cx: state.cx, cz: state.cz, scale: state.scale, layer: state.layer },
    to: o.to, follow: !!o.follow, onEnd: o.onEnd, toView: null, from: o.from || null, pan: null,
  };
  followEase = null;
  draw();
}

function showView(v) {
  // (on a dungeon's map its layer stays: setLayer would leave it)
  if (v.layer !== state.layer && !state.dungeon) setLayer(v.layer);
  state.cx = v.cx;
  state.cz = v.cz;
  state.scale = v.scale;
}

function linkView() {
  const mc = mapChange;
  return state.live ? { cx: state.live[0], cz: state.live[2], scale: state.scale, layer: layerOf(state.live) } : mc.view;
}

// The loading screen's map also pans while it changes (found 2026-11-13 from the game: the screen's two map panes,
// P_CaptureMap_00 and _01, are moved by the game's code, not by an animation: LoadingFade_00_MapChange has only their
// opacity). Read on the main recomp over four travels (east, west, north, south, 190 to 740 units long): the old pane
// goes 50 layout units away along minus the unit vector of Link's move (the old spot to the new one), the new one comes
// from plus that to its place, on one easing over the change's 140 frames, a quadratic in and out (2x^2, then
// 1 - 2(1-x)^2), within 0.02 of the readings at every frame measured: a fit, not the game's formula. The page moves
// its map by the pane the loading screen shows, the old map's before frame 70 of the change (where it is black), the
// new one's after, in 50 units of the layout's width (loadClock.lay: the game's root pane, 1920 in the files of 1.4.3
// and 1.1.0). The way comes from the game's panes (noteLoad: the new pane's start), else from Link's move; the amount
// is the easing above at the change's frame, not the panes' (on 1.1.0 they stopped partway on four of five travels
// while the counter went on). {x, y} in pixels of the map's content.
const PAN = { units: 50, layoutWidth: 1920 };

function panOf(mc, f) {
  // The way: the game's own (its panes' start, noteLoad), else Link's move on the map, old spot to new. On the screen
  // (x right, y down) that is (dx, dz); the game's layout has y up.
  let ux, uy;
  const dir = mc.from ? loadClock.dir : null;      // (only a fast travel has the game's pan: not Follow Link's or a pin's change)
  if (dir) { ux = dir.x; uy = -dir.y; }
  else {
    const from = mc.from, to = state.live;
    if (!from || !to) return null;
    let dx = to[0] - from.x, dz = to[2] - from.z;
    const d = Math.hypot(dx, dz), t = state.turn;
    if (d < 1e-3) return null;
    // (on a dungeon's turned map, the move as the screen shows it: view.js toScreen)
    if (t) [dx, dz] = [t[0] * dx - t[1] * dz, t[1] * dx + t[0] * dz];
    ux = dx / d;
    uy = dz / d;
  }
  // How far: the easing the main recomp's panes were read to make, over the change's frames (f: the change's own
  // frame, or the frame it is played at when the Out has cut it short).
  const x = Math.max(0, Math.min(1, f / MAP_CHANGE.end));
  const e = x < 0.5 ? 2 * x * x : 1 - 2 * (1 - x) * (1 - x);
  const lay = loadClock.lay ? loadClock.lay[0] : PAN.layoutWidth;
  const k = PAN.units * canvas.clientWidth / lay * (f < MAP_CHANGE.out ? -e : 1 - e);
  return { x: k * ux, y: k * uy };
}

// The map's view moved by the pan (the view is set afresh at every frame, so this does not add up).
function applyPan() {
  const mc = mapChange;
  if (!mc || !mc.pan) return;
  const [dx, dz] = screenDelta(mc.pan.x, mc.pan.y);
  state.cx -= dx;
  state.cz -= dz;
}

// One frame of the map change: true while it holds the view (the map then does not follow Link).
function stepMapChange(now) {
  const mc = mapChange;
  if (!mc) return false;
  let f = (now - mc.t0) * UI_FPS;
  const sq = mc.squeeze;
  if (sq) {
    // The loading screen's Out has begun (its 30 frames, the change's frame f0 then): the rest of the change, to its
    // frame 140, goes in the Out's frames, so that the map has changed and panned when the screen is gone (never slower
    // than it was).
    const k = Math.max(0, Math.min(1, (now - sq.t) * UI_FPS / OUT_FRAMES));
    f = Math.max(f, sq.f0 + (MAP_CHANGE.end - sq.f0) * k);
  }
  mc.pan = panOf(mc, f);
  const smooth = (a, b) => { const s = Math.max(0, Math.min(1, (f - a) / (b - a))); return s * s * (3 - 2 * s); };
  let alpha, hold = true;
  if (f < MAP_CHANGE.out) {
    showView(mc.view);
    alpha = 1 - smooth(MAP_CHANGE.hold, MAP_CHANGE.out);
  } else {
    if (!mc.toView) {
      // (a fast travel into or out of a temple or the Castle: its map, or the world's, from here, in the black)
      if (mc.from && typeof dungeonArrive === 'function') dungeonArrive();
      mc.toView = mc.to();
      showView(mc.toView);
    }
    else if (!mc.follow) showView(mc.toView);
    hold = !mc.follow;        // following Link, the map is on him from here
    alpha = smooth(MAP_CHANGE.out, MAP_CHANGE.in);
  }
  mc.alpha = alpha;
  setMapAlpha(alpha);
  frameSmooth = true;
  if (f >= MAP_CHANGE.end) { finishMapChange(false); return false; }
  return hold;
}

function finishMapChange(cut) {
  const mc = mapChange;
  if (!mc) return;
  mapChange = null;
  setMapAlpha(1);
  if (mc.onEnd) mc.onEnd(cut);
  draw();
}

function setMapAlpha(a) {
  const s = a >= 1 ? '' : a.toFixed(3);
  if (canvas.style.opacity !== s) canvas.style.opacity = s;
}

// The Follow Link chip: with Link out of view or on another layer the map goes to him as the loading screen changes
// maps (from its frame 30: nothing to hold), with the same fade; no warp plays at the end (asked 2026-11-13:
// he did not travel); with him in view it is on him at once.
function goToLink() {
  if (!state.live) return;
  const [x, y] = toScreen(state.live[0], state.live[2]);
  const away = layerOf(state.live) !== state.layer || x < 0 || y < 0 || x > canvas.clientWidth || y > canvas.clientHeight;
  if (!away) { centerOnLink(); return; }
  startMapChange({ skip: MAP_CHANGE.hold, to: linkView, follow: true });
}
