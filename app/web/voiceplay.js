// Playing a voice memory (what the page knows of them, the icons, the sensor and the book's page: voice.js): the player and
// when each of its words is said, the sheet when a memory is found, the Compact window's subtitles in the look of the game's
// own voice text, and the listening journey.
'use strict';

// ---- what plays

// One memory plays at a time, whichever window plays it, and both windows show it. It is one record they share through
// localStorage, whose changes the browser tells the other page of: {id, win: the window that sounds, on, at: where in the
// memory it was, t: when that was (Date.now()), long: its seconds, asked: it is asked for and does not sound yet, done: it
// came to its end, err, trip: a listening journey's {ids, k, t: when it was begun}}. Whoever presses something writes the
// record in its own name and sounds from there on; the other one sees the name change and falls silent. So any button works in
// either window, and neither has to ask the other. Closed, it is {closed: when}: a change the other window hears of also where
// there was no record yet (the sheet of one just found), and closes there too.
const VOICE_NOW = 'totknotes.voicenow';
let vnow = null;
const voiceSounds = new Map();         // id -> /api/voice/about's answer with its `lines` ([from, to, words]), or null
const voiceAudio = new Audio();
voiceAudio.preload = 'auto';
let voiceTurn = 0, voiceClock = 0;     // the last press (an answer to an earlier one is dropped), and the tick's timer
const voiceOwn = () => !!vnow && vnow.win === VOICE_WIN;
// (a pause of the page's own is told from one that comes from outside: a media key, a headset taken off)
let voiceHushed = 0;
function voiceHush() {
  clearTimeout(voiceEnd);
  if (voiceAudio.paused) return;
  voiceHushed++;
  voiceAudio.pause();
}

// A window that is hidden and has played nothing since it opened loads no sound file until it is seen: the browser's rule for
// pages in the background (docs/RESEARCH.md "Two windows, and a window behind the game"). A memory found while the player is
// in the game has to sound all the same. A live stream is no file to load: it plays at once, hidden or not, and once a window
// has played something the files come too. So it plays a silent stream, muted, as soon as there are sounds to hear.
let voiceWoken = false;
async function voiceWake() {
  if (voiceWoken || !voice.list.some((v) => v.sound)) return;
  voiceWoken = true;
  try {
    const ctx = new AudioContext(), a = new Audio();
    a.muted = true;
    a.srcObject = ctx.createMediaStreamDestination().stream;
    await a.play().finally(() => { a.srcObject = null; ctx.close(); });
  } catch (e) { voiceWoken = false; }            // (tried again with the next news)
}

function voiceNow(rec, own = true) {
  vnow = rec && (own ? { ...rec, win: VOICE_WIN, t: Date.now() } : rec);
  try { localStorage.setItem(VOICE_NOW, JSON.stringify(vnow || { closed: Date.now() })); } catch (e) { /* this window alone */ }
  voiceShow();
}
const voiceKept = () => { try { const rec = JSON.parse(localStorage.getItem(VOICE_NOW)); return rec && rec.id ? rec : null; } catch (e) { return null; } };
addEventListener('storage', (e) => {
  if (e.key === VOICE_PREFS) { loadVoicePrefs(); voiceVolume(); voicePage(); }
  if (e.key !== VOICE_NOW) return;
  // (what stands there now, not what this change brought: of two written at the same moment each window hears of the other's,
  // and only the later one stays. By what they heard, each would leave it to the other, and none would sound.)
  const trip = vnow && vnow.trip;
  vnow = voiceKept();
  if (!voiceOwn()) { voiceTurn++; voiceHush(); }
  // (closed there, or a journey begun: that was enough of the ones found, here as there)
  if (!vnow || (vnow.trip && (!trip || trip.t !== vnow.trip.t))) voiceSheetsOff();
  if (vnow) voiceAbout(vnow.id).then(voiceShow);
  voiceShow();
});

// Where in the memory it is, in seconds. In the window that does not sound: from the record and the clock.
function voiceAt() {
  if (!vnow) return 0;
  const about = voiceSounds.get(vnow.id);
  const at = voiceOwn() && vnow.on && about && voiceAudio.dataset.key === about.key && !voiceAudio.paused
    ? voiceAudio.currentTime - about.from : vnow.at + (vnow.on ? (Date.now() - vnow.t) / 1000 : 0);
  return Math.max(0, Math.min(at, vnow.long || Infinity));
}
// Whether one is being told now, in either window. (A window that is gone without a word leaves its record behind: over once
// the memory would be, and one that never came to sound after VOICE_START seconds, a bound on the wait for its file.)
const VOICE_START = 10;
const voiceTelling = () => !!vnow && vnow.on && Date.now() - vnow.t <= 1000 *
  (vnow.asked ? VOICE_START + Math.max(0, -vnow.at) : vnow.long ? vnow.long - vnow.at + 3 : Infinity);

