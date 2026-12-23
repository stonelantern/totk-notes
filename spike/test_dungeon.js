// Checks the dungeon maps on the page (app/web/dungeon.js, view.js): the view north up, the picture turned and the
// background where the game's frame dump has them, which dungeon
// and floor a point is on (as app/dungeonmaps.py locate), Link's from the game's place list or his position, what the
// view shows of the markers, and when the map turns to a dungeon's and back (Link going in and out, the player
// leaving it by hand).
//
//   node spike/test_dungeon.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const close = (a, b, eps = 1e-6) => Math.abs(a - b) < eps;
const state = { cx: 0, cz: 0, scale: 2, dungeon: null, linkDungeon: null, layer: 'surface', follow: true };
const mapView = { w: 800, h: 600 };
const V = loadParts(['view.js'], ['toScreen', 'toWorld', 'screenDelta'], { state, mapView });

// ---- north up, a dungeon's map too (the game's frame dump: its background, the world's pane, is not turned)
state.cx = 100; state.cz = -50;
state.dungeon = { key: 'LargeDungeonX', floor: 0 };
const p = V.toScreen(110, -50);       // 10 east of the centre
check('a dungeon\'s map is north up: east is right', p[0] === 420 && p[1] === 300, p);
const back = V.toWorld(...p);
check('toWorld undoes toScreen', close(back[0], 110) && close(back[1], -50), back);
check('screenDelta is the move toWorld makes', JSON.stringify(V.screenDelta(30, -12)) === JSON.stringify([15, -6]));
state.dungeon = null;

// ---- shapes: centre, half sizes, the world-to-box rotation (dungeonmaps.shape)
const I = [1, 0, 0, 0, 1, 0, 0, 0, 1];
const area = { c: [0, 50, 0], h: [100, 50, 100], m: I, cyl: false };
const f1 = { c: [0, 10, 0], h: [50, 10, 50], m: I, cyl: false, n: 0, loc: 'LargeDungeonX_1F' };
const f2 = { c: [0, 25, 0], h: [50, 10, 50], m: I, cyl: false, n: 1, loc: 'LargeDungeonX_2F' };
const fb = { c: [0, -10, 0], h: [50, 10, 50], m: I, cyl: false, n: -1, loc: 'LargeDungeonX_B1' };
const dx = { key: 'LargeDungeonX', name: 'X Temple', areas: [area], floorAreas: [f1, f2, fb], default: 0,
             floors: [{ n: 1, label: '2F' }, { n: 0, label: '1F' }, { n: -1, label: 'B1' }],
             turn: [1, 0], origin: [0, 0, 0], k: 6, size: 3000, layer: 'surface' };
const TYPES = { chest: {}, stamp: {}, pin: { pin: true } };
const els = {};
const $ = (id) => (els[id] = els[id] || { hidden: true, textContent: '', dataset: {}, innerHTML: '', querySelectorAll: () => [] });
let entered = 0, left = 0, paused = 0;
const D = loadParts(['dungeon.js'], ['DUNGEONS', 'dungeonView', 'setDungeons', 'shapeLocal', 'inShape', 'shapeDistance',
  'dungeonAt', 'dungeonAtXZ', 'ADDED_KINDS', 'markerDungeon', 'FLOORLESS', 'APP_KINDS', 'NOT_ON_DUNGEON_MAPS', 'dungeonShows', 'dungeonGoTo', 'linkDungeon', 'enterDungeon',
  'leaveDungeon', 'showFloor', 'travelHolds', 'noteDungeon'], {
  state, TYPES, $, mapView, MIN_SCALE: 0.04, MAX_SCALE: 6, WeakMap, performance,
  document: { body: { classList: { toggle() {} } } },
  setLayer: (l) => { state.layer = l; }, draw() {}, escapeHtml: (s) => s,
  following: () => state.follow && !paused, pauseFollow: () => { paused++; },
});
D.floorTabs = () => {};
D.preloadDungeon = () => {};
D.setDungeons([dx]);
check('dungeonAt: in a floor area', JSON.stringify(D.dungeonAt([0, 5, 0])) === '{"key":"LargeDungeonX","floor":0}');
check('dungeonAt: two overlapping, the higher bottom', D.dungeonAt([0, 18, 0]).floor === 1, D.dungeonAt([0, 18, 0]));
check('dungeonAt: in the dungeon but no floor area: the nearest', D.dungeonAt([80, 40, 0]).floor === 1, D.dungeonAt([80, 40, 0]));
check('dungeonAt: outside: none', D.dungeonAt([500, 5, 0]) === null);

