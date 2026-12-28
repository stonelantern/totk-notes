// Checks an icon's card (app/web/card.js, the left click on an icon; the player's list of 2026-11-30, item 8): the state
// tag says what each kind's done flag means in the game (a shrine Completed, or Found once its entrance is touched; a
// Great Fairy Fountain Open or Closed; a place Visited), the kinds whose tooltip says everything get no card, the
// buttons are only those that apply (no Route once pinned with the route on; Remove only for the player's own stamps
// and pins; no note on what moves by itself), and the card finds its icon again when the markers are made again
// (pinning, a save loaded, a stamp reading: the card closed after Pin before this). The card's look and every button
// were checked in the page against a test server (2026-11-30).
//
//   node spike/test_card.js        (spike/run_tests.py runs it with the others)
'use strict';
const fs = require('fs'), path = require('path');
const { check, done, loadParts, loadPage } = require('./jskit');

const SHRINE_FOUND = 2;          // (DungeonState Open: its entrance touched, on the game's map; core.js)
const TYPES = { shrine: {}, lightroot: {}, tower: {}, chest: {}, dispenser: {}, stamp: {}, pin: {}, quest: {}, entrypin: { dot: true },
                rip: {}, lastloc: {}, horse: {}, medallion: {}, location: { text: true }, dragon: { live: true } };
const focus = { icons: new Set(), route: false };
const state = { markers: [], done: '', selected: -1, layer: 'surface', dungeon: null };
const found = new Set(), hidden = new Set();      // (found: Link has been near; hidden: the map does not show it now)
const markerKey = (m) => `${m.type}|${m.layer}|${Math.round(m.pos[0])}|${Math.round(m.pos[2])}`;
const groups = { Fountain: 'fairy', Village: 'towns' };
const C = loadParts(['card.js'], ['CARD_NOT_KINDS', 'CARD_STATE', 'card', 'cardState', 'cardActions', 'cardEntry', 'openCard',
                                  'closeCard', 'cardShows', 'cardBusy', 'cardKey', 'canTravelTo'], {
  TYPES, focus, state, SHRINE_FOUND, markerKey,
  kindOf: (m) => (m.type === 'location' ? groups[m.cat] || 'location' : m.type),
  placeIcon: (m) => (groups[m.cat] ? { group: groups[m.cat] } : null),
  placeFound: (m, i) => state.done[i] === '1',
  // (as the game's map: a shrine from Open, a tower once found, either once Link has been near; markers.js)
  discovered: (m, done, st) => found.has(m) || (m.type === 'shrine' && st >= SHRINE_FOUND) || (m.type === 'tower' && st > 0),
  noteAllowed: (m) => !!m && !['quest', 'entrypin', 'rip', 'lastloc', 'horse', 'medallion'].includes(m.type),
  pinNote: () => '',
  noteKey: (m) => (m.type === 'stamp' ? `stamp|${m.stamp}|${markerKey(m)}` : markerKey(m)),
  markerShown: (i) => (hidden.has(state.markers[i]) ? null : [state.markers[i], state.done[i] === '1', 0, i]),
  placeShown: (i) => (hidden.has(state.markers[i]) ? null : [state.markers[i], state.done[i] === '1', 1, i]),
  clearInterval: () => {},
  document: { activeElement: null },
  $: (id) => ({ hidden: !overlays.has(id) }),
});
const overlays = new Set();       // (the Stamp Box or a menu open over the map)
C.card.el = null;

// ---- the state tag, by what each kind's flag means
const shrine = { type: 'shrine', layer: 'surface', pos: [10, 0, 20] };
check('a cleared shrine: Completed', JSON.stringify(C.cardState(shrine, true, 4, 0)) === '["Completed","ok"]');
check('a shrine whose entrance was touched: found, not completed',
      C.cardState(shrine, false, SHRINE_FOUND, 0)[0] === 'Found, not completed' && C.cardState(shrine, false, 3, 0)[1] === 'todo');
