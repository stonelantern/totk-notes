// Checks the playing of a voice memory (app/web/voiceplay.js), and the sensor's beat, in one window and in the app's two at once, on a made-up browser
// (voicekit.js): a memory found shows its sheet and then plays by itself, in one window only; several found at once take
// their turn; every button works in either window and never leaves both sounding; one that cannot be played says so; the listening journey goes from one to the next and
// ends when the player moves the map; one that was cut out of a longer file is played from its start to its end within it. And its words: a text cut into
// lines, when each is said, and the line shown.
//
//   node spike/test_voiceplay.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done } = require('./jskit');
const { desk, settle } = require('./voicekit');

const M = (who, no, more = {}) => ({ id: `${who.toLowerCase()}-${no}`, who, no, pos: [no * 100, 200, 0], layer: { Zelda: 'surface', Rauru: 'sky', Kohga: 'depths' }[who], title: `Title ${no}`, found: 0, sound: 1, ...more });
// Zelda 1, 2, 3, 4 and 7: files of 10, 6, 8, 7 and 7 s, and Rauru 1 one of 5. Zelda 5 has none, Zelda 6 a broken one.
const SOUNDS = { 'zelda-1': { length: 10, about: { long: 10 } }, 'zelda-2': { length: 6 }, 'zelda-3': { length: 8, about: { long: 8 } }, 'zelda-4': { length: 7, about: { long: 7 } }, 'zelda-6': { length: 5, broken: true }, 'zelda-7': { length: 7 }, 'rauru-1': { length: 5 } };
const made = (more = {}) => desk({ memories: [M('Zelda', 1), M('Zelda', 2), M('Zelda', 3), M('Zelda', 4), M('Zelda', 5, { sound: undefined }), M('Zelda', 6), M('Zelda', 7), M('Rauru', 1)], sounds: SOUNDS, ...more });
const find = (pc, ...ids) => pc.news(() => { for (const m of pc.memories) if (ids.includes(m.id)) m.found = 5; });
const near = (a, b, by) => Math.abs(a - b) <= by;
// Whether two of the sounds heard ever overlap.
const over = (heard) => heard.some((a, i) => heard.some((b, k) => k > i && a.from < b.to && b.from < a.to));
const ids = (heard) => heard.map((h) => h.id).join(' ');

async function oneWindow() {
  const pc = made(), w = pc.open();
  await pc.run(1000);
  check('at the start nothing plays and no bar is up', pc.heard.length === 0 && !pc.playing().length && w.$('voicebar').hidden);
  const t0 = pc.t;
  find(pc, 'zelda-1');
  await pc.run(3300);
  const bar = w.$('voicebar');
  check('found: the sheet, "Voice memory located.", with the place, and one chime', !bar.hidden && bar.innerHTML.includes('Voice memory located.') && bar.innerHTML.includes('Title 1')
        && pc.chimes.length === 1 && pc.chimes[0].which === 'mid', [bar.hidden, bar.innerHTML.slice(0, 80), pc.chimes]);
  check('... in front of an icon\'s card that is open', w.front === 'voicebar', w.front);
  check('... and nothing plays yet', !pc.playing().length);
  await pc.run(700);
  check('3.5 s after it, it plays by itself', pc.playing().join() === 'main' && near(w.audio.sounding.from - t0, 3500, 150), w.audio.sounding && w.audio.sounding.from - t0);
  check('... in the bar, as the player', !bar.hidden && bar.innerHTML.includes('data-vpid="zelda-1"') && !bar.innerHTML.includes('located'));
  await pc.run(4000);
  check('where it is, is the time since it began', near(w('voiceAt()'), (pc.t - w.audio.sounding.from) / 1000, 0.05), w('voiceAt()'));
  await pc.run(6500);
  check('it plays to its end once', pc.heard.length === 1 && near(pc.heard[0].till, 10, 0.01), pc.heard);
  await pc.run(6800);
  check('the bar stays a while after it', !bar.hidden);
  await pc.run(1700);
  check('... and goes by itself 8 s after its end', bar.hidden);
  await pc.run(20000);
  check('nothing more is played or chimed', pc.heard.length === 1 && pc.chimes.length === 1, [pc.heard, pc.chimes]);

  // Found while its own switch is off: the sheet only.
  w('voicePrefs').auto = false;
  find(pc, 'zelda-4');
  await pc.run(4000);
  check('"Play when found" off: the sheet, and no sound', !bar.hidden && bar.innerHTML.includes('data-vpid="zelda-4"') && pc.heard.length === 1 && !pc.playing().length);
  bar.hover = true;
  await pc.run(30000);
  check('... which stays under the mouse', !bar.hidden);
  bar.hover = false;
  await pc.run(8500);
  check('... and else goes too', bar.hidden);
}

// A sound's words, said in these lines; and the lines standing over the Compact window's map (voiceSub), the ones on their way out left out.
const said = (...lines) => ({ timed: true, text: lines.map((l) => l[2]).join(' '), lines });
function overMap(o) {
  const lines = [], box = o.$('voicesub'), up = () => lines.filter((el) => !el.gone);
  const room = { appendChild(el) { lines.push(el); el.gone = false; el.classList = { add: () => { el.gone = true; } }; el.remove = () => { lines.splice(lines.indexOf(el), 1); }; } };
  box.querySelector = (q) => (q === '.vst' ? room : lines[0] || null);
  box.querySelectorAll = up;
  return () => up().map((el) => /class="tx">([^<]*)</.exec(el.innerHTML)[1]).join('|');
}
async function overTheMap() {
  const pc = made({ sounds: { ...SOUNDS, 'zelda-1': { length: 10, about: { long: 10, words: said([0, 3, 'One.'], [3, 10, 'Two.']) } } } }), w = pc.open(), o = pc.open({ compact: true }), seen = overMap(o);
  await pc.run(500);
  check('nothing told: no words over the map', seen() === '', seen());
  w('voicePress')('zelda-1');
  await pc.run(1500);
  const one = seen();
  await pc.run(2000);
  check('told: each line in its turn, alone', one === 'One.' && seen() === 'Two.', [one, seen()]);
  w('voicePress')('zelda-1');
  await pc.run(200);
  check('... and paused as one had just taken the other\'s place: none', seen() === '', seen());
  w('voicePress')('zelda-1');
  await pc.run(300);
  check('... which is back when it goes on', seen() === 'Two.', seen());
  await pc.run(8000);
  check('... and gone at its end', seen() === '', seen());
}

// Its bar among the windows that lie over the map (card.js toFront): in front where it comes up for one that begins, and only then.
async function inFront() {
  const pc = made({ sounds: { ...SOUNDS, 'zelda-1': { length: 10, about: { long: 10, words: said([0, 10, 'A line, and more.']) } } } }), w = pc.open(), o = pc.open({ compact: true }), seen = overMap(o);
  const front = () => { const was = [w, o].map((x) => (x.$('voicebar').hidden ? 'none' : x.front ? 'front' : 'as it was')).join(', '); w.front = o.front = null; return was; };
  await pc.run(500);
  w('card').m = { vid: 'zelda-1' };
  w('voicePress')('zelda-1');
  await pc.run(1000);
  let is = front();
  check('played on its card, which tells it there: only the Compact window has the bar, and in front', is === 'none, front', is);
  o('card').m = { vid: 'zelda-1' };
  await pc.run(300);
  const on = [o.$('voicebar').hidden, seen()];
  o('card').m = null;
  await pc.run(300);
  is = front();
  check('... its card open there too: no bar and no words over the map', on.join() === 'true,', on);
  check('... until that is closed', is === 'none, as it was' && seen() === 'A line, and more.', [is, seen()]);
  w('card').m = { vid: 'a korok' };
  await pc.run(300);
  is = front();
  check('... another icon\'s card opened: the bar is there too, and leaves that in front', is === 'as it was, as it was', is);
  w('voiceClose')();
  w('voiceJourney')(['zelda-2', 'zelda-3']);
  await pc.run(1000);
  is = front();
  check('... closed and a journey begun: in front in both', is === 'front, front', is);
  await pc.run(8000);
  is = front();
  check('... whose next one leaves things as they are', w('vnow').id === 'zelda-3' && is === 'as it was, as it was', [w('vnow'), is]);
  await pc.run(3000);
  find(pc, 'zelda-7');
  await pc.run(9000);
  is = front();
  check('... and one found meanwhile comes in front once it is its turn', w('vsheet').id === 'zelda-7' && is === 'front, front', [w('vsheet').id, is]);
}

