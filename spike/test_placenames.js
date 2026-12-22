// Checks which places' names get a picture, and when (markers.js labelLook, labelPicture, layoutLabels, remeasureLabels;
// mapgl.js drawLabelsGL; main.js watchFonts; how they look: test_placenamesgpu.js). A name is measured when names are laid
// out, and drawn only once it is in view, a frame's time at a time, so that a zoom that brings many holds nothing up; while
// the window's height is dragged its last picture stands in at the size it has now; pictures out of view are let go of
// when they hold too much; the game's fonts arriving late have everything measured and drawn again. The page's own
// functions run here with a made-up pen (a letter is half its size wide), graphics card and clock.
//
//   node spike/test_placenames.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts, cutParts } = require('./jskit');

const W = 1400, H = 900;
let now = 0, cost = 5, wide = 0.5, style = () => 'normal', asked = 0, made = [], lines = [], texts = [], inked = [];        // (inked: written since the last picture was made)
const state = { markers: [], cx: 0, cz: 0, scale: 1, layer: 'surface', solo: null, enabled: { location: true } };
const toScreen = (x, z) => [(x - state.cx) * state.scale + W / 2, (z - state.cz) * state.scale + H / 2];
const pen = { canvas: { width: 0, height: 0 }, font: '', at: null, fillRect() {}, setTransform(...m) { this.at = m; }, fillText(t, x, y) { const d = { t, x, y, font: this.font, at: this.at }; texts.push(d); inked.push(d); },
              measureText(t) { const s = parseFloat(this.font), w = t.length * s * wide; return { width: w, actualBoundingBoxLeft: -1, actualBoundingBoxRight: w - 1, actualBoundingBoxAscent: s * 0.4, actualBoundingBoxDescent: s * 0.35 }; } };
const G = {
  state, toScreen, devicePixelRatio: 1.5, fpsPref: '30', toRelease: [], draw: () => { asked++; }, iconScale: () => 0.8, labelStyle: (m) => style(m), labelPos: (m) => m.at,
  performance: { now: () => now }, document: { createElement: () => ({ getContext: () => pen }) },
  GLR: { NAME_FINER: 3, nameTexture: (c) => { now += cost; const p = { w: c.width, h: c.height, inked }; inked = []; made.push(p); return p; }, nameLine: (...a) => { lines.push(a); } },
};
const M = loadParts(['markers.js', 'mapgl.js'], ['LABEL', 'LABEL_STYLES', 'labelLooks', 'labelLayout', 'labelPen', 'labelTexels', 'LABEL_TEXELS', 'labelLook', 'labelPicture', 'dropLabelPicture',
                                                 'remeasureLabels', 'layoutLabels', 'TILE_UPLOAD_MS', 'tileUploads', 'LABEL_EDGE', 'labelFrame', 'drawLabelsGL'], G);
const place = (name, x, z, more = {}) => ({ type: 'location', layer: 'surface', name, at: [x, z], ...more });
const frame = (tiles = 0) => { M.tileUploads.ms = tiles; asked = 0; lines = []; texts = []; const n = made.length, t = now; M.drawLabelsGL(W, H); return { made: made.length - n, ms: now - t + tiles, asked, drawn: new Set(lines.map((l) => l[0])).size }; };
const held = () => [...M.labelLooks.values()].filter((e) => e.picture), names = () => M.layoutLabels(0.8).map((v) => v[0].name).join();
const start = (markers, more = {}) => { M.labelLooks.clear(); M.labelLayout.key = ''; M.labelTexels = 0; M.toRelease.length = 0; made = []; Object.assign(state, { markers, cx: 0, cz: 0, scale: 1, solo: null }, more); };
let let_go = 0; const release = () => { let_go += M.toRelease.length; return M.toRelease.splice(0); };       // (as render does after each frame)

// Which names show: the first of two that would touch, whatever is on view; both once there is room between them.
start([place('Hateno Village', 0, 0), place('Fort Hateno', 60, 5), place('Cape Cales', 0, 400), place('Sky', 0, 200, { layer: 'sky' }), place('Tears01', 0, -200), place('Nowhere', 0, 300, { type: 'cave' })]);
check('of two names that would touch, the first shows', names() === 'Hateno Village,Cape Cales', names());
Object.assign(state, { cx: 312.4, cz: -77.7 });
check('... wherever the map is', names() === 'Hateno Village,Cape Cales', names());
state.scale = 6;
check('... and both once the zoom gives them room', names() === 'Hateno Village,Fort Hateno,Cape Cales', names());
// (two of 14 letters: each 138.6 pixels wide with 6 to spare either side, and from the top of its letters to 4 under its Hylian)
{ const both = (dx, dy) => { start([place('Hateno Village', 0, 0), place('Kakari Village', dx, dy)]); return names().includes(','); };
  check('a name keeps the room it takes, and no more', !both(150, 0) && both(151, 0) && !both(0, 41) && both(0, 42) && !both(0, -41) && both(0, -42)); }
