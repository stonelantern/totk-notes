// Hero's Path: the line where Link has been, live while the game runs, and its playback.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- Hero's Path: where Link has been, [x, z, layer | flags << 2, ...] oldest first (layer 0 sky, 1 surface,
// 2 Depths; flags 1 a death, 2 a warp: the point where he died or warped from, the next one where he came back)

// As the game's code draws it (FootprintMgr; spike notes in docs/RESEARCH.md): every point joined to the next, the line
// broken only around a death or a warp (the point before it, it and the one after it are hidden), as wide as the
// zoom level says (HP_WIDTH, layout pixels), drawn into masks the map layout's VisitMark panes add onto the map: the
// path of every layer in (1, 36, 13), the layer shown in (15, 171, 72), and that blurred for a glow in (0, 255, 93)
// at 200/255. Playback walks the game's figure (PaMapIconPlayerDLC_00) along it at the game's rates (HP_RATE,
// points per frame by speed and zoom level), the line growing behind it; at a warp it stops, the figure goes (its In
// backwards) as its Warp plays, then it comes back where he arrived the same way; at a death it goes and comes back
// without the warp. The gauge is the save's room for points, filled as far as the path has got.
const HP_WIDTH = [4, 2, 1.5, 1];                    // by zoom level, nearest first (main+0x2be72d0)
const HP_RATE = [[0.0444, 0.333, 2, 3.333], [0.0889, 0.667, 3.333, 6.667], [0.1778, 1, 6.667, 20]];   // 0x2d1711c
const HP_BG = [1, 36, 13], HP_FG = [15, 171, 72], HP_GLOW = [0, 255, 93], HP_GLOW_ALPHA = 200 / 255;
const HP_BLUR = 2;                                   // the glow's spread, layout pixels
const HP_WARP_FRAMES = 45, HP_DEAD_FRAMES = 12;      // the figure's Warp, its In
const HERO_LAYERS = { sky: 0, surface: 1, depths: 2 };
let heroPath = null, heroPathFor = null, heroCapacity = 0;
const play = { on: false, playing: false, at: 0, speed: 0, hold: 0, last: 0, hideIcons: false, event: null };

const hpLayer = (i) => heroPath[3 * i + 2] & 3;
const hpFlags = (i) => heroPath[3 * i + 2] >> 2;
const hpLayerName = (i) => Object.keys(HERO_LAYERS).find((k) => HERO_LAYERS[k] === hpLayer(i));

async function loadHeroPath() {
  if (typeof liveHp !== 'undefined' && liveHp != null) return;      // the game's own path is on show (useLiveHeroPath)
  if (heroPathFor === state.version) return;
  heroPathFor = state.version;
  try {
    const r = await getJSON(`/api/heropath${state.slot !== '' ? `?slot=${state.slot}` : ''}`);
    heroPath = r.points;
    heroLive.epoch = null;
    heroCapacity = r.capacity || 0;
  } catch (e) { heroPath = null; }
  heroHidden = null;
  heroGL = null;
  if (heroPath) play.at = Math.min(play.at, heroPath.length / 3 - 1);
  renderFilters();
  draw();
}

// The path the running game holds (main.js, once the live flags agree with the slot): its points replace the save's, the
// new ones since the last save included; the save's again when the live reading stops. The server sends only the
// points from the newest the page has (livedata.heropath_reply): heroLive is which reading of the path the page holds
// ('epoch'), the number of its oldest point ('first', which goes up as a full ring drops its oldest) and the reply's
// version (an older reply arriving late is not taken).
const heroLive = { epoch: null, first: 0, ver: -1 };
function liveHeroPathQuery() {
  return heroLive.epoch != null && heroPath ? `?epoch=${heroLive.epoch}&end=${heroLive.first + heroPath.length / 3}` : '';
}

// The path after a reply: {points, first}, or null when the reply does not follow from what the page has (then the
// whole path is asked for). have: {points, first, epoch} or null.
function mergeHeroPath(have, r) {
  if (r.from === r.first) return { points: r.points, first: r.first };
  if (!have || have.epoch !== r.epoch) return null;
  const n = have.points.length / 3;
  if (r.first < have.first || r.from < r.first || r.from > have.first + n) return null;
  return { points: have.points.slice(3 * (r.first - have.first), 3 * (r.from - have.first)).concat(r.points), first: r.first };
}