// A memory cut out of a recording lies in a file that is a little longer at both ends: here from its 4th second to its 14th, of 18.
async function inside() {
  const pc = desk({ memories: [M('Zelda', 1, { found: 1, sound: 1 }), M('Zelda', 2, { found: 1, sound: 1 })], sounds: { 'zelda-1': { length: 18, about: { long: 10, from: 4, to: 14 } }, 'zelda-2': { length: 6 } } });
  const w = pc.open(), o = pc.open({ compact: true });
  await pc.run(500);
  w('voicePress')('zelda-1');
  await pc.run(3000);
  const since = (pc.t - w.audio.sounding.from) / 1000;
  check('a memory within its file: it begins where the memory does', w.audio.sounding.at === 4 && near(w('voiceAt()'), since, 0.05) && near(o('voiceAt()'), since, 0.1), [w.audio.sounding, w('voiceAt()'), o('voiceAt()')]);
  w('voicePress')('zelda-1');
  await pc.run(500);
  const at = w('voiceAt()');
  check('... stopped: where it is in the memory, not in the file', near(at, since, 0.1) && near(pc.heard[0].till, 4 + at, 0.02) && near(o('voiceAt()'), at, 0.02), [at, pc.heard]);
  w('voicePress')('zelda-1');
  await pc.run(20000);
  check('... and on from there, to the memory\'s end and no further', pc.heard.length === 2 && near(pc.heard[1].at, 4 + at, 0.02) && near(pc.heard[1].till, 14, 0.06) && w('vnow').done && w('vnow').at === 0 && !w('vnow').on, [pc.heard, w('vnow')]);
  pc.heard.length = 0;
  w('voiceTo')('zelda-1', 8);
  w('voicePress')('zelda-1');
  await pc.run(1000);
  w.audio.pause();                                     // (a media key)
  await pc.run(100);
  check('... from a place in it, and stopped from outside', near(pc.heard[0].at, 12, 0.01) && near(w('vnow').at, pc.heard[0].till - 4, 0.02) && !w('vnow').on, [pc.heard, w('vnow')]);
  await pc.run(8000);
  check('... which stays so', pc.heard.length === 1 && !w('vnow').done && !w('vnow').on, w('vnow'));
  w.audio.currentTime = 14;                            // (and moved on to its very end while it is silent)
  await pc.run(3000);
  check('... silent, it does not come to its end', !w('vnow').done && !w('vnow').on, w('vnow'));
  // Its sound stands still for two seconds on the way, as while a file is being fetched.
  pc.heard.length = 0;
  w('voiceTo')('zelda-1', 0);
  w('voicePress')('zelda-1');
  await pc.run(3000);
  w.audio.sounding.from += 2000;
  await pc.run(20000);
  check('it stood still for two seconds: heard to its end all the same', pc.heard.length === 1 && near(pc.heard[0].till, 14, 0.06) && w('vnow').done, [pc.heard, w('vnow')]);
  pc.heard.length = 0;
  w('voiceJourney')(['zelda-1', 'zelda-2']);
  await pc.run(40000);
  check('... in a journey: the next one after its end', ids(pc.heard) === 'zelda-1 zelda-2' && pc.heard[0].at === 4 && near(pc.heard[0].till, 14, 0.06) && pc.heard[1].at === 0 && near(pc.heard[1].till, 6, 0.02), pc.heard);
  pc.heard.length = 0;
  o('voicePress')('zelda-1');
  await pc.run(4000);
  o('voicePress')('zelda-2');
  await pc.run(9000);
  check('... another one begun meanwhile is not ended by it', ids(pc.heard) === 'zelda-1 zelda-2' && near(pc.heard[1].till, 6, 0.02), pc.heard);
}

// What the ring round its icon moves by (voiceLoud; its numbers: test_voicering.js), in both windows: the loudness of the moment that is
// heard, in the one that is silent too. The memory is its file's 4th to 14th second: two of silence, four loud, four half as loud.
async function loudness() {
  const rate = 1000, pcm = Float32Array.from({ length: 18 * rate }, (_, i) => { const s = i / rate; return (s < 4 || s >= 14 ? 0.9 : s < 6 ? 0 : s < 10 ? 0.3 : 0.15) * Math.sin(i * 0.9); });
  const about = { long: 10, from: 4, to: 14 }, pc = desk({ memories: [M('Zelda', 1, { found: 1 }), M('Zelda', 2, { found: 1 })], sounds: { 'zelda-1': { length: 18, about }, 'zelda-2': { length: 6 } } });
  const windows = [pc.open(), pc.open({ compact: true })];
  for (const w of windows) w('globalThis').voiceDecode = async () => ({ pcm, rate });
  await pc.run(500);
  const now = () => windows.map((w) => +w('voiceLoud("zelda-1")').toFixed(1)).join('|');
  // (the ring asks all the time, and so the file is on its way as soon as it is there)
  const film = async (...ms) => { const out = []; for (const n of ms) { for (let k = 0; k < n; k += 100) { now(); await pc.run(100); } out.push(now()); } return out.join(' '); };
  windows[0]('voicePress')('zelda-1');
  const told = await film(1000, 3000, 4000);
  check('how loud it is told, in both windows, at the moment that is heard', told === '0|0 1|1 0.5|0.5' && pc.playing().join() === 'main', [told, pc.playing()]);
  windows[1]('voicePress')('zelda-1');
  await pc.run(100);
  const paused = now();
  windows[1]('voicePress')('zelda-1');
  await pc.run(200);
  check('... none while it is paused, and on from there', `${paused} ${now()}` === '0|0 0.5|0.5', [paused, now()]);
  await pc.run(10000);
  check('... none once it is told', now() === '0|0', now());
  // (its start and end moved by hand: the file, and its address, are the same)
  pc.news(() => Object.assign(about, { long: 4, from: 8, to: 12 }));
  await pc.run(200);
  windows[1]('voicePress')('zelda-1');
  const after = await film(1000, 2000);
  check('... and by its new part once that has been put right by hand', after === '1|1 0.5|0.5', after);
  windows[1]('voicePress')('zelda-2');
  await pc.run(1000);
  check('... none while another one is told', now() === '0|0' && pc.playing().length === 1, now());
}

async function several() {
  const pc = made(), w = pc.open(), bar = w.$('voicebar');
  await pc.run(500);
  const t0 = pc.t;
  find(pc, 'zelda-1', 'zelda-5', 'zelda-7');
  await pc.run(1000);
  check('three at once: the first one\'s sheet', bar.innerHTML.includes('Title 1'));
  await pc.run(60000);
  check('each that has a sound plays, one after the other', ids(pc.heard) === 'zelda-1 zelda-7' && !over(pc.heard) && pc.heard.every((h) => near(h.till, SOUNDS[h.id].length, 0.02)), pc.heard);
  // 1: sheet 3.5 s, 10 s told. Then at once 5: sheet 3.5 s, no sound, 3 s more. Then 7: 3.5 s, and it plays.
  check('... the one without a sound shown in between for 6.5 s', near(pc.heard[1].from - pc.heard[0].to, 3500 + 3000 + 3500, 200), pc.heard[1].from - pc.heard[0].to);
  check('... a chime for each', pc.chimes.map((c) => c.which).join() === 'mid,mid,mid', pc.chimes);
  check('... and the bar gone in the end', bar.hidden && pc.t - t0 > 30000);

  // One found while another is told: it waits.
  pc.heard.length = 0;
  w('voicePlay')('zelda-1');
  await pc.run(3000);
  find(pc, 'zelda-2');
  await pc.run(3000);
  check('found while another is told: that one goes on, the new one waits', pc.playing().length === 1 && w.audio.sounding.id === 'zelda-1');
  await pc.run(20000);
  check('... and plays after it', ids(pc.heard) === 'zelda-1 zelda-2' && near(pc.heard[0].till, 10, 0.02) && !over(pc.heard), pc.heard);

  // Closed: that was enough of them.
  const pd = made(), d = pd.open();
  await pd.run(500);
  find(pd, 'zelda-1', 'zelda-4', 'zelda-7');
  await pd.run(6000);
  check('(three found, the first one is told)', ids(pd.playing().map(() => d.audio.sounding)) === 'zelda-1');
  await d.$('voicebar').fire('click', pd.on_({ vb: 'close' }));
  await pd.run(60000);
  check('the bar closed: silent, and the ones still waiting do not come up', d.$('voicebar').hidden && ids(pd.heard) === 'zelda-1' && near(pd.heard[0].till, 2.5, 0.2), pd.heard);
  // The sheet of one without a sound is up, and the player starts another.
  find(pd, 'zelda-5');
  await pd.run(3000);
  d('voicePress')('zelda-2');
  await pd.run(1000);
  check('another one started over a sheet: the bar is that one\'s', d.$('voicebar').innerHTML.includes('data-vpid="zelda-2"') && !d.$('voicebar').innerHTML.includes('Title 5'), d.$('voicebar').innerHTML.slice(0, 200));
}

