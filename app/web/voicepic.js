// The picture of what a voice memory is about, out of the player's own film of the official app (voiceimport.js asks for it as it
// cuts out the sound): that app shows it over the memory's text, with the title across its foot. The server says where the page
// stands in a picture (app/voiceread.py page). Here what its film's pages have in common says where the page ends and how far its
// text is scrolled up; then the letters are taken off the picture, and the paleness that comes over it as the text goes up. It is
// kept beside the sound, in the player's own folder, and shown on the memory's card, the found sheet and the list (voice.js
// voiceSceneUrl). How it was measured, on two recordings of all 240: docs/RESEARCH.md "The picture of what a memory is about".
'use strict';

// Lengths on the official app's page, in line distances of its text, the same in both recordings. Up from the text's first line: the
// picture is whole down to 4.9 and gone at 3.75, taken down to `foot`, and once the text is scrolled up not nearer to it than `clear`,
// where the player's line goes with the text. The title's one line begins at 4.35, two of them at 5.06, and its area's small one 0.51
// above. edge: from the page's left edge to its text. over: what of the picture is above the middle of the cross that shuts the page,
// without what a phone writes along its top. For each line distance the text is scrolled up the picture gives `pale` of itself to the
// page's ground; more than `most` of it gone, too little is left. wide: pixels across at most, for the widest place it is shown.
// tall: how far under the cross an unscrolled text begins, of the page's width (0.907 and 0.917 of it, on pages 9.5 and 8.7 line distances wide).
const VPAGE = { foot: 4.6, clear: 3.45, title: 4.35, line: 0.71, area: 0.51, edge: 0.56, over: 0.38, pale: 0.2287, most: 0.7, wide: 600, tall: 0.912 };
// Seconds into a memory at which its page is looked at. Most are not scrolled yet at the first of them, and what a film blends in from
// the memory before is gone (0.9 s in one of the recordings); the others are for one that shows no page there.
const VPAGE_AT = [1.3, 2.4, 0.5, 4.5];
// few: a film of fewer memories than this is looked at at all of these moments, as one or two of its pages may be the only ones not scrolled yet.
// none: one whose first dozen memories show no page is another kind of film, and is left (all 240 would take a minute).
const VPAGE_FILM = { few: 10, none: 12 };

// ---- where the page stands

// The page's ground just over the text's first line, where nothing is written on it: its colour, and the page's two edges, where it ends.
function voiceGround(pic, { left, pitch, first }) {
  const y = Math.max(0, Math.round(first - 0.5 * pitch)), h = Math.max(1, Math.round(0.3 * pitch)), w = pic.width;
  const d = pic.getContext('2d').getImageData(0, y, w, h).data, cols = new Float32Array(3 * w);
  for (let i = 0, x = 0; i < d.length; i += 4, x = x + 1 === w ? 0 : x + 1) for (let k = 0; k < 3; k++) cols[3 * x + k] += d[i + k] / h;
  const x0 = Math.round(left), x1 = Math.min(w, Math.round(left + 5 * pitch));
  const ground = [0, 1, 2].map((k) => Array.from({ length: x1 - x0 }, (_, i) => cols[3 * (x0 + i) + k]).sort((a, b) => a - b)[(x1 - x0) >> 1]);
  const off = (x) => x < 0 || x >= w || ground.some((g, k) => Math.abs(cols[3 * x + k] - g) >= 9);
  // (three columns in a row that are not it: a film's noise is one here and there)
  const end = (by) => { let x = x0; while (!(off(x) && off(x + by) && off(x + 2 * by))) x += by; return x; };
  return { ground, edge: [end(-1) + 1, end(1)] };
}

