// Bringing in the player's own sound files for the voice memories: the page in the book where they are dropped or chosen,
// each opened to see that it plays (and how long it is, how loud along the way, and where someone speaks, which times a plain
// text: voiceplay.js), a list of which memory each was taken for, put right by hand where it is not, and a long recording cut
// into its memories at the pauses between them. The server reads the files' names and keeps the copies (app/voicefiles.py).
'use strict';

const vimp = { open: false, step: 'choose', one: null, n: null, look: null, rows: [], cuts: new Map(), at: 0, note: '', sure: false, turn: 0,
               titles: false, said: { text: '', till: 0 } };
const voiceImporting = () => vimp.open;
// What the last import came to, on the page it went back to, for a while.
const VOICE_SAID = 15;
const voiceImportSaid = () => (vimp.said.text && performance.now() < vimp.said.till ? `<p class="vinote">${escapeHtml(vimp.said.text)}</p>` : '');

// Its page is up. (An import goes on while the player looks at something else: its steps are drawn only here.)
const voiceImportUp = () => vimp.open && book.view === 'voice' && !$('book').hidden;
function voiceImportDraw() { if (voiceImportUp()) renderBook(); }

// v: the one memory a file is wanted for (its row's or its card's "No sound"), or null for any.
function voiceImportOpen(v) {
  vimp.turn++;                           // (one still under way is given up: its answers come to nothing)
  vimpAudio.pause();
  Object.assign(vimp, { open: true, step: 'choose', one: v ? v.id : null, note: '', sure: false });
  if (book.view !== 'voice' || $('book').hidden) openBook('voice'); else renderBook();
  $('bookbody').scrollTop = 0;
}
function voiceImportClose(note = '') {
  vimp.turn++;
  vimpAudio.pause();
  Object.assign(vimp, { open: false, look: null, rows: [], note: '', said: { text: note, till: performance.now() + VOICE_SAID * 1000 } });
  vimp.cuts.clear();
  postJSON('/api/voice/import/cancel').catch(() => null);
  voicePage();
}

// ---- what a sound is like: from its samples to how loud each moment is, and from that where someone speaks

const VOICE_STEP = 0.02;               // seconds to a level
// The levels (root mean square) of pcm at `rate`, written into `into` from its place `at` (in seconds) on.
function voiceLevels(pcm, rate, into = [], at = 0) {
  const n = Math.round(rate * VOICE_STEP), first = Math.round(at / VOICE_STEP);
  while (into.length < first) into.push(0);
  for (let i = 0, k = first; i < pcm.length; i += n, k++) {
    let sum = 0;
    const end = Math.min(pcm.length, i + n);
    for (let j = i; j < end; j++) sum += pcm[j] * pcm[j];
    into[k] = Math.sqrt(sum / (end - i));
  }
  return into;
}
// Where someone speaks: [from, to] in seconds of each stretch louder than what lies under the voice. The line between the two
// is set from the sound itself, by its loud and its quiet moments (how far below the loud ones speech still goes, and how far
// above the quiet ones it has to be, in decibels), so that a hiss or an ambience under the voice does not count as speech.
const VOICE_TALK = { below: 28, above: 6, gap: 0.15, least: 0.08, edge: 0.04 };
function voiceTalk(levels) {
  const n = levels.length, db = Float32Array.from(levels, (x) => 20 * Math.log10(Math.max(x, 1e-5))), sorted = db.slice().sort();
  const quiet = sorted[Math.floor(n * 0.1)], loud = sorted[Math.min(n - 1, Math.floor(n * 0.95))];
  const line = Math.max(loud - VOICE_TALK.below, Math.min(quiet + VOICE_TALK.above, loud - VOICE_TALK.above)), out = [];
  for (let k = 0; k < n; k++) {
    if (db[k] < line) continue;
    let e = k + 1;
    while (e < n && db[e] >= line) e++;
    const last = out[out.length - 1], a = k * VOICE_STEP, b = e * VOICE_STEP;
    if (last && a - last[1] < VOICE_TALK.gap) last[1] = b; else out.push([a, b]);
    k = e;
  }
  return out.filter(([a, b]) => b - a >= VOICE_TALK.least)
    .map(([a, b]) => [Math.max(0, a - VOICE_TALK.edge), Math.min(n * VOICE_STEP, b + VOICE_TALK.edge)]);
}
// The picture of it for the time line: VOICE_BARS digits, 0 silent to 9 its loudest.
const VOICE_BARS = 72;
function voiceShapeOf(levels) {
  const out = [];
  for (let b = 0; b < VOICE_BARS; b++) {
    const from = Math.floor(b * levels.length / VOICE_BARS), to = Math.max(from + 1, Math.floor((b + 1) * levels.length / VOICE_BARS));
    let sum = 0;
    for (let k = from; k < to; k++) sum += (levels[k] || 0) ** 2;
    out.push(Math.sqrt(sum / (to - from)));
  }
  const most = Math.max(...out, 1e-9);
  return out.map((x) => Math.round(9 * Math.sqrt(x / most))).join('');
}