async function buttons() {
  const pc = made(), w = pc.open();
  await pc.run(500);
  w('voicePress')('zelda-1');
  await pc.run(4000);
  w('voicePress')('zelda-1');
  await pc.run(1000);
  const at = pc.heard[0].till;
  check('play, then pause', pc.heard.length === 1 && near(at, 3.96, 0.1) && !pc.playing().length && near(w('voiceAt()'), at, 0.02), [pc.heard, w('voiceAt()')]);
  await pc.run(5000);
  w('voicePress')('zelda-1');
  await pc.run(1000);
  check('play again: it goes on from there', near(w.audio.sounding.at, at, 0.02), w.audio.sounding);
  w('voicePress')('zelda-1');
  await pc.run(100);
  w('voiceTo')('zelda-1', 7);
  await pc.run(1000);
  check('its time line clicked while paused: there, and still paused', !pc.playing().length && w('voiceAt()') === 7, w('vnow'));
  w('voicePress')('zelda-1');
  await pc.run(1000);
  check('... and goes on from there', w.audio.sounding && w.audio.sounding.at === 7);
  w('voicePress')('zelda-4');
  await pc.run(1000);
  check('another one: the first stops, this one starts at its beginning', pc.playing().length === 1 && w.audio.sounding.id === 'zelda-4' && w.audio.sounding.at === 0 && !over(pc.heard));
  w('voiceTo')('zelda-4', 5);
  await pc.run(500);
  check('a moment clicked on the time line', w.audio.sounding.at === 5 && near(w('voiceAt()'), 5.5, 0.1), [w.audio.sounding, w('voiceAt()')]);
  await pc.run(5000);
  check('... to the end, and then from the beginning again', !pc.playing().length && w('vnow').done === true);
  w('voicePress')('zelda-4');
  await pc.run(500);
  check('... pressed after its end: from the start', w.audio.sounding.at === 0);
  // Stopped from outside the page (a media key, a headset taken off).
  w.audio.pause();
  await pc.run(500);
  check('paused by a media key: the page shows it so', w('vnow').on === false && near(w('vnow').at, 0.5, 0.1), w('vnow'));
  // And started from there: as its button is.
  w.audio.play();
  await pc.run(1000);
  check('... and played by one: it goes on from there, as the page shows it', w.audio.sounding && near(w.audio.sounding.at, 0.5, 0.1) && w('vnow').on === true && near(w('voiceAt()'), 1.5, 0.15), [w.audio.sounding, w('vnow')]);
  await pc.run(9000);
  w.audio.play();
  await pc.run(1000);
  check('... after its end: from the start', w('vnow').on === true && w.audio.sounding && w.audio.sounding.at === 0, [w.audio.sounding, w('vnow')]);
  w('voiceClose')();
  check('closed: nothing left', w('vnow') === null && w.$('voicebar').hidden);
  await pc.run(500);
  w.audio.play();
  await pc.run(500);
  check('... nor does such a key bring it back', !pc.playing().length && w('vnow') === null, w('vnow'));
  w('voicePress')('zelda-2');
  await pc.run(7500);
  w('voiceClose')();                                  // (told a moment ago: its bar would have gone by itself in some seconds)
  w('voicePress')('zelda-1');
  await pc.run(1000);
  w('voicePress')('zelda-1');
  await pc.run(20000);
  check('... (it was at its end)', pc.heard.some((h) => h.id === 'zelda-2' && near(h.till, 6, 0.02)), pc.heard);
  check('one paused: its bar stays, whatever was closed before it', w('vnow').id === 'zelda-1' && !w.$('voicebar').hidden, w('vnow'));
  // Pressed twice within a moment: the browser tells of the start when it is stopped again already.
  w('voicePress')('zelda-1');
  await settle();
  w('voicePress')('zelda-1');
  await pc.run(1000);
  check('played and stopped at once: it stays so', !pc.playing().length && w('vnow').on === false, w('vnow'));
  w('voiceClose')();
  // Stopped for another file: the browser never tells of that pause, and the next one it tells of is not ours.
  w('voicePress')('zelda-1');
  await pc.run(1000);
  w('voicePress')('zelda-4');
  await pc.run(1000);
  w.audio.pause();
  await pc.run(500);
  check('one after another, and then paused by a media key: the page shows it so', w('vnow').id === 'zelda-4' && w('vnow').on === false && near(w('vnow').at, 1, 0.1), w('vnow'));
  w('voiceClose')();

  pc.heard.length = 0;
  w('voicePress')('zelda-3');
  await pc.run(20000);
  check('one that nothing stops: from its first moment to its last', pc.heard.length === 1 && pc.heard[0].at === 0 && near(pc.heard[0].till, 8, 0.001) && !w('voiceTelling()'), pc.heard);
  const loads = w.audio.loads;
  w('voicePress')('zelda-3');
  await pc.run(3000);
  w('voicePress')('rauru-1');
  await pc.run(8000);
  check('... heard again: its file is not read again; another one: from its own start', ids(pc.heard) === 'zelda-3 zelda-3 rauru-1' && pc.heard[2].at === 0 && near(pc.heard[2].till, 5, 0.001) && w.audio.loads === loads + 1, [pc.heard, w.audio.loads - loads]);
  w('voicePress')('zelda-5');
  await pc.run(500);
  check('one without a sound: nothing', !pc.playing().length && w('vnow').id === 'rauru-1');
  w('voicePress')('zelda-6');
  await pc.run(1000);
  check('one that cannot be played: said, and not taken for playing', w('vnow').err.includes('cannot be played') && !w('voiceTelling()'), w('vnow'));
  w('voicePress')('zelda-1');
  await pc.run(1000);
  check('... and the next one plays', w.audio.sounding && w.audio.sounding.id === 'zelda-1' && !w('vnow').err);
  w('voicePress')('zelda-2');
  await pc.run(1000);
  check('one whose length nobody has told: the sound says it', w('voiceSounds').get('zelda-2').long === 6 && w('vnow').long === 6, w('vnow'));

  // Pressed again before it has begun: at every moment of its start.
  const wrong = [];
  for (const ms of [0, 2, 5, 9, 10, 11, 15, 22, 29, 30, 31, 33, 35, 36, 60]) {
    const pd = made(), d = pd.open();
    await pd.run(500);
    d('voicePress')('zelda-1');
    await pd.run(ms);
    d('voicePress')('zelda-1');
    await pd.run(2000);
    if (pd.playing().length || d('vnow').on) wrong.push([ms, pd.playing(), d('vnow')]);
    d('voicePress')('zelda-1');
    await pd.run(ms);
    d('voicePress')('zelda-3');
    await pd.run(2000);
    if (!d.audio.sounding || d.audio.sounding.id !== 'zelda-3' || d.audio.sounding.at !== 0) wrong.push([ms, d.audio.sounding]);
  }
  check('pressed twice in a row, however fast: paused, and silent; another pressed: that one, from its beginning', !wrong.length, wrong);

  const shy = made(), s = shy.open({ shy: true });
  await shy.run(500);
  find(shy, 'zelda-1');
  await shy.run(4000);
  check('a window the browser lets no sound start in: not told as the file\'s fault, the button waits', !shy.playing().length && s('vnow').on === false && s('vnow').err === '', s('vnow'));
  s.shy = false;
  s('voicePress')('zelda-1');
  await shy.run(500);
  check('... and plays when pressed', shy.playing().length === 1);
}

