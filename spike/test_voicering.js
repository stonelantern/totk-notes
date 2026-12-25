// Checks the ring round the icon of the voice memory being told (app/web/voice.js voiceWave and drawVoiceTold, voiceplay.js
// voiceLoud, gl.js soundRing; the player's wish of 2026-12-25: that it follows the voice, and is not taken for a pinned icon's).
// It is the line of the game's own noise meter, bent down both sides of the portrait: held here against that one's formula and the
// steps of its phases, written out again as they were read from the game (docs/RESEARCH.md "The noise meter, and the ring of a
// memory being told"). Then when it is there, how loud a moment of a sound is for it, and that the ring of a pinned icon makes room
// for it. Then the same drawn on a real graphics card (gpukit.js; without one this part is not checked, and it says so): the line
// where the formula has it, alike on both sides, in the game's colours on every ground, on its disc; nothing cut off, nothing else
// of the frame touched. And the memories' icons, which lie under all the others with their ring under them.
//
//   node spike/test_voicering.js        (spike/run_tests.py runs it with the others; with `show` it prints what was measured)
'use strict';
const fs = require('fs');
const path = require('path');
const { check, done, loadParts, cutParts } = require('./jskit');
const { onCard } = require('./gpukit');

const near = (a, b, by) => Math.abs(a - b) <= by, same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
// How far each of the meter's 16 phases turns in a frame of the game's (radians), and its line at x, 0 to 1 from one end to the
// other. `dense`: the loudness that says how many waves there are. (The phases begin where the page has them begin.)
const TURNS = [0.19605, -0.17635, 0.07365, -0.16771, -0.15403, 0.06837, 0.15146, -0.05702, 0.20108, 0.05555, -0.09291, 0.06929, 0.04112, 0.15127, 0.22599, 0.02381];
const meter = (x, loud, t, dense) => TURNS.reduce((sum, turn, k) => sum + 0.9 ** k * Math.sin(2 * Math.PI * x * (30 * dense + k) + turn * 30 * t + 1.7 * k), 0) * Math.sin(Math.PI * x) * (0.05 + loud) * 0.15;
// The portrait's edge, in the icon's units (it is 44 across).
const PORTRAIT = 22;

// ---- the line, when it is there, and where

