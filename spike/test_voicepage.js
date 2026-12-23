// Checks who sees what of the voice memories (app/web/voice.js; the player's rule of 2026-12-22): one not found is shown
// nowhere with "Show undiscovered" off (not on the map, in Quick search, in Find, in the book or on the import page: no title
// gives it away), all of them with it on; one found is on the map and can be played either way, also with Hide completed on.
// And their markers and done flags, which go after the importer's in the same order; the news of one found; the picture of
// its place cut from the map's tiles; what the sensor says; and which of the two windows is to sound.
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
    { state, TYPES, $: (id) => el[id], togglesShow: map.togglesShow, regionOf: () => '', lootShown: () => false, lootOf: () => '', lootItems: () => [], escapeHtml: (s) => s, compendiumByActor: new Map(),
      book: { entries: [] }, layerOf: () => 'surface', smallIcon: () => '', voiceIconUrl: () => '', voiceNo: w('voiceNo'), pinSearch: () => 0 });
  const found = () => { S.runSearch(); return S.search.markers.map((e) => e.m.vid).join(); };
  check('Quick search, on: by its title', found() === 'zelda-1,zelda-2,zelda-3,rauru-1,kohga-1', found());
  el.search.value = 'kohga 001';
  check('... and by its narrator and number', found() === 'kohga-1', found());
  el.search.value = 'secret';
  state.showUndiscovered = false;
  check('... off: only what was found, and no title of another', found() === 'zelda-1,rauru-1' && !/Secret (Zelda [23]|Kohga)/.test(el.searchres.innerHTML), [found(), el.searchres.innerHTML]);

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

  // Inside a temple: on that one's map, on its floor (dungeon.js reads both off the marker).
  const inside = pc.open({ dungeonAt: (p) => (p[0] === 0 && p[1] > 0 ? { key: 'LargeDungeonWind', floor: 3 } : null) })('voiceMarkers()');
  check('one inside a temple says which and on what floor, another nothing', inside.filter((m) => 'dungeon' in m || 'floor' in m).map((m) => [m.vid, m.dungeon, m.floor].join()).join(' ') === 'rauru-1,LargeDungeonWind,3', inside);
  // The gold ring round the icon of the one in the player: on the map that has the icon, the temple's too.
  const rings = [], g = pc.open({ dungeonAt: (p) => (p[0] === 0 && p[1] > 0 ? { key: 'LargeDungeonWind', floor: 3 } : null), dungeonShows: (m) => m.dungeon === g('state').dungeon.key && m.floor === g('state').dungeon.floor,
    GLR: { picture: (c, x, y, sx, sy) => rings.push([x + sx / 2, y + sy / 2].join()), pictureTexture: (c) => c }, toScreen: (x, z) => [x, z], iconScale: () => 1, TYPES: { voice: { size: 38 } } });
  g('voiceMarkers()');
  g('voiceRingTexture = () => "ring"');
  const ring = (id, layer, dungeon = null, more = {}) => {
    rings.length = 0;
    Object.assign(g('state'), { layer, dungeon });
    g('globalThis').rec = id && { id, on: true, ...more };
    g('vnow = rec');
    g('drawVoiceTold')();
    return rings.join(' ');
  };
  const floor = (n) => ({ key: 'LargeDungeonWind', floor: n });
  const got = [ring(null, 'surface'), ring('zelda-1', 'surface'), ring('zelda-1', 'surface', null, { on: false }), ring('zelda-1', 'surface', null, { on: false, done: true }), ring('zelda-1', 'sky'), ring('zelda-1', 'surface', floor(3)),
               ring('rauru-1', 'sky'), ring('rauru-1', 'sky', floor(3)), ring('rauru-1', 'sky', floor(2))];
  check('the ring of the one being told: round its icon where the map has it, on its floor in a temple, until it is told', JSON.stringify(got) === JSON.stringify(['', '100,0', '100,0', '', '', '', '0,0', '0,0', '']), got);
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

// The picture of a place: the map's own tiles, laid so that the place is in the middle of it, and nothing of it bare.
function picture() {
  const w = desk({ memories: made(), feed: 0 }).open({ variant: (layer, cr) => `${layer} ${cr}&` });
  let bad = null, n = 0;
  for (const [x, z] of [[0, 0], [-194, -748], [3999.5, 2000], [-5000, -3999], [1000, 1000], [4711, -1234]]) {
    for (const [wide, high, level] of [[96, 54, 2], [390, 116, 1], [300, 300, 0]]) {
      const css = w('voiceMapCss')({ pos: [x, 0, z], layer: 'surface' }, wide, high, level), side = C.SECTION * C.LEVELS[level];
      const tiles = [...css.matchAll(/url\('\/tiles\/surface\/(\d)\/(\d\d)-(\d\d)\.png\?v=([^']*)'\) (-?\d+)px (-?\d+)px \/ ([\d.]+)px ([\d.]+)px no-repeat/g)];
      const cover = (px, py) => tiles.some((t) => px >= +t[5] - 1 && px <= +t[5] + side + 1 && py >= +t[6] - 1 && py <= +t[6] + side + 1);
      const right = tiles.every((t) => +t[1] === level && near(+t[5], (+t[2] * C.SECTION + C.X0 - x) * C.LEVELS[level] + wide / 2, 0.51) && near(+t[6], (+t[3] * C.SECTION + C.Z0 - z) * C.LEVELS[level] + high / 2, 0.51)
        && t[4] === encodeURIComponent(`surface ${t[2]}-${t[3]}&`) && +t[7] === side);
      n++;
      if (!tiles.length || !right || ![[0, 0], [wide, 0], [0, high], [wide, high], [wide / 2, high / 2]].every(([a, b]) => cover(a, b)) || !css.startsWith(`width:${wide}px;height:${high}px;background:`)) bad = bad || [x, z, wide, high, level, css];
    }
  }
  check(`a place's picture, ${n} of them: the place in the middle, all of it covered, in this save's state`, !bad, bad);
  const edge = w('voiceMapCss')({ pos: [-5999, 0, -4999], layer: 'surface' }, 390, 116, 1);
  check('... at the map\'s corner: no tile there is none of', !/\/(-\d|1[2-9]-|\d\d-1\d)/.test(edge) && edge.includes('/tiles/surface/1/00-00.png'), edge);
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
  for (const part of [onTheMap, inTheBook, around, whoSounds]) await part();
  done();
})();