const voiceAsked = new Map();
function voiceAbout(id) {
  if (voiceSounds.has(id)) return Promise.resolve(voiceSounds.get(id));
  if (!voiceAsked.has(id)) {
    voiceAsked.set(id, getJSON(`/api/voice/about?id=${id}`).then((a) => {
      a.shown = JSON.stringify([a.key, a.from, a.to, a.words, a.exact]);          // (what the player's look goes by: a memory put right has the same file)
      a.from = a.from || 0;
      a.lines = voiceLines(a);
      voiceSounds.set(id, a);
      return a;
    }).catch(() => null).finally(() => voiceAsked.delete(id)));
  }
  return voiceAsked.get(id);
}
const voiceSoundUrl = (id, about) => `/api/voice/sound?id=${id}&v=${encodeURIComponent(about.key)}`;

// How loud the memory `id` is told at this moment, 0 to 1: the ring round its icon moves by it (voice.js drawVoiceTold). Both windows
// show that ring and one of them sounds, so it is read off the sound's file and not off what plays, as soon as there is a ring. 1 is as
// loud as the loudest twentieth of it: neither recordings nor narrators are alike. Of the levels VOICE_BLEND seconds round the moment
// the nearest count most, so it swells and falls as the game's own meter does, a tenth of a second for the most of it, but never lags:
// what comes next is known. 0 while nothing sounds, and where the file cannot be read.
// voiceHeard: the levels of the last one asked after. They are kept by its file and not with voiceSounds, which news of another memory
// empties (voice.js takeVoice): the line fell flat then, until all of it had come again.
const VOICE_BLEND = 0.1;
let voiceHeard = { id: null, file: '', levels: [] };
function voiceLoud(id) {
  const about = voiceSounds.get(id), file = about && [about.key, about.from, about.to].join();
  if (about && (voiceHeard.id !== id || voiceHeard.file !== file)) {
    const heard = voiceHeard = { id, file, levels: [] };
    voiceAsk(async () => (await fetch(voiceSoundUrl(id, about))).arrayBuffer()).then(voiceDecode).then(({ pcm, rate }) => {
      // (only its own part of the file: what lies beside it may be louder)
      const at = (secs) => Math.round(secs / VOICE_STEP), own = voiceLevels(pcm, rate).slice(at(about.from), about.to == null ? undefined : at(about.to));
      const top = own.slice().sort((a, b) => a - b)[Math.floor(own.length * 0.95)];
      if (top) heard.levels = own.map((v) => v / top);
    }).catch(() => { /* a calm ring */ });
  }
  if (voiceHeard.id !== id || !voiceTelling() || vnow.id !== id || vnow.asked) return 0;
  const at = voiceAt() / VOICE_STEP - 0.5, wide = VOICE_BLEND / VOICE_STEP / 2;         // (in levels, each one's middle at its number)
  let sum = 0, all = 0;
  for (let k = Math.ceil(at - wide); k <= at + wide; k++) {
    const w = 1 + Math.cos(Math.PI * (k - at) / wide);
    sum += w * (voiceHeard.levels[k] || 0);
    all += w;
  }
  return Math.min(1, sum / all);
}

// A memory cut out of a recording lies in a file that is a little longer at both ends (from, to: where it is in it, so that its start
// and end can be moved later on, voicefix.js): it ends before the file does, and the browser says so only at the file's end.
let voiceEnd = 0;
function voiceEndAt(till) {
  clearTimeout(voiceEnd);
  if (till == null) return;
  const left = till - voiceAudio.currentTime;
  voiceEnd = setTimeout(() => {
    if (!voiceOwn() || !vnow.on || voiceAudio.paused) return;
    if (voiceAudio.currentTime < till - 0.03) voiceEndAt(till); else voiceEnded();         // (it stood still meanwhile)
  }, Math.max(10, left * 1000));
}

// Plays a memory from `at`; wait: so many seconds from now (a journey's way there). The buttons are voicePress and the rest.
async function voicePlay(id, at = 0, { trip = null, wait = 0 } = {}) {
  const v = voice.byId.get(id), turn = ++voiceTurn;
  if (!v || !v.sound) return;
  const known = voiceSounds.get(id);
  voiceHush();
  voiceNow({ id, on: true, at: at - wait, long: known ? known.long : null, asked: true, trip });
  const about = await voiceAbout(id);
  if (turn !== voiceTurn) return;
  try {
    if (!about) throw new Error('about');
    if (wait) await new Promise((r) => { setTimeout(r, Math.max(0, vnow.t - Date.now() + wait * 1000)); });
    if (turn !== voiceTurn) return;
    if (voiceAudio.dataset.key !== about.key) {
      voiceAudio.dataset.key = about.key;
      const ready = new Promise((ok, no) => {
        voiceAudio.addEventListener('loadedmetadata', ok, { once: true });
        voiceAudio.addEventListener('error', no, { once: true });
      });
      voiceHushed = 0;                   // (a pause not told yet never is: the browser drops the old sound's events)
      voiceAudio.src = voiceSoundUrl(id, about);
      await ready;
      if (turn !== voiceTurn) return;
    }
    if (about.long == null && Number.isFinite(voiceAudio.duration)) { about.long = voiceAudio.duration - about.from; about.lines = voiceLines(about); }
    voiceAudio.volume = voicePrefs.vol;
    voiceAudio.currentTime = about.from + at;
    if ('mediaSession' in navigator) navigator.mediaSession.metadata = new MediaMetadata({ title: v.title, artist: voiceNo(v), album: 'Voice memories' });
    if (!vnow.on) voiceNow({ ...vnow, on: true, at, asked: true, done: false });       // (slow to come, and taken for lost meanwhile)
    await voiceAudio.play();
    if (turn !== voiceTurn) return;
    voiceEndAt(about.to);
    voiceNow({ ...vnow, on: true, at, long: about.long, asked: false });
  } catch (e) {
    if (turn !== voiceTurn) return;
    voiceAudio.dataset.key = '';
    // (a browser's own rule in a window never clicked yet, not the file's fault: the player's press starts it)
    const waits = e && e.name === 'NotAllowedError', next = trip && !waits && trip.ids[trip.k + 1];
    if (next) voicePlay(next, 0, { trip: { ...trip, k: trip.k + 1 }, wait: VOICE_WAY });
    else voiceNow({ ...vnow, on: false, at, trip: null, err: waits ? '' : 'Its sound file cannot be played.' });
  }
}

