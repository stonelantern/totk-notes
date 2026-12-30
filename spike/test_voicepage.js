// Checks who sees what of the voice memories (app/web/voice.js; the player's rule of 2026-12-22): one not found is shown
// nowhere with "Show undiscovered" off (not on the map, in Quick search, in Find, in the book or on the import page: no title
// gives it away), all of them with it on; one found is on the map and can be played either way, also with Hide completed on.
// And their markers and done flags, which go after the importer's in the same order; the news of one found; the picture of
// its place cut from the map's tiles, and the picture of what it is about in place of it where the player's film gave one; what the
// sensor says; and which of the two windows is to sound. And the ring of the memory that
// has the word: when it opens, where on the map, and on the canvas behind the sensor's icon.
//
//   node spike/test_voicepage.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, loadParts } = require('./jskit');
const { desk, C } = require('./voicekit');

const M = (who, no, pos, more = {}) => ({ id: `${who.toLowerCase()}-${no}`, who, no, pos, layer: { Zelda: 'surface', Rauru: 'sky', Kohga: 'depths' }[who], title: `Secret ${who} ${no}`, found: 0, ...more });
const made = () => [M('Zelda', 1, [100, 200, 0], { found: 1700000000, sound: 1 }), M('Zelda', 2, [200, 200, 0], { sound: 1 }), M('Zelda', 3, [-3000, 200, 4000]), M('Rauru', 1, [0, 1000, 0], { found: 1700000500 }), M('Kohga', 1, [0, -500, 0])];
const near = (a, b, by) => Math.abs(a - b) <= by;

async function onTheMap() {
  const pc = desk({ memories: made(), feed: 0 }), said = [];
  const w = pc.open({ setDone: () => said.push('setDone'), doneChanged: () => said.push('doneChanged') });
  const TYPES = loadParts(['core.js'], ['TYPES'], { FAR_SCALE: 0.1, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2 }).TYPES;
  const others = [{ type: 'korok', name: 'Korok', layer: 'surface', pos: [0, 0, 0] }], state = w('state');
  Object.assign(state, { markers: others.concat(w('voiceMarkers()')), states: '', mapShown: '', hideDone: false, enabled: { voice: true, korok: true }, solo: null, scale: 1, live: null });
  state.done = `0${w('voiceDone()')}`;
  check('their done flags in the order of their markers', w('voiceDone()') === '10010' && state.markers.slice(1).map((m) => m.vid).join() === 'zelda-1,zelda-2,zelda-3,rauru-1,kohga-1', w('voiceDone()'));

  const map = loadParts(['markers.js'], ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'pinnedHere', 'EVERY_LAYER', 'markerShown'],
    { state, TYPES, focusActive: () => false, isFocused: () => false, focusKeeps: () => true, SHRINE_FOUND: 2, dungeonShows: () => false });
  const shown = () => state.markers.map((m, i) => (map.markerShown(i) ? m.vid || m.type : null)).filter(Boolean).join();
  check('Show undiscovered off: on the map only what was found', shown() === 'zelda-1', shown());
  state.hideDone = true;
  check('... also with Hide completed on (it is there to be played again)', shown() === 'zelda-1', shown());
  state.hideDone = false;
  state.showUndiscovered = true;
  check('Show undiscovered on: all of its layer', shown() === 'korok,zelda-1,zelda-2,zelda-3', shown());
  state.layer = 'depths';
  check('... each on its own layer', shown() === 'kohga-1', shown());
  state.layer = 'surface';
  state.enabled.voice = false;
  check('switched off in the Legend: none', shown() === 'korok', shown());
  state.enabled.voice = true;

  // Quick search and Find, which ask the same (togglesShow).
  const el = { search: { value: 'secret' }, searchres: { hidden: true, innerHTML: '', querySelectorAll: () => [] } };
  const S = loadParts(['search.js'], ['searchable', 'searchWords', 'search', 'SEARCH_ROWS', 'searchText', 'runSearch'],
    { state, TYPES, $: (id) => el[id], togglesShow: map.togglesShow, regionOf: () => '', regionWords: () => '', lootShown: () => false, lootOf: () => '', lootItems: () => [], escapeHtml: (s) => s, compendiumByActor: new Map(),
      book: { entries: [] }, layerOf: () => 'surface', smallIcon: () => '', voiceIconUrl: () => '', voiceNo: w('voiceNo'), pinSearch: () => 0 });
  const found = () => { S.runSearch(); return S.search.markers.map((e) => e.m.vid).join(); };
  check('Quick search, on: by its title', found() === 'zelda-1,zelda-2,zelda-3,rauru-1,kohga-1', found());
  el.search.value = 'kohga 001';
  check('... and by its narrator and number', found() === 'kohga-1', found());
  el.search.value = 'secret';
  state.showUndiscovered = false;
  check('... off: only what was found, and no title of another', found() === 'zelda-1,rauru-1' && !/Secret (Zelda [23]|Kohga)/.test(el.searchres.innerHTML), [found(), el.searchres.innerHTML]);

  // The area under a title, and what a search finds it by, is the official app's, not the game's map area as for the other icons.
  const { regionOf: region, regionWords: words } = loadParts(['search.js'], ['regionLabels', 'AREA_ENDS', 'regionOf', 'LARGE_REGION', 'regionWords', 'nearestRegion'],
    { placeName: (r) => r.name, state: { markers: [{ type: 'location', cat: 'Region', layer: 'surface', name: 'Faron', pos: [0, 0, 0] }] } });
  const grave = desk({ memories: [M('Zelda', 62, [1, 0, 0], { area: 'Central Hyrule' })], feed: 0 }).open();
  check('a memory\'s area is its own; another icon\'s is the game\'s', region(grave('voice.list[0]')) === 'Central Hyrule' && region(grave('voiceMarkers()')[0]) === 'Central Hyrule'
        && words(grave('voiceMarkers()')[0]) === 'Central Hyrule' && region({ layer: 'surface', pos: [1, 0, 0], region: 'Lake Hylia' }) === 'Lake Hylia',
        [region(grave('voice.list[0]')), region(grave('voiceMarkers()')[0]), words(grave('voiceMarkers()')[0])]);

  // The news: one found. The page's start is none.
  said.length = 0;
  w('globalThis').news = [];
  w('voiceFound = (ids) => { news.push(...ids); }');
  w('takeVoice')(pc.public());
  check('nothing changed: no work', said.length === 0 && w('news').length === 0, said);
  pc.memories[1].found = 1700001000;
  w('takeVoice')(pc.public());
  check('one found: told, and the map\'s flags with it', w('news').join() === 'zelda-2' && said.join() === 'setDone,doneChanged' && w('voiceDone()') === '11010', [w('news'), said]);
  pc.memories.forEach((m) => { m.found = 0; });
  said.length = 0;
  w('takeVoice')(pc.public());
  check('started over: the flags go, nothing is told as found', w('voiceDone()') === '00000' && said.length === 2 && w('news').length === 1, [said, w('news')]);
}