// A file that is slow to come, and a window that is gone before it had come.
async function slow() {
  const pc = made({ sounds: { ...SOUNDS, 'zelda-7': { length: 7, slow: 14000 } } }), w = pc.open();
  await pc.run(500);
  w('voicePlay')('zelda-7', 3);
  await pc.run(8000);
  check('its file is slow to come: shown as asked for', w('voiceTelling()') && !pc.playing().length);
  await pc.run(4000);
  check('... for ten seconds', !w('voiceTelling()'), w('vnow'));
  await pc.run(4000);
  check('... and it is told all the same once it has come, from where it was asked for', pc.playing().length === 1 && w.audio.sounding.at === 3 && !pc.heard.length && w('voiceTelling()') && w('vnow').on === true && !w('vnow').done, [w('vnow'), w.audio.sounding, pc.heard]);

  const way = made({ sounds: { ...SOUNDS, 'zelda-7': { length: 7, slow: 9000 } } }), j = way.open();
  await way.run(500);
  j('voiceJourney')(['zelda-7', 'zelda-1']);
  await way.run(10800);
  check('... in a journey ten seconds from when it is there', j('voiceTelling()') && j('voiceGuiding()') && !way.playing().length, j('vnow'));
  await way.run(2000);
  check('... and then it is told', way.playing().length === 1 && j('vnow').id === 'zelda-7' && j('voiceGuiding()'), j('vnow'));

  const pd = made(), a = pd.open(), b = pd.open({ compact: true });
  await pd.run(500);
  pd.state = 1;
  await pd.run(3000);
  a('voicePress')('zelda-2');
  await pd.run(12);
  check('(asked for there, and its length not known yet)', b('vnow').on && b('vnow').long == null && !pd.playing().length, b('vnow'));
  a.vanish();
  pd.chimes.length = 0;
  await pd.run(8000);
  check('a window gone before it came to sound: taken for playing for a while', b('voiceTelling()') && !pd.chimes.length);
  await pd.run(9000);
  check('... and no longer: the sensor is heard again', !b('voiceTelling()') && pd.chimes.length > 0, [b('vnow'), pd.chimes]);
  find(pd, 'zelda-1');
  await pd.run(4000);
  check('... and one found is told', pd.playing().join() === 'compact', b('vnow'));
}

// A window hidden behind the game: the browser loads no sound file there before it has played something.
async function minimised() {
  const pc = made(), w = pc.open();
  await pc.run(500);
  w.hide();
  await pc.run(3000);
  find(pc, 'zelda-1');
  await pc.run(4000);
  check('found while the window is minimised, with nothing heard in it yet: it sounds all the same', pc.playing().length === 1 && !pc.heard.length, [w.loaded, w('vnow')]);

  const pb = made(), b = pb.open({ hidden: true });
  await pb.run(500);
  find(pb, 'zelda-1');
  await pb.run(4000);
  check('opened minimised and never seen: it sounds too', pb.playing().length === 1, [b.loaded, b('vnow')]);
  pb.news(() => {});
  await pb.run(500);
  b.show();
  b.hide();
  await pb.run(500);
  check('... for one silent stream, muted and put away again', b.streams.length === 1 && b.streams[0].muted && !b.streams[0].open, b.streams);

  const pr = made(), r = pr.open({ hidden: true, refuses: 1 });
  await pr.run(500);
  pr.news(() => {});
  await pr.run(500);
  find(pr, 'zelda-1');
  await pr.run(4000);
  check('... refused once: tried again at the next news', r.streams.length === 2 && r.streams.every((s) => !s.open) && pr.playing().length === 1, [r.streams, r('vnow')]);

  const po = made(), o = po.open({ AudioContext: undefined });
  await po.run(500);
  find(po, 'zelda-1');
  await po.run(4000);
  check('a browser without one: found, told and shown all the same', po.playing().length === 1 && !o.$('voicebar').hidden && o('voice').list.length > 1, [po.playing(), o('vnow')]);

  const pn = desk({ memories: [M('Zelda', 1, { sound: 0 })] }), n = pn.open();
  await pn.run(1000);
  const before = n.streams.length;
  pn.news(() => { pn.memories[0].sound = 3; pn.sounds['zelda-1'] = { length: 3 }; });
  await pn.run(1000);
  check('without a sound of the player\'s: nothing; once one is added: then', !before && !n.loaded.length && n.streams.length === 1, [before, n.loaded, n.streams]);
}

