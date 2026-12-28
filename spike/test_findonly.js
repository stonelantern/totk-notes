// Checks the kinds found only through Quick search (app/web/core.js TYPES `findOnly`: Goddess Statues, cooking pots,
// cherry-blossom trees; PLANNED.md "Also agreed" 7): no legend switch and off (loadPrefs), so nothing shows on the map
// until pinned (markers.js markerShown), then shown with Show undiscovered off as well (nothing to find at them:
// discovered); Quick search finds them by their kind's words ("cooking pot", "goddess statue") with Show undiscovered
// off, and a word two labels share ("statue": the Bargainer statues too) finds both kinds.
//
//   node spike/test_findonly.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const C = loadParts(['core.js'], ['TYPES', 'loadPrefs'],
                    { FAR_SCALE: 0.1, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2, localStorage: { getItem: () => null } });
const enabled = C.loadPrefs();
for (const k of ['statue', 'cookpot', 'cherry']) {
  check(`${k}: no legend switch, found by search, off`, C.TYPES[k] && C.TYPES[k].legend === false && C.TYPES[k].findOnly && enabled[k] === false,
        [C.TYPES[k], enabled[k]]);
}
check('the other kinds with no switch stay on (a pinned Compendium place)', enabled.entrypin === true);

const pinned = new Set();
const state = {
  markers: [
    { type: 'statue', name: 'Goddess Statue', layer: 'surface', pos: [0, 0, 0] },
    { type: 'cookpot', name: 'Cooking Pot', layer: 'surface', pos: [40, 0, 0], detail: 'Lit' },
    { type: 'cherry', name: 'Cherry-blossom tree', layer: 'surface', pos: [80, 0, 0] },
    { type: 'location', name: 'Bargainer Statue', layer: 'surface', pos: [120, 0, 0] },
    { type: 'cave', name: 'Cherry Grove Cave', layer: 'surface', pos: [160, 0, 0] },
  ],
  done: '00011', states: [],    // (the Bargainer statue's place visited and the cave found: the map shows them) mapShown: '', showUndiscovered: false, hideDone: false, live: null, cx: 0, cz: 0,
  layer: 'surface', enabled, solo: null, scale: 1, dungeon: null,
};
const TYPES = { ...C.TYPES };
const M = loadParts(['markers.js'], ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'pinnedHere', 'markerShown'],
                    { state, TYPES, focusActive: () => pinned.size > 0, isFocused: (m) => pinned.has(m.type),
                      focusKeeps: () => true, SHRINE_FOUND: 2 });
check('not on the map unpinned', M.markerShown(0) === null && M.markerShown(1) === null && M.markerShown(2) === null);
pinned.add('cookpot');
check('a pinned pot shows, Show undiscovered off', !!M.markerShown(1) && M.markerShown(0) === null, M.markerShown(1));

const el = { search: { value: '' }, searchres: { hidden: true, innerHTML: '', querySelectorAll: () => [] } };
const S = loadParts(['markers.js', 'search.js'],
                    ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'LOOT_UNKNOWN', 'lootNow', 'lootOf', 'lootItems', 'lootShown', 'lootIconUrl',
                     'SEARCH_ROWS', 'searchText', 'regionLabels', 'AREA_ENDS', 'regionOf', 'LARGE_REGION', 'regionWords', 'nearestRegion',
                     'searchable', 'searchWords', 'search', 'runSearch'],
                    { state, escapeHtml: (s) => String(s), $: (id) => el[id], placeName: (m) => m.name,
                      // (the Bargainer statue as the place icon kind it is shown under)
                      PARTS: {}, placeIcon: (m) => (m.name === 'Bargainer Statue' ? { group: 'bargainer' } : null),
                      TYPES, compendiumByActor: new Map(), loadCompendium: () => Promise.resolve(), book: { entries: [] },
                      layerOf: () => 'surface', smallIcon: () => '', SHRINE_FOUND: 2 });
function found(q) {
  el.search.value = q;
  S.runSearch();
  return JSON.stringify(S.search.markers.map((e) => e.i));
}
check('"cooking pot": the pot, Show undiscovered off', found('cooking pot') === '[1]', found('cooking pot'));
check('"goddess statue": the Goddess Statue alone', found('goddess statue') === '[0]', found('goddess statue'));
check('"statue": the Goddess Statue and the Bargainer statue', found('statue') === '[0,3]', found('statue'));
// These kinds' words are not kind words (search.js kindWord takes the legend's): made so, a place named with one
// ("Cherry Grove Cave") could not be found by its name.
check('"cherry": the tree, and the cave named so', found('cherry') === '[2,4]', found('cherry'));
check('"cherry grove": the cave', found('cherry grove') === '[4]', found('cherry grove'));
done();
