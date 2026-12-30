// Voice memories (1.5.0), as Nintendo's Zelda Notes has them: 240 places where Zelda, Rauru or Master Kohga has something to
// tell when Link comes near. The server holds the places, which are found and what the sensor says (app/voicememories.py),
// and plays the player's own sound files (app/voicefiles.py): the app ships neither the sound nor the words.
// Here: what the page knows of them, their icons on the map, the sensor's pulse and chime, and the book's page. The player,
// its words, the sheet when one is found, the Compact window's subtitles and the listening journey are voiceplay.js; bringing
// the files in is voiceimport.js.
// Who sees what (the player, 2026-12-22): a memory found is on the map and can be played at any time; one not found is shown
// nowhere and only the sensor leads to it, unless "Show undiscovered" is on: then all are on the map and can be played.
'use strict';

// The narrators, in the official app's order. `pic`: their Character Profile's pictures in the game's own files (_Icon,
// 320 x 125, and _Picture), which stand for the official app's portraits; `face`: the middle of the face in _Icon and half the
// width of the square round it, read off the three pictures.
const VOICE_WHO = {
  Zelda: { name: 'Zelda', layer: 'surface', pic: 'Dm_Npc_Zelda_Search_Improve', face: [108, 61, 57] },
  Rauru: { name: 'Rauru', layer: 'sky', pic: 'Dm_Npc_Raul', face: [113, 58, 55] },
  Kohga: { name: 'Master Kohga', layer: 'depths', pic: 'Enemy_Assassin_Senior', face: [107, 59, 57] },
};
const voiceOfLayer = (layer) => Object.keys(VOICE_WHO).find((who) => VOICE_WHO[who].layer === layer);
const voicePic = (who, kind) => `/assets/profiles/${VOICE_WHO[who].pic}_${kind}.png`;
// The picture of what a memory is about: the app's own, taken in the game and fetched once (app/voicepictures.py), else the one out of the
// player's film (voicepic.js), and '' where there is neither. Another picture has another address.
const voiceSceneUrl = (v) => (voice.photos.set ? `/api/voice/photo?id=${v.id}&v=${voice.photos.set}` : v.scene ? `/api/voice/scene?id=${v.id}&v=${v.scene.split('.')[1]}` : '');
const voiceNo = (v) => `${VOICE_WHO[v.who].name} ${String(v.no).padStart(3, '0')}`;       // (three digits, as the official list)

const voice = {
  ver: null, on: false,              // the server's version of all this, and the sensor's switch
  list: [], byId: new Map(),         // the memories: {id, who, no, pos, layer, title, area, found: when or 0, sound, words}
  markers: [], asking: null,
  held: false, aside: [],            // the server's file of all this: open in another program; broken, and kept as these
  photos: { set: 0 },                // the app's own pictures: which set of them is there (0: none yet), and how the fetching goes
  state: null, running: false,       // the sensor's: null while off, 0 nothing near, 1 one in reach, 2 near one; the game's
  beat: -Infinity, pulses: [],       // when its last beat began, and that beat's rings (seconds, performance.now)
  timer: 0,                          // the next one's
  who: null, sort: 'number', sure: false,                 // the book's page
  worded: false, mend: false,        // most of the sounds have words; the page shows only what is to be put right (voicefix.js)
};

// Whether a memory's title is shown and it can be played.
const voiceOpen = (v) => !!v && (!!v.found || state.showUndiscovered);

// The player's choices for the sound, kept as the page's other settings are and shared by the two windows.
const VOICE_PREFS = 'totknotes.voice';
const voicePrefs = { chime: true, auto: true, vol: 0.8 };
function loadVoicePrefs() {
  try { Object.assign(voicePrefs, JSON.parse(localStorage.getItem(VOICE_PREFS) || '{}')); } catch (e) { /* the defaults */ }
}
loadVoicePrefs();
function setVoicePref(key, value) {
  voicePrefs[key] = value;
  try { localStorage.setItem(VOICE_PREFS, JSON.stringify(voicePrefs)); } catch (e) { /* not kept */ }
  voiceVolume();
}

// ---- from the server

function loadVoice() {
  if (!voice.asking) {
    voice.asking = getJSON('/api/voice').then(takeVoice, () => {}).finally(() => { voice.asking = null; });
  }
  return voice.asking;
}

function takeVoice(res) {
  const had = voice.list.length ? voice.byId : null, held = voice.held;
  voice.ver = res.ver;
  voice.on = res.on;
  voice.held = !!res.held;
  voice.aside = res.aside || [];
  voice.photos = res.photos || { set: 0 };
  voice.list = res.memories;
  voice.byId = new Map(res.memories.map((v) => [v.id, v]));
  const told = voice.list.filter((v) => v.sound);
  voice.worded = told.filter((v) => v.words).length > told.length / 2;
  voiceSounds.clear();
  voiceWake();
  // (the page's start: what is found already is no news. The portraits at once, or the first icons of another layer, and
  // of one just found, would be missing until theirs has come)
  if (!had) { Object.keys(VOICE_WHO).forEach(voiceFace); return; }
  if (voice.list.some((v) => !v.found !== !(had.get(v.id) || {}).found)) { setDone(); doneChanged(); }
  voicePage();
  // (nor is what stands in a file that could not be read until now)
  const news = held ? [] : voice.list.filter((v) => v.found && !(had.get(v.id) || {}).found);
  if (news.length) voiceFound(news.map((v) => v.id));
}