check('measuring them draws no picture', made.length === 0, made.length);

// Only what is in view is drawn, to the last pixel of a name that reaches in.
start([place('Akkala Citadel', 0, 0), place('Rist Peninsula', 5000, 0), place('Tal Tal Peak', 0, -3000)]);
frame();
check('only a name in view gets a picture', made.length === 1 && held().length === 1, made.length);
{ const e = held()[0], half = e.width / 2;
  // (the letters' half width past the view's right side, less two pixels: the name still shows two pixels of itself)
  const seen = (cx) => { state.cx = cx; return frame().drawn; };
  check('a name is drawn while any of it shows', seen(-(W / 2 + half - 2)) === 1 && seen(W / 2 + half - 2) === 1);
  check('... and not once it is well out', seen(-(W / 2 + half + 40)) === 0 && seen(W / 2 + half + 40) === 0);
  state.cx = 0; const up = (cz) => { state.cz = cz; return frame().drawn; };
  check('... over the top and under the bottom too', up(H / 2 + 20) === 1 && up(-(H / 2 + 5)) === 1 && up(H / 2 + 80) === 0 && up(-(H / 2 + 60)) === 0); }

// Its place, to any fraction of a pixel: the text's middle on the point, its strip never put on whole pixels.
start([place('Akkala Citadel', 10, 20)]); frame(); frame();
{ let off = 0;
  for (const cx of [0, 0.1, 0.2371, 0.5, 0.83]) { state.cx = cx; state.cz = -cx / 3; M.dropLabelPicture(held()[0]); frame(); const [x, y] = toScreen(10, 20), [, lx, ly, row] = lines[0], t = texts[0], per = 1.5 * 3;
    // (where the pen's text starts on the canvas, from the strip's own corner there, in screen pixels from the place)
    off = Math.max(off, Math.abs(lx + (t.at[4] + t.x * per) / per - x + 'Akkala Citadel'.length * 33 * 0.75 * 0.8 * 0.5 / 2), Math.abs(ly + (t.at[5] - row + t.y * per) / per - y)); }
  check('a name stands with its middle on its place, at any fraction of a pixel', off < 1e-9, off); }
{ const second = texts.slice(1), size = 23 * 0.68 * 0.8;
  check('under it the same in Hylian, a gap of half its size for a space', second.map((t) => t.t).join() === 'AKKALA,CITADEL' && Math.abs(second[1].x - second[0].x - (6 * 0.5 + 0.5) * size) < 1e-9 && Math.abs(second[0].y - 22 * 0.8) < 1e-9, second);
  const near = (a, b) => a.every((v, i) => Math.abs(v * 255 - b[i]) < 1e-9);
  check('in the colours of the game\'s layout', near(lines[0][7].slice(0, 3), [110, 90, 35]) && near(lines[1][7].slice(0, 3), [74, 77, 32]) && lines.every((l) => near(l[8].slice(0, 3), [30, 20, 0])), lines.map((l) => l.slice(7)));
  style = () => 'city'; start([place('Lookout Landing', 0, 0)]); frame(); style = () => 'normal';
  check('a town\'s name has no second line, and stands under its icon', lines.length === 1 && Math.abs(texts[0].y - 24 * 0.8) < 1e-9, [lines.length, texts]); }

