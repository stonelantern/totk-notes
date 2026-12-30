// Checks the bringing in of the player's recordings and sound files on the page (app/web/voiceimport.js, and what of
// app/web/voicemedia.js needs no real film; spike/test_voicemedia.js has the rest), on a made-up browser (voicekit.js), made-up sounds
// and films, and a made-up server: where someone speaks in a sound and how loud it is along the way; a long recording cut into its
// memories at the pauses between them, by how long these are or by the silence in them, one that is there twice taken once, or not cut
// where they do not stand out; which memory a file is, by its sound, by the titles in a film's pictures or by its name; the words read
// off the pictures, no more of these than it takes, and put right by hand; what is wrong in a sound; the pictures of what the memories are about,
// looked for only when the list is agreed to (how one is cut out: test_voicepic.js); the list the player agrees to, what is sent to be kept, a
// connection that comes to nothing, an import given up at any moment, and that no title of a memory not found yet is given away.
//
//   node spike/test_voiceimport.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done } = require('./jskit');
const { desk } = require('./voicekit');

const M = (who, no, more = {}) => ({ id: `${who.toLowerCase()}-${no}`, who, no, pos: [no, 200, 0], layer: { Zelda: 'surface', Rauru: 'sky', Kohga: 'depths' }[who], title: `Secret ${who} ${no}`, found: 0, ...more });
const near = (a, b, by) => Math.abs(a - b) <= by;
const spans = (got, want, by) => !!got && got.length === want.length && got.every(([a, b], k) => near(a, want[k][0], by) && near(b, want[k][1], by));
const w0 = desk({ memories: [M('Zelda', 1)], feed: 0 }).open();

// ---- sounds: [seconds, how loud (0 to 1)] one after another, over a hiss; [seconds, 0, NONE]: nothing at all, not even that

const RATE = 8000, NONE = 'nothing';
function pcm(parts, hiss = 0.0005) {
  const out = [];
  let r = 7;
  for (const [secs, loud, none] of parts) {
    for (let k = 0; k < secs * RATE; k++) {
      r = (r * 16807) % 2147483647;
      out.push(none === NONE ? 0 : loud * Math.sin(k * 0.7) + hiss * (r / 1073741823 - 1));
    }
  }
  return Float32Array.from(out);
}
const levels = (parts, hiss) => w0('voiceLevels')(pcm(parts, hiss), RATE);
const talk = (parts, hiss) => w0('voiceTalk')(levels(parts, hiss));

function reading() {
  // (each stretch keeps 0.04 s on its two sides, and a level is 0.02 s)
  const parts = [[1, 0], [2, 0.3], [0.5, 0], [1.2, 0.2], [0.8, 0]];
  check('where someone speaks', spans(talk(parts), [[1, 3], [3.5, 4.7]], 0.07), talk(parts));
  check('... the same however loud the file is', spans(talk(parts.map(([s, l]) => [s, l / 20]), 0.00002), [[1, 3], [3.5, 4.7]], 0.07));
  check('... with a loud hiss under the voice', spans(talk(parts, 0.03), [[1, 3], [3.5, 4.7]], 0.07), talk(parts, 0.03));
  check('... a stop within a word is no pause, a click no word', spans(talk([[1, 0], [1, 0.3], [0.1, 0], [1, 0.3], [1, 0], [0.04, 0.3], [1, 0]]), [[1, 3.1]], 0.07), talk([[1, 0], [1, 0.3], [0.1, 0], [1, 0.3], [1, 0], [0.04, 0.3], [1, 0]]));
  const breath = [[1, 0.3], [0.3, 0], [0.4, 0.004], [0.3, 0], [1, 0.3]];
  check('... a soft breath in a recording that is silent under the voice is no word', spans(w0('voiceTalk')(levels(breath, 0)), [[0, 1], [2, 3]], 0.07), w0('voiceTalk')(levels(breath, 0)));
  check('... from the first moment to the last', spans(talk([[1, 0.3], [1, 0], [1, 0.3]]), [[0, 1], [2, 3]], 0.07));
  const l = w0('voiceLevels')(pcm([[3, 0.3], [0.01, 0.3]]), RATE);
  check('its levels: fifty a second, each how loud it is there, the last one shorter too', l.length === 151 && near(l[10], 0.3 / Math.SQRT2, 0.01) && near(l[150], 0.3 / Math.SQRT2, 0.03), [l.length, l[10], l[150]]);
  const text = [...Buffer.from(w0('voiceLevelText')([1, 0.1, 0.01, 0.1 * 10 ** (-0.4 / 20), 1e-9, 0, 2]), 'base64')];
  check('... as the server is sent them: half decibels under the loudest there can be, a byte each', text.join() === '0,40,80,41,255,255,0', text);
  const shape = w0('voiceShapeOf')(levels([[1, 0], [1, 0.5], [1, 0], [1, 0.1]], 0));
  check('its picture: 72 digits, 0 silent, 9 its loudest', /^\d{72}$/.test(shape) && shape.slice(1, 17) === '0'.repeat(16) && shape.slice(19, 35) === '9'.repeat(16) && shape[60] === '4' && shape[45] === '0', shape);
}

// ---- a long recording

function cutting() {
  const cuts = (talk, n, silent, end = 99) => w0('voiceCuts')(talk, n, end, silent);
  // Three memories with short pauses inside them, and 1.5 s between one and the next.
  const three = [[1, 4], [4.4, 7], [8.5, 12], [12.5, 15], [15.6, 17], [18.5, 24]];
  let got = cuts(three, 3);
  check('cut at its longest pauses, a quarter second kept before each and half a second after', spans(got, [[0.75, 7.5], [8.25, 17.5], [18.25, 24.5]], 0.001), got);
  check('not into a number that does not stand out', cuts(three, 4) === null && cuts(three, 2) === null, [cuts(three, 4), cuts(three, 2)]);
  check('nor into more than there are stretches', cuts(three, 7) === null);
  check('as many stretches as memories: cut where the pauses are more than breaths', spans(cuts([[0, 5], [6.5, 9], [10.5, 15]], 3), [[0, 5.5], [6.25, 9.5], [10.25, 15.5]], 0.001) && cuts([[0, 5], [5.4, 9], [10.5, 15]], 3) === null);
  got = cuts([[0.1, 4], [4.4, 6], [6.2, 9]], 2);
  check('a short pause is shared, and nothing before the beginning', spans(got, [[0, 4.2], [4.2, 9.5]], 0.001), got);
  check('a part of less than 2 s is no memory', cuts([[0, 5], [8, 9], [12, 20]], 3) === null);
  check('one whole one', spans(cuts(three, 1), [[0.75, 24.5]], 0.001), cuts(three, 1));
  check('nothing after the end', spans(cuts(three, 3, null, 24.2), [[0.75, 7.5], [8.25, 17.5], [18.25, 24.2]], 0.001), cuts(three, 3, null, 24.2));

  // By what is wholly silent: its pauses are 1.1 s before the second memory and before the third, and 1.6 and 1 s inside them.
  const even = [[1, 4], [5.6, 8], [9.1, 12], [13.1, 16], [17, 20]], none = (at) => [at, at], nothing = [[0, 0.9], none(5.6), [8.1, 9], [12.05, 13.05], none(17), [20.1, 22]];
  check('by the silence in its pauses, where those inside a memory are as long', cuts(even, 3) === null && spans(cuts(even, 3, nothing), [[0.65, 8.55], [8.75, 12.55], [12.8, 20.6]], 0.001), [cuts(even, 3), cuts(even, 3, nothing)]);
  check('... not into a number that silence does not tell apart, either', cuts(even, 2, nothing) === null && cuts(even, 4, nothing) === null && cuts(even, 5, nothing) === null
    && cuts(even, 3, nothing.with(1, [4.1, 4.9])) === null);
  const two = (long) => cuts([[0, 5], [6, 9]], 2, [none(0), [5.2, 5.2 + long], none(99)]);
  check('... a moment of it says nothing, and more than a third of a second does', cuts(even, 2, nothing.with(2, [8.1, 8.2]).with(3, [12.1, 12.46])) === null && cuts(even, 2, nothing.with(2, [8.1, 8.2]).with(3, [12.1, 12.5])) !== null && two(0.36) === null && two(0.4) !== null);
  // The silence begins 1.4 s after the last word of the first, and ends 1.1 s before the first word of the second: a breath, a sound that dies away.
  check('what is too soft to be a word stays with its memory, from silence to silence', spans(cuts([[1, 5], [8.5, 12]], 2, [none(0), [6.4, 7.4], [13.5, 15]], 15), [[0, 6.9], [7.15, 14]], 0.001), cuts([[1, 5], [8.5, 12]], 2, [none(0), [6.4, 7.4], [13.5, 15]], 15));
  check('... two seconds of it at most', spans(cuts([[5, 9], [20, 25]], 2, [none(0), [13, 16], none(40)], 40), [[3, 11.5], [17.75, 27]], 0.001), cuts([[5, 9], [20, 25]], 2, [none(0), [13, 16], none(40)], 40));
}

// ---- the silence in a pause, and the same sound twice

function silences() {
  const parts = [[0.6, 0], [2, 0.3], [0.3, 0], [0.5, 0, NONE], [0.1, 0], [0.8, 0, NONE], [0.1, 0], [0.4, 0, NONE], [0.1, 0], [2, 0.3], [1.5, 0], [2, 0.3], [1, 0, NONE], [2, 0.3]], l = levels(parts, 0.000026), t = w0('voiceTalk')(l);      // (a trace at -96 dB, as the last bit of 16 has)
  const got = w0('voiceSilent')(l, t);
  check('the silence in each pause: its longest stretch of nothing at all; a hiss far below hearing is something', spans(got, [[0, 0], [3.5, 4.3], [t[2][0], t[2][0]], [10.44, 11.4], [13.4, 13.4]], 0.06), [t, got]);
  const ends = levels([[1, 0, NONE], [0.2, 0], [2, 0.3], [0.4, 0], [1.6, 0, NONE]], 0.000026);
  check('... before the first word and after the last too', spans(w0('voiceSilent')(ends, w0('voiceTalk')(ends)), [[0, 1], [3.6, 5.2]], 0.021), w0('voiceSilent')(ends, w0('voiceTalk')(ends)));

  // One of 9 s, the same again, the same at half the loudness, and another.
  const one = [[2, 0.3], [0.5, 0], [3, 0.2], [0.3, 0], [3.2, 0.3]], gap = [1, 0], half = one.map(([s, x]) => [s, x / 2]), other = [[4, 0.3], [0.5, 0], [1, 0.2], [0.3, 0], [3.2, 0.3]];
  const all = levels([...one, gap, ...one, gap, ...half, gap, ...other, gap, ...one.slice(0, 4), [5, 0.3], gap]), same = w0('voiceSame'), at = [[0, 9], [10, 19], [20, 29], [30, 39], [40, 50.8]];
  check('the same sound: again, and softer', same(all, at[0], at[1]) && same(all, at[1], at[2]));
  check('... begun a little earlier or later in its part', same(all, [0, 9.3], [9.6, 19]) && same(all, [0.3, 9], [10, 19]) && same(all, [0, 9], [10.3, 19]), 0);
  const off = levels([...one, [1.01, 0], ...one, gap]);
  check('... and read half a step off', same(off, [0, 9], [10, 19]), 0);
  check('... not another one as long, nor one that only begins like it', !same(all, at[2], at[3]) && !same(all, at[0], at[4]));
  check('... nor two that are silent', !same(new Array(500).fill(0), [0, 4], [5, 9]));

  const parted = w0('voiceParts'), talked = (sounds) => { const lv = levels(sounds.flatMap((s) => [...s, [1.5, 0]]), 0.0005); return [lv, w0('voiceTalk')(lv)]; };
  const third = [[1, 0.3], [0.4, 0], [6, 0.2], [0.3, 0], [1.3, 0.3]];
  let [lv, tk] = talked([one, one, other, third]);
  let r = parted(lv, tk, 3, null);
  check('one that is in a recording twice in a row: taken once, and the ones after it keep their places', r && r.twice === 1 && spans(r.parts, [[0, 9.5], [20.75, 30.5], [31.25, 41]], 0.1), r);
  check('... so it is not four', parted(lv, tk, 4, null) === null);
  const last = levels([...one, [1.5, 0], ...other], 0.0005);
  r = parted(last, w0('voiceTalk')(last), 2, null);
  check('... the last one ends where the recording does', r && near(r.parts[1][1], last.length * 0.02, 0.001) && near(r.parts[1][1], 19.5, 0.05), [r, last.length]);
  [lv, tk] = talked([one, one, one, other, other, third]);
  r = parted(lv, tk, 3, null);
  check('... three times, and another one twice', r && r.twice === 3 && r.parts.length === 3 && near(r.parts[1][0], 31.25, 0.1) && near(r.parts[2][0], 52.25, 0.1), r);
  [lv, tk] = talked([one, one, one, one, one, other, third]);
  check('... more often than that: no recording of these', parted(lv, tk, 3, null) === null);
  [lv, tk] = talked([one, other, one, third]);
  check('... the same one again later on is no repeat', parted(lv, tk, 3, null) === null && parted(lv, tk, 4, null).twice === 0);
}

// ---- a made-up server, made-up films and sound files

// How loud a sound is, moment by moment, without making it: [seconds, how loud] one after another.
const flat = (parts) => parts.flatMap(([secs, loud, none]) => Array(Math.round(secs * 50)).fill(none === NONE ? 0 : loud || 0.0003));
// A film or a recording in which these are told one after another, `gap` seconds between them: [{id, secs}], with what the server hears
// in it (found) and what its pictures show (shows: a memory's title, and its text, or the parts of a long one one after another).
function told(list, { gap = 3, lead = 2, lang = 'en' } = {}) {
  const parts = [[lead, 0]], found = [], shows = [];
  let at = lead;
  for (const { id, secs, like = 0.95, sure = true, ...show } of list) {
    parts.push([secs, 0.3], [gap, 0]);
    found.push({ id, from: at, to: at + secs, like, sure, again: false });
    shows.push({ id, lang, from: at - 0.5, to: at + secs + 1, texts: [`words of ${id}`], right: true, ...show });
    at += secs + gap;
  }
  return { levels: flat(parts), found, shows };
}
const MEM = [1, 2, 3, 4, 5, 6].map((n) => M('Zelda', n)).concat(M('Rauru', 1), M('Rauru', 2), M('Kohga', 1));
// A file whose name says which memory it is.
const named = (id, more = {}) => ({ name: `${id}.mp3`, id, sure: true, how: 'number', ...more });
// The list as the server gives it (voicefiles.Import.look).
const ROWS = (items) => items.map((it, i) => ({ i, size: 1000, id: null, sure: false, how: '', who: null, span: null, note: '', text: false, film: false, held: null, twice: null, again: false, ...it }));

