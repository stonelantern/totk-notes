// Draws the map's cells on a real graphics card (gl.js mapTexture, mapReading, mapCell, mapCover) and compares them with
// the same picture drawn whole: a map cut into cells must look as if it were not. gl.js runs alone, with made-up pictures,
// in a hidden Chrome or Edge with an empty profile of its own (removed after); on a computer with neither it says so and
// checks nothing.
//
//   node spike/test_tilesgpu.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { check, done } = require('./jskit');

const env = process.env, under = (root, p) => root && path.join(root, p);
const exe = [under(env.ProgramFiles, 'Google/Chrome/Application/chrome.exe'), under(env['ProgramFiles(x86)'], 'Google/Chrome/Application/chrome.exe'),
             under(env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe'), under(env['ProgramFiles(x86)'], 'Microsoft/Edge/Application/msedge.exe'),
             under(env.ProgramFiles, 'Microsoft/Edge/Application/msedge.exe')].find((p) => p && fs.existsSync(p));
if (!exe || typeof WebSocket === 'undefined') {
  console.log(`not checked: no ${exe ? 'WebSocket in this node' : 'Chrome or Edge on this computer'}`);
  process.exit(0);
}

// Runs in the page. Colours are 0 to 255 as the screen gets them; a difference is the largest of the three channels'.
async function inPage() {
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  if (!GLR.init(canvas)) return { none: String(GLR.failure) };
  const W = 360, H = 240, gl = canvas.getContext('webgl2');
  const frame = (f) => {
    GLR.begin(W, H, 1, [0, 0, 0]); f(); GLR.end();
    const px = new Uint8Array(W * H * 4); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, px); return px;
  };
  const most = (A, B) => { let m = 0; for (let i = 0; i < A.length; i++) if (i % 4 < 3) m = Math.max(m, Math.abs(A[i] - B[i])); return m; };
  const make = (w, h, paint) => { const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'); paint(g); return c; };
  // Four cells of n texels a side meeting near the middle of the screen, `per` texels a pixel, and the picture whole.
  const both = (P, n, per, dx, dy) => {
    const at = (x, y) => make(n, n, (g) => g.drawImage(P, -x * n, -y * n)), size = n / per;
    const four = [at(0, 0), at(1, 0), at(0, 1), at(1, 1)], whole = GLR.mapTexture(P);
    const xs = [W / 2 + dx - size, W / 2 + dx, W / 2 + dx + size], ys = [H / 2 + dy - size, H / 2 + dy, H / 2 + dy + size];
    // (each put on the card between the others' drawing, as tiles come in on the map)
    const cut = frame(() => { GLR.mapBegin();
      four.forEach((c, k) => GLR.mapCell(GLR.mapTexture(c), xs[k & 1], ys[k >> 1], xs[(k & 1) + 1], ys[(k >> 1) + 1], GLR.mapReading(n, per), [k & 1 ? 0 : 1, k >> 1 ? 0 : 1, k & 1, k >> 1], null)); GLR.mapEnd([0, 0, 0]); });
    const one = frame(() => { GLR.mapBegin(); GLR.mapCell(whole, xs[0], ys[0], xs[2], ys[2], GLR.mapReading(2 * n, per), [1, 1, 1, 1], null); GLR.mapEnd([0, 0, 0]); });
    return most(cut, one);
  };
  // The whole picture as the map reads it, against the card's own reading of it between its smaller levels.
  const own = (P, n, per, dx, dy) => {
    const size = 2 * n / per, x = W / 2 + dx - size / 2, y = H / 2 + dy - size / 2;
    const a = frame(() => { GLR.mapBegin(); GLR.mapCell(GLR.mapTexture(P), x, y, x + size, y + size, GLR.mapReading(2 * n, per), [1, 1, 1, 1], null); GLR.mapEnd([0, 0, 0]); });
    return most(a, frame(() => GLR.picture(GLR.pictureTexture(make(2 * n, 2 * n, (g) => g.drawImage(P, 0, 0))), x, y, size, size)));
  };
  const over = (P, n, both) => { let m = 0; for (const per of [0.34, 0.8, 1, 1.4, 2, 2.9, 3.6]) for (let k = 0; k < 4; k++) m = Math.max(m, both(P, n, per, k * 0.27 + 0.05, k * 0.61 % 1)); return m; };
  let seed = 7; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  // a busy picture: patches and thin lines, as the map's, not down to black (where one step of a texture's own rounding is
  // 9 levels on screen); and a soft one, on which only a border would show
  const busy = make(240, 240, (g) => { g.fillStyle = '#999'; g.fillRect(0, 0, 240, 240); for (let i = 0; i < 900; i++) { g.fillStyle = `rgb(${90 + rnd() * 160 | 0},${90 + rnd() * 160 | 0},${90 + rnd() * 160 | 0})`; g.fillRect(rnd() * 240 | 0, rnd() * 240 | 0, 1 + rnd() * 9 | 0, 1 + rnd() * 9 | 0); } });
  const soft = make(150, 150, (g) => { for (let y = 0; y < 150; y++) for (let x = 0; x < 150; x++) { g.fillStyle = `rgb(${150 + 80 * Math.sin(x / 25) | 0},${150 + 80 * Math.sin(y / 30) | 0},${150 + 80 * Math.sin((x + y) / 35) | 0})`; g.fillRect(x, y, 1, 1); } });
  const out = { even: over(busy, 120, both), odd: over(soft, 75, both), card: over(busy, 120, own) };
  // One colour everywhere, one cell showing a part of a coarser picture whose other parts are another colour.
  const flat = (w) => make(w, w, (g) => { g.fillStyle = 'rgb(180, 120, 60)'; g.fillRect(0, 0, w, w); });
  const coarse = make(40, 40, (g) => { g.fillStyle = 'rgb(20, 200, 240)'; g.fillRect(0, 0, 40, 40); g.fillStyle = 'rgb(180, 120, 60)'; g.fillRect(20, 10, 10, 10); });
  out.flat = 0;
  for (const per of [0.5, 1, 1.7, 3]) {
    const n = 100, size = n / per, read = GLR.mapReading(n, per), e = GLR.mapTexture(flat(n)), c = GLR.mapTexture(coarse), xs = [180.3 - size, 180.3, 180.3 + size], ys = [120.7 - size, 120.7, 120.7 + size];
    const px = frame(() => { GLR.mapBegin();
      for (let k = 0; k < 4; k++) GLR.mapCell(k === 3 ? c : e, xs[k & 1], ys[k >> 1], xs[(k & 1) + 1], ys[(k >> 1) + 1], read, [k & 1 ? 0 : 1, k >> 1 ? 0 : 1, k & 1, k >> 1], k === 3 ? [0.5, 0.25, 0.25] : null); GLR.mapEnd([0, 0, 0]); });
    // (the stand-in smooths its part with what lies round it, so its cell is looked at only a texel of its own in)
    const own = 0.5 * size / 10 + 1.5;
    for (let y = Math.ceil(ys[0]) + 1; y < ys[2] - 1; y++) for (let x = Math.ceil(xs[0]) + 1; x < xs[2] - 1; x++) {
      if (x < 0 || y < 0 || x >= W || y >= H || (x > xs[1] - 2 && y > ys[1] - 2 && (x < xs[1] + own || y < ys[1] + own || x > xs[2] - own || y > ys[2] - own))) continue;
      const i = 4 * ((H - 1 - y) * W + x); out.flat = Math.max(out.flat, Math.abs(px[i] - 180), Math.abs(px[i + 1] - 120), Math.abs(px[i + 2] - 60));
    }
  }
  // Black and white stripes a texel wide on an odd size, drawn at half size: an even grey if each counts for its share.
  const stripes = GLR.mapTexture(make(375, 375, (g) => { g.fillStyle = '#000'; g.fillRect(0, 0, 375, 375); g.fillStyle = '#fff'; for (let x = 0; x < 375; x += 2) g.fillRect(x, 0, 1, 375); }));
  const px = frame(() => { GLR.mapBegin(); GLR.mapCell(stripes, 80, 20, 267.5, 207.5, GLR.mapReading(375, 2), [1, 1, 1, 1], null); GLR.mapEnd([0, 0, 0]); });
  const row = []; for (let x = 84; x < 263; x++) row.push(px[4 * (120 * W + x)]);
  out.stripes = [Math.min(...row), Math.max(...row)];
  // Three cells, a texel 4 pixels wide, and nothing at all for the fourth: along its borders its share is the ground given
  // (here their own colour).
  const lin = (v) => ((v / 255 + 0.055) / 1.055) ** 2.4, one = GLR.mapTexture(flat(100));
  const three = frame(() => { GLR.mapBegin();
    for (let k = 0; k < 3; k++) GLR.mapCell(one, 180.4 - 400 * (1 - (k & 1)), 120.3 - 400 * (1 - (k >> 1)), 180.4 + 400 * (k & 1), 120.3 + 400 * (k >> 1), GLR.mapReading(100, 0.25), [k & 1 ? 0 : 1, k >> 1 ? 0 : 1, k & 1, k >> 1], null);
    GLR.mapEnd([lin(180), lin(120), lin(60)]); });
  out.bare = 0;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (x < 179 || y < 119) { const i = 4 * ((H - 1 - y) * W + x); out.bare = Math.max(out.bare, Math.abs(three[i] - 180), Math.abs(three[i + 1] - 120), Math.abs(three[i + 2] - 60)); }
  // Four cells of one bright colour: a border's pixels, added up from parts, as bright as the insides, blue too.
  const pale = GLR.mapTexture(make(100, 100, (g) => { g.fillStyle = 'rgb(236, 241, 250)'; g.fillRect(0, 0, 100, 100); }));
  out.pale = 0;
  for (let q = 0; q < 6; q++) {
    const px = frame(() => { GLR.mapBegin(); for (let k = 0; k < 4; k++) GLR.mapCell(pale, 180.1 + q * 0.15 - 400 * (1 - (k & 1)), 120.2 - 400 * (1 - (k >> 1)), 180.1 + q * 0.15 + 400 * (k & 1), 120.2 + 400 * (k >> 1), GLR.mapReading(100, 0.25), [k & 1 ? 0 : 1, k >> 1 ? 0 : 1, k & 1, k >> 1], null); GLR.mapEnd([0, 0, 0]); });
    for (let i = 0; i < px.length; i++) if (i % 4 < 3) out.pale = Math.max(out.pale, Math.abs(px[i] - px[i % 4]));
  }
  // Two see-through covers side by side, each with 8 pixels of what lies past its edges, and both as one, over white.
  const S = 100, M = 8, veil = make(2 * S + 2 * M, S + 2 * M, (g) => { for (let x = 0; x < 2 * S + 2 * M; x += 4) { g.fillStyle = `rgba(${x},40,90,${0.2 + 0.6 * ((x * 7) % 11) / 11})`; g.fillRect(x, 0, 4, S + 2 * M); } });
  const half = (k) => GLR.pictureTexture(make(S + 2 * M, S + 2 * M, (g) => g.drawImage(veil, -k * S, 0))), whole = GLR.pictureTexture(veil), sides = [half(0), half(1)], white = GLR.pictureTexture(make(4, 4, (g) => { g.fillStyle = '#fff'; g.fillRect(0, 0, 4, 4); }));
  out.cover = 0;
  for (const z of [0.7, 1, 1.6]) for (let k = 0; k < 4; k++) {
    const x = 180 + k * 0.29 + 0.03, y = 20.4, m = M / (S + 2 * M), under = () => GLR.picture(white, 0, 0, W, H);
    const two = frame(() => { under(); GLR.mapCover(sides[0], x - S * z, y, x, y + S * z, m); GLR.mapCover(sides[1], x, y, x + S * z, y + S * z, m); });
    // (the joined one is cut from a picture of another shape: its own margins, side to side and top to bottom, differ)
    const one = frame(() => { under(); GLR.picture(whole, x - S * z, y, 2 * S * z, S * z, { uv: [M / (2 * S + 2 * M), m, 1 - M / (2 * S + 2 * M), m, M / (2 * S + 2 * M), 1 - m, 1 - M / (2 * S + 2 * M), 1 - m] }); });
    out.cover = Math.max(out.cover, most(two, one));
  }
  while (gl.getError()) out.error = true;
  return out;
}

(async () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'totknotes-test-gpu-'));
  const browser = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run', '--no-default-browser-check', '--disable-extensions',
                              '--disable-sync', '--disable-background-networking', '--disable-component-update', '--force-device-scale-factor=1', 'about:blank'], { stdio: 'ignore' });
  const nap = (ms) => new Promise((r) => setTimeout(r, ms));
  // (a page that never answers must not leave the browser running)
  const late = setTimeout(() => { browser.kill(); check('the browser answers within 40 seconds', false); done(); }, 40000);
  let r = null, ws = null, n = 0;
  const waits = new Map(), send = (method, params = {}) => new Promise((ok) => { waits.set(++n, ok); ws.send(JSON.stringify({ id: n, method, params })); });
  try {
    let port = 0;
    for (let i = 0; i < 200 && !port; i++) { await nap(50); try { port = +fs.readFileSync(path.join(dir, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch (e) { /* not up yet */ } }
    let page = null;
    for (let i = 0; i < 100 && !page; i++) { try { page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((p) => p.type === 'page'); } catch (e) { /* not up yet */ } if (!page) await nap(50); }
    ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('no connection to the browser')); });
    ws.onmessage = (m) => { const d = JSON.parse(m.data); if (waits.has(d.id)) { waits.get(d.id)(d.result); waits.delete(d.id); } };
    const src = await send('Runtime.evaluate', { expression: fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'gl.js'), 'utf8') });
    if (src.exceptionDetails) throw new Error(`gl.js: ${src.exceptionDetails.exception.description}`);
    const got = await send('Runtime.evaluate', { expression: `(${inPage})()`, awaitPromise: true, returnByValue: true });
    r = got.exceptionDetails ? { threw: got.exceptionDetails.exception.description } : got.result.value;
  } catch (e) { r = { threw: String(e) }; }
  if (ws && ws.readyState === 1) { send('Browser.close'); await nap(300); }
  browser.kill();
  for (let i = 0; i < 40; i++) { try { fs.rmSync(dir, { recursive: true, force: true }); break; } catch (e) { await nap(100); } }
  clearTimeout(late);
  if (r.none && r.none.startsWith('no WebGL2 context')) { console.log(`not checked: ${r.none}`); process.exit(0); }
  if (!check('the map\'s drawing starts (its shaders compile)', !r.none, r.none)) done();
  if (!check('the page ran it', !r.threw, r.threw)) done();
  check('no graphics error', !r.error);
  check('cut into cells, a busy picture is drawn as it is whole (every zoom, any fraction of a pixel)', r.even <= 4, r.even);
  check('... and one of an odd size, whose smaller levels do not divide evenly', r.odd <= 3, r.odd);
  check('the smaller levels it is read between, and how much of each, are the card\'s own', r.card <= 8, r.card);
  check('the cells\' shares add up to one, a coarser picture standing in for one of them too', r.flat <= 2, r.flat);
  check('fine stripes on an odd size, drawn at half size, come out an even grey', r.stripes && r.stripes[1] - r.stripes[0] <= 4, r.stripes);
  check('beside a cell with no picture at all, the map\'s ground has its share', r.bare <= 2, r.bare);
  // (2 of 255: one step of the blue of the map's own target there)
  check('a border of bright ground is as bright as the ground, blue too', r.pale <= 2, r.pale);
  check('two covers meet as one', r.cover <= 2, r.cover);
  done();
})();
