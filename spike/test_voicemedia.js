// Takes films and long recordings apart with the page's own code and its library (voicemedia.js, mediabunny.min.mjs) in a real
// browser, hidden (gpukit.js; without one nothing is checked, and it says so). All of them are made up here: bursts of a tone at
// known times and loudnesses over a number drawn as bars that says which second it is, as an MP4, a WebM, a WAV and an MP3 (its
// frames put together by hand: browsers write none). What must hold: the loudness stands where the sound does, over the borders of
// the pieces it is measured in and with holes in the sound; a part cut out is the file's own bytes; a picture is the one of its
// moment, the right way up; and what cannot be read says so.
//
//   node spike/test_voicemedia.js        (spike/run_tests.py runs it with the others; what is made of all this: test_voiceimport.js)
'use strict';
const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const { check, done } = require('./jskit');
const { onCard } = require('./gpukit');

const web = (name) => fs.readFileSync(path.join(__dirname, '..', 'app', 'web', name));

// ---- the made-up sound: [from, to, how loud in decibels] of each burst, silence between them

const LONG = 150;
const BURSTS = (() => {
  const out = [], secs = [0.9, 2.3, 0.5, 1.4, 3.1], rests = [0.4, 1.1, 0.24, 0.7], loud = [-12, -24, -18, -30, -15, -21, -27];
  // (one runs over the border of the first two pieces of 60 s; at the next border nothing sounds, and close before and after it something does)
  for (const [a, b] of [[0.6, 58.6], [61.2, 119.9], [120.3, 149]]) {
    for (let t = a, k = 0; t + secs[k % 5] <= b; t += secs[k % 5] + rests[k % 4], k++) out.push([t, t + secs[k % 5], loud[(out.length + k) % 7]]);
  }
  out.push([59.2, 60.12, -12]);
  return out.map(([a, b, l]) => [+a.toFixed(3), +b.toFixed(3), l]).sort((p, q) => p[0] - q[0]);
})();

// An MP3 of those bursts, by hand (ISO 11172-3, layer III): one channel, 48 kHz, 128 kbit/s, so 384 bytes and 24 ms to a frame, each of two
// halves (granules) of 576 lines, 41.7 Hz apart. A half that sounds has the one line 26 (1.1 kHz) at 1, its loudness by the gain
// (steps of 1.5 dB): six empty fours of lines, 4 bits each, then the four with it, written with the table whose codes are the four bits
// turned round, and its sign. Each frame's data lie in the frame before it, as real ones' do (the bit reservoir), so that no frame can be
// read without those that came before.
function mp3() {
  const frames = Math.floor(LONG / 0.024), bytes = Buffer.alloc(frames * 384), ROOM = 384 - 4 - 17;
  const bits = (at) => { let n = at * 8; return (v, len) => { for (let i = len - 1; i >= 0; i--, n++) if ((v >> i) & 1) bytes[n >> 3] |= 0x80 >> (n & 7); }; };
  for (let f = 0; f < frames; f++) {
    const at = f * 384, side = bits(at + 4), data = f ? bits(at - 384 + 21) : null;
    bytes.set([0xff, 0xfb, 0x94, 0xc0], at);
    side(f ? ROOM : 0, 9); side(0, 5 + 4);
    for (const half of [0, 1]) {
      const t = f * 0.024 + half * 0.012 + 0.006, on = f && BURSTS.find(([a, b]) => t >= a && t < b);
      side(on ? 29 : 0, 12); side(0, 9); side(on ? 210 + Math.round(on[2] / 1.5) : 0, 8); side(0, 4 + 1 + 15 + 4 + 3 + 1 + 1); side(1, 1);
      if (on) { data(0xffffff, 24); data(0b1101, 4); data(0, 1); }
    }
  }
  return bytes;
}

// ---- in the page

