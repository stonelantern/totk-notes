// Checks that the player's pins show on every layer of the map, as the game's map shows them (markers.js EVERY_LAYER):
// on another layer with the pin part's look for one there (its IsCurrentLayer frame 0), on their own layer the usual
// look (frame 1); that a stamp shows only on its own layer; that a dungeon's map still shows what dungeonShows says;
// and, where this PC has the game's files built (cache/icon_parts.json), that the part's own frame 0 is the look for
// another layer (N_IsNotCurrent_00 shown, N_IsCurrent_00 hidden), so the frame the page picks is the game's.
//
//   node spike/test_everylayer.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, loadParts } = require('./jskit');

const C = loadParts(['core.js'], ['TYPES', 'loadPrefs'],
                    { FAR_SCALE: 0.1, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2, localStorage: { getItem: () => null } });
const state = {
  markers: [
    { type: 'pin', name: 'Red pin', layer: 'depths', pos: [100, -500, 100], pin: 0 },
    { type: 'stamp', name: 'Star', layer: 'depths', pos: [200, 0, 200], stamp: 3 },
    { type: 'pin', name: 'Yellow pin', layer: 'surface', pos: [300, 100, 300], pin: 2 },
  ],
  done: '000', states: [], mapShown: '', showUndiscovered: true, hideDone: false, live: null,
  layer: 'surface', enabled: C.loadPrefs(), solo: null, scale: 1, dungeon: null,
};
// (the parts' states as the page has them: the pin's Select is its own, so no hover growth)
const PARTS = { PaAppMapPinBtn_00: { states: { Select: [], IsCurrentLayer: [] } }, PaMapIconStamp_00: { states: { Select: [] } } };
const inDungeon = new Set();
const M = loadParts(['markers.js', 'images.js', 'mapgl.js'],
                    ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'pinnedHere', 'EVERY_LAYER', 'otherLayer', 'markerShown',
                     'HOVER_GROW', 'checkSpec', 'PIN_LOOP_FRAMES', 'PIN_IN_FRAMES', 'PIN_SP_FRAMES', 'pinPlaced', 'pinKey',
                     'pinPhase', 'pinFrames', 'markerSpec', 'UI_FPS', 'partOf', 'specGen', 'markerLook'],
                    { state, TYPES: C.TYPES, PARTS, focusActive: () => false, isFocused: () => false, focusKeeps: () => true,
                      SHRINE_FOUND: 2, performance: { now: () => 0 }, dungeonShows: (m) => inDungeon.has(m) });

const shown = (i) => !!M.markerShown(i);
const look = (i) => { const r = M.markerShown(i); return r && M.markerSpec(r[0], r[1], r[2], 1, 0); };

check('a pin in the Depths shows on the surface', shown(0));
check('... with its look for another layer (IsCurrentLayer 0)', look(0).opts.frames.IsCurrentLayer === 0, look(0).opts.frames);
check('a stamp in the Depths does not show on the surface', !shown(1));
check('a pin on the surface shows there with its own look (IsCurrentLayer 1)', look(2).opts.frames.IsCurrentLayer === 1, look(2).opts.frames);
const keyHere = look(2).key;
state.layer = 'sky';
check('both pins show in the sky', shown(0) && shown(2));
check('... both with the look for another layer', look(0).opts.frames.IsCurrentLayer === 0 && look(2).opts.frames.IsCurrentLayer === 0);
check("the picture's key tells the two looks apart (a cached picture is not reused)", look(2).key !== keyHere, [look(2).key, keyHere]);
state.layer = 'depths';
check('in the Depths the Depths pin has its own look', look(0).opts.frames.IsCurrentLayer === 1 && shown(1));
check('... and the surface pin the look for another layer', look(2).opts.frames.IsCurrentLayer === 0);
// The look the map keeps on a marker between frames (mapgl.js markerLook) follows the layer shown: a layer button or
// Follow Link changes it without the marker being made again (the review of 2026-12-19 found it kept).
const kept = () => M.markerLook(state.markers[0], false, 0, 1, 0).spec.opts.frames.IsCurrentLayer;
check('the kept look in the Depths: its own', kept() === 1);
state.layer = 'surface';
check('... and after switching to the surface, the look for another layer', kept() === 0);
state.layer = 'depths';
check('... and back', kept() === 1);
// The Legend's pin and the Find rows' icon (a marker with no layer): the usual look.
check("the Legend's pin (no layer): the usual look", M.markerSpec({ type: 'pin', pin: 0 }, false, 0, 1, 0).opts.frames.IsCurrentLayer === 1);
// What the layer shown works on (the route's stops, the pins' auto-zoom) leaves out a pin seen from another layer.
check('otherLayer: a pin on another layer', M.otherLayer(state.markers[2]) && !M.otherLayer(state.markers[0]));
check('otherLayer: never a stamp, nor the Legend\'s pin', !M.otherLayer({ type: 'stamp', layer: 'sky' }) && !M.otherLayer({ type: 'pin' }));
state.dungeon = { key: 'test' };
inDungeon.add(state.markers[0]);
check("a dungeon's map shows what is on it, with the usual look", shown(0) && !shown(2) && look(0).opts.frames.IsCurrentLayer === 1);
check("otherLayer: nothing on a dungeon's map", !M.otherLayer(state.markers[2]));
state.dungeon = null;
state.solo = 'stamp';
check('the Legend soloing stamps hides the pins of every layer', !shown(0) && !shown(2));
state.solo = null;

