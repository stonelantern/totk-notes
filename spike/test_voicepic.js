// Checks the picture of what a memory is about, as the page takes it out of a film (app/web/voicepic.js): where the official app's page stands
// in a film's pictures and how far its text is scrolled up, by what the film's pages have in common; then, in a real browser, hidden
// (gpukit.js; without one that part is not checked, and it says so), pages drawn here round a made-up picture: what comes out is
// compared with that picture itself, where the letters and the cross stood on it and everywhere else. The numbers these pages are drawn
// by are the measured ones of docs/RESEARCH.md "The picture of what a memory is about", kept here on their own.
//
//   node spike/test_voicepic.js        (spike/run_tests.py runs it with the others; the way through an import: test_voiceimport.js)
'use strict';
const fs = require('fs');
const path = require('path');
const { loadParts, check, done } = require('./jskit');
const { onCard } = require('./gpukit');

const NAMES = ['VPAGE', 'VPAGE_FILM', 'voiceGround', 'voiceMid', 'voiceLayout', 'voiceLayouts', 'voiceSpread', 'voiceLetters', 'voiceHealRings', 'voiceHealRing', 'voiceHeal', 'voiceScene'];
const page = loadParts(['voicepic.js'], NAMES), near = (a, b, by) => Math.abs(a - b) <= by;

// ---- where the page stands

// A page of a film at 720 lines: the text's edge at 498 and its lines 37.25 apart, the page from 477 to 803.
const P = 37.25, one = (id, up = 0, more = {}) => ({ id, left: 498, pitch: P, first: 313 - up * P, edge: [477, 803], cross: [498, 14.5, 0.87], titled: true, ...more });