function useLiveHeroPath(r) {
  // (a reply that comes after the live reading stopped: the save's path is back, and stays)
  if (typeof liveHp === 'undefined' || liveHp == null || r.ver <= heroLive.ver) return;
  const m = mergeHeroPath(heroPath && heroLive.epoch != null ? { points: heroPath, first: heroLive.first, epoch: heroLive.epoch } : null, r);
  if (!m) {
    getJSON('/api/live/heropath').then(useLiveHeroPath, () => {});      // (the whole path: it follows from anything)
    return;
  }
  // (playback keeps its place on the path as the oldest points go)
  if (heroLive.epoch === r.epoch) play.at = Math.max(0, play.at - (m.first - heroLive.first));
  heroLive.epoch = r.epoch; heroLive.first = m.first; heroLive.ver = r.ver;
  heroPath = m.points;
  heroCapacity = r.capacity || 0;
  heroPathFor = state.version;
  heroHidden = null;
  heroGL = null;
  if (heroPath) play.at = Math.min(play.at, Math.max(0, heroPath.length / 3 - 1));
  renderFilters();
  draw();
}

function reloadHeroPath() {
  heroPathFor = null;
  heroLive.epoch = null;
  heroLive.ver = -1;
  loadHeroPath();
}

function heroPathCount() {
  return heroPath && heroPath.length ? { text: `${(heroPath.length / 3).toLocaleString()} points` } : null;
}

// Points the line does not reach: those next to a death or a warp, and the point itself.
let heroHidden = null;
function heroPathHidden() {
  if (heroHidden) return heroHidden;
  const n = heroPath.length / 3;
  heroHidden = new Uint8Array(n);
  for (let k = 0; k < n; k++) if (hpFlags(k)) for (let j = k - 1; j <= k + 1; j++) if (j >= 0 && j < n) heroHidden[j] = 1;
  return heroHidden;
}

function heroShown() {
  return !!heroPath && heroPath.length > 0 && (state.solo ? state.solo === 'heropath' : state.enabled.heropath);
}

// Where the line has got to: a point index, fractional in playback, the whole path otherwise.
function heroHead() {
  return play.on ? play.at : heroPath.length / 3 - 1;
}

// The segments kept on the GPU (made once per save), all layers' for the dim pass and each layer's own,
// each with its point index so the line can stop at the head.
let heroGL = null;
function drawHeroPathGL() {
  const shown = heroShown();
  heroPathBar(shown && !state.solo);
  if (!shown) { drawHeroMarks(false); return; }
  if (heroGL !== heroPath) {
    // (filled in place: made with push(...seg) it took 9 ms for 72,000 points and 19 for a full ring, again at every
    // new point while the game is played; this way 0.9 and 1.8, measured 2026-11-23)
    const p = heroPath, n = p.length / 3, hidden = heroPathHidden();
    const all = new Float32Array(5 * n), per = [0, 1, 2].map(() => new Float32Array(5 * n)), used = [0, 0, 0];
    let na = 0;
    for (let i = 1; i < n; i++) {
      const j = i - 1;
      if (hidden[i] || hidden[j]) continue;
      const x0 = p[3 * j], z0 = p[3 * j + 1], x1 = p[3 * i], z1 = p[3 * i + 1];
      all[na] = x0; all[na + 1] = z0; all[na + 2] = x1; all[na + 3] = z1; all[na + 4] = i; na += 5;
      const l = hpLayer(i);
      if (l === hpLayer(j)) {
        const a = per[l], k = used[l];
        a[k] = x0; a[k + 1] = z0; a[k + 2] = x1; a[k + 3] = z1; a[k + 4] = i; used[l] += 5;
      }
    }
    GLR.setLines('heroAll', all.subarray(0, na));
    per.forEach((segs, l) => GLR.setLines(`hero${l}`, segs.subarray(0, used[l])));
    heroGL = heroPath;
  }
  const w = HP_WIDTH[mapLevel()] * iconScale(), head = heroHead();
  // The panes' colours are linear, as the layout's are (the map is blended in linear light).
  const lin = (c, a = 1) => [c[0] / 255 * a, c[1] / 255 * a, c[2] / 255 * a];
  GLR.pathBegin();
  GLR.pathLines('heroAll', state.cx, state.cz, state.scale, w, [1, 0, 0, 0], head);
  GLR.pathLines(`hero${HERO_LAYERS[state.layer]}`, state.cx, state.cz, state.scale, w, [0, 1, 0, 0], head);
  GLR.pathEnd(lin(HP_BG), lin(HP_FG), lin(HP_GLOW, HP_GLOW_ALPHA), HP_BLUR * iconScale());
  drawHeroMarks(true);
}