// The import's page on a made-up server. items: the files as the server lists them; files: {name: {levels, found, shows, film: the kind of its
// pictures, blind: that kind cannot be seen here, broken, damaged: (moment) => whether that picture is, late: (moment) => how much longer (ms) a part
// from there takes to cut, packet: a part begins and ends at whole ones of these seconds, lost: so many times a connection for it comes to
// nothing, for its length as for its bytes, keys: how far apart its key frames are, 5 s, page: (memory, moment) => what the server says of the
// official app's page in that picture, null for none}}, a sound of 5 s where not said. server: answers of the test's own. slow: how long
// each answer takes (ms). r.asked: [what, what with, the bytes] of each request; r.open: the films open now, and in all; r.cuts: the
// pictures of what the memories are about that were cut out, [the page, its layout].
const PLAIN = { levels: flat([[0.5, 0], [4, 0.2], [0.5, 0]]) };
// The official app's page, as the server says where it stands (voicefiles.Import.page).
const PAGE = { left: 30, pitch: 36, first: 331, cross: [30, 14, 0.88], over: [], titled: true };
function world({ memories = MEM, items = [], files = {}, look = {}, server = {}, sounds = {}, one = null, slow = 0, state = {}, ...more } = {}) {
  const pc = desk({ memories, sounds, feed: 0 }), rows = ROWS(items), looked = { ok: true, n: 3, items: rows, order: null, words: [], other: 0, texts_left: 0, reads: true, latin: true, ...look };
  const asked = [], drawn = [], open = { now: 0, all: 0 }, had = new Map(), blobs = [], cuts = [], film = (i) => files[rows[i].name] || PLAIN, lost = {};
  const gone = (what, i) => { lost[what + i] = (lost[what + i] || 0) + 1; return lost[what + i] <= (film(i).lost || 0); };
  let w = null, html = '', looks = [];
  const wait = (x) => (slow ? new Promise((ok) => { w('setTimeout')(() => ok(x), slow); }) : Promise.resolve(x));
  // A picture has its file and its moment in its five pixels, and the server reads them there.
  const canvas = (i, t) => { const n = Math.round(t * 100), px = [i, n >> 24 & 255, n >> 16 & 255, n >> 8 & 255, n & 255];
    return { width: 5, height: 1, i, t, getContext: () => ({ getImageData: () => ({ data: px.flatMap((v) => [v, v, v, 255]) }) }) }; };
  const shown = (b) => { const t = ((b[1] << 24) + (b[2] << 16) + (b[3] << 8) + b[4]) / 100; return [(film(b[0]).shows || []).find((s) => t >= s.from && t < s.to), t]; };
  const said = {
    start: () => ({ ok: true, n: 3 }), pick: () => looked, look: () => looked, held: () => ({ ok: true }), file: () => ({ ok: true }), part: () => ({ ok: true }), heard: () => ({ ok: true }), cancel: () => ({ ok: true }),
    match: ({ levels: l }) => ({ ok: true, found: Object.fromEntries(Object.keys(l).map((i) => [i, film(i).found || []])) }),
    title: (q, b) => { const [s] = shown(b); return { ok: true, id: s && s.title !== false ? s.id : null, lang: s && s.title !== false ? s.lang : null }; },
    // (what the pictures of a memory have shown so far, put together; right once all of it was there, and in English)
    picture: ({ id, lang }, b) => {
      const [s, t] = shown(b), all = had.get(id) || [], text = s && s.texts[Math.min(s.texts.length - 1, Math.max(0, Math.floor((t - s.from) / (s.to - s.from) * s.texts.length)))], more_ = !!text && !all.includes(text);
      if (more_) all.push(text);
      had.set(id, all);
      return { ok: true, text: s ? s.texts.filter((x) => all.includes(x)).join(' ') : all.join(' '), exact: lang === 'en' && !!s && s.right && s.texts.every((x) => all.includes(x)), coded: lang === 'en', more: more_, box: text ? [1, 0, 4, 9] : null };
    },
    check: ({ rows: list }) => ({ ok: true, words: Object.fromEntries(list.map(({ id }) => [id, { text: `words of ${id}`, exact: true }])) }),
    correct: ({ text }) => ({ ok: true, text: text.trim(), exact: text.trim() === 'right' }),
    // (what is wrong with a sound: as the file has it, by the memory)
    page: ({ id }, b) => { const f = film(b[0]), [s, t] = shown(b); return { ok: true, page: f.page ? f.page(id, t) : s && s.id === id && f.film ? { ...PAGE } : null }; },
    scene: () => ({ ok: true }), seen: () => ({ ok: true }),
    listen: ({ rows: list }) => ({ ok: true, wrong: list.map(({ i, id }) => ((film(i).wrong || {})[id] || [])), places: list.map(({ i, id, from, to }) => ((film(i).places || {})[id] || [0, to - from])) }),
    keep: ({ take }) => ({ ok: true, kept: take.length, words: 0, exact: 0, scenes: new Set(asked.filter(([k]) => k === 'scene').map(([, p]) => p.id)).size }), ...server };
  const doc = { addEventListener() {}, visibilityState: 'visible', activeElement: null, querySelector: () => null,
    createElement: () => { const c = { getContext: () => ({ drawImage: (pic, ...at) => Object.assign(c, { of: pic, at }) }) }; return c; },
    // (the memories whose words are to be looked at, as the page drawn last has them)
    querySelectorAll: (q) => {
      if (q !== '[data-vilook]') return [];
      const now = w.$('bookbody').innerHTML;
      if (now !== html) { html = now; looks = [...now.matchAll(/data-vilook="([^"]+)"/g)].map(([, id]) => { const at = { isConnected: true, pic: null, replaceChildren(p) { this.pic = p; p.parentNode = this; } }; return { dataset: { vilook: id }, at, classList: { toggle() {} }, querySelector: () => at }; }); }
      return looks;
    } };
  w = pc.open({ state, document: doc, Blob: class { constructor(b, { type }) { Object.assign(this, { bytes: b[0], type }); } }, URL: { createObjectURL: (b) => { blobs.push(b); return `blob:${blobs.length}?id=part`; }, revokeObjectURL: (u) => { blobs[/\d+/.exec(u) - 1].gone = true; } },
    renderBook: () => { drawn.push(`${w('book').view} ${w('vimp').step}`); if (w('book').view === 'voice') { w('voiceRender')(w.$('bookbody')); w.$('bookbody').scrollTop = 0; } },
    postJSON: async (url, what = {}) => { const k = url.split('/').pop(); asked.push([k, what]); return wait(k === 'remove' ? await said.remove(what) : await said[k](what)); },
    fetch: async (url, o = {}) => {
      const [path, q] = url.split('?'), k = path.split('/').pop(), p = Object.fromEntries(new URLSearchParams(q));
      if (k === 'sound' && gone('bytes', +p.i)) throw new (w('TypeError'))('Failed to fetch');
      if (k === 'sound') return { arrayBuffer: async () => [+p.i] };
      asked.push([k, p, o.body]);
      const got = await wait(await said[k](p, o.body));
      return { json: async () => got };
    }, ...more });
  const at = (from) => (typeof from === 'string' ? +/[?&]i=(\d+)/.exec(from)[1] : rows.findIndex((r) => r.held != null && w('vimp').files[r.held] === from));
  w('globalThis').made = {
    lasts: async (url) => { const f = film(at(url)); if (f.broken || gone('length', at(url))) throw new Error('play'); return f.levels.length * 0.02; },
    decode: async ([i]) => ({ pcm: Float32Array.from(film(i).levels), rate: 50, long: film(i).levels.length * 0.02 }),
    open: async (from) => {
      const i = at(from), f = film(i);
      if (typeof from === 'string' && rows[i].held != null) throw new Error('the server does not have it');
      let shut = false;
      const whole = (x) => { if (shut) throw new Error('it was closed already'); return x; };
      await wait();
      if (f.broken) throw f.broken === true ? new Error('no film') : Object.assign(new Error(f.broken), { say: true });
      open.now++;
      open.all++;
      return { long: f.levels.length * 0.02, film: !!f.film && !f.blind, shows: f.film || '', ending: '.m4a', levels: async (onPart) => { onPart(0.5); await wait(); return whole(f.levels); },
               cut: async (a, b) => { await wait(); if (f.late) await new Promise((ok) => { w('setTimeout')(ok, f.late(a)); }); const step = f.packet || 0.001; return whole({ bytes: [i, +a.toFixed(3), +b.toFixed(3)], from: Math.floor(a / step + 1e-6) * step, to: Math.ceil(b / step - 1e-6) * step }); },
               moments: async (a, b, most = 8) => { const K = f.keys || 5; let t = []; for (let k = Math.ceil(a / K) * K; k < b; k += K) t.push(k); if (t.length < 2) t = [0.1, 0.3, 0.5, 0.7].map((x) => a + (b - a) * x); return whole([...(t.length > most ? [...Array(most).keys()].map((k) => t[Math.round(k * (t.length - 1) / (most - 1))]) : t), b - 0.35]); },
               picture: async (t) => { await wait(); if (f.damaged && f.damaged(t)) throw new Error('damaged'); return whole(canvas(i, t)); },
               close() { if (!shut) { shut = true; open.now--; } } };
    },
    ground: () => ({ ground: [90, 70, 50], edge: [10, 336] }),
    scene: (pic, p, l) => { cuts.push([p, l]); return p.none ? null : { toBlob: (ok, type, how) => w('setTimeout')(() => ok({ of: [pic.i, pic.t], type, how }), 1) }; } };
  w('voiceLasts = made.lasts; voiceDecode = made.decode; voiceMediaOpen = made.open; voiceGround = made.ground; voiceScene = made.scene');
  w('book').view = 'voice';
  w.$('book').hidden = false;
  Object.assign(w('vimp'), { open: true, one });
  const body = w.$('bookbody'), settle = (ms = 50) => pc.run(ms);
  return { pc, w, asked, drawn, open, blobs, cuts, looked, body, html: () => body.innerHTML, looks: () => doc.querySelectorAll('[data-vilook]'), doc,
           of: (...what) => asked.filter(([k]) => what.includes(k)), take: () => w('voiceImportTake()'), words: () => Object.fromEntries(w('vimp').words),
           click: async (data, up) => { body.fire('click', pc.on_(data, {}, up)); await settle(); },
           change: async (data, more_, up) => { body.fire('change', pc.on_(data, more_, up)); await settle(); },
           type: async (id, value) => { body.fire('input', pc.on_({ viwords: '' }, { value }, { vilook: id })); await settle(); } };
}
async function review(o) {
  const r = world(o), going = r.w('voiceImportRead')(r.looked, r.w('vimp').turn);
  await r.pc.run(o.ms || 100);
  await going;
  return r;
}
const said = (take) => take.map((t) => `${t.i}:${t.id}`).join(' ');
const parted = (take) => take.map((t) => [t.id, +t.from.toFixed(2), +t.to.toFixed(2)].join(' ')).join(', ');
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// ---- small ones

async function small() {
  // A connection that comes to nothing: asked again; an answer that says no: not.
  const r = world(), ask = async (fails, kind = r.w('TypeError')) => { let n = 0; const at = [], got = r.w('voiceAsk')(async () => { at.push(r.pc.t); if (n++ < fails) throw new kind('Failed to fetch'); return 'yes'; }).then((x) => x, (e) => e.message);
    const from = r.pc.t; await r.pc.run(5000); return [await got, at.map((t) => t - from).join()]; };
  check('a request whose connection came to nothing: asked again, three times, each a little later', same(await ask(0), ['yes', '0']) && same(await ask(2), ['yes', '0,100,400']) && same(await ask(3), ['yes', '0,100,400,1300']) && same(await ask(4), ['Failed to fetch', '0,100,400,1300']), [await ask(2), await ask(4)]);
  check('... any other error is one', same(await ask(1, Error), ['Failed to fetch', '0']), await ask(1, Error));

  const places = (found, long) => r.w('voicePlaces')(found, long).map((p) => [p.id, +p.from.toFixed(3), +p.to.toFixed(3), p.take]), f = (id, from, to, like = 0.95, sure = true) => ({ id, from, to, like, sure });
  let got = places([f('a', 0.1, 10), f('b', 10.3, 20), f('c', 23, 30, 0.76, false), f('d', 29.9, 40)], 40.2);
  check('a place in a recording: a quarter second before it and half a second after, half of the way to the next one at most, and not past either end; ticked where it is sure',
    same(got, [['a', 0, 10.15, true], ['b', 10.15, 20.5, true], ['c', 22.75, 30, false], ['d', 29.9, 40.2, true]]), got);
  got = places([f('a', 5, 10, 0.9), f('b', 15, 20), f('a', 25, 30, 0.96), f('b', 35, 40)], 50);
  check('... one that is in it twice: where it is most like, or the first', same(got.map((p) => p.slice(0, 2)), [['b', 14.75], ['a', 24.75]]), got);
  got = [[1, 2, 3, 4, 5, 6], [7], [], [1, 2]].map((l) => r.w('voiceMiddleFirst')(l).join());
  check('the pictures of a memory: the middle one, the last, the first, the others', same(got, ['4,6,1,2,3,5', '7', '', '2,1']), got);
  check('which language most say', r.w('voiceMost')(['en', 'fr', 'fr']) === 'fr' && r.w('voiceMost')([]) === '');

  // Speech at 1 to 6, 7 to 12, 15 to 16.5 and 17.5 to 25.5.
  const read = { long: 26.5, levels: flat([[1, 0], [5, 0.3], [1, 0], [5, 0.3], [3, 0], [1.5, 0.3], [1, 0], [8, 0.3], [1, 0]]) }, rests = (...parts) => r.w('voiceRests')({ read }, parts.map(([from, to]) => ({ from, to })));
  check('what is left of a recording: where someone speaks between the parts, before the first and after the last', spans(rests(), [[1, 25.5]], 0.06) && spans(rests([0.9, 12.3]), [[15, 25.5]], 0.06) && spans(rests([6.8, 12.3]), [[1, 6], [15, 25.5]], 0.06)
    && spans(rests([0.9, 6.2], [17.3, 26]), [[7, 16.5]], 0.06), [rests(), rests([0.9, 12.3]), rests([6.8, 12.3]), rests([0.9, 6.2], [17.3, 26])]);
  check('... less than two seconds of it is nothing', same(rests([0.9, 12.3], [17.3, 26]), []), rests([0.9, 12.3], [17.3, 26]));

  // Told: a at 1 to 5 and 6 to 10; b at 12.5 to 20 and 21.2 to 30; c at 35 to 40, and something without a title from 45 on.
  const talked = [[1, 5], [6, 10], [12.5, 20], [21.2, 30], [35, 40], [45, 60]], runs = (seen, talk_ = talked, all = [[1, 60]]) => r.w('voiceRuns')(seen.map(([id, t]) => ({ id, t })), talk_, all).map((p) => [p.id, +p.from.toFixed(2), +p.to.toFixed(2)]);
  got = runs([['a', 2], ['a', 7], ['b', 14], ['b', 25], ['c', 36]]);
  check('the parts a film\'s titles tell of: cut at the longest pause between two, and as far as someone speaks without a long one', same(got, [['a', 0.75, 10.5], ['b', 12.25, 30.5], ['c', 34.75, 40.5]]), got);
  check('... a title seen in a pause: with what is said around it', same(runs([['c', 42]]), [['c', 44.75, 60.5]]) && same(runs([['a', 1], ['b', 11]]), [['a', 0.75, 10.5], ['b', 12.25, 30.5]]), [runs([['c', 42]]), runs([['a', 1], ['b', 11]])]);
  check('... with no pause where the title changes: half way', same(runs([['a', 10], ['b', 20]], [[1, 8], [9, 22]]), [['a', 0.75, 8.5], ['b', 8.75, 22.5]]), runs([['a', 10], ['b', 20]], [[1, 8], [9, 22]]));
  check('... one told twice: the longer time; less than two seconds of it: none', same(runs([['a', 2], ['b', 14], ['a', 50]]).map((x) => x.join(' ')), ['a 44.75 60.5', 'b 12.25 30.5']) && same(runs([['a', 2]], [[1.5, 2.2]]), []), [runs([['a', 2], ['b', 14], ['a', 50]]), runs([['a', 2]], [[1.5, 2.2]])]);
  check('... from its first word on, though its title was first seen later', same(runs([['a', 7]]), [['a', 0.75, 10.5]]), runs([['a', 7]]));
  check('... only in what is left', same(runs([['a', 2], ['b', 14]], talked, [[12.5, 30]]), [['b', 12.25, 30.5]]), runs([['a', 2], ['b', 14]], talked, [[12.5, 30]]));

  // Three at a time of seven, each half done for a while: how far it is; and one that is given up.
  const some = [1, 2, 3, 4, 5, 6, 7], shares = [];
  let now = 0, most = 0;
  const wait = (ms) => new Promise((ok) => { r.w('setTimeout')(ok, ms); });
  const each = async (turn) => r.w('voiceEach')(turn, some, async (x, part) => { most = Math.max(most, ++now); await wait(10); part(0.5); shares.push(+r.w('vimp').at.toFixed(3)); await wait(10 * x); now--; }).then(() => 'done', (e) => e.message);
  Object.assign(r.w('vimp'), { of: 7, at: 0 });
  let going = each(r.w('vimp').turn);
  await r.pc.run(1000);
  check('several at a time, and how far it is, halves too', await going === 'done' && most === 3 && r.w('vimp').at === 1 && r.w('voiceImportCount()') === '7 of 7' && same(shares.slice(0, 3), [0.071, 0.143, 0.214]), [most, shares, r.w('vimp').at]);
  r.w('vimp').at = 0.55;
  check('... said in whole ones', r.w('voiceImportCount()') === '3 of 7', r.w('voiceImportCount()'));
  shares.length = 0;
  going = each(r.w('vimp').turn);
  await r.pc.run(15);
  r.w('vimp').turn++;
  const at = r.w('vimp').at;
  await r.pc.run(1000);
  check('... given up: no more is begun, and it says so', await going === 'given up' && shares.length === 3 && r.w('vimp').at === at, [shares, r.w('vimp').at, at]);

  const pc = desk({ memories: MEM, sounds: { 'zelda-1': { length: 10 }, 'zelda-2': { length: 5, broken: true } }, feed: 0 }), w = pc.open(), lasts = ['zelda-1', 'zelda-2'].map((id) => w('voiceLasts')(`/x?id=${id}`).then((x) => x, (e) => e.message));
  await pc.run(500);
  check('how long the window says a file is, or that it cannot play it', same(await Promise.all(lasts), [10, 'play']), await Promise.all(lasts));
  const grey = w0('voiceGrey')({ width: 2, height: 2, getContext: () => ({ getImageData: (...at) => ({ data: at.join() === '0,0,2,2' ? [255, 255, 255, 255, 0, 0, 0, 255, 255, 0, 0, 255, 0, 255, 0, 255] : [] }) }) });
  check('a picture as it is sent: a byte a pixel, how light it is', grey.width === 2 && grey.height === 2 && same([...grey.bytes], [255, 0, 76, 149]), grey);
}

// ---- the list: sound files

async function list() {
  const memories = [...Array(6).keys()].map((k) => M('Zelda', k + 1, [{ found: 5 }, {}, { sound: 1 }, { sound: 1 }, {}, {}][k])).concat(M('Rauru', 1), M('Kohga', 1)), broken = { 'zelda-3.mp3': { broken: true } };
  let r = await review({ memories, files: broken, items: [named('zelda-1'), { name: 'a b.mp3', id: 'zelda-2', how: 'title' }, { name: 'c.mp3' }, named('zelda-3'), named('zelda-4', { name: 'z/Zelda 4.mp3' })] });
  check('ticked: the sure ones that play', said(r.take()) === '0:zelda-1 4:zelda-4', r.take());
  check('... each with what was read of it', r.take()[0].long === 5 && /^\d{72}$/.test(r.take()[0].shape) && spans(r.take()[0].talk, [[0.5, 4.5]], 0.05) && !('from' in r.take()[0]), r.take()[0]);
  check('... the others\' boxes are not', (r.html().match(/data-vitake checked/g) || []).length === 2 && (r.html().match(/data-vitake/g) || []).length === 5, r.html().match(/data-vitake[^>]*/g));
  check('... and how many are left without one', r.html().includes('<summary>5 memories still without a sound</summary>'), r.html().match(/<summary>[^<]*/g));
  check('the page: two matched, three to check, the broken one said to be', /To check <small>3/.test(r.html()) && /Matched <small>2/.test(r.html()) && r.html().includes('cannot be played here') && r.html().includes('Add 2 sounds'));
  check('a file for one that has a sound: that it takes its place is said, but not of the broken one', (r.html().match(/takes the place of the one you have/g) || []).length === 1 && r.html().includes('1 takes the place of the sound you have.'), r.html().match(/take[^<]*/g));
  // (of many files one connection or another comes to nothing: each is asked for on its own, and is no file that cannot be played)
  const many = [...Array(6).keys()].map((k) => named(`zelda-${k + 1}`)), r2 = await review({ memories, items: many, files: { 'zelda-1.mp3': { ...PLAIN, lost: 1 }, 'zelda-5.mp3': { ...PLAIN, lost: 1 }, 'zelda-6.mp3': { broken: true } }, ms: 3000 });
  check('files whose connection came to nothing once: read all the same; the broken one is not', said(r2.take()) === '0:zelda-1 1:zelda-2 2:zelda-3 3:zelda-4 4:zelda-5' && (r2.html().match(/cannot be played here/g) || []).length === 1, [said(r2.take()), r2.w('vimp').rows.map((x) => x.bad)]);
  check('no title of one not found is given away, but where the file\'s own name says it', !/Secret Zelda [3456]/.test(r.html()) && !/Secret (Rauru|Kohga)/.test(r.html()) && r.html().includes('Secret Zelda 1') && r.html().includes('Secret Zelda 2'), (r.html().match(/Secret \w+ \d/g) || []).join());
  await r.change({ vititles: '' }, { checked: true });
  check('... unless the player asks for them', /Secret Zelda 5/.test(r.html()) && /Secret Rauru 1/.test(r.html()));

  await r.change({ vitake: '' }, { checked: false }, { vifile: '0' });
  check('one unticked', said(r.take()) === '4:zelda-4', r.take());
  r.body.scrollTop = 321;
  await r.change({ viid: '' }, { value: 'zelda 005' }, { vifile: '2' });
  check('one put right by hand: ticked with it, and the page stays where it was', said(r.take()) === '2:zelda-5 4:zelda-4' && r.body.scrollTop === 321, [r.take(), r.body.scrollTop]);
  await r.change({ viid: '' }, { value: 'Zelda 4' }, { vifile: '2' });
  check('... given a memory another file has: that one lets it go', said(r.take()) === '2:zelda-4', r.take());
  await r.change({ viid: '' }, { value: 'nonsense' }, { vifile: '2' });
  check('... a name there is none of: said, and not taken', r.take().length === 0 && r.html().includes('There is no memory of that name'), r.take());
  await r.change({ viid: '' }, { value: 'Master Kohga 1' }, { vifile: '2' });
  await r.click({ vi: 'keep' });
  const kept = r.of('keep', 'part', 'cancel');
  check('what is agreed to is what is sent: a file as it is, nothing cut', kept.length === 2 && kept[0][0] === 'keep' && kept[0][1].n === 3 && said(kept[0][1].take) === '2:kohga-1' && kept[1][0] === 'cancel', kept);
  check('... and the page goes back, saying what was added', r.w('voiceImporting()') === false && r.html().includes('1 sound added.'), r.html().slice(0, 300));

  // A file being tried goes silent as the page goes to another step.
  for (const act of ['again', 'back']) {
    r = await review({ memories, items: [named('zelda-1')] });
    const hushed = [];
    r.w('globalThis').hushed = hushed;
    r.w('vimpAudio.pause = () => { hushed.push(1); }');
    await r.click({ vi: act });
    check(`a file being tried, then "${act}": silent`, hushed.length > 0 && r.w('vimp').step !== 'review' || act === 'back' && hushed.length > 0 && !r.w('vimp').open, [hushed, r.w('vimp').step]);
  }

  // The sounds taken out again, and that refused (the app's file held by another program).
  for (const ok of [true, false]) {
    const closed = [];
    r = await review({ memories, server: { remove: () => (ok ? { ok, removed: 2 } : { ok, error: 'it is held' }) } });
    r.w('globalThis').closed = closed;
    r.w('voiceClose = () => { closed.push(1); }');
    r.w('vnow = { id: "zelda-3", on: true }');
    r.w('vimp').step = 'choose';
    await r.click({ vi: 'remove' });
    const asks = r.html().includes('Yes, take them out');
    await r.click({ vi: 'removeyes' });                                  // (it asks the server for the list again, which takes its time)
    check(ok ? 'all sounds taken out: asked first, then done and said, and what plays stops' : '... refused: why is said, and it plays on', asks && closed.length === (ok ? 1 : 0) && r.html().includes(ok ? 'The sounds are out of the app.' : 'That did not work: it is held'), [asks, closed, r.html().slice(0, 300)]);
  }

  // One that has words with its sound: a new sound without any takes them away where the server keeps none of them, and that is said.
  const spoken = memories.map((m) => (m.id === 'zelda-4' ? { ...m, words: 1 } : m)), go = /takes the place of the one you have, and its words go/;
  r = await review({ memories: spoken, items: [named('zelda-3'), named('zelda-4')], server: { check: () => ({ ok: true, words: {} }) } });
  check('a new sound for one that has words: that they go with the old one', go.test(r.html()) && r.html().match(/words go/g).length === 1 && r.html().includes('They take the place of the sounds you have.') && r.html().includes('No words came with them.'), r.html().match(/take[^<]*/g));
  r = await review({ memories: spoken, items: [named('zelda-4', { text: true })] });
  check('... not where it brings its own', !go.test(r.html()) && r.html().includes('takes the place'));
  r = await review({ memories: spoken, items: [named('zelda-4')], look: { words: ['zelda-4'] }, server: { check: () => ({ ok: true, words: { 'zelda-4': { text: 'from another text', exact: null } } }) } });
  check('... beside it or in another text', !go.test(r.html()) && r.html().includes('takes the place') && r.html().includes('with its words') && !r.html().includes('other memor'), r.html().match(/take[^<]*/g));

  const is = (s) => (r.w('voiceNamed')(s) || {}).id || null;
  const names = { 'Zelda 3': 'zelda-3', ' ZELDA 003 ': 'zelda-3', 'zelda3': 'zelda-3', 'Kohga 1': 'kohga-1', 'master kohga 001': 'kohga-1', 'Zelda 003 · Secret Zelda 3': 'zelda-3', 'secret rauru 1': 'rauru-1', 'Secret, Rauru: 1': 'rauru-1', 'Zelda 99': null, '3': null, '': null, 'Link 3': null };
  const wrong = Object.entries(names).filter(([s, id]) => is(s) !== id).map(([s]) => [s, is(s)]);
  check('what can be written there: a narrator and a number, or a title', !wrong.length, wrong);

  // A set whose names say nothing, nor do their sounds; and one in which some are known by their sound.
  const set = [...Array(6).keys()].map((k) => ({ name: `track ${k + 1}.mp3` })), order = { who: ['Zelda'], ids: { 0: 'zelda-1', 1: 'zelda-2', 2: 'zelda-3', 3: 'zelda-4', 4: 'zelda-5', 5: 'zelda-6' } };
  r = await review({ memories, items: set, look: { order } });
  check('a full set without names: asked, nothing ticked', r.take().length === 0 && r.html().includes('Take them in this order') && r.html().includes('“track 1.mp3” would be Zelda 001 and “track 6.mp3” would be Zelda 006'), r.html().slice(0, 700));
  await r.click({ vi: 'order' });
  check('... agreed to: each in its order, and the question gone', said(r.take()) === '0:zelda-1 1:zelda-2 2:zelda-3 3:zelda-4 4:zelda-5 5:zelda-6' && !r.html().includes('Take them in this order') && /Matched <small>6/.test(r.html()), r.take());
  r = await review({ memories, items: set, look: { order }, files: { 'track 2.mp3': { ...PLAIN, found: [{ id: 'zelda-5', from: 0.5, to: 4.5, like: 0.95, sure: true }] } } });
  check('... where the sound of one says which it is, nobody is asked for the order', !r.html().includes('Take them in this order') && said(r.take()) === '1:zelda-5', [said(r.take()), r.html().slice(0, 300)]);
  // (one that sounds a little like a memory, and much longer than that: what it is then is not said by its sound, nor cut to it)
  const little = { levels: flat([[2, 0], [20, 0.3], [20, 0]]), found: [{ id: 'zelda-5', from: 2, to: 12, like: 0.75, sure: false }] };
  r = await review({ memories, items: set.map((x) => ({ ...x, text: true })), look: { order }, files: { 'track 2.mp3': little } });
  check('... where one only sounds a little like a memory: asked all the same', r.html().includes('Take them in this order') && !r.take().length, r.html().slice(0, 300));
  await r.click({ vi: 'order' });
  check('... and taken so, all of it, with the texts beside them looked at', said(r.take()) === '0:zelda-1 1:zelda-2 2:zelda-3 3:zelda-4 4:zelda-5 5:zelda-6' && !r.take().some((x) => 'from' in x) && r.take()[1].long === 42
    && same(r.of('check').at(-1)[1].rows.map((x) => x.id), ['zelda-1', 'zelda-2', 'zelda-3', 'zelda-4', 'zelda-5', 'zelda-6']) && r.html().includes('The words of all of them are right to the letter.') && !r.html().includes('known by its sound'), [r.take()[1], r.of('check')]);
}

// ---- which memory a file is: by its sound, by its name

async function which() {
  const at = (id, sure = true, like = sure ? 0.95 : 0.75, more = {}) => ({ ...PLAIN, found: [{ id, from: 0.5, to: 4.5, like, sure, again: false, ...more }] });
  const files = { 'one.mp3': at('zelda-2'), 'zelda-1.mp3': at('zelda-3'), 'zelda-4.mp3': at('rauru-1', false), 'zelda-5.mp3': at('zelda-5', false), 'perhaps.mp3': at('zelda-6', false), 'nothing.mp3': PLAIN };
  let r = await review({ files, items: [{ name: 'one.mp3' }, named('zelda-1'), named('zelda-4'), named('zelda-5'), { name: 'perhaps.mp3' }, { name: 'nothing.mp3' }] });
  const row = (i) => r.html().split('data-vifile="').find((x) => x.startsWith(`${i}"`)) || '';
  check('known by its sound, whatever its name is, or where its name says another', said(r.take()) === '0:zelda-2 1:zelda-3 2:zelda-4 3:zelda-5' && row(0).includes('known by its sound') && row(1).includes('Its name says Zelda 001, but this is what it sounds like.'), [said(r.take()), row(1)]);
  check('... one that only might sound like another: by its name; like its own: by its sound', !row(2).includes('known by') && row(3).includes('known by its sound'), [row(2), row(3)]);
  check('... and without a name: asked', row(4).includes('It sounds a little like this one. Is it?') && row(4).includes('value="Zelda 006') && row(5).includes('Which one is it?') && /To check <small>2/.test(r.html()), [row(4), row(5)]);
  check('what was sent of them: how loud each is, all at once', r.of('match').length === 1 && r.of('match')[0][1].n === 3 && Object.values(r.of('match')[0][1].levels).every((x) => Buffer.from(x, 'base64').length === 250), r.of('match').length);
  await r.change({ vitake: '' }, { checked: true }, { vifile: '4' });
  check('... ticked: taken', said(r.take()).endsWith('4:zelda-6'));

  // One memory, several files: the one whose sound is surely it, then a sure name; with words before one without; the more alike.
  r = await review({ files: { 'b.mp3': at('zelda-1', true, 0.9), 'c.mp3': at('zelda-1', true, 0.97), 'd.mp3': at('zelda-2', true, 0.9), 'e.mp3': at('zelda-2', true, 0.97) },
    items: [named('zelda-1', { text: true }), { name: 'b.mp3' }, { name: 'c.mp3' }, { name: 'd.mp3', text: true }, { name: 'e.mp3' }, named('zelda-3', { name: 'x/Zelda 3.mp3' }), { name: 'f.mp3', id: 'zelda-3', how: 'title' }] });
  check('several files of one memory: one is taken, and of the others it is said', said(r.take()) === '2:zelda-1 3:zelda-2 5:zelda-3' && (r.html().match(/The same memory as c\.mp3/g) || []).length === 2 && r.html().includes('The same memory as d.mp3') && r.html().includes('The same memory as Zelda 3.mp3'), [said(r.take()), r.html().match(/The same memory[^<]*/g)]);
  const two = [named('zelda-1', { name: 'a/Zelda 1.mp3' }), { name: 'b/Zelda 1.mp3', twice: 'zelda-1', note: 'The same memory as Zelda 1.mp3' }], got = [];
  for (const found of [at('zelda-1'), at('zelda-1', false), PLAIN]) {
    r = await review({ items: two, files: { 'b/Zelda 1.mp3': found } });
    got.push(`${said(r.take())} ${(r.html().match(/The same memory as Zelda 1\.mp3/g) || []).length}`);
  }
  check('two of one name: the one that sounds like it, surely or a little; else the first', same(got, ['1:zelda-1 1', '1:zelda-1 1', '0:zelda-1 1']), got);

  // A sound file with much more in it than its memory is cut; one with a little more is left as it is.
  const long = (secs) => ({ levels: flat([[2, 0], [20, 0.3], [secs - 22, 0]]), found: [{ id: 'zelda-1', from: 2, to: 22, like: 0.95, sure: true, again: false }] });
  r = await review({ files: { 'a.mp3': long(29), 'b.mp3': { ...long(40), found: [{ ...long(40).found[0], id: 'zelda-2' }] } }, items: [{ name: 'a.mp3' }, { name: 'b.mp3' }] });
  let t = r.take();
  check('a file with more in it than the memory: only that is taken, where it is much more', said(t) === '0:zelda-1 1:zelda-2' && !('from' in t[0]) && t[0].long === 29 && parted(t.slice(1)) === 'zelda-2 1.75 22.5' && near(t[1].long, 20.75, 0.001) && near(t[1].talk[0][0], 0.25, 0.06), t);
  await r.click({ vi: 'keep' });
  check('... cut out here, and sent before what is agreed to', same(r.of('part', 'keep').map(([k, p, b]) => [k, p.id, p.end, b]), [['part', 'zelda-2', '.m4a', [1, 0, 26.5]], ['keep', undefined, undefined, undefined]]) && r.open.now === 0, [r.of('part'), r.open]);
  check('... with four seconds more on both sides, where the recording has them: where the memory begins in that is told', same(r.of('keep')[0][1].take.map((x) => [x.id, x.from, x.to, x.lead]), [['zelda-1', undefined, undefined, undefined], ['zelda-2', 1.75, 22.5, 1.75]]), r.of('keep')[0][1].take.map((x) => [x.id, x.from, x.to, x.lead]));

  // Very many at once: in rounds of two hours of sound; texts in lots of forty.
  const many = [...Array(60).keys()].map((k) => M('Zelda', k + 1)), hour = { levels: Array(50 * 350).fill(0.2) };
  r = await review({ memories: many, files: Object.fromEntries(many.map((m) => [`${m.id}.mp3`, hour])), items: many.map((m) => named(m.id, { text: true })) });
  const sizes = r.of('match').map(([, b]) => Object.keys(b.levels).length);
  check('many: their sounds asked for in rounds of two hours, their texts in lots', sizes.join() === '20,20,20' && r.of('check').map(([, b]) => b.rows.length).join() === '40,20' && r.html().includes('All 60 memories found'), [sizes, r.of('check').map(([, b]) => b.rows.length)]);
}

// ---- long recordings

async function long() {
  // Six memories of Zelda told in one recording of 7 minutes: 60 s each with breaths of 0.4 s, 3 s between them.
  const memories = [...Array(6).keys()].map((k) => M('Zelda', k + 1)).concat([1, 2, 3, 4].map((n) => M('Rauru', n)), M('Kohga', 1), M('Kohga', 2));
  // (each with its breaths at places of its own: told alike they would be one memory many times over)
  const tell = (n, gap = 3, secs = 66) => [...Array(n).keys()].flatMap((k) => [[secs * (0.2 + k % 5 / 10), 0.3], [0.4, 0], [secs / 5, 0.25], [0.4, 0], [secs * (0.6 - k % 5 / 10), 0.3], [gap, 0]]);
  const read = (parts) => ({ levels: levels(parts) }), six = read(tell(6)), zelda = { name: 'Zelda memories.mp3', who: 'Zelda' };
  let r = await review({ memories, items: [zelda], files: { 'Zelda memories.mp3': six } });
  check('a recording of all of a narrator in which none is known by its sound: offered cut at its pauses, not taken by itself', r.take().length === 0 && r.html().includes('falls into 6 parts') && r.html().includes('Zelda has memories'), r.html().slice(0, 500));
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  let t = r.take();
  check('... agreed to: six memories, each from its first word to its last', said(t) === '0:zelda-1 0:zelda-2 0:zelda-3 0:zelda-4 0:zelda-5 0:zelda-6' && t.every((p, k) => near(p.from, Math.max(0, k * 69.8 - 0.25), 0.1) && near(p.to, k * 69.8 + 66.8 + 0.5, 0.1) && near(p.long, p.to - p.from, 0.001)), t.map((p) => [p.from, p.to]));
  check('... its shape and its words\' times counted from its own start', t.every((p) => p.shape.length === 72 && p.talk.length === 3 && near(p.talk[0][0], p.from ? 0.25 : 0, 0.05) && near(p.talk[2][1], p.from ? 67.13 : 66.84, 0.05)), t[1].talk);

  // A place in it that sounds a little like some memory, as one does now and then in an hour of speech, settles nothing.
  const guess = [{ id: 'rauru-2', from: 100, to: 112, like: 0.75, sure: false, again: false }];
  r = await review({ memories, items: [zelda], files: { 'Zelda memories.mp3': { ...six, found: guess } } });
  check('... with a place in it that sounds a little like a memory: the same', r.html().includes('falls into 6 parts') && !r.take().length && !r.html().includes('data-vipart') && !/data-vicutit checked/.test(r.html()), r.html().slice(0, 500));
  r = await review({ memories, items: [zelda], files: { 'Zelda memories.mp3': { ...read(tell(5, 3, 120)), found: guess } } });
  check('... and where its pauses say nothing either: that is said, and the place asked about', r.html().includes('no memory is surely in it.') && !/\b0 memor/.test(r.html()) && r.html().includes('This one sounds a little like a memory. Hear it, and tick it if it is right:') && !r.take().length, r.html().slice(0, 500));
  await r.change({ vipart: '0' }, { checked: true }, { vicut: '0' });
  check('... ticked: taken', said(r.take()) === '0:rauru-2', r.take());
  r = await review({ memories, items: [named('zelda-6')], files: { 'zelda-6.mp3': { ...read([[100, 0.3]]), found: [...guess, { ...guess[0], id: 'zelda-1', from: 10, to: 30 }].map((f) => ({ ...f, from: f.from / 2, to: f.to / 2 })) } } });
  check('... two such places in a file whose name says which one it is: that one', said(r.take()) === '0:zelda-6' && !('from' in r.take()[0]) && !r.html().includes('known by its sound'), r.html().slice(0, 500));
  const pairOf = (sure, ids, name = 'a.mp3') => ({ memories, items: [name === 'a.mp3' ? { name } : named(name)], files: { [name === 'a.mp3' ? name : `${name}.mp3`]: { levels: flat([[2, 0], [20, 0.3], [3, 0], [15, 0.3], [3, 0], [6, 0.3], [2, 0]]), found: ids.map((id, k) => ({ id, from: 2 + 23 * k, to: 22 + 18 * k, like: sure ? 0.95 : 0.75, sure, again: false })) } } });
  r = await review(pairOf(false, ['rauru-2', 'zelda-6'], 'zelda-6'));
  check('... the second of which sounds like that one: known by its sound, and cut to it, as there is much more in the file', parted(r.take()) === 'zelda-6 24.75 40.5' && r.html().includes('known by its sound'), [r.take(), r.html().slice(-900)]);
  r = await review(pairOf(false, ['rauru-2', 'zelda-6']));
  check('... in a file whose name says nothing: asked about both', !r.take().length && r.html().includes('These sound a little like a memory. Hear them, and tick those that are right:'), r.html().slice(0, 500));
  r = await review(pairOf(true, ['zelda-1', 'zelda-2'], 'zelda-6'));
  check('two that are surely in a file with the name of a third: cut out of it', parted(r.take()) === 'zelda-1 1.75 22.5, zelda-2 24.75 40.5', parted(r.take()));
  r = await review({ ...pairOf(true, ['zelda-1', 'zelda-2']), one: 'zelda-2' });
  check('... one of them asked for from its row: that one', parted(r.of('keep')[0][1].take) === 'zelda-2 24.75 40.5', r.html().slice(0, 300));

  const near_ = { levels: flat([[0.1, 0], [30, 0.3], [0.6, 0], [8.9, 0.3], [0.1, 0]]), found: [['zelda-2', 0.1, 30.1], ['zelda-3', 30.7, 39.6]].map(([id, from, to]) => ({ id, from, to, like: 0.95, sure: true, again: false })) };
  r = await review({ memories, one: 'zelda-2', items: [{ name: 'a.mp3' }], files: { 'a.mp3': near_ } });
  check('... with a short one right behind it: without that', parted(r.of('keep')[0][1].take) === 'zelda-2 0 30.4', parted(r.of('keep')[0][1].take));

  // Beside it a file of its own for two of them, and a second recording of all: each memory gets one sound.
  r = await review({ memories, items: [zelda, named('zelda-2'), named('zelda-5'), { name: 'Zelda again.mp3', who: 'Zelda' }], files: { 'Zelda memories.mp3': six, 'Zelda again.mp3': six } });
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '3' });
  check('with files of their own for some: those, and the others from the first recording', said(r.take()) === '1:zelda-2 2:zelda-5 0:zelda-1 0:zelda-3 0:zelda-4 0:zelda-6', said(r.take()));
  check('... as many as the button says, and the page tells', r.html().includes('Add 6 sounds') && r.html().includes('2 of them have a file of their own'), r.html().match(/Add \d+ sounds?|\d+ of them[^<]*/g));

  r = await review({ memories, items: [{ name: 'Zelda 2-4.mp3', who: 'Zelda', span: [2, 4] }], files: { 'Zelda 2-4.mp3': read(tell(3, 2, 6)) } });
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  check('one whose name says which it holds, however short', said(r.take()) === '0:zelda-2 0:zelda-3 0:zelda-4', r.take().map((p) => p.id));

  const all = (parts, memories_ = memories) => review({ memories: memories_, items: [{ name: 'all of it.mp3' }], files: { 'all of it.mp3': read(parts) } });
  r = await all(tell(4, 3, 120));
  check('one that says nothing: told by its number of parts', r.html().includes('falls into 4 parts') && r.html().includes('Rauru has memories'), r.html().slice(0, 400));
  r = await all(tell(5, 3, 120));
  check('... as many as nobody has: not cut, and said', !r.html().includes('falls into') && r.html().includes('no memory was found in it by its sound') && r.html().includes('cannot be cut by itself') && r.take().length === 0, r.html().slice(0, 400));
  r = await all(tell(4, 3, 120), memories.concat(M('Kohga', 3), M('Kohga', 4)));
  check('... as many as two narrators have: which is not for the app to say', !r.html().includes('falls into') && r.take().length === 0);
  // All twelve in one, put together with a second of nothing between them, and in each a pause that is longer than that. Zelda 4 is in
  // it twice.
  const whole = [...Array(12).keys()].flatMap((k) => { const one = [[6 + k, 0.3], [1.3, 0], [26 - 2 * k, 0.25], [1 + k % 3, 0.3], [1, 0, NONE]]; return k === 3 ? [...one, ...one] : one; });
  r = await all(whole);
  check('one of them all, by the silence between them, with one there twice: as many as there are', r.html().includes('falls into 12 parts at its pauses, as many as there are memories. One of them is in it twice in a row, and taken once.'), r.html().slice(0, 600));
  check('... each number its own part', [...r.html().matchAll(/data-k="(\d+)" class="" title="([A-Za-z ]+ \d+)/g)].map((m) => `${m[1]} ${m[2]}`).join() === memories.map((v, k) => `${k} ${{ Zelda: 'Zelda', Rauru: 'Rauru', Kohga: 'Master Kohga' }[v.who]} ${String(v.no).padStart(3, '0')}`).join(), r.html().match(/data-k="\d+"[^>]*/g));
  check('... its parts under their narrators, each by its number', /<h4>Zelda<\/h4><div class="vicuts">(<button[^>]*>[1-6]<\/button>){6}<\/div><h4>Rauru<\/h4><div class="vicuts">(<button[^>]*>[1-4]<\/button>){4}<\/div><h4>Master Kohga<\/h4>/.test(r.html()), r.html().slice(300, 1500));
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  t = r.take();
  const starts = whole.reduce((n, [s]) => [...n, n.at(-1) + s], [0]).filter((_, k) => k % 5 === 0);
  check('... each cut out where it is: the ones after the repeat too', t.length === 12 && t.every((p, k) => near(p.from, Math.max(0, starts[k > 3 ? k + 1 : k] - 0.25), 0.1)) && said(t) === memories.map((v) => `0:${v.id}`).join(' '), t.map((p) => [p.id, p.from]));
  const told_ = (r_) => JSON.stringify(r_.of('heard')[0][1]), log = (more, one) => JSON.stringify({ files: 1, sure: 0, sound: 0, broken: 0, words: 0, exact: 0, wrong: 0, ...more, long: [{ secs: 0, film: 0, shows: '', lang: '', by: 'pauses', talk: 0, silent: 0, parts: 0, twice: 0, ...one }] });
  check('... and the log is told what was made of it', r.of('heard').length === 1 && told_(r) === log({}, { secs: Math.round(starts.at(-1)), talk: 26, silent: 12, parts: 12, twice: 1 }), r.of('heard'));
  r = await all([...whole.slice(0, 15), ...whole.slice(15, 20), ...whole.slice(15)]);
  check('... three times: said so', r.html().includes('falls into 12 parts at its pauses, as many as there are memories. 2 more are the one before them again, and left out.') && r.of('heard')[0][1].long[0].twice === 2, r.html().slice(0, 500));
  r = await review({ memories, items: [{ name: 'all.mp3' }, named('zelda-1'), { name: 'b.mp3' }], files: { 'all.mp3': read(whole.slice(5)), 'b.mp3': { broken: true } } });
  check('... one short of them: not cut, and how many it has is said', !r.html().includes('falls into') && r.html().includes('(it has 12 with silence between them), so it cannot be cut by itself'), r.html().slice(0, 500));
  check('... and told so', told_(r) === log({ files: 3, sure: 1, broken: 1 }, { secs: Math.round(starts.at(-1) - starts[1]), by: '', talk: 24, silent: 11 }), r.of('heard'));
  // Four with a second of nothing between them, and five pauses of two seconds inside them: by the silence four, by the pauses' length six.
  const four = [[100, 0.3], [2, 0], [20, 0.2], [2, 0], [30, 0.3], [1, 0, NONE], [60, 0.2], [2, 0], [30, 0.3], [1, 0, NONE], [90, 0.3], [2, 0], [40, 0.2], [1, 0, NONE], [50, 0.3], [2, 0], [20, 0.2]];
  r = await all(four);
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  check('silence between them says more than how long the pauses are', said(r.take()) === '0:rauru-1 0:rauru-2 0:rauru-3 0:rauru-4' && near(r.take()[1].from, 154.75, 0.1) && !r.html().includes('<h4>') && !r.html().includes('twice'), [r.take().map((p) => [p.id, p.from]), r.html().slice(0, 400)]);
  r = await all(four, memories.concat(M('Kohga', 3), M('Kohga', 4)));
  check('... and where it leaves two narrators, the pauses do not settle it', !r.html().includes('falls into') && r.html().includes('(it has 4 with silence between them)'), r.html().slice(0, 400));
  r = await review({ memories, items: [named('zelda-3')], files: { 'zelda-3.mp3': six } });
  check('a long one that is surely one memory by its name is left whole', said(r.take()) === '0:zelda-3' && !r.html().includes('falls into') && near(r.take()[0].to - r.take()[0].from, six.levels.length * 0.02, 0.001), r.take().map((x) => [x.id, x.from, x.to]));

  // One in which memories are known by their sound: taken by itself, whatever its pauses are.
  const sounds = told([{ id: 'rauru-3', secs: 20 }, { id: 'zelda-2', secs: 15 }, { id: 'zelda-6', secs: 9, sure: false, like: 0.75 }, { id: 'zelda-1', secs: 30 }, { id: 'zelda-1', secs: 30, like: 0.99 }]);
  r = await review({ memories, items: [zelda], files: { 'Zelda memories.mp3': sounds } });
  check('one whose memories are known by their sound: cut and taken at once; what only might be one is asked', parted(r.take()) === 'rauru-3 1.75 22.5, zelda-2 24.75 40.5, zelda-1 87.75 118.5' && r.html().includes('3 memories, known by their sound. One of them is in it twice, and taken once.')
    && r.html().includes('This one sounds a little like a memory.') && /data-vipart="2"[^>]*><button[^>]*><i><\/i><\/button>Zelda 006 <small>at 0:42/.test(r.html()), [parted(r.take()), r.html().slice(0, 1800)]);
  await r.change({ vipart: '2' }, { checked: true, dataset: { vipart: '2' } }, { vicut: '0' });
  check('... ticked: that one too', said(r.take()) === '0:rauru-3 0:zelda-2 0:zelda-6 0:zelda-1', said(r.take()));
  await r.change({ vicutit: '' }, { checked: false }, { vicut: '0' });
  check('... or none of it', r.take().length === 0 && r.html().includes('disabled>Add</button>'), r.html().match(/<button class="btn gold"[^<]*/g));
  check('a recording without pictures: no picture asked for, nor its title', !r.of('title', 'picture').length && !r.html().includes('of a kind that cannot be read'));
}

// ---- a film: one video, one drop

const VIDEO = [{ id: 'zelda-1', secs: 20, texts: ['It was raining,', 'and I was at home.'] }, { id: 'zelda-2', secs: 15, like: 0.93 }, { id: 'zelda-2', secs: 15, like: 0.96 }, { id: 'rauru-1', secs: 10, right: false }, { id: 'kohga-1', secs: 30 }];
async function film() {
  const o = { items: [{ name: 'My video.mp4', film: true }], files: { 'My video.mp4': { ...told(VIDEO), film: 'avc' } } };
  let r = await review(o);
  check('one video of many: every memory in it once, where it is most like, with the silence around it', parted(r.take()) === 'zelda-1 1.75 22.5, zelda-2 42.75 58.5, rauru-1 60.75 71.5, kohga-1 73.75 104.5', parted(r.take()));
  check('... said in one line, with its numbers to press', r.html().includes('<b>4 memories found</b><p>The words of 3 are right to the letter. 1 is to be looked at, just below.</p>') && r.html().includes('“My video.mp4” (1:47): 4 memories, known by their sound. One of them is in it twice, and taken once. Press a number to hear it.')
    && /<button data-vi="part" data-k="2" class="look" title="Rauru 001 · 0:10">1<\/button>/.test(r.html()) && r.html().includes('Add 4 sounds'), r.html().slice(0, 900));
  const words = r.words();
  check('... its words read off the pictures, all that were shown one after another', words['zelda-1'].text === 'It was raining, and I was at home.' && words['zelda-1'].exact && words['kohga-1'].exact && words['rauru-1'].exact === false, words['zelda-1']);
  const pics = r.of('picture').map(([, p]) => p), of = (id) => pics.filter((p) => p.id === id);
  // (Zelda 1's text has two halves, and the pictures from the middle and the end both show the second)
  check('... no more pictures than it takes: one where one is enough, all of them where the words are not right, and only the last told to be', of('kohga-1').length === 1 && of('zelda-1').length === 3 && of('rauru-1').length === 3 && same(of('rauru-1').map((p) => !!p.last), [false, false, true]) && pics.every((p) => p.lang === 'en' && p.w === '5' && p.h === '1'), pics);
  check('... opened once for each step, and closed again but for the picture of the one to look at', r.open.now === 1 && r.open.all === 4, r.open);
  check('... and the log is told: numbers and kinds', same(r.of('heard')[0][1], { files: 1, sure: 0, sound: 0, broken: 0, words: 4, exact: 3, wrong: 0, long: [{ secs: 107, film: 1, shows: 'avc', lang: 'en', by: 'sound', talk: 0, silent: 0, parts: 4, twice: 1 }] }), r.of('heard')[0][1]);

  // Put right by hand.
  const pic = () => r.looks()[0].at.pic;
  check('the one to look at: with the last picture its words were read off, cut to where they stand', r.looks().length === 1 && pic() && same([pic().of.t, pic().width, pic().height, pic().at], [65, 3, 1, [1, 0, 3, 1, 0, 0, 3, 1]]), pic() && [pic().of.t, pic().width, pic().height, pic().at]);
  check('... with what helps to find it', r.html().includes('<p class="vfdoubts">It begins in the middle of a sentence') && r.html().includes('<p class="vfdoubts">It stops in the middle of a sentence'), r.html().slice(-1500));
  check('... and what to do', r.html().includes('Words to look at <small>1</small>') && r.html().includes('Put it right by the picture, or by ear, and check it again, or leave it as it is.') && r.html().includes('>words of rauru-1</textarea>'));
  const n = r.of('picture').length, steps = [];
  for (const by of ['-1', '1', '1', '1', '-1']) { await r.click({ vi: 'step', by }, { vilook: 'rauru-1' }); steps.push(pic().of.t); }
  check('... the pictures before and after it, no farther than the first and the last, and nothing is read again', same(steps, [65, 70, 71.15, 71.15, 70]) && r.of('picture').length === n, steps);
  await r.click({ vi: 'hear' }, { vilook: 'rauru-1' });
  check('... and its sound', same(r.blobs.map((b) => b.bytes), [[0, 60.75, 71.5]]) && r.w('vimpAudio').src === 'blob:1?id=part' && r.open.all === 4 && r.open.now === 1, [r.blobs, r.open]);
  await r.type('rauru-1', 'wrong');
  await r.click({ vi: 'check' }, { vilook: 'rauru-1' });
  check('written and checked: not yet', same(r.of('correct').map(([, b]) => b), [{ n: 3, id: 'rauru-1', text: 'wrong' }]) && r.html().includes('Not yet: something in it is still not as the memory has it.') && r.html().includes('>wrong</textarea>') && r.html().includes('1 is to be looked at'), r.of('correct'));
  await r.type('rauru-1', ' right ');
  r.w('voiceImportAgain()');
  check('... what is being written stays while the page is drawn again', r.html().includes('> right </textarea>') && r.of('correct').length === 1);
  const caret = [];
  r.doc.activeElement = { dataset: { viwords: '' }, selectionStart: 2, selectionEnd: 4, closest: () => ({ dataset: { vilook: 'rauru-1' } }) };
  r.doc.querySelector = (q) => (q === '[data-vilook="rauru-1"] textarea' ? { focus: () => caret.push('focus'), setSelectionRange: (...at) => caret.push(...at) } : null);
  r.w('voiceImportAgain()');
  check('... and the cursor in it', same(caret, ['focus', 2, 4]), caret);
  r.doc.activeElement = null;
  await r.click({ vi: 'check' }, { vilook: 'rauru-1' });
  check('... then it is: said there, where it stood, and in the line above', !r.html().includes('vfdoubts') && r.html().includes('Right to the letter now.') && r.html().includes('Words to look at <small>none left</small>') && r.html().includes('The words of all of them are right to the letter.') && !r.html().includes('data-vi="check"') && !/class="look"/.test(r.html()) && r.html().includes('readonly>right</textarea>'), r.html().slice(0, 1200));

  // Written, and added without having them checked: they are told to the server first.
  const p = await review(o);
  await p.type('rauru-1', 'right ');
  await p.click({ vi: 'keep' });
  check('put right and added at once: what was written is what is kept', same(p.of('correct').map(([, b]) => [b.id, b.text]), [['rauru-1', 'right ']]) && p.asked.findIndex(([k]) => k === 'correct') < p.asked.findIndex(([k]) => k === 'part') && p.of('keep').length === 1, p.asked.map(([k]) => k).filter((k) => !['title', 'picture'].includes(k)));
  const q = await review({ ...o, server: { ...o.server, correct: () => ({ ok: false, error: 'why it is' }) } });
  await q.type('rauru-1', 'right');
  await q.click({ vi: 'keep' });
  check('... which cannot be done: nothing is kept, and it stands there still', !q.of('keep').length && q.html().includes('Not added: why it is') && q.html().includes('>right</textarea>'), q.html().slice(0, 300));

  await r.click({ vi: 'keep' });
  const sent = r.of('part'), last = r.asked.filter(([k]) => k !== 'cancel').at(-1);
  check('agreed to: each cut out of the film, then the list', same(sent.map(([, p, b]) => [p.id, p.end, b]).sort(), [['kohga-1', '.m4a', [0, 69.75, 107]], ['rauru-1', '.m4a', [0, 56.75, 75.5]], ['zelda-1', '.m4a', [0, 0, 26.5]], ['zelda-2', '.m4a', [0, 38.75, 62.5]]]) && last[0] === 'keep' && last[1].take.length === 4 && r.open.now === 0, [sent, last && last[0], r.open]);
  check('... with where in the film each was', same(last[1].take.map((x) => [x.id, x.i, x.from, x.to]), [['zelda-1', 0, 1.75, 22.5], ['zelda-2', 0, 42.75, 58.5], ['rauru-1', 0, 60.75, 71.5], ['kohga-1', 0, 73.75, 104.5]]), last[1].take.map((x) => [x.id, x.from]));

  // What the page says it came to.
  for (const [res, says] of [[{ kept: 4, words: 4, exact: 4 }, '4 sounds added, words for 4, right to the letter.'], [{ kept: 4, words: 4, exact: 3 }, '4 sounds added, words for 4 (3 of them right to the letter).'], [{ kept: 1, words: 0, exact: 0 }, '1 sound added.'], [{ kept: 0, words: 2, exact: 0 }, 'Words for 2.'], [{ kept: 0, words: 0, exact: 0 }, 'Nothing was added.']]) {
    r = await review({ items: [named('zelda-1')], server: { keep: () => ({ ok: true, ...res }) } });
    await r.click({ vi: 'keep' });
    check(`kept: “${says}”`, r.html().includes(`<p class="vinote">${says}</p>`), r.html().slice(0, 200));
  }

  // ... and what is left to put right by hand.
  for (const [ids, says] of [[['zelda-1'], ' One has something to put right: “1 to put right”, below, shows it.'], [['zelda-1', 'zelda-2'], ' 2 have something to put right: “2 to put right”, below, shows them.']]) {
    r = await review({ memories: MEM.map((m) => ({ ...m })), items: [named('zelda-1'), named('zelda-2')], server: { keep: () => { for (const m of r.pc.memories) if (ids.includes(m.id)) Object.assign(m, { sound: 1, wrong: ['end'] }); return { ok: true, kept: 2, words: 0, exact: 0 }; } } });
    await r.click({ vi: 'keep' });
    check(`kept, with something wrong in ${ids.length}: said where to find ${ids.length > 1 ? 'them' : 'it'}`, r.html().includes(`<p class="vinote">2 sounds added.${says}</p>`), r.html().slice(0, 300));
  }

  // Many to look at: six at first.
  const eight = [1, 2, 3, 4, 5, 6, 7, 8].map((k) => ({ id: `zelda-${k}`, secs: 10, right: k === 8 }));
  r = await review({ memories: eight.map((x, k) => M('Zelda', k + 1)), items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told(eight), film: 'avc' } } });
  const count = () => (r.html().match(/data-vilook=/g) || []).length;
  check('seven to look at: six shown, then all', count() === 6 && r.html().includes('Show the other 1') && r.html().includes('<b>All 8 memories found</b><p>1 of') === false && r.html().includes('The words of 1 are right to the letter. 7 are to be looked at, just below.'), [count(), r.html().slice(0, 300)]);
  await r.click({ vi: 'all' });
  check('... asked for the others', count() === 7 && !r.html().includes('Show the other'));

  // Pictures that cannot be read: said once, with why.
  r = await review({ items: [{ name: 'a.mp4', film: true }, { name: 'b.mp4', film: true }], files: { 'a.mp4': { ...told(VIDEO.slice(0, 1)), film: 'hevc', blind: true }, 'b.mp4': { ...told([{ id: 'zelda-3', secs: 9 }]), film: 'av1', blind: true } } });
  check('films whose pictures cannot be seen here: known by their sound all the same, and why there are no words', said(r.take()) === '0:zelda-1 1:zelda-3' && r.html().includes('The pictures of 2 videos are of a kind that cannot be read here (hevc, av1), so no words could be read off them.') && r.html().includes('No words came with them.') && !r.of('title', 'picture').length, r.html().slice(0, 700));
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { broken: 'There is no sound in it.' } } });
  check('a film without sound: said as it is', r.html().includes('There is no sound in it.') && !r.take().length && r.open.now === 0, r.html().slice(0, 500));
}