function layouts() {
  const l = (list) => page.voiceLayout(list);
  let got = l([one('a'), one('b', 1.6), one('c'), one('d', 2.6)]);
  check('a film\'s pages: where they stand, and their text where it is not scrolled', got && got.first === 313 && got.left === 498 && got.pitch === P && got.edge.join() === '477,803' && got.cross.join() === '498,14.5', got);
  check('... where only two of a hundred stand unscrolled, it is not said to be so; four of them say it', l([...Array(98)].map((_, k) => one(`s${k}`, 1.6)).concat(one('a'), one('b'))).first === 313 - 1.6 * P && l([...Array(96)].map((_, k) => one(`s${k}`, 1.6)).concat(one('a'), one('b'), one('c'), one('d'))).first === 313);
  // (a text whose first four lines were not read begins lower than any does: alone, and then twice in 240)
  check('... one read four lines too low does not count, nor do two of many', l([one('a'), one('b'), one('c', -4)]).first === 313 && l([...Array(80)].map((_, k) => one(`s${k}`, k % 3 ? 1.6 : 0)).concat(one('x', -4), one('y', -4))).first === 313);
  check('... one memory at several moments: the lowest', l([one('a'), one('a', 1.6), one('a', 1.6), one('a', 1.6)]).first === 313);
  // (the other recording's page: 343 pixels wide, its lines 36 apart, its text at 332 and the cross at 21; and one of a tablet's shape, of which nothing is known)
  const other = (id, up) => one(id, 0, { left: 27, pitch: 36, first: 332 - 36 * up, edge: [7, 350], cross: [27, 21, 0.85] }), tablet = (id, up) => one(id, up, { edge: [477, 887] });
  const ups = [[one('a', 1.4)], [one('a', 0.4), one('b', 1.2), one('c', 2)], [other('a', 1.4)], [other('a', 3), other('b', 3)]].map((x) => l(x).first);
  check('... a few that are all scrolled up: how far, by how wide their page is', near(ups[0], 313, 2) && near(ups[1], 313, 2) && near(ups[2], 332, 2.5) && near(ups[3], 332, 2.5), ups);
  check('... not so for less than a quarter line, nor for a page of another shape, nor for ten of them: the lowest that some share', l([one('a', 0.2)]).first === 313 - 0.2 * P && l([tablet('a', 0.4), tablet('b', 1.2), tablet('c', 2)]).first === 313 - 0.4 * P
    && l([...Array(10)].map((_, k) => one(`s${k}`, 1.6))).first === 313 - 1.6 * P);

  const odd = (k) => ({ cross: [60 + 90 * k, 200 - 40 * k, 0.6], titled: false });
  got = l([one('a'), one('b'), one('c'), one('d', 0, odd(1)), one('e', 0, odd(2))]);
  check('the cross: where most of them have it', got && got.cross.join() === '498,14.5', got);
  check('... no cross that they share, and none that is surely one: not the official app\'s page', l([one('a', 0, odd(1)), one('b', 0, odd(2)), one('c', 0, odd(3)), one('d', 0, odd(4))]) === null && l([one('a', 0, { cross: null })]) === null);
  check('... shared by three of seven: neither; by three pictures of one memory: neither', l([1, 2, 3].map((k) => one(`a${k}`, 0, { cross: [498, 14.5, 0.6], titled: false })).concat([1, 2, 3, 4].map((k) => one(`b${k}`, 0, odd(k))))) === null
    && l([1, 2, 3].map(() => one('a', 0, { cross: [498, 14.5, 0.6], titled: false }))) === null && l([1, 2, 3].map((k) => one(`a${k}`, 0, { cross: [498, 14.5, 0.6], titled: false }))) !== null);
  // (a web page's sign over its text is at one place on all of its pages as well)
  const like = (...how) => l(how.map((x, k) => one(`c${k}`, 0, { cross: [498, 14.5, x], titled: false })));
  check('... shared, but not much like a cross on most of them: another kind of page; a few poor ones among good ones do no harm', like(0.45, 0.55, 0.5) === null && like(0.58, 0.58, 0.58, 0.58, 0.63) === null && like(0.41, 0.62, 0.64) !== null, [like(0.45, 0.55, 0.5), like(0.41, 0.62, 0.64)]);
  check('one page alone: where it is surely a cross, or a likely one beside its own title', l([one('a', 0, { titled: false })]) !== null && l([one('a', 0, { cross: [498, 14.5, 0.55] })]) !== null && l([one('a', 0, { cross: [498, 14.5, 0.55], titled: false })]) === null && l([one('a', 0, { cross: [498, 14.5, 0.45] })]) === null);
  const wide = (edge) => l([one('a', 0, { edge }), one('b', 0, { edge }), one('c', 0, { edge })]);
  check('a ground that goes on far beside the text, or ends within it: another kind of page', wide([300, 803]) === null && wide([0, 1280]) === null && wide([477, 660]) === null && wide([477, 1100]) === null && wide([474, 806]) !== null, wide([477, 660]));

  // Two recordings of different sizes in one film.
  const big = [1, 2, 3].map((k) => ({ ...one(`z${k}`, k === 1 ? 0 : 1.2), left: 700, pitch: 50, first: 420 - (k === 1 ? 0 : 60), edge: [672, 1109], cross: [700, 19.5, 0.8] })), all = [one('a'), big[0], one('b', 1), big[1], one('c'), big[2]], map = page.voiceLayouts(all);
  check('a film put together from two sizes: each page by its own', all.every((p) => map.get(p).pitch === p.pitch && map.get(p).left === p.left) && map.get(all[0]).first === 313 && map.get(big[0]).cross[0] === 700 && map.size === 6, [...map.values()]);
}

// The page's ground and edges, on a picture given as a colour for each of its places.
function ground() {
  const pic = (at, width = 1280) => ({ width, getContext: () => ({ getImageData: (x0, y0, w, h) => { const data = new Uint8ClampedArray(4 * w * h); for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) data.set([...at(x0 + x, y0 + y), 255], i); return { data }; } }) });
  const noise = (x, y) => ((x * 7919 + y * 104729) % 9) - 4, back = [92, 74, 58], paint = (x, y) => (x >= 477 && x < 803 ? back : [120 + (x % 50), 180, 190]).map((v) => v + noise(x, y));
  let got = page.voiceGround(pic(paint), one('a'));
  check('the ground over the text\'s first line, and where it ends on both sides', got.ground.every((v, k) => near(v, back[k], 1)) && got.edge.join() === '477,803', got);
  got = page.voiceGround(pic((x, y) => (x === 600 || x === 640 || x === 641 ? [250, 250, 250] : paint(x, y))), one('a'));
  check('... a speck on it is not its end', got.edge.join() === '477,803', got);
  got = page.voiceGround(pic((x, y) => (y < 290 ? [255, 255, 255] : y > 312 ? [0, 0, 0] : paint(x, y))), one('a'));
  check('... looked at only where nothing is written: over the first line, under what stands above', got.edge.join() === '477,803' && got.ground.every((v, k) => near(v, back[k], 1)), got);
  got = page.voiceGround(pic(() => back), one('a'));
  check('... a page as wide as the film: to its edges', got.edge.join() === '0,1280', got);
}