const RING = ['UI_FPS', 'VOICE_STEPS', 'VOICE_METER', 'VOICE_LOOK', 'voiceWave', 'vring', 'VOICE_GOES', 'voiceGone', 'voiceToldTurn', 'voiceUnseen', 'drawVoiceTold'];
{
  const drawn = [];
  const P = loadParts(['images.js', 'voice.js'], RING, {
    GLR: { RING_POINTS: 128, soundRing: (x, y, k, radii, look, there) => drawn.push({ x, y, k, radii: [...radii], there }) },
    performance: { now: () => 1000 * P.clock }, clock: 0, draw: () => { P.asked++; }, asked: 0, frameAnimated: false, loud: 0, heard: [], voiceLoud: (id) => { P.heard.push(id); return P.loud; },
    voice: { markers: [{ vid: 'a', pos: [100, 0, 100] }, { vid: 'b', pos: [200, 0, 100] }] }, state: { selected: -1, hideIcons: false, get markers() { return P.voice.markers; } },
    markerShown: () => true, HOVER_GROW: 1.4, toScreen: (x, z) => [x * 2, z * 2], iconScale: () => 0.8, mapView: { w: 900, h: 700 } });
  const line = (loud, t) => P.voiceWave(loud, t), swing = (r) => Math.max(...r) - Math.min(...r), middle = line(0, 0)[0];

  // (how far it swings to the meter's 1 is the page's own; by one point of it, all the others are due)
  const off = [], by = (line(1, 3)[50] - middle) / meter(50 / 127, 1, 3, 0.2);
  for (const [loud, t] of [[0, 3], [0.2, 3], [0.5, 77.7], [1, 1234.5]]) line(loud, t).forEach((r, i) => { if (!near(r - middle, by * meter(i / 127, loud, t, 0.2), 1e-6)) off.push([loud, t, i]); });
  check('the line is the game\'s meter\'s, at every loudness and every moment, with as many waves as that one has at 0.2', off.length === 0 && by > 0, [by, off.slice(0, 5)]);
  const many = (f) => Array.from({ length: 3000 }, (_, k) => f(line(k % 101 / 100, 10 + k * 0.137)));
  check('... held at both ends, where its two sides meet', many((r) => Math.max(Math.abs(r[0] - middle), Math.abs(r[127] - middle))).every((d) => d < 1e-6));
  const rest = Array.from({ length: 300 }, (_, k) => line(0, k * 0.37)), full = Array.from({ length: 300 }, (_, k) => line(1, k * 0.37));
  check('no voice: a line that lies nearly still, clear of the portrait and of the disc\'s edge', rest.every((r) => swing(r) < 3 && Math.min(...r) > PORTRAIT + 3 && Math.max(...r) < P.VOICE_LOOK.disc[0] - 3), [Math.max(...rest.map(swing))]);
  check('... at its loudest: waves many times as high', Math.min(...full.map(swing)) > 4 * Math.max(...rest.map(swing)), [Math.min(...full.map(swing))]);
  // (the sum of all the waves at once, which never happens, with the glow of 3 sigma: beyond that nothing of it can be on the map in view)
  const most = middle + by * 1.05 * 0.15 * TURNS.reduce((s, _, k) => s + 0.9 ** k, 0) + 3 * P.VOICE_LOOK.glow[3];
  check('... and never beyond what it is taken to reach', 2 * most <= P.VOICE_METER.wide && 2 * most > P.VOICE_METER.wide - 5, [2 * most, P.VOICE_METER.wide]);

  // When: a third of a second to come, as long as wanted, and the same to go.
  const seen = (now) => { P.clock = now; drawn.length = 0; P.frameAnimated = false; P.drawVoiceTold(now); return drawn.map((d) => `${P.voice.markers.find((m) => m.pos[0] * 2 === d.x).vid}${Math.round(10 * d.there)}`).join(' '); };
  const turn = (now, id, on) => { P.clock = now; P.voiceToldTurn(id, on); }, film = (from, n) => Array.from({ length: n }, (_, k) => seen(from + (k + 0.05) / 30)).join(' ').trim();
  check('no memory told: nothing, and the map is not drawn on for it', seen(1) === '' && !P.frameAnimated);
  turn(400, 'a', true);
  check('it comes in a third of a second', film(400, 12) === 'a0 a1 a2 a3 a4 a5 a6 a7 a8 a9 a10 a10' && P.asked === 1, film(400, 12));
  check('... and stands, however long, and the map is drawn on for it', seen(460) === 'a10' && seen(4000) === 'a10' && P.frameAnimated);
  check('... round its icon, as large as that is', drawn.length === 1 && drawn[0].x === 200 && drawn[0].y === 200 && near(drawn[0].k, 0.8, 1e-9), drawn[0]);
  P.state.selected = 0;
  seen(4000);
  check('... and grown with it under the mouse', near(drawn[0].k, 0.8 * 1.4, 1e-9), drawn[0].k);
  P.state.selected = -1;
  turn(5000, 'a', false);
  check('paused, or told: it goes in a third of a second', film(5000, 12) === 'a10 a9 a8 a7 a6 a5 a4 a3 a2 a1' && P.vring.told.size === 0 && !P.frameAnimated, film(5000, 12));
  turn(6000, 'a', true);
  seen(6010);
  turn(6010, 'a', false);
  const last = seen(6010 + 4.05 / 30);
  turn(6010 + 4.1 / 30, 'a', true);
  check('played on while it goes: from where it is, no jump', last === 'a6' && film(6010 + 4.1 / 30, 6) === 'a6 a7 a8 a9 a10 a10', [last, film(6010 + 4.1 / 30, 6)]);
  turn(6020, 'a', false);
  turn(6020, 'b', true);
  check('another one is told: the one goes where it is, the other comes at its own', film(6020, 11) === 'a10 b0 a9 b1 a8 b2 a7 b3 a6 b4 a5 b5 a4 b6 a3 b7 a2 b8 a1 b9 b10', film(6020, 11));
  turn(6030, null, true);
  turn(6030, 'c', true);
  check('nobody\'s turn, or one the map has no icon of: nothing, no error', seen(6031) === 'b10');
  P.vring.told.clear();
  turn(6100, 'a', true);
  P.loud = 0;
  seen(6100 + 0.5 / 30);
  check('it comes out from behind the portrait', drawn[0].k * Math.max(...drawn[0].radii) < 0.8 * PORTRAIT, [drawn[0].k, Math.max(...drawn[0].radii)]);

  // What moves it: the voice, as long as it has the word. One that goes keeps the height it had: the voice is cut off, not its picture.
  P.loud = 0.7;
  seen(6200);
  const told = drawn[0].radii, askedFor = P.heard.at(-1);
  check('as loud as the voice is at that moment', askedFor === 'a' && same(told, line(0.7, 6200)), askedFor);
  turn(6201, 'a', false);
  P.loud = 0;
  const heard = P.heard.length;
  seen(6201 + 3 / 30);
  check('going, it keeps the height it had', same(drawn[0].radii, line(0.7, 6201 + 3 / 30)) && P.heard.length === heard);
  P.vring.told.clear();
  turn(6300, 'a', true);
  P.loud = 1;
  const spot = (x, y) => { P.voice.markers = [{ vid: 'a', pos: [x / 2, 0, y / 2] }]; P.heard.length = 0; return [seen(6310) ? 1 : 0, P.frameAnimated ? 1 : 0, P.heard.length].join(''); };
  // (0.8 of its reach to either side)
  const w = 0.8 * P.VOICE_METER.wide / 2, spots = [[450, 350], [-w + 1, 350], [-w - 1, 350], [450, -w + 1], [450, -w - 1], [900 + w - 1, 350], [901 + w, 350], [450, 700 + w - 1], [450, 701 + w]].map(([x, y]) => spot(x, y)).join(' ');
  check('off the map in view it is not drawn, nor the map for it, nor its sound asked for', spots === '111 111 000 111 000 111 000 111 000', spots);
}

// ---- how loud it is