async function inTheBook() {
  const pc = desk({ memories: made(), feed: 0 }), w = pc.open(), body = { innerHTML: '' };
  w('state').live = null;
  const page = (who) => { w('voice').who = who; w('voiceRender')(body); return body.innerHTML; };
  let html = page('Zelda');
  check('the book: the one found by its title, the others as ??? with their number', html.includes('Secret Zelda 1') && (html.match(/\?\?\?/g) || []).length === 2 && !/Secret Zelda [23]/.test(html) && html.includes('002'), html.length);
  check('... its page can play it', html.includes('data-vmid="zelda-1"') && !html.includes('data-vmid="zelda-2"'));
  check('... and says how many were found of each', html.includes('1 of 3 found') && html.includes('1 of 1 found') && html.includes('0 of 1 found'));
  check('the Depths: all a secret', !page('Kohga').includes('Secret'));
  w('state').showUndiscovered = true;
  html = page('Zelda');
  check('Show undiscovered on: every title, and all can be played', [1, 2, 3].every((n) => html.includes(`Secret Zelda ${n}`)) && html.includes('data-vmid="zelda-2"') && !html.includes('???'));
  check('one without a sound file: a way to add it, no play button', /data-vmid="zelda-3"[^]*?data-vm="add"/.test(html));
  w('voice').sort = 'found';
  pc.memories[2].found = 1800000000;
  w('takeVoice')(pc.public());
  html = page('Zelda');
  check('newest found first', html.indexOf('data-vmid="zelda-3"') < html.indexOf('data-vmid="zelda-1"') && html.indexOf('data-vmid="zelda-1"') < html.indexOf('data-vmid="zelda-2"'));
  const card = w('voiceCardHtml');
  check('an icon\'s card: who tells it, and the player', card({ vid: 'zelda-2' }).includes('Zelda 002') && card({ vid: 'zelda-2' }).includes('data-vpid="zelda-2"') && card({ vid: 'zelda-2' }).includes('_Icon.png'));
  check('... or that there is no sound yet', card({ vid: 'rauru-1' }).includes('No sound file') && !card({ vid: 'rauru-1' }).includes('data-vpid'));

  const say = (on, running, at) => { Object.assign(w('voice'), { on, running, state: at }); return w('voiceSensorWords()')[0]; };
  const words = [say(false, true, null), say(true, false, 0), say(true, true, 0), say(true, true, 1), say(true, true, 2)];
  check('the sensor\'s words, the official page\'s where it has any', JSON.stringify(words) === JSON.stringify(['The sensor is off', 'The sensor is on', 'Searching for voice memory…', 'Searching for voice memory…', 'Voice memory detected nearby.']), words);
}