// Their markers, which main() puts right after the importer's in state.markers, and their done flags in the same order,
// which setDone puts after the server's (main.js): the app keeps what is found itself, for all saves. One inside a temple or
// the Castle says so, as the importer's do: it is on that one's map, on its floor (dungeon.js, whose maps come first).
function voiceMarkers() {
  voice.markers = voice.list.map((v) => {
    const inside = typeof dungeonAt === 'function' && dungeonAt(v.pos);
    return { type: 'voice', name: v.title, detail: voiceNo(v), layer: v.layer, pos: v.pos, who: v.who, no: v.no, vid: v.id, area: v.area,
             ...(inside ? { dungeon: inside.key, floor: inside.floor } : {}) };
  });
  return voice.markers;
}
const voiceDone = () => voice.markers.map((m) => (voice.byId.get(m.vid).found ? '1' : '0')).join('');

// Every live reading brings the sensor's state and the version of what is found (livedata.live_sample), with the game
// closed too: a sound added in the other window shows here by it.
function noteVoice(res) {
  if (!res.voice) return;
  const [now, ver] = res.voice, running = !!res.running;
  if (ver !== voice.ver && voice.list.length) loadVoice();
  if (now !== voice.state || running !== voice.running) { Object.assign(voice, { state: now, running }); voiceSensorUI(); }
  voiceBeat(performance.now() / 1000);
}

// ---- the icons on the map

const voiceFaces = new Map();          // who -> {img, ok}
function voiceFace(who) {
  let f = voiceFaces.get(who);
  if (!f) {
    voiceFaces.set(who, f = { img: new Image(), ok: false });
    f.img.onload = () => { f.ok = true; iconsArrived(); };
    f.img.src = voicePic(who, 'Icon');
  }
  return f.ok ? f.img : null;
}

// As the official app's map draws them: the narrator's portrait on a dark teal disc in a thin cream ring, dimmed once found
// (the colours read off recordings of it; the portrait is the game's own).
const VOICE_DISC = ['rgb(49, 108, 107)', 'rgb(55, 67, 58)'], VOICE_RING = 'rgb(229, 222, 172)', VOICE_DIM = 'rgba(14, 22, 20, .5)';
function voiceSprite(who, s, done, alpha, finer = 1) {
  const face = voiceFace(who);
  if (!face) return null;
  const r = s / 2, half = Math.ceil(r + 6), dpr = devicePixelRatio * finer, inner = r * 0.92;
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(half * 2 * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, half * dpr, half * dpr);
  const disc = (radius, fill) => { g.fillStyle = fill; g.beginPath(); g.arc(0, 0, radius, 0, 2 * Math.PI); g.fill(); };
  g.shadowColor = 'rgba(0, 0, 0, .8)';
  g.shadowBlur = 4 * dpr;
  disc(r, VOICE_RING);
  g.shadowColor = 'transparent';
  const teal = g.createLinearGradient(0, -r, 0, r);
  VOICE_DISC.forEach((colour, k) => teal.addColorStop(k, colour));
  disc(inner, teal);
  g.save();
  g.clip();
  const [x, y, w] = VOICE_WHO[who].face;
  g.imageSmoothingQuality = 'high';
  g.drawImage(face, x - w, y - w, 2 * w, 2 * w, -inner, -inner, 2 * inner, 2 * inner);
  g.restore();
  if (done) disc(r, VOICE_DIM);
  if (alpha < 1) {
    g.globalCompositeOperation = 'destination-in';
    g.globalAlpha = alpha;
    g.fillRect(-half, -half, 2 * half, 2 * half);
  }
  return { c, half };
}

// The same as a small picture, for the rows of Find (nearby.js, search.js): made once its portrait is in.
const voiceIconUrls = new Map();
function voiceIconUrl(who) {
  if (!voiceIconUrls.has(who)) {
    const sp = voiceSprite(who, 38, false, 1);
    if (!sp) return '';
    voiceIconUrls.set(who, sp.c.toDataURL());
  }
  return voiceIconUrls.get(who);
}

// The game's map round a memory as a CSS background, w x h pixels: for one there is no picture of (voiceSceneUrl). From the map's own
// tiles of one zoom level (core.js LEVELS), in the state this save gives them.
function voiceMapCss(v, w, h, level) {
  const side = SECTION * LEVELS[level], tiles = [];
  const left = (v.pos[0] - X0) * LEVELS[level] - w / 2, top = (v.pos[2] - Z0) * LEVELS[level] - h / 2;
  for (let row = Math.floor(top / side); row * side < top + h; row++) {
    for (let col = Math.floor(left / side); col * side < left + w; col++) {
      if (col < 0 || row < 0 || col >= COLS || row >= ROWS) continue;
      const cr = `${String(col).padStart(2, '0')}-${String(row).padStart(2, '0')}`;
      tiles.push((more) => `url('/tiles/${v.layer}/${level}/${cr}.png?v=${encodeURIComponent(variant(v.layer, cr))}') ` +
        `${Math.round(col * side - left) - more}px ${Math.round(row * side - top) - more}px / ${side + 2 * more}px ${side + 2 * more}px no-repeat`);
    }
  }
  // (Where the screen is scaled, to 150% say, two tiles mostly meet inside one of its pixels. Each covers its part of that pixel only,
  // so what is behind them shows through as a thin line: behind them are the same tiles again, a pixel larger on each side.)
  const out = tiles.map((tile) => tile(0));
  if (tiles.length > 1) out.push(...tiles.map((tile) => tile(1)));
  return `width:${w}px;height:${h}px;background:${out.join(',')}`;
}

// ---- the sensor

// Its beat, as recordings of the official app have it (docs/RESEARCH.md "Voice memories"): every 2.5 s one pulse while a
// memory is in reach, two of them 0.3 s apart once it is near.
const VOICE_BEAT = 2.5, VOICE_SECOND = 0.3;
// A pulse is a green ring that opens round Link on the map (drawVoicePulse) and round the sensor's icon, on the book's page and
// on the sheet of a memory just found (voiceWaves).

