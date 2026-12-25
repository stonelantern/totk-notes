// Is the map's canvas exactly as many screen pixels as its place on the screen (view.js measureView, mapgl.js renderGL, gl.js
// resize)? If not, the browser stretches the whole map to fit, and its finest detail goes soft. First the arithmetic, that the
// whole page takes the map's size from the one place that measures it, and that the map is drawn again when that changes; then
// the page's own code and style in hidden browsers at four scalings of the screen (gpukit.js; without one this part is not
// checked, and it says so): a picture of single pixels drawn over the map must be on the screen as it was drawn.
//
//   node spike/test_mapsize.js              (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, loadParts, cutParts } = require('./jskit');
const { onCard } = require('./gpukit');

const WEB = path.join(__dirname, '..', 'app', 'web'), read = (f) => fs.readFileSync(path.join(WEB, f), 'utf8');
let sound = true;                         // (onCard ends the check, passed, where there is no browser: not after a failure here)
const say = (...a) => { sound = check(...a) && sound; };

// ---- the arithmetic. The browser gives the canvas's place in CSS pixels: exactly, or in whole 60ths or 64ths of one.
const box = { width: 0, height: 0 };
const canvas = { getBoundingClientRect: () => box, get clientWidth() { return Math.round(box.width); }, get clientHeight() { return Math.round(box.height); } };
{
  const V = loadParts(['view.js'], ['mapView', 'measureView'], { canvas, devicePixelRatio: 1 }), off = [];
  for (const ratio of [1, 1.1, 1.25, 1.35, 1.5, 1.65, 1.75, 2, 2.25, 2.5, 3, 4]) {
    for (const given of [(v) => v, Math.fround, (v) => Math.floor(v * 64) / 64, (v) => Math.round(v * 60) / 60]) {
      for (let w = 300; w < 4000; w += 1) {
        const h = 4300 - w;
        V.devicePixelRatio = ratio; box.width = given(w / ratio); box.height = given(h / ratio);
        V.measureView();
        if (Math.abs(V.mapView.w * ratio - w) > 1e-6 || Math.abs(V.mapView.h * ratio - h) > 1e-6) off.push([ratio, w, h, V.mapView.w * ratio, V.mapView.h * ratio]);
      }
    }
  }
  say('the map\'s size is a whole number of screen pixels, those of its place (12 scalings, 3,700 sizes)', !off.length, off.slice(0, 3));
}
{
  const at = [];
  for (const f of fs.readdirSync(WEB).filter((n) => n.endsWith('.js'))) {
    read(f).split('\n').forEach((line, i) => { if (/\bcanvas\.(client|offset|scroll)(Width|Height)\b/.test(line)) at.push(`${f}:${i + 1}`); });
  }
  say('nothing on the page takes the map\'s size in whole CSS pixels', !at.length, at);
}

// ---- the frame loop. At 125%, 1,382 and 1,383 screen pixels are both 1,106 whole CSS pixels.
{
  let frames = 0;
  const F = loadParts(['view.js', 'frames.js'], ['mapView', 'measureView', 'pending', 'frameAnimated', 'lastFrame', 'frameWhy', 'noteFrame', 'STEP_MOST', 'noteStep', 'takeSteps', 'animate'], {
    canvas, devicePixelRatio: 1.25, performance, UI_FPS: 30, fpsPref: 'max', INPUT_SMOOTH: 0.25, inputAt: -1, stepMapChange: () => false, requestAnimationFrame: () => {}, render: () => { frames++; },
    state: { cx: 0, cz: 0, scale: 1, layer: 'surface', live: null, shown: null, facing: null }, toRelease: [],
  });
  const turn = () => { const was = frames; F.animate(); return frames - was; };
  box.width = 1382 / 1.25; box.height = 800;
  const drawn = [turn(), turn()];
  box.width = 1383 / 1.25;
  drawn.push(turn(), turn());
  box.height = 801 / 1.25;
  drawn.push(turn(), turn());
  box.width = 1200; box.height = 800;       // (whole CSS pixels, and whole screen pixels at both scalings)
  drawn.push(turn(), turn());
  F.devicePixelRatio = 1.5;
  drawn.push(turn(), turn());
  say('the map is drawn again when its place changes by one screen pixel, or the screen\'s scaling does, and only then', drawn.join() === '1,0,1,0,1,0,1,0,1,0', drawn);
}
if (!sound) done();

// ---- on the screen
const code = [
  `'use strict';                            // (as each of the page's scripts)
   document.head.append(Object.assign(document.createElement('style'), { textContent: ${JSON.stringify(read('style.css'))} }));
   document.body.innerHTML = '<main id="map"><canvas id="canvas"></canvas><canvas id="overlay"></canvas></main>';
   var canvas = document.getElementById('canvas'), overlay = document.getElementById('overlay'), ctx = overlay.getContext('2d');
   var state = { cx: 0, cz: 0, scale: 1, hideIcons: true, dungeon: null, mouse: null }, toRelease = [], MAP_BG = [0, 0, 0], words = {}, $ = () => words, gameNum = String;
   var drawTilesGL, drawTowerFxGL = () => {}, drawWarps = () => {}, drawLink = () => {}, korokHint = () => {}, drawDragons = () => {};`,
  read('view.js'),
  read('gl.js'),
  cutParts(['markers.js', 'mapgl.js'], ['render', 'renderGL']),
].join('\n');