async function loudness() {
  const rate = 8000, asked = [];
  // A sound: [seconds, how loud] one after another.
  const sound = (parts, by = 1) => Float32Array.from(parts.flatMap(([secs, a]) => Array.from({ length: Math.round(secs * rate) }, (_, i) => by * a * Math.SQRT2 * Math.sin(i * 0.9))));
  const make = (about, pcm) => {
    const P = loadParts(['voicemedia.js', 'voiceplay.js'], ['VOICE_STEP', 'voiceLevels', 'voiceSoundUrl', 'VOICE_BLEND', 'voiceHeard', 'voiceLoud'], {
      voiceSounds: new Map([['zelda-1', about]]), vnow: { id: 'zelda-1', on: true, asked: false }, encodeURIComponent, at: 0, telling: true, voiceAt: () => P.at, voiceTelling: () => P.telling,
      voiceAsk: (f) => f(), fetch: async (url) => { asked.push(url); return { arrayBuffer: async () => url }; }, voiceDecode: async () => { if (!pcm) throw new Error('no sound'); return { pcm, rate, long: pcm.length / rate }; } });
    return P;
  };
  const come = () => new Promise((ok) => { setTimeout(ok, 5); }), PARTS = [[0.5, 0.9], [1, 0], [2, 0.3], [2, 0.15], [1, 0], [0.5, 0.9]];
  // (the memory is a part of its file, from 0.5 to 6.5: what lies beside it is not its own, and louder)
  const about = { key: 'x y', from: 0.5, to: 6.5 }, P = make(about, sound(PARTS)), loud = (at) => { P.at = at; return P.voiceLoud('zelda-1'); };
  check('its file still to come: no loudness', loud(2) === 0 && loud(2) === 0);
  await come();
  check('... which is asked for once, by its own address', same(asked, ['/api/voice/sound?id=zelda-1&v=x%20y']), asked);
  check('as loud as it is told: 1 for its loud moments, half for those half as loud, none for its silences', near(loud(2), 1, 0.02) && near(loud(4), 0.5, 0.02) && loud(0.5) < 0.01 && loud(5.5) < 0.01, [0.5, 2, 4, 5.5].map(loud));
  const rise = [0.9, 0.94, 0.97, 1, 1.03, 1.06, 1.1].map(loud);
  check('it swells and falls in a tenth of a second, neither late nor early', rise[0] < 0.01 && near(rise[3], 0.5, 0.08) && rise[6] > 0.97 && rise.every((v, i) => !i || v >= rise[i - 1]) && near(rise[2] + rise[4], 1, 0.12), rise);
  // (every third of a frame, so wherever the frames fall)
  const steps = Array.from({ length: 541 }, (_, k) => loud(k / 90)), jump = Math.max(...steps.slice(3).map((v, i) => Math.abs(v - steps[i])));
  check('... so from one frame to the next it never jumps the whole way', jump < 0.65, jump);
  check('... and what lies beside it in the file is not heard, at its first moment nor at its last', loud(0) === 0 && loud(5.999) === 0, [loud(0), loud(5.999)]);
  // (news while it is told, of another one found: the page forgets what it knows of every sound and asks again, voice.js takeVoice)
  asked.length = 0;
  P.voiceSounds.clear();
  const without = loud(2);
  P.voiceSounds.set('zelda-1', { ...about });
  check('news of another memory: the voice goes on without a break, and its file is not asked for again', near(without, 1, 0.02) && near(loud(2), 1, 0.02) && asked.length === 0, [without, loud(2), asked]);
  P.voiceSounds.set('zelda-1', { ...about, from: 1.5 });
  loud(1); await come();
  check('... its own part made another one, on its page: read anew', asked.length === 1 && loud(0.25) > 0.98 && loud(3) < 0.55, [asked, loud(0.25), loud(3)]);
  // (another one told before the first one's file has come, which comes last)
  const two = make({ key: 'a', from: 0, to: 2 }), given = new Map(), first = sound([[1, 0.9], [1, 0]]), then = sound([[1, 0], [1, 0.9]]), at = (secs) => { two.at = secs; return two.voiceLoud('zelda-2'); };
  two.voiceDecode = (url) => new Promise((ok) => { given.set(url.slice(-1), (pcm) => ok({ pcm, rate, long: 2 })); });
  two.voiceSounds.set('zelda-2', { key: 'b', from: 0, to: 2 });
  two.voiceLoud('zelda-1');
  two.vnow = { ...two.vnow, id: 'zelda-2' };
  at(0.5); await come();
  given.get('b')(then); await come();
  given.get('a')(first); await come();
  check('another is told while the first one\'s file is on its way: it moves by its own', at(0.5) < 0.01 && at(1.5) > 0.98, [at(0.5), at(1.5)]);
  const soft = make({ key: 'k', from: 0.5, to: 6.5 }, sound(PARTS, 0.05));
  soft.at = 2; soft.voiceLoud('zelda-1'); await come();
  const other = [soft.voiceLoud('zelda-1')]; soft.at = 4; other.push(soft.voiceLoud('zelda-1'));
  check('a recording 20 times as soft: the same', near(other[0], 1, 0.02) && near(other[1], 0.5, 0.02), other);
  P.at = 2;
  const quiet = [];
  for (const [what, now, telling, id] of [['paused', { ...P.vnow, on: false }, false, 'zelda-1'], ['asked for, not yet there', { ...P.vnow, asked: true }, true, 'zelda-1'], ['another is told', { ...P.vnow, id: 'zelda-2' }, true, 'zelda-1'], ['nothing is told', null, false, 'zelda-1'], ['not known', P.vnow, true, 'zelda-3'], ['told, its answer still to come', { ...P.vnow, id: 'zelda-3' }, true, 'zelda-3']]) {
    P.vnow = now; P.telling = telling;
    if (P.voiceLoud(id) !== 0) quiet.push(what);
  }
  check('while nothing of it sounds: none', quiet.length === 0, quiet);
  asked.length = 0;
  const none = make({ key: 'k', from: 0, to: null });
  none.at = 1; none.voiceLoud('zelda-1'); await come();
  check('a file that cannot be read: none, no error, and it is not asked for again and again', none.voiceLoud('zelda-1') === 0 && none.voiceLoud('zelda-1') === 0 && asked.length === 1, asked);
  const whole = make({ key: 'k', from: 0, to: null }, sound([[1, 0.2], [1, 0]]));
  whole.at = 0.5; whole.voiceLoud('zelda-1'); await come();
  const all = whole.voiceLoud('zelda-1'), empty = make({ key: 'k', from: 0, to: null }, new Float32Array(rate));
  empty.at = 0.5; empty.voiceLoud('zelda-1'); await come();
  check('one that is a file of its own: to its end; one with nothing in it: none', near(all, 1, 0.02) && empty.voiceLoud('zelda-1') === 0, [all, empty.voiceLoud('zelda-1')]);
}