// (A live reading sets a timer for the next one, as they come once a second only while Link stands still. Without readings
// nobody knows where he is, and it ends.)
function voiceBeat(now) {
  if (!(voice.state > 0)) { voice.beat = -Infinity; clearTimeout(voice.timer); voice.timer = 0; return; }
  const due = voice.beat + VOICE_BEAT - now;
  if (due > 0.002) {
    voice.timer = voice.timer || setTimeout(() => { voice.timer = 0; voiceBeat(performance.now() / 1000); }, due * 1000);
    return;
  }
  clearTimeout(voice.timer);
  voice.timer = 0;
  voice.beat = now;
  voice.pulses = voice.state === 2 ? [now, now + VOICE_SECOND] : [now];
  voiceWaves('.vsensor', voice.pulses);
  if (voicePrefs.chime) {
    const which = voice.state === 2 ? 'high' : 'low', times = voice.pulses.map((at) => at - now);
    // (not over a memory being told, nor into the moment before it is: voiceplay.js, the sheet of one just found)
    voiceMine().then((mine) => {
      if (mine && !voiceTelling() && (!vsheet.id || vsheet.ready)) times.forEach((wait) => voiceChime(which, wait));
    });
  }
  draw();
}

// Both windows have the same news at the same moment, and one of them is to sound: the one whose name stands here, for as
// long as it goes on (a name VOICE_HOLD ms old is no longer kept, and a window that is closed takes it away). With none, both
// write theirs at once, and which one is left is known a moment later (the two pages tell each other of a change in a few ms).
const VOICE_WIN = `${COMPACT ? 'compact' : 'main'}-${Math.random().toString(36).slice(2, 10)}`;
const VOICE_BEAT_KEY = 'totknotes.voicebeat', VOICE_HOLD = 4000, VOICE_AGREE = 60;
async function voiceMine() {
  const kept = () => { try { return JSON.parse(localStorage.getItem(VOICE_BEAT_KEY)); } catch (e) { return null; } };
  const last = kept(), held = !!last && Date.now() - last.t < VOICE_HOLD;
  if (held && last.win !== VOICE_WIN) return false;
  try { localStorage.setItem(VOICE_BEAT_KEY, JSON.stringify({ win: VOICE_WIN, t: Date.now() })); } catch (e) { return true; }
  if (held) return true;
  await new Promise((r) => { setTimeout(r, VOICE_AGREE); });
  const now = kept();
  return !now || now.win === VOICE_WIN;
}
addEventListener('pagehide', () => { try { localStorage.removeItem(VOICE_BEAT_KEY); } catch (e) { /* none there */ } });

// The chimes are the game's own of its Shrine Sensor (voicememories.CHIMES), from the player's copy of it. Where a game has
// no such file, a short tone of the same pitch.
const VOICE_TONES = { low: [1020, 1020], mid: [870, 1160], high: [960, 1300] };
const voiceChimes = { ctx: null, bufs: {}, next: null };         // next: the last one asked for ahead of its time
const VOICE_LATE = 0.5;                // seconds after its moment at which a pulse's is let go: the next one comes
async function voiceChime(which, wait = 0) {
  try {
    const ctx = voiceChimes.ctx = voiceChimes.ctx || new AudioContext(), due = performance.now() / 1000 + wait;
    // (in a window of a browser that was never clicked no sound may start yet: each would be kept, and all come at the click)
    if (ctx.state !== 'running') await Promise.race([ctx.resume(), new Promise((r) => { setTimeout(r, VOICE_LATE * 1000); })]);
    if (ctx.state !== 'running') return;
    if (voiceChimes.bufs[which] === undefined) {
      voiceChimes.bufs[which] = await fetch(`/api/voice/chime?k=${which}`)
        .then((r) => (r.ok ? r.arrayBuffer() : null)).then((b) => b && ctx.decodeAudioData(b)).catch(() => null);
    }
    const left = due - performance.now() / 1000;
    if (left < -(which === 'mid' ? VOICE_SHEET : VOICE_LATE)) return;        // (that of a find: while its sheet is up)
    const buf = voiceChimes.bufs[which], gain = ctx.createGain(), when = ctx.currentTime + Math.max(0, left);
    let from;
    if (buf) {
      from = ctx.createBufferSource();
      from.buffer = buf;
      gain.gain.value = voicePrefs.vol;
    } else {
      from = ctx.createOscillator();
      const [a, b] = VOICE_TONES[which];
      from.frequency.setValueAtTime(a, when);
      from.frequency.setValueAtTime(b, when + 0.08);
      gain.gain.setValueAtTime(0.15 * voicePrefs.vol, when);
      gain.gain.exponentialRampToValueAtTime(0.0001, when + 0.3);
      from.stop(when + 0.3);
    }
    from.connect(gain).connect(ctx.destination);
    from.start(when);
    if (wait) voiceChimes.next = from;
  } catch (e) { /* no sound here */ }
}
// The second pulse of a beat already begun is not to sound into the chime of a memory just found.
function voiceChimeHold() {
  try { if (voiceChimes.next) voiceChimes.next.stop(); } catch (e) { /* it has sounded */ }
  voiceChimes.next = null;
}