async function twoWindows() {
  // Both hear of a memory found within a few ms of each other, whichever first.
  for (const [lagMain, lagCompact] of [[0, 0], [0, 7], [7, 0], [0, 40], [40, 0]]) {
    const pc = made(), a = pc.open({ lag: lagMain }), b = pc.open({ compact: true, lag: lagCompact });
    await pc.run(700);
    find(pc, 'zelda-1', 'zelda-4');
    await pc.run(5000);
    const now = pc.playing();
    await pc.run(40000);
    check(`found, the windows ${lagMain} and ${lagCompact} ms late: each plays once, in one window, one chime each`, now.length === 1 && ids(pc.heard) === 'zelda-1 zelda-4' && !over(pc.heard)
          && pc.chimes.length === 2, [now, pc.heard, pc.chimes]);
    check('... and both bars are gone at the end', a.$('voicebar').hidden && b.$('voicebar').hidden);
  }

  const pc = made(), a = pc.open(), b = pc.open({ compact: true });
  await pc.run(500);
  a('voicePress')('zelda-1');
  await pc.run(3000);
  check('played in one window, shown in the other', pc.playing().join() === 'main' && b('voiceTelling()') && near(b('voiceAt()'), a('voiceAt()'), 0.1) && !b.$('voicebar').hidden, [b('voiceAt()'), a('voiceAt()')]);
  b('voicePress')('zelda-1');
  await pc.run(500);
  check('the other window\'s pause stops it', !pc.playing().length && a('vnow').on === false && near(a('vnow').at, 3, 0.15), a('vnow'));
  b('voicePress')('zelda-1');
  await pc.run(1000);
  check('... and its play goes on from there, in that window', pc.playing().join() === 'compact' && near(b.audio.sounding.at, 3, 0.15), b.audio.sounding);
  a('voiceTo')('zelda-1', 1);
  await pc.run(1000);
  check('the first one\'s time line takes it back', pc.playing().join() === 'main' && a.audio.sounding.at === 1);
  b('voicePress')('zelda-4');
  await pc.run(1000);
  check('another memory in the other window: only that one', pc.playing().join() === 'compact' && b.audio.sounding.id === 'zelda-4' && a('vnow').id === 'zelda-4');
  check('never two at a time in all of it', !over(pc.heard), pc.heard);
  a('voicePress')('zelda-1'); b('voicePress')('zelda-2');
  await pc.run(1000);
  check('both pressed at the same moment: one of them, and never both', pc.playing().length === 1 && a('vnow').id === b('vnow').id && !over(pc.heard.concat(pc.windows.map((w) => w.audio.sounding && { ...w.audio.sounding, to: pc.t }).filter(Boolean))), [pc.playing(), a('vnow'), b('vnow'), pc.heard]);
  const both = [];
  for (const ms of [0, 1, 3, 4, 5, 9, 12, 20, 26, 30, 34, 36, 40, 90]) {
    const pd = made(), c = pd.open(), d = pd.open({ compact: true });
    await pd.run(500);
    c('voicePress')('zelda-1');
    await pd.run(ms);
    d('voicePress')('zelda-4');
    await pd.run(1500);
    // (the first one's sound beginning in the few ms the other's press takes to be known here: then that one may stay)
    const now = [c, d].map((x) => x.audio.sounding && { ...x.audio.sounding, to: pd.t }).filter(Boolean), id = now.length && now[0].id;
    if (now.length !== 1 || over(pd.heard.concat(now)) || c('vnow').id !== id || d('vnow').id !== id || (id !== 'zelda-4' && (ms < 30 || ms > 35))) both.push([ms, now, pd.heard]);
  }
  check('one pressed here and another there, at every moment of its start: the later one, never both, and both windows show it', !both.length, both);
  // A key's "play" in the window that is not telling it: that one stays silent.
  const quiet = pc.windows.find((w) => w.win !== pc.playing()[0]);
  quiet.audio.play();
  await pc.run(500);
  check('a media key\'s play that reaches the other window: silent there', pc.playing().length === 1 && pc.playing()[0] !== quiet.win && !over(pc.heard.filter((h) => h.to - h.from > 10)), [pc.playing(), pc.heard.slice(-2)]);
  const one = pc.windows.find((w) => w.win === pc.playing()[0]), other = pc.windows.find((w) => w !== one);
  one.close();
  await pc.run(1000);
  check('the window that sounds is closed: the other shows it stopped', !other('voiceTelling()') && other('vnow').on === false, other('vnow'));
  other('voicePress')(other('vnow').id);
  await pc.run(500);
  check('... and can go on with it', pc.playing().join() === other.win && other.audio.sounding.at > 0.5, other.audio.sounding);

  // Closed in the one: closed in the other, at each of its moments; and the ones waiting do not come up there either.
  for (const [when, ms, n] of [['while the sheet is up, before anything was played', 1200, 0], ['while the first one is told', 6000, 1], ['after its end', 14500, 1]]) {
    for (const first of [0, 1]) {
      const px = made(), xs = [px.open(), px.open({ compact: true })];
      await px.run(500);
      find(px, ...(n && ms > 9000 ? ['zelda-1'] : ['zelda-1', 'zelda-4', 'zelda-5']));
      await px.run(ms);
      const up = xs.every((x) => !x.$('voicebar').hidden);
      await xs[first].$('voicebar').fire('click', px.on_({ vb: 'close' }));
      await px.run(50);
      const gone = xs.every((x) => x.$('voicebar').hidden && x('vnow') === null) && !px.playing().length;
      px.chimes.length = 0;
      await px.run(40000);
      check(`closed in the ${xs[first].win} window ${when}: in both, and nothing more comes`, up && gone && px.heard.length === n && !px.chimes.length && xs.every((x) => x.$('voicebar').hidden), [up, gone, px.heard, px.chimes]);
      if (n) continue;
      find(px, 'rauru-1');
      await px.run(1200);
      const again = xs.every((x) => !x.$('voicebar').hidden);
      await xs[first].$('voicebar').fire('click', px.on_({ vb: 'close' }));
      await px.run(4000);
      check('... and so again with the next one found, nothing having played in between', again && xs.every((x) => x.$('voicebar').hidden) && !px.heard.length, [again, px.heard]);
    }
  }
  // A journey begun in the main window while found ones wait: they are let go in the Compact one as well.
  const pj = made(), j = pj.open(), k = pj.open({ compact: true });
  await pj.run(500);
  find(pj, 'zelda-1', 'zelda-4', 'zelda-7');
  await pj.run(4000);
  j('voiceJourney')(['zelda-2', 'zelda-1']);
  await pj.run(6000);
  find(pj, 'rauru-1');
  await pj.run(60000);
  check('a journey begun while found ones wait: they come up in neither window; one found during it is told after it', ids(pj.heard) === 'zelda-1 zelda-2 zelda-1 rauru-1' && !over(pj.heard) && k.$('voicebar').hidden, pj.heard);
  // One found during a journey waits in both windows, over its steps too, until another journey is begun.
  for (const [how, step] of [['told to its end', null], ['the next one pressed', 'next'], ['one that cannot be played', 'skip']]) {
    const px = made(), a = px.open(), b = px.open({ compact: true });
    await px.run(500);
    a('voiceJourney')(step === 'skip' ? ['zelda-1', 'zelda-6', 'zelda-2', 'zelda-7'] : ['zelda-1', 'zelda-2', 'zelda-7']);
    await px.run(4000);
    find(px, 'rauru-1');
    await px.run(500);
    const waits = () => [a, b].map((x) => x('vsheet').queue.join()).join('|');
    const first = waits();
    if (step === 'next') { await a.$('voicebar').fire('click', px.on_({ vb: 'next' })); await px.run(4000); } else await px.run(step ? 16000 : 12000);
    const later = [a('vnow').id, waits()].join();
    b('voiceJourney')(['zelda-4', 'zelda-1']);
    await px.run(3000);
    check(`one found during a journey waits in both windows while it goes on (${how}); another journey begun: no more`, first === 'rauru-1|rauru-1' && later === 'zelda-2,rauru-1|rauru-1' && waits() === '|', [first, later, waits()]);
  }

  // A window that vanished while it played (the app ended) leaves its record: over once the memory would be.
  const pd = made(), c = pd.open(), d = pd.open({ compact: true });
  await pd.run(500);
  c('voicePress')('zelda-1');
  await pd.run(2000);
  c.vanish();
  await pd.run(5000);
  check('a window gone without a word: shown as playing while it could', d('voiceTelling()'));
  await pd.run(4500);
  check('... not beyond its end', d('voiceAt()') === 10, d('voiceAt()'));
  await pd.run(3500);
  check('... and no longer', !d('voiceTelling()') && d('vnow').done === true, d('vnow'));

  // A window opened while one is told in the other; and after all is over.
  const pe = made(), e = pe.open();
  await pe.run(500);
  e('voicePress')('zelda-1');
  await pe.run(3000);
  const f = pe.open({ compact: true });
  await pe.run(100);
  check('a window opened while one is told: it shows it', f('voiceTelling()') && near(f('voiceAt()'), 3.1, 0.2) && !f.$('voicebar').hidden, f('vnow'));
  await pe.run(8000);
  check('... to its end', !f('voiceTelling()') && f('vnow').done === true);
  await pe.run(9000);
  const g = pe.open({ compact: true });
  check('one opened later: nothing', g('vnow') === null && g.$('voicebar').hidden);

  // Which window tells a memory just found: the one that chimes. Here the Compact one chimed first, being the last of two that
  // began at once; by the time a memory is found, it is the main one that hears of things later.
  const ph = made(), m = ph.open({ lag: 0 }), n = ph.open({ compact: true, lag: 3 });
  await ph.run(500);
  ph.state = 2;
  await ph.run(3000);
  m.lag = 3; n.lag = 0;
  await ph.run(3000);
  find(ph, 'zelda-1');
  await ph.run(4000);
  check('found: told in the window that chimes', new Set(ph.chimes.map((x) => x.win)).size === 1 && ph.playing().join() === ph.chimes[0].win, [ph.playing(), ph.chimes]);
  // That one closed a moment before another is found: the other one chimes and tells it.
  await ph.run(12000);
  const first = ph.chimes[0].win, left = ph.windows.find((x) => x.win !== first);
  while (ph.chimes.at(-1).t < ph.t - 100) await ph.run(50);            // (its last chime only just heard)
  ph.windows.find((x) => x.win === first).close();
  ph.chimes.length = ph.heard.length = 0;
  ph.state = 0;
  find(ph, 'zelda-4');
  await ph.run(4000);
  check('the window that chimes closed just before a memory is found: the other chimes and tells it', ph.chimes.map((x) => x.which).join() === 'mid' && ph.playing().join() === left.win, [ph.chimes, ph.playing(), left('vnow')]);
}