// Where each pause is wholly silent, [from, to] of its longest such stretch: the one before the first of these stretches of speech,
// those between two, and the one after the last. A recording put together from many has nothing at all between two of them, while
// a pause inside one keeps a trace of its own sound: that tells the two apart where they are as long. (Measured on one of all 240
// memories, 84 minutes as an MP3, 2026-12-23: a pause between two is 0.56 to 3.2 s long, half of them under 1.14, and one inside
// a memory up to 1.56; wholly silent 0.54 to 3.2 s between two, and inside one 0.02 s at most.)
const VOICE_NOTHING = 1e-6;
function voiceSilent(levels, talk) {
  const at = (secs) => Math.round(secs / VOICE_STEP), n = levels.length;
  return Array.from({ length: talk.length + 1 }, (_, k) => {
    const from = k ? at(talk[k - 1][1]) : 0, to = k < talk.length ? at(talk[k][0]) : n;
    let run = 0, most = 0, end = k ? to : 0;                // (none at all: from the recording's first moment, or up to its last)
    for (let i = from; i < to; i++) {
      run = levels[i] <= VOICE_NOTHING ? run + 1 : 0;
      if (run > most) [most, end] = [run, i + 1];
    }
    return [(end - most) * VOICE_STEP, end * VOICE_STEP];
  });
}

// A long recording cut into n memories at its n - 1 longest pauses, or null where these do not stand out from the pauses
// inside the memories: the shortest of them must be VOICE_CLEAR times the longest one left (with none left, as many stretches
// as memories, times VOICE_BREATH, a long breath). With `silent` (voiceSilent) the pauses go by how long they are wholly silent,
// and one that is so for less than VOICE_HUSH counts as if it were not. Each part keeps a little of the silence on its two sides.
// What is too soft to be a word (a breath, a sound that dies away) belongs to its memory: with `silent` a part is all there is
// between two silences, VOICE_SOFT at most beyond its words (the farthest in the recording above: 1.08 s after the last one of
// Kohga 37, 0.34 s in all others, and 0.14 s before a first one). `end` is the recording's length.
const VOICE_CLEAR = 1.25, VOICE_BREATH = 0.8, VOICE_HUSH = 0.3, VOICE_SIDE = [0.25, 0.5], VOICE_SOFT = 2, VOICE_PART_LEAST = 2;
function voiceCuts(talk, n, end, silent = null) {
  if (talk.length < n) return null;
  const gaps = silent || [[-Infinity, talk[0][0]], ...talk.slice(1).map(([a], k) => [talk[k][1], a]), [talk[talk.length - 1][1], Infinity]];
  const long = ([a, b]) => b - a, pauses = gaps.slice(1, -1).map((gap, k) => ({ k, long: long(gap) })).sort((p, q) => q.long - p.long);
  const cuts = pauses.slice(0, n - 1), left = pauses[n - 1] ? pauses[n - 1].long : silent ? 0 : VOICE_BREATH;
  if (n > 1 && cuts[n - 2].long < VOICE_CLEAR * (silent ? Math.max(left, VOICE_HUSH) : left)) return null;
  const ends = cuts.map((p) => p.k).sort((a, b) => a - b).concat(talk.length - 1), out = [];
  let from = 0;
  for (const e of ends) {
    const before = gaps[from], after = gaps[e + 1];
    const a = Math.max(before[1], talk[from][0] - VOICE_SOFT), b = Math.min(after[0], talk[e][1] + VOICE_SOFT);
    out.push([Math.max(0, a - Math.min(VOICE_SIDE[0], long(before) / 2)), Math.min(end, b + Math.min(VOICE_SIDE[1], long(after) / 2))]);
    from = e + 1;
  }
  return out.every(([a, b]) => b - a >= VOICE_PART_LEAST) ? out : null;
}

// Whether two parts are the same sound: as long as each other, and their loudness goes the same way, wherever in half a second
// the one begins before the other. (In the recording above one memory is in twice, one after the other: 0.998, and 0.97 were the
// two read half a step apart; its other neighbours 0.32 at most, and 1,500 other pairs 0.35.)
const VOICE_ALIKE = 0.9, VOICE_SHIFT = 0.5;
function voiceSame(levels, p, q) {
  if (Math.abs((p[1] - p[0]) - (q[1] - q[0])) > VOICE_SHIFT) return false;
  const [a, b] = [p, q].map(([from, to]) => levels.slice(Math.round(from / VOICE_STEP), Math.round(to / VOICE_STEP)));
  for (let s = -Math.round(VOICE_SHIFT / VOICE_STEP); s <= VOICE_SHIFT / VOICE_STEP; s++) {
    const u = a.slice(Math.max(0, s)), v = b.slice(Math.max(0, -s)), n = Math.min(u.length, v.length);
    let mu = 0, mv = 0, uv = 0, uu = 0, vv = 0;
    for (let i = 0; i < n; i++) { mu += u[i] / n; mv += v[i] / n; }
    for (let i = 0; i < n; i++) { const x = u[i] - mu, y = v[i] - mv; uv += x * y; uu += x * x; vv += y * y; }
    if (uv >= VOICE_ALIKE * Math.sqrt(uu * vv) && uv > 0) return true;
  }
  return false;
}
// The recording in n memories, {parts, twice}, or null. One that is there twice in a row is taken once, up to VOICE_TWICE such
// (twice: how many were left out).
const VOICE_TWICE = 3;
function voiceParts(levels, talk, n, silent) {
  for (let twice = 0; twice <= VOICE_TWICE; twice++) {
    const all = voiceCuts(talk, n + twice, levels.length * VOICE_STEP, silent), parts = all && all.filter((p, k) => !k || !voiceSame(levels, all[k - 1], p));
    if (parts && parts.length === n) return { parts, twice };
  }
  return null;
}

