// Bringing in the player's own recordings and sound files for the voice memories: the page in the book where they are dropped or
// chosen. One video of the official app is enough, one long recording, or a file for each memory. Every sound is measured here
// (voicemedia.js); the server says which memories it holds, by their sound, reads their words off a film's pictures, and knows
// whether words are a memory's own (app/voicefiles.py). The player sees what was found, with the picture beside the words where
// something in them is not right and the place in a sound where something is wrong, and what they agree to is cut out, copied into the
// app and kept. Putting one right by hand, here and later on: voicefix.js.
'use strict';

const vimp = { open: false, step: 'choose', one: null, n: null, look: null, rows: [], cuts: new Map(), words: new Map(), files: [], media: null, at: 0, what: '', of: 0,
               note: '', sure: false, turn: 0, titles: false, all: false, said: { text: '', till: 0 } };
const voiceImporting = () => vimp.open;
// What the last import came to, on the page it went back to, for a while.
const VOICE_SAID = 15;
const voiceImportSaid = () => (vimp.said.text && performance.now() < vimp.said.till ? `<p class="vinote">${escapeHtml(vimp.said.text)}</p>` : '');

// Its page is up. (An import goes on while the player looks at something else, or puts a memory right: its steps are drawn only here.)
const voiceImportUp = () => vimp.open && !voiceFixing() && book.view === 'voice' && !$('book').hidden;
function voiceImportDraw() { if (voiceImportUp()) renderBook(); }

function voiceImportEmpty() {
  vimp.turn++;                           // (one still under way is given up: its answers come to nothing)
  vimpAudio.pause();
  voiceImportShut();
  Object.assign(vimp, { look: null, rows: [], files: [], note: '', all: false });
  vimp.cuts.clear();
  vimp.words.clear();
}
// v: the one memory a file is wanted for (its row's or its card's "No sound"), or null for any.
function voiceImportOpen(v) {
  if (!voiceFixFree(() => voiceImportOpen(v))) return;
  voiceImportEmpty();
  Object.assign(vimp, { open: true, step: 'choose', one: v ? v.id : null, sure: false });
  vocr.added = false;
  voiceOcrAsk();
  if (book.view !== 'voice' || $('book').hidden) openBook('voice'); else renderBook();
  $('bookbody').scrollTop = 0;
}
function voiceImportClose(note = '') {
  voiceImportEmpty();
  Object.assign(vimp, { open: false, said: { text: note, till: performance.now() + VOICE_SAID * 1000 } });
  postJSON('/api/voice/import/cancel').catch(() => null);
  voicePage();
}

// ---- the import, step by step

function voiceImportStep(what, of = 0) {
  Object.assign(vimp, { step: 'reading', what, of: of > 1 ? of : 0, at: 0 });
  voiceImportDraw();
}
// How far the step is.
function voiceImportAt(share) {
  vimp.at = share;
  const bar = document.querySelector('.vibar i'), count = document.querySelector('.vicount');
  if (bar) bar.style.width = `${Math.round(share * 100)}%`;
  if (count) count.textContent = voiceImportCount();
}
const voiceImportCount = () => (vimp.of ? `${Math.floor(vimp.at * vimp.of + 1e-6)} of ${vimp.of}` : '');
// fn for each of a list, `most` at a time; its second argument is called with how far it is with one. An error where the import
// was given up meanwhile.
async function voiceEach(turn, list, fn, most = 3) {
  const part = new Map();
  let next = 0, done = 0, wrong = false;
  const show = () => { if (turn === vimp.turn) voiceImportAt((done + [...part.values()].reduce((a, b) => a + b, 0)) / list.length); };
  const worker = async () => {
    while (next < list.length && turn === vimp.turn && !wrong) {         // (where one fails nothing more is begun: what it was read from is closed then)
      const x = list[next++];
      try { await fn(x, (share) => { part.set(x, share); show(); }); } catch (e) { wrong = true; throw e; }
      part.delete(x);
      done++;
      show();
    }
  };
  await Promise.all(Array.from({ length: most }, worker));
  if (turn !== vimp.turn) throw new Error('given up');
}
// The same for what is to be done with parts of recordings, [{r, ...}]: each recording is opened for the first of its jobs, and closed
// after the last.
async function voiceEachOpen(turn, jobs, fn, most) {
  const open = new Map();
  for (const j of jobs) open.set(j.r.i, { left: (open.get(j.r.i) || { left: 0 }).left + 1, media: null });
  const shut = (o) => { if (o.media) o.media.then((m) => m.close(), () => null); o.media = null; };
  try {
    await voiceEach(turn, jobs, async (j) => {
      const o = open.get(j.r.i);
      o.media = o.media || voiceMediaOpen(voiceFrom(j.r));
      await fn(await o.media, j);
      if (!--o.left) shut(o);
    }, most);
  } finally { open.forEach(shut); }
}