// What the page does with what comes and is asked for.
async function around() {
  const pc = desk({ memories: made(), feed: 0 }), w = pc.open({ shown: [] });
  check('at the start: the three portraits asked for at once', w.pictures.length === 3 && ['Zelda', 'Raul', 'Assassin'].every((s) => w.pictures.some((u) => u.includes(s) && u.endsWith('_Icon.png'))), w.pictures);
  w('takeVoice')(pc.public());
  check('... once', w.pictures.length === 3, w.pictures);

  // The words beside the sensor when only the game starts or ends: its state is 0 before and after.
  w('voiceSensorUI = () => { shown.push(voiceSensorWords()[0]); }');
  const news = (running) => w('noteVoice')({ voice: [0, pc.ver], running });
  for (const running of [false, false, true, true, false]) news(running);
  check('the game starts, and ends: the sensor\'s words follow', JSON.stringify(w('shown')) === JSON.stringify(['The sensor is on', 'Searching for voice memory…', 'The sensor is on']), w('shown'));

  // "Show on the map" with others pinned, which alone the map shows then.
  const did = [], open = (keeps) => pc.open({ focusKeeps: () => keeps, keyOf: (m) => `key ${m.vid}`, focusChanged: () => did.push('changed'), focusMarker: (i) => did.push(i), openCard: () => did.push('card'), savePrefs() {}, renderFilters() {} });
  for (const keeps of [true, false]) {
    const x = open(keeps);
    did.length = 0;
    x('state').markers = [{ type: 'korok' }].concat(x('voiceMarkers()'));
    await x('voiceDo')('show', 'zelda-2');
    const pins = [...x('focus').icons].join();
    check(keeps ? 'shown on the map: gone to, nothing pinned' : '... while the map shows only what is pinned: pinned with it, then gone to', did.join() === (keeps ? '2,card' : 'changed,2,card') && pins === (keeps ? '' : 'key zelda-2'), [did, pins]);
  }

  // Their places asked for on the map, with the kind switched off in the Legend: on again, or the map would only move.
  for (const [act, on] of [['show', false], ['journey', false], ['journey', true]]) {
    const x = open(true);
    did.length = 0;
    x('globalThis').savePrefs = () => did.push('kept');
    x('globalThis').renderFilters = () => did.push('legend');
    x('state').markers = x('voiceMarkers()');
    x('state').enabled.voice = on;
    x('voice').who = 'Zelda';
    await x('voiceDo')(act, 'zelda-1');
    check(`${act === 'show' ? 'one shown on the map' : 'a journey'} with the kind ${on ? 'on in the Legend: nothing to change' : 'off in the Legend: switched on, and kept'}`, x('state').enabled.voice === true
      && did.join() === (on ? '' : 'kept,legend') + (act === 'show' ? ',0,card' : '') && x('voiceGuiding()') === (act === 'journey'), [did, x('state').enabled]);
    x('voiceClose')();
  }

  // Inside a temple: on that one's map, on its floor (dungeon.js reads both off the marker).
  const inside = pc.open({ dungeonAt: (p) => (p[0] === 0 && p[1] > 0 ? { key: 'LargeDungeonWind', floor: 3 } : null) })('voiceMarkers()');
  check('one inside a temple says which and on what floor, another nothing', inside.filter((m) => 'dungeon' in m || 'floor' in m).map((m) => [m.vid, m.dungeon, m.floor].join()).join(' ') === 'rauru-1,LargeDungeonWind,3', inside);
  // The ring round the icon of the one that has the word: where the map shows that icon, by the map's own rule (markers.js), and
  // as large as it is. (How it looks, comes and goes: test_voicering.js.)
  const drawn = [], pins = new Set(), dungeonShows = (m) => m.dungeon === g('state').dungeon.key && m.floor === g('state').dungeon.floor;
  const g = pc.open({ dungeonAt: (p) => (p[0] === 0 && p[1] > 0 ? { key: 'LargeDungeonWind', floor: 3 } : null), toScreen: (x, z) => [2 * x, z], iconScale: () => 0.8, markerShown: (i) => map.markerShown(i),
    frameAnimated: false, GLR: { RING_POINTS: 128, soundRing: (x, y, k) => drawn.push([x, y, +k.toFixed(3)].join()) } });
  const map = loadParts(['markers.js'], ['HIDE_DONE_KINDS', 'discovered', 'togglesShow', 'pinnedHere', 'EVERY_LAYER', 'HOVER_GROW', 'markerShown'],
    { state: g('state'), TYPES: loadParts(['core.js'], ['TYPES'], { FAR_SCALE: 0.3, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2 }).TYPES, focusActive: () => pins.size > 0, isFocused: (m) => pins.has(m.vid), focusKeeps: (m) => !pins.size || pins.has(m.vid), SHRINE_FOUND: 2, dungeonShows });
  g('globalThis').HOVER_GROW = map.HOVER_GROW;
  const usual = { markers: [{ type: 'korok', layer: 'surface', pos: [0, 0, 0] }].concat(g('voiceMarkers()')), done: `0${g('voiceDone()')}`, states: '', mapShown: '', hideDone: false, solo: null, enabled: { voice: true }, hideIcons: false, selected: -1, scale: 1 };
  const ring = (id, layer, dungeon = null, more = {}) => {
    drawn.length = 0;
    Object.assign(g('state'), usual, { layer, dungeon }, more);
    g('vring').told.clear();
    if (id) g('vring').told.set(id, { on: true, at: 7, from: 0 });
    g('drawVoiceTold')(7.5);
    return drawn.join(' ');
  };
  const floor = (n) => ({ key: 'LargeDungeonWind', floor: n });
  const got = [ring(null, 'surface'), ring('zelda-1', 'surface'), ring('zelda-1', 'sky'), ring('zelda-1', 'surface', floor(3)), ring('rauru-1', 'sky'), ring('rauru-1', 'sky', floor(3)), ring('rauru-1', 'sky', floor(2))];
  check('the ring of a memory: round its icon, where the map has the icon, on its floor in a temple', JSON.stringify(got) === JSON.stringify(['', '200,0,0.8', '', '', '0,0,0.8', '0,0,0.8', '']), got);
  const with_ = (more) => ring('zelda-1', 'surface', null, more), none = [{ scale: 0.29 }, { enabled: { voice: false } }, { solo: 'korok' }, { hideIcons: true }].map(with_);
  check('... none round nothing: zoomed out too far for the icon, its kind off in the Legend, another one alone, the icons hidden', none.join('') === '' && with_({ scale: 0.3 }) === '200,0,0.8', none);
  pins.add('zelda-2');
  const others = with_({});
  pins.add('zelda-1');
  check('... while others are pinned: none; pinned itself: at every zoom, as its icon is', others === '' && with_({ scale: 0.1 }) === '200,0,0.8', [others, with_({ scale: 0.1 })]);
  pins.clear();
  // (the icon is drawn 1.4 times as large under the mouse, and after "Show on the map": 0.8 x 1.4)
  const grown = [with_({ selected: 1 }), with_({ selected: 2 })];
  check('... and grown with its icon under the mouse, not with another', grown.join(' ') === '200,0,1.12 200,0,0.8', grown);
  Object.assign(g('state'), { hideIcons: true });
  g('vring').told.set('zelda-1', { on: false, at: 7, from: 0 });
  g('drawVoiceTold')(8);
  check('... one that is over is let go where nothing shows too', g('vring').told.size === 0);
  const main = fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'main.js'), 'utf8');
  check('... for which main() takes the temples\' maps first', main.indexOf('setDungeons(state.dungeonList)') > 0 && main.indexOf('setDungeons(state.dungeonList)') < main.indexOf('concat(voiceMarkers())'));

  // The server's file in trouble (voicememories.Memories): said on the page, or nothing.
  const body = { innerHTML: '' }, page = (more) => { w('takeVoice')({ ...pc.public(), ...more }); w('voiceRender')(body); return body.innerHTML; };
  check('all well: no word of it', !page({}).includes('vinote') && !page({ held: false, aside: [] }).includes('vinote'));
  check('its file held by another program: said, and not that there are no sounds yet', page({ held: true, aside: [] }).includes('Another program has') && !page({ held: true, memories: pc.public().memories.map((m) => ({ ...m, sound: undefined })) }).includes('vmintro')
    && page({ held: false, memories: pc.public().memories.map((m) => ({ ...m, sound: undefined })) }).includes('vmintro'));
  // Held at the start, and then read: what the player had found long ago is no news.
  const h = desk({ memories: made(), feed: 0 }), x = h.open(), all = h.public();
  x('voiceMarkers()');
  await h.run(100);
  x('takeVoice')({ ...all, ver: 2, on: false, held: true, memories: all.memories.map((m) => ({ ...m, found: 0, sound: undefined })) });
  x('takeVoice')({ ...all, ver: 3, held: false });
  await h.run(100);
  check('its file read at last: what had been found is there, and not told as found now', x('voiceDone()') === '10010' && !x('vsheet').id && !x('vsheet').queue.length, [x('voiceDone()'), x('vsheet')]);
  x('takeVoice')({ ...all, ver: 4, memories: all.memories.map((m) => (m.id === 'kohga-1' ? { ...m, found: 1700000900 } : m)) });
  check('... one found after that is', x('vsheet').id === 'kohga-1', x('vsheet'));
  // The sensor's switch refused by the server.
  const no = pc.open({ postJSON: async () => ({ ok: false, error: 'held' }), getJSON: async (url) => { asked.push(url); return pc.public(); } }), asked = [], box = { checked: true, dataset: { vmset: 'on' } };
  no('book').view = 'voice';
  await no.$('bookbody').fire('input', { target: box });
  check('the sensor\'s switch refused: back as it was, and the page looks why', box.checked === false && asked.join() === '/api/voice', [box, asked]);
  const panel = fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'panel.js'), 'utf8');
  check('(the new kinds of the Legend are looked at as panel.js loads)', /^presetNewKinds\(\);\r?$/m.test(panel));
  check('... or broken and set aside: said, with its name', /could not read[^<]*voice\.json\.unread2/.test(page({ held: false, aside: ['voice.json.unread', 'voice.json.unread2'] })), body.innerHTML.slice(0, 600));
}