check('a shrine only standing in the world (Appear): not found yet', C.cardState(shrine, false, 1, 0)[0] === 'Not found yet');
const near = { type: 'shrine', layer: 'surface', pos: [30, 0, 40] };
found.add(near);
check('...but once Link has been near, as the map shows it: found', C.cardState(near, false, 1, 0)[0] === 'Found, not completed');
check('a tower: Activated, found, or not activated', C.cardState({ type: 'tower' }, true, 2, 0)[0] === 'Activated'
      && C.cardState({ type: 'tower' }, false, 1, 0)[0] === 'Found, not activated'
      && C.cardState({ type: 'tower' }, false, 0, 0)[0] === 'Not activated');
check('a chest: Opened or not', C.cardState({ type: 'chest' }, true, 0, 0)[0] === 'Opened' && C.cardState({ type: 'chest' }, false, 0, 0)[0] === 'Not opened');
const fountain = { type: 'location', cat: 'Fountain', layer: 'surface', pos: [0, 0, 0] };
check('a Great Fairy Fountain: Open once its fairy is back, else Closed', C.cardState(fountain, true, 0, 0)[0] === 'Open'
      && C.cardState(fountain, false, 0, 0)[0] === 'Closed');
state.done = '01';
const village = { type: 'location', cat: 'Village', layer: 'surface', pos: [0, 0, 0] };
check('another place: Visited by the Legend\'s own count', C.cardState(village, false, 0, 1)[0] === 'Visited'
      && C.cardState(village, false, 0, 0)[0] === 'Not visited yet');
const disp = { type: 'dispenser' };
found.add(disp);
check('a dispenser: found once the map shows it as found (it has no done flag)', C.cardState(disp, false, 0, 0)[0] === 'Found'
      && C.cardState({ type: 'dispenser' }, false, 0, 0)[0] === 'Not found yet');
check('your stamp and a quest: no tag', C.cardState({ type: 'stamp' }, false, 0, 0) === null && C.cardState({ type: 'quest' }, false, 0, 0) === null);

// ---- the buttons
const acts = (m) => C.cardActions(m, false).map((a) => a[0]).join(',');
check('a shrine: Pin, Add note, Route', acts(shrine) === 'pin,note,route', acts(shrine));
focus.icons.add(markerKey(shrine));
check('pinned: Unpin', C.cardActions(shrine, false)[0][1] === 'Unpin');
focus.route = true;
check('pinned with the route on: no Route', acts(shrine) === 'pin,note', acts(shrine));
focus.route = false;
check('your stamp in the game: Remove too', acts({ type: 'stamp', slot: 3, layer: 'surface', pos: [0, 0, 0] }) === 'pin,note,route,remove');

// ---- Travel: offered on an icon the game's map travels to whose travel test holds (state.travelOpen, by icon index:
// the server's map from importer.add_travel), with the app able to drive the game. The kind does not decide it: a tower
// and a temple entrance travel as a shrine does; a chest never has an entry.
const far = { type: 'shrine', key: 'Dungeon133', layer: 'surface', pos: [9, 9, 9] };
const FAR = 3, SHUT = 4, TOWER = 5, TEMPLE = 6, CHEST = 7, NOKEY = 8;
state.travelOpen = { [FAR]: '1', [SHUT]: '0', [TOWER]: '1', [TEMPLE]: '1', [NOKEY]: '1' };
const travels = (m, i, done = true) => C.cardActions(m, done, i).some((a) => a[0] === 'travel');
// The flag comes from the live reading through main.js noteTravel, cut out of the page's own script and fed readings
// shaped as the server sends them: state.live is Link's position alone, and a check that set a made-up
// state.live = {travel: true} once passed while no card in the page ever showed Travel (2026-12-01 to 2026-12-07).
const M = loadParts(['main.js'], ['noteTravel'], { state });
M.noteTravel({ running: true, pos: [1, 2, 3], travel: true });
check('a reading that says the app can travel: the page keeps it', state.canTravel === true, state.canTravel);
check('a travel point whose test holds: Travel', travels(far, FAR));
check('  whatever its done flag says (the test is its own)', travels(far, FAR, false));
check('one whose test does not hold: no Travel', !travels(far, SHUT));
M.noteTravel({ running: true, pos: [1, 2, 3], travel: false });
check('the app cannot drive this game: no Travel', !travels(far, FAR));
M.noteTravel({ running: false, travel: true });
check('the game not running: no Travel, whatever else the reading says', !travels(far, FAR));
M.noteTravel({ running: true, pos: [1, 2, 3], travel: true });
check('an icon with no game key: no Travel', !travels({ type: 'shrine', layer: 'surface', pos: [9, 9, 9] }, NOKEY));
check('an activated Skyview Tower: Travel', travels({ type: 'tower', key: 'Tower15', layer: 'surface', pos: [9, 9, 9] }, TOWER));
check('an open temple entrance: Travel',
      travels({ type: 'location', key: 'LargeDungeonWater', cat: 'Dungeon', layer: 'sky', pos: [9, 9, 9] }, TEMPLE));