const kit_ = `
var BURSTS = ${JSON.stringify(BURSTS)}, LONG = ${LONG}, RATE = 48000;
var loudAt = (t) => { const on = BURSTS.find(([a, b]) => t >= a && t < b); return on ? on[2] : null; };
// n samples of the bursts from second a on, in \`ch\` channels, all in the last of them when \`last\`
var talk = (a, n, ch, rate, last) => {
  const d = new Float32Array(n * ch);
  for (const [x, y, l] of BURSTS) for (let i = Math.max(0, Math.round((x - a) * rate)); i < Math.min(n, Math.round((y - a) * rate)); i++) {
    const v = 10 ** (l / 20) * Math.SQRT2 * Math.sin(2 * Math.PI * 1000 * (a + i / rate));        // (so loud a sine has that as its root mean square)
    for (let c = last ? ch - 1 : 0; c < ch; c++) d[i * ch + c] = v;
  }
  return d;
};
// Second t's picture on a canvas: its number in eight bars, the lowest first, over a grey half with a white square at its lower left.
var draw = (g, w, h, t) => {
  g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
  g.fillStyle = '#fff'; for (let b = 0; b < 8; b++) if ((t >> b) & 1) g.fillRect(b * w / 8, 0, w / 8, h / 2);
  g.fillStyle = '#808080'; g.fillRect(0, h / 2, w, h / 2);
  g.fillStyle = '#fff'; g.fillRect(0, h * 0.8, w * 0.2, h * 0.2);
};
var lightOf = (canvas) => { const g = voiceGrey(canvas); return (x, y) => g.bytes[Math.floor(y * g.height) * g.width + Math.floor(x * g.width)]; };
var read = (canvas) => { const at = lightOf(canvas); let n = 0; for (let b = 0; b < 8; b++) if (at((b + 0.5) / 8, 0.25) > 128) n |= 1 << b; return n; };
// A film of \`secs\` seconds as a File: box, the container's name in the library; sound/film: their codecs, or null for none; keys: seconds between two
// key frames; quiet(s): whether nothing at all is written for that second of the sound; broken(s): whether it is written, but damaged; late: when
// the pictures begin.
var make = async (M, { box, sound, film, secs, keys = 1, size = [160, 90], turned = 0, ch = 1, last = false, quiet = () => false, broken = () => false, fps = 4, late = 0 }) => {
  const target = new M.BufferTarget(), output = new M.Output({ format: new M[box]({}), target }), canvas = new OffscreenCanvas(...size), g = canvas.getContext('2d');
  const v = film && new M.CanvasSource(canvas, { codec: film, bitrate: 1e6, keyFrameInterval: keys }), a = sound && new M.AudioSampleSource({ codec: sound, bitrate: 128000, onEncodedPacket: (p) => { if (broken(p.timestamp)) p.data.fill(255); } });
  if (v) output.addVideoTrack(v, { rotation: turned, frameRate: fps });
  if (a) output.addAudioTrack(a);
  output.setMetadataTags({ title: 'made up' });
  await output.start();
  for (let s = 0; s < secs; s++) {
    if (a && !quiet(s)) { const x = new M.AudioSample({ data: talk(s, RATE, ch, RATE, last), format: 'f32', numberOfChannels: ch, sampleRate: RATE, timestamp: s }); await a.add(x); x.close(); }
    if (v && s >= late) { draw(g, ...size, s); for (let k = 0; k < fps; k++) await v.add(s + k / fps, 1 / fps); }
  }
  await output.finalize();
  return new File([target.buffer], 'made up');
};
var wav = (secs, rate, ch) => {
  const d = talk(0, secs * rate, ch, rate), b = new DataView(new ArrayBuffer(44 + d.length * 2)), text = (at, s) => { for (let i = 0; i < 4; i++) b.setUint8(at + i, s.charCodeAt(i)); };
  text(0, 'RIFF'); b.setUint32(4, 36 + d.length * 2, true); text(8, 'WAVE'); text(12, 'fmt '); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, ch, true);
  b.setUint32(24, rate, true); b.setUint32(28, rate * ch * 2, true); b.setUint16(32, ch * 2, true); b.setUint16(34, 16, true); text(36, 'data'); b.setUint32(40, d.length * 2, true);
  for (let i = 0; i < d.length; i++) b.setInt16(44 + i * 2, Math.round(d[i] * 32767), true);
  return new File([b.buffer], 'made up');
};
// How far measured levels are from the made-up sound: early/late, the most any burst begins or ends off its place (seconds); loud, the most its
// loudness is off (decibels); quiet, the loudest moment (decibels) farther than 0.08 s from every burst; gone, bursts not there at all.
var off = (levels, bursts, from = 0) => {
  const db = levels.map((x) => 20 * Math.log10(Math.max(x, 1e-6))), at = (t) => Math.round((t - from) / VOICE_STEP), r = { early: 0, late: 0, loud: 0, quiet: -120, gone: 0 };
  for (const [a, b, l] of bursts) {
    let i = at((a + b) / 2), j = i;
    if (!(db[i] > l - 10)) { r.gone++; continue; }
    while (i > 0 && db[i - 1] > l - 10) i--;
    while (j < db.length && db[j] > l - 10) j++;
    for (const d of [i * VOICE_STEP + from - a, j * VOICE_STEP + from - b]) { r.early = Math.max(r.early, -d); r.late = Math.max(r.late, d); }
    for (let k = at(a) + 4; k < at(b) - 4; k++) r.loud = Math.max(r.loud, Math.abs(db[k] - l));
  }
  for (let k = 0; k < db.length; k++) { const t = from + k * VOICE_STEP; if (!bursts.some(([a, b]) => t > a - 0.1 && t < b + 0.08)) r.quiet = Math.max(r.quiet, db[k]); }
  for (const k in r) r[k] = +r[k].toFixed(3);
  return r;
};
// The packets of a file's sound: [when, its bytes as text]
var packets = async (M, file) => {
  const input = new M.Input({ formats: M.ALL_FORMATS, source: new M.BlobSource(file) }), out = [];
  for await (const p of new M.EncodedPacketSink(await input.getPrimaryAudioTrack()).packets()) out.push([p.timestamp, String(p.data)]);
  const r = { packets: out, films: (await input.getVideoTracks()).length, title: (await input.getMetadataTags()).title || '' };
  input.dispose();
  return r;
};
var why = async (f) => { try { await f(); return 'nothing wrong'; } catch (e) { return [e.say ? 'said' : 'not said', e.message]; } };`;