// The Legend's switch of a kind that an update brought, for who has saved ones without it (panel.js presetNewKinds).
function newInTheLegend() {
  const TYPES = loadParts(['core.js'], ['TYPES'], { FAR_SCALE: 0.1, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2 }).TYPES;
  const kinds = Object.keys(TYPES).filter((k) => TYPES[k].legend !== false), others = kinds.filter((k) => k !== 'voice');
  const after = (saved) => {
    const enabled = { ...Object.fromEntries(kinds.map((k) => [k, TYPES[k].on])), pinned: true, ...saved };
    const P = loadParts(['panel.js'], ['LEGEND_PLACES', 'LEGEND_COLLECT', 'legendKinds', 'presetOf', 'presetNow', 'presetNewKinds'],
      { TYPES, state: { enabled }, localStorage: { getItem: () => (saved ? JSON.stringify(saved) : null) } });
    const were = { ...enabled };
    P.presetNewKinds();
    return [enabled.voice, P.presetNow(), kinds.filter((k) => k !== 'voice' && enabled[k] !== were[k]).join()];
  };
  const preset = (k) => { const P = loadParts(['panel.js'], ['LEGEND_PLACES', 'LEGEND_COLLECT', 'legendKinds', 'presetOf'], { TYPES, state: { enabled: Object.fromEntries(kinds.map((x) => [x, false])) } }); return { ...Object.fromEntries(others.map((x) => [x, !!P.presetOf(k)(x)])), pinned: k !== 'none' }; };
  const got = Object.fromEntries(['all', 'places', 'collect', 'pinned', 'none'].map((k) => [k, after(preset(k))]));
  check('None, Pinned only or Places chosen before the update: the new kind is off, and that is chosen still', ['none', 'pinned', 'places'].every((k) => got[k][0] === false && got[k][1] === k), got);
  check('... Everything or Collectibles: on', ['all', 'collect'].every((k) => got[k][0] === true && got[k][1] === k), got);
  check('... a choice of the player\'s own, or none yet: on', after({ ...preset('all'), korok: false, shrine: false })[0] === true && after(null)[0] === true && after({})[0] === true);
  check('... and no other kind is touched, whatever was chosen', [...Object.values(got), after({ ...preset('all'), korok: false }), after(null), after({}), after({ ...preset('places'), voice: true })].every((g) => g[2] === ''), got);
  check('... switched by the player since: as they have it', after({ ...preset('none'), voice: true })[0] === true && after({ ...preset('all'), voice: false })[0] === false);
}