// The figure comes and goes with the path as the game's does when Hero's Path is turned on or off: its In played
// forwards (it grows from nothing and fades in, 12 frames at the game's 30 a second) when the path appears, backwards
// when it goes, from wherever it had got to. The path appears with its legend entry turned on, and also while that
// entry is hovered (it is then shown alone), so hovering and leaving the entry play the same animation (asked
// 2026-11-10). The game's switch itself (mc_FootprintDisplaySwitch, main+0x21558e4) only changes the map's mode; the
// look is the part's own In.
const heroFig = { want: false, from: 0, t0: 0 };
function heroFigIn(want) {
  const now = performance.now() / 1000;
  const at = (t) => Math.max(0, Math.min(12, heroFig.from + (heroFig.want ? 1 : -1) * (t - heroFig.t0) * UI_FPS));
  if (want !== heroFig.want) Object.assign(heroFig, { from: at(now), want, t0: now });
  const f = at(now);
  if (f !== (want ? 12 : 0)) frameAnimated = true;
  return f;
}

// The figure at the head (in playback, or the newest point), and in playback the death mark at the latest death the
// line has reached. With the path gone (shown false) only the figure's going is left to draw.
function drawHeroMarks(shown) {
  const fig = heroFigIn(shown);
  if (!heroPath || !heroPath.length || (!shown && fig <= 0)) return;
  const p = heroPath, n = p.length / 3, head = heroHead(), now = performance.now() / 1000;
  if (shown && play.on) for (let k = Math.min(n - 1, Math.floor(head)); k >= 0; k--) {
    if (!(hpFlags(k) & 1)) continue;
    if (hpLayer(k) === HERO_LAYERS[state.layer]) {
      const [x, y] = toScreen(p[3 * k], p[3 * k + 1]);
      // The map layout's own instance of the death part for Hero's Path (AppMap_00's Pa_MapIconDeadDLC_00, set up at
      // main+0x96cbcc with its AlphaOut, In and IsCurrentLayer): drawn in its muted look, IsCurrentLayer frame 0
      // (the dark red X, (19, 0, 0)), where the map's own R.I.P. mark has frame 1's bright red (200, 0, 0).
      drawPart('PaMapIconDead_00', x, y, iconScale(), { frames: { In: 4, IsCurrentLayer: 0 }, time: now });
    }
    break;
  }
  const i = Math.min(n - 1, Math.floor(head)), j = Math.min(n - 1, i + 1), f = head - i;
  // The figure as its In has it: through an event, going (backwards) or coming (forwards), and as the path comes or
  // goes; the smaller of the two.
  let inFrame = fig;
  const ev = play.on && play.event;
  if (ev) {
    const t = (now - ev.t0) * UI_FPS;
    inFrame = Math.min(inFrame, ev.phase === 'out' ? Math.max(0, 12 - t) : Math.min(12, t));
  }
  if (inFrame <= 0) return;
  const x = p[3 * i] + (j > i && !hpFlags(i) && !hpFlags(j) ? (p[3 * j] - p[3 * i]) * f : 0);
  const z = p[3 * i + 1] + (j > i && !hpFlags(i) && !hpFlags(j) ? (p[3 * j + 1] - p[3 * i + 1]) * f : 0);
  const [sx, sy] = toScreen(x, z);
  // On another layer than the one shown, the figure is its hollow outline: the part's IsCurrentLayer frame 0 shows
  // N_IsCurrentLayer_01 (Sd_MoveIconDLC_0003) in place of the filled N_IsCurrentLayer_00 (Sd_MoveIconDLC_0002), as
  // the map's own player arrow does on another layer (asked 2026-11-10).
  const here = hpLayer(i) === HERO_LAYERS[state.layer] ? 1 : 0;
  drawPart('PaMapIconPlayerDLC_00', sx, sy, iconScale(), { frames: { In: Math.round(inFrame), IsCurrentLayer: here }, time: now });
}