// ---- reading a file. The window decodes a whole file at once, at its full rate: 20 MB of memory for each minute. An MP3 is
// therefore read in pieces, cut between its frames, each of which says how long it is and stands by itself (nearly: its
// first two may need what came before them). That also gives where in the file each moment is, to cut a memory out of it. Any
// other kind longer than VOICE_WHOLE is only played, not looked into.

const VOICE_PIECE = 4 << 20, VOICE_WHOLE = 40 * 60;
const MP3_KBPS = { 1: [0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320], 2: [0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160] };
const MP3_RATE = { 3: [44100, 48000, 32000], 2: [22050, 24000, 16000], 0: [11025, 12000, 8000] };     // by the version's bits
// The MP3 frame that starts at b[i]: {size: its bytes, secs}, or null.
function voiceMp3Frame(b, i) {
  if (b[i] !== 0xff || (b[i + 1] & 0xe6) !== 0xe2) return null;            // (the sync bits, and layer III)
  const version = (b[i + 1] >> 3) & 3, rate = MP3_RATE[version] && MP3_RATE[version][(b[i + 2] >> 2) & 3];
  const kbps = MP3_KBPS[version === 3 ? 1 : 2][b[i + 2] >> 4];
  if (!rate || !kbps) return null;
  const samples = version === 3 ? 1152 : 576;
  return { size: Math.floor(samples / 8 * kbps * 1000 / rate) + ((b[i + 2] >> 1) & 1), secs: samples / rate };
}
// Where the frames start in b from i on (past an ID3 tag, or something that is no frame), or -1: two in a row are taken for it.
function voiceMp3Start(b, i = 0) {
  if (b[i] === 0x49 && b[i + 1] === 0x44 && b[i + 2] === 0x33) {
    i += 10 + ((b[i + 6] & 127) << 21 | (b[i + 7] & 127) << 14 | (b[i + 8] & 127) << 7 | b[i + 9] & 127);
  }
  for (; i + 4 < b.length; i++) {
    const f = voiceMp3Frame(b, i);
    if (f && (i + f.size + 4 > b.length || voiceMp3Frame(b, i + f.size))) return i;
  }
  return -1;
}

const voiceDecoder = () => new OfflineAudioContext(1, 1, 8000);        // (speech is all there below 4 kHz)
async function voiceDecode(bytes) {
  const got = await voiceDecoder().decodeAudioData(bytes);
  return { pcm: got.getChannelData(0), rate: got.sampleRate, long: got.duration };
}
// How long the window's player says a file is; an error where it cannot play it.
function voiceLasts(url) {
  return new Promise((ok, no) => {
    const a = new Audio();
    a.preload = 'metadata';
    a.onloadedmetadata = () => { ok(a.duration); a.removeAttribute('src'); a.load(); };
    a.onerror = () => no(new Error('play'));
    a.src = url;
  });
}

// {long, levels, times: for an MP3, [byte, second] of every frame's start} or an error where it does not play.
async function voiceRead(url, size, name, onPart = () => {}) {
  const long = await voiceLasts(url), mp3 = /\.mp3$/i.test(name) ? await voiceReadMp3(url, size, onPart) : null;
  if (mp3) return mp3;
  if (Number.isFinite(long) && long > VOICE_WHOLE) return { long, levels: null };
  const got = await voiceDecode(await (await fetch(url)).arrayBuffer());
  return { long: got.long, levels: voiceLevels(got.pcm, got.rate) };
}
// (null for a file that is no MP3 for all its name, or whose frames do not add up to what is heard in it)
async function voiceReadMp3(url, size, onPart) {
  const levels = [], times = [];
  let held = new Uint8Array(0), at = 0, base = 0;          // held: bytes read and not yet decoded, the first of them the file's `base`
  for (let from = 0; from < size; from += VOICE_PIECE) {
    const r = await fetch(url, { headers: { Range: `bytes=${from}-${Math.min(size, from + VOICE_PIECE) - 1}` } });
    const more = new Uint8Array(await r.arrayBuffer()), b = new Uint8Array(held.length + more.length);
    b.set(held);
    b.set(more, held.length);
    let i = voiceMp3Start(b), start = i, t0 = at;
    while (i >= 0 && i + 4 <= b.length) {
      const f = voiceMp3Frame(b, i);
      if (!f) { const next = voiceMp3Start(b, i + 1); if (next < 0) break; i = next; continue; }
      if (i + f.size > b.length && from + VOICE_PIECE < size) break;         // (its rest comes with the next piece)
      times.push([base + i, at]);
      at += f.secs;
      i += f.size;
    }
    if (start >= 0 && i > start) {
      const got = await voiceDecode(b.slice(start, i).buffer).catch(() => null);
      if (got) voiceLevels(got.pcm, got.rate, levels, t0);
    }
    const kept = Math.min(b.length, i >= 0 ? i : b.length);
    held = b.slice(kept);
    base += kept;
    onPart(Math.min(1, (from + VOICE_PIECE) / size));
  }
  if (!at || Math.abs(levels.length * VOICE_STEP - at) > 0.2 + at * 0.02) return null;
  times.push([size, at]);
  return { long: at, levels, times };
}
// The bytes of an MP3 between two moments, whole frames.
function voiceBytes(times, a, b) {
  const find = (s) => { let lo = 0, hi = times.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; if (times[m][1] <= s) lo = m; else hi = m - 1; } return lo; };
  return [times[find(a)][0], times[Math.min(times.length - 1, find(b) + 1)][0]];
}