// The memory that has the word, in both windows, from its sheet on until it is told, not while it is paused: round its icon on the map stands
// its ring all that time, and on its sheet a green one opens at once and with every beat of 2.5 s after it.
async function rings() {
  const pc = desk({ memories: made().map((m) => ({ ...m, found: 0, sound: m.sound || +(m.who === 'Rauru') })), sounds: { 'zelda-1': { length: 10, about: { long: 10 } }, 'zelda-2': { length: 6, about: { long: 6 } }, 'rauru-1': { length: 6, about: { long: 6 } } } });
  const windows = [pc.open(), pc.open({ compact: true })], began = windows.map(() => []), turned = windows.map(() => []);
  windows.forEach((w, k) => {
    Object.assign(w('globalThis'), { began: (...a) => began[k].push(a), turned: (id, on) => turned[k].push([id, on, pc.t]) });
    w('voiceWaves = (where, times) => { if (where === ".vbhead") began(vring.id, times[0] * 1000); }');
    w('{ const turn = voiceToldTurn; voiceToldTurn = (id, on) => { if (id) turned(id, on); turn(id, on); }; }');
  });
  await pc.run(500);
  // (the rings on the map that came, +, and went, -, since the last time asked, and the seconds after the first of them)
  const onMap = () => {
    const out = turned.map((list) => { const all = list.splice(0); return all.map(([id, on, t]) => `${on ? '+' : '-'}${id} ${((t - all[0][2]) / 1000).toFixed(1)}`).join(', '); });
    return out[0] === out[1] ? out[0] : out.join(' | ');
  };
  let stood;
  // (what opened since the last time asked, in both windows: whose, and how many seconds after the first one; that one within a tenth
  // of what set it off, the time a live reading takes to bring the news)
  let t0 = pc.t;
  const since = () => {
    const out = began.map((list) => { const all = list.splice(0), from = all.length ? all[0][1] : 0; return (all.length && !near(from, t0 + 50, 60) ? `(${from - t0} ms late) ` : '') + all.map(([id, t]) => `${id} ${((t - from) / 1000).toFixed(1)}`).join(', '); });
    t0 = pc.t;
    return out[0] === out[1] ? out[0] : out.join(' | ');
  };
  const find = (...ids) => pc.news(() => { for (const m of pc.memories) if (ids.includes(m.id)) m.found = 5; });
  find('zelda-2');
  await pc.run(30000);
  let seen = since();
  check('found: a green ring as its sheet opens, then every 2.5 s until it is told (3.5 s of the sheet and its 6)', seen === 'zelda-2 0.0, zelda-2 2.5, zelda-2 5.0, zelda-2 7.5', seen);
  stood = onMap();
  check('... and the one on the map there all that time', stood === '+zelda-2 0.0, -zelda-2 9.5', stood);
  find('zelda-3');
  await pc.run(30000);
  seen = since();
  stood = onMap();
  check('found without a sound: while its sheet says so', seen === 'zelda-3 0.0, zelda-3 2.5' && stood === '+zelda-3 0.0, -zelda-3 3.5', [seen, stood]);
  windows[0]('voicePress')('zelda-1');
  await pc.run(4000);
  windows[1]('voicePress')('zelda-1');
  await pc.run(6000);
  seen = since();
  stood = onMap();
  check('played with its button, then paused: at once, and no more from then on', seen === 'zelda-1 0.0, zelda-1 2.5' && stood === '+zelda-1 0.0, -zelda-1 4.0', [seen, stood]);
  windows[0]('voicePress')('zelda-1');
  await pc.run(3000);
  windows[1]('voicePress')('zelda-2');
  await pc.run(1000);
  seen = since();
  stood = onMap();
  check('... played on: at once again; another one: round that one at once', seen === 'zelda-1 0.0, zelda-1 2.5, zelda-2 3.0' && stood === '+zelda-1 0.0, -zelda-1 3.0, +zelda-2 3.0', [seen, stood]);
  windows[0]('voiceClose')();
  await pc.run(10000);
  stood = onMap();
  check('closed: none', since() === '' && stood === '-zelda-2 0.0', stood);
  const again = async (...ids) => { pc.news(() => pc.memories.forEach((m) => { m.found = 0; })); await pc.run(500); since(); onMap(); find(...ids); };
  await again('zelda-2');
  await pc.run(1500);
  windows[1]('voicePress')('zelda-1');
  await pc.run(30000);
  seen = since();
  stood = onMap();
  check('another one started while a sheet is up: the sheet\'s has it to its end, then that one, at once', seen === 'zelda-2 0.0, zelda-2 2.5, zelda-1 3.5, zelda-1 6.0, zelda-1 8.5, zelda-1 11.0'
    && stood === '+zelda-2 0.0, -zelda-2 3.5, +zelda-1 3.5, -zelda-1 11.5', [seen, stood]);
  await again('zelda-3', 'rauru-1');
  await pc.run(40000);
  seen = since();
  stood = onMap();
  check('two found at once, the first without a sound: the second one\'s ring opens with its sheet, 6.5 s later', seen === 'zelda-3 0.0, zelda-3 2.5, rauru-1 6.5, rauru-1 9.0, rauru-1 11.5, rauru-1 14.0'
    && stood === '+zelda-3 0.0, -zelda-3 3.5, +rauru-1 6.5, -rauru-1 16.0', [seen, stood]);
  // (10 and 6 s long, and 2.2 s of the way to each place before)
  windows[0]('voiceJourney')(['zelda-1', 'rauru-1']);
  await pc.run(40000);
  seen = since();
  stood = onMap();
  check('a journey: round the place it goes to, from the start of the way there until its memory is told, then round the next', seen === 'zelda-1 0.0, zelda-1 2.5, zelda-1 5.0, zelda-1 7.5, zelda-1 10.0, rauru-1 12.2, rauru-1 14.7, rauru-1 17.2, rauru-1 19.7'
    && stood === '+zelda-1 0.0, -zelda-1 12.2, +rauru-1 12.2, -rauru-1 20.4', [seen, stood]);
  windows[0]('voicePress')('zelda-1');
  await pc.run(4000);
  const late = pc.open(), lit = () => [...late('vring').told].map(([id, r]) => `${id} ${r.on}`).join();
  await pc.run(500);
  const there = [late('vring').id, lit()];
  await pc.run(6500);
  check('a window opened while one is told: its ring there too, and gone with the others at the end', there.join() === 'zelda-1,zelda-1 true' && late('vring').id === null && lit() === 'zelda-1 false', [there, late('vring').id, lit()]);
  late.close();
  since();
  onMap();
  for (const w of windows) w('voicePrefs').auto = false;
  await again('zelda-2');
  await pc.run(4500);
  windows[0]('voicePress')('zelda-2');
  await pc.run(30000);
  seen = since();
  stood = onMap();
  check('not told by itself (a switch of the player\'s): none after the sheet, and at once with the play button', /^zelda-2 0\.0, zelda-2 2\.5, zelda-2 4\.[45], zelda-2 (6\.9|7\.0), zelda-2 9\.[45]$/.test(seen) && /^\+zelda-2 0\.0, -zelda-2 3\.5, \+zelda-2 4\.[45], -zelda-2 10\.[45]$/.test(stood), [seen, stood]);

  // The canvas behind the sensor's icon: the ring's frames one after another, as wide as the screen's pixels have it, then nothing.
  const canvas = (more = {}) => ({ clientWidth: 88, width: 300, height: 150, isConnected: true, put: [], getContext() { return { putImageData: (im) => this.put.push(im) }; }, ...more });
  let list = [canvas()];
  const w = pc.open({ devicePixelRatio: 1.5, document: { querySelector: () => null, querySelectorAll: (q) => (q === '.vsensor .vsens canvas' ? list : []), addEventListener() {}, createElement: () => ({}), visibilityState: 'visible' } });
  w('voiceRingPicture = (n, frames, ground) => { ground_ = String(ground); return `${n}: ${frames.join("+")}`; }');
  w('voicePulsePart = () => ready');
  w('globalThis').ready = true;
  const wave = async (times, ms) => { w('voiceWaves')('.vsensor', times); await pc.run(ms); return list[0].put.join(', '); };
  const frames = (from, to, more = () => '') => Array.from({ length: to - from + 1 }, (_, k) => `132: ${from + k}${more(from + k)}`).join(', '), sec = () => pc.t / 1000;
  let put = await wave([sec()], 3000);
  check('on a page: each of the ring\'s frames once, in the screen\'s own pixels, and at the end an empty picture', put === `${frames(0, 30)}, 132: ` && list[0].width === 132 && list[0].height === 132, [put, list[0].width]);
  const css = fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'style.css'), 'utf8'), rgb = (re) => (re.exec(css) || []).slice(1, 4).join();
  const foot = rgb(/\.vmfoot \{[^}]*background: rgba\((\d+), (\d+), (\d+), \.97\)/), sheet = rgb(/--glass-hi: rgba\((\d+), (\d+), (\d+), \.9\)/);
  check('... on the ground it stands on: the foot of the page, and the sheet', w('ground_') === foot && String(w('VOICE_GROUND')['.vbhead']) === sheet && /#voicebar \{[^}]*background: var\(--glass-hi\)/.test(css) && foot !== sheet, [w('ground_'), foot, sheet]);
  list = [canvas()];
  put = await wave([sec(), sec() + 0.3], 3000);
  // (0.3 s are nine frames; where the clock stands on the edge of one, its sums may take the second ring for a frame younger)
  const both = put.split(', ').map((s) => s.slice(5).split('+').filter(Boolean).map(Number)), many = both.map((f) => f.length).join('');
  check('... two of them 0.3 s apart, no picture twice', /^1{9,10}2{21,25}1{8,9}0$/.test(many) && both.every((f) => f.length < 2 || f[0] - f[1] === 9 || f[0] - f[1] === 10) && new Set(both.map(String)).size === both.length
    && both[0][0] === 0 && both.at(-2)[0] === 30, put);
  list = [canvas()];
  await wave([sec()], 400);
  const cut = list[0].put.length;
  put = await wave([sec()], 3000);
  check('... a later one begun meanwhile: that one alone from then on', cut >= 12 && cut <= 13 && put.endsWith(`${frames(0, 30)}, 132: `) && list[0].put.length === cut + 32, [cut, put]);
  list = [canvas()];
  await wave([sec()], 400);
  list[0].isConnected = false;
  await pc.run(3000);
  check('... the sheet gone: no more of it', list[0].put.length <= 13, list[0].put.length);
  list = [canvas({ clientWidth: 0 })];
  check('... not shown: nothing drawn', await wave([sec()], 3000) === '' && list[0].width === 300);
  list = [canvas()];
  w('globalThis').ready = false;
  w('voiceWaves')('.vsensor', [sec()]);
  await pc.run(210);
  w('globalThis').ready = true;
  await pc.run(3000);
  check('... the ring\'s picture slow to come: from then on', list[0].put.join(', ') === `${frames(+list[0].put[0].split(' ')[1], 30)}, 132: ` && /^132: [67]$/.test(list[0].put[0]), list[0].put);
  // Minimised, the window gets no frames at all, for hours perhaps, while the sensor beats on.
  const waiting = new Map(), h = pc.open({ requestAnimationFrame: (fn) => (waiting.set(waiting.size + 1, fn), waiting.size), cancelAnimationFrame: (id) => waiting.delete(id),
    document: { querySelector: () => null, querySelectorAll: (q) => (q === '.vsensor .vsens canvas' ? list : []), addEventListener() {}, createElement: () => ({}), visibilityState: 'hidden' } });
  h('voiceRingPicture = () => ""');
  h('voicePulsePart = () => true');
  list = [canvas()];
  for (let k = 0; k < 6; k++) { h('voiceWaves')('.vsensor', [sec()]); await pc.run(2500); }
  check('... the window minimised: one step waits for it to be shown, not one of every beat', waiting.size === 1, waiting.size);
}

