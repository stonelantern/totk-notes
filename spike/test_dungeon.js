// Checks the dungeon maps on the page (app/web/dungeon.js, view.js): the turned view and its way back, which dungeon
// and floor a point is on (as app/dungeonmaps.py locate), Link's from the game's place list or his position, what the
// view shows of the markers, and when the map turns to a dungeon's and back (Link going in and out, the player
// leaving it by hand).
//
//   node spike/test_dungeon.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const close = (a, b, eps = 1e-6) => Math.abs(a - b) < eps;
const state = { cx: 0, cz: 0, scale: 2, turn: null, dungeon: null, linkDungeon: null, layer: 'surface', follow: true };
const mapView = { w: 800, h: 600 };
const V = loadParts(['view.js'], ['toScreen', 'toWorld', 'screenDelta', 'viewAngle'], { state, mapView });

// ---- the view turned to a dungeon's frame: screen = scale x [[c, -s], [s, c]] (world - centre), as to_texture
const a = 160 * Math.PI / 180;
state.turn = [Math.cos(a), Math.sin(a)];
state.cx = 100; state.cz = -50;
const p = V.toScreen(110, -50);       // 10 east of the centre
check('turned: a point east of the centre goes where the turn takes it',
      close(p[0], 400 + 2 * 10 * Math.cos(a)) && close(p[1], 300 + 2 * 10 * Math.sin(a)), p);
const back = V.toWorld(...p);
check('turned: toWorld undoes toScreen', close(back[0], 110) && close(back[1], -50), back);
const dlt = V.screenDelta(30, -12), w2 = V.toWorld(400 + 30, 300 - 12);
check('screenDelta is the move toWorld makes', close(dlt[0] + 100, w2[0]) && close(dlt[1] - 50, w2[1]), [dlt, w2]);
check('viewAngle: the turn\'s angle', close(V.viewAngle(), a));
state.turn = null;
check('not turned: as before', V.toScreen(110, -50)[0] === 420 && V.viewAngle() === 0);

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
  'dungeonAt', 'dungeonAtXZ', 'ADDED_KINDS', 'markerDungeon', 'dungeonShows', 'dungeonGoTo', 'linkDungeon', 'enterDungeon',
  'leaveDungeon', 'showFloor', 'noteDungeon'], {
  state, TYPES, $, mapView, MIN_SCALE: 0.04, MAX_SCALE: 6, WeakMap,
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
// Going to a place from the panel: its floor in this dungeon, else the world map.
D.dungeonGoTo([0, 5, 0], { type: 'chest', dungeon: 'LargeDungeonX', floor: -1 });
check('go to a marker in this dungeon: its floor', state.dungeon && state.dungeon.floor === -1, state.dungeon);
D.dungeonGoTo([0, 18, 0]);
check('go to a place in this dungeon: its floor', state.dungeon && state.dungeon.floor === 1, state.dungeon);
D.dungeonGoTo([900, 5, 0]);
check('go to a place outside it: the world map', state.dungeon === null && state.turn === null);
state.dungeon = null;

// ---- switching: in when Link goes in (following), floor to floor with him, out when he leaves
D.noteDungeon({ pos: [900, 5, 0] });
check('outside: the world map', state.dungeon === null);
D.noteDungeon({ pos: [0, 5, 0] });
check('Link goes in: the dungeon\'s map, his floor', state.dungeon && state.dungeon.key === 'LargeDungeonX' && state.dungeon.floor === 0
      && state.turn === dx.turn, state.dungeon);
D.noteDungeon({ pos: [0, 18, 0] });
check('Link goes up a floor: the map shows it', state.dungeon.floor === 1, state.dungeon);
D.showFloor(-1);
check('a floor chosen by hand', state.dungeon.floor === -1);
D.noteDungeon({ pos: [900, 5, 0] });
check('Link leaves: the world map again', state.dungeon === null && state.turn === null);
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
check('Follow Link resumes, Link outside: the world map again', state.dungeon === null && state.turn === null, state.dungeon);
// A dungeon opened by hand while Link is in another, then Follow Link resumes: his.
const dy = { ...dx, key: 'LargeDungeonY', areas: [{ ...area, c: [1000, 50, 0] }], floorAreas: [{ ...f1, c: [1000, 10, 0] }] };
D.setDungeons([dx, dy]);
D.noteDungeon({ pos: [1000, 5, 0] });
check('following, Link in another dungeon: that one', state.dungeon && state.dungeon.key === 'LargeDungeonY', state.dungeon);
D.enterDungeon('LargeDungeonX', 0);
paused = 0;
D.noteDungeon({ pos: [1000, 6, 0] });
check('Follow Link resumes: back to his dungeon', state.dungeon && state.dungeon.key === 'LargeDungeonY', state.dungeon);

// ---- the dungeons arrive before dungeon.js loads (main.js keeps them in state.dungeonList): taken as it loads
const { loadScript } = require('./jskit');
const late = loadScript('dungeon.js', { state: { dungeonList: [dx], dungeon: null }, $, LINEAR: new Float32Array(256),
                                        document: { body: { classList: { toggle() {} } } } });
check('loaded after the reply: the dungeons are there', late.DUNGEONS.size === 1 && late.DUNGEONS.has('LargeDungeonX'), late.DUNGEONS.size);
done();