// The pulse on the map: the ring that opens round an icon clicked, without its streaks (travel.js WARP_KINDS.decide), round
// Link and with him as he goes (mapgl.js renderGL, under his arrow). White is an icon clicked, gold one pinned (focus.js), and
// the sensor's is green (the player, 2026-12-24), in the two greens of its icon on the game's own map while it looks for what the
// player chose (layout PaAppMapSensor_00: P_Icon2_04 to _07, and the glow round them, P_Icon2_02). The ring is two beams that turn
// opposite ways: where there is one of them it has the icon's green, where they cross its glow's (the material adds the second
// one: black + (white - black) x 1 to 2). Round it lies a glow as the game makes that icon's, the picture itself blurred by 3
// of its pixels and at half its light (measured: docs/RESEARCH.md "The sensor's pulse on the map"), and as faint as the game's
// map shows that one (the player's choice among seven, 2026-12-24); it is the ring's own here, so that it turns, breaks up and
// goes with the ring.
const VOICE_GREEN = [15, 171, 72], VOICE_GLOW = [23, 255, 42], VOICE_PULSE = 'VoicePulse';
const VOICE_BLUR = 3, VOICE_TOP = 0.631, VOICE_HALF = 0.5 / VOICE_TOP;    // (blurred by 3 pixels, the ring's picture is 0.631 at its brightest)
const VOICE_FAINT = 64 / 255;                             // (the alpha of P_Icon2_02)
function voicePulsePart() {
  if (!PARTS || PARTS[VOICE_PULSE]) return !!PARTS;
  const of = PARTS[WARP_KINDS.decide.part], ring = of && of.layers.find((l) => l.name === 'P_Effect_00');
  const beam = ring && icon(ring.tex);
  if (!beam) return false;
  // (with room round it for all of the blur: cut at the picture's border, it shows as a square)
  const room = 4 * VOICE_BLUR, c = document.createElement('canvas'), tex = `${VOICE_PULSE}~s`;
  c.width = beam.width + 2 * room;
  c.height = beam.height + 2 * room;
  const g = c.getContext('2d'), grow = c.width / beam.width;
  g.filter = `blur(${VOICE_BLUR}px)`;
  g.drawImage(beam, room, room);
  images.set(tex, { img: c, ok: true });
  const wider = (o) => (o.w == null ? o : { ...o, w: o.w * grow, h: o.h * grow });
  const glow = { ...wider(ring), name: 'P_Glow', tex, alpha: VOICE_HALF * VOICE_FAINT, color: [...VOICE_GLOW, 255], black: [...VOICE_GLOW, 0],
                 mat: { ...ring.mat, tex: [tex, tex], thr: 0 } };
  const green = { ...ring, color: [...VOICE_GREEN, ring.color[3]], black: [...VOICE_GREEN.map((k, i) => 2 * k - VOICE_GLOW[i]), ring.black[3]] };
  // (the ring's frames, for its glow too: but for the alphas of its colours, which break the ring into dashes and are its own)
  const both = ({ P_Effect_00: f }) => { if (!f) return {}; const { color, black, ...rest } = f; return { P_Effect_00: f, P_Glow: wider(rest) }; };
  const states = Object.fromEntries(Object.entries(of.states).map(([k, all]) => [k, all.map(both)]));
  PARTS[VOICE_PULSE] = { layers: [glow, green], loop: of.loop, states };
  return true;
}
// Whether something `wide` pixels wide round (x, y) is off the map in view: the map is not drawn again and again for what nobody sees.
const voiceUnseen = (x, y, wide) => x < -wide / 2 || y < -wide / 2 || x > mapView.w + wide / 2 || y > mapView.h + wide / 2;
function drawVoicePulse(now) {
  if (!voice.pulses.length || !state.live) return;
  const ld = state.linkDungeon, dg = state.dungeon;
  // It goes round his arrow, so there is none where that is not drawn (markers.js drawLink): on the map of a temple he is not in,
  // and once he is gone in a fast travel. On another layer's map, or another floor's, the arrow is hollow, as the game's.
  if ((dg && (!ld || ld.key !== dg.key)) || !linkWarpLook(now)) return;
  // (as large as the click's, and smaller as his arrow is on a map zoomed far out)
  const s = state.shown || { x: state.live[0], z: state.live[2] }, [x, y] = toScreen(s.x, s.z), px = playerScale() / PLAYER.scale * iconScale();
  const { anim, frames, extra } = WARP_KINDS.decide;
  if (now - voice.pulses.at(-1) > frames / UI_FPS) { voice.pulses = []; return; }
  if (!voicePulsePart()) { frameAnimated = true; return; }           // (its picture is on the way)
  if (voiceUnseen(x, y, px * layerLook(PARTS[VOICE_PULSE], PARTS[VOICE_PULSE].layers[0], { frames: { [anim]: frames, ...extra } }, 0).w)) return;
  frameAnimated = true;
  for (const t0 of voice.pulses) {
    const f = Math.floor((now - t0) * UI_FPS);
    if (f >= 0 && f <= frames) drawPart(VOICE_PULSE, x, y, px, { frames: { [anim]: f, ...extra }, time: now });
  }
}

// The memory that has the word: the one whose sheet has just opened, then the one being told (voiceplay.js), until it is told or
// paused. Round its icon on the map stands a ring that its voice moves (drawVoiceTold), and on its sheet the pulse opens round the
// sensor's icon, at once and with every VOICE_BEAT.
const vring = { id: null, timer: 0, told: new Map() };         // id: whose turn it is; told: the rings, by memory (voiceToldTurn)
function voiceRings(again = false) {
  const id = vsheet.id && !vsheet.ready ? vsheet.id : voiceTelling() ? vnow.id : null;
  if (id === vring.id && !again) return;
  clearTimeout(vring.timer);
  if (id !== vring.id) {
    voiceToldTurn(vring.id, false);
    voiceToldTurn(id, true);
  }
  vring.id = id;
  if (!id) return;
  vring.timer = setTimeout(() => voiceRings(true), VOICE_BEAT * 1000);
  voiceWaves('.vbhead', [performance.now() / 1000]);
}