// A hole in a grainy picture that grows lighter to the right: made anew of many pixels round it. (Of the nearest ones alone their grain
// would come out as streaks: 12.8 off on the average, 5.4 so.)
function healing() {
  const W = 60, d = new Uint8ClampedArray(4 * W * W), mark = new Uint8Array(W * W), right = (x) => 60 + 2 * x, grain = (x, y) => (((x * 7919 + y * 104729 + x * y * 31) % 97) / 48 - 1) * 40;
  for (let y = 0; y < W; y++) for (let x = 0; x < W; x++) { const i = y * W + x, v = right(x) + grain(x, y); mark[i] = Math.hypot(x - 30, y - 30) <= 6 ? 1 : 0; d.set(mark[i] ? [255, 255, 255, 255] : [v, v, v, 255], 4 * i); }
  const was = d.slice(), off = [];
  page.voiceHeal(d, W, W, mark);
  mark.forEach((m, i) => { if (m) off.push(Math.abs(d[4 * i] - right(i % W))); });
  check('a hole in a grainy picture: of the many round it, and nothing else is touched', off.length === 113 && off.reduce((a, b) => a + b) / off.length < 7 && d.every((v, i) => mark[i >> 2] || v === was[i]), off.reduce((a, b) => a + b) / off.length);
}

// ---- pages drawn here