function heroPathBar(show) {
  let bar = $('heropathbar');
  if (!bar) {
    if (!show) return;
    bar = document.createElement('div');
    bar.id = 'heropathbar';
    bar.hidden = true;
    bar.innerHTML = `<div class="hpgauge"><div class="hprec"></div><div class="hpfill"></div><div class="hphead"></div></div>
      <div class="hpbtns">
        <span class="hpgroup"><button data-hp="slower" title="Slower">L</button><span class="hpspeed"></span>` +
        `<button data-hp="faster" title="Faster">R</button> Change speed</span>
        <span class="hpgroup"><button data-hp="back" title="Hold to go back">◀◀</button>` +
        `<button data-hp="forward" title="Hold to go forward">▶▶</button> Back/forward</span>
        <button data-hp="icons" title="Hide or show the map's icons">Toggle display</button>
        <button data-hp="play" class="hpplay"></button>
        <button data-hp="stop" title="Leave playback and show the whole path">Stop</button>
        <button data-hp="close" class="hpclose" title="Hide Hero's Path">✕</button>
      </div>`;
    document.body.appendChild(bar);
    const gauge = bar.querySelector('.hpgauge');
    const seek = (e) => {
      const r = gauge.getBoundingClientRect(), n = heroPath.length / 3;
      play.at = Math.max(0, Math.min(n - 1, (e.clientX - r.left) / r.width * (heroCapacity || n)));
      heroPlaybackOn();
      play.event = null;
      followHero();
      updateHeroBar();
      draw();
    };
    gauge.addEventListener('pointerdown', (e) => { gauge.setPointerCapture(e.pointerId); seek(e); gauge.onpointermove = seek; });
    gauge.addEventListener('pointerup', () => { gauge.onpointermove = null; });
    for (const b of bar.querySelectorAll('button')) {
      const what = b.dataset.hp;
      if (what === 'back' || what === 'forward') {
        b.onpointerdown = () => { heroPlaybackOn(); play.playing = false; play.hold = what === 'back' ? -1 : 1; heroTick(); };
        b.onpointerup = b.onpointerleave = () => { play.hold = 0; };
        continue;
      }
      b.onclick = () => {
        const n = heroPath.length / 3;
        if (what === 'play') {
          // As the game's Start: from the oldest point when at the newest, at the first speed again.
          if (!play.on || play.at >= n - 1) { play.at = 0; play.event = null; }
          if (!play.playing) play.speed = 0;
          heroPlaybackOn();
          play.playing = !play.playing;
          followHero();
          heroTick();
        } else if (what === 'slower') play.speed = Math.max(0, play.speed - 1);
        else if (what === 'faster') play.speed = Math.min(HP_RATE.length - 1, play.speed + 1);
        else if (what === 'icons') state.hideIcons = play.hideIcons = !play.hideIcons;
        else if (what === 'stop' || what === 'close') {
          Object.assign(play, { on: false, playing: false, hold: 0, event: null, hideIcons: false });
          state.hideIcons = false;
          if (what === 'close') { state.enabled.heropath = false; savePrefs(); renderFilters(); }
        }
        updateHeroBar();
        draw();
      };
    }
  }
  if (bar.hidden !== !show) {
    bar.hidden = !show;
    if (show && typeof toFront === 'function') toFront(bar);       // (what opens last is in front: card.js)
  }
  if (show) updateHeroBar();
}

// Playback (play, a seek on the gauge, back or forward held) turns Follow Link off, so the map follows the figure
// rather than being pulled back to Link at the next live reading (asked 2026-11-10). It stays off after Stop.
function heroPlaybackOn() {
  play.on = true;
  if (state.follow) setFollow(false);
}

