// What the player's sound files and recordings are like (voiceimport.js brings them in): how loud each moment of a sound is, where
// someone speaks in it, and a long one cut at the pauses between its memories; and taking a video of the official app apart, or
// one long recording. That is read where it lies, piece by piece, however large it is: how loud it is all along, the picture of
// any moment, and each memory's stretch of sound as a small file of its own, its bytes as they are (nothing is made anew, so
// nothing gets worse). mediabunny (Vanilagy, MPL-2.0; mediabunny.min.mjs, 1.66.8, as it is published) opens the kinds recorders
// write (MP4, MOV, MKV, WebM, MP3, M4A, Ogg, WAV, FLAC); it is loaded the first time a file needs it.
'use strict';

// ---- how loud a sound is, moment by moment

const VOICE_STEP = 0.02;               // seconds to a level (voiceLevels)
// The levels (root mean square) of pcm at `rate`.
function voiceLevels(pcm, rate) {
  const n = Math.round(rate * VOICE_STEP), out = [];
  for (let i = 0; i < pcm.length; i += n) {
    let sum = 0;
    const end = Math.min(pcm.length, i + n);
    for (let j = i; j < end; j++) sum += pcm[j] * pcm[j];
    out.push(Math.sqrt(sum / (end - i)));
  }
  return out;
}
// The levels as the server compares them with the memories' prints (app/voicematch.py course): a byte each, in half decibels under
// the loudest a sound can be, in base64.
function voiceLevelText(levels) {
  let s = '';
  for (const x of levels) s += String.fromCharCode(Math.min(255, Math.max(0, Math.round(-40 * Math.log10(Math.max(x, 1e-7))))));
  return btoa(s);
}
// A whole file's sound at 8 kHz: speech is all there below 4 kHz, and every sound is measured in the same band, so that a memory's
// loudness goes the same way whatever kind of file it is in (app/voicematch.py compares it with the memories' prints). Its channels
// are put together: a recording may hold the voice in one of them only.
async function voiceDecode(bytes) {
  const got = await new OfflineAudioContext(1, 1, 8000).decodeAudioData(bytes), n = got.numberOfChannels, pcm = got.getChannelData(0);
  for (let c = 1; c < n; c++) { const more = got.getChannelData(c); for (let i = 0; i < pcm.length; i++) pcm[i] += more[i]; }
  if (n > 1) for (let i = 0; i < pcm.length; i++) pcm[i] /= n;
  return { pcm, rate: got.sampleRate, long: got.duration };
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

// ---- where someone speaks in a sound, and a long one cut at its pauses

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

// ---- a film, or a long recording, taken apart

const voiceLibrary = () => import('./mediabunny.min.mjs');
// What the sound of each kind is put into to stand as a file: its ending, and the library's name for the container. Any other
// (a WAV's) goes into a WAV.
const VOICE_KEPT = { aac: ['.m4a', 'Mp4OutputFormat'], mp3: ['.mp3', 'Mp3OutputFormat'], opus: ['.ogg', 'OggOutputFormat'],
                     vorbis: ['.ogg', 'OggOutputFormat'], flac: ['.flac', 'FlacOutputFormat'] };
// A long sound is measured in pieces of this many seconds, VOICE_AT_ONCE of them at the same time; each begins VOICE_LEAD early, as
// the first sounds of a piece need what came before them (an MP3's up to ten frames, 0.26 s; an Opus's 0.08 s, three times that to be
// quite right). (84 minutes: 4 s, measured 2026-12-23.)
const VOICE_PIECE = 60, VOICE_LEAD = 0.4, VOICE_AT_ONCE = 3;
const VOICE_PICTURE = 2560;            // pixels to a picture's longer side at most: from a larger one it is made smaller

const VOICE_MIME = { '.m4a': 'audio/mp4', '.mp3': 'audio/mpeg', '.ogg': 'audio/ogg', '.flac': 'audio/flac', '.wav': 'audio/wav' };
// An error whose words are for the player.
const voiceError = (text) => Object.assign(new Error(text), { say: true });

// Opens a File, or an address of our server: {long: its seconds, film: whether its pictures can be seen here, shows: what kind they
// are, ...}, or an error where it cannot be read. close() it when it is no longer needed.
async function voiceMediaOpen(from) {
  const M = await voiceLibrary();
  const input = new M.Input({ formats: M.ALL_FORMATS, source: from instanceof Blob ? new M.BlobSource(from) : new M.UrlSource(from) });
  const sound = await input.getPrimaryAudioTrack(), film = await input.getPrimaryVideoTrack();
  if (!sound) { input.dispose(); throw voiceError('There is no sound in it.'); }
  const codec = await sound.getCodec(), [ending, box] = VOICE_KEPT[codec] || ['.wav', 'WavOutputFormat'], long = await sound.computeDuration();
  const seen = film && await film.canDecode().catch(() => false) ? film : null;
  const packets = new M.EncodedPacketSink(sound);
  let sink = null, keys = null;

  // The sound from a to b (seconds) as a file of its own: {bytes, from, to}. Its packets are copied, never made anew, from the one that
  // sounds at a to the one at b: from and to say where it really begins and ends, some hundredths of a second from where it was asked.
  // (The library's own Conversion takes along what each kind's decoder needs before that, 0.2 s in an MP3 and 0.4 s in an Opus, which
  // then stands in the file: its words came later than the page thought. Here a part begins in the silence before its words, and
  // that is enough to get going.)
  async function cut(a, b) {
    const target = new M.BufferTarget(), format = new M[box](box === 'Mp4OutputFormat' ? { fastStart: 'in-memory' } : {});
    if (!format.getSupportedAudioCodecs().includes(codec)) throw voiceError(`Its sound is of a kind that cannot be read here (${codec || 'unknown'}).`);
    const first = await packets.getPacket(Math.max(0, a)) || await packets.getFirstPacket();
    if (!first || first.timestamp >= b) throw voiceError('There is no sound in it.');
    const output = new M.Output({ format, target }), source = new M.EncodedAudioPacketSource(codec), meta = { decoderConfig: await sound.getDecoderConfig() };
    output.addAudioTrack(source);
    await output.start();
    let last = first.timestamp, to = last;
    for await (const p of packets.packets(first)) {
      if (p.timestamp >= b) break;
      if (p.timestamp < last) continue;                       // (out of its order: a damaged file's)
      await source.add(p.clone({ timestamp: p.timestamp - first.timestamp }), meta);
      last = p.timestamp;
      to = last + p.duration;
    }
    await output.finalize();
    return { bytes: target.buffer, from: Math.max(0, first.timestamp), to: Math.min(long, to) };
  }
  // How loud each VOICE_STEP of it is. (Each piece is put where it really begins: a sound may set in later than its film, or have holes,
  // as a recorder leaves them that writes nothing while nothing sounds. A hole inside a piece keeps its length by itself.)
  async function levels(onPart = () => {}) {
    const out = new Array(Math.ceil(long / VOICE_STEP)).fill(0), count = Math.ceil(long / VOICE_PIECE);
    let next = 0, done = 0, read = 0, wrong = null;
    const worker = async () => {
      while (next < count) {
        const a = next++ * VOICE_PIECE, b = Math.min(long, a + VOICE_PIECE);
        try {
          const part = await cut(a - VOICE_LEAD, b), got = await voiceDecode(part.bytes), heard = voiceLevels(got.pcm, got.rate), at = Math.round(part.from / VOICE_STEP);
          for (let k = Math.max(0, Math.round(a / VOICE_STEP) - at); k < heard.length && at + k < Math.min(out.length, Math.round(b / VOICE_STEP)); k++) out[at + k] = heard[k];
          read++;
        } catch (e) { wrong = e; }            // (a stretch with no sound in it, or damaged: silence)
        onPart(++done / count);
      }
    };
    await Promise.all(Array.from({ length: VOICE_AT_ONCE }, worker));
    if (!read) throw wrong || voiceError('There is no sound in it.');
    return out;
  }
  // Moments of the stretch a to b whose pictures are quick to get: those the film is built on (its key frames), `most` of them at
  // most, spread over it, and one just before its end. Where it has few of them, or they cannot be listed, moments spread evenly.
  async function moments(a, b, most = 8) {
    keys = keys || (async () => {            // (asked for several at once: listed the first time only)
      const packets = new M.EncodedPacketSink(seen), quick = { metadataOnly: true }, out = [];
      for (let p = await packets.getFirstKeyPacket(quick); p; p = await packets.getNextKeyPacket(p, quick)) out.push(p.timestamp);
      return out;
    })();
    let at = (await keys.catch(() => [])).filter((t) => t >= a && t < b).map((t) => t + 0.001);
    if (at.length < 2) at = [0.1, 0.3, 0.5, 0.7].map((k) => a + (b - a) * k);
    if (at.length > most) at = Array.from({ length: most }, (_, k) => at[Math.round(k * (at.length - 1) / (most - 1))]);
    return [...at, Math.max(a, b - 0.35)];
  }
  // The picture at a moment: a canvas, or null before the first.
  async function picture(t) {
    if (!sink) {
      const w = await seen.getDisplayWidth(), h = await seen.getDisplayHeight(), k = Math.min(1, VOICE_PICTURE / Math.max(w, h));
      sink = new M.CanvasSink(seen, { width: Math.round(w * k), height: Math.round(h * k), fit: 'fill' });
    }
    const got = await sink.getCanvas(t);
    return got && got.canvas;
  }
  return { long, film: !!seen, shows: film ? await film.getCodec() || 'unknown' : '', ending, levels, cut, moments, picture, close: () => input.dispose() };
}
// A canvas as Windows' text recognition takes it (app/voiceread.py): one byte a pixel, how light it is.
function voiceGrey(canvas) {
  const { width, height } = canvas, d = canvas.getContext('2d').getImageData(0, 0, width, height).data, out = new Uint8Array(width * height);
  for (let i = 0, k = 0; k < out.length; i += 4, k++) out[k] = (d[i] * 77 + d[i + 1] * 150 + d[i + 2] * 29) >> 8;
  return { width, height, bytes: out };
}