const voiceMid = (list) => list.slice().sort((a, b) => a - b)[list.length >> 1];
// What pages that stand alike have in common, or null where they are not the official app's: {left, pitch, edge}, cross: the middle of the
// cross, first: the top of the text's first line where it is not scrolled. pages: [{id, left, pitch, first, edge, cross: [x, y, how like
// one it is], titled}]. One picture alone may take something else for the cross: it is where three memories have theirs, and half
// of all there are, if most of those are much like one (half of them 0.85 and more in both recordings; a sign on a page of another kind has
// one place too), or where one is surely it (voiceread.py cross; with its title beside it, less will do).
function voiceLayout(pages) {
  const pitch = voiceMid(pages.map((p) => p.pitch)), left = voiceMid(pages.map((p) => p.left)), edge = [0, 1].map((k) => voiceMid(pages.map((p) => p.edge[k])));
  const wide = (edge[1] - edge[0]) / pitch, beside = (left - edge[0]) / pitch, some = pages.filter((p) => p.cross), many = (list) => new Set(list.map((p) => p.id)).size;
  let best = [];
  for (const p of some) {
    const near = some.filter((q) => Math.hypot(p.cross[0] - q.cross[0], p.cross[1] - q.cross[1]) < 0.15 * pitch);
    if (near.length > best.length) best = near;
  }
  const shared = many(best) >= 3 && 2 * many(best) >= many(pages) && voiceMid(best.map((p) => p.cross[2])) >= 0.6;
  const sure = shared || best.some((p) => p.cross[2] >= (p.titled ? 0.5 : 0.65));
  if (!sure || wide < 6 || wide > 16 || Math.abs(beside - VPAGE.edge) > 0.2) return null;
  // (the lowest that some of them share, one in 25 and two at least: where a text's first lines were not read, it is taken for lower. Of one
  // or two memories, looked at at several moments, simply the lowest)
  const tops = pages.map((p) => p.first).sort((a, b) => b - a), share = many(pages) < 3 ? 1 : Math.max(2, pages.length / 25), low = tops.find((t) => tops.filter((o) => o <= t && t - o < 0.1 * pitch).length >= share);
  const cross = [0, 1].map((k) => voiceMid(best.map((p) => p.cross[k]))), first = low ?? tops[0], by = cross[1] + VPAGE.tall * (edge[1] - edge[0]);
  // (of a few memories each may be scrolled up at every moment looked at: then the page's width says how far, where it is a page like those measured)
  return { left, pitch, edge, cross, first: many(pages) < VPAGE_FILM.few && wide > 8.3 && wide < 10 && by - first > 0.25 * pitch ? by : first };
}
// The layout of each of a film's pages, {page: layout}: a film may be put together from recordings of different sizes.
function voiceLayouts(pages) {
  const out = new Map();
  for (let rest = pages; rest.length;) {
    const [a] = rest, same = rest.filter((p) => Math.abs(p.pitch - a.pitch) < 0.05 * a.pitch && Math.abs(p.left - a.left) < 0.4 * a.pitch), l = voiceLayout(same);
    for (const p of same) out.set(p, l);
    rest = rest.filter((p) => !same.includes(p));
  }
  return out;
}

// ---- the letters taken off it

// The least (or the most) of the values round each, r to every side.
function voiceSpread(v, w, h, r, most) {
  const a = new v.constructor(v.length);
  for (let y = 0, at = 0; y < h; y++, at += w) for (let x = 0; x < w; x++) {
    let s = v[at + x];
    for (let i = at + Math.max(0, x - r), e = at + Math.min(w - 1, x + r); i <= e; i++) if (most ? v[i] > s : v[i] < s) s = v[i];
    a[at + x] = s;
  }
  // (then down, a whole row with another)
  const b = a.slice();
  for (let y = 0, at = 0; y < h; y++, at += w) for (let j = Math.max(0, y - r), e = Math.min(h - 1, y + r); j <= e; j++) {
    for (let i = at, k = j * w; i < at + w; i++, k++) if (most ? a[k] > b[i] : a[k] < b[i]) b[i] = a[k];
  }
  return b;
}
// What of a picture (RGBA bytes) is written on it, a mark a pixel: letters are near white and thin, so they go where the picture is closed over by
// what is darker round them. zones: [[left, top, right, bottom, how much of the way to white a pixel is at least]]; u: the text's line distance in it.
function voiceLetters(d, w, h, zones, u) {
  const light = new Float32Array(w * h), r = Math.max(2, Math.round(0.085 * u)), out = new Uint8Array(w * h);
  for (let i = 0; i < light.length; i++) light[i] = 0.3 * d[4 * i] + 0.59 * d[4 * i + 1] + 0.11 * d[4 * i + 2];
  const back = voiceSpread(voiceSpread(light, w, h, r, false), w, h, r, true);
  for (const [a, b, c, e, least] of zones) {
    const mark = new Uint8Array(w * h);
    for (let y = Math.max(0, Math.round(b)); y < Math.min(h, Math.round(e)); y++) for (let x = Math.max(0, Math.round(a)); x < Math.min(w, Math.round(c)); x++) {
      const i = y * w + x;
      if (light[i] - back[i] > least * Math.max(20, 248 - back[i])) mark[i] = 1;
    }
    voiceSpread(mark, w, h, Math.max(1, Math.round(0.09 * u)), true).forEach((m, i) => { if (m) out[i] = 1; });         // (with the rim a film leaves round them)
  }
  return out;
}
// The square ring r round a pixel: how far each of its places is across (x) and down (y), and what it counts, 1 / its distance to the fourth.
// (Kept, and gone through without a function's call for each place: a picture out of a 1080p film took 0.36 s, and takes 0.15.)
const voiceHealRings = [];
function voiceHealRing(r) {
  if (!voiceHealRings[r]) {
    const x = [], y = [], put = (i, j) => { x.push(i); y.push(j); };
    for (let i = -r; i <= r; i++) { put(i, -r); put(i, r); }
    for (let i = 1 - r; i < r; i++) { put(-r, i); put(r, i); }
    voiceHealRings[r] = { x: Int32Array.from(x), y: Int32Array.from(y), by: Float64Array.from(x, (i, k) => 1 / (i * i + y[k] * y[k]) ** 2) };
  }
  return voiceHealRings[r];
}
// The marked pixels made anew out of the clear ones round them, ring by ring, out to a little over three times as far as the nearest clear one.
function voiceHeal(d, w, h, mark) {
  const was = d.slice();
  for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
    if (!mark[y * w + x]) continue;
    let all = 0, red = 0, green = 0, blue = 0, r0 = 0, r = 0;
    while (++r < Math.max(w, h) && (!r0 || r <= 3 * r0 + 3)) {
      const ring = voiceHealRing(r), rx = ring.x, ry = ring.y, n = rx.length;
      for (let k = 0; k < n; k++) {
        const px = x + rx[k], py = y + ry[k], i = py * w + px;
        if (px < 0 || py < 0 || px >= w || py >= h || mark[i]) continue;
        const by = ring.by[k];
        all += by;
        red += by * was[4 * i];
        green += by * was[4 * i + 1];
        blue += by * was[4 * i + 2];
      }
      if (!r0 && all) r0 = r;
    }
    if (all) d.set([red / all, green / all, blue / all], 4 * (y * w + x));
  }
}