// ---- the pictures of what the memories are about: cut out of the films once the list is agreed to

async function scenes() {
  const three = [{ id: 'zelda-1', secs: 20 }, { id: 'rauru-1', secs: 10 }, { id: 'kohga-1', secs: 30 }], items = [{ name: 'My video.mp4', film: true }];
  // (ten memories: where a film has so many, one look at each is enough)
  const ten = three.concat(['zelda-2', 'zelda-3', 'zelda-4', 'zelda-5', 'zelda-6', 'rauru-2', 'kohga-2'].map((id) => ({ id, secs: 6 }))), memories = MEM.concat(M('Kohga', 2));
  const run = async (more = {}, o = {}, list = ten) => { const r = await review({ items, memories, files: { 'My video.mp4': { ...told(list), film: 'avc', ...more } }, ...o }), before = r.of('page', 'scene', 'seen').length; if (o.photos) r.w('voice').photos = o.photos; await r.click({ vi: 'keep' }); await r.pc.run(3000); return Object.assign(r, { before }); };
  // (what was asked of the first three, told from 2, 25 and 38 s on, and taken from a quarter second before that)
  const at = (r, what) => r.of(what).filter(([, p]) => three.some((x) => x.id === p.id)).map(([, p, b]) => [p.id, what === 'page' ? ((b[1] << 24) + (b[2] << 16) + (b[3] << 8) + b[4]) / 100 : b.of && b.of[1]].join(' '));
  const seen = (r) => r.of('seen').map(([, x]) => x);
  let r = await run();
  check('a film\'s pictures: one of each memory, 1.3 s into it, and only once the list is agreed to', r.before === 0 && r.of('page').length === 10 && same(at(r, 'page').sort(), ['kohga-1 39.05', 'rauru-1 26.05', 'zelda-1 3.05']) && r.of('page').every(([, p]) => p.n === '3' && p.w === '5' && p.h === '1' && p.lang === 'en'), [r.before, r.of('page')]);
  check('... each cut out of the picture its page was seen in, a JPEG, sent before what is agreed to is kept', r.of('scene').length === 10 && same(at(r, 'scene').sort(), ['kohga-1 39.05', 'rauru-1 26.05', 'zelda-1 3.05']) && r.of('scene').every(([, p, b]) => p.n === '3' && b.type === 'image/jpeg' && b.how > 0.8)
    && r.asked.findLastIndex(([k]) => k === 'scene') < r.asked.findIndex(([k]) => k === 'keep') && r.asked.findLastIndex(([k]) => k === 'part') < r.asked.findIndex(([k]) => k === 'page'), r.asked.map(([k]) => k).join(' '));
  check('... and said, with everything shut again', r.html().includes('10 sounds added, 10 pictures.') && r.open.now === 0 && !r.w('vimp').open, [r.html().slice(0, 300), r.open]);
  { const own = await run({}, { photos: { set: 1 } });
    check('none is looked for where the app has its own of every memory', !own.of('page', 'scene', 'seen').length && own.of('keep').length === 1 && own.html().includes('10 sounds added.'), [own.asked.map(([k]) => k).join(' '), own.html().slice(0, 300)]); }
  check('... by the layout its film\'s pages have in common', r.cuts.length === 10 && r.cuts.every(([p, l]) => l.first === 331 && l.pitch === 36 && same(l.edge, [10, 336]) && same(p.edge, [10, 336])), r.cuts[0]);
  check('... and the log is told what came of it', same(seen(r), [{ memories: 10, films: 1, looks: 10, pages: 10, laid: 10, cut: 10, sent: 10, error: '', why: '' }]), seen(r));

  // Rauru's page is only there from two seconds on; Kohga's never.
  r = await run({ page: (id, t) => (id === 'kohga-1' || (id === 'rauru-1' && t < 27) ? null : { ...PAGE }) });
  // (55: where its words were read)
  check('one whose page is not there yet: looked for a little later; one that never shows it: added without', same(at(r, 'page').filter((x) => x.startsWith('rauru')), ['rauru-1 26.05', 'rauru-1 27.15']) && same(at(r, 'page').filter((x) => x.startsWith('kohga')), ['kohga-1 39.05', 'kohga-1 40.15', 'kohga-1 38.25', 'kohga-1 42.25', 'kohga-1 55'])
    && same(at(r, 'scene').sort(), ['rauru-1 27.15', 'zelda-1 3.05']) && said(r.of('keep')[0][1].take).startsWith('0:zelda-1 0:rauru-1 0:kohga-1 0:zelda-2') && r.html().includes('10 sounds added, 9 pictures.') && seen(r)[0].pages === 9 && seen(r)[0].looks === 15, [at(r, 'page'), at(r, 'scene'), r.html().slice(0, 300), seen(r)]);
  r = await run({ page: () => null });
  check('a film of another kind: no picture, and nothing is said of any', r.of('page').length === 50 && !r.of('scene').length && r.of('keep').length === 1 && r.html().includes('10 sounds added.') && seen(r)[0].pages === 0, [r.of('page').length, r.html().slice(0, 300)]);
  const twenty = Array.from({ length: 20 }, (_, k) => M('Zelda', k + 1)), long = twenty.map((v) => ({ id: v.id, secs: 6 })), who = (x) => new Set(x.of('page').map(([, p]) => p.id));
  r = await run({ page: () => null }, { memories: twenty }, long);
  check('... a longer one: left after a dozen of its memories (four are under way at once), and all are added', who(r).size >= 12 && who(r).size <= 15 && r.html().includes('20 sounds added.'), [...who(r)]);
  r = await run({ page: (id) => (['zelda-1', 'zelda-20'].includes(id) ? { ...PAGE } : null) }, { memories: twenty }, long);
  check('... not one in which a page was seen, however many show none', who(r).size === 20 && r.of('scene').length === 2, [who(r).size, r.of('scene').length]);
  // (a part of two seconds, as where a recording breaks off: not looked for in what comes after it)
  r = await run({ ...told([{ id: 'zelda-1', secs: 2 }, ...three.slice(1)]), page: () => null });
  const when = at(r, 'page').filter((x) => x.startsWith('zelda')).map((x) => +x.split(' ')[1]);
  check('... nowhere past a memory\'s own end', when.length >= 2 && when.every((t) => t < 4.6) && r.of('page').length > 8, at(r, 'page'));
  r = await run({ page: (id) => ({ ...PAGE, none: id === 'zelda-1' }) });
  check('... one scrolled too far over it: without', same(at(r, 'scene').sort(), ['kohga-1 39.05', 'rauru-1 26.05']) && r.of('keep').length === 1 && seen(r)[0].laid === 10 && seen(r)[0].cut === 9, [at(r, 'scene'), seen(r)]);

  // What goes wrong with one is that one's.
  r = await run({ damaged: (t) => t > 25 && t < 26.5 });
  check('a picture that is damaged there: another moment of it; the others as ever', same(at(r, 'scene').sort(), ['kohga-1 39.05', 'rauru-1 27.15', 'zelda-1 3.05']) && r.of('keep').length === 1 && seen(r)[0].error === 'Error' && seen(r)[0].why === 'damaged', [at(r, 'scene'), seen(r)]);
  r = await run({}, { server: { page: ({ id }) => (id === 'rauru-1' ? { ok: false, error: 'why' } : { ok: true, page: { ...PAGE } }), scene: ({ id }) => ({ ok: id !== 'kohga-1', error: 'the disk is full' }) } });
  check('... an answer that says no: so too', at(r, 'scene').length === 2 && r.of('keep').length === 1 && r.html().includes('10 sounds added') && seen(r)[0].cut === 9 && seen(r)[0].sent === 8, [at(r, 'scene'), r.html().slice(0, 300), seen(r)]);
  // (four of the ten are under way, and each asks four times)
  let asks = 0;
  r = await review({ items, memories, files: { 'My video.mp4': { ...told(ten), film: 'avc' } }, server: { page: () => { asks++; throw new (r.w('TypeError'))('Failed to fetch'); } } });
  r.body.fire('click', r.pc.on_({ vi: 'keep' }));
  await r.pc.run(9000);
  check('... the server gone for that: none is looked for any more, and the sounds are kept all the same', asks === 16 && !r.of('scene').length && r.of('keep').length === 1 && r.open.now === 0 && seen(r)[0].error === 'TypeError', [asks, r.of('keep').length, r.open, seen(r)]);

  // Given up while they are looked for: nothing is kept.
  r = await review({ items, files: { 'My video.mp4': { ...told(three), film: 'avc' } }, slow: 200, ms: 6000 });
  const going = r.click({ vi: 'keep' });
  for (let k = 0; k < 60 && !r.of('page').length; k++) await r.pc.run(50);
  await r.click({ vi: 'back' });
  await r.pc.run(3000);
  await going;
  check('given up meanwhile: nothing is kept, and the film is shut', r.of('page').length > 0 && !r.of('scene', 'keep', 'seen').length && r.of('cancel').length > 0 && r.open.now === 0, [r.asked.map(([k]) => k).slice(-8), r.open]);

  // No film, or none whose pictures can be read: none is asked for.
  r = await review({ items: [named('zelda-1')] });
  await r.click({ vi: 'keep' });
  const none = [r.of('page', 'seen').length];
  for (const look of [{ reads: false, latin: false }, { latin: false }]) {
    r = await run({}, { look });
    none.push(r.of('page', 'seen').length);
  }
  r = await run({ blind: true });
  none.push(r.of('page', 'seen').length);
  check('sounds without pictures, a kind that cannot be seen here, or no text recognition for them in this Windows: none is looked for', same(none, [0, 0, 0, 0]) && r.of('keep').length === 1, none);

  // A film of a few memories: where all of them are scrolled a little by then, only an earlier look says how far. The pictures are not taken from there:
  // a film may still blend in from the memory before.
  const began = { 'zelda-1': 1.75, 'rauru-1': 24.75, 'kohga-1': 37.75 }, up = (id, t) => (t - began[id] < 1 ? (id === 'kohga-1' ? 0.3 : 0) : 0.5);
  r = await run({ page: (id, t) => ({ ...PAGE, first: 331 - 36 * up(id, t) }) }, {}, three);
  check('a film of three: each looked at at all four moments, and what is not scrolled yet at the earliest of them says how far the others are', r.of('page').length >= 12 && r.cuts.length === 3 && r.cuts.every(([p, l]) => l.first === 331 && p.first === 313), [at(r, 'page'), r.cuts]);
  check('... each picture from after its first second', same(at(r, 'scene').sort(), ['kohga-1 39.05', 'rauru-1 26.05', 'zelda-1 3.05']), at(r, 'scene'));
  r = await run({ page: (id, t) => ({ ...PAGE, first: 331 - 36 * (id === 'zelda-1' && t < 4 ? 0.9 : 0) }) }, {}, three);
  check('... and of those the least scrolled one', at(r, 'scene').includes('zelda-1 4.15') && at(r, 'scene').includes('rauru-1 26.05'), at(r, 'scene'));

  // A film for each memory: one alone does not say either how far its page is scrolled.
  const single = (id, up_) => ({ levels: flat([[3, 0], [12, 0.3], [2, 0]]), film: 'avc', found: [{ id, from: 3, to: 15, like: 0.95, sure: true, again: false }], shows: [{ id, lang: 'en', from: 0, to: 17, texts: [`words of ${id}`], right: true }], page: (i, t) => ({ ...PAGE, first: 331 - 36 * up_(t) }) });
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': single('zelda-1', (t) => (t < 4 ? 0 : 1.5)) } });
  await r.click({ vi: 'keep' });
  await r.pc.run(3000);
  check('a film of one memory: looked at at each of the four moments, and the earliest says how far it is scrolled in the others', r.of('page').length >= 4 && r.cuts.length === 1 && r.cuts[0][0].first === 277 && r.cuts[0][1].first === 331 && near(r.of('scene')[0][2].of[1], 4.05, 0.3) && r.html().includes('1 sound added, one picture.'), [at(r, 'page'), r.cuts, at(r, 'scene'), r.html().slice(0, 200)]);
  // One known by its name alone, whose title cannot be read, all of the film its own, in which nobody speaks for nine seconds (its page comes with the voice).
  r = await review({ items: [{ ...named('zelda-1'), name: 'Zelda 1.mp4', film: true }], files: { 'Zelda 1.mp4': { levels: flat([[9, 0], [12, 0.3], [2, 0]]), film: 'avc', found: [], shows: [{ id: 'zelda-1', lang: 'fr', from: 8.9, to: 22, texts: ['x'], title: false }], page: (i, t) => (t < 8.9 ? null : { ...PAGE }) } } });
  await r.click({ vi: 'keep' });
  await r.pc.run(3000);
  check('... known by its name alone: from where someone first speaks in it', near(+at(r, 'page')[0].split(' ')[1], 10.3, 0.05) && r.of('scene').length === 1, [at(r, 'page'), at(r, 'scene')]);
}