function voicePause() {
  const at = voiceAt();
  voiceTurn++;
  voiceHush();
  voiceNow({ ...vnow, on: false, at });
}
// The play button: goes on, stops, or starts this one.
function voicePress(id) {
  const same = vnow && vnow.id === id;
  if (same && voiceTelling()) voicePause();
  else voicePlay(id, same ? voiceAt() : 0, { trip: same ? vnow.trip : null });      // (one that came to its end is at 0 again)
}
function voiceTo(id, at) {
  const same = vnow && vnow.id === id;
  if (same && !voiceTelling()) voiceNow({ ...vnow, on: false, at, done: false });
  else voicePlay(id, at, { trip: same ? vnow.trip : null });
}
function voiceClose() {
  voiceTurn++;
  voiceHush();
  voiceSheetsOff();
  voiceNow(null);
}
function voiceEnded() {
  voiceTurn++;
  voiceHush();
  const trip = vnow.trip, next = trip && trip.ids[trip.k + 1];
  if (next) { voicePlay(next, 0, { trip: { ...trip, k: trip.k + 1 }, wait: VOICE_WAY }); return; }
  voiceNow({ ...vnow, on: false, at: 0, done: true, trip: null });
}
voiceAudio.addEventListener('ended', () => { if (voiceOwn() && vnow.on) voiceEnded(); });
voiceAudio.addEventListener('pause', () => {
  if (voiceHushed) { voiceHushed--; return; }
  const about = voiceOwn() && vnow.on && !voiceAudio.ended && voiceSounds.get(vnow.id);
  if (about) { voiceTurn++; clearTimeout(voiceEnd); voiceNow({ ...vnow, on: false, at: voiceAudio.currentTime - about.from }); }
});
// Started from outside the page (the same keys, Windows' own player): as its play button is pressed, for a memory this window
// has paused or told; anything else is not to sound here.
voiceAudio.addEventListener('play', () => {
  if (voiceAudio.paused || (voiceOwn() && vnow.on)) return;        // (paused: stopped again before this was told)
  voiceHush();
  if (voiceOwn()) voicePress(vnow.id);
});
function voiceVolume() { voiceAudio.volume = voicePrefs.vol; }
addEventListener('pagehide', () => { if (voiceOwn() && vnow.on) voiceNow({ ...vnow, on: false, at: voiceAt(), trip: null }); });

// Ten times a second while one is told: where it is, and the line said now.
function voiceTick() {
  if (!voiceTelling()) {
    clearInterval(voiceClock);
    voiceClock = 0;
    if (vnow && vnow.on) { vnow = { ...vnow, on: false, asked: false, at: 0, done: true }; voiceShow(); return; }
  } else {
    voiceAway();
    voiceBar();
  }
  voiceFill();
}

// ---- its words, and when each is said

// Letters as they take room: one of the wide scripts counts for two.
const voiceLen = (s) => [...s].reduce((n, c) => n + (c > '\u2e7f' ? 2 : 1), 0);
const VOICE_LINE = 84;                 // the longest line, two rows of the Compact window

// A sentence too long for one line cut near its middle, where it breathes if it does so anywhere in its middle part.
function voiceCut(s) {
  if (voiceLen(s) <= VOICE_LINE) return [s];
  let best = -1, least = Infinity;
  for (let i = 1; i < s.length; i++) {
    const wide = s[i] > '\u2e7f' && s[i - 1] > '\u2e7f', breath = /[,;:)…—–、，；：]/.test(s[i - 1]);
    if (s[i] !== ' ' && !wide && !(breath && /[—–…]/.test(s[i - 1]))) continue;
    const cost = Math.abs(i - s.length / 2) + (breath ? 0 : s.length / 4);
    if (cost < least) { least = cost; best = i; }
  }
  if (best < 0) best = Math.floor(s.length / 2);
  return [...voiceCut(s.slice(0, best).trim()), ...voiceCut(s.slice(best).trim())];
}
// A plain text as subtitles have it: a sentence a line, the long ones cut, the very short ones with the next.
function voiceSplit(text) {
  const out = [];
  for (const part of text.split(/\n+/)) {
    let held = '';
    for (const { segment } of new Intl.Segmenter(undefined, { granularity: 'sentence' }).segment(part.trim())) {
      for (const s of segment.trim() ? voiceCut(segment.trim()) : []) {
        const both = held && `${held}${held.at(-1) > '\u2e7f' ? '' : ' '}${s}`;
        if (both && Math.min(voiceLen(held), voiceLen(s)) < 16 && voiceLen(both) <= VOICE_LINE * 0.75) held = both;
        else { if (held) out.push(held); held = s; }
      }
    }
    if (held) out.push(held);
  }
  return out;
}