// The picture on a page: a canvas, or null where the text is scrolled too far over it. pic: the film's picture, p: the page in it, l: its layout.
function voiceScene(pic, p, l) {
  const P = l.pitch, up = Math.max(0, (l.first - p.first) / P), pale = up > 0.1 ? VPAGE.pale * up : 0;
  const left = l.edge[0] + 1, wide = l.edge[1] - 1 - left, top = Math.max(0, Math.round(l.cross[1] - VPAGE.over * P)), foot = Math.min(l.first - VPAGE.foot * P, p.first - VPAGE.clear * P);
  if (pale > VPAGE.most || foot - top < 2 * P) return null;
  // (half a line more at its foot, for what the letters there are made anew of)
  const k = Math.min(1, VPAGE.wide / wide), u = P * k, w = Math.round(wide * k), h = Math.round((foot - top + 0.5 * P) * k), c = document.createElement('canvas');
  Object.assign(c, { width: w, height: h });
  const cx = c.getContext('2d', { willReadFrequently: true });
  cx.imageSmoothingQuality = 'high';
  cx.drawImage(pic, left, top, wide, h / k, 0, 0, w, h);
  const im = cx.getImageData(0, 0, w, h), X = (x) => (x - left) * k, Y = (y) => (y - top) * k;
  // The title's lines, and its area's over them, where they were read; else as if the title had two. (Both all the way across: an area's
  // name can be longer than any title.)
  const over = p.over.filter(([, t, , b]) => t > l.cross[1] + 0.5 * P && b < p.first - 3.3 * P), big = over.filter(([, t, , b]) => b - t > 0.42 * P), least = (list) => Math.min(...list.map((o) => o[1]));
  const small = over.filter((o) => !big.includes(o)), title = over.length ? Math.min(least(big), least(small) + VPAGE.area * P) : p.first - (VPAGE.title + VPAGE.line) * P;
  // (the area's line is small, and goes pale itself as the text is scrolled up)
  const text = X(p.left) - 0.2 * u;
  const mark = voiceLetters(im.data, w, h, [[text, Y(title) - 0.1 * u, w, Y(p.first - 3.4 * P), 0.2], [text, Y(title) - 0.78 * u, w, Y(title) - 0.1 * u, 0.12 * (1 - pale)]], u);
  // (the cross has a soft shadow: all of the place it stands on)
  const [x0, y0] = [X(l.cross[0]), Y(l.cross[1])], r = 0.36 * u;
  for (let y = Math.max(0, Math.floor(y0 - r)); y <= Math.min(h - 1, y0 + r); y++) for (let x = Math.max(0, Math.floor(x0 - r)); x <= Math.min(w - 1, x0 + r); x++) if (Math.hypot(x - x0, y - y0) <= r) mark[y * w + x] = 1;
  voiceHeal(im.data, w, h, mark);
  if (pale) for (let i = 0; i < im.data.length; i++) if (i % 4 < 3) im.data[i] = (im.data[i] - pale * p.ground[i % 4]) / (1 - pale);
  c.height = Math.round((foot - top) * k);            // (cut to its own height, which also empties it)
  cx.putImageData(im, 0, 0);
  return c;
}

