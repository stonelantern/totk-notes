// Checks app/web/stamps.js's Stamp Box buttons: a pin colour already on the map has the game's own look for it, the
// button part's Invalid at frame 1 (seen on the game's own Stamp Box, 2026-12-18: the red button went to it once a red
// pin was placed), fitted where the usual look sits and put over the button's colour in linear light, as the game
// puts its pictures together (in the page's sRGB its glyph, at 16/255, all but vanished); the other buttons the usual
// look, as they were.
//
//   node spike/test_stampbox.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const LINEAR = new Float32Array(256);
for (let i = 0; i < 256; i++) { const s = i / 255; LINEAR[i] = s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; }
const enc = (l) => Math.round(255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055));

const calls = [];
const fits = [];
const canvas = () => {
  const c = { width: 0, height: 0 };
  c.getContext = () => ({ canvas: c, data: new Uint8ClampedArray(4 * 44 * 44),
                          getImageData() { return { data: this.data }; }, putImageData(im) { this.data = im.data; } });
  return c;
};
const S = loadParts(['stamps.js'], ['STAMP_BOX_PART', 'stampBoxIcons', 'stampBoxIcon', 'putOverLinear'], {
  LINEAR, toSRGB: (l) => enc(Math.min(1, Math.max(0, l))),
  document: { createElement: canvas },
  drawPart: (name, x, y, px, opts) => calls.push([name, opts.frames]),
  fitIcon: (g, draw, core) => { fits.push({ g, core }); draw(0, 0); if (core) core(0, 0); },
});

S.stampBoxIcon(10);
check('a pin colour not on the map: its usual look (Invalid 0), fitted by itself', calls.length === 1
      && calls[0][1].TexPattern === 10 && calls[0][1].Invalid === 0 && fits[0].core === null, [calls, fits.map((f) => f.core)]);
calls.length = 0;
S.stampBoxIcon(10, true, [10, 22, 44]);
check('placed: the part\'s Invalid at frame 1, fitted by the usual look', calls.length === 2 && calls[0][1].Invalid === 1
      && calls[1][1].Invalid === 0 && calls.every((c) => c[1].TexPattern === 10), calls);
calls.length = 0;
S.stampBoxIcon(10, true, [10, 22, 44]);
S.stampBoxIcon(10);
check('each look drawn once and kept (placed and not apart)', calls.length === 0, calls);

// putOverLinear: a pixel of the glyph's colour (255, 72, 52) at 16/255 over (10, 22, 44): in linear light, opaque.
const g = canvas().getContext();
g.canvas.width = g.canvas.height = 2;
g.data = new Uint8ClampedArray([255, 72, 52, 16, 0, 0, 0, 0, 255, 255, 255, 255, 9, 9, 9, 0]);
S.putOverLinear(g, [10, 22, 44]);
const a = 16 / 255, want = [255, 72, 52].map((v, k) => enc(LINEAR[v] * a + LINEAR[[10, 22, 44][k]] * (1 - a)));
const px = (i) => Array.from(g.data.slice(4 * i, 4 * i + 4));
check('a glyph pixel at 16/255: put over the button in linear light, opaque', px(0).every((v, k) => Math.abs(v - [...want, 255][k]) <= 1),
      [px(0), want]);
check('... brighter than the sRGB blend would make it (the reason)', px(0)[0] > Math.round(255 * a + 10 * (1 - a)) + 40, px(0));
check('a clear pixel stays clear, an opaque one as it was', px(1)[3] === 0 && px(2).join() === '255,255,255,255' && px(3)[3] === 0,
      [px(1), px(2), px(3)]);
done();