// An icon chosen plays its flash (input.js decideEffect, travel.js drawWarps, which draws only the shown layer's) where
// it was chosen: the game plays it for a pin seen from another layer too (seen on the game, 2026-12-21).
const flashes = [];
const I = loadParts(['input.js'], ['decideEffect'],
                    { state, otherLayer: M.otherLayer, addWarp: (x, z, layer, kind) => flashes.push({ x, z, layer, kind }) });
state.layer = 'surface';
state.selected = 0;                        // the Depths pin, seen from the surface
I.decideEffect();
check('a pin chosen from another layer flashes on the layer shown', flashes.length === 1 && flashes[0].layer === 'surface'
      && flashes[0].kind === 'decide' && flashes[0].x === 100 && flashes[0].z === 100, flashes);
state.selected = 2;                        // the surface pin, on its own layer
I.decideEffect();
check('a pin chosen on its own layer flashes there', flashes[1] && flashes[1].layer === 'surface', flashes);
state.layer = 'depths';
state.selected = 1;                        // the Depths stamp, on its own layer
I.decideEffect();
check('a stamp chosen flashes on its own layer', flashes[2] && flashes[2].layer === 'depths', flashes);
state.selected = -1;
I.decideEffect();
check('nothing chosen: no flash', flashes.length === 3, flashes);

// The game's own part: frame 0 of IsCurrentLayer hides the pin for the current layer and shows the one for another.
const real = path.join(__dirname, '..', 'cache', 'icon_parts.json');
if (fs.existsSync(real)) {
  const all = JSON.parse(fs.readFileSync(real, 'utf8'));
  const part = (all.parts || all).PaAppMapPinBtn_00;
  const f0 = part.states.IsCurrentLayer[0], f1 = part.states.IsCurrentLayer[1];
  const vis = (f, node) => Object.values(f).map((p) => p.vis && p.vis[node]).filter((v) => v !== undefined);
  check("the game's frame 0: the pin for the current layer hidden", vis(f0, 'N_IsCurrent_00').length > 0 && vis(f0, 'N_IsCurrent_00').every((v) => v === false));
  check("the game's frame 0: the pin for another layer shown", vis(f0, 'N_IsNotCurrent_00').length > 0 && vis(f0, 'N_IsNotCurrent_00').every((v) => v === true));
  check("the game's frame 1: the other way round", vis(f1, 'N_IsCurrent_00').every((v) => v === true) && vis(f1, 'N_IsNotCurrent_00').every((v) => v === false),
        [vis(f1, 'N_IsCurrent_00').slice(0, 3), vis(f1, 'N_IsNotCurrent_00').slice(0, 3)]);
} else {
  console.log('SKIP  the part\'s own frames (no cache/icon_parts.json on this PC)');
}
done();