// ---- the import, step by step

async function voiceImportGo(send) {
  const turn = ++vimp.turn;
  vimp.note = '';
  try {
    const got = await send(turn);
    if (turn !== vimp.turn || got === null) return;
    if (got.none) { vimp.step = 'choose'; voiceImportDraw(); return; }
    if (!got.ok) throw new Error(got.error || 'The files could not be read.');
    await voiceImportRead(got, turn);
  } catch (e) {
    if (turn !== vimp.turn) return;
    Object.assign(vimp, { step: 'choose', note: String(e.message || e) });
    voiceImportDraw();
  }
}
const voiceImportPick = (from) => voiceImportGo(async () => {
  vimp.step = 'dialog';
  voiceImportDraw();
  return postJSON('/api/voice/import/pick', { from });
});
// Dropped on the page: files, folders with all that is in them, a zip. Sent one after another, under their folders' names.
const voiceImportDrop = (entries) => voiceImportGo(async (turn) => {
  Object.assign(vimp, { step: 'reading', at: 0, what: 'Taking in the files' });
  voiceImportDraw();
  const files = [];
  const walk = async (e, dir) => {
    if (e instanceof File) files.push([e.name, e]);
    else if (e.isFile) files.push([dir + e.name, await new Promise((ok, no) => { e.file(ok, no); })]);
    else {
      const r = e.createReader();
      for (;;) {
        const some = await new Promise((ok, no) => { r.readEntries(ok, no); });
        if (!some.length) break;
        for (const x of some) await walk(x, `${dir}${e.name}/`);
      }
    }
  };
  for (const e of entries) await walk(e, '');
  const { n } = await postJSON('/api/voice/import/start');
  for (let k = 0; k < files.length; k++) {
    if (turn !== vimp.turn) return null;
    voiceImportAt(k / files.length);
    const r = await fetch(`/api/voice/import/file?n=${n}&name=${encodeURIComponent(files[k][0])}`,
                          { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body: files[k][1] });
    const said = await r.json();
    if (!said.ok) throw new Error(said.error);
  }
  return postJSON('/api/voice/import/look', { n });
});

// Every file opened, three at a time: whether it plays, and what it is like.
async function voiceImportRead(look, turn) {
  Object.assign(vimp, { look, n: look.n, rows: look.items.map((it) => ({ ...it, take: !!(it.id && it.sure), read: null, bad: false })) });
  vimp.cuts.clear();
  if (vimp.one && vimp.rows.length) vimp.rows = vimp.rows.slice(0, 1).map((r) => ({ ...r, id: vimp.one, sure: true, take: true, span: null }));
  Object.assign(vimp, { step: 'reading', at: 0, what: 'Opening each file' });
  voiceImportDraw();
  const rows = vimp.rows.slice(), part = new Map();
  let next = 0, done = 0;
  const worker = async () => {
    while (next < rows.length && turn === vimp.turn) {
      const r = rows[next++];
      try {
        r.read = await voiceRead(voiceImportUrl(r), r.size, r.name, (share) => { part.set(r.i, share); voiceImportAt((done + [...part.values()].reduce((a, b) => a + b, 0)) / rows.length); });
      } catch (e) { r.bad = true; r.take = false; }          // (and it cannot be ticked)
      part.delete(r.i);
      done++;
      voiceImportAt(done / rows.length);
    }
  };
  await Promise.all([worker(), worker(), worker()]);
  if (turn !== vimp.turn) return;
  for (const r of rows) voiceImportCut(r);
  voiceImportHeard();
  if (vimp.one) {
    const r = vimp.rows[0];
    if (r && !r.bad) { await voiceImportKeep(); return; }
    Object.assign(vimp, { step: 'choose', note: r ? `${voiceBase(r)} cannot be played here.` : look.words.length ? 'That is a text: add it under Sound files, beside the sounds.' : 'That is no sound file the app can play.' });
    voiceImportDraw();
    return;
  }
  vimp.step = 'review';
  voiceImportDraw();
}
// What came of it, for the app's log: a report of a player's tells by it why a recording was not cut. Numbers, no file's name.
function voiceImportHeard() {
  const long = [...vimp.cuts.values()].map((c) => ({ secs: Math.round(c.r.read.long) || 0, talk: c.talk, silent: c.silent, parts: c.parts ? c.parts.length : 0, twice: c.twice }));
  postJSON('/api/voice/import/heard', { files: vimp.rows.length, sure: vimp.rows.filter((r) => r.id && r.sure).length, broken: vimp.rows.filter((r) => r.bad).length, long }).catch(() => null);
}
const voiceImportUrl = (r, bytes) => `/api/voice/import/sound?n=${vimp.n}&i=${r.i}${bytes ? `&from=${bytes[0]}&to=${bytes[1]}` : ''}`;
const voiceBase = (r) => r.name.slice(r.name.lastIndexOf('/') + 1);

