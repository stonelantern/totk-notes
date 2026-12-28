// Putting a voice memory right by hand: what is wrong with its sound and its words, where that is, and the means to mend it. Its start
// and its end can be moved (its file holds a few seconds more on both sides, where the recording had them: VOICE_SPARE), its words
// written and checked, and the moment each line is said set by ear. Opened from the book's list and the player there for a memory that is in the
// app, and from the import's list for one that is still to be cut out of a recording, or that the app did not find in it (voiceimport.js).
// What is wrong the server says (app/voicecheck.py, voicecheck.compare and doubts).
'use strict';

// ---- which memories have something to put right, and how it is said

const VOICE_WRONG = {                  // [in the list, in a sentence: its seconds, where]
  start: ['its start is missing', (s) => (s === 1 ? 'Its first second is missing' : `Its first ${voiceSecs(s)} are missing`)],
  end: ['its end is missing', (s) => (s === 1 ? 'Its last second is missing' : `Its last ${voiceSecs(s)} are missing`)],
  skip: ['a piece of it is missing', (s, at) => `At ${at} a piece of ${voiceSecs(s)} is missing`],
  gap: ['it stops in between', (s, at) => `At ${at} it stops for ${voiceSecs(s)}`],
  gone: ['it goes silent in between', (s, at) => `At ${at} it is silent for ${voiceSecs(s)} while someone speaks`],
  more: ['something else is heard in it', (s, at) => `At ${at} something else is heard for ${voiceSecs(s)}`],
  other: ['it is not this memory', () => 'This is not the memory, or hardly anything of it'],
};
const voiceSecs = (s) => { const n = +s.toFixed(1); return `${n} second${n === 1 ? '' : 's'}`; };
const voiceSentence = (s) => s && s[0].toUpperCase() + s.slice(1);
const voiceWrongOne = ([kind, at, long]) => VOICE_WRONG[kind][1](+long.toFixed(1), voiceClockText(at));
const voiceWrongSay = (wrong) => wrong.map(voiceWrongOne).map((s, k) => (k ? s[0].toLowerCase() + s.slice(1) : s)).join('; ');
// From where in the memory it is heard best: a little before the first place where something is wrong.
const voiceWrongAt = (wrong) => { const [kind, at] = wrong[0]; return kind === 'start' || kind === 'other' ? 0 : Math.max(0, at - (kind === 'end' ? 4 : 2)); };

// What there is to put right with a memory the player has a sound of: what is wrong with that, words that are known not to be its own
// to the letter, and none at all where most of the others have them.
function voiceWants(v) {
  if (!v.sound || v.fine) return [];
  return [...new Set(v.wrong || [])].map((kind) => VOICE_WRONG[kind][0]).concat(v.unlike ? 'something in its words is not right' : !v.words && voice.worded ? 'it has no words' : []);
}
const voiceToMend = () => voiceInOrder().filter((v) => voiceWants(v).length);
const voiceMendWord = (n) => `${n} to put right`;

