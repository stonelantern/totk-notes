// Checks how the page loads a map tile (web/tiles.js tileAt, evictTiles): asked for once, asked for again after a pause when it
// could not be had, three times in all, and never once it was let go. One failed request used to leave its square unsharp until the
// app was started again (2026-12-25). tiles.js runs whole on a clock and pictures made up here; then its own code in a hidden
// browser (gpukit.js; without one that part is not checked, and it says so), as only a browser can say that it asks again for an
// address that has just failed.
//
//   node spike/test_tileload.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const { check, done, loadPage } = require('./jskit');
const { onCard } = require('./gpukit');

// A window with tiles.js in it. `answers`: what each request gets, in order ('ok', or 'no' for one that fails), and the last one
// again for every later one. until(s) runs the clock on to `s` seconds.
function page(answers) {
  const asked = [], later = [];
  let now = 0, drawn = 0;
  const setTimeout = (fn, ms) => later.push({ at: now + ms / 1000, fn });
  class Image {
    constructor() { this.naturalWidth = this.naturalHeight = 0; }
    set src(url) {
      if (!url) { setTimeout(() => this.onerror && this.onerror(), 0); return; }       // (as a browser: an empty address is an error)
      const what = answers[Math.min(asked.length, answers.length - 1)];
      asked.push([now, url]);
      setTimeout(() => {
        if (what === 'ok') { this.naturalWidth = this.naturalHeight = 100; if (this.onload) this.onload(); }
        else if (this.onerror) this.onerror();
      }, 10);
    }
    decode() { return Promise.resolve(); }
  }
  const run = loadPage(['tiles.js'], { Image, setTimeout, state: { tileVariants: null }, draw: () => { drawn++; }, GLR: { release() {} } });
  const until = async (s) => {
    for (;;) {
      await new Promise((ok) => setImmediate(ok));          // (what the last answer set going: onload waits for its decode)
      later.sort((a, b) => a.at - b.at);
      if (!later.length || later[0].at > s + 1e-9) break;
      const e = later.shift();
      now = Math.max(now, e.at);
      e.fn();
    }
    now = s;
  };
  return { run, until, asked, drawn: () => drawn };
}

// Runs in the hidden browser: the page's own tileAt, for a tile whose first request the check answers with an error.
async function inPage() {
  const t = tileAt('surface/3/00-00|'), t0 = performance.now();
  while (!t.ok && performance.now() - t0 < 8000) await new Promise((ok) => setTimeout(ok, 20));
  return { ok: t.ok, w: t.img.naturalWidth, after: performance.now() - t0 };
}

// A PNG of w x h grey pixels.
function png(w, h) {
  const chunk = (type, body) => {
    const b = Buffer.concat([Buffer.from(type), body]), n = Buffer.alloc(4), c = Buffer.alloc(4);
    n.writeUInt32BE(body.length); c.writeUInt32BE(zlib.crc32(b));
    return Buffer.concat([n, b, c]);
  };
  const head = Buffer.alloc(13);
  head.writeUInt32BE(w, 0); head.writeUInt32BE(h, 4); head[8] = 8;           // (8 bits a pixel, grey)
  return Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk('IHDR', head), chunk('IDAT', zlib.deflateSync(Buffer.alloc((w + 1) * h, 100))), chunk('IEND', Buffer.alloc(0))]);
}

(async () => {
  const KEY = 'surface/3/04-05|TT_A', URL_ = '/tiles/surface/3/04-05.png?v=TT_A';
  let p = page(['ok']), t = p.run(`tileAt('${KEY}')`);
  await p.until(0.005);
  check('a tile is asked for by its layer, zoom, place and variant', p.asked.length === 1 && p.asked[0][1] === URL_ && !t.ok, p.asked);
  await p.until(60);
  check('...and is there once it has come, drawn, and never asked for again', t.ok && p.drawn() === 1 && p.asked.length === 1 && p.run(`tileAt('${KEY}')`) === t, [t.ok, p.drawn(), p.asked]);

  p = page(['no', 'ok']); t = p.run(`tileAt('${KEY}')`);
  await p.until(0.9);
  check('one that could not be had is not asked for again at once', p.asked.length === 1 && !t.ok, p.asked);
  await p.until(60);
  check('...but after a second, at the same address', p.asked.length === 2 && Math.abs(p.asked[1][0] - 1.01) < 0.05 && p.asked[1][1] === URL_, p.asked);
  check('...and is there then as any other, its size counted once', t.ok && p.drawn() === 1 && Math.abs(p.run('tileBytes') - 100 * 100 * 4 * 4 / 3) < 1, [t.ok, p.drawn(), p.run('tileBytes')]);

  p = page(['no']); t = p.run(`tileAt('${KEY}')`);
  await p.until(600);
  check('one that never comes is asked for three times in all', p.asked.length === 3 && !t.ok && p.drawn() === 0, p.asked);

  // Let go while it waits to be asked for again: a second tile, larger than all that may be kept, is what makes room.
  const letGo = async (answers) => {
    const q = page(answers), old = q.run(`tileAt('${KEY.replace('/3/', '/1/')}')`);
    await q.until(0.5);
    q.run('tileFrame++; tileBytes = 1e12; evictTiles(); tileBytes = 0;');
    return { q, old };
  };
  let g = await letGo(['no', 'ok']);
  await g.q.until(600);
  check('one let go meanwhile is not asked for again', g.q.asked.length === 1 && !g.old.ok && g.q.run('tileCache.size') === 0, g.q.asked);
  g = await letGo(['no', 'no', 'ok']);
  const anew = g.q.run(`tileAt('${KEY.replace('/3/', '/1/')}')`);
  await g.q.until(600);
  check('...and asked for anew it is a tile of its own, with a pause of its own', anew !== g.old && anew.ok && !g.old.ok && g.q.asked.length === 3
        && Math.abs(g.q.asked[2][0] - g.q.asked[1][0] - 1.01) < 0.05, g.q.asked);

  // In a browser: the first request for the tile gets an error (this kit answers one it has no file for with 404).
  let times = 0;
  const files = { get 'tiles/surface/3/00-00.png'() { return ++times === 1 ? undefined : ['image/png', png(30, 30)]; } };
  const code = `var state = {}, GLR = { release() {} }, draw = () => {};\n${fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'tiles.js'), 'utf8')}`;
  const r = await onCard(code, inPage, 30, 1, files);
  check('in a browser: a tile whose first request failed comes with its second', !r.threw && r.ok && r.w === 30 && times === 2 && r.after > 900, [r, times]);
  done();
})();
