// Checks the Find panel's list (app/web/nearby.js nearest) with something pinned, run on made-up markers: an icon the
// player pinned and one of the game's own pins come first, tagged as pins; with the Legend's None (state.enabled.pinned
// false) the app's pin is an ordinary row and a pinned Compendium place is not listed. Written 2026-11-30 after a flag
// named like the list of pinned rows hid it, and every live reading with a pin threw (list.splice is not a function).
//
//   node spike/test_nearby.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const shrine = { type: 'shrine', name: 'Pinned Shrine', layer: 'surface', pos: [100, 0, 0] };
const korok = { type: 'korok', name: 'Korok', layer: 'surface', pos: [30, 0, 0] };
const gamePin = { type: 'pin', name: 'Red pin', pin: 0, layer: 'surface', pos: [500, 0, 0] };
const entry = { type: 'entrypin', name: 'Hinox', layer: 'surface', pos: [60, 0, 0], actor: 'Enemy_Giant_Junior' };
const state = {
  live: [0, 0, 0], markers: [shrine, korok, gamePin, entry], done: '0000', states: [], shown: null, facing: null,
  enabled: { shrine: true, korok: true, pin: true, entrypin: true, pinned: true }, hideDone: false, showUndiscovered: true,
};
const TYPES = { shrine: {}, korok: {}, pin: {}, entrypin: {}, quest: {} };
const key = (m) => `${m.type}|${m.layer}|${Math.round(m.pos[0])}|${Math.round(m.pos[2])}`;
const focus = { icons: new Set([key(shrine)]), kinds: {}, entries: { Enemy_Giant_Junior: 'all' } };
const N = loadParts(['nearby.js'], ['NEAREST_PINS', 'TIERS', 'TIER', 'NEAR_REACH', 'NEAR_SKIP_TYPES', 'tierOf', 'markerKeys', 'keyOf',
                                    'nearBefore', 'NEAR_WEIGHT', 'CLUSTER_KINDS', 'nearWayPin', 'keepFirst', 'nearest'],
                    { state, TYPES, focus, markerKey: key, layerOf: () => 'surface', PARTS: null, placeIcon: () => null,
                      HIDE_DONE_KINDS: new Set(), discovered: () => true, nearKinds: () => null, nearSkipped: new Set(),
                      nearSkipHits: 0, SHRINE_FOUND: 2 });
// (the player's order of the tiers: as listed)
N.NEAR_RANK = Object.fromEntries(N.TIERS.map((t, k) => [k, k]));

let rows = null, err = null;
try { rows = N.nearest(8, false); } catch (e) { err = e; }
check('with something pinned the list is made (it threw)', !err && Array.isArray(rows), err && err.message);
const names = (rows || []).map((e) => `${e.m.name}:${N.TIERS[e.tier].id}`);
check('the pinned shrine, the pinned Compendium place and the game\'s pin are listed as pins',
      names.includes('Pinned Shrine:pin') && names.includes('Hinox:pin') && names.includes('Red pin:pin'), names);
check('...ahead of the nearer Korok', names.indexOf('Korok:collect') > names.indexOf('Pinned Shrine:pin'), names);

state.enabled.pinned = false;
rows = null; err = null;
try { rows = N.nearest(8, false); } catch (e) { err = e; }
const off = (rows || []).map((e) => `${e.m.name}:${N.TIERS[e.tier].id}`);
check('Legend None: the list is still made', !err && Array.isArray(rows), err && err.message);
check('...the pinned shrine is an ordinary row, the Compendium place gone, the game\'s pin still a pin',
      !off.some((s) => s.startsWith('Pinned Shrine:pin')) && off.some((s) => s.startsWith('Pinned Shrine:')) &&
      !off.some((s) => s.startsWith('Hinox')) && off.includes('Red pin:pin'), off);
done();