// What helps to find what is wrong with words that are not right. All 240 begin with a capital letter and end with a sign, so that one which does
// not has lost something there; and the words that were perhaps misread, each a button that marks it in the text above it.
function voiceHintsHtml(text, doubts) {
  const s = text.trim(), out = [];
  if (/^\p{Ll}/u.test(s)) out.push('It begins in the middle of a sentence: something may be missing before that.');
  if (s && !/[.!?…"”]$/.test(s)) out.push('It stops in the middle of a sentence: something may be missing after that.');
  if (doubts.length) out.push(`Perhaps misread, as the game itself never writes ${doubts.length > 1 ? 'them' : 'it'} so: ${doubts.map((w) => `<button data-vdoubt="${escapeHtml(w)}">${escapeHtml(w)}</button>`).join(' ')}`);
  return out.map((x) => `<p class="vfdoubts">${x}</p>`).join('');
}
document.addEventListener('click', (e) => {
  const b = e.target.closest('[data-vdoubt]'), box = b && b.closest('.viwords, .vfwords'), text = box && box.querySelector('textarea');
  if (!text) return;
  const at = text.value.indexOf(b.dataset.vdoubt);
  text.focus();
  if (at >= 0) text.setSelectionRange(at, at + b.dataset.vdoubt.length);
});

// Why the server gave no answer, as a sentence (where it was not reached at all the browser's own words say nothing).
const voiceWhy = (e) => (e instanceof TypeError || !e ? 'the app could not reach its server.' : `${String(e.message || e).replace(/\.$/, '')}.`);
const voiceFailed = (e) => ({ ok: false, error: voiceWhy(e) });

// ---- the memory that is open

// All times are seconds of the sound it is taken from (r, as a file of an import: voiceimport.js), from its beginning; own: the import's part or
// file it is of there (null for one in the app). look: what the server says of the stretch from..to: {wrong, place, other}, null while it is
// asked, with failed: why it could not say. said: what it says of the words, {exact, doubts} for each text that was checked. aside: the lines
// with their times as they were before a change of the words that took these from them.
const vfix = { id: null, turn: 0, heard: 0 };
const voiceFixing = () => !!vfix.id;
const voiceFixUp = () => voiceFixing() && book.view === 'voice' && !$('book').hidden;
const voiceFixDrawAll = () => { if (voiceFixUp()) renderBook(); };
// Its page, up in the book (again: it stays as it was where the book was closed over it).
function voiceFixPage() {
  if (book.view !== 'voice' || $('book').hidden) openBook('voice'); else renderBook();
  $('bookbody').scrollTop = 0;
}

function voiceFixStart(id, more) {
  voiceFixHush();
  Object.assign(vfix, { id, turn: vfix.turn + 1, r: null, own: null, cut: false, from: 0, to: 0, was: null, view: [0, 1], look: null, asking: '', ready: false, wrong: '', note: '', leave: false, then: null, sure: false, busy: false,
                        text: '', typed: null, said: new Map(), unsaid: '', timed: false, lines: [], aside: null, moved: false, tap: null, loaded: '', scroll: $('bookbody').scrollTop }, more);
  voiceFixPage();
}
// Something else is to take the page's place, another memory or an import: whether it can at once. What was changed and is not saved is asked
// about first, and `then` is done once the player lets it go.
function voiceFixFree(then) {
  if (!voiceFixing()) return true;
  if (voiceFixLoses()) { Object.assign(vfix, { leave: true, then }); voiceFixPage(); return false; }
  voiceFixEnd();
  return true;
}
// One that is in the app.
async function voiceFixOpen(id) {
  if (vfix.id === id && !vfix.cut) { voiceFixPage(); return; }
  if (!voiceFixFree(() => voiceFixOpen(id))) return;
  voiceFixStart(id, {});
  const turn = vfix.turn;
  try {
    const about = await voiceAbout(id);
    if (!about) throw new Error('its sound file is not there');
    const r = { i: `kept ${id}`, url: voiceSoundUrl(id, about), name: about.name, film: false, held: null };
    r.read = await voiceRead(r);
    if (turn !== vfix.turn) return;
    const to = Math.min(r.read.long, about.to == null ? r.read.long : about.to), words = about.words;
    Object.assign(vfix, { r, from: about.from, to, was: [about.from, to], timed: !!(words && words.timed),
                          text: !words ? '' : words.timed ? words.lines.map((x) => x[2]).join('\n') : words.text,
                          lines: words && words.timed ? about.lines.map(([a, b, s]) => [a + about.from, b + about.from, s]) : [] });
    vfix.said.set(vfix.text.trim(), { exact: about.exact, doubts: [] });
    voiceFixReady(turn);
    if (about.exact === false) voiceFixCheck(true);
  } catch (e) { voiceFixFailed(turn, e); }
}
// One of a recording that is being brought in: a part or a file of it that was found (own), or none yet: where it would stand among
// those that were, by their order in the official app.
async function voiceFixCut(id, r = null, own = null) {
  let near = own && (own === r ? r.part || { from: 0, to: r.read.long } : own);
  if (!own) {
    const order = voiceInOrder().map((v) => v.id), me = order.indexOf(id), cuts = [...vimp.cuts.values()].filter((c) => !r || c.r === r);
    for (const c of cuts) {
      const at = (c.parts || []).filter((p) => p.take).map((p) => ({ p, d: order.indexOf(p.id) - me })), before = at.filter((x) => x.d < 0).sort((x, y) => y.d - x.d)[0], after = at.filter((x) => x.d > 0).sort((x, y) => x.d - y.d)[0];
      if (!r) r = c.r;
      if (!near && before && after && before.p.to < after.p.from) { near = { from: before.p.to, to: after.p.from }; r = c.r; }
    }
    near = near || { from: 0, to: Math.min(r.read.long, 30) };
  }
  const from = near.from, to = Math.min(near.to, r.read.long);
  voiceFixStart(id, { r, own, cut: true, from, to, was: own ? [from, to] : null });
  voiceFixReady(vfix.turn);
}
function voiceFixReady(turn) {
  vfix.ready = true;
  voiceFixSee();
  if (!vfix.timed) voiceFixLines();
  voiceFixDrawAll();
  voiceFixAsk(turn);
}
function voiceFixFailed(turn, e) {
  if (turn !== vfix.turn) return;
  vfix.wrong = `It cannot be opened: ${voiceWhy(e)}`;
  voiceFixDrawAll();
}
function voiceFixEnd() {
  voiceFixHush();
  clearTimeout(vfixLater);
  Object.assign(vfix, { id: null, turn: vfix.turn + 1, r: null, own: null, look: null, tap: null, lines: [], then: null });
  if (!vimp.open) voiceImportShut();
}
function voiceFixShut() {
  const back = vfix.cut ? vfix.scroll : 0;
  voiceFixEnd();
  if (book.view === 'voice' && !$('book').hidden) { renderBook(); if (back) $('bookbody').scrollTop = back; }
}

// The part of the sound that is seen: all of a short one, of a longer one the memory with some seconds round it.
const VOICE_SEEN = 60, VOICE_ROUND_IT = 8;
function voiceFixSee() {
  const { long } = vfix.r.read;
  vfix.view = long <= VOICE_SEEN ? [0, long] : [Math.max(0, vfix.from - VOICE_ROUND_IT), Math.min(long, vfix.to + VOICE_ROUND_IT)];
}
// The view moved by so many of its own widths, or made so many times as wide round a moment.
function voiceFixView(by, times = 1, round = (vfix.view[0] + vfix.view[1]) / 2) {
  const { long } = vfix.r.read, [a, b] = vfix.view, wide = Math.max(2, Math.min(long, (b - a) * times)), from = round - (round - a) * wide / (b - a) + by * wide;
  vfix.view = [Math.max(0, Math.min(long - wide, from)), 0];
  vfix.view[1] = vfix.view[0] + wide;
  voiceFixDraw();
}

// What is wrong with the stretch as it is now, from the server (look.from: where it began then). Only what lies near it is sent, up to the
// next one's part: a memory is half a minute, a recording can be hours.
const VOICE_NEAR = 30;
async function voiceFixAsk(turn = vfix.turn) {
  const { r, id } = vfix, c = vfix.cut && vimp.cuts.get(r.i), others = voiceCutParts(c).filter((p) => p.id !== id && voiceCutTakes(c, p)), asked = vfix.asking = `${vfix.from} ${vfix.to}`;
  const a = Math.max(0, vfix.from - VOICE_NEAR, ...others.map((p) => p.to).filter((s) => s <= vfix.from)), b = Math.min(r.read.long, vfix.to + VOICE_NEAR, ...others.map((p) => p.from).filter((s) => s >= vfix.to));
  vfix.look = null;
  voiceFixSay();
  const levels = voiceLevelText(r.read.levels.slice(Math.round(a / VOICE_STEP), Math.round(b / VOICE_STEP)));
  const got = await voiceAsk(() => postJSON('/api/voice/fix/look', { id, levels, from: vfix.from - a, to: vfix.to - a })).catch(voiceFailed);
  if (turn !== vfix.turn || asked !== vfix.asking) return;
  vfix.look = { from: vfix.from, ...(got.ok ? { ...got, place: got.place && got.place.map((s) => s + a) } : { wrong: null, place: null, other: null, failed: voiceWhy(got.error) }) };
  voiceFixSay();
  voiceFixDraw();
}

// ---- its start and its end

const VOICE_SHORTEST = 1;              // seconds between the two
let vfixLater = 0;
function voiceFixMove(end, at, still = false) {
  const { long } = vfix.r.read;
  if (end === 'from') vfix.from = Math.max(0, Math.min(at, vfix.to - VOICE_SHORTEST)); else vfix.to = Math.min(long, Math.max(at, vfix.from + VOICE_SHORTEST));
  voiceFixDraw();
  voiceFixTimes();
  clearTimeout(vfixLater);
  // (asked once it stands still: it takes the server a moment)
  if (!still) vfixLater = setTimeout(() => { if (!voiceFixing()) return; if (!vfix.timed) voiceFixLines(); voiceFixLinesDraw(); voiceFixAsk(); }, 400);
}
// Where the memory begins and ends in this sound, {from, to, more}, with the short silence round its words that all have: where some of it is
// not in the stretch (more), or the stretch has a good deal that is not of it, or something else is heard in it before or after (voiceAlone).
function voiceFixPlace() {
  const at = vfix.look && vfix.look.place;
  if (!at) return null;
  const { levels, long } = vfix.r.read, step = (secs) => Math.round(secs / VOICE_STEP), most = (a, b) => levels.slice(step(a), step(b)).reduce((x, y) => Math.max(x, y), 0);
  const { from, to } = voiceAlone(levels, at[0], at[1], Math.max(0, at[0] - VOICE_SIDE[0]), Math.min(long, at[1] + VOICE_SIDE[1]));
  const before = vfix.from - from, after = to - vfix.to, more = before > 0.3 || after > 0.6, loud = voiceQuiet(levels, ...at.map(step));
  const other = (before < -0.1 && most(vfix.from, from) > loud) || (after < -0.1 && most(to, vfix.to) > loud);
  return more || other || before < -1.5 || after < -3 ? { from, to, more } : null;
}

// ---- hearing it

async function voiceFixPlay(a, b, key = '') {
  const turn = ++vfix.heard, { r } = vfix;
  voiceFixHush(true);
  if (voiceTelling()) voicePause();
  let from = 0;
  try {
    if (r.read.media) {
      const m = await voiceImportMedia(r), got = await m.cut(a, b);
      if (turn !== vfix.heard) return;
      if (vimpBlob) URL.revokeObjectURL(vimpBlob);
      vimpAudio.src = vimpBlob = URL.createObjectURL(new Blob([got.bytes], { type: VOICE_MIME[m.ending] }));
      from = got.from;
    } else {
      if (vimpAudio.src !== vfix.loaded || !vfix.loaded) { vimpAudio.src = voiceImportUrl(r); vfix.loaded = vimpAudio.src; }
      vimpAudio.currentTime = a;
    }
    vimpAudio.volume = voicePrefs.vol;
    await vimpAudio.play();
    if (turn !== vfix.heard) return;
    vfix.play = { from, to: b, key };
    vfix.clock = setInterval(voiceFixTick, 40);
  } catch (e) { if (turn === vfix.heard) vfix.play = null; }
  voiceFixTick();
}
// Silent, whatever was heard: what the import's list was playing too, and what is only about to begin. keep: something else is heard at once.
function voiceFixHush(keep = false) {
  clearInterval(vfix.clock);
  if (!keep) vfix.heard++;
  vimpAudio.pause();
  vimpPlaying = '';
  vfix.play = null;
}
const voiceFixAt = () => (vfix.play ? vfix.play.from + vimpAudio.currentTime : null);
function voiceFixTick() {
  if (vfix.play && !voiceFixUp()) { voiceFixHush(); return; }           // (the book was closed)
  let at = voiceFixAt();
  if (at !== null && (at >= vfix.play.to - 0.02 || vimpAudio.paused)) {
    if (vfix.tap) voiceFixTapEnd();
    voiceFixHush();
    at = null;
  }
  const line = document.querySelector('.vfat'), [a, b] = vfix.view;
  if (!line) return;
  line.hidden = at === null || at < a || at > b;
  if (!line.hidden) line.style.left = `${(at - a) / (b - a) * 100}%`;
  for (const el of document.querySelectorAll('[data-vfkey]')) el.classList.toggle('on', !!vfix.play && vfix.play.key === el.dataset.vfkey);
  const k = at === null ? -1 : voiceLineAt(vfix.lines, at);
  document.querySelectorAll('.vflines > div').forEach((el, i) => el.classList.toggle('on', i === k));
}
// A button's stretch: heard, or stopped where it is what is heard.
function voiceFixPress(key, a, b) {
  if (vfix.play && vfix.play.key === key) { voiceFixHush(); voiceFixTick(); } else voiceFixPlay(Math.max(0, a), Math.min(vfix.r.read.long, b), key);
}

// ---- its words, and when each line is said

const voiceFixText = () => (vfix.typed == null ? vfix.text : vfix.typed);
// The lines of a text without times, when they are said worked out from the pauses in the stretch (voiceTimes).
function voiceFixTalk() {
  const { from, to, r } = vfix;
  return voiceTalk(r.read.levels.slice(Math.round(from / VOICE_STEP), Math.round(to / VOICE_STEP))).map(([a, b]) => [a + from, b + from]);
}
function voiceFixLines() {
  vfix.lines = voiceTimes(voiceSplit(voiceFixText()), voiceFixTalk(), vfix.to);
}
// The words were written anew: with as many lines as before each keeps its time, else these are worked out again (until there are as many once
// more: a line broken in two by mistake, and joined again, has lost nothing).
function voiceFixTyped(text) {
  Object.assign(vfix, { typed: text, unsaid: '' });
  if (vfix.timed) vfix.aside = vfix.lines;
  const rows = text.split('\n').map((s) => s.trim()).filter(Boolean), had = vfix.aside;
  vfix.timed = !!had && rows.length === had.length;
  if (vfix.timed) vfix.lines = rows.map((s, k) => [had[k][0], had[k][1], s]); else voiceFixLines();
  voiceFixLinesDraw();
}
async function voiceFixCheck(first = false) {
  const turn = vfix.turn, text = voiceFixText();
  const got = await voiceAsk(() => postJSON('/api/voice/fix/words', { id: vfix.id, text })).catch(voiceFailed);
  if (turn !== vfix.turn) return;
  if (got.ok) vfix.said.set(text.trim(), { exact: got.exact, doubts: got.doubts, hand: !first });
  if (!first && text === voiceFixText()) vfix.unsaid = got.ok ? '' : voiceWhy(got.error);
  voiceFixWordsDraw();
}
// Set by ear: the memory plays, and a press says "the next line begins". A press comes some tenths of a second after the word it is meant
// for, so the line begins where the voice last set in before it; without a pause there, at the press itself.
const VOICE_PRESS = [0.8, 0.1];        // how long before and after a press the voice may set in to be what it meant
function voiceFixTap() {
  const { tap } = vfix, at = voiceFixAt();
  if (!tap || at === null) return;
  const last = tap.starts.at(-1), near = tap.talk.map(([a]) => a).filter((a) => a > last + 0.2 && a >= at - VOICE_PRESS[0] && a <= at + VOICE_PRESS[1]).at(-1);
  tap.starts.push(near == null ? Math.max(at, last + 0.1) : near);
  if (tap.starts.length === vfix.lines.length) voiceFixTapEnd(); else voiceFixTapDraw();
}
function voiceFixTapStart() {
  const talk = voiceFixTalk();
  vfix.tap = { talk, starts: [talk.length ? talk[0][0] : vfix.from] };
  voiceFixTapDraw();
  voiceFixPlay(vfix.from, vfix.to, 'tap');
}
// All of them pressed (or the sound was over first: then nothing is changed).
function voiceFixTapEnd() {
  const { tap, lines } = vfix;
  vfix.tap = null;
  if (tap.starts.length === lines.length) {
    vfix.lines = lines.map(([, , s], k) => {
      const next = k + 1 < lines.length ? tap.starts[k + 1] : vfix.to, said = tap.talk.filter(([a, b]) => b <= next + 0.05 && b > tap.starts[k]).at(-1);
      return [tap.starts[k], said ? Math.min(next, said[1]) : next, s];
    });
    Object.assign(vfix, { timed: true, moved: true });
  } else { vfix.note = 'The memory was over before its last line was pressed, so the times are as they were.'; voiceFixDrawAll(); return; }
  voiceFixTapDraw();
  voiceFixTimes();
}
function voiceFixNudge(k, by) {
  const L = vfix.lines, least = k ? L[k - 1][0] + 0.1 : vfix.from, most = (k + 1 < L.length ? L[k + 1][0] : vfix.to) - 0.1;
  L[k][0] = Math.max(least, Math.min(most, L[k][0] + by));
  L[k][1] = Math.max(L[k][1], L[k][0] + 0.1);
  if (k) L[k - 1][1] = Math.min(L[k - 1][1], L[k][0]);
  Object.assign(vfix, { timed: true, moved: true });
  voiceFixLinesDraw();
}

// ---- kept

const voiceFixWords = () => voiceFixText().trim() !== vfix.text.trim();
const voiceFixChanged = () => vfix.ready && (vfix.cut ? !vfix.was || vfix.from !== vfix.was[0] || vfix.to !== vfix.was[1] : vfix.from !== vfix.was[0] || vfix.to !== vfix.was[1] || voiceFixWords() || vfix.moved);
// Whether something would be lost by leaving (one that was not there yet, only looked for in a recording, is nothing).
const voiceFixLoses = () => voiceFixChanged() && (!!vfix.was || !vfix.cut);
async function voiceFixSave(fine = false) {
  const { r, id, from, to, turn } = vfix, v = voice.byId.get(id), levels = r.read.levels.slice(Math.round(from / VOICE_STEP), Math.round(to / VOICE_STEP));
  clearTimeout(vfixLater);
  vfix.busy = true;
  if (!vfix.look || vfix.asking !== `${from} ${to}`) await voiceFixAsk();          // (the ends were moved just now)
  if (turn !== vfix.turn) return;
  if (vfix.cut) { vfix.busy = false; voiceFixTake(); return; }
  // (what could not be compared keeps the mark it had)
  const { wrong, failed } = vfix.look || {}, words = voiceFixWords() || vfix.moved;
  const got = await voiceAsk(() => postJSON('/api/voice/fix/keep', { id, from, to, long: to - from, shape: voiceShapeOf(levels), talk: voiceTalk(levels).slice(0, 2000), ...(wrong ? { wrong } : {}), ...(failed ? { unheard: true } : {}), ...(fine ? { fine } : {}),
                                                                     ...(!words ? {} : vfix.timed && vfix.lines.length ? { lines: vfix.lines } : { text: voiceFixText() }) })).catch(voiceFailed);
  if (turn !== vfix.turn) return;
  vfix.busy = false;
  if (!got.ok) { vfix.note = `Not saved: ${voiceWhy(got.error)}`; voiceFixDrawAll(); return; }
  await loadVoice();
  if (turn !== vfix.turn) return;
  vimp.said = { text: `${voiceNo(v)} is saved${fine ? ', and no longer marked' : ''}.`, till: performance.now() + VOICE_SAID * 1000 };
  voiceFixShut();
}
// For a recording being brought in: where in it the memory is, from now on.
function voiceFixTake() {
  const { r, id, from, to, own, look } = vfix, said = { from, to, wrong: (look && look.wrong) || (look && look.failed && own && own.wrong) || [], sure: true, take: true, hand: true }, c = vimp.cuts.get(r.i);
  let part = own;
  if (own === r || (!own && !c)) { Object.assign(r, { ...said, id, note: '', show: false, part: { from, to } }); delete r.from; delete r.to; part = r.part; }
  else if (own) Object.assign(own, said);
  else {
    // (it is taken by itself, voiceCutTakes: whether the recording's other parts are is as it was)
    part = { id, by: 'hand', ...said };
    c.parts = [...voiceCutParts(c).filter((p) => p.id !== id), part].sort((p, q) => p.from - q.from);
  }
  const now = vimp.turn, w = vimp.words.get(id), direct = vimp.one && !own;
  voiceFixShut();
  if (direct) { voiceImportKeep(); return; }
  // (its words, where they are not right yet: off the film's pictures of that stretch, or out of the recording's text)
  const read = w && w.exact ? null : r.read.film && vimp.look.reads ? voiceEachOpen(now, [{ r, id, p: part, own: part }], (m, j) => voiceImportWordsOf(now, m, j), 1) : r.text ? voiceImportWords(now, [r]) : null;
  if (read) read.then(voiceImportAgain, () => null);
}

// ---- the page

const voiceTenths = (s) => { const n = Math.round(Math.max(0, s) * 10); return `${Math.floor(n / 600)}:${String(Math.floor(n / 10) % 60).padStart(2, '0')}.${n % 10}`; };

function voiceFixRender(body) {
  const v = voice.byId.get(vfix.id), head = `<div class="vihead"><button class="btn" data-vf="back">‹ ${vfix.cut ? 'Back to the list' : 'Voice memories'}</button><b>${escapeHtml(voiceTold(v))}</b></div>
    ${vfix.leave ? `<p class="vinote">What you have changed here is not ${vfix.cut ? 'used' : 'saved'} yet. <a data-vf="leave">Leave it so</a> · <a data-vf="stay">Stay here</a></p>` : ''}${vfix.note ? `<p class="vinote">${escapeHtml(vfix.note)}</p>` : ''}`;
  vfix.note = '';
  if (!vfix.ready) { body.innerHTML = `<div class="vm vfix">${head}<p class="note">${vfix.wrong ? escapeHtml(vfix.wrong) : 'Listening to it…'}</p>${vfix.wrong ? voiceFixFoot(v) : ''}</div>`; return; }
  body.innerHTML = `<div class="vm vfix">${head}<div class="vfsay"></div>
    <h3>Its sound</h3>
    <div class="vfwave"><canvas></canvas><i class="vfat" hidden></i>${vfix.r.read.long > VOICE_SEEN ? '<span class="vistep"><button data-vf="view" data-by="-0.5" title="Earlier">‹</button><button data-vf="wider" title="Show more of the recording">−</button><button data-vf="closer" title="Look closer">+</button><button data-vf="view" data-by="0.5" title="Later">›</button></span>' : ''}</div>
    <div class="vfends">${['from', 'to'].map((end) => `<div><b>${end === 'from' ? 'It begins at' : 'It ends at'}</b><span class="vistep"><button data-vf="end" data-end="${end}" data-by="-0.1" title="A tenth of a second earlier">‹</button><span class="vf${end}"></span><button data-vf="end" data-end="${end}" data-by="0.1" title="A tenth of a second later">›</button></span>
      <button class="btn" data-vf="hear" data-vfkey="${end}">${end === 'from' ? 'Hear the start' : 'Hear the end'}</button></div>`).join('')}
      <button class="btn" data-vf="hear" data-vfkey="all">Hear all of it</button></div>
    <p class="note">Drag the two lines to where it begins and ends. Press anywhere to hear it from there.</p>
    ${vfix.cut ? '' : `<h3>Its words</h3><div class="vfwords"><textarea data-vfwords spellcheck="false" placeholder="Write what is said, as you hear it">${escapeHtml(voiceFixText())}</textarea><div class="vfchecked"></div></div>
    <div class="vftimes"></div>`}
    ${voiceFixFoot(v)}</div>`;
  voiceFixSay();
  voiceFixTimes();
  voiceFixWordsDraw();
  voiceFixTapDraw();
  voiceFixDraw();
  const c = body.querySelector('canvas');
  if (c) voiceFixHands(c);
}
function voiceFixFoot(v) {
  return `<div class="vifoot">${vfix.ready ? `<button class="btn gold" data-vf="save" disabled>${vfix.cut ? (vfix.own ? 'Use it so' : 'Take it from there') : 'Save'}</button>` : ''}
    ${vfix.cut ? '' : `<button class="btn" data-vf="other" title="Another recording of this memory in the place of this one">Use another file…</button>
    ${vfix.sure ? `<span>Take the sound and the words of ${escapeHtml(voiceNo(v))} out of the app? <a data-vf="outyes">Yes</a> · <a data-vf="outno">No</a></span>` : '<button class="btn" data-vf="out">Take it out of the app</button>'}`}</div>`;
}

// What is wrong with it, each with a way to hear it, and what can be done.
function voiceFixSay() {
  const el = document.querySelector('.vfsay'), save = document.querySelector('[data-vf="save"]');
  if (save) save.disabled = vfix.busy || !voiceFixChanged();
  if (!el) return;
  const { look } = vfix, place = voiceFixPlace(), rows = [];
  if (!look) rows.push(['', 'Comparing it with the memory…']);
  else if (look.failed) rows.push(['', `It could not be compared with the memory: ${escapeHtml(look.failed)} <a data-vf="again">Try again</a>`]);
  else if (look.wrong && look.other) rows.push(['bad', `This sounds like ${escapeHtml(voiceNo(voice.byId.get(look.other)))}, not like this memory.`]);
  else if (look.wrong && look.wrong.length) look.wrong.forEach((w, k) => rows.push(['bad', `${escapeHtml(voiceWrongOne(w))}. ${w[0] === 'other' ? '' : `<a data-vf="there" data-k="${k}">Hear it there</a>`}`]));
  else if (look.wrong) rows.push(['ok', 'Its sound is whole, from its first word to its last.']);
  else rows.push(['', 'The app knows the memories’ English recordings only, and this is not like one of them: whether anything is wrong with it only your ear can tell.']);
  const kinds = look && look.wrong ? look.wrong.map(([kind]) => kind) : [], more = kinds.some((k) => ['skip', 'gap', 'gone', 'more'].includes(k)) || (!(place && place.more) && (kinds.includes('start') || kinds.includes('end')));
  if (place) rows.push(['do', `${!place.more ? 'There is more here than the memory.' : look.other ? 'This memory is elsewhere in the recording.' : 'There is more of it in this recording.'} <button class="btn" data-vf="place">Put the start and the end where it is</button>`]);
  if (more) rows.push(['', `${kinds.some((k) => ['gap', 'more'].includes(k)) ? 'That is in the recording itself' : 'The recording does not have that'}: ${vfix.cut ? 'take it so, or untick it in the list' : 'another one can take its place (“Use another file…”, below), or it stays as it is'}.`]);
  const marked = !vfix.cut && voiceWants(voice.byId.get(vfix.id)).length > 0;
  el.innerHTML = rows.map(([kind, t]) => `<p class="${kind}">${t}</p>`).join('') +
    (marked && !voiceFixChanged() ? '<p><a data-vf="fine">It is fine as it is: take the mark off</a></p>' : '');
}
function voiceFixTimes() {
  const from = document.querySelector('.vffrom'), to = document.querySelector('.vfto'), save = document.querySelector('[data-vf="save"]');
  if (!from) return;
  from.textContent = voiceTenths(vfix.from);
  to.textContent = voiceTenths(vfix.to);
  if (save) save.disabled = vfix.busy || !voiceFixChanged();
}

// The sound as a wave: what is played light, what is not dim, what is wrong with it on an orange ground, and the two lines.
const VOICE_HAND = 9;                  // pixels: so near a press takes hold of a line
function voiceFixDraw() {
  const c = document.querySelector('.vfwave canvas');
  if (!c || !vfix.ready) return;
  const w = c.clientWidth, h = c.clientHeight, k = window.devicePixelRatio || 1, [a, b] = vfix.view, x = (t) => (t - a) / (b - a) * w, { levels } = vfix.r.read;
  if (c.width !== Math.round(w * k) || c.height !== Math.round(h * k)) Object.assign(c, { width: Math.round(w * k), height: Math.round(h * k) });
  const g = c.getContext('2d'), foot = 16, mid = (h - foot) / 2;
  g.setTransform(k, 0, 0, k, 0, 0);
  g.clearRect(0, 0, w, h);
  g.fillStyle = 'rgba(233, 207, 122, .07)';
  g.fillRect(x(vfix.from), 0, x(vfix.to) - x(vfix.from), h - foot);
  for (const [kind, at, long] of (vfix.look && vfix.look.wrong) || []) {
    if (kind === 'other') continue;
    const from = x(vfix.look.from + at), wide = kind === 'start' || kind === 'end' || kind === 'skip' ? 0 : x(a + long) - x(a);
    g.fillStyle = 'rgba(224, 140, 70, .38)';
    g.fillRect(Math.min(from, w - 4) - (wide ? 0 : 3), 0, Math.max(6, wide), h - foot);
  }
  let top = 1e-4;
  for (let i = Math.floor(a / VOICE_STEP); i < b / VOICE_STEP; i++) top = Math.max(top, levels[i] || 0);
  for (let px = 0; px < w; px += 3) {
    let most = 0;
    for (let i = Math.floor((a + px / w * (b - a)) / VOICE_STEP), end = Math.max(i + 1, (a + (px + 3) / w * (b - a)) / VOICE_STEP); i < end; i++) most = Math.max(most, levels[i] || 0);
    const t = a + (px + 1) / w * (b - a), tall = Math.max(1, (1 + Math.max(-50, 20 * Math.log10(Math.max(most, 1e-7) / top)) / 50) * (mid - 3));
    g.fillStyle = t >= vfix.from && t <= vfix.to ? 'rgb(233, 222, 180)' : 'rgba(169, 165, 143, .35)';
    g.fillRect(px, mid - tall, 2, 2 * tall);
  }
  // (the seconds are the recording's own, as those beside the buttons)
  const step = [1, 2, 5, 10, 30, 60, 300, 900].find((s) => s / (b - a) * w > 56) || 1800;
  Object.assign(g, { fillStyle: 'rgba(169, 165, 143, .9)', font: '10px sans-serif', textBaseline: 'bottom' });
  for (let t = Math.ceil(a / step) * step; t <= b; t += step) { g.fillRect(x(t), h - foot, 1, 4); g.fillText(voiceClockText(t), Math.min(w - 24, x(t) + 3), h); }
  g.fillStyle = 'rgb(255, 214, 92)';
  for (const t of [vfix.from, vfix.to]) { g.fillRect(x(t) - 1, 0, 2, h - foot); g.beginPath(); g.arc(x(t), t === vfix.from ? 6 : h - foot - 6, 6, 0, 7); g.fill(); }
}
// Its two lines are taken hold of and dragged; a press anywhere else plays from there; the wheel looks closer or further.
function voiceFixHands(c) {
  const at = (e) => { const r = c.getBoundingClientRect(), [a, b] = vfix.view; return a + (e.clientX - r.left) / r.width * (b - a); };
  const near = (e) => {
    const r = c.getBoundingClientRect(), [a, b] = vfix.view, off = (t) => Math.abs((t - a) / (b - a) * r.width - (e.clientX - r.left)), d = { from: off(vfix.from), to: off(vfix.to) }, end = d.from <= d.to ? 'from' : 'to';
    return d[end] <= VOICE_HAND ? end : null;
  };
  let held = null;
  c.addEventListener('pointerdown', (e) => {
    held = near(e);
    if (held) c.setPointerCapture(e.pointerId); else voiceFixPlay(at(e), at(e) < vfix.to ? vfix.to : vfix.view[1], 'at');
  });
  c.addEventListener('pointermove', (e) => { if (held) voiceFixMove(held, at(e), true); else c.style.cursor = near(e) ? 'ew-resize' : 'pointer'; });
  const drop = () => { if (held) voiceFixMove(held, vfix[held]); held = null; };
  c.addEventListener('pointerup', drop);
  c.addEventListener('pointercancel', drop);
  c.addEventListener('wheel', (e) => { if (vfix.r.read.long <= VOICE_SEEN) return; e.preventDefault(); voiceFixView(0, e.deltaY > 0 ? 1.25 : 0.8, at(e)); }, { passive: false });
}

function voiceFixWordsDraw() {
  const el = document.querySelector('.vfchecked'), save = document.querySelector('[data-vf="save"]');
  if (save) save.disabled = vfix.busy || !voiceFixChanged();
  if (!el) return;
  const text = voiceFixText().trim(), got = vfix.said.get(text), exact = got && got.exact;
  const say = !text ? 'It has no words: write them as you hear them, or leave it without.' : vfix.unsaid ? `They could not be checked: ${escapeHtml(vfix.unsaid)}` : !got ? 'Changed, and not checked yet.'
    : exact ? 'Right to the letter.' : exact === false ? `Something in these words is not as the memory has it: a letter, a sign, or a word.${got.hand ? ' Not yet.' : ''}`
      : 'The app can check English words only: these stand as they came.';
  el.className = `vfchecked${text && exact ? ' ok' : ''}`;
  el.innerHTML = `<div><small>${say}</small>${text && !exact ? '<button class="btn" data-vf="check">Check the words</button>' : ''}</div>${text && exact === false ? voiceHintsHtml(text, got.doubts) : ''}`;
}
function voiceFixTapDraw() {
  const el = document.querySelector('.vftimes'), { tap, lines } = vfix;
  if (!el) return;
  if (tap) {
    const k = tap.starts.length - 1;
    el.innerHTML = `<h3>When each line is said</h3><div class="vftap"><p>${escapeHtml(lines[k][2])}</p><button class="btn gold" data-vf="next">The next line begins now</button><p class="next">${escapeHtml(lines[k + 1] ? lines[k + 1][2] : '')}</p>
      <small>Press it, or the space bar, the moment the next line begins. <a data-vf="tapstop">Stop</a></small></div>`;
    return;
  }
  el.innerHTML = !lines.length ? '' : `<h3>When each line is said <small>${vfix.timed ? 'as it was set' : 'worked out from the pauses in the sound'}</small></h3>
    <p class="note">${lines.length > 1 ? '<button class="btn" data-vf="tap">Set them by ear</button> ' : ''}Press a line to hear it from there, or move it by tenths of a second.${vfix.timed ? ' <a data-vf="untime">Let the app work them out</a>' : ''}</p><div class="vflines"></div>`;
  voiceFixLinesDraw();
}
function voiceFixLinesDraw() {
  const el = document.querySelector('.vflines'), save = document.querySelector('[data-vf="save"]');
  if (save) save.disabled = vfix.busy || !voiceFixChanged();
  if (!el) { if (vfix.lines.length && !vfix.tap) voiceFixTapDrawOnce(); return; }
  if (!vfix.lines.length) { voiceFixTapDraw(); return; }
  el.innerHTML = vfix.lines.map(([a, , s], k) => `<div data-vfline="${k}"><span class="vistep"><button data-vf="line" data-by="-0.1" title="Earlier">‹</button><span>${voiceTenths(a - vfix.from)}</span><button data-vf="line" data-by="0.1" title="Later">›</button></span><button class="vfline" data-vf="from">${escapeHtml(s)}</button></div>`).join('');
}
// (the first words written: their section comes with them)
let vfixOnce = false;
function voiceFixTapDrawOnce() { if (vfixOnce) return; vfixOnce = true; voiceFixTapDraw(); vfixOnce = false; }

// ---- its buttons

function voiceFixBack() {
  if (voiceFixLoses() && !vfix.leave) { vfix.leave = true; voiceFixDrawAll(); $('bookbody').scrollTop = 0; return; }
  const one = vfix.cut && !vfix.own && vimp.one;
  voiceFixShut();
  if (one) voiceImportOpen(voice.byId.get(one));
}
$('bookbody').addEventListener('click', async (e) => {
  const b = voiceFixing() && e.target.closest('[data-vf]');
  if (!b) return;
  const act = b.dataset.vf, { id, from, to } = vfix, v = voice.byId.get(id), key = b.dataset.vfkey, row = b.closest('[data-vfline]');
  if (act === 'back') voiceFixBack();
  else if (act === 'leave') { const { then } = vfix; if (then) { voiceFixEnd(); then(); } else voiceFixBack(); }
  else if (act === 'stay') { Object.assign(vfix, { leave: false, then: null }); voiceFixDrawAll(); }
  else if (act === 'again') voiceFixAsk();
  else if (act === 'save') voiceFixSave();
  else if (act === 'fine') voiceFixSave(true);
  else if (act === 'other') voiceImportOpen(v);
  else if (act === 'out' || act === 'outno') { vfix.sure = act === 'out'; voiceFixDrawAll(); }
  else if (act === 'outyes') {
    vfix.sure = false;
    const got = await postJSON('/api/voice/remove', { ids: [id] }).catch(voiceFailed);
    if (!got.ok) { vfix.note = `That did not work: ${voiceWhy(got.error)}`; voiceFixDrawAll(); return; }
    if (vnow && vnow.id === id) voiceClose();
    await loadVoice();
    voiceFixShut();
  } else if (act === 'end') voiceFixMove(b.dataset.end, vfix[b.dataset.end] + +b.dataset.by);
  else if (act === 'hear') voiceFixPress(key, key === 'to' ? Math.max(from, to - 3) : from, key === 'from' ? Math.min(to, from + 3) : to);
  else if (act === 'there') { const w = vfix.look.wrong[+b.dataset.k], a = vfix.look.from; voiceFixPress(`w${b.dataset.k}`, a + voiceWrongAt([w]), Math.min(to, a + w[1] + (['gap', 'gone', 'more'].includes(w[0]) ? w[2] : 0) + 2.5)); }
  else if (act === 'place') { const at = voiceFixPlace(); if (at) { Object.assign(vfix, { from: at.from, to: at.to }); voiceFixSee(); voiceFixMove('to', at.to); } }
  else if (act === 'view') voiceFixView(+b.dataset.by);
  else if (act === 'wider' || act === 'closer') voiceFixView(0, act === 'wider' ? 2 : 0.5);
  else if (act === 'check') { b.disabled = true; voiceFixCheck(); }
  else if (act === 'tap') voiceFixTapStart();
  else if (act === 'next') voiceFixTap();
  else if (act === 'tapstop') { vfix.tap = null; voiceFixHush(); voiceFixTapDraw(); }
  else if (act === 'untime') { Object.assign(vfix, { timed: false, aside: null, moved: true }); voiceFixLines(); voiceFixTapDraw(); voiceFixTimes(); }
  else if (act === 'line') voiceFixNudge(+row.dataset.vfline, +b.dataset.by);
  else if (act === 'from') voiceFixPress(`l${row.dataset.vfline}`, vfix.lines[+row.dataset.vfline][0], to);
});
$('bookbody').addEventListener('input', (e) => { if (voiceFixing() && 'vfwords' in e.target.dataset) { voiceFixTyped(e.target.value); voiceFixWordsDraw(); } });
document.addEventListener('keydown', (e) => {
  if (!voiceFixUp() || !vfix.tap || e.key !== ' ') return;
  e.preventDefault();
  if (!e.repeat) voiceFixTap();
});
addEventListener('resize', () => { if (voiceFixUp()) voiceFixDraw(); });