// ---- Link: the game's list first, then his position
check('link: the list names the dungeon and its floor', JSON.stringify(D.linkDungeon(
  { pos: [0, 5, 0], place: { keys: ['LargeDungeonX', 'LargeDungeonX_B1'] } })) === '{"key":"LargeDungeonX","floor":-1}');
check('link: the list names the dungeon only: his position\'s floor', D.linkDungeon(
  { pos: [0, 18, 0], place: { keys: ['LargeDungeonX'] } }).floor === 1);
check('link: no list: his position', D.linkDungeon({ pos: [0, 5, 0] }).key === 'LargeDungeonX');
check('link: outside: none', D.linkDungeon({ pos: [900, 5, 0], place: { keys: ['Kakariko'] } }) === null);
check('link: no position: none', D.linkDungeon({ pos: null }) === null);

// ---- what the view shows: the importer's tag, or for what the page adds its place seen from above
state.dungeon = { key: 'LargeDungeonX', floor: 0 };
check('a marker on the floor on view is shown', D.dungeonShows({ type: 'chest', dungeon: 'LargeDungeonX', floor: 0, pos: [0, 0, 0] }));
check('a marker on another floor is not', !D.dungeonShows({ type: 'chest', dungeon: 'LargeDungeonX', floor: 1, pos: [0, 0, 0] }));
check('a marker of no dungeon is not', !D.dungeonShows({ type: 'chest', pos: [0, 5, 0] }));
// (a stamp's height is 0 in the page, notes.js: the dungeon's areas here start at 0, so -300, far under them)
check('a stamp inside seen from above, at height 0 far below the areas, is shown', D.dungeonShows({ type: 'stamp', pos: [10, -300, 10] }));
state.dungeon.floor = 1;
check('... on every floor', D.dungeonShows({ type: 'stamp', pos: [10, -300, 10] }));
check('a stamp outside it seen from above is not', !D.dungeonShows({ type: 'stamp', pos: [500, -300, 10] }));
check('a tracked quest inside is shown', D.dungeonShows({ type: 'quest', pos: [5, 900, 5] }));
check('an importer marker with no tag is not placed by its place', !D.dungeonShows({ type: 'korok', pos: [0, 5, 0] }));
// As the game's dungeon map (frame dumps of 2026-11-24), a shrine inside it on every floor, the dungeon's own icon on
// its floor only, the app's chests on theirs; the world's icons round it, which the game shows, are left out (the
// player, 2026-11-30).
check('a world icon on the dungeon\'s layer, outside it: not', !D.dungeonShows({ type: 'shrine', layer: 'surface', pos: [500, 0, 0] }));
check('...nor a place icon', !D.dungeonShows({ type: 'location', layer: 'surface', pos: [500, 0, 0] }));
check('a world icon with no tag, inside it seen from above: shown at any height',
      D.dungeonShows({ type: 'shrine', layer: 'surface', pos: [10, 400, 10] }) && D.dungeonShows({ type: 'location', layer: 'surface', pos: [10, -50, 10] }));
check('a world icon on another layer: not', !D.dungeonShows({ type: 'shrine', layer: 'sky', pos: [500, 900, 0] }));
check('a chest or a Korok outside the dungeon (the app\'s own kinds): not',
      !D.dungeonShows({ type: 'chest', layer: 'surface', pos: [500, 0, 0] }) && !D.dungeonShows({ type: 'korok', layer: 'surface', pos: [500, 0, 0] }));
const told = (more) => D.dungeonShows({ type: 'voice', layer: 'surface', pos: [10, 5, 10], ...more });
check('a voice memory in it: on its floor only', told({ dungeon: 'LargeDungeonX', floor: state.dungeon.floor }) && !told({ dungeon: 'LargeDungeonX', floor: state.dungeon.floor + 1 }) && !told({ dungeon: 'LargeDungeonY', floor: state.dungeon.floor }));
check('... one under or over it, seen from above in it: not', !told({ pos: [10, -300, 10] }) && !told({ pos: [10, 900, 10] }));
check('a chasm, inside the dungeon or round it: not', !D.dungeonShows({ type: 'chasm', layer: 'surface', pos: [500, 0, 0] })
      && !D.dungeonShows({ type: 'chasm', layer: 'surface', dungeon: 'LargeDungeonX', floor: 1, pos: [0, 25, 0] }));
check('a shrine inside the dungeon, tagged B1: shown on 2F too',
      D.dungeonShows({ type: 'shrine', layer: 'surface', dungeon: 'LargeDungeonX', floor: -1, pos: [0, -10, 0] }));
