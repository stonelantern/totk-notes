// Checks the page where a voice memory is put right by hand (app/web/voicefix.js) on a made-up browser (voicekit.js), made-up sounds and a
// made-up server: which memories have something to put right, and how it is said; what the page shows of one that is in the app and of
// one that is still to be cut out of a recording; its start and its end moved, its words written, checked and timed by ear; what is
// saved of it, and that nothing is by leaving. How it looks, and the hands on its picture of the sound, need a real window.
//
//   node spike/test_voicefix.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done } = require('./jskit');
const { desk } = require('./voicekit');

const M = (who, no, more = {}) => ({ id: `${who.toLowerCase()}-${no}`, who, no, pos: [no, 200, 0], layer: { Zelda: 'surface', Rauru: 'sky', Kohga: 'depths' }[who], title: `Secret ${who} ${no}`, found: 1, sound: 1, words: 1, exact: 1, ...more });
const near = (a, b, by) => Math.abs(a - b) <= by;
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const all = (got, want, by) => got.length === want.length && got.every((x, k) => near(x, want[k], by));

// How loud a sound is, moment by moment: [seconds, how loud] one after another.
const flat = (parts) => parts.flatMap(([secs, loud]) => Array(Math.round(secs * 50)).fill(loud || 0.0003));
// A file of 24 s in which the memory is from 4 s to 20 s: said from 4.25 to 9, from 10 to 14, and from 15 to 19.5.
const FILE = flat([[4.25, 0], [4.75, 0.3], [1, 0], [4, 0.3], [1, 0], [4.5, 0.3], [4.5, 0]]), LINES = ['One line of it.', 'And another one.', 'The last.'], END = FILE.length * 0.02;
const TIMED = { timed: true, text: LINES.join('\n'), lines: [[0.25, 5, LINES[0]], [6, 10, LINES[1]], [11, 15.5, LINES[2]]] };

// The page with one memory open on it. about: what the server says of it; look, words, keep: its answers; items, files: an import that is up.
function world({ memories = [M('Zelda', 1), M('Zelda', 2), M('Zelda', 3), M('Rauru', 1)], about = {}, file = FILE, server = {}, broken = false, state = {} } = {}) {
  const pc = desk({ memories, sounds: { 'zelda-1': { length: file.length * 0.02, about: { long: 16, from: 4, to: 20, words: TIMED, exact: true, wrong: [], ...about } } }, feed: 0 });
  const asked = [], cuts = [], els = new Map(), open = { now: 0, all: 0 }, onDoc = {};
  let w = null, drawn = '';
  // The parts of the page as it was drawn last, each found by its class or its button.
  const part = (q) => {
    const now = w.$('bookbody').innerHTML;
    if (now !== drawn) { drawn = now; els.clear(); }
    const inside = [now, ...[...els.values()].map((e) => e.innerHTML)].join('');
    const there = q.startsWith('[') ? inside.includes(q.slice(1, -1)) : new RegExp(`class="[^"]*\\b${q.slice(1).split(' ')[0]}\\b`).test(inside);
    if (!there || q.includes('canvas')) return null;
    if (!els.has(q)) els.set(q, { innerHTML: '', textContent: '', hidden: false, disabled: false, className: '', style: {}, dataset: {}, classList: { toggle() {} } });
    return els.get(q);
  };
  // The buttons that play a stretch of the sound, and whether each is lit.
  const lit = {}, keys = () => [...w.$('bookbody').innerHTML.matchAll(/data-vfkey="([^"]+)"/g)].map(([, k]) => ({ dataset: { vfkey: k }, classList: { toggle(c, on) { lit[k] = on; } } }));
  const answers = {
    look: () => ({ ok: true, wrong: [], place: null, other: null }), words: ({ text }) => ({ ok: true, exact: text === 'right', doubts: text === 'right' ? [] : ['tbe'] }), keep: () => ({ ok: true, text: '', exact: true }),
    remove: () => ({ ok: true }), part: () => ({ ok: true }), cancel: () => ({ ok: true }), heard: () => ({ ok: true }), ...server };
  w = pc.open({ state, document: { addEventListener(kind, fn) { (onDoc[kind] = onDoc[kind] || []).push(fn); }, visibilityState: 'visible', activeElement: null, querySelector: part, querySelectorAll: (q) => (q === '[data-vfkey]' ? keys() : []), createElement: () => ({}) },
    Blob: class { constructor(b) { this.bytes = b[0]; } }, URL: { createObjectURL: (b) => { cuts.push(b.bytes); return `blob:${cuts.length}?id=zelda-1`; }, revokeObjectURL() {} },
    renderBook: () => { if (w('book').view === 'voice') { w('voiceRender')(w.$('bookbody')); w.$('bookbody').scrollTop = 0; } },
    postJSON: async (url, what = {}) => { const k = url.split('/').pop(); asked.push([k, what]); return answers[k](what, w); },
    fetch: async (url, o = {}) => { asked.push([url.split('?')[0].split('/').pop(), url, o.body]); return { arrayBuffer: async () => 'bytes', json: async () => ({ ok: true }) }; } });
  w('globalThis').made = {
    lasts: async () => { if (broken) throw new Error('play'); return file.length * 0.02; }, decode: async () => ({ pcm: Float32Array.from(file), rate: 50, long: file.length * 0.02 }),
    open: async () => { if (broken) throw Object.assign(new Error('There is no sound in it.'), { say: true }); open.now++; open.all++; return { long: file.length * 0.02, film: false, ending: '.m4a', cut: async (a, b) => ({ bytes: [+a.toFixed(3), +b.toFixed(3)], from: a, to: b }), close() { open.now--; } }; } };
  w('voiceLasts = made.lasts; voiceDecode = made.decode; voiceMediaOpen = made.open');
  const body = w.$('bookbody'), v = () => w('vfix');
  const page = { pc, w, asked, cuts, open, part, v, body, lit, html: () => body.innerHTML + [...els.values()].map((e) => e.innerHTML).join(''), say: () => (part('.vfsay') || {}).innerHTML || '',
    of: (what) => asked.filter(([k]) => k === what).map(([, x]) => x), run: (ms) => pc.run(ms),
    click: async (data, up, ms = 60) => { body.fire('click', pc.on_(data, {}, up)); await pc.run(ms); },
    type: async (value) => { body.fire('input', pc.on_({ vfwords: '' }, { value })); await pc.run(20); },
    key: (e) => { for (const fn of onDoc.keydown || []) fn(e); },
    saves: () => !!part('[data-vf="save"]') && !part('[data-vf="save"]').disabled };
  return page;
}
async function opened(o, id = 'zelda-1') {
  const p = world(o);
  await p.run(100);
  p.w('voiceFixOpen')(id);
  await p.run(200);
  return p;
}

// ---- what there is to put right

