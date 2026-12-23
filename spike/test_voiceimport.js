// Checks the bringing in of the player's sound files on the page (app/web/voiceimport.js), on a made-up browser (voicekit.js)
// and made-up sounds: where someone speaks in a sound and how loud it is along the way; a long recording cut into its
// memories at the pauses between them, or not where they do not stand out; an MP3 read by its frames, piece by piece; and
// the list the player agrees to: what is ticked, what is put right by hand, one file for each memory, a full set taken in
// its order, what is sent to be kept, and that no title of a memory not found yet is given away.
//
//   node spike/test_voiceimport.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done } = require('./jskit');
const { desk } = require('./voicekit');

const M = (who, no, more = {}) => ({ id: `${who.toLowerCase()}-${no}`, who, no, pos: [no, 200, 0], layer: { Zelda: 'surface', Rauru: 'sky', Kohga: 'depths' }[who], title: `Secret ${who} ${no}`, found: 0, ...more });
const near = (a, b, by) => Math.abs(a - b) <= by;
const spans = (got, want, by) => !!got && got.length === want.length && got.every(([a, b], k) => near(a, want[k][0], by) && near(b, want[k][1], by));
const w0 = desk({ memories: [M('Zelda', 1)], feed: 0 }).open();

// ---- sounds: [seconds, how loud (0 to 1)] one after another, over a hiss