async function inPage() {
  const M = await voiceLibrary(), out = { safe: isSecureContext }, near = (x) => +x.toFixed(2);
  const aac = await M.canEncodeAudio('aac', { numberOfChannels: 2, sampleRate: RATE, bitrate: 128000 }), avc = await M.canEncodeVideo('avc');
  // (as phones record; a browser on a Windows without those two writes the other kind twice)
  const PHONE = aac && avc ? { box: 'Mp4OutputFormat', sound: 'aac', film: 'avc' } : { box: 'MkvOutputFormat', sound: 'opus', film: 'vp9' };
  const files = {
    phone: await make(M, { ...PHONE, secs: LONG, ch: 2, keys: 2, fps: 2 }),
    webm: await make(M, { box: 'WebMOutputFormat', sound: 'opus', film: 'vp8', secs: LONG, fps: 1 }),
    wav: wav(LONG, 16000, 1),
    mp3: new File([await (await fetch('/made.mp3')).arrayBuffer()], 'made up'),
  };

  // Each kind: what it is, how loud it is all along, and a part cut out of it.
  out.kinds = {};
  for (const [name, file] of Object.entries(files)) {
    const m = await voiceMediaOpen(file), parts = [], levels = await m.levels((x) => parts.push(x)), a = 58.95, b = 66.4;
    const k = out.kinds[name] = { what: [name === 'phone' ? PHONE.sound : name, m.film, m.shows, m.ending], long: near(m.long), n: levels.length, parts: parts.map(near), sorted: parts.every((x, i) => !i || x > parts[i - 1]) };
    if (name === 'mp3') { const [x] = BURSTS, i = Math.round((x[0] + x[1]) / 2 / VOICE_STEP), by = 10 ** (x[2] / 20) / Math.sqrt(levels.slice(i - 10, i + 10).reduce((s, v) => s + v * v / 20, 0)); levels.forEach((v, j) => { levels[j] = v * by; }); }        // (how loud its line is by itself does not matter here)
    k.off = off(levels, BURSTS);
    const { bytes, from, to } = await m.cut(a, b), whole = await packets(M, file), part = await packets(M, new Blob([bytes])), n = part.packets.length;
    // (silent packets are all alike: the place where all of the part's follow each other in the file)
    const first = whole.packets.findIndex((x, i) => x[0] > a - 1 && part.packets.every((p, j) => whole.packets[i + j] && whole.packets[i + j][1] === p[1]));
    k.cut = { own: first >= 0, from: near(from - a), to: near(to - b), at: first < 0 ? null : near(whole.packets[first][0] - from), end: first + n < whole.packets.length && first >= 0 ? near(whole.packets[first + n][0] - to) : null, films: part.films, title: part.title, small: bytes.byteLength < file.size / 10 };
    const got = await voiceDecode(bytes.slice(0)), l = voiceLevels(got.pcm, got.rate);
    k.rate = got.rate;
    k.part = off(name === 'mp3' ? l.map((v) => v * 10 ** (-12 / 20) / Math.max(...l)) : l, BURSTS.filter(([x, y]) => x > a && y < b), from);
    k.plays = near(got.long - (to - from));
    k.lasts = near(await voiceLasts(URL.createObjectURL(new Blob([bytes], { type: VOICE_MIME[m.ending] }))));
    m.close();
    k.closed = await why(() => m.cut(0, 5));
  }

  // The voice in the right channel alone; sound that begins late, with holes in it (one of them over more than a whole piece).
  let m = await voiceMediaOpen(await make(M, { ...PHONE, film: null, secs: 20, ch: 2, last: true }));
  out.right = { off: off((await m.levels()).map((x) => x * 2), BURSTS.filter(([, b]) => b < 20)), film: [m.film, m.shows] };
  m.close();
  const holes = (s) => s < 7 || (s >= 50 && s < 64) || (s >= 80 && s < 90), quiet = (s) => holes(s) || (s >= 118 && s < 250);
  for (const kind of [PHONE, { box: 'WebMOutputFormat', sound: 'opus', film: 'vp8' }]) {
    const secs = LONG, there = BURSTS.filter(([a, b]) => { for (let s = Math.floor(a); s <= Math.floor(b); s++) if (holes(s)) return false; return true; });
    m = await voiceMediaOpen(await make(M, { ...kind, secs, ch: kind === PHONE ? 2 : 1, quiet: holes, fps: 1 }));
    const l = await m.levels(), o = off(l, there);
    // (bursts cut off by a hole are left out above: what is left of them is no silence)
    o.quiet = +Math.max(...[[0, 6.9], [50.1, 63.9], [80.1, 89.9]].map(([a, b]) => 20 * Math.log10(Math.max(1e-6, ...l.slice(Math.round(a / VOICE_STEP), Math.round(b / VOICE_STEP)))))).toFixed(1);
    (out.holes = out.holes || []).push({ off: o, n: there.length, film: near(l.length * VOICE_STEP) });
    m.close();
  }
  m = await voiceMediaOpen(await make(M, { box: 'WebMOutputFormat', sound: 'opus', film: null, secs: 200, quiet: (s) => s >= 30 && s < 195 }));
  const l = await m.levels();
  out.nothing = [l.length, near(Math.max(...l.slice(31 / VOICE_STEP, 194 / VOICE_STEP)))];
  m.close();
  out.broken = [];                       // (the second piece, whose lead begins at 59.6 s, from its first packet to its last)
  for (const [kind, all] of [[PHONE, false], [{ box: 'WebMOutputFormat', sound: 'opus' }, false], [PHONE, true]]) {
    m = await voiceMediaOpen(await make(M, { ...kind, film: null, secs: 130, ch: 2, broken: (s) => all || (s > 59.55 && s < 119.55) }));
    let told = 0;
    const got = await m.levels(() => { told++; }).catch((e) => e.message);
    out.broken.push(all ? typeof got : { off: off(got.slice(0, 58 / VOICE_STEP).concat(got.slice(121 / VOICE_STEP)), BURSTS.filter(([, b]) => b < 58).concat(BURSTS.filter(([a, b]) => a > 121.2 && b < 130).map(([a, b, x]) => [a - 63, b - 63, x]))), told, n: got.length });
    m.close();
  }

  // Pictures: which moments are taken, and the picture of any of them.
  const FILM = { box: 'WebMOutputFormat', sound: 'opus', film: 'vp8' };
  m = await voiceMediaOpen(await make(M, { ...FILM, secs: 14, keys: 1 }));
  const at = async (...a) => (await m.moments(...a)).map(near);
  out.moments = { all: await at(2, 10), some: await at(2, 10, 3), few: await at(3.2, 4.6), start: await at(0, 3) };
  out.pictures = [];
  for (const t of [3.5, 0, 12.9, 7.001, 1.999, 2.001, 13.6]) out.pictures.push(read(await m.picture(t)));
  const p = await m.picture(5), light = lightOf(p);
  out.look = [p.width, p.height, light(0.1, 0.9) > 200, Math.abs(light(0.5, 0.75) - 128) < 12, light(0.95, 0.25) < 40];
  m.close();
  m = await voiceMediaOpen(await make(M, { ...FILM, secs: 14, keys: 60 }));
  out.moments.one = await at(2, 10);
  m.close();
  m = await voiceMediaOpen(await make(M, { ...FILM, secs: 6, late: 3 }));
  out.before = [await m.picture(1), read(await m.picture(4))];
  m.close();
  // One held upright (its pictures are written lying down, with a note to turn them), and one larger than is needed.
  m = await voiceMediaOpen(await make(M, { ...PHONE, secs: 3, turned: 90, ch: 2 }));
  const q = await m.picture(1.2), turned = lightOf(q);
  out.turned = [q.width, q.height, turned(0.1, 0.05) > 200, turned(0.1, 0.95) < 200, turned(0.75, 0.06) > 200, turned(0.75, 0.19) < 60];
  m.close();
  m = await voiceMediaOpen(await make(M, { ...FILM, secs: 1, size: [3000, 1000], fps: 1 }));
  const big = await m.picture(0.2);
  out.big = [big.width, big.height];
  m.close();

  // What cannot be read, or seen.
  const film = await make(M, { ...FILM, secs: 3 }), raw = new Uint8Array(await film.arrayBuffer()), name = raw.findIndex((x, i) => String.fromCharCode(...raw.slice(i, i + 5)) === 'V_VP8');
  out.mute = await why(async () => voiceMediaOpen(await make(M, { ...FILM, sound: null, secs: 2 })));
  out.junk = await why(() => voiceMediaOpen(new File([new Uint8Array(5000).map((_, i) => i * 7919 % 251)], 'junk')));
  raw.set([...'V_XYZ'].map((x) => x.charCodeAt(0)), name);
  m = await voiceMediaOpen(new File([raw], 'blind'));
  out.blind = [name > 0, m.film, m.shows, (await m.levels()).length];
  m.close();
  out.lasts = [near(await voiceLasts(URL.createObjectURL(files.wav))), await why(() => voiceLasts(URL.createObjectURL(new Blob(['junk']))))];

  // By an address, as the app's own server gives it: in pieces, not all of it.
  const large = wav(LONG, 48000, 2), fetched = [], own = window.fetch;
  window.fetch = async (url, o = {}) => {
    const range = /bytes=(\d+)-(\d*)/.exec(new Headers(o.headers || (url.headers || {})).get('Range') || ''), a = range ? +range[1] : 0, b = range && range[2] ? +range[2] + 1 : large.size;
    let at_ = a;                         // (given out as it is asked for: what is never read is never counted)
    const body = new ReadableStream({ async pull(c) { const n = Math.min(b, at_ + 65536); if (at_ >= n) { c.close(); return; } fetched.push(n - at_); c.enqueue(new Uint8Array(await large.slice(at_, n).arrayBuffer())); at_ = n; } });
    return new Response(body, { status: range ? 206 : 200, headers: { 'Accept-Ranges': 'bytes', 'Content-Length': String(b - a), ...(range ? { 'Content-Range': `bytes ${a}-${b - 1}/${large.size}` } : {}) } });
  };
  m = await voiceMediaOpen('/api/voice/import/file?i=0');
  const some = await voiceDecode((await m.cut(100, 104)).bytes);
  out.address = { long: near(m.long), part: near(some.long), read: +(fetched.reduce((s, x) => s + x, 0) / large.size).toFixed(2) };
  m.close();
  window.fetch = own;
  return out;
}