// A recording of many: one whose name says so ("Zelda 1-10"), or a long one that is no single memory. Tried against what it may
// be: the memories its name says, else all of a narrator, or all there are.
const VOICE_LONG = 6 * 60;
function voiceImportCut(r) {
  if (r.bad || !r.read || (!r.span && (r.read.long < VOICE_LONG || r.sure))) return;
  const sets = r.span ? [voice.list.filter((v) => v.who === r.who && v.no >= r.span[0] && v.no <= r.span[1])]
    : r.who ? [voice.list.filter((v) => v.who === r.who)] : [...Object.keys(VOICE_WHO).map((who) => voice.list.filter((v) => v.who === who)), voiceInOrder()];
  const cut = { r, sets, parts: null, twice: 0, talk: 0, silent: 0, ids: [], on: false };
  vimp.cuts.set(r.i, cut);
  r.id = null;
  r.take = false;
  if (!r.read.levels) return;
  const levels = r.read.levels, talk = voiceTalk(levels), silent = voiceSilent(levels, talk);
  Object.assign(cut, { talk: talk.length, silent: silent.slice(1, -1).filter(([a, b]) => b - a >= VOICE_HUSH).length });
  // (by what is wholly silent first: where a recording has that between its memories, it says more than how long the pauses are)
  for (const by of [silent, null]) {
    const fit = sets.map((set) => ({ set, ...voiceParts(levels, talk, set.length, by) })).filter((f) => f.parts);
    if (fit.length === 1) Object.assign(cut, { parts: fit[0].parts, twice: fit[0].twice, ids: fit[0].set.map((v) => v.id) });
    if (fit.length) return;              // (more than one way it could fall: which one is not for the app to say)
  }
}
const voiceInOrder = () => Object.keys(VOICE_WHO).flatMap((who) => voice.list.filter((v) => v.who === who));

// What is to be kept: the rows ticked, and the recordings to be cut. One sound for each memory: a file of its own goes before
// its part of a recording, and that of the first recording before another's.
function voiceImportTake() {
  const out = [], has = new Set();
  const like = (levels, long) => ({ long, ...(levels && levels.length ? { shape: voiceShapeOf(levels), talk: voiceTalk(levels).slice(0, 2000) } : {}) });
  for (const r of vimp.rows) if (r.take && r.id) { has.add(r.id); out.push({ i: r.i, id: r.id, ...like(r.read.levels, r.read.long) }); }
  for (const c of vimp.cuts.values()) {
    if (!c.on) continue;
    c.parts.forEach(([a, b], k) => {
      if (has.has(c.ids[k])) return;
      has.add(c.ids[k]);
      const levels = c.r.read.levels.slice(Math.round(a / VOICE_STEP), Math.round(b / VOICE_STEP));
      out.push({ i: c.r.i, id: c.ids[k], from: a, to: b, ...(c.r.read.times ? { bytes: voiceBytes(c.r.read.times, a, b) } : {}), ...like(levels, b - a) });
    });
  }
  return out;
}
async function voiceImportKeep() {
  const take = voiceImportTake(), turn = ++vimp.turn, one = vimp.one;
  Object.assign(vimp, { step: 'reading', at: 1, what: 'Copying them into the app' });
  voiceImportDraw();
  let res;
  try { res = await postJSON('/api/voice/import/keep', { n: vimp.n, take }); } catch (e) { res = { ok: false, error: 'the app could not reach its server' }; }
  if (turn !== vimp.turn) return;
  if (!res.ok) { Object.assign(vimp, { step: one ? 'choose' : 'review', note: `Not added: ${res.error}` }); voiceImportDraw(); return; }
  await loadVoice();
  if (turn !== vimp.turn) return;
  const said = [res.kept ? `${res.kept} sound${res.kept > 1 ? 's' : ''} added` : '', res.words ? `words for ${res.words}` : ''].filter(Boolean).join(', ');
  voiceImportClose(said ? `${said[0].toUpperCase()}${said.slice(1)}.` : 'Nothing was added.');
}

// ---- the page

function voiceImportAt(share) {
  vimp.at = share;
  const bar = document.querySelector('.vibar i');
  if (bar) bar.style.width = `${Math.round(share * 100)}%`;
}

const voiceLabel = (v) => `${voiceNo(v)} · ${v.title}`;
// How a memory is written on this page: its title only where the player may know it (voiceOpen), or asked to see them all.
const voiceTold = (v) => (vimp.titles || voiceOpen(v) ? voiceLabel(v) : voiceNo(v));
function voiceImportRender(body) {
  const one = vimp.one && voice.byId.get(vimp.one);
  const head = `<div class="vihead"><button class="btn" data-vi="back">‹ Voice memories</button><b>${one ? `A sound for ${escapeHtml(voiceNo(one))}, “${escapeHtml(one.title)}”` : 'Your sound files'}</b></div>`;
  const note = vimp.note ? `<p class="vinote">${escapeHtml(vimp.note)}</p>` : '';
  if (vimp.step === 'reading' || vimp.step === 'dialog') {
    body.innerHTML = `<div class="vm">${head}${vimp.step === 'dialog' ? '<p class="note">Choose them in the window Windows has opened (it may be behind this one).</p>'
      : `<p class="note">${vimp.what}…</p><div class="vibar"><i style="width:${Math.round(vimp.at * 100)}%"></i></div>`}</div>`;
    return;
  }
  body.innerHTML = `<div class="vm">${head}${note}${vimp.step === 'review' ? voiceReviewHtml() : voiceChooseHtml(one)}</div>`;
}