const RATE = 8000;
function pcm(parts, hiss = 0.0005) {
  const out = [];
  let r = 7;
  for (const [secs, loud] of parts) {
    for (let k = 0; k < secs * RATE; k++) {
      r = (r * 16807) % 2147483647;
      out.push(loud * Math.sin(k * 0.7) + hiss * (r / 1073741823 - 1));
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
  const l = w0('voiceLevels'), two = [];
  const whole = pcm([[3, 0.3]]);
  l(whole.subarray(0, 1.2 * RATE), RATE, two, 0);
  l(whole.subarray(1.2 * RATE), RATE, two, 1.2);
  check('read in two pieces: as in one', JSON.stringify(two) === JSON.stringify(l(whole, RATE)) && near(two[10], 0.3 / Math.SQRT2, 0.01), [two.length, two[10]]);
  const shape = w0('voiceShapeOf')(levels([[1, 0], [1, 0.5], [1, 0], [1, 0.1]], 0));
  check('its picture: 72 digits, 0 silent, 9 its loudest', /^\d{72}$/.test(shape) && shape.slice(1, 17) === '0'.repeat(16) && shape.slice(19, 35) === '9'.repeat(16) && shape[60] === '4' && shape[45] === '0', shape);
}

// ---- a long recording

function cutting() {
  const cuts = w0('voiceCuts');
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
}

// ---- an MP3's frames

const FRAME = { bytes: [0xff, 0xfb, 0x90, 0x00], size: 417, secs: 1152 / 44100 };                // MPEG 1, 128 kbit/s, 44.1 kHz
function mp3(n, { tag = 0, pad = false, head = FRAME.bytes, size = FRAME.size } = {}) {
  const parts = [];
  if (tag) parts.push(Uint8Array.from([0x49, 0x44, 0x33, 4, 0, 0, tag >> 21 & 127, tag >> 14 & 127, tag >> 7 & 127, tag & 127]), new Uint8Array(tag).fill(0xff));
  for (let k = 0; k < n; k++) {
    const f = new Uint8Array(size + (pad && k % 2 ? 1 : 0));
    f.set([head[0], head[1], head[2] | (pad && k % 2 ? 2 : 0), head[3]]);
    f[10] = k & 127;
    parts.push(f);
  }
  const out = new Uint8Array(parts.reduce((s, p) => s + p.length, 0));
  let at = 0;
  for (const p of parts) { out.set(p, at); at += p.length; }
  return out;
}

async function frames() {
  const frame = (...b) => w0('voiceMp3Frame')(Uint8Array.from(b), 0), is = (f, size, secs) => !!f && f.size === size && near(f.secs, secs, 1e-9);
  check('MPEG 1: 128 kbit/s at 44.1 kHz, and padded', is(frame(0xff, 0xfb, 0x90, 0), 417, 1152 / 44100) && is(frame(0xff, 0xfb, 0x92, 0), 418, 1152 / 44100), frame(0xff, 0xfb, 0x90, 0));
  check('... 320 at 48', is(frame(0xff, 0xfb, 0xe4, 0), 960, 0.024));
  check('MPEG 2: 64 at 24; MPEG 2.5: 32 at 11.025', is(frame(0xff, 0xf3, 0x84, 0), 192, 0.024) && is(frame(0xff, 0xe3, 0x40, 0), 208, 576 / 11025), [frame(0xff, 0xf3, 0x84, 0), frame(0xff, 0xe3, 0x40, 0)]);
  check('no frame: another layer, no rate, no bit rate, a version there is none of, other bytes', [[0xff, 0xfd, 0x90, 0], [0xff, 0xfb, 0x9c, 0], [0xff, 0xfb, 0x00, 0], [0xff, 0xfb, 0xf0, 0], [0xff, 0xeb, 0x90, 0], [0xfe, 0xfb, 0x90, 0], [0x49, 0x44, 0x33, 4]].every((b) => frame(...b) === null));
  const start = w0('voiceMp3Start'), tagged = mp3(5, { tag: 3000 });
  check('past a tag, whatever is in it', start(tagged) === 3010 && start(mp3(5)) === 0, start(tagged));
  const junk = new Uint8Array(700); junk.set([0xff, 0xfb, 0x90, 0], 100);
  const odd = new Uint8Array(700 + 417 * 4); odd.set(junk); odd.set(mp3(4), 700);
  check('past bytes that only look like one', start(odd) === 700, start(odd));
  check('none in something else', start(new Uint8Array(5000)) === -1);

  // A file of some 11 MB with a picture of 2 MB before its sound, asked for in pieces of 4: how long it is, and where each
  // frame is (one of 417 bytes and one of 418 in turn).
  const n = 22000, TAG = 2200001, file = mp3(n, { tag: TAG, pad: true }), asked = [], place = (k) => 10 + TAG + Math.floor(k / 2) * 835 + (k % 2) * 417;
  const pc = desk({ memories: [M('Zelda', 1)], feed: 0 }), w = pc.open({
    fetch: async (url, o) => { const [, a, b] = /bytes=(\d+)-(\d+)/.exec(o.headers.Range); asked.push([+a, +b]); return { arrayBuffer: async () => file.slice(+a, +b + 1).buffer }; } });
  let heard = 0;
  w('globalThis').decoded = async (bytes) => {
    const b = new Uint8Array(bytes);
    let k = 0, i = 0;
    for (; i < b.length; k++) i += w0('voiceMp3Frame')(b, i).size;
    heard += k;
    if (i !== b.length) throw new Error('a frame is cut');
    return { pcm: new Float32Array(Math.round(k * FRAME.secs * 8000)).fill(0.2), rate: 8000, long: k * FRAME.secs };
  };
  w('voiceDecode = decoded');
  const parts = [];
  const got = await w('voiceReadMp3')('/x', file.length, (share) => parts.push(share));
  check('an MP3 of 9 min in three pieces: none of its frames cut or left out', asked.length === 3 && asked[1][0] === asked[0][1] + 1 && asked[2][1] === file.length - 1 && heard === n, [asked, heard]);
  check('... its length, and a level for each fiftieth of a second', got && near(got.long, n * FRAME.secs, 0.001) && near(got.levels.length, got.long / 0.02, 3) && near(got.levels[1000], 0.2, 0.001) && near(got.levels.at(-9), 0.2, 0.001), got && [got.long, got.levels.length]);
  const t = got.times;
  const off = t.findIndex(([at, s], k) => at !== place(k) || !near(s, k * FRAME.secs, 0.001));
  check('... where each frame is, and the end', t.length === n + 1 && off === -1 && t.at(-1)[0] === file.length, [t.length, off, t[off]]);
  check('... and how far it has come is told', parts.length === 3 && parts.at(-1) === 1 && parts[0] < parts[1], parts);
  const [a, b] = w('voiceBytes')(t, 100, 110), at = (x) => t.find((f) => f[0] === x)[1];
  check('the bytes of a part: whole frames that hold it, and no more', at(a) <= 100 && at(a) > 100 - FRAME.secs - 1e-6 && at(b) >= 110 - 1e-6 && at(b) < 110 + 2 * FRAME.secs, [at(a), at(b)]);
  check('... to the very end', w('voiceBytes')(t, 500, 1e6)[1] === file.length && w('voiceBytes')(t, 0, 1)[0] === place(0));
  // One of its pieces damaged: what comes after it stands where it belongs.
  let k = 0;
  const good = w('decoded');
  w('globalThis').decoded = async (bytes) => { if (k++ === 1) throw new Error('damaged'); return good(bytes); };
  w('voiceDecode = decoded');
  const hurt = await w('voiceReadMp3')('/x', file.length, () => {});
  const silent = hurt && hurt.levels.filter((l) => l === 0).length;
  check('one with a damaged stretch: silent there, the rest in its place', hurt && hurt.levels.length === got.levels.length && hurt.levels.every(Number.isFinite) && hurt.levels[1000] > 0.19 && hurt.levels.at(-1000) > 0.19 && near(silent * 0.02, 4194304 / 417.5 * FRAME.secs, 1), [hurt && hurt.levels.length, silent]);
  w('globalThis').decoded = async () => ({ pcm: new Float32Array(100), rate: 8000, long: 0.0125 });
  w('voiceDecode = decoded');
  check('one whose frames are not what is heard in it: not gone by them', await w('voiceReadMp3')('/x', file.length, () => {}) === null);
  const other = pc.open({ fetch: async () => ({ arrayBuffer: async () => new Uint8Array(9000).fill(65).buffer }) });
  check('one without a frame in it, of another kind for all its name: not either', await other('voiceReadMp3')('/x', 9000, () => {}) === null);
}

// ---- the list

const ROWS = (names) => names.map((n, i) => ({ i, name: n[0], size: 1000, id: n[1] || null, sure: !!n[2], how: n[3] || '', who: n[4] || null, span: n[5] || null, note: '', text: !!n[6], again: false }));
async function review(items, { read = {}, memories, order = null, words = [], one = null, state = {} } = {}) {
  const pc = desk({ memories, feed: 0 }), kept = [];
  const drawn = [], w = pc.open({ postJSON: async (url, what) => { kept.push([url, what]); return { ok: true, kept: (what && what.take || []).length, words: 0 }; }, state, renderBook: () => { drawn.push(w('book').view); if (w('book.view === "voice"')) w('voiceRender')(w.$('bookbody')); } });
  w('book').view = 'voice';
  w.$('book').hidden = false;
  w('globalThis').reads = async (url, size, name) => { const r = read[name.split('/').pop()]; if (r === null) throw new Error('play'); return r || { long: 5, levels: Array(250).fill(0.2) }; };
  w('voiceRead = reads');
  w('vimp').open = true;
  w('vimp').one = one;
  const going = w('voiceImportRead')({ n: 3, items: ROWS(items), order, words, other: 0, texts_left: 0 }, w('vimp').turn);
  await pc.run(100);
  await going;
  const html = () => w.$('bookbody').innerHTML, body = w.$('bookbody');
  return { pc, w, kept, html, drawn, take: () => w('voiceImportTake()'),
           click: async (data, up) => { await body.fire('click', pc.on_(data, {}, up)); await pc.run(50); },
           change: async (data, more, up) => { await body.fire('change', pc.on_(data, more, up)); await pc.run(50); } };
}
const said = (take) => take.map((t) => `${t.i}:${t.id}`).join(' ');

async function list() {
  const memories = [...Array(6).keys()].map((k) => M('Zelda', k + 1, [{ found: 5 }, {}, { sound: 1 }, { sound: 1 }, {}, {}][k])).concat(M('Rauru', 1), M('Kohga', 1));
  let r = await review([['Zelda 1.mp3', 'zelda-1', true, 'number', 'Zelda'], ['a b.mp3', 'zelda-2', false, 'title'], ['c.mp3'], ['Zelda 3.mp3', 'zelda-3', true, 'number', 'Zelda'], ['z/Zelda 4.mp3', 'zelda-4', true, 'number', 'Zelda']], { memories, read: { 'Zelda 3.mp3': null } });
  check('ticked: the sure ones that play', said(r.take()) === '0:zelda-1 4:zelda-4', r.take());
  check('... each with what was read of it', r.take()[0].long === 5 && /^\d{72}$/.test(r.take()[0].shape) && r.take()[0].talk.length === 1 && !('from' in r.take()[0]), r.take()[0]);
  check('the page: two matched, three to check, the broken one said to be', /To check <small>3/.test(r.html()) && /Matched <small>2/.test(r.html()) && r.html().includes('cannot be played here') && r.html().includes('Add 2 sounds'));
  check('a file for one that has a sound: that it takes its place is said, but not of the broken one', (r.html().match(/takes the place/g) || []).length === 1, r.html().match(/takes the place/g));
  check('no title of one not found is given away, but where the file\'s own name says it', !/Secret Zelda [3456]/.test(r.html()) && !/Secret (Rauru|Kohga)/.test(r.html()) && r.html().includes('Secret Zelda 1') && r.html().includes('Secret Zelda 2'), (r.html().match(/Secret \w+ \d/g) || []).join());
  await r.change({ vititles: '' }, { checked: true });
  check('... unless the player asks for them', /Secret Zelda 5/.test(r.html()) && /Secret Rauru 1/.test(r.html()));

  await r.change({ vitake: '' }, { checked: false }, { vifile: '0' });
  check('one unticked', said(r.take()) === '4:zelda-4', r.take());
  await r.change({ viid: '' }, { value: 'zelda 005' }, { vifile: '2' });
  check('one put right by hand: ticked with it', said(r.take()) === '2:zelda-5 4:zelda-4', r.take());
  await r.change({ viid: '' }, { value: 'Zelda 4' }, { vifile: '2' });
  check('... given a memory another file has: that one lets it go', said(r.take()) === '2:zelda-4', r.take());
  await r.change({ viid: '' }, { value: 'nonsense' }, { vifile: '2' });
  check('... a name there is none of: said, and not taken', r.take().length === 0 && r.html().includes('There is no memory of that name'), r.take());
  await r.change({ viid: '' }, { value: 'Master Kohga 1' }, { vifile: '2' });
  await r.click({ vi: 'keep' });
  check('what is agreed to is what is sent', r.kept.length === 2 && r.kept[0][0] === '/api/voice/import/keep' && r.kept[0][1].n === 3 && said(r.kept[0][1].take) === '2:kohga-1' && r.kept[1][0] === '/api/voice/import/cancel', r.kept);
  check('... and the page goes back, saying what was added', r.w('voiceImporting()') === false && r.html().includes('1 sound added.'), r.html().slice(0, 300));

  // A file being tried goes silent as the page goes to another step.
  for (const act of ['again', 'back']) {
    r = await review([['Zelda 1.mp3', 'zelda-1', true, 'number', 'Zelda']], { memories });
    const hushed = [];
    r.w('globalThis').hushed = hushed;
    r.w('vimpAudio.pause = () => { hushed.push(1); }');
    await r.click({ vi: act });
    check(`a file being tried, then "${act}": silent`, hushed.length > 0 && r.w('vimp').step !== 'review' || act === 'back' && hushed.length > 0 && !r.w('vimp').open, [hushed, r.w('vimp').step]);
  }

  // The sounds taken out again, and that refused (the app's file held by another program).
  for (const ok of [true, false]) {
    r = await review([], { memories });
    const closed = [];
    Object.assign(r.w('globalThis'), { closed, answer: async () => (ok ? { ok, removed: 2 } : { ok, error: 'it is held' }) });
    r.w('postJSON = answer');
    r.w('voiceClose = () => { closed.push(1); }');
    r.w('vnow = { id: "zelda-3", on: true }');
    r.w('vimp').step = 'choose';
    await r.click({ vi: 'remove' });
    const asks = r.html().includes('Yes, take them out');
    r.w.$('bookbody').fire('click', r.pc.on_({ vi: 'removeyes' }));      // (it asks the server for the list again, which takes its time)
    await r.pc.run(200);
    check(ok ? 'all sounds taken out: asked first, then done and said, and what plays stops' : '... refused: why is said, and it plays on', asks && closed.length === (ok ? 1 : 0) && r.html().includes(ok ? 'The sounds are out of the app.' : 'That did not work: it is held'), [asks, closed, r.html().slice(0, 300)]);
  }

  // One that has words with its sound: a new sound without any takes them away, and that is said.
  const spoken = memories.map((m) => (m.id === 'zelda-4' ? { ...m, words: 1 } : m)), go = /takes the place of the one you have, and its words go/;
  r = await review([['Zelda 3.mp3', 'zelda-3', true, 'number', 'Zelda'], ['Zelda 4.mp3', 'zelda-4', true, 'number', 'Zelda']], { memories: spoken });
  check('a new sound for one that has words: that they go with the old one', go.test(r.html()) && r.html().match(/takes the place/g).length === 2 && r.html().match(/words go/g).length === 1, r.html().match(/takes the place[^<]*/g));
  r = await review([['Zelda 4.mp3', 'zelda-4', true, 'number', 'Zelda', null, true]], { memories: spoken });
  check('... not where it brings its own', !go.test(r.html()) && r.html().includes('takes the place'));
  r = await review([['Zelda 4.mp3', 'zelda-4', true, 'number', 'Zelda']], { memories: spoken, words: ['zelda-4'] });
  check('... beside it or in another text', !go.test(r.html()) && r.html().includes('takes the place'));

  const named = r.w('voiceNamed'), is = (s) => (named(s) || {}).id || null;
  const names = { 'Zelda 3': 'zelda-3', ' ZELDA 003 ': 'zelda-3', 'zelda3': 'zelda-3', 'Kohga 1': 'kohga-1', 'master kohga 001': 'kohga-1', 'Zelda 003 · Secret Zelda 3': 'zelda-3', 'secret rauru 1': 'rauru-1', 'Secret, Rauru: 1': 'rauru-1', 'Zelda 99': null, '3': null, '': null, 'Link 3': null };
  const wrong = Object.entries(names).filter(([s, id]) => is(s) !== id).map(([s]) => [s, is(s)]);
  check('what can be written there: a narrator and a number, or a title', !wrong.length, wrong);

  // A set whose names say nothing.
  const set = [...Array(6).keys()].map((k) => [`track ${k + 1}.mp3`]);
  r = await review(set, { memories, order: { who: ['Zelda'], ids: { 0: 'zelda-1', 1: 'zelda-2', 2: 'zelda-3', 3: 'zelda-4', 4: 'zelda-5', 5: 'zelda-6' } } });
  check('a full set without names: asked, nothing ticked', r.take().length === 0 && r.html().includes('Take them in this order') && r.html().includes('“track 1.mp3” would be Zelda 001') && r.html().includes('“track 6.mp3” Zelda 006') === false && r.html().includes('“track 6.mp3” would be Zelda 006'), r.html().slice(0, 700));
  await r.click({ vi: 'order' });
  check('... agreed to: each in its order, and the question gone', said(r.take()) === '0:zelda-1 1:zelda-2 2:zelda-3 3:zelda-4 4:zelda-5 5:zelda-6' && !r.html().includes('Take them in this order'), r.take());

  // One file for one memory, asked for from its row.
  r = await review([['anything.mp3', 'zelda-1', false]], { memories, one: 'zelda-3' });
  check('a file for one memory: that one, whatever its name', r.kept[0] && said(r.kept[0][1].take) === '0:zelda-3', r.kept);
  r = await review([['anything.mp3']], { memories, one: 'zelda-3', read: { 'anything.mp3': null } });
  check('... that cannot be played: said, and asked again', !r.kept.length && r.w('vimp').step === 'choose' && r.html().includes('anything.mp3 cannot be played here'), [r.kept, r.html().slice(0, 300)]);
  r = await review([['Zelda 2-4.mp3', null, false, '', 'Zelda', [2, 4]]], { memories, one: 'zelda-3', read: { 'Zelda 2-4.mp3': { long: 700, levels: levels([[5, 0.3], [2, 0], [5, 0.3]]) } } });
  check('... and a long one is not cut for it', r.kept[0] && said(r.kept[0][1].take) === '0:zelda-3' && !('from' in r.kept[0][1].take[0]), r.kept);
}

async function long() {
  // Six memories of Zelda told in one recording of 7 minutes: 60 s each with breaths of 0.4 s, 3 s between them.
  const memories = [...Array(6).keys()].map((k) => M('Zelda', k + 1)).concat([1, 2, 3, 4].map((n) => M('Rauru', n)), M('Kohga', 1), M('Kohga', 2));
  const tell = (n, gap = 3, secs = 66) => [...Array(n).keys()].flatMap(() => [[secs / 3, 0.3], [0.4, 0], [secs / 3, 0.25], [0.4, 0], [secs / 3, 0.3], [gap, 0]]);
  const read = (parts) => { const l = levels(parts); return { long: l.length * 0.02, levels: l, times: null }; };
  const six = read(tell(6));
  let r = await review([['Zelda memories.mp3', null, false, '', 'Zelda']], { memories, read: { 'Zelda memories.mp3': six } });
  check('a recording of all of a narrator: offered cut, not taken by itself', r.take().length === 0 && r.html().includes('falls into 6 parts') && r.html().includes('Zelda has memories'), r.html().slice(0, 500));
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  let t = r.take();
  check('... agreed to: six memories, each from its first word to its last', said(t) === '0:zelda-1 0:zelda-2 0:zelda-3 0:zelda-4 0:zelda-5 0:zelda-6' && t.every((p, k) => near(p.from, Math.max(0, k * 69.8 - 0.25), 0.1) && near(p.to, k * 69.8 + 66.8 + 0.5, 0.1) && near(p.long, p.to - p.from, 0.001)), t.map((p) => [p.from, p.to]));
  check('... its shape and its words\' times counted from its own start', t.every((p) => p.shape.length === 72 && p.talk.length === 3 && near(p.talk[0][0], p.from ? 0.25 : 0, 0.05) && near(p.talk[2][1], p.from ? 67.13 : 66.84, 0.05)), t[1].talk);

  // Beside it a file of its own for two of them, and a second recording of all: each memory gets one sound.
  r = await review([['Zelda memories.mp3', null, false, '', 'Zelda'], ['Zelda 2.mp3', 'zelda-2', true, 'number', 'Zelda'], ['Zelda 5.mp3', 'zelda-5', true, 'number', 'Zelda'], ['Zelda again.mp3', null, false, '', 'Zelda']],
                   { memories, read: { 'Zelda memories.mp3': six, 'Zelda again.mp3': six } });
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '3' });
  check('with files of their own for some: those, and the others from the first recording', said(r.take()) === '1:zelda-2 2:zelda-5 0:zelda-1 0:zelda-3 0:zelda-4 0:zelda-6', said(r.take()));
  check('... as many as the button says, and the page tells', r.html().includes('Add 6 sounds') && r.html().includes('2 of them have a file of their own'), r.html().match(/Add \d+ sounds?|\d+ of them[^<]*/g));

  r = await review([['Zelda 2-4.mp3', null, false, '', 'Zelda', [2, 4]]], { memories, read: { 'Zelda 2-4.mp3': { ...read(tell(3, 2, 6)), times: [[0, 0], [1000, 10], [2000, 20], [3000, 30]] } } });
  await r.change({ vicutit: '' }, { checked: true }, { vicut: '0' });
  t = r.take();
  check('one whose name says which it holds, however short', said(t) === '0:zelda-2 0:zelda-3 0:zelda-4', t.map((p) => p.id));
  check('... of an MP3 the bytes of each part', t.every((p) => p.bytes && p.bytes[0] <= p.from * 100 && p.bytes[1] >= Math.min(3000, p.to * 100)), t.map((p) => [p.from, p.to, p.bytes]));

  r = await review([['all of it.mp3']], { memories, read: { 'all of it.mp3': read(tell(4, 3, 120)) } });
  check('one that says nothing: told by its number of parts', r.html().includes('falls into 4 parts') && r.html().includes('Rauru has memories'), r.html().slice(0, 400));
  r = await review([['all of it.mp3']], { memories, read: { 'all of it.mp3': read(tell(5, 3, 120)) } });
  check('... as many as nobody has: not cut, and said', !r.html().includes('falls into') && r.html().includes('cannot be cut by itself') && r.take().length === 0, r.html().slice(0, 400));
  r = await review([['all of it.mp3']], { memories: memories.concat(M('Kohga', 3), M('Kohga', 4)), read: { 'all of it.mp3': read(tell(4, 3, 120)) } });
  check('... as many as two narrators have: which is not for the app to say', !r.html().includes('falls into') && r.take().length === 0);
  r = await review([['Zelda 3.mp3', 'zelda-3', true, 'number', 'Zelda']], { memories, read: { 'Zelda 3.mp3': six } });
  check('a long one that is surely one memory is left whole', said(r.take()) === '0:zelda-3' && !r.html().includes('falls into'));
  r = await review([['Zelda memories.wav', null, false, '', 'Zelda']], { memories, read: { 'Zelda memories.wav': { long: 5000, levels: null } } });
  check('one too long to look into: said, with what would help', r.html().includes('too long to look into') && r.take().length === 0, r.html().slice(0, 300));
}