// The ring round the icon of the memory being told is its voice, made visible (the player, 2026-12-25: the gold ring it had was too
// like a pinned icon's, focus.js). The game has a picture of sound of its own: the meter in the HUD's corner of how much noise Link
// makes (layout EnvironmentInfo_00), a violet line on a dark disc that lies nearly still as he stands and rises in waves as he
// runs. This is that line, bent down both sides of the portrait, with the narrator's loudness for his (voiceplay.js voiceLoud). By
// the game's shader (noise_gauge_line) it is at x, 0 to 1 from one end to the other, as high as
//   sin(pi x) (0.05 + loudness) 0.15 times the sum over k = 0 to 15 of 0.9^k sin(2 pi x (30 loudness + k) + phase k),
// and each phase turns by a step of its own every frame (VOICE_STEPS, read from the running game). Colours and disc are the layout's:
// P_NoiseGauge_01, its glow P_NoiseCapture_00, P_NoiseBase_00 (docs/RESEARCH.md "The noise meter, and the ring of a memory being told").
// Set by eye are the widths of the line and its glow, how faint that is (as on the game's own screen, where it is hardly seen), and
// its swing, for the room there is between the portrait's edge (22) and the disc's. And its waves are always as many as the game's at
// a loudness of 0.2: the voice rises and falls several times a second, and with it the whole pattern ran to and fro along the ring.
const VOICE_STEPS = [0.19605, -0.17635, 0.07365, -0.16771, -0.15403, 0.06837, 0.15146, -0.05702, 0.20108, 0.05555, -0.09291, 0.06929, 0.04112, 0.15127, 0.22599, 0.02381];
// (in the icon's own units; wide: what it could reach at the very most, across. Light is linear, as the layout's colours are)
const VOICE_METER = { middle: 29.5, swing: 22, waves: 30 * 0.2, wide: 134 };
const VOICE_LOOK = { core: [188 / 255, 32 / 255, 1, 0.9], glow: [0.12, 0, 0.12 * 238 / 255, 3], disc: [40, 200 / 255] };
// The line at `now`, as far from the middle as GLR.soundRing wants it.
function voiceWave(loud, now) {
  const { middle, swing, waves } = VOICE_METER, last = GLR.RING_POINTS - 1;
  return Array.from({ length: last + 1 }, (_, i) => {
    const x = i / last;
    let sum = 0;
    for (let k = 0, w = 1; k < VOICE_STEPS.length; k++, w *= 0.9) sum += w * Math.sin(2 * Math.PI * x * (waves + k) + VOICE_STEPS[k] * UI_FPS * now + 1.7 * k);
    return middle + swing * Math.sin(Math.PI * x) * (0.05 + loud) * 0.15 * sum;
  });
}
// How far a ring has gone at `now`, in frames of the game's: 0 as it stands, VOICE_GOES when there is nothing of it (yet, or any more).
// One that is turned back on the way, paused and played on at once, goes on from where it was.
const VOICE_GOES = 10;
const voiceGone = (r, now) => Math.max(0, Math.min(VOICE_GOES, r.from + (r.on ? -1 : 1) * (now - r.at) * UI_FPS));
function voiceToldTurn(id, on) {
  if (!id) return;
  const now = performance.now() / 1000, r = vring.told.get(id);
  vring.told.set(id, { on, at: now, from: r ? voiceGone(r, now) : VOICE_GOES, loud: r ? r.loud : 0 });
  draw();
}
// (round the icon, so only where the map shows that, as the pinned ones' rings are, and grown with it under the mouse: markers.js. It
// comes out from behind the portrait and goes back there, with the waves it had last)
function drawVoiceTold(now) {
  for (const [id, r] of vring.told) {
    const gone = voiceGone(r, now), i = state.markers.indexOf(voice.markers.find((x) => x.vid === id));
    if (!r.on && gone >= VOICE_GOES) { vring.told.delete(id); draw(); continue; }          // (once more: a pinned one has its own ring again, focus.js)
    if (i < 0 || state.hideIcons || !markerShown(i)) continue;
    const { pos } = state.markers[i], [x, y] = toScreen(pos[0], pos[2]), px = iconScale() * (i === state.selected ? HOVER_GROW : 1), there = 1 - gone / VOICE_GOES;
    if (voiceUnseen(x, y, px * VOICE_METER.wide)) continue;
    if (r.on) r.loud = voiceLoud(id);
    frameAnimated = true;
    GLR.soundRing(x, y, px * (0.7 + 0.3 * there), voiceWave(r.loud, now), VOICE_LOOK, there);
  }
}

// ---- the sensor on the book's page: the game's own, its icon's arcs lit by how strong it is as in the HUD (style.css .vsens)

const voiceSensorHtml = () => '<span class="vsens"><canvas></canvas><i class="vb"></i><i class="va a0"></i><i class="va a1"></i><i class="va a2"></i>' +
  '<i class="va a3"></i></span>';