function inPage() {
  const P = 37.25, out = {};
  // What a memory is about, as a function of the place on it, 0 to 1 across: a sky, a hill with an edge, a bright round thing and a dark one.
  const scene = (cx, x, y, w) => {
    const g = cx.createLinearGradient(0, y, 0, y + 0.5 * w);
    g.addColorStop(0, 'rgb(96, 142, 190)'); g.addColorStop(1, 'rgb(150, 160, 120)');
    cx.fillStyle = g; cx.fillRect(x, y, w, 0.62 * w);
    cx.fillStyle = 'rgb(70, 96, 52)'; cx.beginPath(); cx.moveTo(x, y + 0.36 * w); cx.lineTo(x + 0.45 * w, y + 0.2 * w); cx.lineTo(x + w, y + 0.4 * w); cx.lineTo(x + w, y + 0.62 * w); cx.lineTo(x, y + 0.62 * w); cx.fill();
    for (const [a, b, r, c] of [[0.72, 0.14, 0.05, 'rgb(240, 236, 214)'], [0.5, 0.3, 0.07, 'rgb(52, 40, 36)'], [0.85, 0.36, 0.04, 'rgb(176, 60, 44)']]) { cx.fillStyle = c; cx.beginPath(); cx.arc(x + a * w, y + b * w, r * w, 0, 7); cx.fill(); }
  };
  // A page: `up` lines scrolled; its title's lines and its area's name; z: how large the film is; read: whether they were read, or how many of
  // them, from the title's first line on, were not; down: how far below the film's top it begins, under something bright.
  const make = ({ up = 0, title = ['A Made-Up', 'Title of It'], area = 'Somewhere', z = 1, read = true, cross = true, down = 0 }) => {
    const c = document.createElement('canvas'), W = Math.round(1280 * z), H = Math.round(720 * z), u = P * z, back = [92, 74, 58], x0 = Math.round(477 * z), x1 = Math.round(803 * z), left = 498 * z, first = (313 + down) * z, mid = (14.5 + down) * z;
    c.width = W; c.height = H;
    const cx = c.getContext('2d'), all = document.createElement('canvas'), over = [];
    cx.fillStyle = 'rgb(150, 200, 205)'; cx.fillRect(0, 0, W, H);
    cx.fillStyle = `rgb(${back})`; cx.fillRect(x0, 0, x1 - x0, H);
    // (the picture whole down to 4.9 lines above the text, gone at 3.75; it gives 0.2287 of itself to the ground for each line scrolled)
    all.width = W; all.height = H;
    const ax = all.getContext('2d');
    scene(ax, x0, down * z, x1 - x0);
    ax.globalCompositeOperation = 'destination-in';
    const f = ax.createLinearGradient(0, first - 4.9 * u, 0, first - 3.75 * u);
    f.addColorStop(0, 'rgba(0, 0, 0, 1)'); f.addColorStop(1, 'rgba(0, 0, 0, 0)');
    ax.fillStyle = f; ax.fillRect(0, 0, W, H);
    cx.globalAlpha = Math.max(0, 1 - 0.2287 * up); cx.drawImage(all, 0, 0); cx.globalAlpha = 1;
    cx.fillStyle = 'rgb(255, 255, 255)'; cx.fillRect(0, 0, W, down * z);
    // Its letters: each line's top where it was measured, 0.71 lines apart, 4.35 over the text's first line for the last of them.
    const now = first - up * u, write = (s, size, top) => { cx.font = `${size}px 'Segoe UI', sans-serif`; cx.fillStyle = 'rgb(255, 255, 250)'; const m = cx.measureText(s), y = top + m.actualBoundingBoxAscent; cx.shadowColor = 'rgba(0, 0, 0, .5)'; cx.shadowBlur = 0.06 * u; cx.fillText(s, left, y); cx.shadowBlur = 0; over.push([left, top, left + m.width, y + m.actualBoundingBoxDescent]); };
    title.forEach((s, k) => write(s, 0.68 * u, now - (4.35 + 0.71 * (title.length - 1 - k)) * u));
    write(area, 0.38 * u, now - (4.35 + 0.71 * (title.length - 1) + 0.51) * u);
    ['What is said of it', 'goes on in a second line', 'and ends in a third'].forEach((s, k) => { cx.font = `${0.56 * u}px 'Segoe UI', sans-serif`; cx.fillText(s, left, now + k * u + 0.45 * u); });
    if (cross) { cx.strokeStyle = 'rgb(250, 250, 250)'; cx.lineWidth = 0.065 * u; cx.beginPath(); for (const s of [-1, 1]) { cx.moveTo(left - 0.19 * u, mid - 0.19 * s * u); cx.lineTo(left + 0.19 * u, mid + 0.19 * s * u); } cx.stroke(); }
    const p = { id: 'a', left, pitch: u, first: now, cross: [left, mid, 0.9], over: read ? over.slice(read === true ? 0 : read) : [], titled: true };
    return { c, p: { ...p, ...voiceGround(c, p) }, first, u, x0, x1, mid, top: down * z, letters: over };
  };
  const want = ({ x0, x1 }, w, h) => { const c = document.createElement('canvas'); c.width = w; c.height = h; scene(c.getContext('2d'), -1 * w / (x1 - x0 - 2), 0, w * (x1 - x0) / (x1 - x0 - 2)); return c.getContext('2d').getImageData(0, 0, w, h).data; };
  const look = (o) => {
    const m = make(o), l = { left: m.p.left, pitch: m.u, edge: m.p.edge, first: m.first, cross: m.p.cross.slice(0, 2) }, c = voiceScene(m.c, m.p, l);
    if (!c) return null;
    const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data, q = want(m, c.width, c.height), k = c.width / (m.x1 - m.x0 - 2), r = { w: c.width, h: c.height, foot: c.height / k, edge: m.p.edge, on: [0, 0, 0], off: [0, 0, 0], at: [] };
    // (on: where a letter or the cross stood, and two pixels round it)
    const boxes = [...m.letters, ...(o.cross === false ? [] : [[m.p.left - 0.2 * m.u, m.mid - 0.2 * m.u, m.p.left + 0.2 * m.u, m.mid + 0.2 * m.u]])].map(([a, b, e, f]) => [(a - m.x0 - 1) * k - 2, (b - m.top) * k - 2, (e - m.x0 - 1) * k + 2, (f - m.top) * k + 2]);
    for (let y = 0; y < c.height; y++) for (let x = 0; x < c.width; x++) {
      const i = 4 * (y * c.width + x), e = Math.max(...[0, 1, 2].map((n) => Math.abs(d[i + n] - q[i + n]))), g = boxes.some(([a, b, e2, f]) => x >= a && x <= e2 && y >= b && y <= f) ? r.on : r.off;
      g[0] += e; g[1]++; g[2] = Math.max(g[2], e);
      if (e > 60) r.at.push([x, y, e]);
    }
    return { ...r, on: [r.on[0] / Math.max(1, r.on[1]), r.on[1], r.on[2]], off: [r.off[0] / r.off[1], r.off[1], r.off[2]], at: r.at.length, seen: r.at.slice(0, 5) };
  };
  out.still = look({});
  out.one = look({ title: ['Short'] });
  out.three = look({ title: ['A Title', 'of Three', 'Lines'] });
  out.unread = look({ read: false });
  out.half = look({ read: 1 });
  out.name = look({ read: 2 });
  out.lower = look({ down: 60 });
  out.long = look({ area: 'Part Nine - Something Very Long to Say' });
  out.up = look({ up: 1.6 });
  out.upper = look({ up: 2.6 });
  out.gone = look({ up: 3.2 });
  out.big = look({ z: 2 });
  out.small = look({ z: 0.67 });
  // What there is of it without its being taken out: the same page, compared as it is.
  const heal = voiceHeal;
  voiceHeal = () => {}; out.plain = look({}); voiceHeal = heal;
  const pale = VPAGE.pale;
  VPAGE.pale = 1e-9; out.paled = look({ up: 1.6 }); VPAGE.pale = pale;
  return out;
}