// The picture of a place: the map's own tiles, laid so that the place is in the middle of it, and nothing of it bare. Several of them
// stand once more behind, a pixel larger on each side: where two meet inside a pixel of a scaled screen, a thin dark line showed.
function picture() {
  const w = desk({ memories: made(), feed: 0 }).open({ variant: (layer, cr) => `${layer} ${cr}&` });
  let bad = null, n = 0, several = 0;
  for (const [x, z] of [[0, 0], [-194, -748], [3999.5, 2000], [-5000, -3999], [1000, 1000], [4711, -1234]]) {
    for (const [wide, high, level] of [[96, 54, 2], [390, 116, 1], [300, 300, 0]]) {
      const css = w('voiceMapCss')({ pos: [x, 0, z], layer: 'surface' }, wide, high, level), side = C.SECTION * C.LEVELS[level];
      const all = [...css.matchAll(/url\('\/tiles\/surface\/(\d)\/(\d\d)-(\d\d)\.png\?v=([^']*)'\) (-?\d+)px (-?\d+)px \/ ([\d.]+)px ([\d.]+)px no-repeat/g)]
        .map((t) => ({ url: `${t[1]} ${t[2]}-${t[3]} ${t[4]}`, level: +t[1], col: +t[2], row: +t[3], v: t[4], x: +t[5], y: +t[6], w: +t[7], h: +t[8] }));
      const tiles = all.slice(0, Math.ceil(all.length / 2)), behind = all.slice(tiles.length);
      const cover = (px, py) => tiles.some((t) => px >= t.x - 1 && px <= t.x + side + 1 && py >= t.y - 1 && py <= t.y + side + 1);
      const right = tiles.every((t) => t.level === level && near(t.x, (t.col * C.SECTION + C.X0 - x) * C.LEVELS[level] + wide / 2, 0.51) && near(t.y, (t.row * C.SECTION + C.Z0 - z) * C.LEVELS[level] + high / 2, 0.51)
        && t.v === encodeURIComponent(`surface ${t.col.toString().padStart(2, '0')}-${t.row.toString().padStart(2, '0')}&`) && t.w === side && t.h === side);
      const again = tiles.length === 1 ? !behind.length : behind.length === tiles.length && tiles.every((t, k) => { const o = behind[k]; return o.url === t.url && o.x === t.x - 1 && o.y === t.y - 1 && o.w === side + 2 && o.h === side + 2; });
      n++;
      several += tiles.length > 1;
      if (!tiles.length || !right || !again || css.split('url(').length !== all.length + 1 || ![[0, 0], [wide, 0], [0, high], [wide, high], [wide / 2, high / 2]].every(([a, b]) => cover(a, b)) || !css.startsWith(`width:${wide}px;height:${high}px;background:`)) bad = bad || [x, z, wide, high, level, css];
    }
  }
  check(`a place's picture, ${n} of them: the place in the middle, all of it covered, in this save's state; ${several} of several tiles, each with a larger one behind it`, !bad && several > 5 && several < n, bad || [several, n]);
  const edge = w('voiceMapCss')({ pos: [-5999, 0, -4999], layer: 'surface' }, 390, 116, 1);
  check('... at the map\'s corner: no tile there is none of', !/\/(-\d|1[2-9]-|\d\d-1\d)/.test(edge) && edge.includes('/tiles/surface/1/00-00.png'), edge);
}

// The picture of what a memory is about, where the player's film gave one: on the card of its icon, on the sheet of one just found and in
// the book's list; the narrator's portrait or the piece of the map where there is none.
async function whatItIsAbout() {
  const memories = [M('Zelda', 1, [100, 200, 0], { found: 1700000000, sound: 1, scene: 'zelda-1.0a1b2c3d.jpg' }), M('Zelda', 2, [200, 200, 0], { sound: 1, scene: 'zelda-2.99887766.jpg' }), M('Zelda', 3, [300, 200, 0], { found: 1700000001, sound: 1 })];
  const mine = '/api/voice/scene?id=zelda-1&v=0a1b2c3d', pc = desk({ memories, feed: 0 }), w = pc.open(), small = pc.open({ COMPACT: true }), said = (x) => x('voiceCardHtml')({ vid: 'zelda-1' });
  check('the card: the picture, with the narrator\'s face and the number on it', [w, small].every((x) => said(x).includes(`<img src="${mine}"`) && said(x).includes(x('voiceFaceHtml')('Zelda')) && said(x).includes('<span>Zelda 001</span>') && said(x).includes('data-vpid="zelda-1"')), said(w));
  const none = w('voiceCardHtml')({ vid: 'zelda-3' });
  check('... without one: the portrait, as before', !none.includes('scene') && none.includes(`<img src="${w('voicePic')('Zelda', 'Icon')}"`) && none.includes('<span>Zelda 003</span>'), none);

  const list = () => { w('voice').who = 'Zelda'; w('voiceRender')(w.$('bookbody')); return Object.fromEntries(w.$('bookbody').innerHTML.split('<div class="vmrow').slice(1).map((s, k) => [k + 1, s])); };
  let rows = list();
  check('the list: the picture, asked for once it is seen; without one the piece of the map', rows[1].includes(`<img src="${mine}" alt="" loading="lazy">`) && !rows[1].includes('/tiles/') && rows[3].includes('/tiles/surface/') && !rows[3].includes('scene'), [rows[1], rows[3]]);
  check('... of one not found yet: none, as it would give it away', !rows[2].includes('scene') && !w.$('bookbody').innerHTML.includes('zelda-2.') && rows[2].includes('???'), rows[2]);
  w('state').showUndiscovered = true;
  rows = list();
  check('... but with Show undiscovered on', rows[2].includes('/api/voice/scene?id=zelda-2&v=99887766'), rows[2]);

  // Just found: the sheet, in the app's window; the Compact window has no room for it.
  const sheet = async (x, id) => { x('voicePrefs').auto = false; x('voiceFound')([id]); await pc.run(100); const html = x.$('voicebar').innerHTML; x('voiceClose')(); await pc.run(100); return html; };
  const got = [await sheet(w, 'zelda-1'), await sheet(w, 'zelda-3'), await sheet(small, 'zelda-1')];
  check('the sheet of one just found: the picture; without one the piece of the map with its icon', got[0].includes(`<div class="vbpic vscene"><img src="${mine}"`) && !got[0].includes('/tiles/') && got[1].includes('class="vbpic" style="width:390px;height:116px;') && !got[1].includes('scene') && got[0].includes('Voice memory located.'), got);
  check('... not in the Compact window', got[2].includes('Voice memory located.') && !got[2].includes('vbpic'), got[2]);
  w('voiceFound')(['zelda-3']);
  await pc.run(100);
  Object.assign(pc.memories[2], { scene: 'zelda-3.12345678.jpg' });
  w('takeVoice')(pc.public());
  w('voiceBar')();
  check('... one that comes meanwhile: shown', w.$('voicebar').innerHTML.includes('/api/voice/scene?id=zelda-3&v=12345678'), w.$('voicebar').innerHTML.slice(0, 300));
}

// The app's own pictures, taken in the game and fetched once (app/voicepictures.py): they are there for every memory, before the film's; and
// what the book's page says while they are not.
async function ownPictures() {
  const memories = [M('Zelda', 1, [100, 200, 0], { found: 1700000000, sound: 1, scene: 'zelda-1.0a1b2c3d.jpg' }), M('Zelda', 2, [200, 200, 0], { sound: 1 }), M('Zelda', 3, [300, 200, 0], { found: 1700000001 })];
  const pc = desk({ memories, feed: 0 }), w = pc.open(), list = () => { w('voice').who = 'Zelda'; w('voiceRender')(w.$('bookbody')); return w.$('bookbody').innerHTML; };
  const said = async (photos) => { pc.photos = photos; w('takeVoice')(pc.public()); await pc.run(10); return list(); };
  const url = (n, set) => `/api/voice/photo?id=zelda-${n}&v=${set}`;
  let html = await said({ set: 4 });
  check('the app\'s own pictures: of each memory in the list, before its film\'s, and where it has no sound', html.includes(`<img src="${url(1, 4)}" alt="" loading="lazy">`) && html.includes(url(3, 4)) && !html.includes('scene') && !html.includes('/tiles/'), html);
  check('... not of one not found yet', !html.includes('zelda-2') && !/Get them|Try again|Fetching/.test(html), html);
  check('... on the card', w('voiceCardHtml')({ vid: 'zelda-3' }).includes(`<div class="vcard vscene"><img src="${url(3, 4)}"`), w('voiceCardHtml')({ vid: 'zelda-3' }));
  w('voicePrefs').auto = false;
  w('voiceFound')(['zelda-3']);
  await pc.run(100);
  check('... and on the sheet of one just found', w.$('voicebar').innerHTML.includes(`<div class="vbpic vscene"><img src="${url(3, 4)}"`), w.$('voicebar').innerHTML);
  w('takeVoice')({ ...pc.public(), photos: { set: 5 } });
  w('voiceBar')();
  check('... a newer set under another address, at once', w.$('voicebar').innerHTML.includes(url(3, 5)), w.$('voicebar').innerHTML);
  w('voiceClose')();

  html = await said({ set: 0, state: 'getting', error: '', mb: 14 });
  check('while they are fetched: said so, and the film\'s meanwhile', html.includes('Fetching the pictures') && html.includes('/api/voice/scene?id=zelda-1') && html.includes('/tiles/surface/'), html);
  html = await said({ set: 0, state: 'failed', error: 'no connection to GitHub', mb: 14 });
  check('they could not be fetched: why, and a try again', html.includes('could not be fetched (no connection to GitHub). <a data-vm="photos">Try again</a>'), html);
  html = await said({ set: 0, state: 'none', error: '', mb: 14 });
  check('none fetched, as the player wants no checks for updates: how many MB they have, and from where', html.includes('<a data-vm="photos">Get them</a> (14 MB from GitHub, once)'), html);
  html = await said({ set: 3, state: 'failed', error: 'x', mb: 14 });
  check('an older set there, the newer not to be had: nothing is said, and the older shows', !/Get them|Try again|Fetching/.test(html) && html.includes(url(1, 3)), html);
  html = await said({ set: 0, state: 'none', error: '', mb: 0 });
  check('... nor where the app knows of none', !/Get them|Try again|Fetching/.test(html), html);
  const asked = [];
  w('globalThis').asked = asked;
  w('postJSON = async (url) => { globalThis.asked.push(url); return { ok: true }; }');
  const pressed = w('voiceDo')('photos');
  await pc.run(500);
  await pressed;
  check('its button: they are fetched', asked.join() === '/api/voice/photos', asked);
}

async function whoSounds() {
  for (const lag of [0, 1, 3, 50]) {
    const pc = desk({ memories: made(), feed: 0 }), a = pc.open(), b = pc.open({ compact: true }), got = [];
    a('voiceMine()').then((x) => got.push(['a', x]));
    await pc.run(lag);
    b('voiceMine()').then((x) => got.push(['b', x]));
    await pc.run(200);
    const mine = got.filter((g) => g[1]).map((g) => g[0]);
    check(`both windows ask within ${lag} ms: one of them is told yes`, got.length === 2 && mine.length === 1, got);
    const [one, two] = mine[0] === 'a' ? [a, b] : [b, a];
    let kept = true;
    for (let k = 0; k < 8; k++) {
      await pc.run(2500);
      const [x, y] = [one('voiceMine()'), two('voiceMine()')];
      await pc.run(100);
      kept = kept && await x && !await y;
    }
    check('... and the same one every beat after it', kept);
    await pc.run(4200);
    const other = two('voiceMine()');
    await pc.run(100);
    check('... until it asks no more: then the other', await other === true);
  }
}

(async () => {
  picture();
  newInTheLegend();
  for (const part of [onTheMap, inTheBook, around, whatItIsAbout, ownPictures, rings, whoSounds]) await part();
  done();
})();