async function sensor() {
  const pc = made(), w = pc.open();
  await pc.run(500);
  pc.state = 1;
  const t0 = pc.t;
  await pc.run(10200);
  let c = pc.chimes.map((x) => x.t - t0);
  check('one in reach: one low chime every 2.5 s', c.length === 5 && pc.chimes.every((x) => x.which === 'low') && c.every((x, k) => near(x - c[0], 2500 * k, 80)), pc.chimes);      // (the first a moment late: the two windows agree on who chimes)
  pc.chimes.length = 0;
  pc.state = 2;
  await pc.run(7600);
  c = pc.chimes;
  check('near one: two high ones, 0.3 s apart, every 2.5 s', c.length === 6 && c.every((x) => x.which === 'high') && [0, 2, 4].every((k) => near(c[k + 1].t - c[k].t, 300, 20)) && near(c[4].t - c[2].t, 2500, 1), c);
  pc.chimes.length = 0;
  w('voicePrefs').chime = false;
  await pc.run(6000);
  check('"Chime" off: silent, the pulse goes on', pc.chimes.length === 0 && w('voice').pulses.length === 2);
  w('voicePrefs').chime = true;
  w('voicePress')('zelda-1');
  await pc.run(8000);
  check('silent while a memory is told', pc.chimes.length === 0, pc.chimes);
  await pc.run(6000);
  check('... and again after it', pc.chimes.length > 0);
  pc.state = 0;
  await pc.run(300);
  pc.chimes.length = 0;
  await pc.run(6000);
  check('nothing in reach: silent', pc.chimes.length === 0);
  // Out of reach and in again within a beat: heard at once, not at what would have been the next one.
  pc.state = 1;
  await pc.run(200);
  pc.state = 0;
  await pc.run(400);
  pc.chimes.length = 0;
  pc.state = 1;
  await pc.run(200);
  check('one comes in reach: heard at once, however short ago the last one was', pc.chimes.length === 1, pc.chimes);
  // Found with another one near: its own chime, then none until its sheet has gone over into the player; found between the
  // two pulses of a beat, the second one does not come any more.
  pc.state = 2;
  await pc.run(3000);
  while (!pc.chimes.some((x) => x.t > pc.t)) await pc.run(10);         // (the second pulse asked for, and not yet come)
  pc.chimes.splice(0, pc.chimes.length - 2);
  const beat = pc.chimes.map((x) => x.which).join();
  find(pc, 'zelda-4');
  await pc.run(3520);                                                  // (to just before it is told: the next beat was due by then)
  c = pc.chimes.map((x) => x.which).join();
  check('no pulse of another one into the moment one is found', beat === 'high,high' && c === 'high,mid', [beat, pc.chimes]);
  await pc.run(12000);
  check('... and it goes on after that one is told', pc.chimes.at(-1).which === 'high', pc.chimes);

  check('how loud: as the player set it', pc.chimes.every((x) => x.vol === 0.8), pc.chimes[0]);
  // While Link stands still a live reading comes once a second only; and none any more where the server is gone.
  const still = made({ feed: 1000 }), st = still.open();
  await still.run(500);
  still.state = 1;
  await still.run(1000);
  const s0 = still.chimes[0].t;
  await still.run(20000);
  c = still.chimes.map((x) => x.t - s0);
  check('Link stands still: the beat keeps its time', c.length >= 8 && c.every((x, k) => near(x, 2500 * k, 70)), c);
  still.deaf = true;
  still.chimes.length = 0;
  await still.run(30000);
  check('no reading comes any more: the beat ends', still.chimes.length <= 1, still.chimes);
  still.deaf = false;
  await still.run(3000);
  check('... and begins again with them', still.chimes.at(-1).t > still.t - 3000 && st('voice').pulses.length === 1);

  // A window of a browser never clicked: its chimes are not kept to come all at the click.
  const shy = made(), sh = shy.open({ shy: true });
  await shy.run(500);
  shy.state = 2;
  await shy.run(11000);
  check('no sound may start yet: no chime', !shy.chimes.length, shy.chimes);
  sh.click();
  await shy.run(200);
  const burst = shy.chimes.length;
  await shy.run(10000);
  check('... and at the click no heap of them, but each at its time from then on', burst <= 1 && shy.chimes.length >= 7 && shy.chimes.every((x, k) => !k || x.t - shy.chimes[k - 1].t > 250), [burst, shy.chimes]);

  // The chimes' files are slow to come the first time.
  for (const [ms, low, mid] of [[1500, 0, 1], [3000, 0, 1], [6000, 0, 0]]) {
    const late = made();
    late.open();
    late.slow = ms;
    await late.run(500);
    late.state = 1;
    await late.run(ms + 300);
    const n = late.chimes.length;
    late.state = 0;
    find(late, 'rauru-1');
    await late.run(ms + 300);
    check(`a chime's file comes ${ms / 1000} s late: a pulse's is let go${mid ? ', that of a find is heard while its sheet is up' : ', and so is that of a find'}`, n === low && late.chimes.filter((x) => x.which === 'mid').length === mid, late.chimes);
  }

  const bare = made();
  bare.game = false;
  bare.open();
  await bare.run(500);
  bare.state = 1;
  await bare.run(3000);
  bare.state = 2;
  await bare.run(5000);
  check('a game without its chimes: tones of the same pitch', bare.chimes[0].which === '1020,1020' && bare.chimes.at(-1).which === '960,1300', bare.chimes);

  for (const lag of [0, 3, 30]) {
    const two = made();
    two.open(); two.open({ compact: true, lag });
    await two.run(500);
    two.state = 1;
    await two.run(20000);
    const wins = new Set(two.chimes.map((x) => x.win));
    check(`two windows (one ${lag} ms later): one of them chimes, always the same`, wins.size === 1 && two.chimes.length === 8, two.chimes);
    two.windows.find((x) => wins.has(x.win)).close();
    two.chimes.length = 0;
    await two.run(10000);
    check('... that one closed: the other does, from the next beat on', two.chimes.length === 4 && !two.chimes.some((x) => wins.has(x.win)), two.chimes);
    two.open({ compact: wins.has('compact') });
    await two.run(3000);
    two.windows[0].vanish();
    two.chimes.length = 0;
    const gone = two.t;
    await two.run(10000);
    check('... or gone without a word: within two beats', two.chimes.length >= 2 && two.chimes[0].t - gone < 5200 && two.chimes.every((x) => wins.has(x.win)), [gone, two.chimes]);
  }
}

