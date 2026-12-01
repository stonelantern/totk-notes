// Checks how places look by the game's flags (app/web/markers.js markerSpec, visibleMarkers, placeFound) and the
// Legend's presets (app/web/panel.js presetOf, presetNow; focus.js focusActive), 2026-11-30:
// - a place the game's map shows by a flag of its own (its `gate`, state.mapShown: a Crystal Refinery once its Steward
//   Construct is talked to, which the game never marks visited) is at full strength and counted as found;
// - a Great Fairy Fountain is the closed bud (MapIconFairy, Pattern 2) until open (its done, its Great Fairy's own
//   flag), then the open flower (MapIconFairyB, Pattern 0); not counted as found before it is open;
// - None turns every kind off and hides the pins too; Pinned only turns every kind off but the pins still show.
//
//   node spike/test_placelook.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const C = loadParts(['core.js'], ['TYPES', 'loadPrefs'],
                    { FAR_SCALE: 0.1, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2, localStorage: { getItem: () => null } });
const TYPES = C.TYPES;
const enabled = C.loadPrefs();
check('the pins show at first (no stored setting)', enabled.pinned === true);

const fountain = { type: 'location', name: 'Great Fairy Fountain', icon: 'FairyFountain', cat: 'SpotMiddleWater', layer: 'surface', pos: [0, 0, 0], gate: 1 };
const refinery = { type: 'location', name: 'Crystal Refinery', icon: 'BatteryExchangeShop', cat: 'SpotSmallArtifact', layer: 'surface', pos: [50, 0, 0], gate: 1 };
const inn = { type: 'location', name: 'Inn', cat: 'ShopInn', layer: 'surface', pos: [90, 0, 0] };
const state = { markers: [fountain, refinery, inn], done: '000', states: [], mapShown: { 0: '0', 1: '0' }, showUndiscovered: true,
                hideDone: false, layer: 'surface', enabled, solo: null, scale: 1, dungeon: null };
const PARTS = { PaMapIconFairyFountain_00: { states: { In: [0, 1, 2] } }, PaMapIconImportantShop_00: { states: { In: [0, 1] } },
                PaMapIconShop_00: { states: { In: [0, 1] } } };
let pinned = false;
const M = loadParts(['markers.js'],
                    ['SHOP', 'PLACE_BY_CATEGORY', 'PLACE_BY_ICON', 'placeIcons', 'placeIcon', 'PLACE_OPEN', 'PLACE_SHOWN', 'placeFound',
                     'HIDE_DONE_KINDS', 'pinnedHere', 'discovered', 'togglesShow', 'visibleMarkers', 'placeShown', 'HOVER_GROW', 'checkSpec', 'markerSpec'],
                    { state, TYPES, PARTS, NEAR_SCALE: 2, SHRINE_FOUND: 2, dungeonShows: () => true,
                      isFocused: () => pinned, focusActive: () => pinned, focusKeeps: () => true });
const look = (m, done, st) => M.markerSpec(m, done, st, 1, 0).opts;

// ---- the fountain: closed until open, faint until its icon is on the game's map
let o = look(fountain, false, 0);
check('fountain not shown by the game yet: the bud, faint', o.frames.Pattern === 2 && o.alpha < 1, o);
o = look(fountain, false, M.PLACE_SHOWN);
check('fountain on the game\'s map, closed: the bud at full strength', o.frames.Pattern === 2 && o.alpha === 1, o);
o = look(fountain, true, M.PLACE_SHOWN);
check('fountain open: the open flower', o.frames.Pattern === 0 && o.alpha === 1, o);
check('the two looks are drawn apart (their keys differ)',
      M.markerSpec(fountain, false, M.PLACE_SHOWN, 1, 0).key !== M.markerSpec(fountain, true, M.PLACE_SHOWN, 1, 0).key);

// ---- the refinery: at full strength once the game's map shows it, though never visited
o = look(refinery, false, 0);
check('refinery not shown by the game: faint', o.alpha < 1, o);
o = look(refinery, false, M.PLACE_SHOWN);
check('refinery shown by the game, not visited: full strength', o.alpha === 1, o);
check('a place with no flag of its own, not visited: faint', look(inn, false, 0).alpha < 1);

// ---- visibleMarkers gives a place its state from state.mapShown
state.mapShown = { 0: '1', 1: '1' };
const vis = new Map(M.visibleMarkers().map(([m, d, st]) => [m, st]));
check('visibleMarkers: shown places get PLACE_SHOWN, the others 0',
      vis.get(fountain) === M.PLACE_SHOWN && vis.get(refinery) === M.PLACE_SHOWN && vis.get(inn) === 0, [...vis.values()]);

// ---- what the Legend counts as found
check('refinery shown: found', M.placeFound(refinery, 1));
check('fountain shown but closed: not found', !M.placeFound(fountain, 0));
state.done = '100';
check('fountain open: found', M.placeFound(fountain, 0));
check('a place with no flag, not visited: not found', !M.placeFound(inn, 2));

// ---- the presets
const P = loadParts(['panel.js', 'focus.js'], ['LEGEND_PLACES', 'LEGEND_COLLECT', 'legendKinds', 'presetOf', 'presetNow', 'focusActive'],
                    { state, TYPES, focus: { icons: new Set(['x']), kinds: {}, entries: {} } });
const apply = (k) => {
  const f = P.presetOf(k), want = {};
  for (const kind of P.legendKinds()) want[kind] = !!f(kind);
  Object.assign(state.enabled, want);
  state.enabled.pinned = k !== 'none';
};
apply('none');
check('None: every legend kind off', P.legendKinds().every((k) => !state.enabled[k]));
check('None: the stamps, the horse and Hero\'s Path too', !state.enabled.stamp && !state.enabled.horse && !state.enabled.heropath);
check('None: nothing counts as pinned (pins hidden)', P.focusActive() === false);
check('None is the preset shown', P.presetNow() === 'none', P.presetNow());
apply('pinned');
check('Pinned only: every kind off, the pins still show', P.legendKinds().every((k) => !state.enabled[k]) && P.focusActive() === true);
check('Pinned only is the preset shown', P.presetNow() === 'pinned', P.presetNow());
apply('all');
check('Everything: on, pins shown', P.presetNow() === 'all' && P.focusActive() === true);

// ---- after None, pinning shows the pins again; unpinning does not (focus.js focusChanged)
const focus = { icons: new Set(['a', 'b']), kinds: {}, entries: { Enemy_Giant_Junior: [1, 2] } };
const F = loadParts(['focus.js'], ['pinCount', 'pinsSeen', 'focusChanged'],
                    { state, focus, savePrefs() {}, renderFilters() {}, saveFocus() {}, renderFocusChip() {}, draw() {} });
state.enabled.pinned = false;
focus.icons.delete('a');
F.focusChanged();
check('None, then one icon unpinned: the pins stay hidden', state.enabled.pinned === false);
focus.entries.Enemy_Giant_Junior = [1];
F.focusChanged();
check('None, then a place of an entry unpinned: still hidden', state.enabled.pinned === false);
focus.icons.add('c');
F.focusChanged();
check('None, then an icon pinned: the pins show again', state.enabled.pinned === true);
state.enabled.pinned = false;
focus.entries.Enemy_Giant_Junior = 'all';
F.focusChanged();
check('None, then an entry\'s places all pinned: shown again', state.enabled.pinned === true);
done();