// Runs in the page: places of so many sizes in a row that every fraction of a CSS pixel this scaling gives comes up (5 at 125%,
// 9 at 225%); for each, what is on the canvas against what was drawn, and what is on the screen against the canvas (the largest
// step between the two, of 255).
async function inPage() {
  if (!GLR.init(canvas)) return { none: String(GLR.failure) };
  const gl = canvas.getContext('webgl2'), map = document.getElementById('map'), rows = [], turn = () => new Promise((ok) => { requestAnimationFrame(() => setTimeout(ok)); });
  let place = null, seed = 1;
  new ResizeObserver((v) => { const b = v[v.length - 1].devicePixelContentBoxSize[0]; place = [b.inlineSize, b.blockSize]; }).observe(canvas, { box: 'device-pixel-content-box' });
  const worst = (a, b) => { let m = 0; for (let i = 0; i < a.length; i++) m = Math.max(m, Math.abs(a[i] - b[i])); return m; };
  const green = (px, w, h, up) => { const g = new Uint8Array(w * h); for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) g[y * w + x] = px[4 * ((up ? h - 1 - y : y) * w + x) + 1]; return g; };
  let sizes = 1;
  while ((sizes / devicePixelRatio) % 1) sizes++;
  for (let i = 0; i < sizes; i++) {
    const w = 401 + i, h = 309 - i;
    Object.assign(map.style, { inset: '0 auto auto 0', width: `${w / devicePixelRatio}px`, height: `${h / devicePixelRatio}px` });
    const noise = document.createElement('canvas'); noise.width = w; noise.height = h;
    const g = noise.getContext('2d'), d = g.createImageData(w, h);
    for (let k = 0; k < w * h; k++) { seed = (seed * 1103515245 + 12345) % 2147483648; d.data.fill(seed & 65536 ? 255 : 0, 4 * k, 4 * k + 3); d.data[4 * k + 3] = 255; }
    g.putImageData(d, 0, 0);
    drawTilesGL = () => GLR.picture(GLR.pictureTexture(noise), 0, 0, w / devicePixelRatio, h / devicePixelRatio);
    await turn();
    render();
    const cw = canvas.width, ch = canvas.height, px = new Uint8Array(cw * ch * 4);
    gl.readPixels(0, 0, cw, ch, gl.RGBA, gl.UNSIGNED_BYTE, px);
    await turn(); await turn();
    const shot = await createImageBitmap(await (await fetch(`data:image/png;base64,${(await kit('Page.captureScreenshot', { format: 'png', fromSurface: true })).data}`)).blob());
    const s = new OffscreenCanvas(shot.width, shot.height).getContext('2d'); s.drawImage(shot, 0, 0);
    const own = green(px, cw, ch, true), screen = green(s.getImageData(0, 0, cw, ch).data, cw, ch);
    rows.push({ size: [w, h], place, canvas: [cw, ch], overlay: [overlay.width, overlay.height], whole: [Math.round(canvas.clientWidth * devicePixelRatio), Math.round(canvas.clientHeight * devicePixelRatio)],
                drawn: cw === w && ch === h ? worst(own, green(d.data, w, h)) : 255, shown: worst(screen, own) });
    GLR.release(noise);
  }
  return { ratio: devicePixelRatio, rows, error: gl.getError() };
}

(async () => {
  // (one after another, and no further after a failure: a browser that cannot draw ends the check there, passed)
  for (const scale of [1.25, 1.5, 1.75, 2.25]) {
    const r = await onCard(code, inPage, 40, scale), at = `at ${100 * scale}%`;
    if (process.argv[2] === 'show') (r.rows || [r]).forEach((v) => console.log(r.ratio, JSON.stringify(v)));
    say(`the page's code runs ${at}`, r.rows && r.ratio === scale && !r.error, r);
    if (!sound) done();
    const bad = (f) => r.rows.filter((v) => !f(v)).map((v) => JSON.stringify(v)).slice(0, 2), all = (name, f) => say(`${name} (${at})`, !bad(f).length, bad(f)), same = (a, b) => a.join() === b.join();
    say(`some of the places tried are not what their whole CSS pixels come to (${at})`, r.rows.some((v) => !same(v.whole, v.size)), r.rows.map((v) => v.whole));
    all('the map\'s canvases have the pixels of their place', (v) => same(v.place, v.size) && same(v.canvas, v.size) && same(v.overlay, v.size));
    all('a picture of single pixels is drawn on the map pixel for pixel', (v) => v.drawn <= 2);
    all('... and the screen shows the map pixel for pixel', (v) => v.shown <= 2);
    if (!sound) done();
  }
  done();
})();