check('a chest, done or not: no Travel', !travels({ type: 'chest', key: 'x', layer: 'surface', pos: [9, 9, 9] }, CHEST));
// A placed Travel Medallion: Travel on every one once the Purah Pad travels (the server's travelOpen.medallion, the
// game's StartPoint rule for kind 23), by its key Medallion<i> (notes.js); none without that key; its card opens.
const medal = { type: 'medallion', key: 'Medallion0', layer: 'surface', pos: [9, 9, 9] };
state.travelOpen = { [FAR]: '1', medallion: '1' };
check('a placed medallion, the Purah Pad travelling: Travel', travels(medal, 40));
check('  whatever the icon index holds (it is not a travel point of the files)', travels(medal, FAR) && travels(medal, SHUT));
check('  not without its key', !travels({ type: 'medallion', layer: 'surface', pos: [9, 9, 9] }, 40));
state.travelOpen = { [FAR]: '1', medallion: '0' };
check('the Purah Pad not travelling yet: no Travel on a medallion', !travels(medal, 40));
check('  and a shrine whose index is 40 is not touched by it', !travels(far, 40));
check('a medallion has a card now', !C.CARD_NOT_KINDS.has('medallion'));
state.travelOpen = {};
check('no travel map yet (no save read): no Travel', !travels(far, FAR));
check('  nor on a medallion', !travels(medal, 40));
state.travelOpen = { [FAR]: '1' };
state.canTravel = false;
{
  // applyLive keeps the flag on every reading, before anything in it can return early.
  const src = require('fs').readFileSync(require('path').join(__dirname, '..', 'app', 'web', 'main.js'), 'utf8');
  const body = src.slice(src.indexOf('function applyLive(res) {'));
  const call = body.indexOf('noteTravel(res)'), ret = body.indexOf('return');
  check('every live reading reaches noteTravel, before applyLive can return', call > 0 && call < ret, [call, ret]);
}
check('a stamp from the save alone (no slot): nothing to remove', !acts({ type: 'stamp', layer: 'surface', pos: [0, 0, 0] }).includes('remove'));
check('a quest: no note', acts({ type: 'quest', layer: 'surface', pos: [0, 0, 0] }) === 'pin,route');
check('a Compendium place: neither pin nor note (unpinned from its card)', acts({ type: 'entrypin', layer: 'surface', pos: [0, 0, 0] }) === '');

// ---- the line under its name: its kind and the area it is in, as the game names it (search.js regionOf)
{
  const R = loadParts(['card.js', 'search.js'], ['CARD_KIND', 'cardRows', 'AREA_ENDS', 'regionOf'], {
    TYPES: { chest: { label: 'Treasure Chests' }, stamp: { label: 'Stamps' } }, kindOf: (m) => m.type, placeName: (m) => m.name, cardState: () => null, escapeHtml: (s) => String(s),
    lootShown: () => false, noteAllowed: () => false, gameCoords: () => '', cardActions: () => [], PIN_NOTE_MAX: 100,
  });
  const under = (m) => /<div class="csub">(.*?)<\/div>/.exec(R.cardRows({ name: 'x', pos: [0, 0, 0], ...m }, false, 0, 0))[1];
  const chest = under({ type: 'chest', layer: 'surface', region: 'Death Mountain' }), kind = chest.split(' · ')[0];
  check('a card says the area its icon is in', chest === `${kind} · Death Mountain` && kind.length > 3, chest);
  check('...with its layer, as the game does', under({ type: 'chest', layer: 'depths', region: 'Death Mountain' }) === `${kind} · Death Mountain Depths`, under({ type: 'chest', layer: 'depths', region: 'Death Mountain' }));
  check('...and leaves it out while it is not known (your stamp, placed this moment)', !under({ type: 'stamp', layer: 'surface' }).includes('·') && under({ type: 'stamp', layer: 'surface' }) !== '', under({ type: 'stamp', layer: 'surface' }));
}