function said() {
  const w = desk({ memories: [M('Zelda', 1)], feed: 0 }).open(), say = w('voiceWrongSay');
  const got = [[['start', 0, 2.5]], [['start', 0, 1]], [['end', 12, 1]], [['end', 12, 3]], [['skip', 61.4, 1]], [['gap', 7.9, 2]], [['gone', 3, 0.6]], [['more', 65, 1.5]], [['other', 0, 9]], [['start', 0, 2], ['more', 5, 1]]].map((x) => say(x));
  check('each fault in plain words', same(got, ['Its first 2.5 seconds are missing', 'Its first second is missing', 'Its last second is missing', 'Its last 3 seconds are missing', 'At 1:01 a piece of 1 second is missing', 'At 0:07 it stops for 2 seconds',
    'At 0:03 it is silent for 0.6 seconds while someone speaks', 'At 1:05 something else is heard for 1.5 seconds', 'This is not the memory, or hardly anything of it', 'Its first 2 seconds are missing; at 0:05 something else is heard for 1 second']), got);
  const at = w('voiceWrongAt');
  check('... heard from a little before it: its start from the start, its end from four seconds before', same([[['start', 0, 2]], [['end', 12, 3]], [['gap', 7, 2]], [['more', 1, 2]], [['other', 0, 9]]].map(at), [0, 8, 5, 0, 0]));

  const of = (list) => { const x = desk({ memories: list, feed: 0 }).open(); return [x('voiceToMend')().map((v) => v.id).join(), x]; };
  const good = [M('Zelda', 1), M('Zelda', 2), M('Zelda', 3)];
  check('nothing to put right: none', of(good)[0] === '');
  check('those with something wrong in the sound, with words that are not right, and without any while the others have them; over all narrators, in the official order',
    of([M('Kohga', 1, { wrong: ['start', 'more'] }), ...good, M('Rauru', 1, { words: 0, exact: 0 }), M('Zelda', 4, { unlike: 1, exact: 0 }), M('Zelda', 5, { sound: 0, words: 0 })])[0] === 'zelda-4,rauru-1,kohga-1');
  check('... not one the player has said is fine', of([...good, M('Zelda', 4, { fine: 1, words: 0 })])[0] === '');
  check('... nor is a lack of words one where most have none', of([M('Zelda', 1), M('Zelda', 2, { words: 0 }), M('Zelda', 3, { words: 0 })])[0] === '');
  const [, x] = of([M('Zelda', 1, { wrong: ['start', 'start', 'gap'], unlike: 1 }), ...good.slice(1)]);
  check('... each kind once, in words', same(x('voiceWants')(x('voice').byId.get('zelda-1')), ['its start is missing', 'it stops in between', 'something in its words is not right']), x('voiceWants')(x('voice').byId.get('zelda-1')));
}