async function drawn() {
  const code = fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'voicepic.js'), 'utf8').replace(`'use strict';`, ''), r = await onCard(code, inPage, 60), f = (x) => x && [`${x.w}x${x.h}`, 'on', x.on.map((v) => +v.toFixed(1)), 'off', x.off.map((v) => +v.toFixed(1)), 'far', x.at];
  if (r.threw) { check('the drawn pages', false, r.threw); return; }
  // (its height: from the top down to 4.6 lines above the text: 313 - 171.35 = 141.65 of the 324 pixels it is wide)
  check('a page not scrolled: the picture alone, as wide as the page and down to where it begins to fade', r.still.w === 324 && near(r.still.h, 142, 1), f(r.still));
  check('... as it is, where nothing was written; where the letters and the cross stood, made like what is round them', r.still.off[0] < 1.5 && r.still.on[0] < 5 && r.still.at < 90, f(r.still));
  check('... (with the letters left on it, it is far from that)', r.plain.on[0] > 25 && r.plain.at > 900, f(r.plain));
  for (const k of ['one', 'three', 'unread', 'half', 'name', 'long', 'lower']) check(`... ${{ one: 'a title of one line', three: 'of three', unread: 'one that was not read', half: 'one whose first line was not', name: 'only its area\'s name was', long: 'an area\'s name as long as the page is wide', lower: 'a page that begins lower in the film: nothing of what is over it' }[k]}`, r[k].on[0] < 8 && r[k].off[0] < 2 && r[k].at < 250, f(r[k]));
  check('scrolled up: paler for it on the page, and brought back', r.up && r.up.off[0] < 2.5 && r.up.on[0] < 9 && r.paled.off[0] > 12, [f(r.up), f(r.paled)]);
  check('... not so far down, as the player\'s line stands higher', near(r.up.h, 313 - 1.6 * 37.25 - 3.45 * 37.25, 1.5) && near(r.upper.h, 313 - 2.6 * 37.25 - 3.45 * 37.25, 1.5), [r.up.h, r.upper.h]);
  check('... farther than most of it: no picture', r.gone === null, f(r.gone));
  check('a film of twice the size: no wider than it is ever shown; a small one: as it is', r.big.w === 600 && r.big.off[0] < 1.5 && r.big.on[0] < 5 && near(r.small.w, 217, 1) && r.small.off[0] < 3 && r.small.on[0] < 8, [f(r.big), f(r.small)]);
  check('the page\'s edges in all of them', [r.still, r.up, r.big].every((x, k) => near(x.edge[0], 477 * [1, 1, 2][k], 1) && near(x.edge[1], 803 * [1, 1, 2][k], 1)), [r.still.edge, r.up.edge, r.big.edge]);
}

layouts();
ground();
healing();
drawn().then(done);