// ---- which icons get a card
for (const t of ['rip', 'lastloc', 'horse']) {
  state.markers = [{ type: t, layer: 'surface', pos: [0, 0, 0] }];
  state.selected = 0;
  C.card.m = shrine;
  C.openCard();
  check(`no card for ${t} (its tooltip says it all): a card open is closed`, C.card.m === null);
}
state.markers = [{ type: 'location', cat: 'Region', layer: 'surface', pos: [0, 0, 0] }];
C.card.m = shrine;
C.openCard();
check('no card for a place name', C.card.m === null);
state.selected = -1;
C.card.m = shrine;
C.openCard();
check('a click on no icon closes the card', C.card.m === null);

// ---- found again once the markers are made again
const stamp = { type: 'stamp', stamp: 5, slot: 0, layer: 'surface', pos: [100.2, 0, 200.4] };
state.markers = [shrine, stamp];
state.done = '00';
C.card.m = stamp;
C.card.key = `stamp|5|${markerKey(stamp)}`;
const again = { ...stamp };
state.markers = [{ ...shrine }, again];
const e = C.cardEntry();
check('the markers made again: the card finds its icon by its key', e && e[0] === again && C.card.m === again, e);
check('...and its tooltip stays hidden over it', C.cardShows({ ...again }) && !C.cardShows({ ...again, stamp: 6 }));
state.markers = [{ ...shrine }, { ...stamp, stamp: 6 }];
check('another stamp put at that place: not taken for it', C.cardEntry() === null);

// ---- gone with its icon: a place by the map's own test for places (its Legend group, zoom, None...: placeShown)
const inn = { type: 'location', cat: 'Village', layer: 'surface', pos: [5, 0, 5] };
state.markers = [inn];
state.done = '0';
C.card.m = inn;
C.card.key = markerKey(inn);
const pe = C.cardEntry();
check('a place: its state as the map has it (shown by a flag of its own)', pe && pe[2] === 1, pe);
hidden.add(inn);
check('...and none once the map hides its icon (the card then closes)', C.cardEntry() === null);
hidden.add(stamp);
// A temple entrance's card over its own map: kept whichever floor is on view (the entrance is drawn on its own floor
// alone), and gone once the map is left and the world map hides it.
const temple = { type: 'location', cat: 'Dungeon', key: 'LargeDungeonWater', layer: 'sky', pos: [7, 0, 7] };
state.markers = [temple];
state.done = '1';
C.card.m = temple;
C.card.key = markerKey(temple);
hidden.add(temple);
state.dungeon = { key: 'LargeDungeonWater', floor: 2 };
const te = C.cardEntry();
check('a temple card on another floor of its map: kept', te && te[0] === temple && te[3] === 0, te);
state.dungeon = { key: 'LargeDungeonFire', floor: 0 };
check('...but not over another temple\'s map', C.cardEntry() === null);
state.dungeon = null;
check('...nor once its map is left and the world map hides it', C.cardEntry() === null);

// ---- not filled again while it is in use
const edit = { hidden: true };
C.card.el = { querySelector: () => edit, contains: () => false };
check('nothing going on: it may be filled again', !C.cardBusy());
C.card.down = true;
check('the mouse held on it (a click half made): not', C.cardBusy());
C.card.down = false;
C.card.busy = true;
check('a removal on its way: not', C.cardBusy());
C.card.busy = false;
edit.hidden = false;
check('the note field open: not', C.cardBusy());
edit.hidden = true;

// ---- Esc
const esc = (target) => { C.card.m = shrine; C.cardKey({ key: 'Escape', target }); return C.card.m === null; };
check('Esc closes it', esc({ tagName: 'CANVAS' }));
check('...not when typed in a field elsewhere (the search box)', !esc({ tagName: 'INPUT' }));
overlays.add('stampbox');
check('...nor while the Stamp Box is open over the map', !esc({ tagName: 'CANVAS' }));
overlays.clear();