// The player does something else while an import goes on.
async function meanwhile() {
  const memories = [M('Zelda', 1), M('Zelda', 2)], items = [['Zelda 1.mp3', 'zelda-1', true, 'number', 'Zelda']];
  const running = (more = {}) => {
    const pc = desk({ memories, feed: 0 }), drawn = [], w = pc.open({ renderBook: () => drawn.push(`${w('book').view} ${w('vimp').step}`), ...more });
    w('book').view = 'voice';
    w.$('book').hidden = false;
    w('vimp').open = true;
    w('globalThis').reads = (url, size, name, onPart) => new Promise((ok) => { w('setTimeout')(() => ok({ long: 5, levels: Array(250).fill(0.2) }), 1000); });
    w('voiceRead = reads');
    w('voiceImportRead')({ n: 3, items: ROWS(items), order: null, words: [], other: 0, texts_left: 0 }, w('vimp').turn);
    return { pc, w, drawn };
  };
  let r = running();
  await r.pc.run(2000);
  check('(watched: its list comes up)', r.w('vimp').step === 'review' && r.drawn.at(-1) === 'voice review', r.drawn);

  r = running();
  await r.pc.run(500);
  const n = r.drawn.length;
  r.w('book').view = 'compendium';
  r.w.$('bookbody').scrollTop = 700;
  await r.pc.run(2000);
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
  check('files dropped: taken where its page is up and waits for them, and nowhere opened in the app\'s place', got.join() === 'copy,copy,none,none,none,none', got);

  r = running();
  await r.pc.run(500);
  r.w('voiceImportOpen')(r.w('voice').byId.get('zelda-2'));
  await r.pc.run(3000);
  const slow = running({ postJSON: async () => ({ ok: true, kept: 1, words: 0 }), getJSON: () => new Promise((ok) => { slow.w('setTimeout')(() => ok(slow.pc.public()), 500); }) });
  await slow.pc.run(1500);
  const keeps = slow.w('voiceImportKeep')();
  await slow.pc.run(200);
  slow.w('voiceImportOpen')(slow.w('voice').byId.get('zelda-2'));
  await slow.pc.run(1000);
  await keeps;
  check('another one opened just as the last is being finished: it is not closed by it', slow.w('vimp').open && slow.w('vimp').step === 'choose' && slow.w('vimp').one === 'zelda-2', slow.w('vimp').step);
  check('another one is asked for while it runs: the first comes to nothing', r.w('vimp').step === 'choose' && r.w('vimp').one === 'zelda-2' && !r.drawn.includes('voice review'), [r.w('vimp').step, r.drawn]);
}

(async () => {
  reading();
  cutting();
  for (const part of [frames, list, long, meanwhile]) await part();
  done();
})();