// ---- the titles in the pictures: films in another language, and films of one memory

async function titles() {
  // Three memories told in French: nothing is known by its sound. The title of each is up while it is told, and a little longer.
  const french = told([{ id: 'zelda-1', secs: 20 }, { id: 'rauru-2', secs: 15 }, { id: 'zelda-3', secs: 30, texts: ['un', 'deux'] }], { lang: 'fr', gap: 4 });
  let r = await review({ items: [{ name: 'vidéo.mp4', film: true }], files: { 'vidéo.mp4': { ...french, found: [], film: 'avc' } } });
  check('a film in another language: its memories by the titles in its pictures, each from its first word to its last', parted(r.take()) === 'zelda-1 1.71 22.54, rauru-2 25.71 41.54, zelda-3 44.71 75.54', parted(r.take()));
  check('... and what is said of them', r.html().includes('3 memories, known by the titles in its pictures. Press a number to hear it.') && r.html().includes('The words of all of them are as they were read: in that language there is nothing to check them by.'), r.html().slice(0, 700));
  const pics = r.of('picture').map(([, p]) => p);
  // (of Zelda 3's two halves the second is up in the middle and at the end, the first in the next picture: then two more)
  check('... their words in that language, as they were read, until two pictures show nothing more', pics.every((p) => p.lang === 'fr') && same(['zelda-1', 'rauru-2', 'zelda-3'].map((id) => r.words()[id].text), ['words of zelda-1', 'words of rauru-2', 'un deux']) && Object.values(r.words()).every((w) => w.exact === null)
    && same(['zelda-1', 'rauru-2', 'zelda-3'].map((id) => pics.filter((p) => p.id === id).length), [3, 3, 5]), [r.words()['zelda-3'].text, pics.map((p) => p.id).join()]);
  check('... none of them said to be wrong', !r.html().includes('Words to look at') && r.of('heard')[0][1].long[0].by === 'picture' && r.of('heard')[0][1].long[0].lang === 'fr');

  // Two places in it sound a little like a memory, as one does now and then: their titles say which they are.
  const guess = (id, from, to) => ({ id, from, to, like: 0.75, sure: false, again: false });
  r = await review({ items: [{ name: 'vidéo.mp4', film: true }], files: { 'vidéo.mp4': { ...french, found: [guess('zelda-3', 5, 15), guess('kohga-1', 26, 38)], film: 'avc' } } });
  check('... where a place sounds a little like some memory: its title says which it is', parted(r.take()) === 'zelda-1 1.71 22.54, rauru-2 25.71 41.54, zelda-3 44.71 75.54' && r.html().includes('3 memories, known by the titles in its pictures.') && !r.html().includes('data-vipart'), [parted(r.take()), r.html().slice(0, 500)]);
  r = await review({ items: [{ name: 'vidéo.mp4', film: true }], files: { 'vidéo.mp4': { ...french, shows: french.shows.map((s) => ({ ...s, title: s.id !== 'rauru-2' })), found: [guess('kohga-1', 26, 38)], film: 'avc' } } });
  check('... a place that sounds a little like one whose title is somewhere else: nothing is asked', await (async () => {
    const x = await review({ items: [{ name: 'vidéo.mp4', film: true }], files: { 'vidéo.mp4': { ...french, shows: french.shows.map((s) => ({ ...s, title: s.id !== 'rauru-2' })), found: [guess('zelda-3', 26, 38)], film: 'avc' } } });
    return said(x.take()) === '0:zelda-1 0:zelda-3' && !x.html().includes('a little like');
  })());
  check('... or cannot be read: it is asked about', said(r.take()) === '0:zelda-1 0:zelda-3' && r.html().includes('This one sounds a little like a memory.') && r.html().includes('2 memories, known by the titles in its pictures.'), r.html().slice(0, 500));

  // One that ends with the last word: no part goes past its end.
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...french, levels: french.levels.slice(0, 75.2 * 50), found: [], film: 'avc' } } });
  check('... which ends with its last word: the last part ends there', parted(r.take()).endsWith('zelda-3 44.71 75.2'), parted(r.take()));
  // Known by their sound, but what is written is in another language.
  for (const list_ of [VIDEO.slice(0, 2), VIDEO.slice(0, 1)]) {
    r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told(list_, { lang: 'es' }), film: 'avc' } } });
    check(`${list_.length > 1 ? 'many' : 'one'} known by the sound, with a text in another language: read as that`, r.take().length === list_.length && r.of('picture').length > 0 && r.of('picture').every(([, p]) => p.lang === 'es') && !r.html().includes('Words to look at'), [r.of('title').length, r.of('picture').map(([, p]) => p.lang)]);
  }

  // Some known by their sound, and one more in between that is not, but for its title.
  const mixed = told(VIDEO.slice(0, 1).concat({ id: 'zelda-5', secs: 12 }, { id: 'kohga-1', secs: 30 }));
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...mixed, found: mixed.found.filter((f) => f.id !== 'zelda-5'), film: 'avc' } } });
  check('one between those known by their sound that is known by its title alone: found too, in its place', parted(r.take()) === 'zelda-1 1.75 22.5, zelda-5 24.71 37.54, kohga-1 39.75 70.5' && r.words()['zelda-5'].exact, parted(r.take()));

  // A long film with nothing of the kind in it: some of its pictures are looked at, spread over it, not all.
  const talk_ = { levels: flat([[2, 0], [1200, 0.3], [2, 0]]), found: [], film: 'avc' };
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...talk_, shows: [] } }, memories: MEM.concat(M('Kohga', 2)) });
  const at = (b) => ((b[1] << 24) + (b[2] << 16) + (b[3] << 8) + b[4]) / 100, times = r.of('title').map(([, , b]) => at(b)).sort((a, b) => a - b);
  check('a long film without any title: forty pictures at most, over all of it', times.length <= 40 && times.length > 30 && times[0] < 40 && times.at(-1) > 1160 && r.html().includes('no memory was found in it by its sound, nor by a title in its pictures.') && !r.take().length, [times.length, r.html().slice(0, 400)]);
  const after = told(VIDEO.slice(0, 2));
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...after, levels: after.levels.concat(talk_.levels), film: 'avc' } } });
  check('... so too behind two that are known by their sound', r.of('title').length <= 42 && r.of('title').length > 30 && said(r.take()) === '0:zelda-1 0:zelda-2', r.of('title').length);
  // Six of Zelda's in a film whose pictures show no title: cut at its pauses, as a recording; no words are read for what is only guessed.
  const six = [...Array(6).keys()].flatMap((k) => [[66 * (0.2 + k % 5 / 10), 0.3], [0.4, 0], [13, 0.25], [0.4, 0], [66 * (0.6 - k % 5 / 10), 0.3], [3, 0]]);
  r = await review({ items: [{ name: 'Zelda.mp4', film: true, who: 'Zelda' }], files: { 'Zelda.mp4': { levels: flat(six), shows: [], film: 'avc' } } });
  check('a film of six without a title to read: cut at its pauses, if the player agrees', r.html().includes('falls into 6 parts at its pauses, as many as Zelda has memories') && !r.take().length && !r.of('picture').length, r.html().slice(0, 500));
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...talk_, shows: [{ id: 'zelda-4', lang: 'fr', from: 500, to: 700, texts: ['x'], right: true }] } } });
  const seen = r.of('title').map(([, , b]) => at(b));
  check('... with one in some of it: all of them, each once', seen.length === 241 && new Set(seen).size === 241 && said(r.take()) === '0:zelda-4', [seen.length, new Set(seen).size, said(r.take())]);

  // Between two memories there is nothing at all to be heard, inside one there always is: no memory reaches over a silence. Zelda 1 to 6 told
  // in French with 0.6 s between them, Zelda 1 begun and stopped first; the title of 3 cannot be read, nor those of 5 and Rauru 1.
  const L = [['zelda-1', 4], ['zelda-1', 20], ['zelda-2', 15], ['zelda-3', 12, false], ['zelda-4', 18], ['zelda-5', 10, false], ['zelda-6', 11]];
  // (inner: how long the pauses inside each are; bits: into how many pieces they part it; late: how long each title still says the one before)
  const row_ = (list, pause = 0.6, none = NONE, { inner = 0.8, bits = 2, late = -0.3, keys } = {}) => {
    const parts = [[2, 0, none]], shows = [];
    let t = 2;
    for (const [id, secs, title = true] of list) {
      for (let k = 0; k < bits; k++) parts.push([(secs - inner * (bits - 1)) / bits, 0.3], k + 1 < bits ? [inner, 0] : [pause, 0, none]);          // (0.8 s inside each: longer than those between them)
      shows.push({ id, lang: 'fr', from: t + late, to: t + secs + (late > 0 ? pause + late : 0.3), texts: [`words of ${id}`], title });
      t += secs + pause;
    }
    return { levels: flat(parts), found: [], shows, film: 'avc', keys };
  };
  const V = { items: [{ name: 'a.mp4', film: true }] }, cutOf = (x) => [...x.w('vimp').cuts.values()][0];
  r = await review({ ...V, files: { 'a.mp4': row_(L) } });
  check('a silence is where one ends and the next begins, however short; one begun twice is taken where it is told longest', parted(r.take()) === 'zelda-1 6.31 27.14, zelda-2 26.91 42.74, zelda-3 42.51 55.34, zelda-4 55.11 73.94, zelda-5 73.71 84.54, zelda-6 84.31 96.14', parted(r.take()));
  check('... those without a title that can be read stand where one is missing: ticked, and asked about', same(cutOf(r).parts.filter((p) => !p.sure).map((p) => [p.id, p.by]), [['zelda-3', 'place'], ['zelda-5', 'place']])
    && r.html().includes('For these no title could be read: each stands where one is missing between two others. Hear them, and untick any that is wrong:') && r.html().includes(': 4 memories, known by the titles in its pictures.')
    && /data-vipart="2" checked/.test(r.html()) && !r.html().includes('a little like a memory'), r.html().slice(0, 900));
  // (one picture of each block, a key frame's, which are at whole fives here, and two of one that is long enough for two memories; of the two
  // without a title all the others too, three each at most. The first, begun and stopped, is too short for two key frames.)
  const slow = r.of('title').map(([, , b]) => at(b)).filter((t) => Math.abs(t / 5 - Math.round(t / 5)) > 0.01);
  check('... one picture of each where that is enough, and a quick one', r.of('title').length >= 7 + 1 && r.of('title').length <= 7 + 2 + 4 && slow.length === 1 + 2, [r.of('title').length, slow]);
  r = await review({ ...V, files: { 'a.mp4': row_(L.slice(1, 5)) } });
  check('... one of them', r.html().includes('For this one no title could be read: it stands where one is missing between two others.') && said(r.take()) === '0:zelda-1 0:zelda-2 0:zelda-3 0:zelda-4', said(r.take()));
  const placed = async (list, pause) => { const x = await review({ ...V, files: { 'a.mp4': row_(list, pause) } }); return said(cutOf(x) ? cutOf(x).parts.map((p) => ({ i: 0, id: p.id })) : x.take()); };
  check('... two of them side by side, and half a second between them', await placed([['zelda-1', 9], ['zelda-2', 9, false], ['zelda-3', 9, false], ['zelda-4', 9]], 0.5) === '0:zelda-1 0:zelda-2 0:zelda-3 0:zelda-4');
  check('... a click is no memory', await placed([['zelda-1', 9], ['zelda-2', 1.2, false], ['zelda-3', 9]]) === '0:zelda-1 0:zelda-3');
  check('... not where more or fewer are missing than there are, or at the ends', await placed([['zelda-1', 9], ['zelda-2', 9, false], ['zelda-4', 9]]) === '0:zelda-1 0:zelda-4' && await placed([['zelda-1', 9], ['zelda-2', 9, false], ['zelda-3', 9, false], ['zelda-3', 9]]) === '0:zelda-1 0:zelda-3'
    && await placed([['zelda-1', 9, false], ['zelda-2', 9], ['zelda-3', 9, false]]) === '0:zelda-2', await placed([['zelda-1', 9], ['zelda-2', 9, false], ['zelda-4', 9]]));
  check('... from one narrator to the next too', await placed([['zelda-6', 9], ['rauru-1', 9, false], ['rauru-2', 9]]) === '0:zelda-6 0:rauru-1 0:rauru-2');
  check('... not one that is told somewhere else', await placed([['zelda-2', 9], ['zelda-1', 9], ['zelda-6', 9, false], ['zelda-3', 9]]) === '0:zelda-2 0:zelda-1 0:zelda-3', await placed([['zelda-2', 9], ['zelda-1', 9], ['zelda-6', 9, false], ['zelda-3', 9]]));
  check('... nor in place of a second telling, whose title says what it is', await placed([['zelda-4', 9], ['zelda-4', 8], ['zelda-6', 9]]) === '0:zelda-4 0:zelda-6');
  // The same with a hiss in it all along: no silence tells one from the next, so all its pictures are looked at, and it is cut at its longest pauses.
  r = await review({ ...V, files: { 'a.mp4': row_(L.slice(1).map(([id, secs]) => [id, secs]), 1.2, 0) } });
  check('one that is never silent: by its titles and its longest pauses', parted(r.take()) === 'zelda-1 1.71 22.54, zelda-2 22.91 38.74, zelda-3 39.11 51.94, zelda-4 52.31 71.14, zelda-5 71.51 82.34, zelda-6 82.71 94.54', parted(r.take()));
  // ... its titles change half a second after the next has begun, and the pauses inside the memories are the longer ones: which of them is the
  // one between two is looked up.
  const all6 = L.slice(1).map(([id, secs]) => [id, secs]), lags = { inner: 1.4, late: 0.5 };
  r = await review({ ...V, files: { 'a.mp4': row_(all6, 0.9, 0, lags) } });
  check('... the longer pauses inside them, and titles that change late: cut where the next begins', parted(r.take()) === 'zelda-1 1.71 22.54, zelda-2 22.61 38.44, zelda-3 38.51 51.34, zelda-4 51.41 70.24, zelda-5 70.31 81.14, zelda-6 81.21 93.04', parted(r.take()));
  const told6 = parted(r.take()), once = (x) => new Set(x.of('title').map(([, , b]) => at(b))).size === x.of('title').length;
  check('... with one or two pictures more for each (a picture every 5 s, 92 s long)', r.of('title').length <= 18 + 7 && once(r), r.of('title').length);
  // (their pauses do not all fall on whole tenths of a second from here on)
  const numbers = (text) => text.match(/[\d.]+/g).map(Number), as6 = () => numbers(parted(r.take())).length === numbers(told6).length && numbers(parted(r.take())).every((x, k) => Math.abs(x - numbers(told6)[k]) < 0.2);
  // (one of its pictures 0.1 s after the second has begun, with the title of the first; the pause between the two is over by then)
  r = await review({ ...V, files: { 'a.mp4': row_(all6, 0.9, 0, { ...lags, bits: 4, keys: 4.6 }) } });
  check('... a title seen after the next has begun', as6(), parted(r.take()));
  // (its key frames so far apart that one of them is in no picture, with many pauses between two: not all of these are looked at)
  r = await review({ ...V, files: { 'a.mp4': row_(all6, 0.9, 0, { ...lags, inner: 1.2, bits: 6, keys: 19 }) } });
  check('... one that none of the first pictures shows', as6(), parted(r.take()));
  check('... with a picture after some of the pauses only (20; after each, 35)', r.of('title').length <= 20 && once(r), r.of('title').length);
  // (a silent one, with one of its pictures 0.2 s after the fourth has begun, which still has the title of the third)
  r = await review({ ...V, files: { 'a.mp4': row_(all6.map(([id, secs]) => [id, id === 'zelda-4' ? 22 : secs]), 0.6, NONE, { ...lags, keys: 5.1 }) } });
  check('... the title of the one before at the start of the next: nothing of that is cut off', parted(r.take()) === 'zelda-1 1.71 22.54, zelda-2 22.31 38.14, zelda-3 37.91 50.74, zelda-4 50.51 73.34, zelda-5 73.11 83.94, zelda-6 83.71 95.54', parted(r.take()));
  check('... that picture itself is not taken: it would need one more to settle (8; with it, 9)', r.of('title').length <= 8 && once(r), r.of('title').length);

  // Two between which it is not wholly silent, though it is elsewhere: one stretch, with a title at each end of it. (Its key frames far apart: the
  // last picture says so.)
  const pair = (a, b) => ({ levels: flat([[2, 0, NONE], [a, 0.3], [1.2, 0], [b, 0.3], [0.6, 0, NONE], [15, 0.3], [2, 0, NONE]]), found: [], film: 'avc',
    shows: [['zelda-1', 2, 2 + a], ['zelda-2', 3.2 + a, 3.2 + a + b], ['zelda-5', 3.8 + a + b, 18.8 + a + b]].map(([id, from, to]) => ({ id, lang: 'fr', from: from - 0.3, to: to + 0.3, texts: ['x'] })) });
  r = await review({ ...V, files: { 'a.mp4': pair(12, 12) } });
  check('two in one stretch without a silence: both', parted(r.take()) === 'zelda-1 1.71 14.54, zelda-2 14.91 27.74, zelda-5 27.51 43.34', parted(r.take()));
  const fades = pair(12, 12), gone = fades.shows[1];
  fades.shows.splice(1, 1, { ...gone, to: 22 }, { ...gone, from: 22, title: false });
  r = await review({ ...V, files: { 'a.mp4': fades } });
  check('... the second title gone before the stretch ends: the pictures between are looked at too', parted(r.take()) === 'zelda-1 1.71 14.54, zelda-2 14.91 27.74, zelda-5 27.51 43.34', parted(r.take()));
  r = await review({ ...V, files: { 'a.mp4': { ...pair(25, 9), keys: 60 } } });
  check('... the second a short one, and no key frame near', parted(r.take()) === 'zelda-1 1.71 27.54, zelda-2 27.91 37.74, zelda-5 37.51 53.34', parted(r.take()));

  // Among those known by their sound, one that is neither like its print nor has a title to be read: by its place, and sure once its words are its own.
  const known_ = row_(L.slice(1, 4));
  r = await review({ ...V, files: { 'a.mp4': { ...known_, found: [{ id: 'zelda-1', from: 2, to: 22, like: 0.95, sure: true, again: false }, { id: 'zelda-3', from: 38.2, to: 50.2, like: 0.95, sure: true, again: false }], shows: known_.shows.map((s) => ({ ...s, lang: 'en', right: true, title: s.id !== 'zelda-2' })) } } });
  check('one between two known by their sound: by its place, and its words say that it is that one', said(r.take()) === '0:zelda-1 0:zelda-2 0:zelda-3' && cutOf(r).parts.every((p) => p.sure) && r.words()['zelda-2'].exact && r.html().includes('3 memories, known by their sound'), [cutOf(r).parts, r.html().slice(0, 400)]);

  // (the second by its title, the third by its place, between two known by their sound)
  const four = row_([['zelda-1', 12], ['zelda-2', 12], ['zelda-3', 12, false], ['zelda-4', 12]]);
  r = await review({ ...V, files: { 'a.mp4': { ...four, found: [0, 3].map((k) => ({ id: `zelda-${k + 1}`, from: 2 + 12.6 * k, to: 14 + 12.6 * k, like: 0.95, sure: true, again: false })) } } });
  check('... or between one known by its sound and one by its title', same(cutOf(r).parts.map((p) => [p.id, p.by || 'sound']), [['zelda-1', 'sound'], ['zelda-2', 'picture'], ['zelda-3', 'place'], ['zelda-4', 'sound']]), cutOf(r).parts);
  // A title that comes up only at the end of its memory.
  const tardy = row_([['zelda-1', 20], ['zelda-2', 30], ['zelda-5', 20]]), one_ = tardy.shows[1];
  tardy.shows.splice(1, 1, { ...one_, to: one_.from + 20, title: false }, { ...one_, from: one_.from + 20 });
  r = await review({ ...V, files: { 'a.mp4': tardy } });
  check('a title that is up for the end of its memory only: found, and all of it is taken', parted(r.take()) === 'zelda-1 1.71 22.54, zelda-2 22.31 53.14, zelda-5 52.91 73.74' && cutOf(r).parts.every((p) => p.sure), parted(r.take()));

  // A short film with one memory known by its sound: what else is told in it is looked for too, and what is only said is nothing.
  const both = told([{ id: 'zelda-1', secs: 20 }, { id: 'zelda-2', secs: 14 }]);
  r = await review({ ...V, files: { 'a.mp4': { ...both, found: both.found.slice(0, 1), film: 'avc' } } });
  check('a short film with one known by its sound, and another by its title: both', parted(r.take()) === 'zelda-1 1.75 22.5, zelda-2 24.71 39.54' && r.html().includes('2 memories, known by their sound or the titles in its pictures. Press') && !r.html().includes(' in it more than once'), [parted(r.take()), r.html().slice(0, 500)]);
  r = await review({ ...V, files: { 'a.mp4': { ...both, found: both.found.slice(0, 1), shows: both.shows.slice(0, 1), film: 'avc' } } });
  check('... with something else said in it: that one alone, as one', parted(r.take()) === 'zelda-1 1.75 22.5' && !r.w('vimp').cuts.size && /Matched <small>1/.test(r.html()), r.html().slice(0, 500));

  r = await review({ ...V, files: { 'a.mp4': { ...both, found: both.found.slice(0, 1), shows: both.shows.map((s) => ({ ...s, id: 'zelda-1' })), film: 'avc' } } });
  check('... or the same one begun again: that one, as one', parted(r.take()) === 'zelda-1 1.75 22.5' && !r.w('vimp').cuts.size && /Matched <small>1/.test(r.html()), r.html().slice(0, 500));

  // Films of one memory: by the title where the sound does not say.
  const clip = (id, more = {}) => { const t = told([{ id, secs: 20, ...more }], { gap: 1 }); return { ...t, film: 'avc', found: more.heard ? t.found : [] }; };
  const files = { 'a.mp4': clip('zelda-1', { heard: true }), 'b.mp4': clip('zelda-4'), 'Zelda 5.mp4': clip('zelda-6'), 'd.mp4': clip('zelda-2', { title: false }), 'e.mp4': { ...clip('rauru-1'), damaged: (t) => t !== 10 } };
  r = await review({ files, items: [{ name: 'a.mp4', film: true }, { name: 'b.mp4', film: true }, named('zelda-5', { name: 'Zelda 5.mp4', film: true }), { name: 'd.mp4', film: true }, { name: 'e.mp4', film: true }] });
  const row = (i) => r.html().split('data-vifile="').find((x) => x.startsWith(`${i}"`)) || '';
  check('films of one memory each: by its sound (one title says what language its words are in), else by the title in it', r.of('title').filter(([, p, b]) => b[0] === 0).length === 1 && said(r.take()) === '0:zelda-1 1:zelda-4 2:zelda-6 4:rauru-1' && row(0).includes('known by its sound') && row(1).includes('known by the title in it') && row(3).includes('Which one is it?'), [said(r.take()), row(3)]);
  check('... one whose name says another: said', row(2).includes('Its name says Zelda 005, but this is the title in it.'), row(2));
  check('... cut to its memory where that was heard, else to where someone speaks', parted(r.take()) === 'zelda-1 1.75 22.5, zelda-4 1.71 22.54, zelda-6 1.71 22.54, rauru-1 1.71 22.54', parted(r.take()));
  check('... with their words', ['zelda-1', 'zelda-4', 'zelda-6', 'rauru-1'].every((id) => r.words()[id].exact) && r.words()['rauru-1'].at === 10 && r.open.now === 0, [r.words(), r.open]);
  // Which one it is, by hand: its words are read as that memory's.
  const n = r.of('picture').length;
  await r.change({ viid: '' }, { value: 'zelda 2' }, { vifile: '3' });
  check('... one the player says: its words are read then, and the list stays', r.of('picture').length > n && r.of('picture').slice(n).every(([, p]) => p.id === 'zelda-2') && r.words()['zelda-2'].exact && r.w('vimp').step === 'review' && row(3).includes('its words right to the letter'), [r.of('picture').slice(n), row(3)]);
}