// ---- beside the others: the pins' rings, the icons, the frame's order

{
  const rings = [], pinned = new Set(['a', 'b']), list = ['a', 'b', 'c'].map((vid, i) => [{ type: 'voice', vid, pos: [10 * i, 0, 0] }, false]).concat([[{ type: 'shrine', pos: [50, 0, 0] }, false]]);
  const over = { overlay: 1 }, P = loadParts(['focus.js'], ['FOCUS_PART', 'focusHide', 'drawFocus'], {
    PARTS: { PaMapIconChallenge_00: { layers: [{ name: 'P_Effect_00' }, { name: 'P_Icon_00' }] } }, UI_FPS: 30, ctx: over, overlay: { getContext: () => over }, mapView: { w: 900, h: 700 }, toScreen: (x, z) => [x + 100, z + 100],
    iconSize: () => 44, TYPES: { quest: { size: 44 } }, drawPartGL: (name, x) => rings.push(x - 100), focusActive: () => true, focus: { still: false }, frameAnimated: false, state: { layer: 'surface' },
    visibleMarkers: () => list, isFocused: (m) => pinned.has(m.vid) || m.type === 'shrine', nearHovered: () => [{ ...list[0][0], layer: 'surface' }], vring: { told: new Map() } });
  P.drawFocus(1);
  check('pinned icons: a ring round each, and round the one its row in Find is pointed at', rings.join() === '0,10,50,0', rings);
  P.vring.told.set('a', { on: true });
  rings.length = 0;
  P.drawFocus(1);
  check('... but for the memory being told, which has its voice\'s: never two rings round one icon', rings.join() === '10,50', rings);
  P.vring.told.clear();
  rings.length = 0;
  P.drawFocus(1);
  check('... which has its own again once that one has gone', rings.join() === '0,10,50,0', rings);
}
{
  // The frames as the page draws them: one when it is asked for, and one more after each in which something moved (frames.js animate);
  // the pins' rings come first in each (mapgl.js renderGL). This pinned memory is all there is on the map: nothing else has it drawn on.
  const shown = [], m = { type: 'voice', vid: 'a', pos: [100, 0, 100] }, over = { overlay: 1 };
  const P = loadParts(['images.js', 'focus.js', 'voice.js'], [...RING, 'FOCUS_PART', 'focusHide', 'drawFocus'], {
    PARTS: { PaMapIconChallenge_00: { layers: [{ name: 'P_Effect_00' }] } }, ctx: over, overlay: { getContext: () => over }, mapView: { w: 900, h: 700 }, toScreen: (x, z) => [x, z], iconSize: () => 44, iconScale: () => 1, HOVER_GROW: 1.4,
    TYPES: { quest: { size: 44 } }, drawPartGL: () => { shown.push('gold'); P.frameAnimated = true; }, GLR: { RING_POINTS: 128, soundRing: () => shown.push('violet') }, voiceLoud: () => 0.5, focusActive: () => true, focus: { still: false },
    frameAnimated: false, asked: 0, draw: () => { P.asked++; }, clock: 0, performance: { now: () => 1000 * P.clock }, state: { layer: 'surface', selected: -1, hideIcons: false, markers: [m] }, voice: { markers: [m] }, markerShown: () => true,
    visibleMarkers: () => [[m, false]], isFocused: () => true, nearHovered: () => [] });
  const frames = (from, secs) => {
    const out = [];
    for (let k = 0; k < 30 * secs; k++) {
      if (!P.asked && !P.frameAnimated) continue;
      P.asked = 0; P.frameAnimated = false; P.clock = from + (k + 0.05) / 30; shown.length = 0;
      P.drawFocus(P.clock); P.drawVoiceTold(P.clock); out.push(shown.join('+') || 'none');
    }
    return out;
  };
  for (const still of [false, true]) {
    P.focus.still = still; P.clock = 10; P.draw();
    const before = frames(10, 1); P.clock = 20; P.voiceToldTurn('a', true);
    const told = frames(20, 2); P.clock = 30; P.voiceToldTurn('a', false);
    const after = frames(30, 2), back = after.indexOf('gold');
    check(`a pinned memory${still ? ', its ring held still' : ''}: gold, violet while it is told, and gold again at once, with nothing else that moves`,
      before.every((f) => f === 'gold') && told.length === 60 && told.every((f) => f === 'violet') && back > 9 && back < 13 && after.slice(back).every((f) => f === 'gold') && after.length === (still ? back + 1 : 60), [before.length, told.length, after.slice(0, 14)]);
  }
}
{
  const P = loadParts(['core.js', 'images.js', 'view.js'], ['TYPES', 'partOf', 'ICON_LAYERS', 'layerRank', 'drawingOrder'],
    { FAR_SCALE: 0.3, CAVE_CHECK: {}, SHRINE_COLOR: [], SHRINE_FOUND: 2, placeIcon: (m) => ({ part: m.part }) });
  const kinds = ['shrine', 'voice', 'chest', 'cave', 'stamp', 'bubbul', 'korok', 'voice', 'tower', 'pin', 'location'].filter((t) => P.TYPES[t]);
  const got = P.drawingOrder(kinds.map((type, i) => [{ type, i, part: 'PaMapIconBuilding_00' }, i % 2 === 1, 0, i])).map(([m]) => m.type);
  check('the memories\' portraits lie under every other icon, found or not', kinds.length === 11 && got.slice(0, 2).join() === 'voice,voice' && got.slice(2, 4).sort().join() === 'bubbul,chest' && got.length === 11, got);
}
{
  const order = [], note = (name) => () => { order.push(name); }, names = ['drawTilesGL', 'drawGeoglyphsGL', 'drawHeroPathGL', 'drawKorokLinesGL', 'drawFocusGL', 'drawLabelsGL', 'drawTowerFxGL', 'drawVoiceTold', 'drawMarkersGL', 'drawWarps', 'drawVoicePulse', 'drawLink', 'korokHint', 'drawDragons', 'dungeonDrawGL', 'drawHighlights'];
  const el = { width: 0, height: 0 }, P = loadParts(['mapgl.js'], ['renderGL'], { ...Object.fromEntries(names.map((n) => [n, note(n)])), GLR: { begin: note('begin'), end: note('end') }, performance: { now: () => 0 }, devicePixelRatio: 1, MAP_BG: [0, 0, 0],
    mapView: { w: 10, h: 10 }, overlay: el, ctx: { setTransform() {}, clearRect() {} }, state: { dungeon: null, hideIcons: false, mouse: null, cx: 0, cz: 0 }, toWorld: () => [0, 0], gameNum: String, $: () => el });
  const at = (n) => order.indexOf(n), under = () => at('drawVoiceTold') >= 0 && at('drawVoiceTold') < at('drawMarkersGL') && at('drawMarkersGL') < at('drawVoicePulse');
  P.renderGL();
  check('the ring lies over the map and its names, and under the icons, the portraits too', under() && at('drawLabelsGL') < at('drawVoiceTold') && at('drawFocusGL') < at('drawVoiceTold') && order.filter((n) => n === 'drawVoiceTold').length === 1, order);
  order.length = 0;
  P.state.dungeon = { key: 'x' };
  P.renderGL();
  check('... on a temple\'s map as well', under() && at('dungeonDrawGL') < at('drawVoiceTold'), order);
}

