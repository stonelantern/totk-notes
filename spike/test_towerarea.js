// Checks the Skyview Tower regions on hover (app/web/towerarea.js): the outline traced through a mask (marching squares,
// closed at the mask's edge) and which region is under the mouse (towerAreaAt): a tower not activated yet, only with
// Show undiscovered off and not on the Depths, its mask placed at its box (135 pixels to a 1000-unit section).
//
//   node spike/test_towerarea.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const tower = { type: 'tower', key: 'Tower01', name: 'Lookout Landing Skyview Tower', pos: [0, 0, 0] };
const state = { markers: [tower], done: '0', showUndiscovered: false, layer: 'surface' };
// (the map's frame as core.js declares it: x from -6000, z from -5000, 1000-unit sections)
const T = loadParts(['towerarea.js'], ['AREA_PX', 'areaMasks', 'areaHover', 'areaMask', 'areaOutline', 'towerMarker', 'towerAreaAt'],
                    { state, X0: -6000, Z0: -5000, SECTION: 1000,
                      MAPMASKS: { towers: { Tower01: { col: 6, row: 5, w: 1, h: 1, sky: [] } }, tiles: { '06-05': ['Tower01'] } } });
Object.assign(T, { X0: -6000, Z0: -5000, SECTION: 1000 });

// One full pixel in a 3 x 3 mask: a closed diamond of 4 segments round it.
const one = { alpha: new Uint8Array([0, 0, 0, 0, 255, 0, 0, 0, 0]), w: 3, h: 3, x0: 0, z0: 0, k: 1 };
const segs = T.areaOutline(one);
check('a single pixel: 4 segments round it', segs.length === 16, segs.length / 4);
const ends = new Map();
for (let i = 0; i < segs.length; i += 2) { const k = `${segs[i]},${segs[i + 1]}`; ends.set(k, (ends.get(k) || 0) + 1); }
check('the outline is closed (each end shared by two segments)', [...ends.values()].every((n) => n === 2), [...ends]);
// (alpha 128 between 255 and 0: 127/255 of the way, 0.498 of a pixel from its centre)
check('it lies half way between the pixel and its neighbours', [...ends.keys()].every((k) => {
  const [x, z] = k.split(',').map(Number);
  return Math.abs(Math.abs(x - 1.5) + Math.abs(z - 1.5) - 127 / 255) < 1e-4;
}), [...ends.keys()]);
// A mask full to its edge is closed at the edge too.
const full = { alpha: new Uint8Array(4).fill(255), w: 2, h: 2, x0: 0, z0: 0, k: 1 };
check('a full mask is outlined round its edge', T.areaOutline(full).length / 4 === 8, T.areaOutline(full).length / 4);

// The tower's mask: 135 x 135, its left half inside, at section (6, 5): world x 0 .. 1000, z 0 .. 1000.
const px = new Uint8Array(T.AREA_PX * T.AREA_PX);
for (let y = 0; y < T.AREA_PX; y++) for (let x = 0; x < T.AREA_PX / 2; x++) px[y * T.AREA_PX + x] = 255;
T.areaMasks.set('Tower01', { ok: true, alpha: px, w: T.AREA_PX, h: T.AREA_PX, x0: T.X0 + 6 * T.SECTION, z0: T.Z0 + 5 * T.SECTION,
                             k: T.SECTION / T.AREA_PX, segs: new Float32Array(0) });
check('the mask is placed at its section', T.X0 + 6 * T.SECTION === 0 && T.Z0 + 5 * T.SECTION === 0);
const hit = T.towerAreaAt(200, 500);
check('inside a tower\'s region not activated: that tower', hit && hit.tower === 'Tower01' && hit.marker === tower, hit);
check('outside its mask: nothing', T.towerAreaAt(800, 500) === null);
check('in another section: nothing', T.towerAreaAt(-200, 500) === null);
state.done = '1';
check('its tower activated: nothing (the region is on the map)', T.towerAreaAt(200, 500) === null);
state.done = '0';
state.showUndiscovered = true;
check('Show undiscovered on: nothing', T.towerAreaAt(200, 500) === null);
state.showUndiscovered = false;
state.layer = 'depths';
check('on the Depths: nothing', T.towerAreaAt(200, 500) === null);
done();