async function main() {
  const library = web('mediabunny.min.mjs');
  check('the library is the published one, unchanged (its licence asks to say so otherwise)', crypto.createHash('sha256').update(library).digest('hex') === 'e3792bdb58f6ea8de3d74a30b380057661a7621447a54df21090a0b3c8da8d8b');
  const r = await onCard(web('voicemedia.js').toString() + kit_, inPage, 60, 1, { 'mediabunny.min.mjs': ['text/javascript', library], 'made.mp3': ['audio/mpeg', mp3()] });
  if (r.threw) { check('the page runs', false, r.threw); return; }
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  check('the page has the address the app has: one a browser trusts', r.safe === true);

  const phone = r.kinds.phone.what[0] === 'aac' ? ['aac', true, 'avc', '.m4a'] : ['opus', true, 'vp9', '.ogg'];
  for (const [name, what] of Object.entries({ phone, webm: ['webm', true, 'vp8', '.ogg'], wav: ['wav', false, '', '.wav'], mp3: ['mp3', false, '', '.mp3'] })) {
    const k = r.kinds[name];
    check(`${name}: what it is, and how long`, same(k.what, what) && Math.abs(k.long - LONG) < 0.1 && Math.abs(k.n - LONG * 50) <= 5, [k.what, k.long, k.n]);
    check(`${name}: measured in pieces, and how far it is is told`, same(k.parts, [0.33, 0.67, 1]), k.parts);
    // (a step is 0.02 s; what the kinds' own encoders and decoders shift is in it: 0.05 s at most)
    check(`${name}: each burst is found where it is, over the borders of the pieces too`, k.off.gone === 0 && k.off.early <= 0.05 && k.off.late <= 0.06, k.off);
    check(`${name}: as loud as it is, and nothing between them`, k.off.loud <= (name === 'mp3' ? 2.5 : 1) && k.off.quiet < -45, k.off);
    check(`${name}: a part cut out is the file's own bytes, in a file without pictures`, k.cut.own && k.cut.films === 0 && k.cut.title === '' && k.cut.small, k.cut);
    // (a packet is 0.02 s long, in a WAV of so few samples a second 0.13 s)
    const packet = name === 'wav' ? 0.13 : 0.03;
    check(`${name}: ... all of what was asked for, with no more than one packet beyond it, and it says where it begins and ends`, k.cut.from <= 0 && k.cut.from >= -packet && k.cut.to >= 0 && k.cut.to <= packet && k.cut.at === 0 && k.cut.end === 0, k.cut);
    check(`${name}: ... it can be played, and its sound is that part's`, Math.abs(k.lasts - 7.45) < 0.2 && Math.abs(k.plays) <= 0.03 && k.part.gone === 0 && k.part.early <= 0.05 && k.part.late <= 0.06, [k.lasts, k.plays, k.part]);
    check(`${name}: ... heard at 8 kHz, as the prints are`, k.rate === 8000, k.rate);
    check(`${name}: closed, nothing more can be read of it`, k.closed !== 'nothing wrong', k.closed);
  }

  check('a voice in the right channel alone is heard', r.right.off.gone === 0 && r.right.off.loud <= 1 && r.right.off.late <= 0.06 && same(r.right.film, [false, '']), r.right);
  r.holes.forEach((h, k) => check(`${k ? 'webm' : 'phone'}: sound that begins late, with holes in it: each burst where it is`, h.n > 40 && h.off.gone === 0 && h.off.early <= 0.05 && h.off.late <= 0.06 && h.off.quiet < -45 && Math.abs(h.film - LONG) < 0.1, h));
  check('nothing written for longer than a piece: silent, and as long', Math.abs(r.nothing[0] - 10000) <= 5 && r.nothing[1] === 0, r.nothing);

  for (const [k, x] of r.broken.slice(0, 2).entries()) check(`${k ? 'webm' : 'phone'}: a minute of it damaged: the rest is measured as ever`, x.off.gone === 0 && x.off.early <= 0.05 && x.off.late <= 0.06 && x.told === 3 && Math.abs(x.n - 6500) <= 5, x);
  check('... all of it damaged: an error', r.broken[2] === 'string', r.broken[2]);

  check('moments: the film\'s key frames in that stretch, and one just before its end', same(r.moments.all, [2, 3, 4, 5, 6, 7, 8, 9, 9.65]), r.moments.all);
  check('... no more than asked for, spread over it', same(r.moments.some, [2, 6, 9, 9.65]), r.moments.some);
  check('... only one of them in it: four spread evenly', same(r.moments.few, [3.34, 3.62, 3.9, 4.18, 4.25]), r.moments.few);
  check('... from the film\'s beginning', same(r.moments.start, [0, 1, 2, 2.65]), r.moments.start);
  check('... a film with one key frame in all: spread evenly', same(r.moments.one, [2.8, 4.4, 6, 7.6, 9.65]), r.moments.one);
  check('the picture of any moment, in any order', same(r.pictures, [3, 0, 12, 7, 1, 2, 13]), r.pictures);
  check('... as it is: its size, its light', same(r.look, [160, 90, true, true, true]), r.look);
  check('... none before the first', same(r.before, [null, 4]), r.before);
  check('... one held upright is turned the right way up', same(r.turned, [90, 160, true, true, true, true]), r.turned);
  check('... a large one is made smaller, and keeps its shape', same(r.big, [2560, 853]), r.big);

  check('a film without sound: said', same(r.mute, ['said', 'There is no sound in it.']), r.mute);
  check('no film at all: an error, not one for the player', r.junk[0] === 'not said', r.junk);
  check('pictures of a kind that cannot be seen here: its sound is, and it says what they are', same(r.blind.slice(0, 3), [true, false, 'unknown']) && Math.abs(r.blind[3] - 150) <= 3, r.blind);
  check('how long the player says a file is; one it cannot play is an error', r.lasts[0] === LONG && r.lasts[1][1] === 'play', r.lasts);
  check('by an address: only the pieces that are needed', Math.abs(r.address.long - LONG) < 0.1 && Math.abs(r.address.part - 4) < 0.1 && r.address.read < 0.5, r.address);
}

main().then(done);