// ---- drawn

const code = [
  fs.readFileSync(path.join(__dirname, '..', 'app', 'web', 'gl.js'), 'utf8'),
  `var W = 200, H = 200, RATIO = 1, SPOT = [100, 100], LOUD = 0, SIZE = 1, frameAnimated = false, draw = () => {}, HOVER_GROW = 1.4, iconScale = () => SIZE, markerShown = () => true, voiceLoud = () => LOUD, toScreen = () => SPOT, mapView = { w: W, h: H };
   var PORTRAIT = ${PORTRAIT}, voice = { markers: [{ vid: 'a', pos: [0, 0, 0] }] }, state = { selected: -1, hideIcons: false, get markers() { return voice.markers; } };`,
  cutParts(['images.js', 'voice.js'], RING),
].join('\n');

async function inPage() {
  const canvas = document.createElement('canvas');
  document.body.append(canvas);
  if (!GLR.init(canvas)) return { none: String(GLR.failure) };
  const gl = canvas.getContext('webgl2'), linear = (v) => (v / 255 <= 0.04045 ? v / 255 / 12.92 : ((v / 255 + 0.055) / 1.055) ** 2.4), sum = (c) => c[0] + c[1] + c[2];
  const frame = (ground, f) => {
    GLR.begin(W, H, RATIO, ground.map(linear)); f(); GLR.end();
    const w = canvas.width, h = canvas.height, px = new Uint8Array(w * h * 4);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    const at = (x, y) => { const i = 4 * ((h - 1 - Math.floor(y)) * w + Math.floor(x)); return [px[i], px[i + 1], px[i + 2]]; };
    at.px = px;
    return at;
  };
  const tell = (loud, t = 50) => () => { LOUD = loud; vring.told.set('a', { on: true, at: 0, from: 0, loud: 0 }); drawVoiceTold(t); };
  const most = (a, b) => { let m = 0; for (let i = 0; i < a.px.length; i++) m = Math.max(m, Math.abs(a.px[i] - b.px[i])); return m; };
  const lab = (c) => { const [r, g, b] = c.map(linear), f = (t) => (t > 0.008856 ? Math.cbrt(t) : 7.787 * t + 16 / 116);
    const X = f((0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047), Y = f(0.2126 * r + 0.7152 * g + 0.0722 * b), Z = f((0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883); return [116 * Y - 16, 500 * (X - Y), 200 * (Y - Z)]; };
  const apart = (a, b) => { const p = lab(a), q = lab(b); return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]); }, violet = (c) => Math.min(c[0], c[2]) - c[1];
  const out = { grounds: [], line: [], mirror: 0, cut: 0, whole: 0, frame: 0, sharp: [], half: [], sizes: [] }, BLACK = [0, 0, 0];
  // (the last is snow, the palest thousandth of the surface's tiles: measured on 5.2 million of their pixels, 2026-12-25)
  const GROUNDS = [['brown land', [72, 57, 16]], ['pale land', [125, 116, 84]], ['the Depths', [159, 145, 176]], ['the sky', [142, 143, 125]], ['black', BLACK], ['snow', [201, 200, 179]]];

  // Where the line is: on 48 rays down each side, its brightest point against the radius the page asked for.
  for (const [loud, t] of [[0, 50], [0.3, 50], [0.3, 93.7]]) {
    const at = frame(BLACK, tell(loud, t)), radii = voiceWave(loud, t), off = [];
    for (let k = 1; k < 49; k++) for (const side of [1, -1]) {
      const a = Math.PI * k / 49, i = a / Math.PI * 127, due = radii[Math.floor(i)] + (radii[Math.ceil(i)] - radii[Math.floor(i)]) * (i % 1);
      let got = [0, 0], sumR = 0, all = 0;
      for (let r = due - 5; r <= due + 5; r += 0.1) { const c = at(100 + side * r * Math.sin(a), 100 - r * Math.cos(a)), v = c.map(linear)[2]; if (v > 0.5) { sumR += r; all++; } }
      off.push(all ? Math.abs(sumR / all - due) : 9);
    }
    off.sort((a, b) => a - b);
    out.line.push([loud, +off[48].toFixed(2), +off[91].toFixed(2)]);
    for (let y = 0; y < H; y++) for (let x = 0; x < W / 2; x++) { const a = at(x, y), b = at(W - 1 - x, y); out.mirror = Math.max(out.mirror, ...a.map((v, c) => Math.abs(v - b[c]))); }
  }
  // Its colour, its disc, and nothing beyond.
  for (const [name, ground] of GROUNDS) {
    const bare = frame(ground, () => {})(5, 5), at = frame(ground, tell(0)), lines = [], discs = [], beyond = [];
    for (let a = 0; a < 360; a += 3) {
      const ray = (r) => at(100 + r * Math.cos(a * Math.PI / 180), 100 + r * Math.sin(a * Math.PI / 180));
      let best = [0, 0, 0]; for (let r = 25; r < 35; r += 0.25) { const c = ray(r); if (violet(c) > violet(best)) best = c; }
      lines.push(best); discs.push(ray(39)); beyond.push(...[41.5, 45, 60, 90].map((r) => Math.max(...ray(r).map((v, c) => Math.abs(v - bare[c])))));
    }
    const mid = (l) => [0, 1, 2].map((c) => Math.round(l.map((x) => x[c]).sort((p, q) => p - q)[l.length >> 1]));
    // (light through the disc: of the ground's own light, as much as the game's lets through)
    const disc = mid(discs), through = ground.some(Boolean) ? disc.reduce((s, v) => s + linear(v), 0) / ground.reduce((s, v) => s + linear(v), 0) : null;
    out.grounds.push({ name, line: mid(lines), gold: Math.round(Math.min(...lines.map((c) => apart(c, [255, 229, 62])))), white: Math.round(Math.min(...lines.map((c) => apart(c, [255, 255, 255])))), disc: +apart(mid(lines), disc).toFixed(0), through, beyond: Math.max(...beyond) });
  }
  // Its glow, two and a half units beside the line's middle.
  { const at = frame(BLACK, tell(0)), radii = voiceWave(0, 50), haze = [];
    for (let i = 4; i < 124; i++) for (const off of [-2.5, 2.5]) { const a = Math.PI * i / 127, r = radii[i] + off; haze.push(at(100 + r * Math.sin(a), 100 - r * Math.cos(a))); }
    out.haze = [0, 1, 2].map((c) => Math.round(haze.reduce((s, v) => s + v[c], 0) / haze.length)); }
  // Nothing of it is cut off where its picture ends: the same drawn in a much larger one (a disc that shows nothing makes it so). On
  // black, where the least light shows.
  for (let k = 0; k < 40; k++) {
    const radii = voiceWave(1, 3.7 * k), bare = (r) => ({ ...VOICE_LOOK, disc: [r, 0] });
    out.cut = Math.max(out.cut, most(frame(BLACK, () => GLR.soundRing(100, 100, 1, radii, bare(1), 1)), frame(BLACK, () => GLR.soundRing(100, 100, 1, radii, bare(95), 1))));
  }
  // A pixel is drawn by the pieces of the line in its direction, not by all of them: against every piece of it, at the steepest
  // waves, wherever the portrait does not lie on it. (By its red alone: the frame keeps light in steps of a sixty-fourth of itself, and
  // blue in twice as coarse ones, gl.js R11F_G11F_B10F.)
  const encoded = (l) => 255 * (l <= 0.0031308 ? 12.92 * l : 1.055 * l ** (1 / 2.4) - 0.055), share = (v) => Math.max(0, Math.min(1, v)), { core, glow } = VOICE_LOOK;
  for (let k = 0; k < 4; k++) {
    const radii = voiceWave(1, 3.7 * k), at = frame(BLACK, () => GLR.soundRing(100, 100, 1, radii, VOICE_LOOK, 1)), points = radii.map((r, i) => [r * Math.sin(Math.PI * i / 127), r * Math.cos(Math.PI * i / 127)]);
    for (let y = 30; y < 170; y++) for (let x = 100; x < 170; x++) {
      const px = x - 99.5, py = 99.5 - y; let d = 99;
      if (Math.hypot(px, py) < PORTRAIT) continue;
      for (let i = 0; i < 127; i++) { const [ax, ay] = points[i], ux = points[i + 1][0] - ax, uy = points[i + 1][1] - ay, t = share(((px - ax) * ux + (py - ay) * uy) / (ux * ux + uy * uy)); d = Math.min(d, Math.hypot(px - ax - t * ux, py - ay - t * uy)); }
      const line = share(core[3] - d + 0.5), haze = Math.max(0, Math.exp(-d * d / (2 * glow[3] ** 2)) - Math.exp(-4.5));
      out.whole = Math.max(out.whole, Math.abs(at(x, y)[0] - encoded(glow[0] * haze * (1 - line) + core[0] * line)));
    }
  }
  // In the middle of a frame, between other things drawn: they stay as they are.
  { const dot = document.createElement('canvas'); dot.width = dot.height = 4; const g = dot.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 4, 4);
    const bar = (x, tint) => GLR.picture(GLR.pictureTexture(dot), x, 5, 12, 190, { tint }), all = (ring) => () => { bar(8, [0.6, 0.1, 0.1, 1]); if (ring) tell(0.4)(); bar(178, [0.1, 0.1, 0.7, 0.5]); bar(8, [0.1, 0.6, 0.1, 0.3]); };
    const a = frame([72, 57, 16], all(true)), b = frame([72, 57, 16], all(false));
    for (let y = 0; y < H; y++) for (const x of [2, 9, 14, 19, 24, 176, 180, 189, 195]) out.frame = Math.max(out.frame, ...a(x, y).map((v, c) => Math.abs(v - b(x, y)[c])));
    // (and it lies over what was drawn before it, under what comes after)
    const c = frame(BLACK, () => { bar(70, [1, 1, 1, 1]); tell(0)(); bar(118, [1, 1, 1, 1]); }); out.over = [c(71 + 5, 100), c(118 + 6, 100)]; }
  // At every fraction of a pixel it has the same light, and at another size of the screen the same shape.
  const light = (at) => { let s = 0; for (let i = 0; i < at.px.length; i += 4) s += linear(at.px[i]) + linear(at.px[i + 1]) + linear(at.px[i + 2]); return s; };
  for (let k = 0; k < 8; k++) { SPOT = [100 + k / 8, 100 + (k * 3 % 8) / 8]; out.sharp.push(light(frame(BLACK, tell(0.3)))); }
  SPOT = [100, 100];
  { const one = light(frame(BLACK, tell(0.3))); for (const [ratio, size] of [[1.5, 1], [2, 1], [1, 1.4]]) { RATIO = ratio; SIZE = size; out.sizes.push(+(light(frame(BLACK, tell(0.3))) / one / (ratio * size) ** 2).toFixed(3)); } RATIO = SIZE = 1; }
  // Coming: half of it there lets half of the ground's light through that all of it takes.
  { const G = [125, 116, 84], part = (there) => frame(G, () => GLR.soundRing(100, 100, 1, voiceWave(0, 50), VOICE_LOOK, there)), at = (f) => linear(f(100 + 27, 100 + 28)[0]);
    out.half = [0, 0.5, 1].map((k) => +(at(part(k)) / linear(G[0])).toFixed(3)); }
  // Gone: nothing left, nothing asked for.
  { vring.told.set('a', { on: false, at: 0, from: 0, loud: 1 }); frameAnimated = false; const at = frame([125, 116, 84], () => drawVoiceTold(0.34)); out.gone = [most(at, frame([125, 116, 84], () => {})), frameAnimated, vring.told.size]; }
  // A program that does not compile among others: said in the driver's words.
  const good = `#version 300 es
  precision highp float; out vec4 o; void main() { o = vec4(1.0); }`;
  try { glPrograms(gl, [[GL_FULLSCREEN_VS, good], [GL_FULLSCREEN_VS, good.replace('vec4(1.0)', 'nothing')], [GL_FULLSCREEN_VS, good]]); out.bad = 'no word of it'; } catch (e) { out.bad = e.message; }
  try { const all = glPrograms(gl, [[GL_FULLSCREEN_VS, good], [GL_FULLSCREEN_VS, good]]); out.good = all.length === 2 && all.every((p) => gl.isProgram(p)) && all[0] !== all[1]; } catch (e) { out.good = String(e); }
  out.error = gl.getError();
  return out;
}