// ---- the words

async function words() {
  // One whose sound was not quite like it, but whose words are its own, letter by letter.
  let r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told([{ id: 'zelda-1', secs: 20 }, { id: 'zelda-2', secs: 20, sure: false, like: 0.76, title: false }, { id: 'zelda-3', secs: 20, sure: false, like: 0.76, right: false, title: false }]), film: 'avc' } } });
  check('not surely known by its sound, but its words are its own: it is the one', said(r.take()) === '0:zelda-1 0:zelda-2' && r.html().includes('This one sounds a little like a memory.'), [said(r.take()), r.html().slice(0, 500)]);
  // A picture that cannot be had: the others say it.
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told([{ id: 'zelda-1', secs: 20 }]), film: 'avc', damaged: (t) => t < 21 } } });
  check('a damaged picture: the words are read off another', r.words()['zelda-1'].exact && r.words()['zelda-1'].at > 21, r.words()['zelda-1']);
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told([{ id: 'zelda-1', secs: 20 }]), film: 'avc', damaged: () => true } } });
  check('... none can be read: the memory is taken, and its words are asked for', said(r.take()) === '0:zelda-1' && r.html().includes('Its words could not be read. Write them here, or leave it without.') && r.words()['zelda-1'].wrong === 'damaged', [r.words(), r.html().slice(0, 500)]);

  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told([{ id: 'zelda-1', secs: 20 }], { lang: 'fr' }), film: 'avc' } }, server: { picture: () => ({ ok: false, error: 'it cannot' }) } });
  check('... nor in another language: it comes without words, and nothing is asked', said(r.take()) === '0:zelda-1' && !r.html().includes('Words to look at') && r.html().includes('<b>1 memory found</b><p>No words came with it.</p>'), r.html().slice(0, 400));
  // Its text is up for a part of it only: the picture shown beside it is the last one that had it.
  r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told([{ id: 'zelda-1', secs: 20, right: false, to: 14 }]), film: 'avc' } } });
  check('... pictures without a text say nothing of where it stands', r.words()['zelda-1'].at === 10 && same(r.words()['zelda-1'].box, [1, 0, 4, 9]) && r.looks()[0].at.pic.of.t === 10, [r.words()['zelda-1'].at, r.words()['zelda-1'].box]);
  // A film with a text beside it: what the server says of the two together, and still the picture.
  r = await review({ items: [{ name: 'a.mp4', film: true, text: true }], files: { 'a.mp4': { ...told([{ id: 'zelda-1', secs: 20, right: false }]), film: 'avc' } }, server: { check: () => ({ ok: true, words: { 'zelda-1': { text: 'the text beside it', exact: false } } }) } });
  check('a film with a text beside it: that text, with the picture to put it right by', r.html().includes('>the text beside it</textarea>') && r.looks().length === 1 && !!r.looks()[0].at.pic && r.html().includes('data-vi="step"'), r.html().slice(0, 900));

  // Texts beside sounds: what the server says of them.
  const check_ = ({ rows }) => ({ ok: true, words: Object.fromEntries(rows.map(({ id }) => [id, { text: `t ${id}`, exact: { 'zelda-1': true, 'zelda-2': false }[id] ?? null }])) });
  r = await review({ items: [named('zelda-1', { text: true }), named('zelda-2', { text: true }), named('zelda-3', { text: true }), named('zelda-4')], server: { check: check_ } });
  check('texts beside sounds: only those with one are asked about; what is right, what is not, what cannot be told', same(r.of('check').map(([, b]) => b), [{ n: 3, rows: [{ i: 0, id: 'zelda-1' }, { i: 1, id: 'zelda-2' }, { i: 2, id: 'zelda-3' }] }])
    && r.html().includes('<b>4 memories found</b><p>The words of 1 are right to the letter. The words of 1 are as they were read: in that language there is nothing to check them by. 1 is to be looked at, just below. 1 came without words.</p>')
    && r.html().includes('Put it right by ear and check it again') && !r.html().includes('class="vipic"'), [r.of('check'), r.html().slice(0, 500)]);
  await r.change({ vitake: '' }, { checked: false }, { vifile: '1' });
  check('... one that is not to be added: nothing in it to look at', !r.html().includes('data-vilook') && r.html().includes('<b>3 memories found</b>'), r.html().slice(0, 400));
  // Words that are in the app already, and right: asked about, as they hold for a sound of the same words.
  const have = MEM.map((m) => (m.id === 'zelda-1' ? { ...m, sound: 1, words: 1, exact: 1 } : m));
  r = await review({ memories: have, items: [named('zelda-1'), named('zelda-2')], server: { check: check_ } });
  check('a new sound for one whose words are right already: these are asked for too', same(r.of('check').map(([, b]) => b.rows), [[{ i: 0, id: 'zelda-1' }]]) && r.html().includes('The words of 1 are right to the letter.'), r.of('check'));
  // ... nearly right: they stay too, and can be put right now; of one that may be in any language they go with the old sound.
  const near = MEM.map((m) => (['zelda-2', 'zelda-4'].includes(m.id) ? { ...m, sound: 1, words: 1 } : m));
  r = await review({ memories: near, items: [named('zelda-2'), named('zelda-4')], server: { check: () => ({ ok: true, words: { 'zelda-2': { text: 'all but its last', exact: false } } }) } });
  const rowOf = (id) => r.html().split('data-vifile="').find((x) => x.includes(`>${id}.mp3<`)) || '';
  check('... or not: asked about as well; what stays is to be looked at, and what goes is said', same(r.of('check').map(([, b]) => b.rows), [[{ i: 0, id: 'zelda-2' }, { i: 1, id: 'zelda-4' }]]) && r.html().includes('>all but its last</textarea>')
    && !rowOf('zelda-2').includes('go with that one') && rowOf('zelda-4').includes('takes the place of the one you have, and its words go with that one'), [r.of('check'), rowOf('zelda-2'), rowOf('zelda-4')]);
  // A text by itself.
  r = await review({ look: { words: ['zelda-3', 'zelda-4'] }, server: { check: () => ({ ok: true, words: { 'zelda-3': { text: 'x', exact: true }, 'zelda-4': { text: 'x', exact: true } } }), keep: () => ({ ok: true, kept: 0, words: 2, exact: 2 }) } });
  check('texts alone: can be added', r.html().includes('Words for 2 other memories were found in your texts.') && r.html().includes('>Add the words</button>'), r.html().slice(0, 400));
  await r.click({ vi: 'keep' });
  check('... and are', r.of('keep')[0][1].take.length === 0 && r.html().includes('Words for 2, right to the letter.'), r.html().slice(0, 200));
  // A recording's text is shared out among all its parts: they are asked about together, and with where each is; no lot speaks for another's memory.
  const rec = told([{ id: 'zelda-1', secs: 20 }, { id: 'zelda-2', secs: 20 }]);
  r = await review({ items: [named('zelda-3', { text: true }), { name: 'all.mp3', text: true }], files: { 'all.mp3': rec }, server: { check: ({ rows }) => ({ ok: true, words: { ...check_({ rows }).words, 'zelda-3': { text: rows.some((x) => x.id === 'zelda-3') ? 'its own' : 'of another lot', exact: true }, 'zelda-6': { text: 'by itself', exact: null } } }) }, look: { words: ['zelda-6'] } });
  check('a recording with one text: its parts asked about together, each with where it is', same(r.of('check').map(([, b]) => b.rows), [[{ i: 0, id: 'zelda-3' }], [{ i: 1, id: 'zelda-1', from: 1.75, to: 22.5 }, { i: 1, id: 'zelda-2', from: 24.75, to: 45.5 }]]), r.of('check').map(([, b]) => b.rows));
  check('... what is said for another\'s is not taken; what came by itself is', r.words()['zelda-3'].text === 'its own' && r.words()['zelda-6'].text === 'by itself', r.words());
}