function voiceChooseHtml(one) {
  const have = Object.entries(VOICE_WHO).map(([who, w]) => {
    const all = voice.list.filter((v) => v.who === who);
    return `<div><img src="${voicePic(who, 'Icon')}" alt=""><b>${w.name}</b><span>${all.filter((v) => v.sound).length} of ${all.length}</span></div>`;
  }).join('');
  const any = voice.list.some((v) => v.sound);
  return `<div class="vidrop"><b>${one ? 'Drop its file here' : 'Drop them here'}</b><span>${one ? '' : 'files, a folder or a zip'}</span>
      <div><button class="btn gold" data-vi="files">Choose ${one ? 'the file' : 'files'}…</button>${one ? '' : '<button class="btn" data-vi="folder">Choose a folder…</button>'}</div></div>
    ${one ? '' : `<p class="note">Each file is matched by what it is called: the narrator and number (“Zelda 67.mp3”, or “067” in a folder “Zelda”), or its title in any of the
      game's languages. You see the list before anything is added, and can put a match right.</p>
    <p class="note">A text beside a sound, with the same name, gives its words: .srt, .vtt or .lrc with their times, .txt without. One .txt with many of them works too, each under its title.</p>`}
    <p class="note">MP3, M4A, AAC, OGG, Opus, WAV, FLAC and WebM play. ${one ? '' : 'One long recording of many memories works too, best as an MP3: it is cut at the pauses between them. '}They are copied into the app's own folder, so an update keeps them.</p>
    ${one ? '' : `<div class="vihave">${have}</div>`}
    ${any && !one ? `<div class="vmreset">${vimp.sure ? 'Take every sound and text out of the app? Your own files stay where they are. <a data-vi="removeyes">Yes, take them out</a> · <a data-vi="removeno">No</a>'
      : '<a data-vi="remove">Take all sounds out of the app</a>'}</div>` : ''}`;
}

function voiceReviewHtml() {
  const L = vimp.look, rows = vimp.rows.filter((r) => !vimp.cuts.has(r.i));
  const taken = voiceImportTaken(), n = taken.size, check = rows.filter((r) => !(r.id && r.sure) || r.bad), good = rows.filter((r) => !check.includes(r));
  const missing = voice.list.filter((v) => !v.sound && !taken.has(v.id));
  const secret = vimp.rows.length && !state.showUndiscovered ? `<label class="sw vititles"><input type="checkbox" data-vititles ${vimp.titles ? 'checked' : ''}><u></u><span>Show the titles of those not found yet</span></label>` : '';
  const words = L.words.length ? `<p class="note">Words for ${L.words.length} memor${L.words.length > 1 ? 'ies' : 'y'} were found in your texts.</p>` : '';
  if (!vimp.rows.length && !L.words.length) {
    return `<p>No sound files were found there.</p><button class="btn" data-vi="again">Choose others</button>`;
  }
  return `${voiceOrderHtml()}${[...vimp.cuts.values()].map(voiceCutHtml).join('')}
    <datalist id="vmall">${voiceInOrder().map((v) => `<option value="${escapeHtml(voiceTold(v))}">`).join('')}</datalist>${secret}
    ${check.length ? `<h3>To check <small>${check.length}</small></h3><div class="virows">${check.map(voiceFileRow).join('')}</div>` : ''}
    ${good.length ? `<h3>Matched <small>${good.length}</small></h3><div class="virows">${good.map(voiceFileRow).join('')}</div>` : ''}
    ${words}${L.other ? `<p class="note">${L.other} other file${L.other > 1 ? 's' : ''} left out (no sounds).</p>` : ''}
    ${missing.length ? `<details><summary>${missing.length} memor${missing.length > 1 ? 'ies' : 'y'} still without a sound</summary><p class="note">${missing.map((v) => escapeHtml(voiceTold(v))).join('<br>')}</p></details>` : ''}
    <div class="vifoot"><button class="btn gold" data-vi="keep" ${n || L.words.length ? '' : 'disabled'}>${n ? `Add ${n} sound${n > 1 ? 's' : ''}` : L.words.length ? 'Add the words' : 'Add'}</button>
      <button class="btn" data-vi="again">Choose others</button></div>`;
}
// The memories that get a sound from what is ticked now.
const voiceImportTaken = () => new Set([...vimp.rows.filter((r) => r.take && r.id).map((r) => r.id), ...[...vimp.cuts.values()].filter((c) => c.on).flatMap((c) => c.ids)]);