// When the lines of a plain text are said: the time someone speaks (talk: [from, to] of each stretch, read off the sound
// when it was brought in, voiceimport.js) shared out by their letters, and then each border between two lines put on the
// pause that fits it best, the pauses taken in their order. An estimate, and the page says so; a text file with times
// (.srt, .vtt, .lrc) is exact.
const VOICE_PAUSE = { least: 0.18, near: 1.2, none: 1 };   // a pause's shortest; how far (s) one may be off; the cost of using none
function voiceTimes(lines, talk, long) {
  if (!lines.length) return [];
  const runs = talk && talk.length ? talk : [[0, long || lines.reduce((n, s) => n + voiceLen(s), 0) / 15]];
  const total = runs.reduce((n, [a, b]) => n + b - a, 0), letters = lines.map((s) => voiceLen(s) + 4);
  const all = letters.reduce((a, b) => a + b, 0);
  const gaps = [];
  let said = 0;
  for (let i = 0; i + 1 < runs.length; i++) {
    said += runs[i][1] - runs[i][0];
    if (runs[i + 1][0] - runs[i][1] >= VOICE_PAUSE.least) gaps.push({ said, from: runs[i][1], to: runs[i + 1][0] });
  }
  const moment = (s) => {                // the moment after s seconds of speech
    for (const [a, b] of runs) { if (s <= b - a) return a + s; s -= b - a; }
    return runs.at(-1)[1];
  };
  const due = [];
  letters.slice(0, -1).reduce((n, w) => { due.push((n + w) / all * total); return n + w; }, 0);
  // best[j][g]: the least cost of the first j borders with the first g pauses, and what it took for the j-th.
  const n = due.length, G = gaps.length, best = [new Array(G + 1).fill(0)], took = [];
  for (let j = 1; j <= n; j++) {
    best[j] = [best[j - 1][0] + VOICE_PAUSE.none];
    took[j] = ['none'];
    for (let g = 1; g <= G; g++) {
      const p = gaps[g - 1], on = best[j - 1][g - 1] + ((p.said - due[j - 1]) / VOICE_PAUSE.near) ** 2 - Math.min(0.5, (p.to - p.from) / 2);
      const none = best[j - 1][g] + VOICE_PAUSE.none, skip = best[j][g - 1], least = Math.min(on, none, skip);
      best[j][g] = least;
      took[j][g] = least === skip ? 'skip' : least === on ? 'on' : 'none';
    }
  }
  const cuts = new Array(n);
  for (let j = n, g = G; j > 0;) {
    if (took[j][g] === 'skip') { g--; continue; }
    if (took[j][g] === 'on') { cuts[j - 1] = [gaps[g - 1].from, gaps[g - 1].to]; g--; }
    j--;
  }
  // (a border on no pause: where its share falls, kept between its neighbours)
  let last = runs[0][0];
  for (let j = 0; j < n; j++) {
    if (!cuts[j]) {
      const next = cuts.slice(j + 1).find(Boolean), m = Math.max(last, Math.min(moment(due[j]), next ? next[0] : Infinity));
      cuts[j] = [m, m];
    }
    last = cuts[j][1];
  }
  return lines.map((s, k) => [k ? cuts[k - 1][1] : runs[0][0], k < n ? cuts[k][0] : runs.at(-1)[1], s]);
}

function voiceLines(about) {
  const w = about.words;
  if (!w) return [];
  if (!w.timed) return voiceTimes(voiceSplit(w.text), about.talk, about.long);
  return w.lines.map(([a, b, s], k) => [a, b == null ? (w.lines[k + 1] || [about.long || a + 6])[0] : b, s]);
}
// The line being said at this moment, or -1. One stays until the next (a pause clears it only after a while).
const VOICE_LINGER = 1.5;
function voiceLineAt(lines, at) {
  let k = -1;
  while (k + 1 < lines.length && lines[k + 1][0] <= at) k++;
  return k >= 0 && (at < lines[k][1] + VOICE_LINGER || (lines[k + 1] && lines[k + 1][0] - lines[k][1] < VOICE_LINGER)) ? k : -1;
}

// ---- the player, wherever it stands: the card, the bar over the map, the book's page

// Its sound's shape as a mask for the time line: how loud each part is, as told by the page when it was brought in.
function voiceShape(shape) {
  const bars = (shape || '1'.repeat(64)), w = 100 / bars.length;
  const rects = [...bars].map((c, i) => {
    const h = 8 + c * 10;
    return `<rect x='${(i * w).toFixed(2)}' y='${50 - h / 2}' width='${(w * 0.62).toFixed(2)}' height='${h}'/>`;
  }).join('');
  return `url("data:image/svg+xml,${encodeURIComponent(`<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100' preserveAspectRatio='none'>${rects}</svg>`)}")`;
}
// all: with its whole text under it (the book's page), else the line said now.
const voicePlayerHtml = (id, all = false) => `<div class="vp" data-vpid="${id}">
  <div class="vprow"><button class="vpstart" data-vp="start" title="Back to the start"></button><button class="vpb" data-vp="press" title="Play"><i></i></button>
  <span class="vpw" data-vp="to"><i></i></span><span class="vpt"></span></div>
  <p class="${all ? 'vptext' : 'vpline'}"></p></div>`;