// The words of the official app's page, for when it searches and when one is near.
function voiceSensorWords() {
  if (!voice.on) return ['The sensor is off', 'Turn it on, and it reacts when Link gets close to a voice memory.'];
  if (!voice.running) return ['The sensor is on', 'It reacts once the game is running and Link gets close to a voice memory.'];
  if (voice.state === 2) return ['Voice memory detected nearby.', 'Go up to it to find it.'];
  return ['Searching for voice memory…', voice.state ? 'One is within reach: a second pulse means it is near.' : 'It pulses when Link gets close to one.'];
}
function voiceSensorUI() {
  for (const el of document.querySelectorAll('.vsensor')) {
    el.dataset.s = !voice.on ? 'off' : !voice.running ? 'wait' : String(voice.state || 0);
    const [head, more] = voiceSensorWords();
    if (el.querySelector('b').textContent !== head) el.querySelector('b').textContent = head;
    if (el.querySelector('small').textContent !== more) el.querySelector('small').textContent = more;
  }
}
// The ring round that icon, on every page's part that `where` names, begun at each of `times`: the map's own, on a canvas behind
// the icon (style.css .vsens canvas), as the map's renderer draws on nothing but the map.
function voiceWaves(where, times) {
  const last = WARP_KINDS.decide.frames;
  for (const c of document.querySelectorAll(`${where} .vsens canvas`)) {
    let drawn = null;
    const step = () => {
      if (!c.isConnected) return;                                    // (the sheet is gone)
      const now = performance.now() / 1000, frames = times.map((t0) => Math.floor((now - t0) * UI_FPS)), open = frames.filter((f) => f >= 0 && f <= last);
      const n = Math.round(c.clientWidth * devicePixelRatio);
      if (open.join() !== drawn && n && voicePulsePart()) {
        drawn = open.join();
        if (c.width !== n) c.width = c.height = n;
        c.getContext('2d').putImageData(voiceRingPicture(n, open, VOICE_GROUND[where]), 0, 0);
      }
      if (frames.at(-1) <= last) c.next = requestAnimationFrame(step);
    };
    cancelAnimationFrame(c.next);                                    // (of the beat before: none comes while the window is minimised)
    step();
  }
}
// That ring as a picture n pixels wide, which holds it at its widest, glow and all, at one of its frames or at several at once: the
// layers of the map's own part, pixel by pixel as the map's shader has them (gl.js FS: two textures added, the ring's alpha
// thresholded). Their light is added to the ground it stands on in linear light, as on the map, and what that comes to is
// written so that the page's own mixing gives it. (About 1 ms a frame, 132 pixels wide.)
const VOICE_GROUND = { '.vsensor': [14, 17, 15], '.vbhead': [28, 33, 30] };      // (the foot of the book's page and the sheet: style.css .vmfoot, --glass-hi)
const voiceBeams = new Map();                             // texture -> {w, h, a: its alphas; near, far: between which it has any, from its middle in shares of it, squared}
function voiceBeam(tex) {
  let t = voiceBeams.get(tex);
  if (t) return t;
  const img = icon(tex), c = document.createElement('canvas'), g = c.getContext('2d', { willReadFrequently: true }), w = c.width = img.width, h = c.height = img.height;
  g.drawImage(img, 0, 0);
  const d = g.getImageData(0, 0, w, h).data, a = new Float32Array(w * h);
  let near = 1, far = 0;
  for (let i = 0; i < a.length; i++) {
    a[i] = d[4 * i + 3] / 255;
    if (!a[i]) continue;
    const r = Math.hypot((i % w + 0.5) / w - 0.5, (Math.floor(i / w) + 0.5) / h - 0.5);
    near = Math.min(near, r);
    far = Math.max(far, r);
  }
  voiceBeams.set(tex, t = { w, h, a, near: Math.max(0, near - 2 / w) ** 2, far: (far + 2 / w) ** 2 });
  return t;
}
// (at (u, v) from its middle, in shares of it, read between its texels as a graphics card does)
function voiceBeamAt(t, u, v) {
  const x = Math.max(0, Math.min(t.w - 1.001, (u + 0.5) * t.w - 0.5)), y = Math.max(0, Math.min(t.h - 1.001, (v + 0.5) * t.h - 0.5));
  const i = Math.floor(x), p = x - i, q = y - Math.floor(y), k = Math.floor(y) * t.w + i;
  return (t.a[k] * (1 - p) + t.a[k + 1] * p) * (1 - q) + (t.a[k + t.w] * (1 - p) + t.a[k + t.w + 1] * p) * q;
}
function voiceRingPicture(n, frames, ground) {
  const { anim, frames: last, extra } = WARP_KINDS.decide, part = PARTS[VOICE_PULSE], light = new Float32Array(3 * n * n);
  const look = (layer, f) => layerLook(part, layer, { frames: { [anim]: f, ...extra } }, 0), widest = look(part.layers[0], last).w;
  for (const f of frames) {
    for (const layer of part.layers) {
      const L = look(layer, f), t = voiceBeam(L.tex), step = widest / n / L.w, lo = L.black[3] / 255, hi = L.color[3] / 255, sharp = layer.mat.thr;
      const [[c0, s0], [c1, s1]] = L.srts.map((s) => [Math.cos(s[2] * Math.PI / 180), Math.sin(s[2] * Math.PI / 180)]);
      const base = [0, 1, 2].map((k) => L.black[k] / 255), more = base.map((b, k) => L.color[k] / 255 - b);
      for (let i = 0; i < n * n; i++) {
        const u = (i % n + 0.5 - n / 2) * step, v = (Math.floor(i / n) + 0.5 - n / 2) * step, r = u * u + v * v;
        if (r < t.near || r > t.far) continue;
        const one = voiceBeamAt(t, c0 * u - s0 * v, s0 * u + c0 * v), two = voiceBeamAt(t, c1 * u - s1 * v, s1 * u + c1 * v), top = Math.max(one, two);
        const alpha = L.alpha * (sharp ? Math.max(0, Math.min(1, (top - lo) / (hi - lo))) : lo + (hi - lo) * top);
        for (let k = 0; k < 3; k++) light[3 * i + k] += alpha * (base[k] + more[k] * (1 + two));
      }
    }
  }
  const im = new ImageData(n, n), seen = [0, 0, 0];
  for (let i = 0; i < n * n; i++) {
    if (!light[3 * i + 1]) continue;
    let a = 0;
    for (let k = 0; k < 3; k++) { seen[k] = toSRGB(LINEAR[ground[k]] + light[3 * i + k]) - ground[k]; a = Math.max(a, seen[k] / (255 - ground[k])); }
    if (a > 0) for (let k = 0; k < 4; k++) im.data[4 * i + k] = Math.round(k < 3 ? ground[k] + seen[k] / a : 255 * a);
  }
  return im;
}