function voiceFileRow(r) {
  const v = r.id && voice.byId.get(r.id), dir = r.name.slice(0, r.name.lastIndexOf('/') + 1);
  // (a file that has the title in its name gives nothing away)
  const label = !v ? '' : r.how === 'title' || r.how === 'both' ? voiceLabel(v) : voiceTold(v);
  const why = r.bad ? 'This file cannot be played here.' : r.note || (v && !r.sure ? 'Is this the one?' : !v ? 'Which one is it?' : '');
  const old = v && v.sound && !r.bad ? `takes the place of the one you have${v.words && !r.text && !vimp.look.words.includes(v.id) ? ', and its words go with that one' : ''}` : '';
  const more = [r.read && r.read.long ? voiceClockText(r.read.long) : '', r.text ? 'with its words' : '', old].filter(Boolean).join(' · ');
  return `<div class="virow${r.bad ? ' bad' : ''}" data-vifile="${r.i}">
    <label title="Add it"><input type="checkbox" data-vitake ${r.take ? 'checked' : ''} ${r.bad || !r.id ? 'disabled' : ''}></label>
    <button class="vpb" data-vi="try" title="Hear it" ${r.bad ? 'disabled' : ''}><i></i></button>
    <span class="viname" title="${escapeHtml(r.name)}">${escapeHtml(voiceBase(r))}<small>${escapeHtml([dir, more].filter(Boolean).join(' · '))}</small></span>
    <span class="viwho"><input type="text" list="vmall" data-viid placeholder="Number or title" value="${escapeHtml(label)}" ${r.bad ? 'disabled' : ''}>${why ? `<small>${escapeHtml(why)}</small>` : ''}</span></div>`;
}

// A full set whose names say nothing (voicefiles.Import.order): taken in its order only if the player says so.
function voiceOrderHtml() {
  const o = vimp.look.order;
  if (!o) return '';
  const at = Object.keys(o.ids).map(Number).sort((a, b) => a - b), of = (i) => vimp.rows.find((r) => r.i === i);
  const say = (i) => `“${escapeHtml(voiceBase(of(i)))}” would be ${escapeHtml(voiceNo(voice.byId.get(o.ids[i])))}`;
  return `<div class="viask"><p>The names of these ${at.length} files do not say which memory each is, but there are as many as ${o.who.length > 1 ? 'there are memories' : `${VOICE_WHO[o.who[0]].name} has`}.
    Taken in their order, ${say(at[0])} and ${say(at.at(-1))}.</p><button class="btn gold" data-vi="order">Take them in this order</button></div>`;
}

function voiceCutHtml(c) {
  const name = `“${escapeHtml(voiceBase(c.r))}” (${voiceClockText(c.r.read.long)})`;
  const whose = (set) => (set.length === voice.list.length ? 'there are memories'
    : set.length === voice.list.filter((v) => v.who === set[0].who).length ? `${VOICE_WHO[set[0].who].name} has memories`
      : `${VOICE_WHO[set[0].who].name} ${set[0].no} to ${set.at(-1).no}`);
  if (!c.parts) {
    const can = !c.r.read.levels ? 'is too long to look into. As an MP3 it could be cut into its memories.'
      : `does not fall clearly into ${c.sets.length > 1 ? 'as many parts as a narrator has memories' : `${c.sets[0].length} parts`} at its pauses${
        c.silent ? ` (it has ${c.silent + 1} with silence between them)` : ''}, so it cannot be cut by itself.`;
    return `<div class="viask"><p>${name} ${can}</p></div>`;
  }
  const set = c.ids.map((id) => voice.byId.get(id)), own = c.on ? vimp.rows.filter((r) => r.take && c.ids.includes(r.id)).length : 0;
  const part = (v, k) => `<button data-vi="part" data-k="${k}" title="${escapeHtml(voiceNo(v))} · ${voiceClockText(c.parts[k][1] - c.parts[k][0])}">${v.no}</button>`;
  const told = Object.keys(VOICE_WHO).map((who) => [who, set.map((v, k) => (v.who === who ? part(v, k) : '')).join('')]).filter(([, parts]) => parts);
  const twice = !c.twice ? '' : c.twice > 1 ? ` ${c.twice} more are the one before them again, and left out.` : ' One of them is in it twice in a row, and taken once.';
  return `<div class="viask" data-vicut="${c.r.i}"><p>${name} falls into ${c.parts.length} parts at its pauses, as many as ${whose(set)}.${twice} Try a few to see that each number is right:</p>
    ${told.map(([who, parts]) => `${told.length > 1 ? `<h4>${VOICE_WHO[who].name}</h4>` : ''}<div class="vicuts">${parts}</div>`).join('')}
    <label class="sw"><input type="checkbox" data-vicutit ${c.on ? 'checked' : ''}><u></u><span>Cut it and add the parts</span></label>${own ? `<p class="note">${own} of them ha${own > 1 ? 've' : 's'} a file of ${own > 1 ? 'their' : 'its'} own in this list: that one is taken.</p>` : ''}</div>`;
}

// ---- its buttons

const vimpAudio = new Audio();
let vimpPlaying = '';
function voiceImportPlay(key, url, from = 0, to = null) {
  const same = vimpPlaying === key && !vimpAudio.paused;
  vimpAudio.pause();
  vimpPlaying = same ? '' : key;
  if (!same) {
    if (voiceTelling()) voicePause();
    vimpAudio.volume = voicePrefs.vol;
    vimpAudio.src = `${url}#t=${from}${to == null ? '' : `,${to}`}`;
    vimpAudio.play().catch(() => { vimpPlaying = ''; voiceImportMarks(); });
  }
  voiceImportMarks();
}
function voiceImportMarks() {
  const on = vimpAudio.paused && vimpAudio.currentTime > 0 ? '' : vimpPlaying;
  for (const el of document.querySelectorAll('[data-vifile]')) el.classList.toggle('on', on === `f${el.dataset.vifile}`);
  for (const el of document.querySelectorAll('[data-vicut] [data-k]')) el.classList.toggle('on', on === `c${el.closest('[data-vicut]').dataset.vicut}-${el.dataset.k}`);
}
for (const kind of ['pause', 'ended', 'playing']) vimpAudio.addEventListener(kind, voiceImportMarks);