async function voiceImportGo(send) {
  const turn = ++vimp.turn;
  vimp.note = '';
  voiceImportShut();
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
// Dropped on the page: files, folders with all that is in them, a zip. Sent one after another, under their folders' names; but a
// film, or a sound larger than VOICE_HELD, stays where it is and is read there (vimp.files), and only the memories cut out of it are sent.
const VOICE_FILM = /\.(mp4|m4v|mov|mkv|webm|3gp)$/i, VOICE_HELD = 64 << 20;
const voiceImportDrop = (entries) => voiceImportGo(async (turn) => {
  voiceImportStep('Taking in the files');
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
  const { n } = await voicePost('start');
  vimp.files = [];
  for (let k = 0; k < files.length; k++) {
    if (turn !== vimp.turn) return null;
    voiceImportAt(k / files.length);
    const [name, file] = files[k];
    let said;
    if (VOICE_FILM.test(name) || (file.size > VOICE_HELD && !/\.zip$/i.test(name))) {
      said = await voicePost('held', { n, name, size: file.size, held: vimp.files.push(file) - 1 });
    } else said = await voiceSend('file', n, { name }, file);
    if (!said.ok) throw new Error(said.error);
  }
  return voicePost('look', { n });
});
// A request to the server's import, asked again where the connection itself came to nothing: with very many just before it Windows turns
// a new one down now and then, and the server never hears of it (4 of 1,600 within half a minute, measured 2026-12-23).
async function voiceAsk(send) {
  for (let k = 0; ; k++) {
    try { return await send(); } catch (e) { if (k === 3 || !(e instanceof TypeError)) throw e; await new Promise((ok) => { setTimeout(ok, 100 * 3 ** k); }); }
  }
}
const voicePost = (what, body = {}) => voiceAsk(() => postJSON(`/api/voice/import/${what}`, body));
// Bytes: a file, a part or a picture.
const voiceSend = (what, n, more, body) => voiceAsk(async () => (await fetch(`/api/voice/import/${what}?${new URLSearchParams({ n, ...more })}`,
  { method: 'POST', headers: { 'Content-Type': 'application/octet-stream' }, body })).json());
const voiceImportUrl = (r) => r.url || `/api/voice/import/sound?n=${vimp.n}&i=${r.i}`;          // (url: one that is in the app already, voicefix.js)
const voiceFrom = (r) => (r.held == null ? voiceImportUrl(r) : vimp.files[r.held]);
const voiceBase = (r) => r.name.slice(r.name.lastIndexOf('/') + 1);

async function voiceImportRead(look, turn) {
  Object.assign(vimp, { look, n: look.n, all: false,
                        rows: look.items.map((it) => ({ ...it, take: !!(it.id && it.sure), read: null, bad: '', found: [], part: null })) });
  vimp.cuts.clear();
  vimp.words.clear();
  vocr.added = false;                                    // (that is told on the first page: this film is read with it)
  if (vimp.one) vimp.rows = vimp.rows.slice(0, 1);
  voiceImportStep(vimp.rows.length > 1 ? 'Opening each file' : 'Listening to it', vimp.rows.length);
  await voiceEach(turn, vimp.rows, async (r, onPart) => {
    try { r.read = await voiceRead(r, onPart); } catch (e) { r.bad = e.say ? e.message : 'This file cannot be played here.'; r.take = false; }
  });
  voiceImportStep('Telling the memories by their sound');
  await voiceImportMatch(turn);
  voiceImportSort();
  await voiceImportTitles(turn);
  voiceImportOnce();
  await voiceImportWords(turn, vimp.rows);
  await voiceImportListen(turn);
  voiceImportHeard();
  if (vimp.one) {
    const r = vimp.rows[0], note = !r ? (look.words.length ? 'That is a text: add it under Sound files, beside the sounds.' : 'That is no sound or video the app can play.')
      : r.bad ? `${voiceBase(r)}: ${r.bad}` : r.other ? `That sounds like ${voiceNo(voice.byId.get(r.other))}, not this one. Add it under Sound files, which tells them apart.` : '';
    // (longer than any memory, and nothing says where in it this one is: the player does)
    const where = !note && !r.part?.id && !r.found.some((f) => f.id === vimp.one) && r.read.long > VOICE_ONE;
    if (!note && !where && !voiceOff(r) && !voiceImportLooks().length) { await voiceImportKeep(); return; }
    if (note) { Object.assign(vimp, { step: 'choose', note }); voiceImportDraw(); return; }
    vimp.step = 'review';
    if (where && !voiceFixing()) { voiceFixCut(vimp.one, r); return; }
    // (another memory is being put right meanwhile: the list says so then)
    if (where) Object.assign(r, { sure: false, take: false, show: true, note: 'It is longer than any memory.' });
  }
  vimp.step = 'review';
  voiceImportDraw();
}
// Seconds: no memory is as long (in English the longest is 36), so a longer file has more in it than one.
const VOICE_ONE = 90;
// Opens a file, to see whether it plays and what it is like: {long, levels, and for one that is taken apart (voiceMediaOpen) media: true, film, shows}. A
// short sound is read whole, by the window itself.
const VOICE_LONG = 6 * 60;
async function voiceRead(r, onPart) {
  // (the window's player gives up where a connection comes to nothing (voiceAsk), as if it could not play the file: it is asked twice)
  const lasts = () => voiceLasts(voiceImportUrl(r));
  if (!r.film && r.held == null && await lasts().catch(lasts) <= VOICE_LONG) {
    const got = await voiceDecode(await voiceAsk(async () => (await fetch(voiceImportUrl(r))).arrayBuffer()));
    return { long: got.long, levels: voiceLevels(got.pcm, got.rate) };
  }
  const m = await voiceMediaOpen(voiceFrom(r));
  try { return { long: m.long, levels: await m.levels(onPart), media: true, film: m.film, shows: m.shows }; } finally { m.close(); }
}
// What came of it, for the app's log: a report of a player's tells by it why a memory was not found. Numbers and kinds, no file's name.
function voiceImportHeard() {
  const long = [...vimp.cuts.values()].map((c) => ({ secs: Math.round(c.r.read.long) || 0, film: c.r.read.film ? 1 : 0, shows: c.r.read.shows || '', lang: c.r.lang || '', by: c.by,
                                                     talk: c.talk, silent: c.silent, parts: c.parts ? c.parts.length : 0, twice: c.twice }));
  const words = [...vimp.words.values()], wrong = [...vimp.rows, ...[...vimp.cuts.values()].flatMap((c) => c.parts || [])].filter(voiceOff).length;
  postJSON('/api/voice/import/heard', { files: vimp.rows.length, sure: vimp.rows.filter((r) => r.id && r.sure).length, sound: vimp.rows.filter((r) => r.how === 'sound').length,
                                        broken: vimp.rows.filter((r) => r.bad).length, words: words.length, exact: words.filter((w) => w.exact).length, wrong, long }).catch(() => null);
}

// ---- which memories they are: by their sound, else by a film's pictures, else by a file's name, or a recording's pauses

// Which memories the sounds hold, asked in rounds of so many levels (two hours of sound, three seconds of work).
const VOICE_ROUND = 360000;
async function voiceImportMatch(turn) {
  const rounds = [];
  let size = Infinity;
  for (const r of vimp.rows.filter((x) => x.read)) {
    if (size + r.read.levels.length > VOICE_ROUND) { rounds.push([]); size = 0; }
    rounds.at(-1).push(r);
    size += r.read.levels.length;
  }
  await voiceEach(turn, rounds, async (some) => {
    const got = await voicePost('match', { n: vimp.n, levels: Object.fromEntries(some.map((r) => [r.i, voiceLevelText(r.read.levels)])) });
    if (!got.ok) throw new Error(got.error);
    for (const r of some) r.found = got.found[r.i] || [];
  }, 1);
}
// The parts of a sound its places (voicematch.find) are: a little of the silence before and after goes with each, up to half of what is
// between two. A memory that is in it more than once is taken where it is most like.
function voicePlaces(found, long) {
  const all = found.map((f, k) => {
    const last = k + 1 === found.length, before = Math.max(0, f.from - (k ? found[k - 1].to : 0)), after = Math.max(0, (last ? long : found[k + 1].from) - f.to);
    return { id: f.id, like: f.like, sure: f.sure, take: f.sure, from: f.from - Math.min(VOICE_SIDE[0], k ? before / 2 : before), to: f.to + Math.min(VOICE_SIDE[1], last ? after : after / 2) };
  });
  return all.filter((p) => !all.some((o) => o.id === p.id && (o.like > p.like || (o.like === p.like && o.from < p.from))));
}
// Each file is one memory, or holds many (a cut): one whose name says so ("Zelda 1-10"), in which more than one was found, or a long
// one that is no single memory by its name. What a sound surely is goes before what its name says, and that before what it only perhaps is.
const VOICE_MORE = 10;                 // seconds
function voiceImportSort() {
  for (const r of vimp.rows) {
    if (r.bad) continue;
    const places = voicePlaces(r.found, r.read.long), sure = places.filter((x) => x.sure), whole = voiceWhole(r), p = places.find((x) => x.id === r.id) || places[0];
    // (a sound file stays as it is, but where much more than the memory is in it, or another one)
    const part = (x) => (whole || sure.some((o) => o !== x) || r.read.long > x.to - x.from + VOICE_MORE ? x : null);
    if (vimp.one) {
      const own = places.find((x) => x.id === vimp.one);
      Object.assign(r, { id: vimp.one, sure: true, take: true, note: '', other: !own && sure.length ? sure[0].id : null, part: own ? part(own) : whole });
    } else if (r.span || (places.length > 1 && (sure.length || !r.sure)) || (r.read.long >= VOICE_LONG && !r.sure)) voiceImportCut(r, places);
    else {
      r.part = whole;
      if (!r.id && r.twice) Object.assign(r, { id: r.twice, note: '' });          // (by its name; which of the two has it: voiceImportOnce)
      if (!p || (!p.sure && r.id && r.id !== p.id)) continue;
      const named = r.id && r.sure && r.id !== p.id ? `Its name says ${voiceNo(voice.byId.get(r.id))}, but this is what it sounds like.` : '';
      Object.assign(r, { sure: p.sure || r.id === p.id, id: p.id, how: 'sound', like: p.like, note: named, part: part(p) });
      r.take = r.sure;
    }
  }
}
// All of a file, as a part of it: for one that is taken apart whatever is in it. (Another is copied as it is.)
const voiceWhole = (r) => (r.read.media ? { from: 0, to: r.read.long } : null);
const voiceCutParts = (c) => (c && c.parts) || [], voiceSure = (c) => voiceCutParts(c).filter((p) => p.sure);
// Whether a part is to be cut out: with the others of its recording, or by itself where the player has shown it (voicefix.js).
const voiceCutTakes = (c, p) => p.take && (c.on || !!p.hand);
// One file for each memory: the one that surely sounds like it, else the one whose name is sure, else one with its words.
function voiceImportOnce() {
  const has = new Map(), rank = (r) => [r.how === 'sound' && r.sure ? 0 : r.sure ? 1 : 2, r.text ? 0 : 1, -(r.like || 0), r.i];
  const by = (p, q) => { const a = rank(p), b = rank(q), k = a.findIndex((x, j) => x !== b[j]); return k < 0 ? 0 : a[k] - b[k]; };
  for (const r of vimp.rows.filter((x) => x.id && !x.bad).sort(by)) {
    if (!has.has(r.id)) has.set(r.id, r);
    else Object.assign(r, { id: null, sure: false, take: false, how: '', note: `The same memory as ${voiceBase(has.get(r.id))}` });
  }
}
function voiceImportCut(r, places, twice = r.found.length - places.length) {
  const cut = { r, by: '', parts: null, sets: [], twice: 0, talk: 0, silent: 0, on: false };
  vimp.cuts.set(r.i, cut);
  r.id = null;
  r.take = false;
  if (places.length) Object.assign(cut, { by: 'sound', parts: places, twice, on: true });
}
// A recording in which no memory was surely known by its sound (one in another language, for which the app has no prints) is tried against what
// it may be: the memories its name says, else all of a narrator, or all there are.
function voiceCutByPauses(cut) {
  const r = cut.r, levels = r.read.levels, talk = voiceTalk(levels), silent = voiceSilent(levels, talk);
  const sets = r.span ? [voice.list.filter((v) => v.who === r.who && v.no >= r.span[0] && v.no <= r.span[1])]
    : r.who ? [voice.list.filter((v) => v.who === r.who)] : [...Object.keys(VOICE_WHO).map((who) => voice.list.filter((v) => v.who === who)), voiceInOrder()];
  Object.assign(cut, { sets, talk: talk.length, silent: silent.slice(1, -1).filter(([a, b]) => b - a >= VOICE_HUSH).length });
  // (by what is wholly silent first: where a recording has that between its memories, it says more than how long the pauses are)
  for (const by of [silent, null]) {
    const fit = sets.map((set) => ({ set, ...voiceParts(levels, talk, set.length, by) })).filter((f) => f.parts);
    if (fit.length === 1) Object.assign(cut, { by: 'pauses', parts: fit[0].parts.map(([from, to], k) => ({ id: fit[0].set[k].id, from, to, sure: true, take: true })), twice: fit[0].twice, on: false, fell: fit[0].set.map((v) => v.id) });
    if (fit.length) return;              // (more than one way it could fall: which one is not for the app to say)
  }
}
const voiceInOrder = () => Object.keys(VOICE_WHO).flatMap((who) => voice.list.filter((v) => v.who === who));

// A film shows a memory's title while it is told: that says which one it is where its sound does not (in another language), and in
// which language the words are. Where a film holds many, its pictures are looked at wherever someone speaks and no memory was found
// (voiceTitled).
// left: the list is up already, and Windows has only now come to read English (voiceOcrRead): nothing but the language, where that is not known.
const VOICE_READERS = 4, VOICE_TASTE = 40, VOICE_BREATH_MOST = 1.6, VOICE_REST = 2;
async function voiceImportTitles(turn, left = false) {
  const films = vimp.rows.filter((r) => r.read && r.read.film && vimp.look.reads && !(left && r.lang));
  const jobs = films.map((r) => ({ r, c: vimp.cuts.get(r.i) })).map((j) => ({ ...j, rests: j.c && !left ? voiceRests(j.r, voiceSure(j.c)) : [] }));
  if (jobs.length) voiceImportStep('Looking for the memories’ titles in the pictures', jobs.length);
  await voiceEachOpen(turn, jobs, async (m, { r, c, rests }) => {
    const said = new Map();
    const title = async (t) => {
      const pic = await m.picture(t);
      if (!pic || turn !== vimp.turn) return;
      const g = voiceGrey(pic), got = await voiceSend('title', vimp.n, { w: g.width, h: g.height }, g.bytes);
      if (got.ok && got.id) said.set(t, got);
    };
    // (a moment whose picture is damaged says nothing: the others do)
    const all = async (times) => { const left = times.slice(); await Promise.all(Array.from({ length: VOICE_READERS }, async () => { while (left.length && turn === vimp.turn) await title(left.shift()).catch(() => null); })); };
    if (left) await voiceTongueIn(r, c ? voiceCutParts(c) : [r.part].filter((p) => p && p.to), said, all);
    else if (c) await voiceTitlesIn(m, r, c, rests, said, all); else await voiceTitleOf(turn, m, r, said, all);
  }, 1);
  if (!left) for (const c of vimp.cuts.values()) if (!voiceSure(c).length && !c.sets.length) voiceCutByPauses(c);
}
// A film of one memory: the title in it, and what is said while that is up (what comes before and after is the app's own page); with
// more than one title in it, it holds as many memories. Where its sound says which it is, a title tells the language of its words, and
// what else is told in the film.
async function voiceTitleOf(turn, m, r, said, all) {
  if (vimp.one ? r.part.id : r.how === 'sound' && r.sure) {
    for (const t of voiceMiddleFirst(await m.moments(r.part.from, r.part.to, 4))) if (!said.size) await all([t]);
    r.lang = voiceMost([...said.values()].map((x) => x.lang));
    const own = r.part, rests = vimp.one ? [] : voiceRests(r, [own]), more = rests.length ? (await voiceTitled(m, r, rests, said, all, [own])).filter((x) => x.id !== own.id) : [];
    if (more.length && turn === vimp.turn) voiceImportCut(r, [own, ...more].sort((x, y) => x.from - y.from), 0);
    return;
  }
  const parts = await voiceTitled(m, r, voiceRests(r, []), said, all), p = parts.find((x) => x.id === vimp.one) || parts[0];
  if (!p || turn !== vimp.turn) return;
  if (parts.length > 1 && !vimp.one) { voiceImportCut(r, voicePlaces(r.found, r.read.long)); voiceFilmHolds(vimp.cuts.get(r.i), [], parts); return; }
  r.part = p;
  if (vimp.one) r.other = p.id === vimp.one ? null : r.other || p.id;
  else Object.assign(r, { note: r.id && r.sure && r.id !== p.id ? `Its name says ${voiceNo(voice.byId.get(r.id))}, but this is the title in it.` : '', id: p.id, how: 'picture', sure: true, take: true });
}
// What language the words of a film are in, by the titles in a few of its parts.
async function voiceTongueIn(r, parts, said, all) {
  await all(parts.filter((p, k) => k % Math.ceil(parts.length / 5) === 0).map((p) => (p.from + p.to) / 2));
  r.lang = voiceMost([...said.values()].map((x) => x.lang));
}
// A film of many.
async function voiceTitlesIn(m, r, c, rests, said, all) {
  // (in the parts found by their sound)
  const known = voiceSure(c);
  await voiceTongueIn(r, known, said, all);
  const found = await voiceTitled(m, r, rests, said, all, known);
  if (found.length) voiceFilmHolds(c, known, found);
}
// All that a film tells: the memories known by their sound, those whose title was read, and what only perhaps sounds like one, where no
// title says otherwise (there, or of the same memory somewhere else).
function voiceFilmHolds(c, known, found) {
  const perhaps = (c.parts || []).filter((p) => !p.sure && !found.some((q) => q.id === p.id || Math.min(p.to, q.to) - Math.max(p.from, q.from) > 1));
  Object.assign(c, { by: known.length ? 'sound' : 'picture', on: true, parts: [...known, ...found.filter((p) => !known.some((q) => q.id === p.id)), ...perhaps].sort((p, q) => p.from - q.from) });
}
// The parts its titles tell of (voiceRuns, voiceByPlace) in what is left of a film between those known already, and the language of
// these where nothing has said it yet. Of each block one picture is looked at first, or two, where two memories have room in it (all of
// one longer than VOICE_BLOCK), then all the others where one of these shows no title. VOICE_TASTE of them, spread over it all, come
// before: without a title in any, the film shows none. (The recording of all 240, 84 minutes, told by its titles alone, 2026-12-23: 234
// by their titles, 6 by their place; 239 cut where they are by their sound, and one, which dies away slowly, 0.6 s short; 466 pictures,
// the whole film in 24 to 29 s. With a hiss over it all, in which nothing is silent: 234 found, 227 cut right; 1,367 pictures, 76 s.)
const VOICE_BLOCK = 50, VOICE_TWO = 18;                // seconds: the longest memory is 36 long in English, and the two shortest are 9 and 11
// The title of the memory before is up still as the next one begins: a tenth of a second later in 8 of 79 looked at, 0.6 s later in none.
const VOICE_LINGERS = 0.6;
async function voiceTitled(m, r, rests, said, all, known = []) {
  said.clear();
  const levels = r.read.levels, talk = voiceTalk(levels), silent = voiceSilent(levels, talk), blocks = voiceBlocks(talk, silent, rests);
  const at = await Promise.all(blocks.map(([a, b]) => m.moments(a + VOICE_LINGERS, b, Infinity))), times = at.flat();
  // What of each block is looked at first: a picture near its middle; where two memories have room in it, one near each end, as two between
  // which nothing is ever wholly silent are one block. (Its last moment is not one of the film's key frames, and takes longer to get.)
  const near = at.map((t, k) => {
    const [a, b] = blocks[k];
    return b - a > VOICE_BLOCK ? t : b - a <= VOICE_TWO || t.length < 3 ? [t[(t.length - 1) >> 1]] : [t[0], t.at(b - t.at(-2) < VOICE_TWO / 2 ? -2 : -1)];
  });
  const first = near.flat(), others = times.filter((t) => !first.includes(t));
  const looked = new Set(), look = (list) => { const left = list.filter((t) => !looked.has(t)); left.forEach((t) => looked.add(t)); return all(left); };
  const some = (list, most) => list.filter((t, k) => k % Math.ceil(list.length / most) === 0);       // (at most so many of it, spread over it)
  const told = () => [...said.keys()].sort((a, b) => a - b).map((t) => ({ t, id: said.get(t).id }));
  await look(some(first, VOICE_TASTE));
  if (!said.size && first.length < VOICE_TASTE) await look(some(others, VOICE_TASTE - first.length));
  if (said.size) {
    await look(first);
    await look(at.filter((list, k) => near[k].some((t) => !said.has(t))).flat());
    // Where one title follows another in a block, one of the pauses between the two is where the one memory ends: the picture after a
    // pause says whether the next has begun, so the middle one of those left is looked at, until there is one left.
    for (let more = [0]; more.length;) {
      const seen = told();
      more = seen.slice(1).flatMap((q, k) => {
        const p = seen[k];
        if (q.id === p.id || !blocks.some(([a, b]) => p.t >= a && q.t <= b)) return [];
        const left = voiceBetween(talk, p.t, q.t).slice(0, -1).map(([, y]) => y + VOICE_LINGERS + 0.1).filter((t) => !looked.has(t));
        return left.length ? [left[left.length >> 1]] : [];
      });
      await look(more);
    }
  }
  r.lang = r.lang || voiceMost([...said.values()].map((x) => x.lang));
  const parts = voiceRuns(told(), talk, blocks);
  return [...parts, ...voiceByPlace(blocks.filter((b, k) => !at[k].some((t) => said.has(t))), [...known, ...parts])]
    .map((p) => ({ ...p, to: Math.min(r.read.long, p.to) })).sort((p, q) => p.from - q.from);
}
// What is said in these stretches, in blocks, [from, to]: all that has no silence in it. Between two memories there is nothing at all,
// while a pause inside one keeps a trace of its sound (voiceSilent), so that a block is one memory. (A recording that is never silent, as
// one made with a microphone, is one block.)
const voiceBlocks = (talk, silent, rests) => rests.flatMap(([a, b]) => {
  const out = [];
  talk.forEach(([x, y], k) => {
    if (y <= a - 0.1 || x >= b + 0.1) return;
    if (out.length && silent[k][1] - silent[k][0] < VOICE_HUSH) out.at(-1)[1] = y; else out.push([x, y]);
  });
  return out.filter(([x, y]) => y - x >= VOICE_PART_LEAST);
});
// Blocks in which no title could be read, between two memories that would follow each other but for just as many: these are the ones
// between them, by their place alone, which is for the player to hear. (Windows reads no circled digits: six titles of Kohga's differ by
// one.)
function voiceByPlace(blocks, parts) {
  const order = voiceInOrder().map((v) => v.id), all = parts.slice().sort((p, q) => p.from - q.from);
  return all.slice(1).flatMap((q, k) => {
    const p = all[k], from = order.indexOf(p.id) + 1, left = blocks.filter(([a, b]) => a >= p.to - VOICE_SIDE[1] && b <= q.from + VOICE_SIDE[0]);
    if (!left.length || order.indexOf(q.id) - from !== left.length) return [];
    return left.map(([a, b], j) => ({ id: order[from + j], by: 'place', sure: false, take: true, from: Math.max(0, a - VOICE_SIDE[0]), to: b + VOICE_SIDE[1] })).filter((x) => !parts.some((o) => o.id === x.id));
  });
}
const voiceMost = (list) => list.slice().sort((a, b) => list.filter((x) => x === b).length - list.filter((x) => x === a).length)[0] || '';
// The middle one first, then the last and the first: a text that fits the screen is up in the middle of its memory, and the start and
// the end of a longer one at the two others.
function voiceMiddleFirst(times) {
  const n = times.length;
  return [...new Set([n >> 1, n - 1, 0, ...times.keys()])].filter((k) => k >= 0 && k < n).map((k) => times[k]);
}
// The stretches of a recording between the parts found in it, [from, to], where someone speaks for VOICE_REST seconds or more.
function voiceRests(r, parts) {
  const talk = voiceTalk(r.read.levels), out = [];
  let from = 0;
  for (const p of [...parts, { from: r.read.long, to: r.read.long }]) {
    const said = talk.filter(([a, b]) => a >= from - 0.1 && b <= p.from + 0.1);
    if (said.reduce((sum, [a, b]) => sum + b - a, 0) >= VOICE_REST) out.push([said[0][0], said.at(-1)[1]]);
    from = p.to;
  }
  return out;
}
// The pauses at which one memory may end and the next begin, where the title of the one was up last at p and that of the other first at q.
// (It changes within the pause, or a little after it: VOICE_LINGERS.)
const voiceBetween = (talk, p, q) => talk.slice(1).map(([x], k) => [talk[k][1], x]).filter(([x, y]) => y > p - VOICE_LINGERS && x < q);
// The parts of a film its titles tell of, in each of these blocks. seen: [{t, id}], the moments a title was seen at, in their order. Between
// two memories in one block it is cut at the longest pause; before the first and after the last title of each it goes on as far as someone
// speaks without a longer pause than there is inside a memory (VOICE_BREATH_MOST; the longest measured is 1.56 s: voicemedia.js
// voiceSilent). A memory that is told more than once is taken where it is told longest: it may have been stopped and begun anew.
function voiceRuns(seen, talk, blocks) {
  const out = [];
  for (const [a, b] of blocks) {
    const runs = [];
    for (const s of seen.filter(({ t }) => t >= a && t <= b)) { if (runs.length && runs.at(-1).id === s.id) runs.at(-1).to = s.t; else runs.push({ id: s.id, from: s.t, to: s.t }); }
    const said = talk.filter(([x, y]) => y > a - 0.1 && x < b + 0.1);
    const between = (p, q) => {
      const cut = voiceBetween(said, p.to, q.from).sort((u, v) => v[1] - v[0] - (u[1] - u[0]))[0];
      return cut ? (cut[0] + cut[1]) / 2 : (p.to + q.from) / 2;
    };
    runs.forEach((run, k) => {
      const from = k ? between(runs[k - 1], run) : -Infinity, to = k + 1 < runs.length ? between(run, runs[k + 1]) : Infinity;
      const mine = said.filter(([x, y]) => (x + y) / 2 > from && (x + y) / 2 < to);
      let i = mine.findIndex(([, y]) => y >= run.from), j = mine.findLastIndex(([x]) => x <= run.to);
      if (i < 0) i = mine.length - 1;
      if (j < i) j = i;
      if (i < 0) return;
      while (i > 0 && mine[i][0] - mine[i - 1][1] <= VOICE_BREATH_MOST) i--;
      while (j + 1 < mine.length && mine[j + 1][0] - mine[j][1] <= VOICE_BREATH_MOST) j++;
      const p = { id: run.id, by: 'picture', sure: true, take: true, from: Math.max(0, mine[i][0] - VOICE_SIDE[0]), to: mine[j][1] + VOICE_SIDE[1] }, same = out.findIndex((o) => o.id === p.id);
      if (p.to - p.from < VOICE_PART_LEAST) return;
      if (same < 0) out.push(p); else if (out[same].to - out[same].from < p.to - p.from) out[same] = p;
    });
  }
  return out;
}

// ---- their words: off a film's pictures, or from the texts that came with the sounds

// vimp.words: memory -> {text, exact: whether these are its own words (null: that cannot be told), and off a film r, at: the moment of
// the last picture that showed them, times: those there are, box: where in it they stood; typed: what the player is writing; mine: they are
// what the player wrote, looked at already}.
// left: the list is up already, and Windows has only now come to read English: those of the films that are not right yet.
const voiceUnread = (id) => { const w = vimp.words.get(id); return !w || (w.typed == null && !w.mine && (w.exact === false || !w.text)); };          // (nor the player's)
async function voiceImportWords(turn, rows, left = false) {
  const jobs = [], lots = [[]];
  for (const r of rows.filter((x) => x.read && !x.bad)) {
    // (what says that a memory is the right one: the file, or its part of a recording)
    const c = vimp.cuts.get(r.i), parts = c ? (c.parts || []).map((p) => ({ id: p.id, p, own: p })) : r.id ? [{ id: r.id, p: r.part, own: r }] : [];
    if (voiceReads(r) && !(c && c.by === 'pauses')) for (const x of parts) if (!left || voiceUnread(x.id)) jobs.push({ r, ...x });
    if (left) continue;
    // (those with a text, and those whose words are in the app already: the server knows whether these still hold)
    const told = parts.filter(({ id }) => r.text || voice.byId.get(id).words);
    if (!told.length) continue;
    // (the lines of a recording's text are shared out among all its parts: they are looked at together)
    if (lots.at(-1).length >= (c ? 1 : VOICE_LOT)) lots.push([]);
    lots.at(-1).push(...told.map(({ id, p }) => ({ i: r.i, id, ...(p ? { from: p.from, to: p.to } : {}) })));
  }
  if (jobs.length) {
    voiceImportStepIf(turn, 'Reading the words off the pictures', jobs.length);
    await voiceEachOpen(turn, jobs, (m, j) => voiceImportWordsOf(turn, m, j), VOICE_READERS);
  }
  // (in small lots, to show how far it is; the words that came by themselves are looked at with each)
  if (lots.flat().length || (vimp.look.words.length && !left)) {
    voiceImportStepIf(turn, 'Checking the words');
    const all = new Set(lots.flat().map((x) => x.id));
    await voiceEach(turn, lots, async (lot) => {
      const got = await voicePost('check', { n: vimp.n, rows: lot });
      if (!got.ok) throw new Error(got.error);
      // (what came by itself for a memory of another lot is looked at together with what that one has)
      for (const [id, w] of Object.entries(got.words)) if (!all.has(id) || lot.some((x) => x.id === id)) vimp.words.set(id, { ...vimp.words.get(id), ...w });
    }, 1);
  }
}
const VOICE_LOT = 40;                  // texts in a lot: a second's work
// (while the list is up, words are read anew for one file: the list stays)
const voiceImportStepIf = (turn, what, of) => { if (vimp.step !== 'review') voiceImportStep(what, of); };
async function voiceImportWordsOf(turn, m, { r, id, p, own }) {
  const lang = r.lang || 'en', times = await m.moments(p.from, p.to), order = voiceMiddleFirst(times);
  const w = { text: '', exact: lang === 'en' ? false : null, r, times, at: order[0], box: null };
  if (turn !== vimp.turn) return;
  vimp.words.set(id, w);
  let still = 0;
  for (let k = 0; k < order.length && turn === vimp.turn; k++) {
    try {
      const pic = await m.picture(order[k]);
      if (!pic) continue;
      const g = voiceGrey(pic), got = await voiceSend('picture', vimp.n, { id, w: g.width, h: g.height, lang, ...(k + 1 === order.length ? { last: 1 } : {}) }, g.bytes);
      if (!got.ok) throw new Error(got.error);
      Object.assign(w, { text: got.text, exact: got.coded ? got.exact : null, doubts: got.doubts, ...(got.box ? { box: got.box, at: order[k] } : {}) });
      // (nothing says when a text in another language is whole: it is when the last pictures showed nothing more of it)
      still = got.more ? 0 : still + 1;
      if (got.exact || (!got.coded && k >= 2 && still >= 2)) break;
    } catch (e) { w.wrong = String(e.message || e); }
  }
  if (w.exact && !own.sure) Object.assign(own, { sure: true, take: true, note: '' });           // (its sound was not quite like it, but these are its words)
}

// What is wrong with each sound, and where (the server's voicecheck.py): its start or its end is missing, a piece of it, it stops or goes
// silent, or something else is heard in it. The app knows how loud each memory's English recording is from its first word to its last,
// so this can be told of one known by its sound, and of one known by its title in a recording most of whose memories are known by their
// sound (the title's language says nothing: the game has one for its texts and one for its voices; and one that is known by its sound in a
// recording in another language is a mistake). One of which something is missing and that
// would take the place of a sound that is there is not ticked.
const VOICE_LISTEN = 20;               // sounds asked about at once: half a second's work
const voiceOff = (x) => !!(x.wrong && x.wrong.length), voiceLacks = (x) => voiceOff(x) && x.wrong.some(([kind]) => ['start', 'end', 'skip', 'other'].includes(kind));
// Where its beginning or its end is missing, what is heard there instead is someone else's: the part begins and ends with what there is of it.
// place: where that is in the part, [from, to]. Nor does anything else go with it that is heard right beside it (voiceAlone).
function voiceNarrow(p, own, place, levels) {
  const has = (kind) => own.wrong.some((w) => w[0] === kind), a = p.from + place[0], b = p.from + place[1], was = p.from;
  Object.assign(p, voiceAlone(levels, a, b, has('start') ? Math.max(was, a - VOICE_SIDE[0]) : was, has('end') ? Math.min(p.to, b + VOICE_SIDE[1]) : p.to));
  own.wrong = own.wrong.map(([kind, at, long]) => [kind, Math.max(0, at - (p.from - was)), long]);
}
// A little silence goes with a memory (VOICE_SIDE), but no other sound in it: a phone's own click as the telling begins, 0.1 s before the first
// word, in one of nine in a real recording; an effect between two narrators, half a second long and right up to the word, in another
// (2026-12-28; the game's own voices begin and end in utter silence). The stretch from..to round the memory, a to b, is cut where it is
// quietest beside it. What has no quiet moment next to the memory may be its own first or last word, which a stutter has moved (0.13 s at
// most there), unless it goes on for much longer than that; and where the memory's own first moment is not heard, its place is not that exact.
// quiet, heard: shares of its loudest moment (25 and 36 dB under it), over: times the quiet moment; near, far, own: levels, 0.12, 0.3 and 0.1 s.
const VOICE_BESIDE = { quiet: 0.056, noisy: 0.2, heard: 0.016, over: 3, near: 6, far: 15, own: 5 };
// How loud a quiet moment is at most beside the memory in these levels, first to last. A recording's own steady noise is no other sound: it is in the
// memory's pauses too, whose quietest twentieth is under 0.3 % of its loudest moment in two clean recordings. (noisy: at most so much of that, 14 dB
// under it, for one told without a pause.)
function voiceQuiet(levels, first, last) {
  const own = levels.slice(first, last).sort((x, y) => x - y), top = own.at(-1) || 0, { quiet, noisy, over } = VOICE_BESIDE;
  return Math.max(top * quiet, Math.min(top * noisy, (own[Math.floor(own.length / 20)] || 0) * over));
}
function voiceAlone(levels, a, b, from, to) {
  const at = (secs) => Math.round(secs / VOICE_STEP), first = at(a), last = at(b), level = (k) => levels[k] || 0, { near, far, own, over } = VOICE_BESIDE;
  const quiet = voiceQuiet(levels, first, last), heard = levels.slice(first, last).reduce((x, y) => Math.max(x, y), 0) * VOICE_BESIDE.heard;
  const edge = (k, by, end) => {             // (k: the first level beside the memory, going by -1 or 1 to the part's end)
    const out = Array.from({ length: far }, (_, n) => level(k + by * n)), inside = Array.from({ length: own }, (_, n) => level(k - by * (n + 1)));
    if (Math.max(...inside) <= quiet) return null;
    const n = out.slice(0, near).reduce((least, x, j) => (x < out[least] ? j : least), 0);
    if (out[n] > quiet) return out.every((x) => x > quiet) ? k : null;
    for (let i = k + by * n; by * (end - i) >= 0; i += by) if (level(i) >= Math.max(heard, over * out[n])) return k + by * n;
    return null;
  };
  const x = edge(first - 1, -1, at(from)), y = edge(last, 1, at(to) - 1);
  return { from: x === null ? from : Math.max(from, (x + 1) * VOICE_STEP), to: y === null ? to : Math.min(to, y * VOICE_STEP) };
}
async function voiceImportListen(turn, rows = vimp.rows) {
  const all = [], lots = [];
  for (const r of rows.filter((x) => x.read && !x.bad)) {
    const c = vimp.cuts.get(r.i), sure = voiceSure(c), heard = sure.filter((p) => !p.by).length, english = heard > 0 && heard >= sure.filter((p) => p.by === 'picture').length;
    for (const own of (c ? c.by !== 'pauses' && c.parts || [] : [r]).filter((x) => x.id && x.sure)) {
      const p = c ? own : r.part || { from: 0, to: r.read.long };
      if (english || r.found.some((f) => f.id === own.id && f.to > p.from && f.from < p.to)) all.push({ own, p, r, part: !!c || !!r.part, row: { i: r.i, id: own.id, from: p.from, to: p.to } });
    }
  }
  if (!all.length) return;
  for (let k = 0; k < all.length; k += VOICE_LISTEN) lots.push(all.slice(k, k + VOICE_LISTEN));
  voiceImportStepIf(turn, 'Listening for what is missing or wrong in them');
  await voiceEach(turn, lots, async (lot) => {
    const got = await voicePost('listen', { n: vimp.n, rows: lot.map((x) => x.row) });
    if (!got.ok) throw new Error(got.error);
    lot.forEach(({ own, p, r, part }, k) => {
      own.wrong = got.wrong[k];
      if (got.places[k] && part && !own.hand) voiceNarrow(p, own, got.places[k], r.read.levels);
      if (voiceLacks(own) && !own.hand && voice.byId.get(own.id).sound) own.take = false;
    });
  }, 1);
}

// ---- what is kept

// What is to be kept, {memory: {r: the file, p: the part of it, null for all of it}}: the files ticked, and the parts of the recordings
// that are to be cut. One sound for each memory: the file the player said it is; a whole one before one of which something is missing, and one
// that is very like it (VOICE_LIKE) before another; else a file of its own before its part of a recording, and that of the first recording
// before another's.
const VOICE_LIKE = 0.9;
function voiceImportTaken() {
  const out = new Map();
  const has = (id, r, p, own) => { const rank = own.hand ? -1 : (voiceLacks(own) ? 2 : 0) + (own.like >= VOICE_LIKE ? 0 : 1); if (!out.has(id) || rank < out.get(id).rank) out.set(id, { r, p, rank }); };
  for (const r of vimp.rows) if (r.take && r.id && !r.bad) has(r.id, r, r.part, r);
  for (const c of vimp.cuts.values()) for (const p of voiceCutParts(c)) if (voiceCutTakes(c, p)) has(p.id, c.r, p, p);
  return out;
}
const voiceImportTake = () => [...voiceImportTaken()].map(([id, { r, p }]) => {
  const levels = p ? r.read.levels.slice(Math.round(p.from / VOICE_STEP), Math.round(p.to / VOICE_STEP)) : r.read.levels, { wrong } = p && p.wrong ? p : r;
  return { i: r.i, id, long: p ? p.to - p.from : r.read.long, shape: voiceShapeOf(levels), talk: voiceTalk(levels).slice(0, 2000),
           ...(p ? { from: p.from, to: p.to, lead: p.lead || 0 } : {}), ...(wrong ? { wrong } : {}) };
});
// So many seconds of a recording before and after a memory are cut out with it, where it has them: its start and its end can then be moved
// at any time (voicefix.js), without the recording.
const VOICE_SPARE = 4;
async function voiceImportKeep() {
  const turn = ++vimp.turn, back = vimp.step === 'review' ? 'review' : 'choose', all = [...voiceImportTaken()].map(([id, { r, p }]) => ({ id, r, p }));
  const cut = all.filter((x) => x.p);
  // (all of a file is no part of it to voiceScenes: said before its sound is cut, which moves the part's ends)
  // (nor is a picture looked for in a film where the app has its own of every memory: voiceSceneUrl)
  const films = !voice.photos.set && all.some((x) => voiceReads(x.r)) ? all.filter((x) => voiceReads(x.r)).map((x) => (x.p && x.p.from === 0 && x.p.to === x.r.read.long ? { ...x, p: null } : x)) : [];
  vimpAudio.pause();
  voiceImportStep(cut.length ? 'Cutting them out' : 'Copying them into the app', cut.length);
  let res;
  try {
    // (words the player has put right, and not had checked)
    for (const id of voiceImportTaken().keys()) { const w = vimp.words.get(id); if (w && w.typed != null && w.typed !== w.text) await voiceLookTell(id, turn); }
    await voiceEachOpen(turn, cut, async (m, { id, p }) => {
      const got = await m.cut(Math.max(0, p.from - VOICE_SPARE), Math.min(m.long, p.to + VOICE_SPARE)), said = await voiceSend('part', vimp.n, { id, end: m.ending }, got.bytes);
      Object.assign(p, { from: Math.max(p.from, got.from), to: Math.min(p.to, got.to) });          // (the recording's sound may begin later than that, or end before)
      p.lead = p.from - got.from;
      if (!said.ok) throw new Error(said.error);
    }, 3);
    // (a memory whose picture cannot be had is added all the same)
    if (films.length) await voiceScenes(turn, films).catch((e) => { if (turn !== vimp.turn) throw e; });
    voiceImportStep('Copying them into the app');
    res = await voicePost('keep', { n: vimp.n, take: voiceImportTake() });
  } catch (e) { res = { ok: false, error: e instanceof TypeError ? 'the app could not reach its server' : String(e.message || e) }; }
  if (turn !== vimp.turn) return;
  if (!res.ok) { Object.assign(vimp, { step: back, note: `Not added: ${res.error}` }); voiceImportDraw(); return; }
  await loadVoice();
  if (turn !== vimp.turn) return;
  const words = !res.words ? '' : res.exact === res.words ? `words for ${res.words}, right to the letter` : res.exact ? `words for ${res.words} (${res.exact} of them right to the letter)` : `words for ${res.words}`;
  const pictures = !res.scenes ? '' : res.scenes === 1 ? 'one picture' : `${res.scenes} pictures`;
  const said = [res.kept ? `${res.kept} sound${res.kept > 1 ? 's' : ''} added` : '', words, pictures].filter(Boolean).join(', '), look = voiceToMend().length;
  voiceImportClose(said ? `${voiceSentence(said)}.${look ? ` ${look === 1 ? 'One has' : `${look} have`} something to put right: “${voiceMendWord(look)}”, below, shows ${look === 1 ? 'it' : 'them'}.` : ''}` : 'Nothing was added.');
}

// ---- the page

const voiceLabel = (v) => `${voiceNo(v)} · ${v.title}`;
// How a memory is written on this page: its title only where the player may know it (voiceOpen), or asked to see them all.
const voiceTold = (v) => (vimp.titles || voiceOpen(v) ? voiceLabel(v) : voiceNo(v));
function voiceImportRender(body) {
  const one = vimp.one && voice.byId.get(vimp.one);
  const head = `<div class="vihead"><button class="btn" data-vi="back">‹ Voice memories</button><b>${one ? `A sound for ${escapeHtml(voiceNo(one))}, “${escapeHtml(one.title)}”` : 'Your recording or sound files'}</b></div>`;
  const note = vimp.note ? `<p class="vinote">${escapeHtml(vimp.note)}</p>` : '';
  if (vimp.step === 'reading' || vimp.step === 'dialog') {
    body.innerHTML = `<div class="vm">${head}${vimp.step === 'dialog' ? '<p class="note">Choose it in the window Windows has opened (it may be behind this one).</p>'
      : `<p class="note">${escapeHtml(vimp.what)}… <span class="vicount">${voiceImportCount()}</span></p><div class="vibar"><i style="width:${Math.round(vimp.at * 100)}%"></i></div>`}</div>`;
    return;
  }
  body.innerHTML = `<div class="vm">${head}${note}${vimp.step === 'review' ? voiceReviewHtml() : voiceChooseHtml(one)}</div>`;
  if (vimp.step === 'review') voiceLooksDraw();
}

function voiceChooseHtml(one) {
  const have = Object.entries(VOICE_WHO).map(([who, w]) => {
    const all = voice.list.filter((v) => v.who === who);
    return `<div><img src="${voicePic(who, 'Icon')}" alt=""><b>${w.name}</b><span>${all.filter((v) => v.sound).length} of ${all.length}</span></div>`;
  }).join('');
  const any = voice.list.some((v) => v.sound);
  return `${voiceOcrHtml(false)}<div class="vidrop"><b>${one ? 'Drop its file here' : 'Drop it here'}</b><span>${one ? 'a sound, or a video of it' : 'one video, sound files, a folder or a zip'}</span>
      <div><button class="btn gold" data-vi="files">Choose ${one ? 'the file' : 'files'}…</button>${one ? '' : '<button class="btn" data-vi="folder">Choose a folder…</button>'}</div></div>
    ${one ? '' : `<p class="note"><b>One video is enough:</b> your own recording of the official app's screen while it tells your memories, one of them or all. Each is
      known by its sound and cut out by itself, and its words are read off the picture and checked, letter by letter.</p>
    <p class="note">Sounds work too: one long recording, or a file for each memory, whatever they are called. Those in another language than English go by their
      names: the narrator and number (“Zelda 67.mp3”) or the title. A text beside a sound, with the same name, gives its words (.srt, .vtt, .lrc or .txt), and so does one .txt with many of them, each under its title.</p>`}
    <p class="note">MP4, MOV, MKV, WebM, MP3, M4A, AAC, OGG, Opus, WAV and FLAC. Nothing leaves this computer; the sounds are copied into the app's own folder, so an update keeps them.</p>
    ${one ? '' : `<div class="vihave">${have}</div>`}
    ${any && !one ? `<div class="vmreset">${vimp.sure ? 'Take every sound and text out of the app? Your own files stay where they are. <a data-vi="removeyes">Yes, take them out</a> · <a data-vi="removeno">No</a>'
      : '<a data-vi="remove">Take all sounds out of the app</a>'}</div>` : ''}`;
}

function voiceReviewHtml() {
  const L = vimp.look, rows = vimp.rows.filter((r) => !vimp.cuts.has(r.i)), taken = voiceImportTaken(), n = taken.size;
  const check = rows.filter((r) => !(r.id && r.sure) || r.bad || voiceOff(r)), good = rows.filter((r) => !check.includes(r)), missing = voice.list.filter((v) => !v.sound && !taken.has(v.id));
  const secret = vimp.rows.length && !state.showUndiscovered ? `<label class="sw vititles"><input type="checkbox" data-vititles ${vimp.titles ? 'checked' : ''}><u></u><span>Show the titles of those not found yet</span></label>` : '';
  if (!vimp.rows.length && !L.words.length) {
    return `<p>No sounds and no video were found there.</p><button class="btn" data-vi="again">Choose others</button>`;
  }
  const apart = L.words.filter((id) => !taken.has(id)).length;
  return `${voiceSumHtml(taken)}${voiceLooksHtml()}${voiceOrderHtml()}${[...vimp.cuts.values()].map(voiceCutHtml).join('')}
    <datalist id="vmall">${voiceInOrder().map((v) => `<option value="${escapeHtml(voiceTold(v))}">`).join('')}</datalist>${secret}
    ${check.length ? `<h3>To check <small>${check.length}</small></h3><div class="virows">${check.map(voiceFileRow).join('')}</div>` : ''}
    ${good.length ? `<h3>Matched <small>${good.length}</small></h3><div class="virows">${good.map(voiceFileRow).join('')}</div>` : ''}
    ${apart ? `<p class="note">Words for ${apart} other memor${apart > 1 ? 'ies' : 'y'} were found in your texts.</p>` : ''}${L.other ? `<p class="note">${L.other} other file${L.other > 1 ? 's' : ''} left out (no sounds).</p>` : ''}
    ${missing.length ? `<details><summary>${missing.length} memor${missing.length > 1 ? 'ies' : 'y'} still without a sound</summary>${vimp.cuts.size ? `<p class="note">Is one of them in ${vimp.cuts.size > 1 ? 'a' : 'the'} recording all the same? Press it, and show where it begins and ends.</p>` : ''}
      <p class="note">${missing.map((v) => (vimp.cuts.size ? `<a data-vi="cut" data-id="${v.id}">${escapeHtml(voiceTold(v))}</a>` : escapeHtml(voiceTold(v)))).join('<br>')}</p></details>` : ''}
    <div class="vifoot"><button class="btn gold" data-vi="keep" ${n || L.words.length ? '' : 'disabled'}>${n ? `Add ${n} sound${n > 1 ? 's' : ''}` : L.words.length ? 'Add the words' : 'Add'}</button>
      <button class="btn" data-vi="again">Choose others</button></div>`;
}
// What was found, in a line or two.
function voiceSumHtml(taken) {
  const n = taken.size, all = voice.list.length, looks = voiceImportLooks(), of = [...taken.keys()].map((id) => vimp.words.get(id));
  const off = [...taken.values()].filter(({ r, p }) => voiceOff(p && p.wrong ? p : r)).length, again = [...taken.keys()].filter((id) => voice.byId.get(id).sound).length, exact = of.filter((w) => w && w.exact).length, told = of.filter((w) => w && w.text && w.exact == null).length, none = of.filter((w) => !w || (!w.text && w.exact == null)).length;
  const said = [exact ? `The words of ${exact === n ? (n > 1 ? 'all of them' : 'it') : exact} are right to the letter.` : '',
                told ? `The words of ${told === n ? (n > 1 ? 'all of them' : 'it') : told} are as they were read: in that language there is nothing to check them by.` : '',
                looks.length ? `${looks.length === n && n > 1 ? 'All' : looks.length} ${looks.length > 1 ? 'are' : 'is'} to be looked at, just below.` : '',
                off ? `In the sound of ${off === n ? (n > 1 ? 'all of them' : 'it') : off} something is wrong: below is what, and where.` : '',
                none ? `${none === n ? 'No words came with ' + (n > 1 ? 'them' : 'it') : `${none} came without words`}.` : '',
                again ? `${again === n ? (n > 1 ? 'They take' : 'It takes') : `${again} take${again > 1 ? '' : 's'}`} the place of the sound${again > 1 ? 's' : ''} you have.` : ''];
  // (a film whose pictures could not be read)
  const blind = vimp.rows.filter((r) => r.read && r.read.shows && !r.read.film), kinds = [...new Set(blind.map((r) => r.read.shows))].join(', ');
  const why = !blind.length ? '' : `The pictures of ${blind.length > 1 ? `${blind.length} videos` : `“${escapeHtml(voiceBase(blind[0]))}”`} are of a kind that cannot be read here (${escapeHtml(kinds)}), so no words could be read off them.`;
  return `${n ? `<div class="visum"><b>${n === all ? `All ${all} memories found` : `${n} memor${n > 1 ? 'ies' : 'y'} found`}</b><p>${said.filter(Boolean).join(' ')}</p></div>` : ''}${why ? `<p class="note">${why}</p>` : ''}${voiceOcrHtml(true)}`;
}

// ---- a Windows that reads no English (app/voiceocr.py): what is missing then, and one button that has Windows add it

// What the server says: tag: what reads English here (null: nothing), own: whether that is the English text recognition, can: whether this Windows has
// any, adding, error (Windows' words, or 'refused', 'restart', 'reopen': voiceocr.py ENDS); and added: Windows has just added it.
const vocr = { tag: 'en-US', own: true, can: true, adding: false, error: '', added: false };
const VOCR_EACH = 1500;                // ms between two looks at how far Windows is
let vocrTimer = 0;
// Whether a film's words can be read: its text's own letters are Latin ones, but where its titles said that it is in another language.
const VOICE_OTHER = /^(ja|ko|zh|ru)/;
const voiceReads = (r) => !!(r.read && r.read.film && vimp.look.reads && (vimp.look.latin || VOICE_OTHER.test(r.lang || '')));
async function voiceOcrAsk(doing = null) {
  const was = { ...vocr }, got = await (doing ? postJSON('/api/voice/reader', { do: doing }) : getJSON('/api/voice/reader')).catch(() => null);
  if (got && got.ok !== false) for (const k of ['tag', 'own', 'can', 'adding', 'error']) vocr[k] = got[k];
  else if (doing) vimp.note = `That did not work: ${(got && got.error) || 'the app could not reach its server'}`;
  clearTimeout(vocrTimer);
  if (vocr.adding) vocrTimer = setTimeout(() => voiceOcrAsk(), VOCR_EACH);
  if (!was.own && vocr.own) vocr.added = true;
  if (vimp.look && vocr.tag) Object.assign(vimp.look, { reads: true, latin: true });
  if ((doing || Object.keys(was).some((k) => was[k] !== vocr[k])) && vimp.step !== 'reading') voiceImportAgain();
}
// (added by hand in Windows' settings, it is there when the player comes back)
addEventListener('focus', () => { if (vimp.open && !vocr.own && !vocr.adding) voiceOcrAsk(); });
// review: on the import's list; else on its first page, where another language's text recognition is good enough.
function voiceOcrHtml(review) {
  const films = review ? vimp.rows.filter((r) => r.read && r.read.film && !VOICE_OTHER.test(r.lang || '')) : [], looks = films.length ? voiceImportLooks().length : 0;
  const own = voice.photos.set;                 // (the app's own pictures are here: none are looked for in a film)
  const box = (say, ...more) => `<div class="viask viocr"><p>${say}</p>${more.join('')}</div>`, btn = (what, word, gold = '') => `<button class="btn${gold}" data-vi="${what}">${word}</button>`;
  if (vocr.added) {
    const some = films.some((r) => (vimp.cuts.has(r.i) ? voiceCutParts(vimp.cuts.get(r.i)) : [r]).some((x) => x.id && voiceUnread(x.id)));
    return box('<b>Windows reads English now.</b>', some ? `<p>${btn('ocrread', 'Read the words', ' gold')}</p>` : '');
  }
  if (vocr.own || (review ? !films.length || (vocr.tag && !looks) : vocr.tag)) return '';
  if (vocr.adding) return box('<b>Windows is adding it.</b> It asks for your permission first (its question may be behind this window), then a window of its own shows how far it is. That can take a few minutes.');
  const hand = 'in Windows’ language settings, press “Add a language”, choose English (United States) and install it. Windows stays in your own language if you leave “Set as my Windows display language” off.',
    open = btn('ocrsettings', 'Open the language settings', vocr.error === 'refused' ? '' : ' gold');
  if (['restart', 'reopen'].includes(vocr.error)) {
    return box((vocr.error === 'restart' ? '<b>Windows has added it, but wants to be restarted first.</b> Restart your PC and open TotK Notes again.'
      : '<b>Windows has added it, but TotK Notes does not see it yet.</b> Close TotK Notes and open it again.') +
      (review ? ` Add the sounds below before you do: this list goes when TotK Notes closes. Then add your recording once more, and its words${own ? '' : ' and pictures'} come too.` : ''),
    `<p>If that does not help, you can add it yourself: ${hand}</p>`, `<p>${open}</p>`);
  }
  const say = vocr.tag ? `<b>These words were read with Windows’ text recognition for ${voiceTongue(vocr.tag)}</b>, as it has none for English. With that one, fewer are left to look at.`
    : `<b>Windows cannot read English text on this PC yet.</b> ${review ? `The sounds came in all the same, but no words (the subtitles)${own ? '' : ' and no pictures'}.` : `The sounds of a video come in all the same, but without their words (the subtitles)${own ? '' : ' and pictures'}.`}`;
  if (!vocr.can) return box(say.replace(' yet.', '.'));
  if (vocr.error === 'refused') return box(say, `<p>Nothing was added, as Windows was not given the permission. You can try again, or add it yourself: ${hand}</p>`, `<p>${btn('ocradd', 'Try again', ' gold')} ${open}</p>`);
  if (vocr.error) return box(`<b>Windows could not add it</b> (${escapeHtml(vocr.error)}).`, `<p>You can add it yourself: ${hand}</p>`, `<p>${open} ${btn('ocradd', 'Try again')}</p>`);
  return box(say, `<p>${btn('ocradd', 'Add it to Windows', ' gold')}</p>`, '<p><small>Windows asks for your permission and downloads it from Microsoft. The language you use Windows in stays as it is.</small></p>');
}
const voiceTongue = (tag) => { try { return new Intl.DisplayNames(['en'], { type: 'language' }).of(tag.slice(0, 2)); } catch { return tag; } };
// The words of the films on the list, read now that they can be, and nothing else of it: what the player has put right there stays.
async function voiceOcrRead() {
  const turn = vimp.turn;
  vocr.added = false;
  voiceImportStep('Reading the words off the pictures');
  let note = '';
  try {
    await voiceImportTitles(turn, true);
    await voiceImportWords(turn, vimp.rows, true);
  } catch (e) { note = String(e.message || e); }
  if (turn !== vimp.turn) return;
  Object.assign(vimp, { step: 'review', note });
  voiceImportDraw();
}

// ---- memories whose words are not right yet: each with the picture they were read off, cut to where they stand

const VOICE_LOOKS = 6;                 // so many are shown at first
// Those whose words are not right; with `fixed` also those put right since, which stay where they stood.
function voiceImportLooks(fixed = false) {
  const taken = voiceImportTaken(), of = (v) => vimp.words.get(v.id);
  return voiceInOrder().filter((v) => taken.has(v.id) && of(v) && (of(v).exact === false || (fixed && of(v).fixed))).map((v) => v.id);
}
function voiceLooksHtml() {
  const ids = voiceImportLooks(true), left = voiceImportLooks().length, shown = vimp.all ? ids : ids.slice(0, VOICE_LOOKS);
  if (!ids.length) return '';
  return `<h3>Words to look at <small>${left || 'none left'}</small></h3>${shown.map(voiceLookHtml).join('')}
    ${ids.length > shown.length ? `<p class="note"><a data-vi="all">Show the other ${ids.length - shown.length}</a></p>` : ''}`;
}
function voiceLookHtml(id) {
  const v = voice.byId.get(id), w = vimp.words.get(id), pic = !!(w.r && w.times);
  const say = w.fixed ? 'Right to the letter now.' : w.no ? 'Not yet: something in it is still not as the memory has it.'
    : !w.text ? 'Its words could not be read. Write them here, or leave it without.'
      : `Something in these words is not as the memory has it${pic ? ': a letter, a sign, or a part the picture does not show' : ''}. Put it right${pic ? ' by the picture, or by ear,' : ' by ear'} and check it again, or leave it as it is.`;
  const hints = w.fixed ? '' : voiceHintsHtml(w.text, w.doubts || []);
  return `<div class="vilook${w.fixed ? ' ok' : ''}" data-vilook="${id}"><div class="vilookhead"><button class="vpb" data-vi="hear" title="Hear it"><i></i></button><b>${escapeHtml(voiceTold(v))}</b>
      ${pic && w.times.length > 1 ? '<span class="vistep"><button data-vi="step" data-by="-1" title="The picture before">‹</button><button data-vi="step" data-by="1" title="The next picture">›</button></span>' : ''}</div>
    <div class="vilookin">${pic ? '<div class="vipic"></div>' : ''}<div class="viwords"><textarea data-viwords spellcheck="false" ${w.fixed ? 'readonly' : ''}>${escapeHtml(w.typed == null ? w.text : w.typed)}</textarea>${hints}
      <div><small>${say}</small>${w.fixed ? '' : '<button class="btn" data-vi="check">Check the words</button>'}</div></div></div></div>`;
}
// The pictures of those shown, one after another; each is kept until another moment is asked for.
async function voiceLooksDraw() {
  for (const el of document.querySelectorAll('[data-vilook]')) {
    const w = vimp.words.get(el.dataset.vilook), at = el.querySelector('.vipic');
    if (!w || !at) continue;
    if (w.shown !== w.at) {
      try { const m = await voiceImportMedia(w.r), pic = await m.picture(w.at); if (pic) { w.pic = voiceCrop(pic, w.box); w.shown = w.at; } } catch (e) { /* (its words stand there all the same) */ }
    }
    if (w.pic && at.isConnected && w.pic.parentNode !== at) at.replaceChildren(w.pic);
  }
}
// A canvas of a part of another, [left, top, right, bottom] of it, or all.
function voiceCrop(pic, box) {
  const [x0, y0, x1, y1] = box ? [Math.max(0, box[0]), Math.max(0, box[1]), Math.min(pic.width, box[2]), Math.min(pic.height, box[3])] : [0, 0, pic.width, pic.height], c = document.createElement('canvas');
  Object.assign(c, { width: x1 - x0, height: y1 - y0 });
  c.getContext('2d').drawImage(pic, x0, y0, x1 - x0, y1 - y0, 0, 0, x1 - x0, y1 - y0);
  return c;
}
// The recording a picture or a memory's sound is wanted of, open: the last one asked for stays so.
function voiceImportMedia(r) {
  if (!vimp.media || vimp.media.i !== r.i) { voiceImportShut(); vimp.media = { i: r.i, open: voiceMediaOpen(voiceFrom(r)) }; }
  return vimp.media.open;
}
function voiceImportShut() {
  if (vimp.media) vimp.media.open.then((m) => m.close(), () => null);
  vimp.media = null;
}
// What the player has written of a memory's words, told to the server: whether they are right now.
async function voiceLookTell(id, turn) {
  const w = vimp.words.get(id), got = await voicePost('correct', { n: vimp.n, id, text: w.typed == null ? w.text : w.typed });
  if (!got.ok) throw new Error(got.error);
  if (turn === vimp.turn) Object.assign(w, { mine: w.mine || (w.typed != null && w.typed !== w.text), text: got.text, typed: null, exact: got.exact, fixed: got.exact, no: !got.exact, doubts: got.doubts });
}
async function voiceLookCheck(id) {
  const turn = vimp.turn;
  await voiceLookTell(id, turn).catch(() => null);
  if (turn === vimp.turn) voiceImportAgain();
}

// ---- the files, and the recordings taken apart

function voiceFileRow(r) {
  const v = r.id && voice.byId.get(r.id), dir = r.name.slice(0, r.name.lastIndexOf('/') + 1), w = v && vimp.words.get(v.id);
  // (a file that has the title in its name gives nothing away)
  const label = !v ? '' : r.how === 'title' || r.how === 'both' ? voiceLabel(v) : voiceTold(v);
  const why = r.bad || r.note || (v && !r.sure ? (r.how === 'sound' ? 'It sounds a little like this one. Is it?' : 'Is this the one?') : !v ? 'Which one is it?' : '');
  const old = v && v.sound && !r.bad ? `takes the place of the one you have${v.words && !(w && w.text) ? ', and its words go with that one' : ''}` : '';
  const by = !v || !r.sure ? '' : r.how === 'sound' ? 'known by its sound' : r.how === 'picture' ? 'known by the title in it' : '';
  const words = !w || !w.text ? '' : w.exact ? 'its words right to the letter' : w.exact === false ? 'its words to look at' : 'with its words';
  const more = [r.read && r.read.long ? voiceClockText(r.read.long) : '', by, words, old].filter(Boolean).join(' · '), off = v && r.sure && voiceOff(r);
  return `<div class="virow${r.bad ? ' bad' : ''}" data-vifile="${r.i}">
    <label title="Add it"><input type="checkbox" data-vitake ${r.take ? 'checked' : ''} ${r.bad || !r.id ? 'disabled' : ''}></label>
    <button class="vpb" data-vi="try" title="Hear it" ${r.bad ? 'disabled' : ''}><i></i></button>
    <span class="viname" title="${escapeHtml(r.name)}">${escapeHtml(voiceBase(r))}<small>${escapeHtml([dir, more].filter(Boolean).join(' · '))}</small></span>
    <span class="viwho"><input type="text" list="vmall" data-viid placeholder="Number or title" value="${escapeHtml(label)}" ${r.bad ? 'disabled' : ''}>${why || off ? `<small>${[escapeHtml(why), r.show ? '<a data-vi="fix">Show where it begins and ends</a>' : '', off ? `<span class="vwarn">${escapeHtml(voiceWrongSay(r.wrong))}.</span> <a data-vi="wrong">Hear it there</a> · <a data-vi="fix">Put it right</a>` : ''].filter(Boolean).join(' ')}</small>` : ''}</span></div>`;
}

// A full set whose names say nothing (voicefiles.Import.order), and whose sounds neither: taken in its order only if the player says so.
function voiceOrderHtml() {
  const o = vimp.look.order, of = (i) => vimp.rows.find((r) => r.i === i), at = o ? Object.keys(o.ids).map(Number).sort((a, b) => a - b) : [];
  if (!o || at.some((i) => (of(i).id && of(i).sure) || vimp.cuts.has(i))) return '';
  const say = (i) => `“${escapeHtml(voiceBase(of(i)))}” would be ${escapeHtml(voiceNo(voice.byId.get(o.ids[i])))}`;
  return `<div class="viask"><p>Neither the names nor the sounds of these ${at.length} files say which memory each is, but there are as many as ${o.who.length > 1 ? 'there are memories' : `${VOICE_WHO[o.who[0]].name} has`}.
    Taken in their order, ${say(at[0])} and ${say(at.at(-1))}.</p><button class="btn gold" data-vi="order">Take them in this order</button></div>`;
}

function voiceCutHtml(c) {
  const film = c.r.read.film, name = `“${escapeHtml(voiceBase(c.r))}” (${voiceClockText(c.r.read.long)})`, parts = voiceCutParts(c).filter((p) => !p.hand), mine = voiceCutParts(c).filter((p) => p.hand);
  const ask = (list, why) => (!list.length ? '' : `<p>${why}</p>
    <div class="vimaybe">${list.map((p) => `<label><input type="checkbox" data-vipart="${c.parts.indexOf(p)}" ${p.take ? 'checked' : ''}><button class="vpb" data-vi="part" data-k="${c.parts.indexOf(p)}" title="Hear it"><i></i></button>${escapeHtml(voiceTold(voice.byId.get(p.id)))} <small>${voiceOff(p) ? `<span class="vwarn">${escapeHtml(voiceWrongSay(p.wrong))}.</span>
      <a data-vi="wrong" data-k="${c.parts.indexOf(p)}">Hear it there</a>` : `at ${voiceClockText(p.from)}`} · <a data-vi="fix" data-k="${c.parts.indexOf(p)}">${voiceOff(p) ? 'Put it right' : 'Change its ends'}</a></small></label>`).join('')}</div>`);
  const shown = ask(mine, `You have shown where ${mine.length > 1 ? 'these are' : 'this one is'}:`);
  if (!parts.length) {
    const can = !c.sets.length || c.r.found.length ? '' : ` It does not fall clearly into ${c.sets.length > 1 ? 'as many parts as a narrator has memories' : `${c.sets[0].length} parts`} at its pauses either${
      c.silent ? ` (it has ${c.silent + 1} with silence between them)` : ''}, so it cannot be cut by itself.`;
    return `<div class="viask" data-vicut="${c.r.i}">${mine.length ? '' : `<p>${name}: no memory was found in it by its sound${film && vimp.look.reads ? ', nor by a title in its pictures' : ''}.${can}</p>`}${shown && `<p>${name}</p>${shown}`}</div>`;
  }
  const taken = voiceImportTaken(), own = c.parts.filter((p) => voiceCutTakes(c, p) && !vimp.cuts.has(taken.get(p.id).r.i)).length;
  const sure = parts.filter((p) => p.sure && !voiceOff(p)), lacking = parts.filter((p) => p.sure && voiceOff(p)), perhaps = parts.filter((p) => !p.sure);
  const part = (p) => { const v = voice.byId.get(p.id), w = vimp.words.get(p.id); return `<button data-vi="part" data-k="${c.parts.indexOf(p)}" class="${w && w.exact === false ? 'look' : ''}" title="${escapeHtml(voiceNo(v))} · ${voiceClockText(p.to - p.from)}">${v.no}</button>`; };
  const told = Object.keys(VOICE_WHO).map((who) => [who, sure.filter((p) => voice.byId.get(p.id).who === who).sort((p, q) => voice.byId.get(p.id).no - voice.byId.get(q.id).no).map(part).join('')]).filter(([, parts]) => parts);
  const whose = (ids) => { const set = ids.map((id) => voice.byId.get(id)); return set.length === voice.list.length ? 'there are memories'
    : set.length === voice.list.filter((v) => v.who === set[0].who).length ? `${VOICE_WHO[set[0].who].name} has memories` : `${VOICE_WHO[set[0].who].name} ${set[0].no} to ${set.at(-1).no}`; };
  const twice = !c.twice ? '' : c.by === 'pauses' ? (c.twice > 1 ? ` ${c.twice} more are the one before them again, and left out.` : ' One of them is in it twice in a row, and taken once.')
    : c.twice > 1 ? ` ${c.twice} are in it more than once, and taken once.` : ' One of them is in it twice, and taken once.';
  const says = c.by === 'pauses' ? `${name} falls into ${c.fell.length} parts at its pauses, as many as ${whose(c.fell)}.${twice} Try a few to see that each number is right:`
    : !sure.length ? `${name}: ${lacking.length ? 'nothing is without a fault in it' : 'no memory is surely in it'}.${twice}`
      : `${name}: ${sure.length} memor${sure.length === 1 ? 'y' : 'ies'}, known by ${[sure.some((p) => !p.by) && 'their sound', sure.some((p) => p.by === 'picture') && 'the titles in its pictures'].filter(Boolean).join(' or ')}.${twice} Press a number to hear it.`;
  const like = perhaps.filter((p) => p.by !== 'place'), placed = perhaps.filter((p) => p.by === 'place');
  const many = lacking.length > 1, have = lacking.filter((p) => !p.take && voiceLacks(p) && voice.byId.get(p.id).sound).length;
  const maybe = ask(lacking, `In the sound of ${many ? 'these' : 'this one'} something is wrong. Hear ${many ? 'them' : 'it'} there, put right what can be, and untick ${many ? 'those' : 'it, if'} you do not want so${
    have ? ` (${have === lacking.length ? 'not ticked' : `${have} ${have > 1 ? 'are' : 'is'} not ticked`}, as you have a sound of ${have > 1 ? 'them' : 'it'} already)` : ''}:`)
    + ask(like, like.length > 1 ? 'These sound a little like a memory. Hear them, and tick those that are right:' : 'This one sounds a little like a memory. Hear it, and tick it if it is right:')
    + ask(placed, placed.length > 1 ? 'For these no title could be read: each stands where one is missing between two others. Hear them, and untick any that is wrong:'
      : 'For this one no title could be read: it stands where one is missing between two others. Hear it, and untick it if it is wrong:');
  return `<div class="viask" data-vicut="${c.r.i}"><p>${says}</p>
    ${told.map(([who, parts]) => `${told.length > 1 ? `<h4>${VOICE_WHO[who].name}</h4>` : ''}<div class="vicuts">${parts}</div>`).join('')}${maybe}${shown}
    <label class="sw"><input type="checkbox" data-vicutit ${c.on ? 'checked' : ''}><u></u><span>Cut them out and add them</span></label>${own ? `<p class="note">${own} of them ha${own > 1 ? 've' : 's'} a file of ${own > 1 ? 'their' : 'its'} own in this list: that one is taken.</p>` : ''}</div>`;
}

// ---- its buttons

const vimpAudio = new Audio();
let vimpPlaying = '', vimpBlob = '';
// Hears a file, or a part of a recording (p, cut out for it), without its first `skip` seconds; what is heard already stops.
async function voiceImportPlay(key, r, p, skip = 0) {
  const same = vimpPlaying === key && !(vimpAudio.paused && vimpAudio.currentTime > 0);
  vimpAudio.pause();
  vimpPlaying = same ? '' : key;
  voiceImportMarks();
  if (same) return;
  if (voiceTelling()) voicePause();
  try {
    let url = voiceImportUrl(r);
    if (p) {
      const m = await voiceImportMedia(r), { bytes } = await m.cut(p.from + skip, p.to);
      if (vimpPlaying !== key) return;   // (another was asked for while this one was cut out)
      if (vimpBlob) URL.revokeObjectURL(vimpBlob);
      url = vimpBlob = URL.createObjectURL(new Blob([bytes], { type: VOICE_MIME[m.ending] }));
    }
    vimpAudio.volume = voicePrefs.vol;
    vimpAudio.src = url;
    if (skip && !p) vimpAudio.currentTime = skip;
    await vimpAudio.play();
  } catch (e) { if (vimpPlaying === key) vimpPlaying = ''; }
  voiceImportMarks();
}
function voiceImportMarks() {
  const on = vimpAudio.paused && vimpAudio.currentTime > 0 ? '' : vimpPlaying;
  for (const el of document.querySelectorAll('[data-vifile]')) el.classList.toggle('on', on === `f${el.dataset.vifile}`);
  for (const el of document.querySelectorAll('[data-vilook]')) el.classList.toggle('on', on === `w${el.dataset.vilook}`);
  for (const el of document.querySelectorAll('[data-vicut] [data-k]')) el.classList.toggle('on', on === `c${el.closest('[data-vicut]').dataset.vicut}-${el.dataset.k}`);
}
for (const kind of ['pause', 'ended', 'playing']) vimpAudio.addEventListener(kind, voiceImportMarks);

$('bookbody').addEventListener('click', async (e) => {
  const b = e.target.closest('[data-vi]');
  if (!b || !vimp.open) return;
  const act = b.dataset.vi, file = b.closest('[data-vifile]'), cut = b.closest('[data-vicut]'), look = b.closest('[data-vilook]'), w = look && vimp.words.get(look.dataset.vilook);
  if (act === 'back') voiceImportClose();
  else if (act === 'files' || act === 'folder') voiceImportPick(act);
  else if (act === 'again') voiceImportOpen(null);
  else if (act === 'ocradd' || act === 'ocrsettings') { b.disabled = true; voiceOcrAsk(act.slice(3)).then(() => { b.disabled = false; }); }
  else if (act === 'ocrread') voiceOcrRead();
  else if (act === 'try') { const r = vimp.rows.find((x) => x.i === +file.dataset.vifile); voiceImportPlay(`f${r.i}`, r, r.part); }
  else if (act === 'part') { e.preventDefault(); const c = vimp.cuts.get(+cut.dataset.vicut); voiceImportPlay(`c${c.r.i}-${b.dataset.k}`, c.r, c.parts[+b.dataset.k]); }
  else if (act === 'wrong' || act === 'fix') {
    e.preventDefault();                  // (in the label of its tick)
    const c = cut && vimp.cuts.get(+cut.dataset.vicut), r = c ? c.r : vimp.rows.find((x) => x.i === +file.dataset.vifile), p = c ? c.parts[+b.dataset.k] : r.part, own = c ? p : r;
    if (act === 'fix') voiceFixCut(own.id, r, r.show ? null : own);
    else voiceImportPlay(c ? `c${c.r.i}-${b.dataset.k}` : `f${r.i}`, r, p, voiceWrongAt(own.wrong));
  } else if (act === 'cut') voiceFixCut(b.dataset.id);
  else if (act === 'hear') { const got = voiceImportTaken().get(look.dataset.vilook); if (got) voiceImportPlay(`w${look.dataset.vilook}`, got.r, got.p); }
  else if (act === 'step') { w.at = w.times[Math.max(0, Math.min(w.times.length - 1, w.times.indexOf(w.at) + +b.dataset.by))]; voiceLooksDraw(); }
  else if (act === 'check') { b.disabled = true; voiceLookCheck(look.dataset.vilook); }
  else if (act === 'all') { vimp.all = true; voiceImportAgain(); }
  else if (act === 'order') {
    const rows = vimp.rows.filter((r) => vimp.look.order.ids[r.i]);
    for (const r of rows) Object.assign(r, { id: vimp.look.order.ids[r.i], how: '', hand: true, sure: true, take: !r.bad, wrong: null, note: '', part: voiceWhole(r) });
    vimp.look.order = null;
    renderBook();
    voiceImportWords(vimp.turn, rows).then(voiceImportAgain, () => null);          // (what lies beside them, or is in their pictures, is for these memories)
  } else if (act === 'keep') voiceImportKeep();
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
$('bookbody').addEventListener('input', (e) => {
  const look = vimp.open && 'viwords' in e.target.dataset && e.target.closest('[data-vilook]');
  if (look) vimp.words.get(look.dataset.vilook).typed = e.target.value;
});
$('bookbody').addEventListener('change', (e) => {
  if (!vimp.open || 'viwords' in e.target.dataset) return;
  const el = e.target, file = el.closest('[data-vifile]'), cut = el.closest('[data-vicut]');
  if ('vititles' in el.dataset) { vimp.titles = el.checked; voiceImportAgain(); return; }
  if (cut) {
    const c = vimp.cuts.get(+cut.dataset.vicut);
    if (el.dataset.vipart) c.parts[+el.dataset.vipart].take = el.checked; else c.on = el.checked;
    voiceImportAgain();
    return;
  }
  const r = file && vimp.rows.find((x) => x.i === +file.dataset.vifile);
  if (!r) return;
  if ('vitake' in el.dataset) r.take = el.checked;
  else {
    const v = voiceNamed(el.value);
    // (one file for each memory: the one put right by hand takes it from another that had it)
    for (const o of vimp.rows) if (v && o !== r && o.id === v.id) Object.assign(o, { id: null, sure: false, take: false, note: '' });
    // (where it was thought to sound like another, that one's place in it is none of this one's)
    Object.assign(r, { part: r.how === 'sound' && !(v && v.id === r.id) ? voiceWhole(r) : r.part, id: v ? v.id : null, how: '', hand: !!v, sure: !!v, take: !!v, wrong: null, note: v || !el.value.trim() ? '' : 'There is no memory of that name.' });
    // (its words are read, or compared, as this memory's now, and its sound too)
    if (v && (r.text || voiceReads(r))) voiceImportWords(vimp.turn, [r]).then(voiceImportAgain, () => null);
    if (v) voiceImportListen(vimp.turn, [r]).then(voiceImportAgain, () => null);
  }
  voiceImportAgain();
});
// The page drawn again after a change, at the place it was, and with the cursor where it was in the words being written.
function voiceImportAgain() {
  if (!voiceImportUp()) return;
  const at = $('bookbody').scrollTop, el = document.activeElement, look = el && el.dataset && 'viwords' in el.dataset ? el.closest('[data-vilook]').dataset.vilook : null, caret = look && [el.selectionStart, el.selectionEnd];
  renderBook();
  $('bookbody').scrollTop = at;
  const to = look && document.querySelector(`[data-vilook="${look}"] textarea`);
  if (to) { to.focus({ preventScroll: true }); to.setSelectionRange(...caret); }
  voiceImportMarks();
}
// What was written in a file's field: one of the list, a narrator with a number, or a title.
function voiceNamed(text) {
  const s = text.trim().toLowerCase(), plain = (x) => x.toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');
  if (!s) return null;
  const by = /^(\p{L}[\p{L} ]*?)\s*(\d+)\b/u.exec(s);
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
    // (not on a list that is up: what the player has put right in it would be gone)
    const here = voiceImportUp() && (vimp.step === 'choose' || (vimp.step === 'review' && !voiceImportTaken().size));
    e.dataTransfer.dropEffect = here ? 'copy' : 'none';
    const box = document.querySelector('.vidrop');
    if (box) box.classList.toggle('over', here && kind === 'dragover');
    // (as entries, which a folder can be walked by; a plain file where the window gives none)
    if (kind === 'drop' && here) voiceImportDrop([...e.dataTransfer.items].map((x) => x.webkitGetAsEntry() || x.getAsFile()).filter(Boolean));
  });
}
addEventListener('dragleave', (e) => { const box = document.querySelector('.vidrop'); if (box && !e.relatedTarget) box.classList.remove('over'); });