// The book's list: a mark on those, and only those shown when asked for.
async function marks() {
  const secret = M('Rauru', 1, { found: 0, wrong: ['end'] }), pc = desk({ memories: [M('Zelda', 1), M('Zelda', 2, { wrong: ['gap'] }), M('Zelda', 3, { sound: 0, words: 0 }), secret], feed: 0 }), w = pc.open(), body = w.$('bookbody');
  w('globalThis').renderBook = () => w('voiceRender')(body);
  Object.assign(w('voice'), { who: 'Zelda' });
  w('book').view = 'voice';
  w.$('book').hidden = false;
  w('voiceRender')(body);
  const row = (id) => body.innerHTML.split('<div class="vmrow').find((s) => s.includes(`data-vmid="${id}"`)) || '';
  check('in the list: "Fix" on one with something wrong, and what it is; "Edit" on the others that have a sound', /class="vmfix off"[^>]*title="It stops in between\. Press to put it right">Fix</.test(row('zelda-2')) && /class="vmfix" data-vm="fix"[^>]*>Edit</.test(row('zelda-1')) && !row('zelda-3').includes('vmfix'), [row('zelda-2'), row('zelda-3')]);
  check('... and how many there are of all narrators', body.innerHTML.includes('>2 to put right</button>'), body.innerHTML.slice(0, 1500));
  body.fire('click', pc.on_({ vm: 'mend' }));
  check('... pressed: only these, each with whose it is', (body.innerHTML.match(/class="vmrow/g) || []).length === 2 && row('zelda-2').includes('>Zelda 2<') && row('zelda-2').includes('<small class="vwarn">It stops in between</small>') && row('rauru-1').includes('>Rauru 1<') && row('rauru-1').includes('data-vm="fix"'), body.innerHTML.slice(-3000));
  check('... of one not found yet neither the title nor the place is given away', !body.innerHTML.includes('Secret Rauru 1') && row('rauru-1').includes('Not found yet<small class="vwarn">Its end is missing</small>') && !row('rauru-1').includes('style='), row('rauru-1'));
  body.fire('click', pc.on_({ vmwho: 'Zelda' }));
  check('... a narrator pressed: all of theirs again', (body.innerHTML.match(/class="vmrow/g) || []).length === 3);
  body.fire('click', pc.on_({ vm: 'mend' }));
  pc.memories.forEach((m) => { delete m.wrong; });
  w('takeVoice')(pc.public());
  w('voiceRender')(body);
  check('... the last one put right: the whole list again, and the button gone', (body.innerHTML.match(/class="vmrow/g) || []).length === 3 && !body.innerHTML.includes('to put right</button>'), body.innerHTML.slice(0, 1200));
  // On its icon's card.
  const card = (more, o = {}) => { const d = desk({ memories: [M('Zelda', 1, more), M('Zelda', 2), M('Zelda', 3)], feed: 0 }).open(o); return d('voiceCardHtml')({ vid: 'zelda-1' }); };
  check('on its card: what is wrong, and the way there; "Edit" where nothing is', card({ wrong: ['more'], unlike: 1 }).includes('Something else is heard in it; something in its words is not right.</span> <a data-vfix="zelda-1">Put it right</a>') && /class="vedit" data-vfix="zelda-1"/.test(card({})) && !card({ sound: 0, words: 0 }).includes('data-vfix'), card({ wrong: ['more'], unlike: 1 }));
  check('... not in the Compact window, which has no book', !card({ wrong: ['more'] }, { compact: true }).includes('data-vfix'));
}

// ---- one that is in the app

async function kept() {
  let p = await opened();
  check('its page: its sound is read from the app\'s own file, and what is said of it asked', p.of('sound').length === 1 && p.of('sound')[0].startsWith('/api/voice/sound?id=zelda-1&v=') && p.html().includes('class="vm vfix"') && p.html().includes('Zelda 001 · Secret Zelda 1'), p.of('sound'));
  const [ask] = p.of('look'), bytes = Buffer.from(ask.levels, 'base64');
  check('... all of it, with where the memory is in it', ask.id === 'zelda-1' && bytes.length === FILE.length && ask.from === 4 && ask.to === 20 && bytes[0] > 130 && bytes[250] < 25, [bytes.length, ask.from, ask.to, bytes[0], bytes[250]]);
  check('... nothing of the memory lies outside of it: there is nothing to put back', !p.html().includes('data-vf="place"'), p.say());
  check('... whole: said, and there is nothing to save', p.say().includes('Its sound is whole, from its first word to its last.') && !p.saves() && !p.say().includes('data-vf="fine"'), p.say());
  check('... its words, a line each, right to the letter', p.html().includes(`>${LINES.join('\n')}</textarea>`) && p.part('.vfchecked').innerHTML.includes('Right to the letter.') && !p.of('words').length, p.part('.vfchecked').innerHTML);
  check('... and when each is said, in the memory\'s own time', p.part('.vflines').innerHTML.match(/<span>0:\d\d\.\d<\/span>/g).join('') === '<span>0:00.3</span><span>0:06.0</span><span>0:11.0</span>' && p.html().includes('as it was set'), p.part('.vflines').innerHTML);

  // What is wrong, in words, with a way there.
  p = await opened({ memories: [M('Zelda', 1, { wrong: ['gap'] }), M('Zelda', 2), M('Zelda', 3)], about: { wrong: [['gap', 5, 1]] }, server: { look: () => ({ ok: true, wrong: [['gap', 5, 1], ['more', 12, 2]], place: [0.2, 19.5], other: null }) } });
  check('something wrong with it: what, and that another file can take its place', p.say().includes('At 0:05 it stops for 1 second. <a data-vf="there" data-k="0">Hear it there</a>') && p.say().includes('At 0:12 something else is heard for 2 seconds.') && p.say().includes('That is in the recording itself: another one can take its place'), p.say());
  await p.click({ vf: 'there', k: '1' });
  check('... heard there: from two seconds before it to a little after', near(p.w('vimpAudio').currentTime, 14, 0.1) && near(p.v().play.to, 20, 0.001) && p.v().play.from === 0, [p.w('vimpAudio').currentTime, p.v().play]);
  await p.run(9000);
  check('... and no further', p.v().play === null && p.w('vimpAudio').paused && near(p.w('vimpAudio').currentTime, 20, 0.1), p.w('vimpAudio').currentTime);
  await p.click({ vf: 'fine' });
  const [fine] = p.of('keep');
  check('"It is fine as it is": kept so, nothing else changed', fine.fine === true && fine.from === 4 && fine.to === 20 && !('text' in fine) && !('lines' in fine) && same(fine.wrong, [['gap', 5, 1], ['more', 12, 2]]), fine);
  check('... and the list is there again, with a word of it', !p.w('voiceFixing()') && p.html().includes('Zelda 001 is saved, and no longer marked.'), p.html().slice(0, 1500));

  p = await opened({ server: { look: () => ({ ok: true, wrong: null, place: null, other: null }) }, about: { exact: undefined, words: { timed: false, text: 'Il pleuvait. Puis plus rien.' } } });
  check('one in another language: said that only the ear can tell, and its words stand as they came', p.say().includes('only your ear can tell') && p.part('.vfchecked').innerHTML.includes('The app can check English words only') && p.html().includes('worked out from the pauses in the sound'), [p.say(), p.part('.vfchecked').innerHTML]);
  // Something else that was cut out with it: an effect right up to its first word, a click before it.
  const noisy = (...bits) => { const f = [...FILE]; for (const [a, b, loud] of bits) f.fill(loud, Math.round(a * 50), Math.round(b * 50)); return f; }, WHOLE = { look: () => ({ ok: true, wrong: [], place: [4.25, 19.5], other: null }) };
  p = await opened({ file: noisy([3.6, 4.25, 0.1]), server: WHOLE });
  check('something else right before its first word: it can be left out', p.say().includes('Its sound is whole, from its first word to its last.') && p.say().includes('There is more here than the memory. <button class="btn" data-vf="place">'), p.say());
  await p.click({ vf: 'place' }, {}, 100);
  check('... done: it begins with its first word, and ends as it did', near(p.v().from, 4.25, 0.021) && p.v().to === 20 && p.saves(), [p.v().from, p.v().to]);
  p = await opened({ file: noisy([4.05, 4.09, 0.02]), server: WHOLE });
  await p.click({ vf: 'place' }, {}, 100);
  check('... a click: it begins between the two', p.v().from >= 4.08 && p.v().from <= 4.261 && p.v().to === 20, [p.v().from, p.v().to]);
  p = await opened({ file: noisy([19.8, 24, 0.3]), server: WHOLE });
  await p.click({ vf: 'place' }, {}, 100);
  check('... the next one after it: it ends between the two', p.v().from === 4 && p.v().to >= 19.5 && p.v().to <= 19.81, [p.v().from, p.v().to]);
  p = await opened({ file: noisy([3, 3.9, 0.3], [20.1, 24, 0.3]), server: WHOLE });
  check('... only beyond what was cut out: nothing to do', !p.say().includes('data-vf="place"'), p.say());
  p = await opened({ about: { from: 3.2, to: 21.5 }, server: WHOLE });
  check('... a second more of silence on both sides: nor then', !p.say().includes('data-vf="place"'), p.say());
  p = await opened({ file: FILE.map((x) => Math.max(x, 0.03)), about: { from: 3.2, to: 21.5 }, server: WHOLE });
  check('... nor where that is a hiss, 20 dB under the voice, which is in its pauses too', !p.say().includes('data-vf="place"'), p.say());

  p = await opened({ server: { look: () => ({ ok: true, wrong: [['other', 0, 16]], place: null, other: 'rauru-1' }) } });
  check('another memory: said which', p.say().includes('This sounds like Rauru 001, not like this memory.') && !p.say().includes('data-vf="place"'), p.say());
  p = await opened({ file: noisy([20.5, 23.5, 0.3]), server: { look: () => ({ ok: true, wrong: [['other', 0, 16]], place: [20.5, 23.5], other: 'rauru-1' }) } });
  check('... and where this one is, if it is there too', p.say().includes('not like this memory.') && p.say().includes('This memory is elsewhere in the recording. <button class="btn" data-vf="place">'), p.say());
  await p.click({ vf: 'place' }, {}, 100);
  check('... pressed: there', near(p.v().from, 20.25, 0.001) && near(p.v().to, 24, 0.001), [p.v().from, p.v().to]);
  p = await opened({ broken: true });
  check('its file cannot be read: said, and another one can be used, or it be taken out', p.html().includes('It cannot be opened') && p.html().includes('data-vf="other"') && p.html().includes('data-vf="out"') && !p.html().includes('data-vf="save"'), p.html().slice(0, 700));

  // The comparison itself fails: that is said, not that nothing is known of it, and what was wrong with it stays so.
  for (const [what, no, why] of [['an error', () => ({ ok: false, error: 'The file is gone' }), 'The file is gone.'], ['no answer', (x, w) => { throw new (w('TypeError'))('Failed to fetch'); }, 'the app could not reach its server.']]) {
    let fails = true;
    p = await opened({ memories: [M('Zelda', 1, { wrong: ['gap'] }), M('Zelda', 2), M('Zelda', 3)], about: { wrong: [['gap', 5, 1]] }, server: { look: (x, w) => (fails ? no(x, w) : { ok: true, wrong: [], place: [4.25, 19.5], other: null }) } });
    await p.run(5000);
    check(`it could not be compared (${what}): said so, and the rest of the page works`, p.say().includes(`It could not be compared with the memory: ${why} <a data-vf="again">Try again</a>`) && !p.say().includes('only your ear') && p.html().includes('data-vf="end"'), p.say());
    await p.click({ vf: 'end', end: 'from', by: '0.5' }, {}, 6000);
    await p.click({ vf: 'save' }, {}, 6000);
    const [row] = p.of('keep');
    check('... saved so: it keeps the mark it had', row.unheard === true && !('wrong' in row) && near(row.from, 4.5, 0.001), row);
    p = await opened({ server: { look: (x, w) => (fails ? no(x, w) : { ok: true, wrong: [], place: [4.25, 19.5], other: null }) } });
    await p.run(5000);
    fails = false;
    await p.click({ vf: 'again' });
    check('... tried again: compared now', p.say().includes('Its sound is whole'), p.say());
    await p.click({ vf: 'end', end: 'from', by: '-0.1' }, {}, 600);
    await p.click({ vf: 'save' }, {}, 200);
    check('... and saved with that', !('unheard' in p.of('keep')[0]) && same(p.of('keep')[0].wrong, []), p.of('keep')[0]);
  }
}

// ---- its two ends

async function ends() {
  const answer = ({ from, to }) => ({ ok: true, wrong: from > 4.2 ? [['start', 0, +(from - 4.2).toFixed(1)]] : [], place: [4.25, 19.5], other: null });
  let p = await opened({ server: { look: answer } });
  const look = p.of('look').length;
  await p.click({ vf: 'end', end: 'from', by: '0.1' }, {}, 100);
  await p.click({ vf: 'end', end: 'from', by: '0.1' }, {}, 100);
  check('its start moved by tenths: shown at once', p.part('.vffrom').textContent === '0:04.2' && p.of('look').length === look && p.saves(), [p.part('.vffrom').textContent, p.of('look').length]);
  await p.run(600);
  check('... and asked about once it stands still', p.of('look').length === look + 1 && near(p.of('look').at(-1).from, 4.2, 0.001), p.of('look').map((x) => x.from));
  p.w('voiceFixMove')('from', 7);
  await p.run(600);
  check('... a piece cut off: said', p.say().includes('Its first 2.8 seconds are missing.') && p.say().includes('There is more of it in this recording.') && p.say().includes('data-vf="place"') && !p.say().includes('does not have that'), p.say());
  await p.click({ vf: 'place' }, {}, 600);
  check('... and put back where the memory is, with the short silence round it', near(p.v().from, 4, 0.001) && near(p.v().to, 20, 0.001) && p.say().includes('Its sound is whole') && !p.saves() && !p.say().includes('data-vf="place"'), [p.v().from, p.v().to, p.say()]);
  p.w('voiceFixMove')('to', 60);
  check('not past the end of the file, nor before its beginning, nor past each other', p.v().to === END && (p.w('voiceFixMove')('from', -3), p.v().from === 0) && (p.w('voiceFixMove')('from', 50), p.v().from === END - 1) && (p.w('voiceFixMove')('to', 3), p.v().to === END), [p.v().from, p.v().to]);
  p.w('voiceFixMove')('from', 0);
  await p.run(600);
  check('a good deal more than the memory: said so', p.say().includes('There is more here than the memory.'), p.say());
  // Heard: its start, its end, all of it; the same button again stops it.
  p.w('voiceFixMove')('from', 4);
  p.w('voiceFixMove')('to', 20);
  const heard = [], lights = [];
  for (const key of ['from', 'to', 'all']) {
    await p.click({ vf: 'hear', vfkey: key });
    heard.push([+(p.w('vimpAudio').currentTime - 0.055).toFixed(1), p.v().play.to]);
    await p.run(60);
    lights.push(Object.keys(p.lit).filter((k) => p.lit[k]).join());
  }
  check('... the button of what is heard is lit, and no other', same(lights, ['from', 'to', 'all']), lights);
  check('its start heard, its end, and all of it', same(heard, [[4, 7], [17, 20], [4, 20]]), heard);
  await p.click({ vf: 'hear', vfkey: 'all' });
  check('... pressed again: stopped', p.v().play === null && p.w('vimpAudio').paused && !Object.values(p.lit).some(Boolean), p.lit);
  // Saved: what is told of it is the new stretch's.
  p.w('voiceFixMove')('from', 9.5);
  p.w('voiceFixMove')('to', 19.8);
  await p.click({ vf: 'save' }, {}, 200);
  const [row] = p.of('keep');
  check('saved: where it begins and ends in its file, how long it is and where someone speaks in it', row.id === 'zelda-1' && row.from === 9.5 && row.to === 19.8 && near(row.long, 10.3, 0.001) && all(row.talk.flat(), [0.5, 4.5, 5.5, 10], 0.07) && row.shape.length === 72 && !('text' in row) && !('lines' in row) && !('fine' in row), { ...row, shape: '' });
  check('... with what is wrong with it as it is now, though it was moved a moment ago', same(row.wrong, [['start', 0, 5.3]]), row.wrong);
  check('... and the list says so', !p.w('voiceFixing()') && p.html().includes('Zelda 001 is saved.') && p.w('vimpAudio').paused, p.html().slice(0, 1000));

  // The answer for where it stood before comes after the one for where it stands now.
  let n = 0;
  p = await opened({ server: { look: (x, w) => new Promise((ok) => { const k = ++n; w('setTimeout')(() => ok({ ok: true, wrong: k === 2 ? [['gap', 5, 1]] : [], place: null, other: null }), k === 2 ? 5000 : 50); }) } });
  p.w('voiceFixMove')('from', 5);
  await p.run(1000);
  p.w('voiceFixMove')('from', 4.1);
  await p.run(1000);
  const now = p.say();
  await p.run(6000);
  check('an answer that comes late, of where it began before: not taken', n === 3 && now.includes('Its sound is whole') && p.say() === now && p.v().look.from === 4.1, [n, now, p.say()]);

  // Far into a long file only what lies round it is sent; where the memory is is told in the file's own time.
  p = await opened({ file: flat([[99, 0], [19, 0.3], [6, 0]]), about: { from: 104, to: 120 }, server: { look: ({ from, to }) => ({ ok: true, wrong: [['end', 12, 3]], place: [from - 5, to - 2], other: null }) } });
  const [far] = p.of('look');
  check('far into a long file: only half a minute round it is sent', near(far.from, 30, 0.001) && near(far.to, 46, 0.001) && near(Buffer.from(far.levels, 'base64').length, (30 + 16 + 4) * 50, 1), [far.from, far.to, Buffer.from(far.levels, 'base64').length]);
  await p.click({ vf: 'place' }, {}, 100);
  check('... and it is put where the memory is in the file', near(p.v().from, 98.75, 0.001) && near(p.v().to, 118.5, 0.001), [p.v().from, p.v().to]);
}

// ---- left without saving, and what cannot be saved

async function leaving() {
  let p = await opened();
  await p.click({ vf: 'back' });
  check('left as it was: the list at once', !p.w('voiceFixing()') && !p.of('keep').length && p.html().includes('vmlist'), p.html().slice(0, 300));
  p = await opened();
  await p.click({ vf: 'end', end: 'to', by: '-0.1' });
  await p.click({ vf: 'back' });
  check('left with something changed: asked first', p.w('voiceFixing()') && p.html().includes('What you have changed here is not saved yet.'), p.html().slice(0, 500));
  await p.click({ vf: 'stay' });
  check('... stay: it is all still there', p.w('voiceFixing()') && near(p.v().to, 19.9, 0.001) && !p.html().includes('not saved yet') && p.saves(), p.v().to);
  await p.click({ vf: 'back' });
  await p.click({ vf: 'leave' });
  check('... left: nothing is saved', !p.w('voiceFixing()') && !p.of('keep').length);
  p = await opened({ server: { keep: () => ({ ok: false, error: 'The disk is full.' }) } });
  await p.click({ vf: 'end', end: 'to', by: '-0.1' });
  await p.click({ vf: 'save' }, {}, 200);
  check('it cannot be saved: said, and it is all still there', p.w('voiceFixing()') && p.html().includes('Not saved: The disk is full.') && near(p.v().to, 19.9, 0.001) && p.saves(), p.html().slice(0, 500));
  p = await opened();
  await p.click({ vf: 'out' });
  check('taken out of the app: asked first', p.html().includes('Take the sound and the words of Zelda 001 out of the app?') && !p.of('remove').length);
  await p.click({ vf: 'outno' });
  check('... no', !p.html().includes('Take the sound and the words') && !p.of('remove').length);
  await p.click({ vf: 'out' });
  await p.click({ vf: 'outyes' }, {}, 200);
  check('... yes: that one alone', same(p.of('remove'), [{ ids: ['zelda-1'] }]) && !p.w('voiceFixing()'), p.of('remove'));
  p = await opened();
  await p.click({ vf: 'other' });
  check('another file for it: the import of that one', !p.w('voiceFixing()') && p.w('vimp').open && p.w('vimp').one === 'zelda-1' && p.html().includes('Drop its file here'), p.html().slice(0, 300));
  // Something else is to take its place, from an icon's card or this page's own button: what is changed is asked about first.
  const elsewhere = { 'another memory': [(q) => { q.w('voiceFixOpen')('zelda-2'); }, (q) => q.v().id === 'zelda-2'], 'a file for another one': [(q) => { q.w('voiceImportOpen')(q.w('voice').byId.get('zelda-3')); }, (q) => !q.w('voiceFixing()') && q.w('vimp').open && q.w('vimp').one === 'zelda-3'],
                      'another file for this one': [(q) => { q.body.fire('click', q.pc.on_({ vf: 'other' })); }, (q) => !q.w('voiceFixing()') && q.w('vimp').open && q.w('vimp').one === 'zelda-1'] };
  for (const [what, [go, there]] of Object.entries(elsewhere)) {
    p = await opened();
    go(p);
    await p.run(100);
    check(`${what} in its place: at once where nothing was changed`, there(p), [p.v().id, p.w('vimp').one]);
    p = await opened();
    await p.click({ vf: 'end', end: 'to', by: '-0.1' });
    go(p);
    await p.run(100);
    check('... else asked first, and nothing is lost', p.v().id === 'zelda-1' && !p.w('vimp').open && near(p.v().to, 19.9, 0.001) && p.html().includes('What you have changed here is not saved yet.'), [p.v().id, p.html().slice(0, 400)]);
    await p.click({ vf: 'stay' });
    await p.click({ vf: 'back' });
    await p.click({ vf: 'leave' });
    check('... stayed, and left later: that is not opened then', !p.w('voiceFixing()') && !p.w('vimp').open, [p.v().id, p.w('vimp').open]);
    p = await opened();
    await p.click({ vf: 'end', end: 'to', by: '-0.1' });
    go(p);
    await p.run(100);
    await p.click({ vf: 'leave' });
    await p.run(100);
    check('... left so: it is opened, and nothing was saved', there(p) && !p.of('keep').length, [p.v().id, p.w('vimp').one]);
  }
  p = await opened();
  await p.click({ vf: 'end', end: 'to', by: '-0.1' });
  p.w('voiceFixOpen')('zelda-1');
  await p.run(100);
  check('the same one opened again: its page as it is', p.v().id === 'zelda-1' && near(p.v().to, 19.9, 0.001) && !p.html().includes('not saved yet') && p.of('sound').length === 1, [p.v().to, p.of('sound').length]);
  // The book closed while it is heard.
  p = await opened();
  await p.click({ vf: 'hear', vfkey: 'all' });
  p.w.$('book').hidden = true;
  await p.run(100);
  check('the book closed while it is heard: silent', p.w('vimpAudio').paused && p.v().play === null);
  // Another memory opened while the first one's file is still being read.
  p = world();
  p.w('voiceFixOpen')('zelda-1');
  p.w('voiceFixOpen')('zelda-2');
  await p.run(500);
  check('another one opened before the first has come: the second stays', p.v().id === 'zelda-2', p.v().id);
}

// ---- its words

async function words() {
  let p = await opened({ about: { exact: false }, memories: [M('Zelda', 1, { unlike: 1, exact: 0 }), M('Zelda', 2), M('Zelda', 3)] });
  check('words that are not right: checked as the page opens, and what was perhaps misread is shown', same(p.of('words').map((x) => x.text), [LINES.join('\n')]) && p.part('.vfchecked').innerHTML.includes('Something in these words is not as the memory has it') && p.part('.vfchecked').innerHTML.includes('data-vdoubt="tbe"') && !p.part('.vfchecked').innerHTML.includes('Not yet.'), p.part('.vfchecked').innerHTML);
  await p.type('One line of it, put right.\nAnd another one.\nThe last.');
  check('... changed: to be checked, and to be saved', p.part('.vfchecked').innerHTML.includes('Changed, and not checked yet.') && p.saves(), p.part('.vfchecked').innerHTML);
  check('... with as many lines as before each keeps its time', p.v().timed && same(p.v().lines, [[4.25, 9, 'One line of it, put right.'], [10, 14, LINES[1]], [15, 19.5, LINES[2]]]), p.v().lines);
  await p.click({ vf: 'check' }, {}, 100);
  check('... checked, and still not right: said', p.part('.vfchecked').innerHTML.includes('Not yet.') && p.of('words').length === 2, p.part('.vfchecked').innerHTML);
  const hints = (text, doubts = []) => (p.w('voiceHintsHtml')(text, doubts).match(/<p class="vfdoubts">.*?<\/p>/g) || []).map((x) => x.replace(/<[^>]+>/g, ''));
  check('... one that begins or stops in the middle of a sentence: said, with what was perhaps misread', same(hints('A whole one. Is it? “Yes!”'), []) && same(hints('And so it'), ['It stops in the middle of a sentence: something may be missing after that.'])
    && same(hints(' was so…'), ['It begins in the middle of a sentence: something may be missing before that.']) && same(hints('über all of tbe', ['tbe', 'a<b']), ['It begins in the middle of a sentence: something may be missing before that.', 'It stops in the middle of a sentence: something may be missing after that.', 'Perhaps misread, as the game itself never writes them so: tbe a&#60;b'])
    && same(hints(''), []), [hints('A whole one. Is it? “Yes!”'), hints('über all of tbe', ['tbe', 'a<b'])]);
  await p.type(LINES.join('\n'));
  check('... typed back as they were: what was found out about those', p.part('.vfchecked').innerHTML.includes('Something in these words is not as the memory has it') && !p.part('.vfchecked').innerHTML.includes('Not yet.') && !p.v().moved, p.part('.vfchecked').innerHTML);
  await p.type('One line of it, put right.\nAnd another one.\nThe last');
  await p.click({ vf: 'check' }, {}, 100);
  check('... so under the text', p.part('.vfchecked').innerHTML.includes('It stops in the middle of a sentence'), p.part('.vfchecked').innerHTML);
  await p.type('One line of it, put right.\nAnd another one.\nThe last.');
  check('... not before it is checked again', !p.part('.vfchecked').innerHTML.includes('middle of a sentence'), p.part('.vfchecked').innerHTML);
  await p.click({ vf: 'save' }, {}, 200);
  check('... saved with their times, counted from the file\'s beginning', same(p.of('keep')[0].lines, [[4.25, 9, 'One line of it, put right.'], [10, 14, LINES[1]], [15, 19.5, LINES[2]]]) && !('text' in p.of('keep')[0]), p.of('keep')[0].lines);
  p = await opened({ about: { exact: false } });
  await p.type('right');
  check('one line where there were three: its times are worked out anew', !p.v().timed && p.v().lines.length === 1 && near(p.v().lines[0][0], 4.21, 0.05) && p.part('.vftimes') && p.html().includes('One line of it') === true, p.v().lines);
  await p.click({ vf: 'check' }, {}, 100);
  check('... and right now', p.part('.vfchecked').innerHTML.includes('Right to the letter.') && p.part('.vfchecked').className.includes('ok'), p.part('.vfchecked').innerHTML);
  await p.click({ vf: 'save' }, {}, 200);
  check('... saved as a text', p.of('keep')[0].text === 'right' && !('lines' in p.of('keep')[0]), p.of('keep')[0]);
  // Of words that are right, others written over them say nothing, and the other way round.
  p = await opened();
  await p.type('What is wrong.');
  await p.click({ vf: 'check' }, {}, 100);
  const wrongly = p.part('.vfchecked').innerHTML;
  await p.type(LINES.join('\n'));
  check('right ones typed over, checked, and typed back: right to the letter', wrongly.includes('Not yet.') && p.part('.vfchecked').innerHTML.includes('Right to the letter.') && !p.saves(), [wrongly, p.part('.vfchecked').innerHTML]);
  // A line broken in two on the way.
  await p.type('One line of it.\nAnd another\none.\nThe last.');
  const broken = [p.v().timed, p.v().lines.length];
  await p.type('One line of it.\nAnd another one!\nThe last.');
  check('a line broken in two and joined again: every line has its time still', same(broken, [false, 4]) && p.v().timed && same(p.v().lines, [[4.25, 9, LINES[0]], [10, 14, 'And another one!'], [15, 19.5, LINES[2]]]), [broken, p.v().lines]);
  await p.click({ vf: 'untime' });
  await p.type('One line of it.\nAnd another one.\nThe last.');
  check('... not where they were left to the app', !p.v().timed, p.v().lines);
  // The check does not come through.
  for (const no of [() => ({ ok: false, error: 'It took too long' }), (w) => { throw new (w('TypeError'))('Failed to fetch'); }]) {
    let fails = true;
    p = await opened({ server: { words: ({ text }, w) => (fails ? no(w) : { ok: true, exact: text === 'right', doubts: [] }) } });
    await p.type('right');
    await p.click({ vf: 'check' }, {}, 6000);
    const said_ = p.part('.vfchecked').innerHTML;
    check('words that could not be checked: said, with the button to try again', /They could not be checked: (It took too long|the app could not reach its server)\.</.test(said_) && said_.includes('data-vf="check">'), said_);
    fails = false;
    await p.click({ vf: 'check' }, {}, 100);
    check('... then they are', p.part('.vfchecked').innerHTML.includes('Right to the letter.'), p.part('.vfchecked').innerHTML);
    fails = true;
    await p.type('other');
    await p.click({ vf: 'check' }, {}, 6000);
    await p.type('others');
    check('... and other words are only not checked yet', p.part('.vfchecked').innerHTML.includes('Changed, and not checked yet.'), p.part('.vfchecked').innerHTML);
  }
  p = await opened({ about: { words: null, exact: undefined } });
  check('none yet: asked for', p.part('.vfchecked').innerHTML.includes('It has no words: write them as you hear them') && !p.v().lines.length, p.part('.vfchecked').innerHTML);
  await p.type('Some words that are said first. And more of them, said later on.');
  check('... written: the lines come with them', p.v().lines.length === 2 && p.part('.vftimes').innerHTML.includes('data-vf="tap"'), [p.v().lines, p.part('.vftimes').innerHTML]);
  p = await opened();
  await p.type('');
  await p.click({ vf: 'save' }, {}, 200);
  check('all taken out: saved so', p.of('keep')[0].text === '', p.of('keep')[0]);
}

// ---- when each line is said

async function times() {
  const loose = { words: { timed: false, text: LINES.join('\n') } };
  let p = await opened({ about: loose });
  check('without times: worked out from the pauses, and said so', !p.v().timed && all(p.v().lines.map((x) => x[0]), [4.21, 9.96, 14.96], 0.05) && p.part('.vftimes').innerHTML.includes('worked out from the pauses in the sound'), p.v().lines);
  // By ear: a press some tenths after each line begins; and one in the middle of the talk, where no pause is.
  await p.click({ vf: 'tap' });
  check('set by ear: the memory plays from its start, the first line stands there, and the next one under it', p.v().play && near(p.w('voiceFixAt()'), 4, 0.1) && p.part('.vftimes').innerHTML.includes(`<p>${LINES[0]}</p>`) && p.part('.vftimes').innerHTML.includes(`<p class="next">${LINES[1]}</p>`), [p.v().play, p.part('.vftimes').innerHTML]);
  await p.run(6300);
  await p.click({ vf: 'next' }, {}, 10);
  check('... a press just after the voice sets in: the line begins there', near(p.v().tap.starts[1], 9.96, 0.03), p.v().tap.starts);
  await p.run(1500);
  let stopped = 0;
  p.key({ key: ' ', preventDefault() { stopped++; }, repeat: true });
  check('... the space bar held down is no press', p.v().tap && p.v().tap.starts.length === 2 && stopped === 1, p.v().tap && p.v().tap.starts);
  p.key({ key: ' ', preventDefault() { stopped++; } });
  await p.run(50);
  check('... pressed where nobody sets in: the line begins at the press, and that was the last', !p.v().tap && p.v().timed && near(p.v().lines[2][0], 11.82, 0.06) && near(p.v().lines[1][0], 9.96, 0.03) && near(p.v().lines[0][0], 4.21, 0.03), p.v().lines);
  check('... each ends where its words do, or as the next begins', near(p.v().lines[0][1], 9.04, 0.05) && near(p.v().lines[1][1], p.v().lines[2][0], 0.001) && near(p.v().lines[2][1], 19.54, 0.05), p.v().lines);
  check('... and is to be saved', p.saves() && p.part('.vftimes').innerHTML.includes('as it was set'));
  p.key({ key: ' ', preventDefault() { stopped++; } });
  check('... the space bar is the page\'s again', stopped === 2, stopped);
  await p.click({ vf: 'save' }, {}, 200);
  check('... saved: every line with its times', same(p.of('keep')[0].lines.map((x) => x[2]), LINES) && near(p.of('keep')[0].lines[1][0], 9.96, 0.03), p.of('keep')[0].lines);

  p = await opened({ about: loose });
  await p.click({ vf: 'tap' }, {}, 10);
  await p.run(20000);
  check('the memory is over before its last line was pressed: nothing is changed, and that is said', !p.v().tap && !p.v().timed && !p.saves() && p.html().includes('over before its last line was pressed'), [p.v().tap, p.html().slice(0, 500)]);
  await p.click({ vf: 'tap' }, {}, 10);
  await p.click({ vf: 'tapstop' });
  check('... stopped half way: the same', !p.v().tap && !p.v().timed && p.w('vimpAudio').paused && p.part('.vftimes').innerHTML.includes('data-vf="tap"'));

  // Moved by tenths, and no line past its neighbours.
  p = await opened();
  await p.click({ vf: 'line', by: '0.1' }, { vfline: '1' });
  check('a line moved: by a tenth, and it is to be saved', near(p.v().lines[1][0], 10.1, 0.001) && p.saves() && p.v().lines[0][1] === 9, p.v().lines);
  for (let k = 0; k < 90; k++) p.w('voiceFixNudge')(1, -0.1);
  check('... not before the one ahead of it', near(p.v().lines[1][0], 4.35, 0.001) && near(p.v().lines[0][1], 4.35, 0.001), p.v().lines);
  for (let k = 0; k < 200; k++) p.w('voiceFixNudge')(1, 0.1);
  check('... nor past the next', near(p.v().lines[1][0], 14.9, 0.001) && p.v().lines[1][1] > p.v().lines[1][0], p.v().lines);
  await p.click({ vf: 'from' }, { vfline: '2' });
  check('a line pressed: heard from there', near(p.w('vimpAudio').currentTime, 15.05, 0.05) && p.v().play.to === 20, p.w('vimpAudio').currentTime);
  await p.click({ vf: 'untime' });
  await p.click({ vf: 'save' }, {}, 200);
  check('left to the app again: its words are saved without times', p.of('keep')[0].text === LINES.join('\n') && !('lines' in p.of('keep')[0]), p.of('keep')[0]);
}

// ---- one of an import that is up: moved in its recording, or shown where it is

async function cut() {
  const loud = flat([[2, 0], [20, 0.3], [3, 0], [18, 0.3], [3, 0], [15, 0.3], [30, 0]]);
  const up = (more = {}) => {
    const p = world({ memories: [M('Zelda', 1, { sound: 0 }), M('Zelda', 2, { sound: 0 }), M('Zelda', 3, { sound: 0 }), M('Rauru', 1, { sound: 0 })], file: loud, ...more });
    const r = { i: 0, name: 'all.mp4', film: false, held: null, id: null, sure: false, take: false, found: [], part: null, read: { long: loud.length * 0.02, levels: loud, media: true, film: false } };
    const parts = [{ id: 'zelda-1', from: 1.75, to: 22.5, sure: true, take: true, wrong: [['end', 20.5, 3]] }, { id: 'zelda-3', from: 45.75, to: 61.5, sure: true, take: true, wrong: [] }], c = { r, by: 'sound', parts, sets: [], twice: 0, on: true };
    Object.assign(p.w('vimp'), { open: true, step: 'review', n: 3, look: { reads: true, latin: true, words: [], order: null, other: 0 }, rows: [r] });
    p.w('vimp').cuts.set(0, c);
    p.w('book').view = 'voice';
    p.w.$('book').hidden = false;
    return { ...p, r, c };
  };
  let p = up();
  p.w('voiceImportDraw')();
  const list = p.html();
  check('in the list of an import: "Put it right" beside what is wrong', list.includes('Its last 3 seconds are missing.') && /data-vi="fix" data-k="0">Put it right</.test(list), list.slice(0, 1500));
  await p.click({ vi: 'fix', k: '0' }, { vicut: '0' }, 600);
  check('... its page: where it is in the recording, without the words, which the list has', p.v().id === 'zelda-1' && p.v().cut && p.v().from === 1.75 && p.v().to === 22.5 && !p.html().includes('data-vfwords') && p.html().includes('Back to the list') && !p.saves(), [p.v().id, p.v().from, p.v().to]);
  const [ask] = p.of('look');
  check('... what lies round it is sent, up to where the next one is, not the whole recording', Buffer.from(ask.levels, 'base64').length === Math.round(45.75 * 50) && near(ask.from, 1.75, 0.001), Buffer.from(ask.levels, 'base64').length);
  check('... and that is what is shown of it, a few seconds more on both sides', all(p.v().view, [0, 30.5], 0.001), p.v().view);
  await p.click({ vf: 'hear', vfkey: 'to' });
  check('... heard out of the recording, opened for it', same(p.cuts, [[19.5, 22.5]]) && p.open.now === 1, [p.cuts, p.open]);
  p.w('voiceFixMove')('to', 25);
  await p.run(600);
  await p.click({ vf: 'save' }, {}, 300);
  check('... taken so: the list has it there, with what is wrong with it now', !p.w('voiceFixing()') && p.c.parts[0].to === 25 && same(p.c.parts[0].wrong, []) && p.c.parts[0].hand && p.w('voiceImportTake()')[0].to === 25 && !p.of('keep').length, p.c.parts[0]);
  check('... among those the player has shown, no more among those known by their sound', p.html().includes(': 1 memory, known by their sound. Press') && /You have shown where this one is:<\/p>\s*<div class="vimaybe"><label><input type="checkbox" data-vipart="0" checked>/.test(p.html()) && p.html().includes('data-vi="fix" data-k="0">Change its ends</a>') && !p.html().includes('is missing') && p.html().includes('Add 2 sounds'), p.html().slice(0, 1800));

  // What the list was playing is silent once the page is up; and nothing of the import is drawn over it.
  p = up();
  p.w('voiceImportDraw')();
  await p.click({ vi: 'part', k: '1' }, { vicut: '0' }, 100);
  const played = !p.w('vimpAudio').paused;
  await p.click({ vi: 'fix', k: '0' }, { vicut: '0' }, 600);
  check('what the list was playing: silent once its page is up', played && p.w('vimpAudio').paused && p.w('vimpPlaying') === '', [played, p.w('vimpPlaying')]);
  p.w.$('bookbody').scrollTop = 300;
  p.w('voiceImportDraw')();
  p.w('voiceImportAgain')();
  check('... and the page is left alone by an import that goes on', p.w.$('bookbody').scrollTop === 300 && p.v().id === 'zelda-1', p.w.$('bookbody').scrollTop);

  // One that was not found: between the two it would stand between.
  p = up();
  p.w('voiceImportDraw')();
  check('one of which there is no sound: offered to be shown', /<a data-vi="cut" data-id="zelda-2">/.test(p.html()), p.html().slice(-1500));
  await p.click({ vi: 'cut', id: 'zelda-2' }, {}, 600);
  check('... looked for between the ones before and after it', p.v().id === 'zelda-2' && p.v().from === 22.5 && p.v().to === 45.75 && p.saves() && p.html().includes('Take it from there'), [p.v().id, p.v().from, p.v().to]);
  p.w('voiceFixMove')('from', 24.75);
  await p.run(600);
  p.w('voiceFixMove')('to', 43.5);
  const looks = p.of('look').length;
  await p.click({ vf: 'save' }, {}, 300);
  check('... its end moved a moment ago: what is wrong is asked of the stretch as it is now, not told of the one before', p.of('look').length === looks + 1 && near(p.of('look').at(-1).to - p.of('look').at(-1).from, 18.75, 0.001), p.of('look').slice(looks).map((x) => [x.from, x.to]));
  check('... then it is one of its parts, in its place, and taken', same(p.c.parts.map((x) => [x.id, x.from, x.take]), [['zelda-1', 1.75, true], ['zelda-2', 24.75, true], ['zelda-3', 45.75, true]]) && p.html().includes('Add 3 sounds'), p.c.parts);
  p = up();
  await p.click({ vi: 'cut', id: 'rauru-1' }, {}, 600);
  check('... with none after it: the beginning of the recording is shown', p.v().from === 0 && p.v().to === 30, [p.v().from, p.v().to]);
  await p.click({ vf: 'back' });
  check('... and left again without a question', !p.w('voiceFixing()') && p.w('vimp').open && p.c.parts.length === 2);
  // A recording cut at its pauses: whether its numbers are right the player has not said yet (its switch is off).
  p = up();
  const three = [['zelda-1', 1.75, 22.5], ['zelda-2', 24.75, 43.5], ['zelda-3', 45.75, 61.5]].map(([id, from, to]) => ({ id, from, to, sure: true, take: true }));
  Object.assign(p.c, { by: 'pauses', on: false, parts: three, fell: three.map((x) => x.id) });
  p.w('voiceImportDraw')();
  const before = [p.w('voiceImportTake()').length, p.html().includes('falls into 3 parts at its pauses, as many as Zelda has memories.')];
  await p.click({ vi: 'cut', id: 'rauru-1' }, {}, 600);
  check('one shown in a recording that was cut at its pauses: those parts are no border to look up to', Buffer.from(p.of('look')[0].levels, 'base64').length === 60 * 50, Buffer.from(p.of('look')[0].levels, 'base64').length);
  p.w('voiceFixMove')('to', 22);
  await p.click({ vf: 'save' }, {}, 600);
  check('... that one is taken, and none of those the player has not agreed to', same(before, [0, true]) && !p.c.on && same(p.w('voiceImportTake()').map((x) => x.id), ['rauru-1']) && p.html().includes('Add 1 sound<') && !/data-vicutit checked/.test(p.html()), [before, p.c.on, p.w('voiceImportTake()').map((x) => x.id)]);
  check('... said to be shown, and the recording is told as it was', p.html().includes('falls into 3 parts at its pauses, as many as Zelda has memories.') && p.html().includes('You have shown where this one is:') && (p.html().split('class="vicuts"')[1] || '').split('</div>')[0].split('<button').length === 4, p.html().slice(0, 1800));
  p.body.fire('change', p.pc.on_({ vicutit: '' }, { checked: true }, { vicut: '0' }));
  await p.run(50);
  check('... then agreed to: all four', p.w('voiceImportTake()').length === 4, p.w('voiceImportTake()').length);
  p.body.fire('change', p.pc.on_({ vicutit: '' }, { checked: false }, { vicut: '0' }));
  p.body.fire('change', p.pc.on_({ vipart: String(p.c.parts.findIndex((x) => x.id === 'rauru-1')) }, { checked: false }, { vicut: '0' }));
  await p.run(50);
  check('... and unticked: none', p.w('voiceImportTake()').length === 0, p.w('voiceImportTake()').length);
  p.w('voiceFixCut')('zelda-2', p.r, p.c.parts.find((x) => x.id === 'zelda-2'));
  await p.run(600);
  p.w('voiceFixMove')('to', 43);
  await p.click({ vf: 'save' }, {}, 600);
  check('... one of its own parts moved by hand: that alone is taken, and it falls into as many as before', same(p.w('voiceImportTake()').map((x) => [x.id, x.to]), [['zelda-2', 43]]) && p.html().includes('falls into 3 parts at its pauses, as many as Zelda has memories.') && p.html().includes('You have shown where these are:'), p.html().slice(0, 1800));
  await p.click({ vi: 'cut', id: 'zelda-3' }, {}, 600);
  p.w('voiceFixMove')('to', 60);
  await p.click({ vf: 'save' }, {}, 600);
  check('... one of them shown from the list of those without a sound: it takes the place of the part it was', p.c.parts.filter((x) => x.id === 'zelda-3').length === 1 && same(p.w('voiceImportTake()').map((x) => x.id).sort(), ['zelda-2', 'zelda-3']), p.c.parts.map((x) => [x.id, x.from, x.to, !!x.hand]));

  // A recording in which nothing was found at all.
  p = up();
  Object.assign(p.c, { parts: null, by: 'sound' });
  p.w('voiceImportDraw')();
  const none = p.html().includes('no memory was found in it by its sound');
  await p.click({ vi: 'cut', id: 'zelda-2' }, {}, 600);
  check('one shown in a recording in which nothing was found: its page comes', none && p.v().id === 'zelda-2' && p.v().from === 0 && p.v().to === 30 && !!p.say(), [none, p.v().id, p.v().from, p.v().to]);
  p.w('voiceFixMove')('to', 22);
  await p.click({ vf: 'save' }, {}, 600);
  check('... and it is taken, no more said to be empty', same(p.w('voiceImportTake()').map((x) => [x.id, x.from, x.to]), [['zelda-2', 0, 22]]) && !p.html().includes('no memory was found') && p.html().includes('You have shown where this one is:') && p.html().includes('data-vicut="0"'), p.html().slice(0, 1200));

  // It could not be compared: what was wrong with it before is still said.
  p = up({ server: { look: () => ({ ok: false, error: 'no' }) } });
  await p.click({ vi: 'fix', k: '0' }, { vicut: '0' }, 600);
  p.w('voiceFixMove')('to', 25);
  await p.click({ vf: 'save' }, {}, 600);
  check('one that could not be compared: it keeps what was said of it', same(p.c.parts[0].wrong, [['end', 20.5, 3]]) && p.c.parts[0].to === 25, p.c.parts[0]);

  // A sound file of its own, of which a piece is missing, and one memory asked for from its row.
  p = up();
  p.w('vimp').cuts.clear();
  Object.assign(p.r, { id: 'zelda-1', sure: true, take: true, wrong: [['start', 0, 2]] });
  p.w('voiceImportDraw')();
  await p.click({ vi: 'fix' }, { vifile: '0' }, 600);
  check('a file of its own: all of it is shown to begin with', p.v().from === 0 && near(p.v().to, 91, 0.001) && p.v().view[1] === 91, [p.v().from, p.v().to, p.v().view]);
  p.w('voiceFixMove')('to', 23);
  await p.click({ vf: 'save' }, {}, 300);
  check('... then only that part of it is taken', same(p.w('voiceImportTake()').map((x) => [x.i, x.id, x.from, x.to]), [[0, 'zelda-1', 0, 23]]), p.w('voiceImportTake()').map((x) => [x.i, x.id, x.from, x.to]));
  p = up({ server: { keep: () => ({ ok: true, kept: 1, words: 0, exact: 0 }) } });
  p.w('vimp').cuts.clear();
  p.w('vimp').one = 'zelda-2';
  Object.assign(p.r, { id: 'zelda-2', sure: true, take: true });
  p.w('voiceFixCut')('zelda-2', p.r);
  await p.run(600);
  p.w('voiceFixMove')('from', 24.75);
  p.w('voiceFixMove')('to', 43.5);
  await p.click({ vf: 'save' }, {}, 500);
  const sent = p.of('keep')[0];
  check('one memory out of a long recording: shown where, and kept at once', sent && same(sent.take.map((x) => [x.id, x.from, x.to, x.lead]), [['zelda-2', 24.75, 43.5, 4]]) && !p.w('vimp').open && p.open.now === 0, [sent, p.open]);
}

(async () => {
  said();
  for (const part of [marks, kept, ends, leaving, words, times, cut]) await part();
  done();
})();
