// Checks that Quick search (app/web/search.js runSearch) finds what the map would show under Hide completed and Show
// undiscovered (markers.js togglesShow): with Show undiscovered off, a Korok not yet found is not found by a search
// either, and with Hide completed on, a found one is not (the player, 2026-11-24: a search listed what the map hid).
//
//   node spike/test_search.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const escapeHtml = (s) => String(s);
const el = { search: { value: '' }, searchres: { hidden: true, innerHTML: '', querySelectorAll: () => [] } };
const state = {
  markers: [
    { type: 'korok', name: 'Korok Seed', layer: 'surface', pos: [0, 0, 0] },
    { type: 'korok', name: 'Korok Seed', layer: 'surface', pos: [50, 0, 0] },
    { type: 'chest', name: 'Treasure Chest', layer: 'surface', pos: [90, 0, 0], loot: 'Opal' },
  ],
  done: '100', states: [], mapShown: '', showUndiscovered: false, hideDone: false, live: null, cx: 0, cz: 0, layer: 'surface',
};
const S = loadParts(['markers.js', 'search.js'],
                    ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'LOOT_UNKNOWN', 'lootNow', 'lootOf', 'lootItems', 'lootShown', 'lootIconUrl',
                     'SEARCH_ROWS', 'searchText', 'regionLabels', 'regionOf', 'searchable', 'searchWords', 'search', 'runSearch'],
                    { state, escapeHtml, $: (id) => el[id], PARTS: null, placeName: (m) => m.name,
                      TYPES: { korok: { label: 'Korok Seeds' }, chest: { label: 'Treasure Chests' } },
                      compendiumByActor: new Map(), loadCompendium: () => Promise.resolve(), book: { entries: [] },
                      layerOf: () => 'surface', smallIcon: () => '', SHRINE_FOUND: 2 });

function found(q) {
  el.search.value = q;
  S.runSearch();
  return S.search.markers.map((e) => e.i);
}

check('Show undiscovered off: only the Korok found', JSON.stringify(found('korok')) === '[0]', found('korok'));
check('...and an unopened chest is not found by what it holds', found('opal').length === 0, found('opal'));
state.hideDone = true;
check('Hide completed on as well: no Korok at all', found('korok').length === 0, found('korok'));
state.showUndiscovered = true;
check('Show undiscovered on, Hide completed on: the one not found', JSON.stringify(found('korok')) === '[1]', found('korok'));
state.hideDone = false;
check('both off the hiding: both Koroks', JSON.stringify(found('korok')) === '[0,1]', found('korok'));
check('...and the chest by what it holds', JSON.stringify(found('opal')) === '[2]', found('opal'));
done();