// ---- all of them

// The pictures for these memories, [{id, r: the file, p: the part of it, null for all of it}], cut out and sent to the server for keep to
// put beside their sounds. One of which there is none (another kind of film, its page never seen) is added without.
async function voiceScenes(turn, jobs) {
  const pages = new Map(), films = new Map();          // films: file -> {all: how many memories, pages: those seen in it, none: memories without one}
  for (const { r } of jobs) films.set(r, { all: (films.get(r) || { all: 0 }).all + 1, pages: [], none: 0 });
  const said = { memories: jobs.length, films: films.size, looks: 0, pages: 0, laid: 0, cut: 0, sent: 0, error: '', why: '' };
  const note = (e) => { if (!said.error) Object.assign(said, { error: String(e && e.name), why: String(e && e.message) }); };
  // (an error is one picture's, as where the film is damaged there; but where the server cannot be reached, nothing more is tried)
  const quiet = async (fn) => { try { return await fn(); } catch (e) { note(e); if (e instanceof TypeError) throw e; return null; } };
  // The best of a memory's pages is the least scrolled one. (In its first second a film may still blend in from the memory before.)
  const better = (p, q) => (p.into >= 1) - (q.into >= 1) || p.first - q.first;
  try {
    voiceImportStep('Looking for their pictures', jobs.length);
    await voiceEachOpen(turn, jobs, async (m, j) => {
      const film = films.get(j.r), w = vimp.words.get(j.id);
      if (!film.pages.length && film.none >= VPAGE_FILM.none) return;
      // (all of a film is one memory's: it begins where someone first speaks)
      const from = j.p ? j.p.from : (voiceTalk(j.r.read.levels)[0] || [0])[0], to = j.p ? j.p.to : m.long;
      for (const t of [...VPAGE_AT.map((s) => from + s).filter((s) => s < to), ...(w && w.r === j.r && w.box ? [w.at] : [])]) {
        const p = await quiet(async () => {
          said.looks++;
          const pic = await m.picture(t);
          if (!pic) return null;
          const g = voiceGrey(pic), got = await voiceSend('page', vimp.n, { id: j.id, w: g.width, h: g.height, lang: j.r.lang || 'en' }, g.bytes);
          return got.ok && got.page ? { ...got.page, ...voiceGround(pic, got.page), id: j.id, t, into: t - from } : null;
        });
        if (!p) continue;
        film.pages.push(p);
        if (!pages.has(j) || better(p, pages.get(j)) > 0) pages.set(j, p);
        if (film.all >= VPAGE_FILM.few) break;            // (its film's other memories say what the layout is)
      }
      if (!pages.has(j)) film.none++;
    }, VOICE_READERS);
    const layouts = new Map([...films.values()].flatMap((f) => [...voiceLayouts(f.pages)])), found = jobs.filter((j) => layouts.get(pages.get(j)));
    Object.assign(said, { pages: pages.size, laid: found.length });
    if (!found.length) return;
    voiceImportStep('Cutting out their pictures', found.length);
    await voiceEachOpen(turn, found, (m, j) => quiet(async () => {
      const p = pages.get(j), pic = await m.picture(p.t), c = pic && voiceScene(pic, p, layouts.get(p)), blob = c && await new Promise((ok) => { c.toBlob(ok, 'image/jpeg', 0.88); });
      if (blob) { said.cut++; if ((await voiceSend('scene', vimp.n, { id: j.id }, blob)).ok) said.sent++; }
    }), VOICE_READERS);
  } catch (e) { note(e); throw e; } finally {
    // (for the app's log, as voiceImportHeard's: a report of a player's tells by it why there are none)
    if (turn === vimp.turn) postJSON('/api/voice/import/seen', said).catch(() => null);
  }
}