async function journey() {
  const shown = [], pc = made(), w = pc.open({ focusMarker: (i) => { shown.push(i); w('state').cx = -7; }, openCard() {}, savePrefs() {}, renderFilters() {} });
  await pc.run(500);
  w('voiceJourney')(['zelda-1', 'zelda-6', 'zelda-2', 'zelda-4']);
  await pc.run(1000);
  check('a journey: first the way there, without a sound, Link not followed', !pc.playing().length && w('voiceGuiding()') && w.held === true && w('state').cx !== 0, w('state').cx);
  await pc.run(1500);
  check('... then its memory, the map at the place', w.audio.sounding && w.audio.sounding.id === 'zelda-1' && w('state').cx === 100, [w.audio.sounding, w('state').cx]);
  await pc.run(40000);
  check('... and the next ones in order, one that cannot be played left out', ids(pc.heard) === 'zelda-1 zelda-2 zelda-4' && pc.heard.every((h) => near(h.till, SOUNDS[h.id].length, 0.02)) && w('state').cx === 400, [pc.heard, w('state').cx]);
  check('... each after its way of 2.2 s', near(pc.heard[2].from - pc.heard[1].to, 2200, 150), pc.heard[2].from - pc.heard[1].to);
  check('... and it is over', !w('voiceGuiding()') && w('vnow').done && !w('vnow').trip);

  pc.heard.length = 0;
  w('voiceJourney')(['zelda-1', 'zelda-2']);
  await pc.run(5000);
  check('(the journey is on, and the map at its place)', w('voiceGuiding()') && w('vnow').trip.k === 0 && w('state').cx === 100);
  w('state').cx += 3;
  await pc.run(200);
  check('the map moved by the player: the journey ends', !w('voiceGuiding()') && !w('vnow').trip);
  await pc.run(20000);
  check('... the memory being told goes on to its end, no other follows', ids(pc.heard) === 'zelda-1' && near(pc.heard[0].till, 10, 0.02), pc.heard);
  // Any other way it can be taken elsewhere, on the way and while a memory is told.
  const ways = { 'dragged north': (s) => { s.cz -= 2; }, zoomed: (s) => { s.scale *= 1.1; }, 'another layer': (s) => { s.layer = 'sky'; }, 'a temple\'s map opened': (s) => { s.dungeon = { key: 'x' }; } };
  for (const [how, move] of Object.entries(ways)) {
    for (const ms of [1000, 4000]) {
      w('voiceJourney')(['zelda-1', 'zelda-2']);
      await pc.run(ms);
      const on = w('voiceGuiding()'), s = w('state');
      move(s);
      const at = [s.cx, s.cz, s.scale, s.layer].join();
      await pc.run(300);
      check(`... ${how}, ${ms / 1000} s after its start: so too, and the map is left alone`, on && !w('voiceGuiding()') && [s.cx, s.cz, s.scale, s.layer].join() === at, [on, at, s]);
      w('voiceClose')();
      Object.assign(s, { layer: 'surface', dungeon: null });
    }
  }
  w('state').cx = -4000;
  w('voiceJourney')(['zelda-1', 'zelda-2']);
  await pc.run(1000);
  w('voiceShow')();                                   // (as any news from the server or the other window does)
  await pc.run(1300);
  check('news on the way does not hold it up', w('state').cx === 100 && w.audio.sounding && w.audio.sounding.id === 'zelda-1', w('state').cx);
  w('voiceClose')();
  await pc.run(1000);
  w('voiceJourney')(['zelda-1', 'zelda-2']);
  await pc.run(1000);
  w('voiceClose')();
  await pc.run(5000);
  check('closed on its way: nothing starts any more', !pc.playing().length && !w('voiceGuiding()'));
  w('state').cx = -4000;
  w('voiceJourney')(['zelda-1', 'zelda-2']);
  await pc.run(1000);
  w('voicePress')('zelda-1');
  await pc.run(100);
  const stopped = w('state').cx;
  await pc.run(1000);
  const stays = w('state').cx === stopped;
  w('state').cx = 3000;
  await pc.run(1000);
  check('paused on its way: the map stops there, and is the player\'s to move', stays && stopped > -4000 && stopped < 100 && w('state').cx === 3000 && !!w('vnow').trip, [stopped, stays, w('state').cx, w('vnow')]);
  w('voicePress')('zelda-1');
  await pc.run(2600);
  check('... played on: from there to its place, and the journey goes on', w('state').cx === 100 && w('voiceGuiding()') && w.audio.sounding && w.audio.sounding.id === 'zelda-1', [w('state').cx, w('vnow')]);
  w('voiceClose')();

  // Its buttons in the bar, there and in the other window.
  const bar = w.$('voicebar'), press = (x, vb) => x.$('voicebar').fire('click', pc.on_({ vb })), trip = () => [w.audio.sounding && w.audio.sounding.id, w('vnow').trip && w('vnow').trip.k, w('state').cx].join();
  w('voiceJourney')(['zelda-1', 'zelda-2', 'zelda-4']);
  await pc.run(3000);
  check('a journey\'s bar: where it is, and its buttons', bar.innerHTML.includes('1 of 3') && /data-vb="prev" disabled/.test(bar.innerHTML) && !/data-vb="next" disabled/.test(bar.innerHTML), bar.innerHTML);
  await press(w, 'next');
  await pc.run(3000);
  check('the next one', trip() === 'zelda-2,1,200' && bar.innerHTML.includes('2 of 3'), trip());
  await press(w, 'next');
  await pc.run(3000);
  check('... the last one', trip() === 'zelda-4,2,400' && /data-vb="next" disabled/.test(bar.innerHTML), trip());
  await press(w, 'prev');
  await pc.run(3000);
  check('... and back', trip() === 'zelda-2,1,200', trip());
  w('voicePress')('zelda-2');
  await pc.run(500);
  w('voicePress')('zelda-2');
  await pc.run(500);
  check('paused and played again: the journey goes on', trip() === 'zelda-2,1,200' && w('voiceGuiding()'), trip());
  w('voicePress')('zelda-2');
  await pc.run(500);
  w('state').cx = 5;
  await press(w, 'next');
  await pc.run(3000);
  check('paused, the map looked around on, and then the next one: it goes on', trip() === 'zelda-4,2,400' && w('voiceGuiding()'), trip());
  // While it is paused the map is the player's, and Link's again (input.js asks voiceGuiding): played on, it goes back there.
  w('voicePress')('zelda-4');
  await pc.run(500);
  check('paused: it does not hold the map', !w('voiceGuiding()') && w('vguide').on, w('vguide'));
  Object.assign(w('state'), { cx: 2000, layer: 'depths' });
  await pc.run(3000);
  const holds = w.holds;
  w('voicePress')('zelda-4');
  await pc.run(400);
  check('... played on: told from where it was, the map on its way back', w.audio.sounding && w.audio.sounding.at > 0.3 && w('voiceGuiding()') && w('state').layer === 'surface' && w.holds === holds + 1, [w.audio.sounding, w('state').layer, w.holds - holds]);
  await pc.run(2500);
  check('... to the place, and the journey goes on', trip() === 'zelda-4,2,400' && !!w('vnow').trip, trip());
  const other = pc.open({ compact: true });
  await pc.run(100);
  await press(other, 'prev');
  await pc.run(3000);
  check('pressed in the other window: told there, the map goes along here', pc.playing().join() === 'compact' && other.audio.sounding.id === 'zelda-2' && w('state').cx === 200, [pc.playing(), w('state').cx]);
  other('voicePress')('zelda-2');
  await pc.run(300);
  w('state').cx = 3000;
  await pc.run(500);
  other('voicePress')('zelda-2');
  await pc.run(2600);
  check('... paused and played on there: the map here goes back too', pc.playing().join() === 'compact' && w('state').cx === 200 && w('voiceGuiding()'), [pc.playing(), w('state').cx, w('vnow')]);
  await press(w, 'end');
  await pc.run(100);
  check('ended here: the memory goes on there, the journey does not', pc.playing().join() === 'compact' && other.audio.sounding.id === 'zelda-2' && !w('voiceGuiding()') && !w('vnow').trip);
  w('voiceJourney')(['zelda-1', 'zelda-2', 'zelda-4']);
  await pc.run(3000);
  await press(other, 'next');
  await pc.run(3000);
  w('state').cx += 9;
  await pc.run(300);
  check('told there, and the map moved here: the same', pc.playing().join() === 'compact' && other.audio.sounding.id === 'zelda-2' && !w('voiceGuiding()') && !other('vnow').trip, [pc.playing(), other('vnow')]);
  other.close();
  w('voiceClose')();

  // One found while a journey is on waits for its end; and those still waiting as one starts are let go.
  pc.heard.length = 0;
  w('voiceJourney')(['zelda-1', 'zelda-2']);
  await pc.run(4000);
  find(pc, 'zelda-7');
  await pc.run(60000);
  check('found during a journey: told after it', ids(pc.heard) === 'zelda-1 zelda-2 zelda-7', pc.heard);
  pc.memories.forEach((m) => { m.found = 0; });
  pc.ver++;
  await pc.run(200);
  pc.heard.length = 0;
  find(pc, 'zelda-1', 'zelda-4', 'zelda-7');
  await pc.run(4000);
  w('voiceJourney')(['zelda-2']);
  await pc.run(60000);
  check('a journey started while found ones wait: they do not come into it, nor after it', ids(pc.heard) === 'zelda-1 zelda-2', pc.heard);
  find(pc, 'zelda-2');
  await pc.run(3000);
  check('each way to a place keeps Link from being followed', w.holds >= 8, w.holds);
  w('state').markers = [{ vid: 'zelda-1' }, { vid: 'zelda-2' }];
  await press(w, 'map');
  check('"Show on the map": its icon', shown.join() === '1', shown);
  await press(w, 'page');
  check('"Voice memories": the book, at its narrator', w('book').view === 'voice' && w('voice').who === 'Zelda' && !w.$('book').hidden);

  // The way between two places: from the one to the other, out so far that both are in view half way, and in again.
  const path = w('voicePath'), a = { x: 0, z: 0, w: 1000 }, b = { x: 3000, z: 4000, w: 2000 };
  const at = (k) => path(a, b, k), eq = (p, q) => near(p.x, q.x, 0.01) && near(p.z, q.z, 0.01) && near(p.w, q.w, 0.01);
  check('the way starts at the one and ends at the other', eq(at(0), a) && eq(at(1), b), [at(0), at(1)]);
  const ps = Array.from({ length: 101 }, (_, k) => at(k / 100)), widest = Math.max(...ps.map((p) => p.w));
  check('... always on, in a straight line', ps.every((p, k) => !k || p.x >= ps[k - 1].x) && ps.every((p) => near(p.z * 3, p.x * 4, 0.05)));
  check('... out to a view about as wide as they are apart, and in', widest > 3000 && widest < 10000, widest);
  const seen = ps.slice(1).map((p, k) => Math.hypot(Math.hypot(p.x - ps[k].x, p.z - ps[k].z) / p.w * 1.3 ** 2, Math.log(p.w / ps[k].w)));
  check('... at one speed as it is seen', Math.max(...seen) / Math.min(...seen) < 1.3, [Math.max(...seen), Math.min(...seen)]);
  check('... on the spot: only nearer or farther', eq(path(a, { x: 0.1, z: 0, w: 250 }, 0.5), { x: 0.1, z: 0, w: 500 }), path(a, { x: 0.1, z: 0, w: 250 }, 0.5));
}

