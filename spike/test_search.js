// Checks that Quick search (app/web/search.js runSearch) finds what the map would show under Hide completed and Show
// undiscovered (markers.js togglesShow): with Show undiscovered off, a Korok not yet found is not found by a search
// either, and with Hide completed on, a found one is not (the player, 2026-11-24: a search listed what the map hid).
// And the area every icon is in (regionOf, 2026-12-25): the game's own, named as the game names it on each layer, not the
// nearest of the region names printed on the map; asked of the server for the icons the app makes as it runs (nameAreas);
// a search finds an icon by its area and by the printed names, and nothing it found before is lost. Every area by its whole name,
// though a word of it names a kind of icon too ("sky": Skyview Towers).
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
                     'SEARCH_ROWS', 'searchText', 'regionLabels', 'AREA_ENDS', 'regionOf', 'LARGE_REGION', 'regionWords', 'nearestRegion',
                     'searchable', 'searchWords', 'search', 'runSearch'],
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

// ---- the area an icon is in: Death Mountain, with the name Akkala printed nearer to it than Eldin's, and beside the name
// Faron a place of West Necluda's (as on the game's map)
const label = (name, layer, x, z) => ({ type: 'location', cat: 'Region', name, layer, pos: [x, 0, z] });
const spot = (region, layer, x, z) => ({ type: 'korok', name: 'Korok Seed', layer, pos: [x, 0, z], region });
state.markers = [
  spot('Death Mountain', 'surface', 2800, -2500), spot('Death Mountain', 'sky', 2800, -2500), spot('Death Mountain', 'depths', 2800, -2500),
  spot('West Necluda', 'surface', 1000, 2600), spot('Hyrule Field', 'surface', 900, 2400), spot('Lake Hylia', 'surface', -200, 2500),
  label('Akkala', 'surface', 3500, -3000), label('Eldin', 'surface', 1900, -2200), label('Faron', 'surface', 960, 2800), label('Hebra', 'surface', -3300, -2700),
  label('Akkala Sky', 'sky', 3000, -2600), label('Eldin Sky', 'sky', 1900, -2100),
];
state.done = '0'.repeat(state.markers.length);
S.regionLabels = null;
const area = (i) => S.regionOf(state.markers[i]);
check('an icon on Death Mountain: Death Mountain, not the nearest printed name', area(0) === 'Death Mountain' && S.nearestRegion(state.markers[0]) === 'Akkala', [area(0), S.nearestRegion(state.markers[0])]);
check('...in the sky over it and in the Depths under it: as the game names them', area(1) === 'Death Mountain Sky' && area(2) === 'Death Mountain Depths', [area(1), area(2)]);
check('a voice memory: the official app\'s own area', S.regionOf({ layer: 'sky', pos: [0, 0, 0], area: 'Great Sky Island' }) === 'Great Sky Island');
check('an icon whose area is not known: none, never a guess', S.regionOf({ layer: 'surface', pos: [3500, 0, -3000] }) === '');
const all = (q) => found(q).slice().sort((a, b) => a - b).join();
check('a search by the area\'s own name', all('death mountain') === '0,1,2' && all('west necluda korok') === '3', [all('death mountain'), all('west necluda korok')]);
check('...by its layer', all('death mountain depths') === '2', all('death mountain depths'));
check('...by the printed name nearest to it, as before', all('akkala') === '0,1,2' && all('faron') === '3,4,5', [all('akkala'), all('faron')]);
check('...and by the region the game counts it to', all('eldin') === '0,1,2' && all('central hyrule') === '4' && all('necluda') === '3', [all('eldin'), all('central hyrule'), all('necluda')]);
el.search.value = 'west necluda';
S.runSearch();
check('a result\'s row says the area', el.searchres.innerHTML.includes('title="Korok Seeds · West Necluda\n'), el.searchres.innerHTML);

