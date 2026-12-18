// Checks that app/web/images.js drawPart gives each look of a part its own key for a noise layer's kept picture
// (drawLayer's noiseKey, noiseCanvas's cache): two frames of one part (the Stamp Box's red and blue pins) must not
// share one. With no key every look shared the first one drawn, and the Stamp Box's six pins all had the red pin's
// glow (2026-12-18); the cards of two pins of different colours would have too.
//
//   node spike/test_drawpart.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const keys = [];
const part = { layers: [{ name: 'P_Glow_07', panes: ['P_Glow_07'] }], states: {}, loop: { curves: {}, length: 0 } };
const D = loadParts(['images.js'], ['drawPart'], {
  PARTS: { PaAppMapStampListBtn_00: part },
  UI_FPS: 30,
  overlay: { getContext: () => 'the map' },
  ctx: { save() {}, restore() {}, translate() {}, rotate() {} },
  layerLook: () => ({ visible: true }),
  drawLayer: (g, L, layer, px, noiseKey) => keys.push(noiseKey),
  drawPartGL: () => {},
});
D.drawPart('PaAppMapStampListBtn_00', 0, 0, 1, { frames: { TexPattern: 10, Invalid: 0 } });
D.drawPart('PaAppMapStampListBtn_00', 0, 0, 1, { frames: { TexPattern: 11, Invalid: 0 } });
D.drawPart('PaAppMapStampListBtn_00', 0, 0, 1, { frames: { TexPattern: 10, Invalid: 0 } });
check('a key is given', keys.length === 3 && keys.every((k) => typeof k === 'string' && k.length > 0), keys);
check('two frames of one part: two keys', keys[0] !== keys[1], keys);
check('the same look again: the same key (its picture kept)', keys[0] === keys[2], keys);
done();