function updateHeroBar() {
  const bar = $('heropathbar');
  if (!bar || !heroPath) return;
  const n = heroPath.length / 3, room = heroCapacity || n;
  const f = (play.on ? play.at + 1 : n) / room;
  bar.querySelector('.hprec').style.width = `${(n / room * 100).toFixed(2)}%`;
  bar.querySelector('.hpfill').style.width = `${(f * 100).toFixed(2)}%`;
  bar.querySelector('.hphead').style.left = `${(f * 100).toFixed(2)}%`;
  bar.querySelector('.hphead').textContent = play.playing ? '▶' : '❚❚';
  bar.querySelector('.hpplay').textContent = play.playing ? 'Pause' : 'Play';
  bar.querySelector('.hpspeed').textContent = '▶'.repeat(play.speed + 1);
  bar.querySelector('[data-hp="icons"]').classList.toggle('on', play.hideIcons);
}

// Moves the playback on each frame while it plays or back/forward is held, at the game's rate for the speed and
// zoom level (points per frame at 30 frames a second); a death or a warp it reaches holds it (heroEvent).
function heroTick() {
  const now = performance.now() / 1000;
  if (play.last && now - play.last < 0.5 && heroPath) {
    const n = heroPath.length / 3;
    if (play.event) heroEvent(now);
    else {
      const step = HP_RATE[play.speed][mapLevel()] * (now - play.last) * UI_FPS;
      const before = play.at;
      if (play.hold) play.at += play.hold * step;
      else if (play.playing) play.at += step;
      play.at = Math.max(0, Math.min(n - 1, play.at));
      // The first death or warp passed going forward, unless scrubbing fast at the farthest zoom (as the game).
      if (play.at > before && !(play.hold && play.speed === 2 && mapLevel() === 3)) {
        for (let k = Math.floor(before) + 1; k <= Math.floor(play.at); k++) {
          if (!hpFlags(k)) continue;
          play.at = k;
          play.event = { kind: hpFlags(k) & 2 ? 'warp' : 'dead', k, phase: 'out', t0: now };
          if (play.event.kind === 'warp') addWarp(heroPath[3 * k], heroPath[3 * k + 1], hpLayerName(k), 'hero');
          break;
        }
      }
      if (play.at >= n - 1 && !play.event) play.playing = false;
    }
    followHero();
    updateHeroBar();
    draw();
  }
  play.last = now;
  if (play.playing || play.hold || play.event) requestAnimationFrame(heroTick);
  else play.last = 0;
}

// A death or a warp in playback: the figure goes where it happened (its Warp too, for a warp) and, once that has
// played, comes back at the next point the same way; then the playback goes on.
function heroEvent(now) {
  const ev = play.event, len = ev.kind === 'warp' ? HP_WARP_FRAMES : HP_DEAD_FRAMES;
  if ((now - ev.t0) * UI_FPS < len) return;
  const n = heroPath.length / 3;
  if (ev.phase === 'out') {
    const k = Math.min(n - 1, ev.k + 1);
    play.at = k;
    Object.assign(ev, { phase: 'in', t0: now });
    if (ev.kind === 'warp') addWarp(heroPath[3 * k], heroPath[3 * k + 1], hpLayerName(k), 'hero');
  } else {
    play.event = null;
    if (play.at >= n - 1) play.playing = false;
  }
}

// The map follows the head, onto its layer, as the game's does.
function followHero() {
  if (!heroPath || !heroPath.length) return;
  const n = heroPath.length / 3, i = Math.max(0, Math.min(n - 1, Math.floor(play.at))), j = Math.min(n - 1, i + 1);
  const layer = hpLayerName(i);
  // (Hero's Path is drawn on the world's map: its points have no height to place them on a dungeon's floor)
  if (state.dungeon && typeof leaveDungeon === 'function') leaveDungeon();
  if (layer && layer !== state.layer) setLayer(layer);
  const f = hpFlags(i) || hpFlags(j) ? 0 : play.at - i, p = heroPath;
  state.cx = p[3 * i] + (p[3 * j] - p[3 * i]) * f;
  state.cz = p[3 * i + 1] + (p[3 * j + 1] - p[3 * i + 1]) * f;
}