// In a page of its own, a driver that refuses a program (made up: that one's text is spoilt on the way to it). The ring's costs the
// ring alone; one of the map's own stops the start.
async function refused() {
  const real = WebGL2RenderingContext.prototype.shaderSource;
  const start = (word) => {
    WebGL2RenderingContext.prototype.shaderSource = function (s, text) { return real.call(this, s, text.includes(word) ? text.replace('void main', 'refused') : text); };
    const c = document.createElement('canvas');
    document.body.append(c);
    return { c, ok: GLR.init(c), why: GLR.failure };
  };
  const { c, ok, why } = start('uLine'), out = { ring: { ok, why } };
  if (ok) {
    const gl = c.getContext('webgl2'), dot = document.createElement('canvas'); dot.width = dot.height = 4; const g = dot.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 4, 4);
    const take = (f) => { GLR.begin(W, H, 1, [0.1, 0.1, 0.1]); f(); GLR.picture(GLR.pictureTexture(dot), 90, 90, 20, 20); GLR.end(); const px = new Uint8Array(4 * W * H); gl.readPixels(0, 0, W, H, gl.RGBA, gl.UNSIGNED_BYTE, px); return px; };
    const told = take(() => { LOUD = 1; vring.told.set('a', { on: true, at: 0, from: 0, loud: 0 }); drawVoiceTold(50); }), bare = take(() => {});
    Object.assign(out.ring, { same: told.every((v, i) => v === bare[i]), map: [bare[0], bare[4 * (100 * W + 100)]], error: gl.getError() });
  }
  const own = start('srgbEncode(c.rgb)');
  out.own = { ok: own.ok, why: own.why };
  return out;
}