// ---- a Windows that reads no English, and the button that has it add that

// The import's page on such a Windows. now: what the server says of it (voiceocr.py state); r.now: the same, to be changed; r.gets: how often the page asked.
function reads(now, o = {}) {
  const say = { tag: null, own: false, can: true, adding: false, error: '', ...now }, blind = !say.tag || /^ja/.test(say.tag);
  let gets = 0;
  const r = world({ look: { reads: !!say.tag, latin: !blind }, ...o,
    getJSON: async (url) => { if (url !== '/api/voice/reader') return r.pc.public(); gets++; if (r.now.gone) throw new Error('gone'); return { ...r.now }; },
    server: { reader: ({ do: what }) => { if (what === 'add') Object.assign(r.now, { adding: true, error: '' }); return { ok: true, ...r.now }; }, ...o.server } });
  Object.assign(r, { now: say, gets: () => gets, says: () => (r.html().match(/<div class="viask viocr">(.*?)<\/div>/s) || [])[1] || '', buttons: () => [...r.says().matchAll(/data-vi="([^"]+)"/g)].map((m) => m[1]) });
  return r;
}
const HAS = { tag: 'en-US', own: true, adding: false, error: '' };
async function windowsReads() {
  const first = async (now) => { const r = reads(now); r.w('voiceImportOpen')(null); await r.pc.run(100); return r; };
  let r = await first(HAS);
  const quiet = [r.says(), (await first({ tag: 'es-MX' })).says()];
  check('the import\'s first page where Windows reads English, or Spanish, which will do: nothing of it', same(quiet, ['', '']) && r.html().includes('One video is enough'), quiet);
  r = await first({});
  check('... where it reads nothing: said there, with the button', r.says().startsWith('<p><b>Windows cannot read English text on this PC yet.</b> The sounds of a video come in all the same, but without their words') && same(r.buttons(), ['ocradd']) && r.html().indexOf('viocr') < r.html().indexOf('vidrop'), r.says());
  r.w('voice').photos = { set: 1 };
  r.w('voiceImportAgain')();
  check('... where the app has its own pictures, none are said to be missing', r.says().includes('but without their words (the subtitles).') && !r.says().includes('picture'), r.says());
  r.w('voice').photos = { set: 0 };
  r.w('voiceImportAgain')();
  check('... one that has no text recognition at all: said, and no button', await first({ can: false }).then((x) => x.says().startsWith('<p><b>Windows cannot read English text on this PC.</b>') && !x.buttons().length));

  // The button, from the press to the end.
  const asked = r.gets();
  await r.click({ vi: 'ocradd' });
  check('pressed: Windows is asked, and the page says what to expect', same(r.of('reader').map(([, x]) => x), [{ do: 'add' }]) && r.says().startsWith('<p><b>Windows is adding it.</b>') && !r.buttons().length, r.says());
  await r.pc.run(4000);
  const during = r.gets() - asked;
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  const then = r.gets(), after = r.says();
  await r.pc.run(9000);
  check('... it is looked at again now and then until it is there, and then no more', during === 2 && then === asked + 3 && r.gets() === then && after === '<p><b>Windows reads English now.</b></p>', [during, then - asked, r.gets() - then, after]);
  r.w('voiceImportOpen')(null);
  await r.pc.run(100);
  check('... opened again: nothing of it any more', r.says() === '', r.says());
  r = await first({});
  await r.click({ vi: 'ocradd' });
  r.now.gone = true;                    // (a connection that comes to nothing meanwhile)
  await r.pc.run(4000);
  Object.assign(r.now, HAS, { gone: false });
  await r.pc.run(2000);
  check('... the server not heard for a moment: asked on', r.says() === '<p><b>Windows reads English now.</b></p>', r.says());

  // The ways it can come to nothing.
  const ends = async (how) => { const x = await first({}); await x.click({ vi: 'ocradd' }); Object.assign(x.now, { adding: false }, how); await x.pc.run(2000); return x; };
  r = await ends({ error: 'refused' });
  check('the player said no to Windows, or may not add to it: said, how to do it by hand, and the button again', r.says().startsWith('<p><b>Windows cannot read English text on this PC yet.</b>') && r.says().includes('Nothing was added, as Windows was not given the permission.')
    && r.says().includes('“Add a language”') && same(r.buttons(), ['ocradd', 'ocrsettings']), r.says());
  r = await ends({ error: 'its answer was 0x800F0954 <b>' });
  check('Windows could not: why, how to do it by hand, its settings, and the button again', r.says().startsWith('<p><b>Windows could not add it</b> (its answer was 0x800F0954 &#60;b&#62;).</p>') && r.says().includes('“Add a language”') && same(r.buttons(), ['ocrsettings', 'ocradd']), r.says());
  await r.click({ vi: 'ocrsettings' });
  check('... its settings: opened, and the page stays as it is', same(r.of('reader').map(([, x]) => x.do), ['add', 'settings']) && same(r.buttons(), ['ocrsettings', 'ocradd']), r.of('reader'));
  Object.assign(r.now, HAS);
  r.w.fire('focus');
  await r.pc.run(100);
  check('... added there by hand: seen when the player comes back to the window', r.says() === '<p><b>Windows reads English now.</b></p>', r.says());
  const seen = r.gets();
  r.w.fire('focus');
  r.w('vimp').open = false;
  r.w('vocr').own = false;
  r.w.fire('focus');
  await r.pc.run(100);
  check('... nothing is asked then where it is there, or with the page shut', r.gets() === seen, r.gets() - seen);
  r = await ends({ error: 'reopen' });
  check('added, but not seen by the app yet: it is to be opened again, and what to do if that does not help', r.says().includes('Close TotK Notes and open it again.') && !/Restart|recording/.test(r.says()) && r.says().includes('“Add a language”') && same(r.buttons(), ['ocrsettings']), r.says());
  r = await ends({ error: 'restart' });
  check('added, but for a restart of Windows: that, and not the app\'s alone', r.says().includes('Restart your PC and open TotK Notes again.') && !/Close TotK|recording/.test(r.says()) && r.says().includes('“Add a language”') && same(r.buttons(), ['ocrsettings']), r.says());
  r = reads({ error: 'x' }, { server: { reader: () => ({ ok: false, error: 'nothing opens that' }) } });
  r.w('voiceImportOpen')(null);
  await r.pc.run(100);
  await r.click({ vi: 'ocrsettings' });
  check('its settings cannot be opened: said', r.html().includes('<p class="vinote">That did not work: nothing opens that</p>'), r.html().slice(0, 300));

  // On the list. (Nothing reads English while the film is looked at; r.go: that, as the page does it.)
  const film = (list, o) => ({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told(list, o), film: 'avc' } } }), go = async (x) => { await x.w('voiceOcrAsk')(); const going = x.w('voiceImportRead')(x.looked, x.w('vimp').turn); await x.pc.run(200); await going; return x; };
  const two = [{ id: 'zelda-1', secs: 20 }, { id: 'zelda-2', secs: 20 }];
  r = await go(reads({}, film(two)));
  check('a film where Windows reads nothing: its memories by their sound, no word looked for, and why', said(r.take()) === '0:zelda-1 0:zelda-2' && r.says().includes('The sounds came in all the same, but no words') && same(r.buttons(), ['ocradd']) && r.html().includes('No words came with them.') && !r.of('title', 'picture').length, [r.says(), r.html().slice(0, 500)]);
  await r.click({ vi: 'ocradd' });
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  check('... added: its words can be read now', r.says().startsWith('<p><b>Windows reads English now.</b></p>') && same(r.buttons(), ['ocrread']) && !r.of('picture').length, r.says());
  await r.click({ vi: 'ocrread' });
  await r.pc.run(500);
  check('... and are, the list as it was but for them', r.says() === '' && r.html().includes('The words of all of them are right to the letter.') && said(r.take()) === '0:zelda-1 0:zelda-2' && r.words()['zelda-2'].exact && r.w('vimp').step === 'review' && r.open.now === 0, [r.says(), r.html().slice(0, 500)]);
  check('... the film\'s titles say in which language they are', r.of('title').length === 2 && r.of('picture').every(([, p]) => p.lang === 'en'), [r.of('title').length, r.of('picture').map(([, p]) => p.lang).join()]);
  r = await go(reads({}, film(two, { lang: 'de' })));
  await r.click({ vi: 'ocradd' });
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  await r.click({ vi: 'ocrread' });
  await r.pc.run(500);
  check('... one in German: read as that, not as English that is wrong', r.of('picture').length > 0 && r.of('picture').every(([, p]) => p.lang === 'de') && !r.html().includes('Words to look at') && r.html().includes('The words of all of them are as they were read'), [r.of('picture').map(([, p]) => p.lang).join(), r.html().slice(0, 400)]);

  // A film of one memory, which the player says is another one than its title does.
  r = await go(reads({}, film([{ id: 'zelda-1', secs: 20 }])));
  await r.change({ viid: '' }, { value: 'Zelda 5' }, { vifile: '0' });
  await r.click({ vi: 'ocradd' });
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  await r.click({ vi: 'ocrread' });
  await r.pc.run(500);
  check('... what the player has put right on the list stays: its words are read as that one\'s', said(r.take()) === '0:zelda-5' && r.of('picture').length > 0 && r.of('picture').every(([, p]) => p.id === 'zelda-5'), [said(r.take()), r.of('picture').map(([, p]) => p.id).join()]);

  // Read with Spanish: most of them right; of the others the player has begun to write one.
  const five = ['zelda-1', 'zelda-2', 'zelda-3', 'zelda-4'].map((id, k) => ({ id, secs: 20, right: k === 0 }));
  r = await go(reads({ tag: 'es-MX' }, film(five)));
  check('read with Spanish, and three not right: said, with the button', r.says().startsWith('<p><b>These words were read with Windows’ text recognition for Spanish</b>') && same(r.buttons(), ['ocradd']) && r.looks().length === 3, r.says());
  await r.type('zelda-3', 'what I hear');
  await r.click({ vi: 'ocradd' });
  const before = r.of('picture').length;
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  check('... what the player was writing stays through it all', r.w('vimp').words.get('zelda-3').typed === 'what I hear' && r.html().includes('>what I hear</textarea>'), r.w('vimp').words.get('zelda-3'));
  await r.click({ vi: 'ocrread' });
  await r.pc.run(500);
  const again = [...new Set(r.of('picture').slice(before).map(([, p]) => p.id))].sort();
  check('... only what is not right is read anew, and not what the player has begun to write', same(again, ['zelda-2', 'zelda-4']) && r.w('vimp').words.get('zelda-3').typed === 'what I hear', again);
  r = await go(reads({ tag: 'es-MX' }, film(two)));
  check('... all right with Spanish: nothing of it', r.says() === '' && r.html().includes('The words of all of them are right to the letter.'), r.says());

  // What the player wrote and had looked at, but is not right yet, is theirs too; what was only looked at once more, as it was read, is not.
  const checks = async (id, text) => { if (text) await r.type(id, text); await r.click({ vi: 'check' }, { vilook: id }); await r.pc.run(200); };
  r = await go(reads({ tag: 'es-MX' }, film(five)));
  await checks('zelda-2', 'what I wrote');
  await checks('zelda-4', '');
  await r.click({ vi: 'ocradd' });
  const upTo = r.of('picture').length;
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  await r.click({ vi: 'ocrread' });
  await r.pc.run(500);
  const anew = [...new Set(r.of('picture').slice(upTo).map(([, p]) => p.id))].sort();
  check('... what the player wrote and checked stays, though it is not right yet; what was checked as it was read is read anew', same(anew, ['zelda-3', 'zelda-4']) && r.w('vimp').words.get('zelda-2').text === 'what I wrote', [anew, r.w('vimp').words.get('zelda-2').text]);

  // Added on the first page, and the film brought in after: it is read with English at once, and the list has nothing to say of it.
  r = reads({}, film(five));
  r.w('voiceImportOpen')(null);
  await r.pc.run(100);
  await r.click({ vi: 'ocradd' });
  Object.assign(r.now, HAS);
  await r.pc.run(2000);
  const told1 = r.says();
  Object.assign(r.looked, { reads: true, latin: true });           // (as the server says of a film that comes now)
  await go(r);
  check('added on the first page and then a film: its words are read with English, and the list says no more of it', told1 === '<p><b>Windows reads English now.</b></p>' && r.looks().length === 3 && r.says() === '', [told1, r.looks().length, r.says()]);

  // On the list, a restart would lose it: said.
  for (const [error, what] of [['restart', 'Restart your PC'], ['reopen', 'Close TotK Notes']]) {
    r = await go(reads({}, film(two)));
    await r.click({ vi: 'ocradd' });
    Object.assign(r.now, { adding: false, error });
    await r.pc.run(2000);
    check(`on the list, added but not there yet (${error}): the sounds are to be added first, and the recording once more after`, r.says().includes(what) && r.says().includes('Add the sounds below before you do') && r.says().includes('add your recording once more') && same(r.buttons(), ['ocrsettings']), r.says());
  }

  // Japanese alone.
  r = await go(reads({ tag: null }, { ...film(two, { lang: 'ja' }), look: { reads: true, latin: false } }));
  check('a Windows in Japanese, and a film in Japanese: read, and nothing of it', r.says() === '' && r.of('picture').length > 0 && r.of('picture').every(([, p]) => p.lang === 'ja'), [r.says(), r.of('picture').length]);
  r = await go(reads({ tag: null }, { ...film(two.map((x) => ({ ...x, title: false }))), look: { reads: true, latin: false } }));
  check('... a film in English: known by its sound, no word tried, and the button', said(r.take()) === '0:zelda-1 0:zelda-2' && !r.of('picture').length && same(r.buttons(), ['ocradd']), [r.of('picture').length, r.says()]);
  r = await go(reads({}, { items: [named('zelda-1')] }));
  check('sounds alone: nothing of it, wherever', r.says() === '' && said(r.take()) === '0:zelda-1', r.says());
}