// ---- every area of the game's, by the name the card shows, among all the kinds the legend has
{
  const { TYPES } = loadParts(['core.js'], ['TYPES'], { FAR_SCALE: 0.1, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2 });
  const kept = [state.markers, state.done];
  const AREAS = ['Akkala Highlands', 'Akkala Sea', 'Death Mountain', 'Deep Akkala', 'East Necluda', 'Eldin Canyon', 'Eldin Mountains', 'Faron Grasslands', 'Faron Sea',
    'Gerudo Desert', 'Gerudo Highlands', 'Great Hyrule Forest', 'Hebra Mountains', 'Hyrule Field', 'Central Hyrule', 'Hyrule Ridge', 'Lake Hylia', 'Lanayru Great Spring',
    'Lanayru Sea', 'Lanayru Wetlands', 'Mount Lanayru', 'Necluda Sea', 'Tabantha Frontier', 'West Necluda'];
  state.markers = AREAS.flatMap((a, k) => ['surface', 'sky', 'depths'].map((l) => spot(a, l, k * 100, 0)));
  state.markers.push({ type: 'tower', name: 'A Skyview Tower', layer: 'surface', pos: [0, 0, 9], region: 'Hyrule Field' });
  state.done = '0'.repeat(state.markers.length);
  const A = loadParts(['markers.js', 'search.js'],
    ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'LOOT_UNKNOWN', 'lootNow', 'lootOf', 'lootItems', 'lootShown', 'lootIconUrl', 'SEARCH_ROWS', 'searchText', 'regionLabels',
     'AREA_ENDS', 'regionOf', 'LARGE_REGION', 'regionWords', 'nearestRegion', 'searchable', 'searchWords', 'search', 'runSearch'],
    { state, escapeHtml, $: (id) => el[id], PARTS: null, placeName: (m) => m.name, TYPES, compendiumByActor: new Map(), loadCompendium: () => Promise.resolve(),
      book: { entries: [] }, layerOf: () => 'surface', smallIcon: () => '', SHRINE_FOUND: 2 });
  const by = (q) => { el.search.value = q; A.runSearch(); return A.search.markers.map((e) => e.i); };
  const lost = state.markers.slice(0, -1).map((m, i) => [A.regionOf(m), i]).filter(([a, i]) => !by(a).includes(i));
  check('every area of the game\'s is found by the name its icons\' cards show', lost.length === 0, lost);
  check('...the sky\'s alone when its name ends so', by('hyrule ridge sky').length === 1 && by('hyrule ridge').length === 3, [by('hyrule ridge sky'), by('hyrule ridge')]);
  check('...and a kind by its own name as before', by('skyview').join() === String(state.markers.length - 1) && by('korok').length === state.markers.length - 1, by('skyview'));
  [state.markers, state.done] = kept;
}

// ---- Link's card, where the game's grid is not read (nearby.js): the nearest printed name, and said to be an estimate
const L = loadParts(['nearby.js'], ['placeCache', 'placeSource', 'placeLine'], { state, layerOf: () => 'surface', nearestRegion: S.nearestRegion });
check('Link\'s card: the area the server read', L.placeLine({ pos: [2800, 0, -2500], area: 'Death Mountain' }) === 'Death Mountain' && L.placeSource === 'area');
check('...without it the nearest printed name, as an estimate', L.placeLine({ pos: [2800, 0, -2500] }) === 'Akkala' && L.placeSource === 'estimate', [L.placeLine({ pos: [2800, 0, -2500] }), L.placeSource]);