// Twenty names come into view at once, 5 ms each: over a few frames, none of them longer than one of the 30 fps limit
// (33 ms, tiles included) or, Unlocked, much longer than one of a 60 Hz screen.
const twenty = Array.from({ length: 20 }, (_, i) => place(`Place ${'abcdefghijklmnopqrst'[i]}`, (i % 5 - 2) * 200, (Math.floor(i / 5) - 1.5) * 150));
for (const [what, pref, tiles, longest] of [['at 30 fps', '30', 0, 33], ['at 30 fps, tiles coming in too', '30', 13, 33], ['Unlocked', 'max', 0, 18], ['Unlocked, tiles coming in too', 'max', 7, 18]]) {
  G.fpsPref = M.fpsPref = pref; start(twenty); const run = []; let grows = true;
  for (let i = 0; i < 40; i++) { const f = frame(tiles); if (run.length && f.drawn < run[run.length - 1].drawn) grows = false; run.push(f); if (!f.made) break; }
  const work = run.slice(0, -1);
  check(`many names at once, ${what}: no frame held up`, work.length > 1 && work.every((f) => f.ms <= longest), run.map((f) => f.ms));
  check('... each shows from the frame it is drawn in, and all do in the end', grows && work.every((f, i) => f.drawn === work.slice(0, i + 1).reduce((t, g) => t + g.made, 0)) && run[run.length - 1].drawn === 20, run);
  check('... another frame is asked for while some are missing, and none after', work.slice(0, -1).every((f) => f.asked) && !run[run.length - 1].asked, run.map((f) => f.asked));
}
G.fpsPref = M.fpsPref = '30'; start(twenty); cost = 60;
{ const f = [frame(40), frame(40), frame(40)]; cost = 5;
  check('one a frame at least, however long the tiles or a name take', f.every((v) => v.made === 1), f); }

// Pictures out of view are let go of once all of them hold too much, those in view never, and none is forgotten.
start(Array.from({ length: 60 }, (_, i) => place(`Far ${'abcdefghij'[i % 10]}${'klmnop'[Math.floor(i / 10)]}`, i * 700, 0))); let_go = 0;
frame(); const one = held()[0].w * held()[0].h; M.LABEL_TEXELS = one * 6.5;
{ let most = 0, wrong = 0;
  for (let i = 0; i < 60; i++) { state.cx = i * 700; for (let k = 0; k < 3; k++) { frame(); release(); const inView = Math.min(i, 1) + 1 + (i < 59 ? 1 : 0); if (lines.length !== 2 * inView) wrong++; most = Math.max(most, held().length); } }
  const sum = held().reduce((t, e) => t + e.w * e.h, 0);
  check('the pictures never hold much more than they may', most <= 9 && most >= 5, most);
  check('... what is in view is always drawn', wrong === 0, wrong);
  check('... the count of what they hold is right, and none is lost', sum === M.labelTexels && made.length - let_go === held().length, [sum, M.labelTexels, made.length, let_go, held().length]);
  M.LABEL_TEXELS = 1; state.cx = 30 * 700; frame(); release(); const n = made.length; for (let i = 0; i < 5; i++) frame();
  check('... nor drawn again and again where the view alone holds more', made.length === n && held().length === 3, [made.length - n, held().length]);
  // (and those standing in for a name's own: every name gets a picture, then the window another height)
  M.LABEL_TEXELS = 32e6; for (let i = 0; i < 60; i++) { state.cx = i * 700; frame(); release(); } const all = made.length - let_go; M.iconScale = () => 0.9; M.LABEL_TEXELS = 1; frame(); release();
  check('... those that stand in for another as well', all === 60 && held().length === 2 && made.length - let_go === 2, [all, held().length, made.length - let_go]); M.iconScale = G.iconScale; }
M.LABEL_TEXELS = 32e6;

// The game's fonts arrive after the first names were measured in others.
start(twenty); for (let i = 0; i < 6; i++) frame(); release();
{ const was = held().map((e) => e.picture), w = held()[0].width, shown = []; wide = 0.8; let_go = 0; M.remeasureLabels(); for (let i = 0; i < 6; i++) shown.push(frame().drawn);
  const gone = release();
  check('the fonts arriving late: every name is measured and drawn again', held().length === 20 && held().every((e) => Math.abs(e.width / w - 1.6) < 1e-9 && !was.includes(e.picture)), [held().length, held()[0].width / w]);
  check('... showing as it was until then', shown.every((n) => n === 20), shown);
  check('... and the old pictures let go of', gone.length === 20 && was.every((p) => gone.includes(p)), gone.length); wide = 0.5; }

// Another scaling of the screen (the window on another monitor): new pictures, as fine as that one's pixels.
start(twenty); for (let i = 0; i < 6; i++) frame();
{ const e = held()[0], old = held().map((v) => v.picture); M.devicePixelRatio = 3; for (let i = 0; i < 6; i++) frame(); const f = held().find((v) => v !== e && v.lines[0].words[0][0] === e.lines[0].words[0][0]);
  check('a screen of other pixels gets pictures of its own', lines.length === 40 && f && f.per === 2 * e.per && lines.every((l) => !old.includes(l[0])), [lines.length, f && f.per / e.per]); M.devicePixelRatio = 1.5; }