(async () => {
  await loudness();
  const [r, not] = await Promise.all([onCard(code, inPage), onCard(code, refused)]);
  if (!check('the map\'s drawing starts (its shaders compile)', !r.none, r.none) || !check('the page ran it', !r.threw, r.threw)) done();
  if (process.argv[2] === 'show') console.log(JSON.stringify(r, null, 1));
  check('no graphics error', r.error === 0, r.error);
  check('the line is where the meter\'s formula has it, down both sides (pixels off: half of them, 19 of 20)', r.line.every(([, half, nearly]) => half <= 0.3 && nearly <= 1.2), r.line);
  check('... its two sides alike', r.mirror <= 1, r.mirror);
  // (the layout's rgb(188, 32, 255), which is linear light: 223, 99, 255 on the screen. Read off the game's own at full noise: r/b 0.73, g/b 0.17 in linear light)
  check('... violet as the game\'s, on every ground the same', r.grounds.every((g) => near(g.line[0], 223, 3) && near(g.line[1], 99, 3) && g.line[2] >= 253), r.grounds.map((g) => [g.name, g.line]));
  check('... far from the gold of a pinned icon\'s ring and the white of a clicked one\'s', r.grounds.every((g) => g.gold > 100 && g.white > 60), r.grounds.map((g) => [g.name, g.gold, g.white]));
  check('... and clear of what it lies on, snow too', r.grounds.every((g) => g.disc > 60), r.grounds.map((g) => [g.name, g.disc]));
  // (the layout's P_NoiseCapture_00 is rgb(255, 0, 238); how faint: as on the game's own screen, where one hardly sees it)
  check('... in a faint haze of the game\'s pink', r.haze[0] > 65 && r.haze[0] < 95 && r.haze[1] < 6 && near(r.haze[0] - r.haze[2], 3, 3), r.haze);
  check('its disc lets as much of the ground\'s light through as the game\'s (alpha 200 of 255)', r.grounds.every((g) => g.through == null || near(g.through, 55 / 255, 0.012)), r.grounds.map((g) => [g.name, g.through]));
  check('... and beyond it the map is untouched', r.grounds.every((g) => g.beyond === 0), r.grounds.map((g) => [g.name, g.beyond]));
  check('its highest waves are not cut off, nor their glow', r.cut <= 1, r.cut);
  check('... nor is any piece of the line forgotten (levels off, any pixel)', r.whole <= 2, r.whole);
  check('what else is drawn in that frame stays as it is', r.frame === 0, r.frame);
  check('... it lies over what comes before it and under what comes after', r.over[0].every((v) => v < 160) && r.over[1].every((v) => v === 255), r.over);
  check('as much light at every fraction of a pixel, so it does not flicker as the map moves (%)', 100 * (Math.max(...r.sharp) / Math.min(...r.sharp) - 1) < 0.5, r.sharp);
  check('... and as large as the screen\'s scaling and its icon make it', r.sizes.every((v) => near(v, 1, 0.03)), r.sizes);
  check('half of it there: half of what it does to the ground', r.half[0] === 1 && near(r.half[1], (1 + r.half[2]) / 2, 0.01) && r.half[2] < 0.3, r.half);
  check('gone: nothing left of it, and the map is not drawn on', String(r.gone) === '0,false,0', r.gone);
  // (the ground, 0.1 in linear light, and a white picture on it: the map is there)
  check('a driver that refuses the ring: the map without it, and the reason for the log', !not.threw && not.ring.ok && not.ring.same && near(not.ring.map[0], 89, 2) && not.ring.map[1] === 255 && not.ring.error === 0 && /^no ring.*ERROR/s.test(not.ring.why), not);
  check('... one that refuses a program of the map\'s own: no start, and why', !not.threw && !not.own.ok && /did not start.*ERROR/s.test(not.own.why), not);
  check('a program that does not compile, among others made with it: the driver\'s own words', /ERROR.*nothing|nothing.*undeclared/s.test(r.bad), r.bad);
  check('... and those that do are all there', r.good === true, r.good);
  done();
})();
