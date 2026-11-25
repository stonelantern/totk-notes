// Checks the Korok puzzles' words (app/web/korok.js: wayTo, korokTipRows, korokHint) on made-up markers: a direction
// and distance as the map shows the world (north is -z, east +x, height +y), the tooltip's lines, and the line at the
// top of the map only while Link stands at an unsolved puzzle's start.
//
//   node spike/test_korok.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const el = { textContent: '', hidden: true };
const state = { live: null, markers: [], done: '', enabled: { korok: true, korok_carry: true }, solo: null, showUndiscovered: true };
const K = loadParts(['korok.js'], ['korokFrom', 'korokTo', 'KOROK_END', 'KOROK_PUZZLES', 'KOROK_HINTS', 'KOROK_AT_START', 'wayTo', 'korokTipRows', 'korokLinked', 'korokLinks', 'korokHintText', 'korokHint'],
                    { state, $: () => el, layerOf: () => 'surface' });

check('north is -z', K.wayTo([0, 0, 0], [0, 0, -100]) === '100 m north', K.wayTo([0, 0, 0], [0, 0, -100]));
check('east is +x, and a height is said', K.wayTo([0, 0, 0], [50, 12, 0]) === '50 m east, 12 m above', K.wayTo([0, 0, 0], [50, 12, 0]));
check('south-west, below', K.wayTo([0, 0, 0], [-30, -5, 30]) === '42 m south-west, 5 m below', K.wayTo([0, 0, 0], [-30, -5, 30]));
check('far away in km', K.wayTo([0, 0, 0], [-6375, 0, 0]) === '6.4 km west', K.wayTo([0, 0, 0], [-6375, 0, 0]));
check('a height under 2 m is not said', K.wayTo([0, 0, 0], [0, 1.5, 10]) === '10 m south', K.wayTo([0, 0, 0], [0, 1.5, 10]));

const race = { type: 'korok', layer: 'surface', pos: [0, 0, 0], puzzle: 'TimeLimitRing', link: [0, 20, -50] };
const carry = { type: 'korok_carry', layer: 'surface', pos: [1000, 0, -40], from: [1000, 0, 0], puzzle: 'KorokCarry', link: [1000, 0, 300] };
const plain = { type: 'korok', layer: 'surface', pos: [2000, 0, 0] };
check('a race\'s tooltip: its words and its start',
      JSON.stringify(K.korokTipRows(race)) === JSON.stringify([K.KOROK_PUZZLES.TimeLimitRing, 'Its start: 50 m north, 20 m above.']), K.korokTipRows(race));
check('a Korok friend\'s tooltip names its friend', K.korokTipRows(carry)[1] === 'Its friend: 300 m south.', K.korokTipRows(carry));
check('a Korok with no proven puzzle: no lines', K.korokTipRows(plain).length === 0, K.korokTipRows(plain));
state.live = [0, 0, 100];
check('with Link known: where it is from him', K.korokTipRows(plain)[0] === 'From Link: 2.0 km east.', K.korokTipRows(plain));
const shape = { type: 'korok', layer: 'surface', pos: [3000, 0, 0], puzzle: 'SilhouettePazzle', link: [3000, 0, 8] };
check('a silhouette\'s tooltip: where its stone block is', K.korokTipRows(shape)[1] === 'Its stone block: 8 m south.', K.korokTipRows(shape));
state.markers = [shape];
state.done = '0';
state.live = [3000, 0, 8];
K.korokHint();
check('beside a silhouette\'s block: no line at the foot (it is no start)', el.hidden, el.textContent);

state.markers = [race, carry, plain];
state.done = '000';
state.live = [2, 20, -51];
K.korokHint();
check('at a race\'s start: the line names the goal', !el.hidden && el.textContent === 'At the start of a Korok race: the ring is 51 m south, 20 m below.', el.textContent);
state.live = [0, 20, -50 + K.KOROK_AT_START + 1];
K.korokHint();
check('a few metres off the start: no line', el.hidden && el.textContent === '', el.textContent);
state.live = [1001, 0, 1];
K.korokHint();
check('at a Korok to carry: its friend', el.textContent === 'A Korok to carry: its friend is 299 m south.', el.textContent);
state.live = [1000, 0, -40];
K.korokHint();
check('at the friend\'s record, away from the Korok itself: no line', el.hidden, el.textContent);
state.live = [1001, 0, 1];
state.showUndiscovered = false;
K.korokHint();
check('a Korok to carry with Show undiscovered off: no line (the game never shows its friend)', el.hidden, el.textContent);
state.showUndiscovered = true;
state.live = [2, 20, -51];
state.enabled.korok = false;
K.korokHint();
check('Koroks off in the legend: no line', el.hidden, el.textContent);
state.enabled.korok = true;
state.showUndiscovered = false;
K.korokHint();
check('a race\'s start with Show undiscovered off: still said (the game shows the start)', !el.hidden, el.textContent);
state.showUndiscovered = true;
state.live = [1001, 0, 1];
state.done = '010';
K.korokHint();
check('once solved: no line', el.hidden, el.textContent);

// A hint that is an effect (swirling leaves, an invisible Korok): its textures side by side, a flipbook as a loop.
const F = loadParts(['korok.js'], ['KOROK_FX_FRAME', 'korokEffect', 'korokPicture'], { korokPics: new Map() });
const fx = F.korokPicture({ type: 'korok', puzzle: 'InvisibleKorok', fx: [['TreeLeaf_Alb', 1], ['KiraKiraAnim', 3], ['Glow07', 1]] });
const at = (s) => fx.indexOf(s);
check('an effect: its textures in order, from the first run\'s effects folder',
      at('/assets/effects/TreeLeaf_Alb.png') > 0 && at('TreeLeaf_Alb') < at('KiraKiraAnim') && at('KiraKiraAnim') < at('Glow07'), fx);
check('a texture of 3 frames: a loop through the 3', /kfxa[^>]*KiraKiraAnim[^>]*background-size:300% 100%[^>]*steps\(3, jump-none\)/.test(fx), fx);
check('a picture of one frame: an image', /<img src="\/assets\/effects\/Glow07.png"/.test(fx), fx);
check('no effect and no object: no picture', F.korokPicture({ type: 'korok', puzzle: 'LiftUpRock' }) === '');
done();