// ---- the icons the app makes as it runs: their areas asked of the server (nameAreas)
(async () => {
  const turn = () => new Promise((ok) => setImmediate(ok));
  const asked = [], timers = [];
  let clock = 1000;
  let answer = null, filled = 0;
  const A = loadParts(['search.js'], ['searchText', 'AREA_ENDS', 'regionOf', 'AREAS_ASKED', 'areaAt', 'areaKey', 'areasAsking', 'nameAreas'], {
    Date: { now: () => clock },
    state, refreshCard: () => { filled++; }, setTimeout: (fn, ms) => { timers.push([fn, ms]); return timers.length; }, clearTimeout: (n) => { if (n) timers[n - 1] = null; },
    // (a question asked over and over is one that never ends: stopped, and seen by its count)
    getJSON: async (url) => { const at = url.split('?at=')[1].split(';'); if (asked.push(at) > 60) throw new Error('asked without end'); return answer(at); },
  });
  const stamp = (x, z, layer = 'surface') => ({ type: 'stamp', name: 'Star', layer, pos: [x, 0, z] });
  const known = spot('Hyrule Field', 'surface', 1, 2), told = { type: 'voice', layer: 'sky', pos: [0, 0, 0], area: 'Hebra Sky' };
  // (the server names a layer's areas with its word: 'Death Mountain Depths')
  answer = (at) => ({ areas: at.map((k) => (k.startsWith('depths') ? 'Death Mountain Depths' : k === 'surface,9000.0,0.0' ? null : 'Akkala Highlands')) });
  state.markers = [known, told, stamp(3000.04, -2000), stamp(2800, -2500, 'depths'), stamp(9000, 0)];
  A.searchText.set(state.markers[2], { all: 'star' });          // (searched for before its area came)
  A.nameAreas();
  await turn();
  check('asked for the icons with no area alone, in one question', JSON.stringify(asked) === '[["surface,3000.0,-2000.0","depths,2800.0,-2500.0","surface,9000.0,0.0"]]', asked);
  check('...and named as the others', A.regionOf(state.markers[2]) === 'Akkala Highlands' && A.regionOf(state.markers[3]) === 'Death Mountain Depths', state.markers);
  check('...outside the map: none', A.regionOf(state.markers[4]) === '');
  check('a search made before finds it by its area now: its words are made anew', !A.searchText.has(state.markers[2]));
  check('an open card is filled again', filled === 1, filled);
  // (made anew at every change of theirs: notes.js updateQuestMarkers)
  state.markers = [known, told, stamp(3000.04, -2000), stamp(9000, 0), stamp(10, 20)];
  A.nameAreas();
  check('made again: named at once, before any answer', A.regionOf(state.markers[2]) === 'Akkala Highlands');
  await turn();
  check('...and only the new place asked for', asked.length === 2 && asked[1].join() === 'surface,10.0,20.0', asked[1]);
  A.nameAreas();
  await turn();
  check('nothing new: nothing asked', asked.length === 2, asked.length);

  // Many (a Compendium entry's places), in parts; two calls at once ask once.
  state.markers = Array.from({ length: 700 }, (_, k) => stamp(k, 5));
  A.nameAreas();
  A.nameAreas();
  for (let k = 0; k < 6; k++) await turn();
  check('700 places: three questions, none twice', asked.length === 5 && asked.slice(2).map((a) => a.length).join() === '300,300,100' && new Set(asked.slice(2).flat()).size === 700, asked.slice(2).map((a) => a.length));
  check('...every one named', state.markers.every((m) => A.regionOf(m) === 'Akkala Highlands'));

  // The grid still being read; the server gone; no grid at all.
  const good = answer;
  answer = () => ({ wait: true });
  state.markers = [stamp(1, 1)];
  A.nameAreas();
  await turn();
  A.nameAreas();
  await turn();
  check('still being read: asked again in a second, by one timer', timers.filter(Boolean).length === 1 && timers.filter(Boolean)[0][1] === 1000 && A.regionOf(state.markers[0]) === '', timers.map((x) => x && x[1]));
  answer = good;
  timers.filter(Boolean)[0][0]();
  await turn();
  check('...and named then', A.regionOf(state.markers[0]) === 'Akkala Highlands');
  answer = () => { throw new Error('gone'); };
  state.markers = [stamp(2, 2)];
  A.nameAreas();
  await turn();
  answer = good;
  A.nameAreas();
  await turn();
  check('a question lost: asked again at the next change', A.regionOf(state.markers[0]) === 'Akkala Highlands');
  const n = asked.length;
  answer = () => ({});
  state.markers = [stamp(3, 3)];
  for (let k = 0; k < 3; k++) { A.nameAreas(); await turn(); }
  check('no grid in this game: asked once, and no name', asked.length === n + 1 && A.regionOf(state.markers[0]) === '', asked.length - n);
  answer = good;
  clock += 59000;
  A.nameAreas();
  await turn();
  check('...not again within the minute', asked.length === n + 1, asked.length - n);
  clock += 2000;
  A.nameAreas();
  await turn();
  check('...and named after it, once the grid can be read', A.regionOf(state.markers[0]) === 'Akkala Highlands' && asked.length === n + 2, asked.length - n);

  // The whole way: the icons notes.js makes, each kind of them, named without anything pressed.
  answer = good;
  Object.assign(state, { stamps: [{ symbol: 2, layer: 'surface', pos: [11, 12], slot: 0 }], pins: [{ colour: 1, layer: 'surface', y: 5, pos: [13, 14], slot: 0 }],
                         medallions: [{ i: 0, layer: 'sky', pos: [15, 1000, 16] }], quests: [2], tracked: 0 });
  state.markers = [known];
  const Q = loadParts(['notes.js'], ['questStep', 'updateQuestMarkers'], {
    state, nameAreas: A.nameAreas, firstLine: (s) => s, STAMP_NAMES: [], PIN_NAMES: [], focus: { entries: { Apple: 'all' } },
    ADVENTURE: { quests: [{ name: 'A quest', cat_name: 'Side', values: ['', 'Ready', 'Go', 'Finish'], steps: [{ name: 'Go', text: 'Go there', dest: [17, 2000, 18] }] }] },
    compendiumByActor: new Map([['Apple', { name: 'Apple', places: [[19, -500, 20, 'depths']] }]]),
  });
  Q.updateQuestMarkers();
  await turn();
  const mine = state.markers.slice(1).map((m) => `${m.type}: ${A.regionOf(m)}`).sort().join(', ');
  check('your stamp, pin and medallion, a quest\'s step and a pinned Compendium place: all named',
        mine === 'entrypin: Death Mountain Depths, medallion: Akkala Highlands Sky, pin: Akkala Highlands, quest: Akkala Highlands Sky, stamp: Akkala Highlands', mine);
  // The horse follows Link, up to 30 places a second: never asked for (it opens no card).
  const m = asked.length;
  for (let i = 0; i < 30; i++) { state.horse = { layer: 'surface', pos: [100 + i, 200, 300] }; Q.updateQuestMarkers(); await turn(); }
  check('a horse that walks along: nothing asked', state.markers.some((x) => x.type === 'horse') && asked.length === m, asked.length - m);
  done();
})();