// ---- the card, a memory's player and Hero's Path's bar over each other (the player's screenshot of 2026-12-25: the card lay on
// the player's x, and nothing brought the player over it)
{
  const web = (name) => fs.readFileSync(path.join(__dirname, '..', 'app', 'web', name), 'utf8');
  const classes = () => { const on = new Set(); return { on, toggle: (c, yes) => { if (yes) on.add(c); else on.delete(c); } }; };
  const made = (id, box) => ({ id, hidden: false, style: {}, classList: classes(), offsetWidth: 290, offsetHeight: 280, getBoundingClientRect: () => box });
  const els = { card: made('card'), voicebar: made('voicebar', { left: 490, top: 700, right: 910, bottom: 882 }), heropathbar: made('heropathbar', { left: 320, top: 780, right: 1080, bottom: 882 }) };
  els.heropathbar.hidden = true;
  let pressed = null, at = [0, 0];
  const here = { type: 'shrine', pos: [0, 0, 0] };
  const page = loadPage(['card.js'], { $: (id) => els[id] || { hidden: true }, state: { markers: [here], selected: 0, dungeon: null }, noteKey: () => 'k', markerShown: () => null, setInterval: () => 0, clearInterval: () => {}, innerWidth: 1400, innerHeight: 900, iconSize: () => 40, toScreen: () => at,
    canvas: { getBoundingClientRect: () => ({ left: 0, top: 0 }) }, addEventListener: (kind, fn) => { if (kind === 'pointerdown') pressed = fn; } });
  page('card').el = els.card;
  page('card').m = here;
  const inside = (id) => ({ target: { closest: (q) => (q.split(',').includes(`#${id}`) ? els[id] : null) } });
  const front = () => Object.keys(els).filter((id) => els[id].classList.on.has('front')).join();
  for (const id of ['card', 'voicebar', 'heropathbar', 'card']) { pressed(inside(id)); check(`pressed: ${id} is in front, alone`, front() === id, front()); }
  pressed({ target: { closest: () => null } });
  check('a press on the map changes nothing', front() === 'card');
  pressed(inside('voicebar'));
  page('openCard()');
  check('a card opened comes to the front', front() === 'card', front());
  page('card').m = here;
  // (z-index counts only within one layer: the bar inside the map's stayed under the card whatever its number)
  const css = web('style.css'), html = web('index.html');
  const z = (id) => +new RegExp(`\\n#${id} \\{[^}]*z-index: (\\d+)`).exec(css)[1];
  const over = /\n#card\.front, #voicebar\.front, #heropathbar\.front \{ z-index: (\d+); \}/.exec(css);
  check('...and the one in front is over the others', over && ['card', 'voicebar', 'heropathbar'].every((id) => z(id) < +over[1]), [over && over[1], z('card'), z('voicebar'), z('heropathbar')]);
  check('...which are all outside the map, a layer of its own', (html.split('</main>')[1] || '').includes('id="voicebar"') && /#map \{ position: fixed/.test(css) && /body\.appendChild\(card\.el\)/.test(web('card.js')) && /body\.appendChild\(bar\)/.test(web('heropath.js')));

  const place = (x, y) => { at = [x, y]; page('placeCard()'); return [parseFloat(els.card.style.left), parseFloat(els.card.style.top)]; };
  check('beside its icon', place(700, 300).join() === '730,276', place(700, 300));
  check('near the player\'s bar: over it, still beside the icon', place(700, 650).join() === '730,412', place(700, 650));
  check('...not where the bar does not reach', place(1000, 650).join() === '1030,612' && place(100, 650).join() === '130,612', [place(1000, 650), place(100, 650)]);
  els.voicebar.getBoundingClientRect = () => ({ left: 490, top: 250, right: 910, bottom: 882 });
  check('...nor where there is no room over it: it lies on it, and a press decides', place(700, 650).join() === '730,612', place(700, 650));
  els.voicebar.hidden = true;
  check('...nor for a bar that is not up', place(700, 650).join() === '730,612', place(700, 650));
  els.heropathbar.hidden = false;
  check('Hero\'s Path\'s bar the same', place(700, 650).join() === '730,492', place(700, 650));
}
done();