$('bookbody').addEventListener('click', async (e) => {
  const b = e.target.closest('[data-vi]');
  if (!b || !vimp.open) return;
  const act = b.dataset.vi, file = b.closest('[data-vifile]'), cut = b.closest('[data-vicut]');
  if (act === 'back') voiceImportClose();
  else if (act === 'files' || act === 'folder') voiceImportPick(act);
  else if (act === 'again') voiceImportOpen(null);
  else if (act === 'try') { const r = vimp.rows.find((x) => x.i === +file.dataset.vifile); voiceImportPlay(`f${r.i}`, voiceImportUrl(r)); }
  else if (act === 'part') {
    const c = vimp.cuts.get(+cut.dataset.vicut), k = +b.dataset.k, [from, to] = c.parts[k];
    if (c.r.read.times) voiceImportPlay(`c${c.r.i}-${k}`, voiceImportUrl(c.r, voiceBytes(c.r.read.times, from, to)));
    else voiceImportPlay(`c${c.r.i}-${k}`, voiceImportUrl(c.r), from, to);
  } else if (act === 'order') {
    for (const r of vimp.rows) if (vimp.look.order.ids[r.i]) Object.assign(r, { id: vimp.look.order.ids[r.i], sure: true, take: !r.bad, note: '' });
    vimp.look.order = null;
    renderBook();
  } else if (act === 'keep') { vimpAudio.pause(); voiceImportKeep(); }
  else if (act === 'remove' || act === 'removeno') { vimp.sure = act === 'remove'; renderBook(); }
  else if (act === 'removeyes') {
    vimp.sure = false;
    const res = await postJSON('/api/voice/remove', { ids: 'all' }).catch(() => ({ ok: false }));
    if (res.ok && vnow) voiceClose();
    await loadVoice();
    vimp.note = res.ok ? 'The sounds are out of the app.' : `That did not work: ${res.error || 'the app could not reach its server'}`;
    voiceImportDraw();
  }
});
$('bookbody').addEventListener('change', (e) => {
  if (!vimp.open) return;
  const el = e.target, file = el.closest('[data-vifile]'), cut = el.closest('[data-vicut]');
  if ('vititles' in el.dataset) { vimp.titles = el.checked; voiceImportAgain(); return; }
  if (cut) { vimp.cuts.get(+cut.dataset.vicut).on = el.checked; voiceImportAgain(); return; }
  const r = file && vimp.rows.find((x) => x.i === +file.dataset.vifile);
  if (!r) return;
  if ('vitake' in el.dataset) r.take = el.checked;
  else {
    const v = voiceNamed(el.value);
    // (one file for each memory: the one put right by hand takes it from another that had it)
    for (const o of vimp.rows) if (v && o !== r && o.id === v.id) Object.assign(o, { id: null, sure: false, take: false, note: '' });
    Object.assign(r, { id: v ? v.id : null, how: '', sure: !!v, take: !!v, note: v || !el.value.trim() ? '' : 'There is no memory of that name.' });
  }
  voiceImportAgain();
});
// The page drawn again after a change, at the place it was.
function voiceImportAgain() {
  const at = $('bookbody').scrollTop;
  renderBook();
  $('bookbody').scrollTop = at;
  voiceImportMarks();
}
// What was written in a file's field: one of the list, a narrator with a number, or a title.
function voiceNamed(text) {
  const s = text.trim().toLowerCase(), plain = (x) => x.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  if (!s) return null;
  const by = /^(\p{L}[\p{L} ]*?)\s*0*(\d+)\b/u.exec(s);
  const who = by && Object.keys(VOICE_WHO).find((w) => [w.toLowerCase(), VOICE_WHO[w].name.toLowerCase()].includes(by[1].trim()));
  return voice.list.find((v) => voiceLabel(v).toLowerCase() === s) || (who && voice.list.find((v) => v.who === who && v.no === +by[2])) ||
    voice.list.find((v) => plain(v.title) === plain(s)) || null;
}

// Dropped anywhere on the window while this page is up (elsewhere, and at other times, a file dropped would be opened by the
// window in the app's place).
for (const kind of ['dragover', 'drop']) {
  addEventListener(kind, (e) => {
    if (!e.dataTransfer || ![...e.dataTransfer.types].includes('Files')) return;
    e.preventDefault();
    const here = voiceImportUp() && vimp.step !== 'reading' && vimp.step !== 'dialog';
    e.dataTransfer.dropEffect = here ? 'copy' : 'none';
    const box = document.querySelector('.vidrop');
    if (box) box.classList.toggle('over', here && kind === 'dragover');
    // (as entries, which a folder can be walked by; a plain file where the window gives none)
    if (kind === 'drop' && here) voiceImportDrop([...e.dataTransfer.items].map((x) => x.webkitGetAsEntry() || x.getAsFile()).filter(Boolean));
  });
}
addEventListener('dragleave', (e) => { const box = document.querySelector('.vidrop'); if (box && !e.relatedTarget) box.classList.remove('over'); });