// ---- the book's page

function voiceRender(body) {
  if (voiceFixing()) { voiceFixRender(body); return; }
  if (voiceImporting()) { voiceImportRender(body); return; }
  if (!voice.list.length) { body.innerHTML = '<p class="note">Loading.</p>'; return; }
  if (!voice.who) voice.who = voiceOfLayer(state.live ? layerOf(state.live) : state.layer) || 'Zelda';
  const mend = voiceToMend();
  voice.mend = voice.mend && mend.length > 0;
  const tabs = Object.entries(VOICE_WHO).map(([who, w]) => {
    const all = voice.list.filter((v) => v.who === who), found = all.filter((v) => v.found).length;
    return `<button class="vmwho${who === voice.who && !voice.mend ? ' on' : ''}" data-vmwho="${who}"><img src="${voicePic(who, 'Icon')}" alt="">` +
      `<span><b>${w.name}</b><small>${found} of ${all.length} found</small></span></button>`;
  }).join('');
  const mine = voice.mend ? mend : voice.list.filter((v) => v.who === voice.who), can = voice.mend ? 0 : mine.filter((v) => voiceOpen(v) && v.sound).length;
  if (voice.sort === 'found') mine.sort((a, b) => b.found - a.found || a.no - b.no);
  const sounds = voice.list.filter((v) => v.sound).length;
  const files = sounds
    ? `<button class="btn" data-vm="files" title="Add or replace sound files, or take them away">Sound files <small>${sounds} of ${voice.list.length}</small></button>`
    : '<button class="btn gold" data-vm="files">Add your recording</button>';
  body.innerHTML = `<div class="vm">
    <div class="vmwhos">${tabs}</div>
    ${sounds || voice.held ? '' : `<p class="vmintro">TotK Notes knows the 240 places and their titles. The recordings are Nintendo's and are not in the app:
      add your own, one video or sound files, and each plays where it belongs. Finding them works without.</p>`}
    ${voiceImportSaid()}${voiceTrouble()}${voicePhotosHtml()}
    <div class="vmbar">
      <button class="btn" data-vm="journey" ${can ? '' : 'disabled'} title="Plays ${state.showUndiscovered ? 'every one that has a sound' : 'what you have found'} of ${VOICE_WHO[voice.who].name} in order, while the map goes to each place">Listen in order</button>
      <span class="seg"><span>Sort</span><button data-vmsort="number" class="${voice.sort === 'number' ? 'on' : ''}">Number</button><button data-vmsort="found" class="${voice.sort === 'found' ? 'on' : ''}">Newest found</button></span>
      <span class="grow"></span>${mend.length ? `<button class="btn vmmend${voice.mend ? ' on' : ''}" data-vm="mend" title="${voice.mend ? 'Shows all of them again' : 'Shows only the memories whose sound or words have something wrong, of all narrators'}">${voiceMendWord(mend.length)}</button>` : ''}${files}
    </div>
    ${voice.mend ? '<p class="note">Something in the sound or the words of these is not as it should be. Fix says what it is, and where.</p>' : ''}
    <div class="vmlist${voice.mend ? ' mend' : ''}">${mine.map(voiceRow).join('')}</div>
    <div class="vmfoot">
      <div class="vmplayer"></div>
      <div class="vsensor">${voiceSensorHtml()}<span class="vswords"><b></b><small></small></span>
        <label class="sw" title="Listens for voice memories while the game runs"><input type="checkbox" data-vmset="on" ${voice.on ? 'checked' : ''}><u></u><span>Sensor</span></label>
        <label class="sw" title="The sensor's chime (its pulse on the map stays)"><input type="checkbox" data-vmset="chime" ${voicePrefs.chime ? 'checked' : ''}><u></u><span>Chime</span></label>
        <label class="sw" title="Plays a memory by itself when it is found"><input type="checkbox" data-vmset="auto" ${voicePrefs.auto ? 'checked' : ''}><u></u><span>Play when found</span></label>
        <label class="vmvol" title="How loud the memories and the chime are">Volume <input type="range" min="0" max="100" value="${Math.round(voicePrefs.vol * 100)}" data-vmset="vol"></label>
      </div>
      <div class="vmreset">${voice.sure ? 'Mark every memory as not found, for all narrators? <a data-vm="resetyes">Yes, start over</a> · <a data-vm="resetno">No</a>'
        : 'What you find counts for all your saves. <a data-vm="reset">Start over</a>'}</div>
    </div></div>`;
  voiceSensorUI();
  voiceDock();
}

// The app's own pictures are not here (voicepictures.py): the player wants no checks for updates, or GitHub could not be reached.
function voicePhotosHtml() {
  const p = voice.photos;
  if (p.set || !p.mb) return '';
  if (p.state === 'getting') return '<p class="note">Fetching the pictures of what they are about…</p>';
  return `<p class="note">${p.state === 'failed' ? `The pictures of what they are about could not be fetched (${escapeHtml(p.error)}). <a data-vm="photos">Try again</a>`
    : `The app has a picture of what each is about, taken in the game. <a data-vm="photos">Get them</a> (${p.mb} MB from GitHub, once)`}</p>`;
}