// ---- hearing them

async function hearing() {
  const files = { 'a.mp4': { ...told(VIDEO.slice(0, 2)), film: 'avc' } }, items = [{ name: 'a.mp4', film: true }, named('zelda-3')];
  let r = await review({ items, files, sounds: { part: { length: 20 } } });
  const audio = r.w('vimpAudio');
  await r.click({ vi: 'part', k: '1' }, { vicut: '0' });
  check('a number pressed: that part, cut out for it', audio.src === 'blob:1?id=part' && !audio.paused && same([r.blobs[0].bytes, r.blobs[0].type], [[0, 24.75, 40.5], 'audio/mp4']), [audio.src, r.blobs]);
  await r.click({ vi: 'part', k: '1' }, { vicut: '0' });
  check('... again: silent', audio.paused);
  await r.click({ vi: 'part', k: '0' }, { vicut: '0' });
  check('... another: that one, and the last is let go of', audio.src === 'blob:2?id=part' && !audio.paused && r.blobs[0].gone && !r.blobs[1].gone, [audio.src, r.blobs]);
  await r.click({ vi: 'try' }, { vifile: '1' });
  check('a file: as it is', audio.src === '/api/voice/import/sound?n=3&i=1', audio.src);
  // Two pressed one right after the other: the last one.
  r = await review({ items, files: { 'a.mp4': { ...files['a.mp4'], late: (a) => (a < 5 ? 300 : 10) } }, sounds: { part: { length: 20 } } });
  r.body.fire('click', r.pc.on_({ vi: 'part', k: '0' }, {}, { vicut: '0' }));
  r.body.fire('click', r.pc.on_({ vi: 'part', k: '1' }, {}, { vicut: '0' }));
  await r.pc.run(500);
  check('two pressed at once: the second alone, though the first took longer to cut out', r.w('vimpAudio').src.endsWith('?id=part') && !r.w('vimpAudio').paused && same(r.blobs.filter((b) => !b.gone).map((b) => b.bytes), [[0, 24.75, 40.5]]), [r.w('vimpAudio').src, r.blobs]);
}

// ---- dropped on the page

async function dropping() {
  const file = (name, size = 1000) => Object.assign(new (r0.w('File'))(), { name, size }), r0 = world(), entry = (f) => ({ isFile: true, name: f.name, file: (ok) => ok(f) });
  const folder = (name, ...all) => ({ isFile: false, name, createReader: () => { const left = all.slice(); return { readEntries: (ok) => ok(left.splice(0, 2)) }; } });       // (a browser gives them in lots)
  const drop = async (entries, o = {}) => { const r = world({ items: [], ...o }); r.w('globalThis').File = r0.w('File'); const going = r.w('voiceImportDrop')(entries); await r.pc.run(6000); await going; return r; };
  const big = 65 << 20, mine = [file('a.mp3'), file('My film.MP4'), file('all.mp3', big), file('all.zip', big), file('b.mkv')];
  let r = await drop([entry(mine[0]), folder('Sounds', entry(mine[1]), entry(mine[2]), folder('more', entry(mine[3]), entry(mine[4])))]);
  check('dropped: sounds and zips are sent, under their folders\' names; films and large sounds stay where they are and are told of', same(r.asked.filter(([k]) => k === 'file' || k === 'held').map(([k, p]) => (k === 'file' ? [k, p.name] : [k, p.name, p.size, p.held])),
    [['file', 'a.mp3'], ['held', 'Sounds/My film.MP4', 1000, 0], ['held', 'Sounds/all.mp3', big, 1], ['file', 'Sounds/more/all.zip'], ['held', 'Sounds/more/b.mkv', 1000, 2]]), r.asked.map(([k, p]) => [k, p.name, p.held]));
  check('... these can be read by their number', r.w('vimp').files.length === 3 && r.w('vimp').files[0] === mine[1] && r.w('vimp').files[2] === mine[4] && r.of('file')[0][2] === mine[0]);
  check('... then looked at', same(r.asked.map(([k]) => k), ['start', 'file', 'held', 'held', 'file', 'held', 'look', 'heard']), r.asked.map(([k]) => k));
  // A film dropped, whole: read where it lies.
  const films = { 'My film.mp4': { ...told(VIDEO), film: 'avc' } }, f = file('My film.mp4');
  r = await drop([f], { files: films, items: [{ name: 'My film.mp4', film: true, held: 0 }] });
  check('a film dropped: read where it lies', r.w('vimp').files[0] === f && r.take().length === 4 && r.w('vimp').step === 'review', r.take());
  r = await drop([entry(mine[0]), entry(file('c.mp3'))], { server: { file: () => ({ ok: false, error: 'The disk is full.' }) } });
  check('one refused: said, and nothing more is sent', r.of('file').length === 1 && r.w('vimp').step === 'choose' && r.html().includes('The disk is full.'), [r.asked.map(([k]) => k), r.html().slice(0, 300)]);
  // The connection comes to nothing now and then.
  let n = 0;
  for (const what of ['start', 'file', 'held']) {
    n = 0;
    r = world({ items: [], server: { [what]: () => { if (n++ < 2) throw new (r.w('TypeError'))('Failed to fetch'); return { ok: true, n: 3 }; } } });
    r.w('globalThis').File = r0.w('File');
    const going = r.w('voiceImportDrop')([entry(mine[0]), entry(mine[1])]);
    await r.pc.run(6000);
    await going;
    check(`a connection that came to nothing (${what}): asked again`, n >= 3 && r.w('vimp').note === '' && r.of('look').length === 1, [n, r.w('vimp').note]);
  }

  // By a drop on the window: entries, or plain files where the browser gives none.
  r = world();
  r.w('globalThis').File = r0.w('File');
  r.w('vimp').step = 'choose';
  r.w.fire('drop', { preventDefault() {}, dataTransfer: { types: ['Files'], items: [{ webkitGetAsEntry: () => folder('Sounds', entry(mine[0])) }, { webkitGetAsEntry: () => null, getAsFile: () => file('b.mp3') }, { webkitGetAsEntry: () => null, getAsFile: () => null }] } });
  await r.pc.run(500);
  check('dropped anywhere on the window: a folder as a folder, a file as a file', same(r.of('file').map(([, p]) => p.name), ['Sounds/a.mp3', 'b.mp3']), r.of('file').map(([, p]) => p.name));
}

// ---- what can go wrong as they are kept

async function keeping() {
  const o = { items: [{ name: 'My video.mp4', film: true }], files: { 'My video.mp4': { ...told(VIDEO), film: 'avc' } } };
  let r = await review({ ...o, server: { part: ({ id }) => (id === 'rauru-1' ? { ok: false, error: 'The disk is full.' } : { ok: true }) } });
  await r.click({ vi: 'keep' });
  check('a part that cannot be written: nothing is kept, said, and the list is there again', !r.of('keep').length && r.w('vimp').step === 'review' && r.html().includes('Not added: The disk is full.') && r.html().includes('Add 4 sounds') && r.open.now === 1, [r.html().slice(0, 300), r.open]);
  await r.click({ vi: 'again' });
  check('... (the one film open there showed the words to look at: it is closed as the list goes)', r.open.now === 0 && r.w('vimp').step === 'choose', r.open);
  // The first cannot be written while the next two are still on their way: the fourth is not begun, and no film stays open for it.
  r = await review({ ...o, files: { 'My video.mp4': { ...told(VIDEO.map((x) => ({ ...x, right: true }))), film: 'avc' } }, server: { part: ({ id }) => (id === 'zelda-1' ? { ok: false, error: 'The disk is full.' } : new Promise((ok) => { r.w('setTimeout')(() => ok({ ok: true }), 300); })) } });
  const opened = r.open.all;
  await r.click({ vi: 'keep' });
  await r.pc.run(2000);
  check('... nor is more of it begun, or read again', same(r.of('part').map(([, x]) => x.id), ['zelda-1', 'zelda-2', 'rauru-1']) && r.open.now === 0 && r.open.all === opened + 1 && r.html().includes('Not added: The disk is full.'), [r.of('part').map(([, x]) => x.id), r.open, opened]);
  // A part is cut where a packet of the film begins, somewhat earlier than asked for: the memory is where it was, and how much of the file is before it is told.
  r = await review({ items: o.items, files: { 'My video.mp4': { ...told(VIDEO), film: 'avc', packet: 0.8 } } });
  const before = r.take().find((x) => x.id === 'zelda-1');
  await r.click({ vi: 'keep' });
  const kept = r.of('keep')[0][1].take.find((x) => x.id === 'zelda-1');
  check('a file that begins a little before what was asked for: the memory is where it was, and its place in the file by where that begins', same([before.from, before.to], [1.75, 22.5]) && Math.abs(before.talk[0][0] - 0.21) < 0.011
    && same([kept.from, kept.to, kept.long, kept.lead].map((x) => +x.toFixed(2)), [1.75, 22.5, 20.75, 1.75]) && Math.abs(kept.talk[0][0] - 0.21) < 0.011, [before.from, before.to, before.talk[0], kept.from, kept.to, kept.long, kept.lead, kept.talk[0]]);
  const second = r.of('keep')[0][1].take.find((x) => x.id === 'zelda-2'), cut_ = r.of('part').find(([, x]) => x.id === 'zelda-2')[2];
  check('... in the middle of the film: the lead is what was cut before it', near(second.lead, second.from - Math.floor(cut_[1] / 0.8) * 0.8, 0.001) && second.lead >= 4 && second.lead < 4.8, [second.from, second.lead, cut_]);
  for (const what of ['part', 'keep']) {
    for (const fails of [2, 99]) {
      let n = 0;
      r = await review({ ...o, server: { [what]: () => { if (n++ < fails) throw new (r.w('TypeError'))('Failed to fetch'); return { ok: true, kept: 4, words: 0, exact: 0 }; } } });
      r.body.fire('click', r.pc.on_({ vi: 'keep' }));
      await r.pc.run(20000);
      check(`a connection that comes to nothing (${what}, ${fails === 2 ? 'twice' : 'always'}): ${fails === 2 ? 'asked again, and kept' : 'said'}`, fails === 2 ? r.html().includes('4 sounds added') : r.html().includes('Not added: the app could not reach its server') && r.w('vimp').step === 'review', r.html().slice(0, 300));
    }
  }
  // Chosen in Windows' window: that is said while it is up; closed without a choice; and one that goes wrong on the way.
  const pick = async (server, slow = 0) => { const p = world({ ...o, server, slow }); p.body.fire('click', p.pc.on_({ vi: 'files' })); await p.pc.run(slow ? 10 : 100); return p; };
  r = await pick({}, 5000);
  check('files chosen in Windows\' own window: said that it is up', r.html().includes('Choose it in the window Windows has opened') && same(r.of('pick').map(([, b]) => b), [{ from: 'files' }]), r.html());
  r = await pick({});
  check('... then looked at', r.w('vimp').step === 'review' && r.take().length === 4, r.w('vimp').step);
  r = await pick({ pick: () => ({ ok: true, none: true }) });
  check('... none chosen: back where it was', r.w('vimp').step === 'choose' && r.w('vimp').note === '' && r.html().includes('Drop it here'), r.html().slice(0, 200));
  for (const [what, server] of [['the window cannot be opened', { pick: () => ({ ok: false, error: 'why it is' }) }], ['the sounds cannot be compared', { match: () => ({ ok: false, error: 'why it is' }) }], ['the words cannot be checked', { check: () => ({ ok: false, error: 'why it is' }) }]]) {
    const p = world({ items: [named('zelda-1', { text: true })], server });
    await p.click({ vi: 'files' });
    check(`${what}: said, and it can be tried again`, p.w('vimp').step === 'choose' && p.html().includes('<p class="vinote">why it is</p>'), [p.w('vimp').step, p.html().slice(0, 300)]);
  }
}

// ---- something wrong in a sound