// The window's height is dragged: names have another size in every frame, more than their pictures can be made in. Each shows
// all the same, its last picture stretched to the size it has now; at rest each has its own, and nothing is left behind.
start(twenty); let_go = 0; for (let i = 0; i < 6; i++) { frame(); release(); }
{ // (a name's line as it comes on the screen, against the rule: how far its text starts from where it should, and how far its size is off, in pixels)
  const off = ([p, x, y, row, , h, per], k) => {
    const t = p.inked.find((d) => { const at = d.at[5] + d.y * d.at[3]; return at > row && at < row + h; }), m = twenty.find((q) => q.name === t.t);
    if (!m) return 0;                // (the line in Hylian)
    const size = 33 * 0.75 * k, [px, py] = toScreen(...m.at);
    return Math.max(Math.abs(x + (t.at[4] + t.x * t.at[0]) / per - (px - t.t.length * size * wide / 2)), Math.abs(y + (t.at[5] - row + t.y * t.at[3]) / per - py), Math.abs(parseFloat(t.font) * t.at[0] / per - size));
  };
  let fewest = 20, busiest = 0, far = 0, looks = 0, k = 0;
  for (let i = 0; i < 300; i++) { k = 0.7 + i / 1000; M.iconScale = () => k; const f = frame(); fewest = Math.min(fewest, f.drawn); busiest = Math.max(busiest, f.made); far = Math.max(far, ...lines.map((l) => off(l, k))); looks = Math.max(looks, M.labelLooks.size); release(); }
  check('the window\'s height dragged: every name shows in every frame', fewest === 20 && busiest < 10, [fewest, busiest]);
  check('... where its place is and as large as it should be', far < 1e-9, far);
  { M.LABEL_TEXELS = 1; fewest = 20; for (let i = 0; i < 20; i++) { k = 1 + i / 1000; M.iconScale = () => k; fewest = Math.min(fewest, frame().drawn); release(); } M.LABEL_TEXELS = 32e6;
    check('... also where those in view hold more than all may', fewest === 20, fewest); }
  for (let i = 0; i < 40 && asked; i++) { frame(); release(); }            // (only the frames the page asks for)
  check('... with a picture of its own once the window rests', held().length === 20 && held().every((e) => e.k === k && lines.some((l) => l[0] === e.picture)) && !asked, [held().length, asked]);
  check('... and nothing left behind', looks === 20 && made.length - let_go === 20 && M.labelTexels === held().reduce((t, e) => t + e.w * e.h, 0), [looks, made.length - let_go, M.labelTexels]);
  M.iconScale = G.iconScale; }

// Hidden, or another kind shown alone: none.
start(twenty); state.enabled.location = false; check('hidden, no names', frame().drawn === 0); state.enabled.location = true;
state.solo = 'cave'; check('... nor while another kind is shown alone', frame().drawn === 0); state.solo = 'location'; check('... but when they are', frame().drawn > 0);

// The page has names measured again as each of the two fonts arrives, whatever becomes of the other, and the legend drawn
// again after them all (its own font among them).
(async () => {
  const run = async (...steps) => {
    const log = [], waits = {}, say = (what) => () => { log.push(what); };
    loadParts(['main.js'], ['watchFonts'], { document: { fonts: { ready: new Promise((ok) => { waits.ready = { ok }; }), load: (font) => new Promise((ok, no) => { waits[font.split(' ')[1]] = { ok, no }; }) } }, console: { error: say('said') },
                                             remeasureLabels: say('names'), draw: say('draw'), legendCanvases: { clear: say('legend') }, renderFilters: say('filters') }).watchFonts();
    for (const [font, how] of steps) { log.push(font); waits[font][how](new Error(font)); await new Promise((r) => setTimeout(r, 1)); }
    return log.join(' ');
  };
  const both = await run(['Hylian', 'ok'], ['NTLG', 'ok'], ['ready', 'ok']), one = await run(['NTLG', 'no'], ['Hylian', 'ok'], ['ready', 'ok']);
  check('the page has that done as each font arrives', both === 'Hylian names draw NTLG names draw ready legend filters draw', both);
  check('... also where the other one fails', one === 'NTLG said Hylian names draw ready legend filters draw', one);
  check('... from its start on', /^ *watchFonts\(\);/m.test(cutParts(['main.js'], ['main'])));
  done();
})();