check('the dungeon\'s own icon on another floor: not',
      !D.dungeonShows({ type: 'location', layer: 'surface', dungeon: 'LargeDungeonX', floor: 0, pos: [0, 5, 0] }));
check('a chest tagged for another dungeon: not here, whatever its layer',
      !D.dungeonShows({ type: 'chest', layer: 'surface', dungeon: 'LargeDungeonY', floor: 1, pos: [900, 5, 0] }));
state.dungeon.floor = 0;
check('the dungeon\'s own icon on its floor: shown',
      D.dungeonShows({ type: 'location', layer: 'surface', dungeon: 'LargeDungeonX', floor: 0, pos: [0, 5, 0] }));
state.dungeon.floor = 1;
// Going to a place from the panel: its floor in this dungeon, else the world map.
D.dungeonGoTo([0, 5, 0], { type: 'chest', dungeon: 'LargeDungeonX', floor: -1 });
check('go to a marker in this dungeon: its floor', state.dungeon && state.dungeon.floor === -1, state.dungeon);
D.dungeonGoTo([0, 18, 0]);
check('go to a place in this dungeon: its floor', state.dungeon && state.dungeon.floor === 1, state.dungeon);
D.dungeonGoTo([900, 5, 0]);
check('go to a place outside it: the world map', state.dungeon === null);
state.dungeon = null;

// ---- switching: in when Link goes in (following), floor to floor with him, out when he leaves
D.noteDungeon({ pos: [900, 5, 0] });
check('outside: the world map', state.dungeon === null);
D.noteDungeon({ pos: [0, 5, 0] });
check('Link goes in: the dungeon\'s map, his floor', state.dungeon && state.dungeon.key === 'LargeDungeonX' && state.dungeon.floor === 0
      , state.dungeon);
D.noteDungeon({ pos: [0, 18, 0] });
check('Link goes up a floor: the map shows it', state.dungeon.floor === 1, state.dungeon);
D.showFloor(-1);
check('a floor chosen by hand', state.dungeon.floor === -1);
D.noteDungeon({ pos: [900, 5, 0] });
check('Link leaves: the world map again', state.dungeon === null);
D.noteDungeon({ pos: [0, 5, 0] });
D.leaveDungeon();
D.noteDungeon({ pos: [0, 6, 0] });
check('left by hand while he is inside: not entered again', state.dungeon === null);
D.noteDungeon({ pos: [900, 5, 0] });
D.noteDungeon({ pos: [0, 5, 0] });
check('once he has left and comes back: entered again', state.dungeon && state.dungeon.key === 'LargeDungeonX');
D.leaveDungeon(); D.noteDungeon({ pos: [900, 5, 0] });
state.follow = false;
D.noteDungeon({ pos: [0, 5, 0] });
check('not following Link: the map stays where the player has it', state.dungeon === null);
state.follow = true; D.noteDungeon({ pos: [900, 5, 0] });
// Opened from the world map while Link is elsewhere: the map stays when he moves about outside.
D.enterDungeon('LargeDungeonX', 1);
check('opened by hand: that floor, Follow Link paused', state.dungeon.floor === 1 && paused === 1, [state.dungeon, paused]);
D.noteDungeon({ pos: [800, 5, 0] });
check('opened by hand: it stays when Link moves outside', state.dungeon && state.dungeon.key === 'LargeDungeonX');
D.enterDungeon('LargeDungeonX', 7);
check('a floor it has not: its default', state.dungeon.floor === 0);
// Follow Link picks up again by itself (input.js resumeFollow) with Link still outside: the world map, where he is.
paused = 0;
D.noteDungeon({ pos: [810, 5, 0] });
check('Follow Link resumes, Link outside: the world map again', state.dungeon === null, state.dungeon);
// A dungeon opened by hand while Link is in another, then Follow Link resumes: his.
const dy = { ...dx, key: 'LargeDungeonY', areas: [{ ...area, c: [1000, 50, 0] }], floorAreas: [{ ...f1, c: [1000, 10, 0] }] };
D.setDungeons([dx, dy]);
D.noteDungeon({ pos: [1000, 5, 0] });
check('following, Link in another dungeon: that one', state.dungeon && state.dungeon.key === 'LargeDungeonY', state.dungeon);
D.enterDungeon('LargeDungeonX', 0);
paused = 0;
D.noteDungeon({ pos: [1000, 6, 0] });
check('Follow Link resumes: back to his dungeon', state.dungeon && state.dungeon.key === 'LargeDungeonY', state.dungeon);