// What the player found and added is not all here (voicememories.Memories.load): why, and where it is.
function voiceTrouble() {
  const text = voice.held ? "Another program has the app's file of your voice memories open, so what you have found and added is not shown yet. The app tries again every few seconds."
    : voice.aside.length ? `The app could not read its file of the voice memories you had found and added. It is kept in the app's data folder as ${voice.aside.join(', ')}; this note goes when you remove it there.` : '';
  return text && `<p class="vinote">${escapeHtml(text)}</p>`;
}

function voiceRow(v) {
  const no = voice.mend ? `${VOICE_WHO[v.who].name.split(' ').pop()} ${v.no}` : String(v.no).padStart(3, '0'), wants = voiceWants(v), what = escapeHtml(voiceSentence(wants.join('; ')));
  const fix = !v.sound ? '' : wants.length ? `<button class="vmfix off" data-vm="fix" title="${what}. Press to put it right">Fix</button>`
    : '<button class="vmfix" data-vm="fix" title="Change where it begins and ends, its words, and when each line is said">Edit</button>';
  if (!voiceOpen(v)) return `<div class="vmrow shut"${voice.mend ? ` data-vmid="${v.id}"` : ''}><span class="vmpic"></span><span class="vmno">${no}</span><span class="vmname">${voice.mend ? `Not found yet<small class="vwarn">${what}</small>` : '???'}</span>${voice.mend ? fix : ''}</div>`;
  const when = v.found ? `Found ${new Date(v.found * 1000).toLocaleString([], { dateStyle: 'medium', timeStyle: 'short' })}` : 'Not found yet';
  return `<div class="vmrow${v.found ? '' : ' todo'}" data-vmid="${v.id}" title="${when}">
    <button class="vmpic" data-vm="show" title="Show it on the map"${voiceSceneUrl(v) ? `><img src="${voiceSceneUrl(v)}" alt="" loading="lazy">` : ` style="${voiceMapCss(v, 96, 54, 2)}">`}</button>
    <span class="vmno">${no}</span>
    <span class="vmname">${escapeHtml(v.title)}${voice.mend ? `<small class="vwarn">${what}</small>` : `<small>${escapeHtml(regionOf(v))}${v.found ? '' : ' · not found yet'}</small>`}</span>
    ${v.sound ? `<span class="vmacts">${fix}<button class="vpb" data-vm="play" title="Play"><i></i></button></span>` : '<button class="vmadd" data-vm="add" title="It has no sound file yet: choose one">No sound</button>'}</div>`;
}

// The page drawn again where it is open (not while an import is under way or a memory is being put right: voiceimport.js and
// voicefix.js have the page then).
function voicePage() {
  if (book.view === 'voice' && !$('book').hidden && !voiceImporting() && !voiceFixing()) renderBook();
}

// (their places asked for on the map, so shown: with the kind off in the Legend the map would only move)
function voiceKindOn() {
  if (!state.enabled.voice) { state.enabled.voice = true; savePrefs(); renderFilters(); }
}
async function voiceDo(act, id) {
  const v = voice.byId.get(id);
  if (act === 'play') voicePress(id);
  else if (act === 'show') {
    closeBook();
    voiceKindOn();
    const i = state.markers.findIndex((m) => m.vid === id), m = state.markers[i];
    if (!m) return;
    // (while others are pinned the map shows only those: pinned with them, as a result of Quick search is)
    if (!focusKeeps(m, !!v.found)) { focus.icons.add(keyOf(m)); focusChanged(); }
    focusMarker(i);
    openCard();
  } else if (act === 'add') voiceImportOpen(v);
  else if (act === 'fix') voiceFixOpen(id);
  else if (act === 'mend') { voice.mend = !voice.mend; renderBook(); $('bookbody').scrollTop = 0; }
  else if (act === 'files') voiceImportOpen(null);
  else if (act === 'journey') {
    closeBook();
    voiceKindOn();
    voiceJourney(voice.list.filter((x) => x.who === voice.who && voiceOpen(x) && x.sound).map((x) => x.id));
  } else if (act === 'photos') {
    await postJSON('/api/voice/photos').catch(() => null);
    await loadVoice();
  } else if (act === 'reset' || act === 'resetno') { voice.sure = act === 'reset'; voicePage(); }
  else if (act === 'resetyes') {
    voice.sure = false;
    await postJSON('/api/voice/reset').catch(() => null);
    await loadVoice();
    voicePage();
  }
}
$('bookbody').addEventListener('click', (e) => {
  if (book.view !== 'voice') return;
  const to = (attr) => e.target.closest(`[data-${attr}]`), who = to('vmwho'), sort = to('vmsort'), act = to('vm'), row = to('vmid');
  if (who) { Object.assign(voice, { who: who.dataset.vmwho, mend: false }); renderBook(); $('bookbody').scrollTop = 0; }
  else if (sort) { voice.sort = sort.dataset.vmsort; renderBook(); }
  else if (act) voiceDo(act.dataset.vm, row && row.dataset.vmid);
});
$('bookbody').addEventListener('input', async (e) => {
  const key = book.view === 'voice' && e.target.dataset.vmset;
  if (!key) return;
  if (key === 'vol') { setVoicePref('vol', e.target.value / 100); return; }
  if (key !== 'on') { setVoicePref(key, e.target.checked); if (key === 'chime' && e.target.checked) voiceChime('low'); return; }
  const on = e.target.checked;
  const res = await postJSON('/api/voice/on', { on }).catch(() => ({ ok: false }));
  if (!res.ok) { e.target.checked = !on; loadVoice(); return; }
  voice.on = on;
  if (on && voicePrefs.chime) voiceChime('low');
  loadVoice();
  voiceSensorUI();
});