const voiceClockText = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`;

function voiceFill() {
  const told = voiceTelling(), at = voiceAt();
  for (const el of document.querySelectorAll('.vp')) {
    const id = el.dataset.vpid, mine = !!vnow && vnow.id === id, about = voiceSounds.get(id);
    if (about === undefined && !voiceAsked.has(id)) voiceAbout(id).then(voiceFill);
    el.classList.toggle('on', mine && told);
    el.classList.toggle('now', mine);
    const long = about ? about.long : null, t = mine ? at : 0;
    el.style.setProperty('--p', long ? Math.min(1, t / long).toFixed(4) : 0);
    if (about && el.dataset.key !== about.shown) {
      el.dataset.key = about.shown;
      el.querySelector('.vpw').style.setProperty('--shape', voiceShape(about.shape));
      const all = el.querySelector('.vptext');
      if (all) {
        all.innerHTML = about.lines.map(([, , s], k) => `<span data-vp="line" data-k="${k}">${escapeHtml(s)}</span>`).join(' ');
        all.title = [about.exact === false ? 'Something in these words is not as the memory has it' : '', about.words && !about.words.timed ? 'When each line is said is worked out from the pauses in the sound' : ''].filter(Boolean).join('. ');
      }
    }
    const text = (mine && vnow.err) || (long ? `${mine ? `${voiceClockText(t)} / ` : ''}${voiceClockText(long)}` : '');
    const clock = el.querySelector('.vpt'), line = el.querySelector('.vpline'), all = el.querySelector('.vptext');
    if (clock.textContent !== text) clock.textContent = text;
    const k = about && mine && (told || t > 0) ? voiceLineAt(about.lines, t) : -1;
    if (line) {
      const s = k >= 0 ? about.lines[k][2] : '';
      if (line.textContent !== s) { line.textContent = s; line.classList.remove('new'); void line.offsetWidth; line.classList.add('new'); }
      line.classList.toggle('used', !!about && !!about.lines.length && mine);
    }
    if (all && all.dataset.at !== String(k)) {
      all.dataset.at = k;
      all.querySelectorAll('span').forEach((s, i) => s.classList.toggle('on', i === k));
      const now = all.querySelector('.on');
      if (now) all.scrollTop = now.offsetTop - all.offsetTop - all.clientHeight / 2 + now.offsetHeight / 2;
    }
  }
  for (const row of document.querySelectorAll('.vmrow[data-vmid]')) row.classList.toggle('on', told && row.dataset.vmid === vnow.id);
  if (COMPACT) voiceSub(told && !$('voicebar').hidden, at);          // (its own card, open, has the words too)
}

document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-vp]'), el = b && b.closest('.vp');
  if (!el) return;
  const id = el.dataset.vpid, about = voiceSounds.get(id);
  if (b.dataset.vp === 'press') voicePress(id);
  else if (b.dataset.vp === 'start') voiceTo(id, 0);
  else if (b.dataset.vp === 'line' && about) voicePlay(id, about.lines[+b.dataset.k][0]);
  else if (b.dataset.vp === 'to' && about && about.long) {
    const r = b.getBoundingClientRect();
    voiceTo(id, Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * about.long);
  }
});

// Everything that shows what plays, after a change of it.
function voiceShow() {
  if (voiceTelling() && !voiceClock) voiceClock = setInterval(voiceTick, 100);
  if (vsheet.queue.length && !voiceTelling() && (!vsheet.id || (vsheet.ready && vnow && vnow.done && vnow.id === vsheet.id))) voiceNext();
  else if (vsheet.id ? vsheet.ready && !voiceTelling() && (vsheet.queue.length || (vnow && vnow.done)) : vnow && vnow.done) voiceStay();
  voiceBar();
  voiceDock();
  voiceFill();
  voiceGlideTo();
  voiceRings();
}

// ---- the card of a memory's icon (card.js): what it is about and who tells it, the player, or that it has no sound yet

const voiceEditHtml = (v) => `<a class="vedit" data-vfix="${v.id}" title="Change where it begins and ends, its words, and when each line is said">Edit</a>`;
function voiceCardHtml(m) {
  const v = voice.byId.get(m.vid);
  if (!v) return '';
  const wants = COMPACT ? [] : voiceWants(v), said = wants.join('; ');
  return `${voiceSceneUrl(v) ? `<div class="vcard vscene"><img src="${voiceSceneUrl(v)}" alt=""><i class="vface">${voiceFaceHtml(v.who)}</i>` : `<div class="vcard"><img src="${voicePic(v.who, 'Icon')}" alt="">`}<span>${voiceNo(v)}</span>${v.sound && !COMPACT && !said ? voiceEditHtml(v) : ''}</div>` +
    (v.sound ? voicePlayerHtml(v.id) + (said ? `<div class="cfact"><span class="vwarn">${escapeHtml(voiceSentence(said))}.</span> <a data-vfix="${v.id}">Put it right</a></div>` : '') : `<div class="cfact">No sound file for this one yet.${COMPACT ? '' : ` <a data-vadd="${v.id}">Add one</a>`}</div>`);
}
document.addEventListener('click', (e) => {
  const a = e.target.closest('[data-vadd], [data-vfix]');
  if (a && a.dataset.vfix) voiceFixOpen(a.dataset.vfix);
  else if (a) voiceImportOpen(voice.byId.get(a.dataset.vadd));
});

// ---- found

// The sheet of a memory just found, as the official app shows it: "Voice memory located." with the place and who tells it,
// and after VOICE_SHEET seconds the player, which starts by itself. More of them at once wait for their turn: the next comes
// as soon as the one before it is told (one with nothing to tell stays VOICE_TURN seconds more). The bar it stands in goes by
// itself VOICE_STAY seconds after there is nothing more to hear. (The sheet's 3.5 since 2026-12-25: at 2.5 it went a little too
// soon for the player. The ring round the sensor's icon opens twice in that time.)
const VOICE_SHEET = 3.5, VOICE_TURN = 3, VOICE_STAY = 8;
const vsheet = { id: null, queue: [], ready: false, shut: null, timer: 0 };   // shut: the record whose bar has gone

function voiceFound(ids) {
  vsheet.queue.push(...ids);
  voiceShow();
}
function voiceSheetsOff() {
  clearTimeout(vsheet.timer);
  vsheet.queue = [];
  vsheet.id = null;
}
function voiceNext() {
  const id = vsheet.queue.shift();
  if (!id) return;
  const v = voice.byId.get(id);
  vsheet.id = id;
  vsheet.ready = false;
  clearTimeout(vsheet.timer);
  voiceChimeHold();
  if (voicePrefs.chime) voiceMine().then((mine) => { if (mine) voiceChime('mid'); });
  if (v.sound) voiceAbout(id);
  voiceBar();
  setTimeout(async () => {
    if (vsheet.id !== id) return;
    vsheet.ready = true;
    // (another one was started meanwhile: that is what the player wants to hear)
    const tells = v.sound && voicePrefs.auto && !voiceTelling();
    if (tells && await voiceMine()) voicePlay(id);
    else {
      voiceStay();
      voiceBar();
      if (!tells) voiceRings();         // (told by the other window, its ring goes on in this one as it is)
    }
  }, VOICE_SHEET * 1000);
  voiceRings();
}
function voiceStay() {
  clearTimeout(vsheet.timer);
  vsheet.timer = setTimeout(() => {
    if (voiceTelling()) return;
    if ($('voicebar').matches(':hover')) { voiceStay(); return; }      // (not from under the mouse)
    vsheet.id = null;
    vsheet.shut = vnow;
    if (vsheet.queue.length) voiceNext(); else voiceBar();
  }, (vsheet.queue.length ? VOICE_TURN : VOICE_STAY) * 1000);
}

// ---- the bar over the map: what plays, wherever it was started from (not where the card or the book's page shows it)

const voicePageOpen = () => book.view === 'voice' && !$('book').hidden && !voiceImporting() && !voiceFixing();
function voiceBar() {
  const el = $('voicebar');
  if (vsheet.id && vsheet.ready && voiceTelling() && vsheet.id !== vnow.id) vsheet.id = null;
  const id = vsheet.id || (vnow && vnow !== vsheet.shut ? vnow.id : null), v = id && voice.byId.get(id);
  const there = v && !vsheet.id && (voicePageOpen() || (card.m && card.m.vid === id));
  // In front of a card where it comes up for one that begins, or is found; not where only its own card went to another icon, which the
  // player has just opened, nor at a journey's next one.
  const first = !!v && el.dataset.told !== id && (el.hidden || vsheet.id === id);
  el.dataset.told = v ? id : '';
  el.hidden = !v || !!there;
  if (el.hidden) return;
  if (first) toFront(el);
  const found = vsheet.id === id, ready = !found || vsheet.ready, trip = vnow && vnow.id === id && vnow.trip;
  const key = [id, v.sound, voiceSceneUrl(v), found, ready, trip ? `${trip.k}/${trip.ids.length}` : '', vsheet.queue.length].join('|');
  if (el.dataset.key !== key) {
    el.dataset.key = key;
    el.classList.toggle('found', found);
    el.innerHTML = `<button class="vbx" data-vb="close" title="Close">×</button>` +
      (found && !ready ? `<div class="vbhead">${voiceSensorHtml()}<b>Voice memory located.</b></div>` : '') +
      (found && !COMPACT ? (voiceSceneUrl(v) ? `<div class="vbpic vscene"><img src="${voiceSceneUrl(v)}" alt=""></div>` : `<div class="vbpic" style="${voiceMapCss(v, 390, 116, 1)}"><img src="${voiceIconUrl(v.who)}" alt=""></div>`) : '') +
      `<div class="vbwho"><span class="vface">${voiceFaceHtml(v.who)}</span><div><b>${escapeHtml(v.title)}</b><small>${escapeHtml(voiceNo(v))} · ${escapeHtml(regionOf(v))}</small></div></div>` +
      (v.sound ? (ready ? voicePlayerHtml(id) : '') : '<p class="note">No sound file for this one yet.</p>') +
      (ready ? '<div class="vbacts">' + (trip
        ? `<button data-vb="prev" ${trip.k ? '' : 'disabled'} title="The one before">‹</button><span>${trip.k + 1} of ${trip.ids.length}</span><button data-vb="next" ${trip.k + 1 < trip.ids.length ? '' : 'disabled'} title="The next one">›</button><button data-vb="end">End the journey</button>`
        : COMPACT ? '' : '<button data-vb="map">Show on the map</button><button data-vb="page">Voice memories</button>') +
        (vsheet.queue.length ? `<span>${vsheet.queue.length} more found</span>` : '') + '</div>' : '');
    voiceFill();
  }
}

function voiceFaceHtml(who) {
  const [x, y, w] = VOICE_WHO[who].face, k = 50 / w;
  return `<i style="background-image:url('${voicePic(who, 'Icon')}');background-size:${(320 * k).toFixed(1)}% auto;background-position:${((x - w) / (320 - 2 * w) * 100).toFixed(1)}% ${((y - w) / (125 - 2 * w) * 100).toFixed(1)}%"></i>`;
}

$('voicebar').addEventListener('click', (e) => {
  const b = e.target.closest('[data-vb]');
  if (!b) return;
  const act = b.dataset.vb, id = vsheet.id || (vnow && vnow.id), trip = vnow && vnow.trip;
  if (act === 'close') voiceClose();
  else if (act === 'map') voiceDo('show', id);
  else if (act === 'page') { voice.who = voice.byId.get(id).who; openBook('voice'); }
  else if (act === 'end') voiceNow({ ...vnow, trip: null }, false);
  else if (trip) voicePlay(trip.ids[trip.k + (act === 'next' ? 1 : -1)], 0, { trip: { ...trip, k: trip.k + (act === 'next' ? 1 : -1) }, wait: VOICE_WAY });
});

// The book's page has the player at its foot, with the whole text.
function voiceDock() {
  const box = document.querySelector('#bookbody .vmplayer');
  if (!box || book.view !== 'voice') return;
  const v = vnow && voice.byId.get(vnow.id), key = v ? v.id : '';
  if (box.dataset.key === key) return;
  box.dataset.key = key;
  box.innerHTML = v ? `<div class="vbwho"><span class="vface">${voiceFaceHtml(v.who)}</span><div><b>${escapeHtml(v.title)}</b><small>${escapeHtml(voiceNo(v))} · ${escapeHtml(regionOf(v))} · ${voiceEditHtml(v)}</small></div></div>${voicePlayerHtml(v.id, true)}` : '';
}

// ---- the listening journey: a narrator's memories in order, the map going to each place while it is told

const VOICE_WAY = 2.2;                 // seconds from one place to the next, before its memory starts
const vguide = { on: false, id: null, told: false, from: null, to: null, t0: 0, view: '' };
// Whether it holds the map (input.js: Link is not followed meanwhile). Paused, it does not.
const voiceGuiding = () => vguide.on && voiceTelling();

function voiceJourney(ids) {
  if (!ids.length) return;
  voiceSheetsOff();
  voiceGuide(true);
  voicePlay(ids[0], 0, { trip: { ids, k: 0, t: Date.now() }, wait: VOICE_WAY });
}
function voiceGuide(on) {
  Object.assign(vguide, { on, id: null, told: false, to: null });
}
// The map as the journey left it. Found any other way, the player has taken it elsewhere (dragged or zoomed it, picked another
// layer, had a search's result shown, followed Link again), and that ends the journey; the memory being told goes on to its end.
const voiceView = () => [state.cx, state.cz, state.scale, state.layer, state.dungeon ? state.dungeon.key : ''].join();
function voiceAway() {
  if (!vguide.on || vguide.view === voiceView()) return false;
  voiceGuide(false);
  voiceNow({ ...vnow, trip: null }, false);
  return true;
}

function voiceGlideTo() {
  if (!vguide.on) return;
  const trip = vnow && vnow.trip, v = trip && voice.byId.get(vnow.id);
  if (!v) { voiceGuide(false); return; }
  // (played again after a pause, in which the map may have gone anywhere: back to the place)
  const told = voiceTelling(), there = vguide.id === v.id && (vguide.told || !told);
  vguide.told = told;
  if (there) return;
  pauseFollow();
  vguide.id = v.id;
  if (state.dungeon && typeof leaveDungeon === 'function') leaveDungeon();
  if (v.layer !== state.layer) setLayer(v.layer);
  finishMapChange(true);
  vguide.from = { x: state.cx, z: state.cz, w: mapView.w / state.scale };
  vguide.to = { x: v.pos[0], z: v.pos[2], w: mapView.w / VOICE_VIEW };
  vguide.t0 = performance.now() / 1000;
  vguide.view = voiceView();
  requestAnimationFrame(voiceGlide);
}
// The way there: out to where both places are in view and in again, in one smooth movement (J. van Wijk and W. Nuij, "Smooth
// and efficient zooming and panning", 2003, the path that looks the same speed all along).
const VOICE_VIEW = 0.5, VOICE_ARC = 1.3;
function voicePath(a, b, share) {
  const r = VOICE_ARC, dx = b.x - a.x, dz = b.z - a.z, d = Math.hypot(dx, dz);
  if (d < 1) return { x: b.x, z: b.z, w: a.w * (b.w / a.w) ** share };
  const c = (w, sign) => (b.w * b.w - a.w * a.w + sign * r ** 4 * d * d) / (2 * w * r * r * d);
  const r0 = Math.asinh(-c(a.w, 1)), r1 = Math.asinh(-c(b.w, -1));
  const s = share * (r1 - r0), u = a.w / (r * r) * (Math.cosh(r0) * Math.tanh(s + r0) - Math.sinh(r0));
  return { x: a.x + dx * u / d, z: a.z + dz * u / d, w: a.w * Math.cosh(r0) / Math.cosh(s + r0) };
}
function voiceGlide() {
  if (!voiceGuiding() || !vguide.to || voiceAway()) return;        // (paused on its way: the map stays where it is)
  const k = Math.min(1, (performance.now() / 1000 - vguide.t0) / VOICE_WAY), e = k * k * (3 - 2 * k);
  const p = k < 1 ? voicePath(vguide.from, vguide.to, e) : vguide.to;
  state.cx = p.x;
  state.cz = p.z;
  state.scale = Math.min(MAX_SCALE, Math.max(MIN_SCALE, mapView.w / p.w));
  vguide.view = voiceView();
  draw();
  if (k < 1) requestAnimationFrame(voiceGlide); else vguide.to = null;
}

// ---- the Compact window's subtitles

// As the game writes the voice Link hears in the temples (layout MessageDungeon_00 and its animation In, 30 frames a second):
// mint letters with a dark edge, a light that drifts over them through a cloud, a flash as they come and go, slowly growing;
// behind them a teal shade and nine ancient letters, each time others (StopRandom: 14 letters with their widths, and 13 sets of
// heights for the nine columns). The shade and the letters come once for a memory, each line with its own light and flash.
const VOICE_LETTERS = [82, 60, 102, 90, 72, 82, 78, 52, 96, 48, 88, 62, 144, 56];
const VOICE_COLUMNS = [
  [-2, -17, 33, -53, 48, -20, 40, -15, 4], [-3, 48, -31, 47, -41, 14, -30, 53, -6], [-5, 53, 12, -38, -25, 47, -41, 37, 4],
  [6, -33, 40, -39, 6, -30, 42, -19, 0], [2, -30, 60, 6, -39, 48, -21, 24, -2], [2, 49, 4, -36, 5, 48, -41, 47, 3],
  [-2, -4, 36, -11, 29, -13, 37, -16, 6], [9, 52, -4, -37, 38, 16, -28, 35, 0], [2, 16, -4, 18, -23, 57, 17, -14, 2],
  [3, -30, 4, 27, -13, 30, -34, -3, -7], [2, -38, 29, 47, -30, -5, 21, -28, -9], [8, -20, -35, 26, 11, -25, 2, 32, 6],
  [1, -20, 37, -37, 4, 26, -27, -7, -8]];
const vsub = { id: null, k: -1 };

function voiceSub(told, at) {
  const box = $('voicesub'), about = told ? voiceSounds.get(vnow.id) : null, on = !!about && about.lines.length > 0;
  // (every line that stands there: at a change of lines there are two for a moment, the one that goes first)
  const leave = () => { for (const old of box.querySelectorAll('.vsl:not(.gone)')) { old.classList.add('gone'); setTimeout(() => old.remove(), 700); } };
  if (!on) {
    if (vsub.id) { vsub.id = null; vsub.k = -1; box.classList.add('out'); leave(); }
    return;
  }
  const pick = (n) => Math.floor(Math.random() * n);
  if (vsub.id !== vnow.id) {
    vsub.id = vnow.id;
    vsub.k = -1;
    const heights = VOICE_COLUMNS[pick(VOICE_COLUMNS.length)];
    box.className = '';
    box.innerHTML = `<div class="vsb"><i></i><i></i><i></i><i></i>${heights.map((y, k) => {
      const n = pick(VOICE_LETTERS.length), tex = (glow) => `--m:url('/api/effecttex?name=Ancient2_${String(n).padStart(2, '0')}${glow}~s')`;
      return `<b style="--x:${k * 70 - 280};--y:${-y};--w:${VOICE_LETTERS[n]}"><s style="${tex('')}"></s><s style="${tex('_Sh')}"></s></b>`;
    }).join('')}</div><div class="vst"></div>`;
  }
  const k = voiceLineAt(about.lines, at);
  if (k === vsub.k) return;
  vsub.k = k;
  leave();
  if (k < 0) return;
  const s = escapeHtml(about.lines[k][2]), el = document.createElement('div');
  el.className = 'vsl';
  el.innerHTML = `<span class="sh">${s}</span><span class="tx">${s}</span><span class="li" aria-hidden="true">${s}</span><span class="fl" aria-hidden="true">${s}</span>`;
  box.querySelector('.vst').appendChild(el);
}

// A memory already being told in the other window when this one opens.
vnow = voiceKept();
if (voiceTelling()) voiceAbout(vnow.id).then(voiceShow); else vnow = null;