// ---- the game's list: a dungeon whose 1F floor areas are named after the dungeon itself (the Water Temple's, as the
// game's list was seen with Link on its 1F: ['LargeDungeonWater']), and a list older than the position
const fw1 = { ...f1, loc: 'LargeDungeonX' };
const dw = { ...dx, floorAreas: [fw1, f2, fb] };
D.setDungeons([dw, dy]);
check('link: the dungeon\'s own place and a floor\'s: the floor\'s, not the 1F named after the dungeon', D.linkDungeon(
  { pos: [0, -5, 0], place: { keys: ['LargeDungeonX', 'LargeDungeonX_B1'] } }).floor === -1);
check('link: the dungeon\'s own place only: his position\'s floor', D.linkDungeon(
  { pos: [0, 18, 0], place: { keys: ['LargeDungeonX'] } }).floor === 1);
check('link: a list naming a dungeon his position is not in: his position\'s', D.linkDungeon(
  { pos: [1000, 5, 0], place: { keys: ['LargeDungeonX'] } }).key === 'LargeDungeonY');
D.setDungeons([dx, dy]);

// ---- a fast travel from one dungeon into another (reported 2026-11-24: the Castle to the Water Temple): the map and
// Link stay on the dungeon he left through the loading screen, and the map goes over to the other at the map change's
// black (travel.js stepMapChange, frame 70), centred on him; showView must not leave it for the layer.
{
  const st = { cx: 0, cz: 0, scale: 2, dungeon: null, linkDungeon: null, layer: 'surface', live: null };
  const T = loadParts(['dungeon.js', 'travel.js'], ['DUNGEONS', 'dungeonView', 'setDungeons', 'shapeLocal', 'inShape',
    'shapeDistance', 'dungeonAt', 'linkDungeon', 'enterDungeon', 'leaveDungeon', 'showFloor', 'travelHolds', 'noteDungeon',
    'dungeonArrive', 'travel', 'mapChange', 'MAP_CHANGE', 'PAN', 'panOf', 'showView', 'linkView', 'stepMapChange',
    'finishMapChange', 'setMapAlpha'], {
    state: st, $, mapView, MIN_SCALE: 0.04, MAX_SCALE: 6, UI_FPS: 30, performance, frameSmooth: false,
    canvas: { style: { opacity: '' } }, loadClock: { dir: null, lay: null },
    document: { body: { classList: { toggle() {} } } }, draw() {}, escapeHtml: (s) => s,
    setLayer: (l, keep) => { st.layer = l; if (!keep) st.dungeon = null; },   // (as input.js)
    following: () => true, pauseFollow() {}, layerOf: () => 'sky',
  });
  T.floorTabs = () => {};
  // (its layer the one the travel starts on, Link's another: showView's layer must not take the map out of it)
  const dz = { ...dy, turn: [0, 1], origin: [1000, 0, 0], layer: 'surface' };
  T.setDungeons([dx, dz]);
  st.live = [0, 5, 0];
  T.noteDungeon({ pos: st.live });
  check('travel: starts in the first dungeon', st.dungeon && st.dungeon.key === 'LargeDungeonX');
  // Link's position jumps to the other dungeon; the travel has begun (travel.js linkLeaves) before noteDungeon sees it.
  T.travel = { from: { x: 0, z: 0, layer: 'surface' } };
  st.live = [1000, 5, 0];
  T.noteDungeon({ pos: st.live });
  check('travel: through the loading screen the map stays on the dungeon he left', st.dungeon.key === 'LargeDungeonX'
        && st.linkDungeon.key === 'LargeDungeonX', [st.dungeon, st.linkDungeon]);
  T.mapChange = { t0: 0, view: { cx: 0, cz: 0, scale: 2, layer: 'surface' }, to: T.linkView, follow: true, from: T.travel.from,
                  toView: null, pan: null };
  T.stepMapChange(60 / 30);
  check('travel: before the black, still the dungeon he left', st.dungeon.key === 'LargeDungeonX' && st.cx === 0);
  T.stepMapChange(75 / 30);
  check('travel: from the black, the dungeon he went to, on him', st.dungeon && st.dungeon.key === 'LargeDungeonY'
        && st.cx === 1000 && st.linkDungeon.key === 'LargeDungeonY', [st.dungeon, st.cx]);
check('travel: from the black on, his readings are taken again (his floor) while the screen is still up', !T.travelHolds());
  // Out of a dungeon to the world: the world map from the black, the way back's layer.
  T.travel = { from: { x: 1000, z: 0, layer: 'sky' } };
  st.live = [5000, 5, 0];
  T.noteDungeon({ pos: st.live });
  check('travel out: held on the dungeon', st.dungeon && st.dungeon.key === 'LargeDungeonY');
  T.mapChange = { t0: 0, view: { cx: 1000, cz: 0, scale: 2, layer: 'sky' }, to: T.linkView, follow: true, from: T.travel.from,
                  toView: null, pan: null };
  T.stepMapChange(75 / 30);
  check('travel out: the world map from the black, on him', st.dungeon === null && st.cx === 5000, [st.dungeon, st.cx]);
  // A travel the map does not change for (Follow Link off, or into a shrine): his place once it ends.
  T.mapChange = null;
  T.travel = { from: { x: 5000, z: 0, layer: 'sky' } };
  st.live = [0, 5, 0];
  T.noteDungeon({ pos: st.live });
  check('travel, no map change: held while it lasts', st.dungeon === null);
  T.travel = null;
  T.dungeonArrive();
  check('travel, no map change: his dungeon when it ends', st.dungeon && st.dungeon.key === 'LargeDungeonX');
}