function words() {
  const pc = made({ feed: 0 }), w = pc.open(), cut = w('voiceCut'), split = w('voiceSplit'), times = w('voiceTimes'), at = w('voiceLineAt');
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  check('a short sentence stays whole', same(cut('Hello there.'), ['Hello there.']));
  const long = 'When I first came to this place the rain had only just stopped, and the grass on the hill was still as wet as the river below it.';
  let got = cut(long);
  check('a long one is cut where it breathes, near its middle', same(got, ['When I first came to this place the rain had only just stopped,', 'and the grass on the hill was still as wet as the river below it.']), got);
  got = cut('It was only after we had left the village behind, that anyone dared to say a word about what we had all seen up there that night.');
  check('... at a breath some way off its middle rather than between two words nearer to it', same(got, ['It was only after we had left the village behind,', 'that anyone dared to say a word about what we had all seen up there that night.']), got);
  got = cut('Long before any of that, the people of the village had set out for the old temple with all their lamps lit and not one word said.');
  check('... but not at one near its beginning', got.length === 2 && got.every((s) => s.length > 50), got);
  got = cut(`${'word '.repeat(60)}end.`);
  check('... and one that never does, between words, no piece too long', got.every((s) => s.length <= 84 && !/^\s|\s$/.test(s)) && got.join(' ') === `${'word '.repeat(60)}end.`, got.map((s) => s.length));
  got = cut('私は初めてこの場所に来たとき、雨がちょうど止んだところでした。丘の草はまだ下の川のように濡れていて、とても静かでしたから、しばらくそこに座っていました。');
  check('... and one of a script without spaces', got.length > 1 && got.every((s) => [...s].length <= 42) && got.join('').startsWith('私は初めて'), got);
  got = split('One day I came here. It was raining. Yes. No. The river was high.\nThen I went on.');
  check('a text: very short sentences with their neighbour, a new row a new line', same(got, ['One day I came here. It was raining. Yes. No.', 'The river was high.', 'Then I went on.']), got);
  got = split(`The first of these sentences is of a fair length already. ${'So'.repeat(6)}. The next one after it is about as long as the first.`);
  check('... but not into a line longer than three quarters of the longest', same(got, ['The first of these sentences is of a fair length already.', 'SoSoSoSoSoSo.', 'The next one after it is about as long as the first.']), got);
  check('nothing is lost of it', split(long + ' ' + long).join(' ') === `${long} ${long}`);
  check('an empty text: no lines', same(split(''), []) && same(times([], [[0, 5]], 5), []));

  // Three sentences, and someone who speaks with a pause after each: each line is said between its pauses.
  const three = ['a'.repeat(40), 'b'.repeat(20), 'c'.repeat(60)], talk = [[0.5, 4.5], [5.2, 7.3], [8.1, 14.0]];
  got = times(three, talk, 15);
  check('each border falls on its pause', same(got.map(([a, b]) => [a, b]), talk) && got.map((l) => l[2]).join('') === three.join(''), got);
  // A breath inside the first sentence does not count as its end; the reader is a little slow in the second.
  const breath = [[0.5, 2.4], [2.75, 4.7], [5.4, 8.0], [8.8, 14.5]];
  got = times(three, breath, 15);
  check('a pause within a sentence is left where it is', same(got.map(([a, b]) => [a, b]), [[0.5, 4.7], [5.4, 8.0], [8.8, 14.5]]), got);
  const two = ['a'.repeat(40), 'b'.repeat(40)];
  got = times(two, [[0, 4], [4.6, 10.6]], 11);
  check('a pause a second off where the letters say: taken, the reader is not that even', same(got.map(([a, b]) => [a, b]), [[0, 4], [4.6, 10.6]]), got);
  got = times(two, [[0, 1], [1.5, 10.5]], 11);
  check('... one four seconds off: not, the line would change far too soon', same(got.map(([a, b]) => [a, b]), [[0, 5.5], [5.5, 10.5]]), got);
  got = times(two, [[0, 4.9], [5, 10.1]], 11);
  check('... and one too short to be a pause: not either', same(got.map(([a, b]) => [a, b]), [[0, 5.1], [5.1, 10.1]]), got);
  got = times(three, [[0, 12]], 12);
  check('someone who never pauses: shared out by the letters', near(got[0][1], 12 * 44 / 132, 0.01) && near(got[1][1], 12 * 68 / 132, 0.01) && got[0][1] === got[1][0] && got[2][1] === 12, got);
  got = times(three, [], 12);
  check('a sound not looked into: over its whole length', got[0][0] === 0 && got[2][1] === 12);
  const many = Array.from({ length: 30 }, (_, k) => 'x'.repeat(10 + k % 7 * 9)), runs = [];
  let t = 0;
  for (const s of many) { runs.push([t, t + (s.length + 4) / 14]); t = runs.at(-1)[1] + 0.5; }
  got = times(many, runs, t);
  check('thirty of them: every one on its own stretch', got.every(([a, b], k) => near(a, runs[k][0], 0.001) && near(b, runs[k][1], 0.001)));
  check('... in order, none before the last has ended', got.every(([a, b], k) => b >= a && (!k || a >= got[k - 1][1])));

  const lines = [[1, 3, 'one'], [3.5, 5, 'two'], [9, 11, 'three']];
  const show = (s) => at(lines, s);
  check('before the first: none', show(0.5) === -1);
  check('while one is said, and over a short pause: that one', show(1) === 0 && show(2.9) === 0 && show(3.4) === 0 && show(3.5) === 1);
  check('in a long pause it goes after a moment', show(6) === 1 && show(7) === -1 && show(9) === 2);
  check('after the last too', show(12) === 2 && show(13) === -1);
  const l = w('voiceLines');
  got = l({ words: { timed: true, lines: [[1, 2, 'a'], [3, null, 'b'], [6, null, 'c']] }, long: 9 });
  check('a line without an end is said until the next, the last to the end of the sound', same(got, [[1, 2, 'a'], [3, 6, 'b'], [6, 9, 'c']]), got);
  check('no text: no lines', same(l({ words: null }), []));

  // What stands over a memory's whole text on the book's page: whether something in it is not right, and where its times come from.
  const over = (exact, timed) => {
    const part = () => ({ dataset: {}, textContent: '', innerHTML: '', title: '', style: { setProperty() {} }, classList: { toggle() {} }, querySelector: () => null, querySelectorAll: () => [] }), parts = {};
    const el = { ...part(), dataset: { vpid: 'zelda-1' }, querySelector: (q) => (q === '.vpline' ? null : (parts[q] = parts[q] || part())) };
    const v = desk({ memories: [M('Zelda', 1)], feed: 0 }).open({ document: { querySelector: () => null, querySelectorAll: (q) => (q === '.vp' ? [el] : []), addEventListener() {}, createElement: () => part(), visibilityState: 'visible' } });
    v('voiceSounds').set('zelda-1', { key: 'k', shown: 'k', shape: '', long: 5, exact, words: { timed }, lines: [[0, 1, 'a']] });
    v('voiceFill')();
    return parts['.vptext'].title;
  };
  const wrong = 'Something in these words is not as the memory has it', guess = 'When each line is said is worked out from the pauses in the sound';
  check('its whole text: said where something in it is not right, and where its times are worked out', same([[true, true], [null, true], [false, true], [true, false], [false, false]].map((x) => over(...x)), ['', '', wrong, guess, `${wrong}. ${guess}`]),
    [[true, true], [null, true], [false, true], [true, false], [false, false]].map((x) => over(...x)));
}

// A memory put right by hand (voicefix.js) has the same file as before: what the page shows of it is drawn anew all the same.
async function mended() {
  const part = () => ({ dataset: {}, textContent: '', innerHTML: '', title: '', scrollTop: 0, style: { setProperty() {} }, classList: { toggle() {} }, querySelector: () => null, querySelectorAll: () => [] }), parts = {};
  const el = { ...part(), dataset: { vpid: 'zelda-1' }, querySelector: (q) => (q === '.vpline' ? null : (parts[q] = parts[q] || part())) };
  const about = { long: 10, words: said([0, 5, 'A lime']), exact: false };
  const pc = desk({ memories: [M('Zelda', 1)], sounds: { 'zelda-1': { length: 10, about } } });
  const w = pc.open({ document: { querySelector: () => null, querySelectorAll: (q) => (q === '.vp' ? [el] : []), addEventListener() {}, createElement: () => part(), visibilityState: 'visible' } });
  const shown = async () => { await pc.run(500); w('voiceFill')(); await pc.run(100); w('voiceFill')(); return [parts['.vptext'].innerHTML.replace(/<[^>]*>/g, ''), parts['.vptext'].title]; };
  const before = await shown();
  pc.news(() => Object.assign(about, { words: said([0, 5, 'A line']), exact: true }));
  const now = await shown();
  check('put right by hand: its words on the page are the new ones, though its file is the same', JSON.stringify([before, now]) === JSON.stringify([['A lime', 'Something in these words is not as the memory has it'], ['A line', '']]), [before, now]);
}

(async () => {
  words();
  for (const part of [mended, oneWindow, overTheMap, inFront, inside, loudness, several, buttons, slow, minimised, twoWindows, sensor, journey]) await part();
  done();
})();
