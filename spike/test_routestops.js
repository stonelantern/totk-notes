// Checks which of the pinned icons the route still goes to (app/web/focus.js drawRoute, the whole file in a made-up window whose
// canvas writes down what is drawn): a stop leaves it once it is collected, or once Link has stood within 15 units of it; but a voice
// memory only once it is found, which the app tells by itself, within 7 units for some (with the sensor off it goes as the others do).
// And that two memories told at one place, one above the other, are two icons to pin.
//
//   node spike/test_routestops.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadPage } = require('./jskit');

const shrine = { type: 'shrine', layer: 'surface', pos: [100, 0, 0] }, chest = { type: 'chest', layer: 'surface', pos: [300, 0, 0] };
const low = { type: 'voice', vid: 'zelda-9', layer: 'surface', pos: [500, 50, 0] }, high = { type: 'voice', vid: 'zelda-10', layer: 'surface', pos: [500.3, 180, 0.2] };

function open() {
  const stored = {}, drawn = [], label = { title: '' }, found = new Set(), voice = { on: true };
  const state = { layer: 'surface', enabled: {}, live: [0, 0, 0], cx: 0, cz: 0, stats: { stamina: 1 }, markers: [shrine, chest, low, high] };
  const ctx = new Proxy({}, { get: (o, k) => (k === 'fillText' ? (text, x) => drawn.push([+text, Math.round(x - 12)]) : k in o ? o[k] : () => {}), set: (o, k, v) => { o[k] = v; return true; } });
  const element = () => ({ hidden: false, innerHTML: '', classList: { add() {}, remove() {}, toggle() {}, contains: () => false }, querySelector: () => element(), querySelectorAll: () => Array.from({ length: 9 }, element), addEventListener() {}, append() {}, appendChild() {} });
  const w = loadPage(['focus.js'], {
    localStorage: { getItem: (k) => stored[k] || null, setItem: (k, v) => { stored[k] = String(v); } }, state, voice, ctx, performance: { now: () => 0 },
    document: { querySelector: (q) => (q.includes('data-route') ? label : null), querySelectorAll: () => [], getElementById: () => null, createElement: element, addEventListener() {}, body: element() },
    $: element, window: {}, addEventListener() {}, setInterval() {}, setTimeout() {}, clearTimeout() {}, draw() {}, layerOf: () => 'surface', otherLayer: (m) => m.layer !== state.layer,
    toScreen: (x, z) => [x, z], FOOT: { maxStops: 8 }, TYPES: {}, visibleMarkers: () => state.markers.map((m) => [m, found.has(m)]),
  });
  const pin = (...ms) => { w('focus').icons = new Set(ms.map((m) => w('markerKey')(m))); };
  w('focus').route = true;
  // (where the route's numbers stand, along x, Link being there)
  const at = (x, y = 0) => { state.live = [x, y, 0]; drawn.length = 0; w('drawRoute()'); return drawn.map((d) => d[1]); };
  return { at, pin, found, voice, label, w };
}
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

let p = open();
p.pin(shrine, chest, low, high);
check('every pinned icon is a stop, two memories at one place too', same(p.at(0), [100, 300, 500, 500]), p.at(0));
check('one that Link has stood on is none any more', same(p.at(314), [100, 500, 500]) && same(p.at(200), [100, 500, 500]), p.at(200));
check('... at 16 units it still is', same(p.at(116), [100, 500, 500]), p.at(116));
check('a voice memory stays while it is not found, however near he is', same(p.at(486), [100, 500, 500]) && same(p.at(500, 50), [100, 500, 500]), p.at(500));
p.found.add(low);
check('... found: it leaves the route, the other one stays', same(p.at(500, 50), [100, 500]) && p.label.title.includes('2 pinned stops already done are left out.'), [p.at(500, 50), p.label.title]);
p.found.add(high);
check('... and that one with it, once it is found', same(p.at(500, 180), [100]), p.at(500));

p = open();
p.voice.on = false;
p.pin(low, chest);
check('with the sensor off nothing finds them: it goes as the others do', same(p.at(0), [300, 500]) && same(p.at(488), [300]), p.at(488));

p = open();
p.pin(high);
check('of two at one place the one that is pinned, not both', same(p.at(0), [500]) && p.w('focus').icons.size === 1 && p.w('isFocused')(high, false) && !p.w('isFocused')(low, false), p.at(0));
p.w('togglePin')(low);
p.w('togglePin')(high);
check('... each pinned and unpinned by itself', p.w('isFocused')(low, false) && !p.w('isFocused')(high, false), [...p.w('focus').icons]);
done();