async function wrongs() {
  const F = (id, from, to, more) => ({ id, from, to, like: 0.95, sure: true, again: false, ...more });
  const list_ = [{ id: 'zelda-1', secs: 20 }, { id: 'zelda-2', secs: 20 }, { id: 'zelda-3', secs: 12 }], END = [['end', 12, 8]], bad = { 'zelda-3': END };
  // A film whose first two memories are known by their sound and the others by their titles.
  const film_ = (list, wrong, more = {}, lang = 'en', heard = ['zelda-1', 'zelda-2']) => { const t = told(list, { lang }); return { items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...t, film: 'avc', found: t.found.filter((f) => heard.includes(f.id)), wrong } }, ...more }; };
  let r = await review(film_(list_, bad));
  const rows = r.of('listen').flatMap(([, b]) => b.rows);
  check('what is wrong with each is asked, at its place', same(rows.map((x) => [x.i, x.id]), [[0, 'zelda-1'], [0, 'zelda-2'], [0, 'zelda-3']]) && rows.every((x, k) => near(x.from, r.take()[k].from, 0.001) && near(x.to, r.take()[k].to, 0.001)), rows);
  check('one that was stopped while it was told: said, apart from the others, with what it is', said(r.take()) === '0:zelda-1 0:zelda-2 0:zelda-3' && r.html().includes(': 2 memories, known by') && r.html().includes('In the sound of this one something is wrong. Hear it there, put right what can be, and untick it, if you do not want so:')
    && r.html().includes('<span class="vwarn">Its last 8 seconds are missing.</span>') && /data-vipart="2" checked/.test(r.html()) && r.html().split('data-vipart').length === 2 && r.html().includes('In the sound of 1 something is wrong: below is what, and where.'), r.html().slice(0, 1500));
  await r.click({ vi: 'wrong', k: '2' }, { vicut: '0' });
  const heard_ = r.blobs.at(-1).bytes, part = r.take()[2];
  check('... heard there: from a little before it stops', near(heard_[1], part.from + 8, 0.01) && near(heard_[2], part.to, 0.01), [heard_, part.from, part.to]);
  await r.change({ vipart: '2' }, { checked: false }, { vicut: '0' });
  check('... and can be left out', said(r.take()) === '0:zelda-1 0:zelda-2', said(r.take()));
  check('... and the log is told how many', r.of('heard')[0][1].wrong === 1, r.of('heard')[0][1]);
  await r.change({ vipart: '2' }, { checked: true }, { vicut: '0' });
  await r.click({ vi: 'keep' });
  const kept = r.of('keep')[0][1].take;
  check('... kept with what is wrong with it, and of a whole one that nothing is', same(kept.map((x) => x.wrong), [[], [], END]), kept.map((x) => x.wrong));
  // (the game has a language for its texts and one for its voices)
  r = await review(film_(list_, bad, {}, 'fr'));
  check('... told in English under a French text: said too', r.html().includes('Its last 8 seconds are missing.'), r.html().slice(0, 500));
  for (const lang of ['fr', 'en']) {
    r = await review({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told(list_, { lang }), film: 'avc', found: [], wrong: bad } } });
    check(`... told in another language, under a text in ${lang === 'fr' ? 'that' : 'English'}: that cannot be told, and is not asked`, !r.of('listen').length && !r.html().includes('something is wrong') && said(r.take()) === '0:zelda-1 0:zelda-2 0:zelda-3' && r.take().every((x) => !('wrong' in x)), r.html().slice(0, 500));
  }
  // (one place in a recording in another language that was taken for an English memory does not make the others faulty)
  r = await review(film_(list_, { 'zelda-2': [['other', 0, 20]], ...bad }, {}, 'fr', ['zelda-1']));
  check('... most of whose memories are known by their titles alone: only the one known by its sound is asked about', same(r.of('listen').flatMap(([, b]) => b.rows).map((x) => x.id), ['zelda-1']) && !r.html().includes('something is wrong') && r.html().includes(': 3 memories, known by their sound or the titles in its pictures.'), [r.of('listen'), r.html().slice(0, 900)]);
  const have = MEM.map((m) => (m.id === 'zelda-3' ? { ...m, sound: 1 } : m));
  r = await review(film_(list_, bad, { memories: have }));
  check('... it does not take the place of a sound that is there, unless the player ticks it', said(r.take()) === '0:zelda-1 0:zelda-2' && r.html().includes('if you do not want so (not ticked, as you have a sound of it already):'), r.html().slice(0, 900));
  r = await review(film_([...list_, { id: 'zelda-4', secs: 9 }], { ...bad, 'zelda-4': [['start', 0, 3]] }, { memories: have }));
  check('... two of them, one of which is there', said(r.take()) === '0:zelda-1 0:zelda-2 0:zelda-4' && r.html().includes('In the sound of these something is wrong. Hear them there, put right what can be, and untick those you do not want so (1 is not ticked, as you have a sound of it already):'), r.html().slice(0, 900));
  r = await review(film_(list_, { 'zelda-3': [['more', 5, 1.5]] }, { memories: have }));
  check('... with something else heard in it, but whole: ticked all the same', said(r.take()) === '0:zelda-1 0:zelda-2 0:zelda-3' && r.html().includes('At 0:05 something else is heard for 1.5 seconds.'), r.html().slice(0, 900));

  // Where its start or its end is missing, what is heard there is its neighbour's: it begins and ends with what there is of it.
  const full = (await review(film_(list_, {}))).take(), pair = (x) => [x.from, x.to], off = (x, k) => pair(x).map((v, j) => +(v - pair(full[k])[j]).toFixed(3)), long = full[1].to - full[1].from;
  // (bits: [from, to, how loud] of what is heard at some moments of its part instead of its voice, from the part's beginning on)
  const cut = async (wrong, place, bits = []) => {
    const f = film_(list_, { 'zelda-2': wrong }), film = f.files['a.mp4']; film.places = { 'zelda-2': place };
    for (const [a, b, loud] of bits) film.levels.fill(loud, Math.round((full[1].from + a) * 50), Math.round((full[1].from + b) * 50));
    r = await review(f);
    return r.take()[1];
  }, HUSH = 0.0003, told_ = (x) => x.wrong.map(([kind, at, secs]) => [kind, +at.toFixed(1), secs]);
  let one_ = await cut([['start', 3, 5], ['gap', 9, 1]], [3, long], [[1, 3, HUSH]]);
  check('one whose first seconds are missing: it begins a little before what there is of it, and what is wrong is told from there', same(off(one_, 1), [2.75, 0]) && near(one_.long, long - 2.75, 0.001) && same(one_.wrong.map(([k, a, n]) => [k, +a.toFixed(3), n]), [['start', 0.25, 5], ['gap', 6.25, 1]]), [off(one_, 1), one_]);
  one_ = await cut([['start', 3, 5], ['gap', 9, 1]], [3, long]);
  check('... another voice right up to it: with its own first moment', near(off(one_, 1)[0], 3, 0.021) && off(one_, 1)[1] === 0 && same(told_(one_), [['start', 0, 5], ['gap', 6, 1]]), [off(one_, 1), one_]);
  one_ = await cut([['end', 15, 5]], [0.25, 15], [[15, 17, HUSH]]);
  check('... whose last are: it ends a little after', off(one_, 1)[0] === 0 && near(one_.to - one_.from, 15.5, 0.001) && same(one_.wrong, [['end', 15, 5]]), [off(one_, 1), one_]);
  one_ = await cut([['end', 15, 5]], [0.25, 15]);
  check('... another voice right after it: with its own last moment', off(one_, 1)[0] === 0 && near(one_.to - one_.from, 15, 0.021), [off(one_, 1), one_]);
  one_ = await cut([['start', 3, 2], ['end', 15, 2]], [3, 15], [[1, 3, HUSH], [15, 17, HUSH]]);
  check('... both', near(one_.to - one_.from, 12.75, 0.001) && same(one_.wrong.map((w) => +w[1].toFixed(3)), [0.25, 12.25]), one_);
  one_ = await cut([['gap', 9, 1]], [3, 15], [[0, 3, HUSH], [15, long, HUSH]]);
  check('... something else wrong in it: it stays as long as it was', same(off(one_, 1), [0, 0]) && same(one_.wrong, [['gap', 9, 1]]), [off(one_, 1), one_]);

  // Nor does what else is heard right beside a memory go with it, whole or not: an effect between two narrators, a click as a phone begins to
  // tell. The first word of this one is 0.25 s after its part begins, its last ends half a second before the part does.
  one_ = await cut([], [0.25, long - 0.5], [[-0.25, 0.25, 0.1]]);
  check('an effect right up to its first word stays out of it', near(off(one_, 1)[0], 0.25, 0.021) && off(one_, 1)[1] === 0 && same(one_.wrong, []), [off(one_, 1), one_]);
  one_ = await cut([], [0.25, long - 0.5], [[0.1, 0.14, 0.02], [long - 0.3, long, 0.3]]);
  check('... so do a click before it and the next one\'s first word after it', off(one_, 1)[0] >= 0.13 && off(one_, 1)[0] <= 0.25 && off(one_, 1)[1] <= -0.3 && off(one_, 1)[1] >= -0.5, [off(one_, 1), one_]);
  one_ = await cut([], null, [[-0.25, 0.25, 0.1]]);
  check('... where it is not known where the memory is: nothing is cut', same(off(one_, 1), [0, 0]), [off(one_, 1), one_]);
  // The same moment by moment: a memory from 2 s to 5 s, its part from 1.75 to 5.5.
  const alone = (bits, floor = HUSH) => {
    const l = flat([[2, floor], [3, 0.3], [2, floor]]);
    for (const [a, b, loud] of bits) l.fill(loud, Math.round(a * 50), Math.round(b * 50));
    const { from, to } = r.w('voiceAlone')(l, 2, 5, 1.75, 5.5);
    return [+from.toFixed(2), +to.toFixed(2)];
  }, among = ([from, to], a, b) => from >= a[0] && from <= a[1] && to >= b[0] && to <= b[1], [BEGIN, ENDING] = [[1.75, 1.75], [5.5, 5.5]];
  for (const [what, bits, a, b, floor] of [
    ['only silence beside it: all of the part', [], BEGIN, ENDING],
    ['a hiss, 30 dB under its voice: all of the part', [], BEGIN, ENDING, 0.0095],
    ['a hiss that swells a little: all of the part', [[1.75, 1.85, 0.013], [5.2, 5.4, 0.013]], BEGIN, ENDING, 0.007],
    // (a microphone before a loudspeaker: what is heard beside the memory is in its own pauses too)
    ['a hiss only 20 dB under it, in its pauses too: all of the part', [[3, 3.3, 0.03], [4, 4.3, 0.03]], BEGIN, ENDING, 0.03],
    ['... and the first word of another after it: to between the two', [[3, 3.3, 0.03], [4, 4.3, 0.03], [5.24, 7, 0.3]], BEGIN, [5, 5.24], 0.03],
    ['something as loud as that right up to it, and silence in its pauses: its own first moment', [[1.44, 2, 0.03], [3, 3.3, HUSH], [4, 4.3, HUSH]], [2, 2], ENDING],
    ['a rustle 45 dB under it, hardly to be heard: all of the part', [[1.86, 1.9, 0.0017], [5.1, 5.14, 0.0017]], BEGIN, ENDING],
    ['a click before it: from between the two', [[1.86, 1.9, 0.02]], [1.9, 2], ENDING],
    ['a click before it, and its first word a little before its place: from between the two', [[1.86, 1.9, 0.02], [1.96, 2, 0.1]], [1.9, 1.96], ENDING],
    ['a click after it: to between the two', [[5.1, 5.14, 0.02]], BEGIN, [5, 5.1]],
    ['the last word of another before it, a pause between: from the pause', [[1.5, 1.84, 0.3]], [1.84, 2], ENDING],
    ['the first word of another after it: to the pause', [[5.24, 7, 0.3]], BEGIN, [5, 5.24]],
    ['an effect right up to it: its own first moment', [[1.44, 2, 0.1]], [2, 2], ENDING],
    ['... right after it: its own last', [[5, 5.56, 0.1]], BEGIN, [5, 5]],
    // (a stutter has moved its first or its last word: 0.13 s at most in the recording that was measured)
    ['its first word begins a little before its place: nothing is cut', [[1.86, 2, 0.2]], BEGIN, ENDING],
    ['its last word ends a little after: nor there', [[5, 5.14, 0.2]], BEGIN, ENDING],
    ['silence where its first moment should be: its place is not that exact, nothing is cut', [[1.44, 2, 0.1], [2, 2.14, HUSH]], BEGIN, ENDING],
    ['... where its last should', [[4.86, 5, HUSH], [5, 5.56, 0.1]], BEGIN, ENDING],
  ]) check(`beside a memory, ${what}`, among(alone(bits, floor), a, b), alone(bits, floor));
  one_ = await cut([['other', 0, 20]], null);
  check('... it is not there at all: so too, and it is said', same(off(one_, 1), [0, 0]) && r.html().includes('This is not the memory, or hardly anything of it.'), [off(one_, 1), r.html().slice(0, 900)]);

  // A sound file, by its sound.
  const at = (from, to, long = 24) => ({ levels: flat([[from + 0.001, 0], [to - from, 0.3], [long - to, 0]]), found: [F('zelda-1', from, to)] }), one = (f, more = {}) => review({ items: [{ name: 'a.mp3' }], files: { 'a.mp3': f }, ...more }), start = { wrong: { 'zelda-1': [['start', 0, 1], ['gap', 7.3, 2.5]] } };
  r = await one({ ...at(0, 19.4), ...start });
  check('a file with something wrong in it: to be checked, with what it is', said(r.take()) === '0:zelda-1' && /To check <small>1/.test(r.html()) && r.html().includes('<span class="vwarn">Its first second is missing; at 0:07 it stops for 2.5 seconds.</span> <a data-vi="wrong">'), r.html().slice(0, 1500));
  await r.click({ vi: 'wrong' }, { vifile: '0' });
  check('... heard there', r.w('vimpAudio').src.includes('i=0') && r.w('vimpAudio').currentTime < 1, [r.w('vimpAudio').src, r.w('vimpAudio').currentTime]);
  r = await one({ ...at(0, 19.4), wrong: { 'zelda-1': [['skip', 9, 1.2]] } });
  await r.click({ vi: 'wrong' }, { vifile: '0' });
  check('... in the middle of it: from two seconds before', near(r.w('vimpAudio').currentTime, 7, 0.1), r.w('vimpAudio').currentTime);
  r = await one({ ...at(1, 20.4), wrong: { 'zelda-1': [['start', 3.4, 2.5], ['gap', 9, 1]] }, places: { 'zelda-1': [3.4, 20.4] } });
  check('... all of a file is taken, whatever is missing: it is kept as it is, and where the rest is wrong is told by the file\'s own time', said(r.take()) === '0:zelda-1' && !('from' in r.take()[0]) && same(r.take()[0].wrong, [['start', 3.4, 2.5], ['gap', 9, 1]]) && r.html().includes('at 0:09 it stops for 1 second.'), [r.take()[0], r.html().slice(0, 900)]);
  r = await one({ ...at(0, 19.4), ...start, found: [F('zelda-1', 0, 19.4, { sure: false, like: 0.76 })] });
  check('... one that only sounds a little like it: which one it is comes first', !r.of('listen').length && r.html().includes('It sounds a little like this one. Is it?') && !r.html().includes('is missing'), r.html().slice(0, 500));
  r = await review({ items: [named('zelda-5')], files: { 'zelda-5.mp3': { ...at(0, 19.4), ...start } } });
  check('... beside what else is to be said of it', r.html().includes('Its name says Zelda 005, but this is what it sounds like. <span class="vwarn">Its first second is missing;'), r.html().slice(0, 900));
  r = await review({ items: [named('zelda-5')], files: { 'zelda-5.mp3': { ...PLAIN, wrong: { 'zelda-5': END } } } });
  check('... known by its name alone: not asked, as it may be in another language', !r.of('listen').length && !('wrong' in r.take()[0]), r.of('listen'));
  // For one memory: not added without a word.
  const lone = { one: 'zelda-1', items: [{ name: 'a.mp3' }], files: { 'a.mp3': { ...at(0, 19.4), wrong: { 'zelda-1': END } } } };
  r = await review(lone);
  check('... asked for from its row: shown first, and added when the player says so', !r.of('keep').length && r.w('vimp').step === 'review' && r.html().includes('Its last 8 seconds are missing.') && r.html().includes('Add 1 sound<'), r.html().slice(0, 500));
  await r.click({ vi: 'keep' });
  check('... then it is', said(r.of('keep')[0][1].take) === '0:zelda-1');
  r = await review({ ...lone, server: { keep: () => ({ ok: false, error: 'The disk is full.' }) } });
  await r.click({ vi: 'keep' });
  check('... or cannot be: the list is there again', r.w('vimp').step === 'review' && r.html().includes('Not added: The disk is full.') && r.html().includes('Add 1 sound<'), r.html().slice(0, 500));
  // By hand another one: what was wrong with the first says nothing of it.
  r = await one({ ...at(0, 19.4), ...start });
  await r.change({ viid: '' }, { value: 'rauru 1' }, { vifile: '0' });
  check('... said to be another: nothing is known of that', said(r.take()) === '0:rauru-1' && !r.html().includes('is missing') && !('wrong' in r.take()[0]), r.html().slice(0, 500));
  // Very many: asked in lots.
  const many = Array.from({ length: 45 }, (_, k) => M('Zelda', k + 1));
  r = await review({ memories: many, items: many.map((m, k) => ({ name: `${k}.mp3` })), files: Object.fromEntries(many.map((m, k) => [`${k}.mp3`, { ...PLAIN, found: [F(m.id, 0.5, 4.5)], wrong: k === 30 ? { [m.id]: END } : {} }])), ms: 3000 });
  check('many of them: asked in lots, each answer where it belongs', same(r.of('listen').map(([, b]) => b.rows.length), [20, 20, 5]) && same(r.w('vimp').rows.filter((x) => x.wrong.length).map((x) => x.id), ['zelda-31']), r.of('listen').map(([, b]) => b.rows.length));

  // The same memory in several: a whole one before one with something missing, a clear one before a poor one, else the first; a file of its own first.
  const two = async (a, b, items = [{ name: 'a.mp4', film: true }, { name: 'b.mp4', film: true }]) => {
    const t = ({ wrong, ...o }) => { const x = told([{ id: 'zelda-1', secs: 20, ...o }, { id: 'zelda-6', secs: 20 }]); return { ...x, film: 'avc', wrong: wrong ? { 'zelda-1': wrong } : {} }; };
    const x = await review({ items, files: { 'a.mp4': t(a), 'b.mp4': t(b), 'zelda-1.mp3': { ...at(0, 19.4), wrong: { 'zelda-1': END } } } });
    return said(x.take()).split(' ').sort().join(' ') + (/of them ha(s|ve) a file of/.test(x.html()) ? ' own' : '');
  };
  const four = [await two({}, {}), await two({ wrong: END }, {}), await two({ like: 0.82 }, {}), await two({ wrong: END }, { like: 0.82 }), await two({ wrong: [['more', 3, 2]] }, {})];
  check('one memory in two films: the whole one, the clear one, or the first', same(four, ['0:zelda-1 0:zelda-6', '0:zelda-6 1:zelda-1', '0:zelda-6 1:zelda-1', '0:zelda-6 1:zelda-1', '0:zelda-1 0:zelda-6']), four);
  const files = [{ name: 'a.mp4', film: true }, named('zelda-1')];
  check('... and in a file of its own with something missing: the film\'s', await two({}, {}, files) === '0:zelda-1 0:zelda-6', await two({}, {}, files));
  // Cut at its pauses, a recording's language is not known.
  r = await review({ items: [{ name: 'Rauru 1-2.mp3', who: 'Rauru', span: [1, 2] }], files: { 'Rauru 1-2.mp3': { levels: flat([[1, 0], [6, 0.3], [2, 0], [9, 0.25], [1, 0]]), wrong: { 'rauru-1': END } } } });
  check('... not one that was cut at its pauses', !r.of('listen').length && r.html().includes('falls into 2 parts'), r.html().slice(0, 500));
  // Said by the player to be a memory that is in a film too: the player's.
  const t = told([{ id: 'zelda-1', secs: 20 }, { id: 'zelda-6', secs: 20 }]);
  r = await review({ items: [{ name: 'a.mp4', film: true }, { name: 'b.mp3' }], files: { 'a.mp4': { ...t, film: 'avc' }, 'b.mp3': PLAIN } });
  const before = said(r.take());
  await r.change({ viid: '' }, { value: 'zelda 6' }, { vifile: '1' });
  check('one the player says a file is: that file, whatever a film holds', before === '0:zelda-1 0:zelda-6' && said(r.take()).split(' ').sort().join(' ') === '0:zelda-1 1:zelda-6' && r.html().includes('1 of them has a file of its own in this list: that one is taken.'), [before, said(r.take())]);
}

// ---- a file for one memory, asked for from its row

async function single() {
  const one = 'zelda-3';
  let r = await review({ one, items: [{ name: 'anything.mp3', id: 'zelda-1' }] });
  check('a sound for one memory: that one, whatever its name, kept at once', r.of('keep').length === 1 && said(r.of('keep')[0][1].take) === '0:zelda-3' && !r.of('part').length, r.of('keep'));
  r = await review({ one, items: [{ name: 'anything.mp3' }], server: { keep: () => ({ ok: false, error: 'The disk is full.' }) } });
  check('... which cannot be written: said where it was asked for', r.w('vimp').step === 'choose' && r.html().includes('Not added: The disk is full.') && r.html().includes('Drop its file here'), r.html().slice(0, 300));
  r = await review({ one, items: [{ name: 'anything.mp3' }], files: { 'anything.mp3': { broken: true } } });
  check('... that cannot be played: said, and asked again', !r.of('keep').length && r.w('vimp').step === 'choose' && r.html().includes('anything.mp3: This file cannot be played here.'), r.html().slice(0, 300));
  r = await review({ one, look: { words: ['zelda-1'] } });
  check('... a text: said where that goes', !r.of('keep').length && r.html().includes('That is a text: add it under Sound files'), r.html().slice(0, 300));
  r = await review({ one });
  check('... nothing of the kind', r.html().includes('That is no sound or video the app can play.'), r.html().slice(0, 300));
  r = await review({ one, items: [{ name: 'a.mp3' }], files: { 'a.mp3': { ...PLAIN, found: [{ id: 'zelda-4', from: 0.5, to: 4.5, like: 0.95, sure: true }] } } });
  check('... another one\'s sound: said, and not kept', !r.of('keep').length && r.html().includes('That sounds like Zelda 004, not this one.'), r.html().slice(0, 300));
  r = await review({ one, items: [{ name: 'a.mp3' }], files: { 'a.mp3': { ...PLAIN, found: [{ id: 'zelda-4', from: 0.5, to: 4.5, like: 0.75, sure: false }] } } });
  check('... only a little like another one: the player says which it is', said(r.of('keep')[0][1].take) === '0:zelda-3');
  const much = { levels: flat([[2, 0], [20, 0.3], [40, 0.2]]), found: [{ id: one, from: 2, to: 22, like: 0.95, sure: true, again: false }] };
  r = await review({ one, items: [{ name: 'a.mp3' }], files: { 'a.mp3': much } });
  check('... that is one stretch of a sound file: cut out of it', r.of('part').length === 1 && parted(r.of('keep')[0][1].take) === 'zelda-3 1.75 22.5', r.of('part', 'keep'));
  const all = { ...told([{ id: 'zelda-2', secs: 20 }, { id: 'zelda-3', secs: 20 }, { id: 'zelda-4', secs: 20 }]), film: 'avc' };
  r = await review({ one, items: [{ name: 'all.mp4', film: true }], files: { 'all.mp4': all } });
  check('... a video of many: that one is cut out, with its words', parted(r.of('keep')[0][1].take) === 'zelda-3 24.75 45.5' && r.of('part').length === 1 && r.of('picture').every(([, p]) => p.id === 'zelda-3'), [r.of('keep')[0], r.of('part')]);
  r = await review({ one, items: [{ name: 'all.mp4', film: true }], files: { 'all.mp4': { ...all, shows: all.shows.map((s) => ({ ...s, right: false })) } } });
  check('... whose words are not right: shown first', !r.of('keep').length && r.w('vimp').step === 'review' && r.html().includes('Words to look at <small>1</small>'), r.html().slice(0, 400));
  const clip = told([{ id: 'zelda-5', secs: 20 }], { lang: 'fr' });
  r = await review({ one, items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...clip, found: [], film: 'avc' } } });
  check('... a video in another language, with another one\'s title: said', !r.of('keep').length && r.html().includes('That sounds like Zelda 005, not this one.'), r.html().slice(0, 300));
  r = await review({ one, items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...told([{ id: one, secs: 20 }], { lang: 'fr' }), found: [], film: 'avc' } } });
  check('... with its own title: kept', r.of('keep').length === 1 && parted(r.of('keep')[0][1].take) === 'zelda-3 1.71 22.54' && r.of('picture').every(([, p]) => p.lang === 'fr'), r.html().slice(0, 300));
  const three = { ...told([{ id: 'zelda-1', secs: 20 }, { id: one, secs: 20 }, { id: 'zelda-5', secs: 20 }], { lang: 'fr' }), found: [], film: 'avc' };
  r = await review({ one, items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': three } });
  check('... one of three in such a video: that one is cut out', r.of('keep').length === 1 && parted(r.of('keep')[0][1].take) === 'zelda-3 24.71 45.54', [r.html().slice(0, 300), r.take()]);
  r = await review({ one: 'zelda-6', items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': three } });
  check('... none of the three: said', !r.of('keep').length && /That sounds like Zelda 00[135], not this one\./.test(r.html()), r.html().slice(0, 300));
  r = await review({ one, items: [{ name: 'a.mp3' }, { name: 'b.mp3' }] });
  check('... two files for one memory: the first alone', same(Object.keys(r.of('match')[0][1].levels), ['0']) && said(r.of('keep')[0][1].take) === '0:zelda-3', r.of('match').map(([, b]) => Object.keys(b.levels)));
  r = await review({ one, items: [{ name: 'Zelda 2-4.mp3', who: 'Zelda', span: [2, 4] }], files: { 'Zelda 2-4.mp3': { levels: levels([[350, 0.3], [2, 0], [350, 0.3]]) } } });
  check('... a long recording in which it is not known: nothing is taken, the player shows where it is', !r.of('keep').length && r.w('vfix').id === 'zelda-3' && r.html().includes('class="vm vfix"') && r.html().includes('Take it from there'), [r.of('keep').length, r.w('vfix').id, r.html().slice(0, 300)]);
  // (another memory is being put right by then)
  const o_ = { one, items: [{ name: 'Zelda 2-4.mp3', who: 'Zelda', span: [2, 4] }], files: { 'Zelda 2-4.mp3': { levels: levels([[350, 0.3], [2, 0], [350, 0.3]]) } } };
  r = world(o_);
  r.w('vfix').id = 'zelda-1';
  r.w('voiceImportRead')(r.looked, r.w('vimp').turn).catch(() => null);
  await r.pc.run(100);
  const stays = r.w('vfix').id;
  r.w('vfix').id = null;
  r.w('voiceImportDraw')();
  check('... while another memory is being put right: that stays, and the list asks then', stays === 'zelda-1' && !r.of('keep').length && r.html().includes('It is longer than any memory. <a data-vi="fix">Show where it begins and ends</a>') && r.take().length === 0, [stays, r.html().slice(0, 900)]);
  await r.click({ vi: 'fix' }, { vifile: '0' });
  check('... pressed: its page', r.w('vfix').id === 'zelda-3' && r.html().includes('Take it from there'), r.html().slice(0, 300));
}

// ---- the player does something else while an import goes on

async function meanwhile() {
  const running = (more = {}) => { const r = world({ items: [named('zelda-1')], slow: 300, ...more }); r.w('voiceImportRead')(r.looked, r.w('vimp').turn).catch(() => null); return r; };
  let r = running();
  await r.pc.run(3000);
  check('(watched: its list comes up)', r.w('vimp').step === 'review' && r.drawn.at(-1) === 'voice review', r.drawn);

  r = running();
  await r.pc.run(100);
  const n = r.drawn.length;
  r.w('book').view = 'compendium';
  r.w.$('bookbody').scrollTop = 700;
  await r.pc.run(3000);
  check('another page of the book is up: it is left alone, the import comes to its list', r.w('vimp').step === 'review' && r.drawn.length === n && r.w.$('bookbody').scrollTop === 700, [r.drawn, r.w.$('bookbody').scrollTop]);
  const over = (view, hidden, step) => {
    Object.assign(r.w('vimp'), { step });
    r.w('book').view = view;
    r.w.$('book').hidden = hidden;
    const e = { dataTransfer: { types: ['Files'], items: [], dropEffect: '' }, stopped: 0, preventDefault() { this.stopped++; } };
    r.w.fire('dragover', e);
    return e.stopped === 1 && e.dataTransfer.dropEffect;
  };
  const got = [over('voice', false, 'choose'), over('voice', false, 'review'), over('voice', false, 'reading'), over('voice', false, 'dialog'), over('compendium', false, 'choose'), over('voice', true, 'choose')];
  for (const x of r.w('vimp').cuts.values()) x.on = false;
  for (const x of r.w('vimp').rows) x.take = false;
  got.push(over('voice', false, 'review'));
  check('files dropped: taken where its page is up and waits for them, not on a list with something in it, and nowhere opened in the app\'s place', got.join() === 'copy,none,none,none,none,none,copy', got);

  // Given up at any moment of a film's import: nothing more is asked for, no film stays open, and the next one is not touched by it.
  const bad = [], french = { ...told([{ id: 'zelda-1', secs: 20 }, { id: 'rauru-2', secs: 15 }], { lang: 'fr' }), found: [] };
  for (let k = 0; k <= 50; k++) {
    const ms = (k >> 1) * 250 + 20;
    r = running({ items: [{ name: 'a.mp4', film: true }], files: { 'a.mp4': { ...(k & 1 ? french : told(VIDEO)), film: 'avc' } } });
    await r.pc.run(ms);
    r.w('voiceImportOpen')(r.w('voice').byId.get('zelda-2'));
    const asked = r.asked.length;
    await r.pc.run(6000);
    const more = r.asked.slice(asked).map(([k]) => k);
    if (r.open.now || r.w('vimp').step !== 'choose' || r.w('vimp').one !== 'zelda-2' || more.length > 4 || r.w('vimp').words.size || r.w('vimp').cuts.size) bad.push([k & 1 ? 'fr' : 'en', ms, r.open.now, r.w('vimp').step, more, r.w('vimp').words.size, r.w('vimp').cuts.size]);
  }
  check('given up at any moment: nothing of it is left, and no film open', !bad.length, bad);
  const slow = running({ items: [named('zelda-1')], getJSON: () => new Promise((ok) => { slow.w('setTimeout')(() => ok(slow.pc.public()), 500); }) });
  await slow.pc.run(3000);
  const keeps = slow.w('voiceImportKeep')();
  await slow.pc.run(400);
  slow.w('voiceImportOpen')(slow.w('voice').byId.get('zelda-2'));
  await slow.pc.run(1000);
  await keeps;
  check('another one opened just as the last is being finished: it is not closed by it', slow.w('vimp').open && slow.w('vimp').step === 'choose' && slow.w('vimp').one === 'zelda-2', slow.w('vimp').step);
}

(async () => {
  reading();
  cutting();
  silences();
  for (const part of [small, list, which, long, film, scenes, titles, words, windowsReads, hearing, dropping, keeping, wrongs, single, meanwhile]) await part();
  done();
})();