// ---- drawing, against the game's frame dump of the Water Temple's map (2026-11-24) and dungeonmaps.py's rule
{
  const G = loadParts(['dungeon.js'], ['DUNGEON_BG', 'dungeonBgUv', 'dungeonPictureAngle'], {});
  // The picture: texture pixel 1500 + k (c x - s z, s x + c z) of a world offset (x, z) (dungeonmaps.to_texture) must be
  // drawn where that world point is. The picture is drawn size px square about its middle, turned by the angle (as
  // gl.js picture: (px - c) turned by the angle, y down).
  const c = Math.cos(-160 * Math.PI / 180), s = Math.sin(-160 * Math.PI / 180), k = 8.4, sc = 2;   // (the Water Temple's)
  const ang = G.dungeonPictureAngle({ turn: [c, s] });
  check('the Water Temple\'s picture turned 160 degrees on screen, as the game\'s pane', close(ang, 160 * Math.PI / 180), ang);
  let worst = 0;
  for (const [x, z] of [[10, 0], [0, 10], [-7, 23]]) {
    const tx = k * (c * x - s * z), tz = k * (s * x + c * z);            // texture pixels from the middle
    const f = sc / k;                                                     // screen px a texture px
    const sx = (Math.cos(ang) * tx - Math.sin(ang) * tz) * f, sy = (Math.sin(ang) * tx + Math.cos(ang) * tz) * f;
    worst = Math.max(worst, Math.hypot(sx - x * sc, sy - z * sc));
  }
  check('a world point\'s picture pixel drawn on that point', worst < 1e-9, worst);
  // The background: the fibre repeats every 128 world units, the cloud every 1024 / 3, both at 0.5 at the world's origin
  // (the pane's middle), the cloud's V moved by the loop; the layout colour as it is, not sRGB-decoded.
  const o = G.dungeonBgUv(0, 0, 0), a = G.dungeonBgUv(128, 1024 / 3, 0.25);
  check('background: 0.5 at the world\'s origin', o.every((v) => close(v, 0.5)), o);
  check('background: the fibre a repeat in 128 units, the cloud in 1024 / 3, the loop on the cloud\'s V',
        close(a[0], 1.5) && close(a[2] - 0.5, 128 / (1024 / 3)) && close(a[3], 1.75) && close(a[1], 0.5 + 1024 / 3 / 128), a);
  check('background: white (0, 2, 13) / 255 as it is, alpha 245', close(G.DUNGEON_BG.white[2], 13 / 255) &&
        close(G.DUNGEON_BG.white[1], 2 / 255) && close(G.DUNGEON_BG.alpha, 245 / 255), G.DUNGEON_BG);
}

// ---- the dungeons in before dungeon.js loads (state.dungeonList): taken as it loads. main() no longer lets this happen
// (it waits for every script, main.js pageReady); dungeon.js keeps the case for a page whose order changes.
const { loadScript } = require('./jskit');
const late = loadScript('dungeon.js', { state: { dungeonList: [dx], dungeon: null }, $, Image: function Image() {},
                                        document: { body: { classList: { toggle() {} } } } });
check('loaded after the reply: the dungeons are there', late.DUNGEONS.size === 1 && late.DUNGEONS.has('LargeDungeonX'), late.DUNGEONS.size);
done();
