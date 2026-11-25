// Checks which layer the page puts Link on (app/web/view.js layerOf, main.js placeLive) and how a chest's contents are
// shown (markers.js lootHtml): a live position brings the layer the game has him on (livedata.link_layer), which
// decides over his height (a sky island at 907 is the sky); inside a shrine he is on the shrine's layer; any other
// position goes by height. A chest's tooltip line shows the game's icons of what it holds before its words.
//
//   node spike/test_layerof.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const escapeHtml = (s) => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
const state0 = { showUndiscovered: true };
const V = loadParts(['view.js', 'markers.js'], ['layerOf', 'lootIconUrl', 'LOOT_UNKNOWN', 'lootNow', 'lootOf', 'lootItems', 'lootShown', 'lootHtml'], { escapeHtml, state: state0 });

check('by height: 907 is the surface', V.layerOf([0, 907, 0]) === 'surface');
check('by height: the Depths under -150', V.layerOf([0, -400, 0]) === 'depths');
check('by height: the sky from 950', V.layerOf([0, 1200, 0]) === 'sky');
check("a live position with the game's layer: that layer", V.layerOf(Object.assign([-1398, 907.2, 1525], { layer: 'sky' })) === 'sky');
check("the game's layer over any height", V.layerOf(Object.assign([0, 1200, 0], { layer: 'surface' })) === 'surface');

// placeLive: the reading's layer goes onto the position; inside a shrine, the shrine's.
const shrine = { type: 'shrine', key: 'Dungeon050', name: 'Jinodok Shrine', pos: [-1257, 1113, 1486], layer: 'sky' };
const state = { markers: [shrine] };
// (rawLast, insideShrine and shrineWait are declared together, which loadParts does not cut: given here)
const P = loadParts(['main.js'], ['SHRINE_WAIT', 'placeLive'],
                    { state, JUMP: 60, SHRINE_REACH: 30, atTravelPoint: () => false, performance: { now: () => 0 },
                      rawLast: null, insideShrine: null, shrineWait: null });
const out = P.placeLive({ pos: [-1398, 907.2, 1525], layer: 'sky', map: 'MainField' });
check("placeLive: the position carries the reading's layer", out.pos.layer === 'sky' && V.layerOf(out.pos) === 'sky', out);
const inside = P.placeLive({ pos: [0, -2000, 0], layer: 'surface', map: 'Dungeon050' });
check("inside a shrine: the shrine's place and layer", inside.layer === 'sky' && inside.pos.layer === 'sky' && inside.pos[1] === 1113, inside);

// A fast travel from beside a shrine to a temple's entrance is not going into the shrine (the player's travel of
// 2026-11-24, as recorded: Serutabomac Shrine's warp point, then the Water Temple's). The places one can travel to are
// the game's warp points (state.warps); a jump from beside a shrine to anywhere else is still going in.
const sero = { type: 'shrine', key: 'Dungeon010', name: 'Serutabomac Shrine', pos: [-178.8, 399.1, -1170.1], layer: 'surface' };
const st2 = { markers: [sero], warps: [[-179.7, 385.6, -1170.5], [3358.0, 1848.2, -770.1]] };
const T = loadParts(['main.js'], ['SHRINE_REACH', 'TRAVEL_TYPES', 'atTravelPoint', 'SHRINE_WAIT', 'placeLive'],
                    { state: st2, performance: { now: () => 0 }, rawLast: null, insideShrine: null, shrineWait: null });
T.placeLive({ pos: [-180.3, 385.8, -1170.8], layer: 'surface', map: 'MainField' });
const temple = T.placeLive({ pos: [3358.27, 1848.17, -770.38], layer: 'sky', map: 'MainField' });
check('a travel from beside a shrine to a temple: at the temple, not in the shrine', !temple.shrine && temple.pos[0] > 3000, temple);
T.placeLive({ pos: [-180.3, 385.8, -1170.8], layer: 'surface', map: 'MainField' });
const into = T.placeLive({ pos: [-98, 1, 36], layer: 'surface', map: 'MainField' });
check('a jump from beside the shrine to no warp point: into the shrine', into.shrine === 'Serutabomac Shrine', into);

const html = V.lootHtml({ loot: "Soldier's Broadsword + Horriblin Horn", items: ['Weapon_Sword_112', 'Item_Enemy_168'] });
const at = (s) => html.indexOf(s);
check('a chest: its item\'s icon, its attachment\'s, then its words',
      at('Item_Weapon_Sword_112.png') >= 0 && at('Item_Weapon_Sword_112.png') < at('Item_Item_Enemy_168.png')
      && at('Item_Item_Enemy_168.png') < at('Holds: Soldier'), html);
check('a chest whose item has no icon: its words alone', !V.lootHtml({ loot: 'Arrow' }).includes('<img'), V.lootHtml({ loot: 'Arrow' }));
// A chest whose contents the game's files do not name: "unknown", which a search finds (to look at in the game).
check('a chest naming nothing: unknown', V.lootOf({ type: 'chest' }) === 'unknown' && V.lootShown({ type: 'chest' }, false));
check('...said in its tooltip', V.lootHtml({ type: 'chest' }).includes('Holds: unknown'), V.lootHtml({ type: 'chest' }));
check('anything else naming nothing: no contents', V.lootOf({ type: 'korok' }) === '' && !V.lootShown({ type: 'korok' }, true));
check('a named chest keeps its name', V.lootOf({ type: 'chest', loot: 'Opal' }) === 'Opal');
// A chest whose weapon the game upgrades for this save (state.loot by marker index, savestate.chest_loot): the save's
// words and icons over the placed weapon's, the placed ones for any other chest.
state0.loot = { 3: ['Royal Claymore with a random bonus', ['Weapon_Lsword_124']] };
const knight = { type: 'chest', loot: "Knight's Claymore", items: ['Weapon_Lsword_113'] };
check("the save's weapon over the placed one", V.lootOf(knight, 3) === 'Royal Claymore with a random bonus'
      && V.lootHtml(knight, 3).includes('Item_Weapon_Lsword_124.png') && !V.lootHtml(knight, 3).includes('_113'), V.lootHtml(knight, 3));
check('a chest the save does not change: as placed', V.lootOf(knight, 4) === "Knight's Claymore" && V.lootItems(knight, 4)[0] === 'Weapon_Lsword_113');
state0.showUndiscovered = false;
check('with Show undiscovered off, an unopened chest says nothing', !V.lootShown({ type: 'chest' }, false) && V.lootShown({ type: 'chest' }, true));

// A pinned icon shows with its kind off in the Legend (the chests are off by default); unpinned ones do not.
const pinned = new Set(['c1']);
const ms = { markers: [{ type: 'chest', layer: 'surface', pos: [0, 0, 0], k: 'c1' }, { type: 'chest', layer: 'surface', pos: [9, 0, 9], k: 'c2' }],
             layer: 'surface', enabled: { chest: false }, solo: null, done: '00', states: [], scale: 5, hideDone: false, showUndiscovered: true };
const M = loadParts(['markers.js'], ['pinnedHere', 'togglesShow', 'markerShown'],
                   { state: ms, TYPES: { chest: { zoom: 0.3 } }, HIDE_DONE_KINDS: new Set(), discovered: () => true,
                     focusActive: () => true, isFocused: (m) => pinned.has(m.k), focusKeeps: (m) => pinned.has(m.k) });
check('a pinned chest shows with Chests off in the Legend', !!M.markerShown(0));
check('an unpinned one does not', M.markerShown(1) === null);
ms.solo = 'shrine';
check('another kind soloed: not even the pinned one', M.markerShown(0) === null);
done();
