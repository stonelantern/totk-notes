// Checks the notes on icons (app/web/focus.js pinNote, setPinNote, noteAllowed, noteKey, pruneMarkNotes): a note is
// kept by the icon's key in totknotes.pinnotes, written trimmed and at most 200 characters; writing one does not pin
// the icon (the player, 2026-11-30); an empty one removes the note. The player's stamps and pins on the game's map take
// one, kept by kind, symbol or colour and place, and it goes when that mark is taken off the map, judged between two
// live readings only when one mark went (loading another save, a loading screen or a failed reading change many at
// once, and must delete nothing). The kinds the app moves on its own (the horse, a medallion, a quest's step, a
// Compendium place, the dragons) take none, a note left under such a key included. The tooltip and the Nearest row
// were checked in the page (2026-11-24).
//
//   node spike/test_pinnotes.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const stored = {};
const localStorage = { getItem: (k) => (k in stored ? stored[k] : null), setItem: (k, v) => { stored[k] = String(v); } };
stored['totknotes.pinnotes'] = JSON.stringify({ 'horse|surface|5|5': 'left over' });
let changed = 0, drawn = 0;
const focus = { icons: new Set() };
const TYPES = { shrine: {}, chest: {}, voice: {}, horse: {}, stamp: {}, pin: { pin: true }, medallion: {}, quest: {}, entrypin: {},
                dragon: { live: true }, heropath: { path: true } };
const F = loadParts(['focus.js'], ['markerKey', 'PIN_NOTE_MAX', 'NOTE_NOT_KINDS', 'noteKey', 'pinNotes', 'noteAllowed', 'pinNote',
                                   'setPinNote', 'saveNotes', 'pinNotesShown', 'MARK_KINDS', 'marksBefore', 'markKeys',
                                   'MARK_GONE_READS', 'markGone', 'pruneMarkNotes', 'marksLost', 'markPinKey', 'forgetMark'],
                    { localStorage, focus, TYPES, focusChanged: () => changed++, draw: () => drawn++ });
// (the Nearest rows are made again through onLive: not loaded here, so typeof finds none)
const kept = () => JSON.parse(stored['totknotes.pinnotes']);

const shrine = { type: 'shrine', layer: 'surface', pos: [-4537.6, 262, -2879.7] };
const key = F.markerKey(shrine);
check('a placed icon takes a note', F.noteAllowed(shrine) && F.noteAllowed({ type: 'chest' }));
check('a stamp and a pin take one', F.noteAllowed({ type: 'stamp' }) && F.noteAllowed({ type: 'pin' }));
for (const t of ['horse', 'medallion', 'quest', 'entrypin', 'dragon', 'heropath', 'nosuchkind']) {
  check(`no note on a ${t}`, !F.noteAllowed({ type: t, layer: 'surface', pos: [0, 0, 0] }));
}
check('a note kept under a horse\'s key is not shown', F.pinNote({ type: 'horse', layer: 'surface', pos: [5, 0, 5] }) === '');

F.setPinNote(shrine, '  come back   with\n a fire weapon  ');
check('written trimmed, its spaces made one', F.pinNote(shrine) === 'come back with a fire weapon', F.pinNote(shrine));
check('...kept in totknotes.pinnotes by the icon\'s key', kept()[key] === 'come back with a fire weapon', stored['totknotes.pinnotes']);
check('...and the icon not pinned', !focus.icons.has(key) && changed === 0, [...focus.icons]);
check('the same note found by the key given (nearby.js keyOf)', F.pinNote(shrine, key) === 'come back with a fire weapon');

const nine = { type: 'voice', vid: 'zelda-9', layer: 'surface', pos: [-254, 180, -1062] }, ten = { ...nine, vid: 'zelda-10', pos: [-254.2, 310, -1062.3] };
F.setPinNote(nine, 'by the throne');
check('two voice memories told at one place, one above the other: a note is the one\'s it was written on', F.pinNote(nine) === 'by the throne' && F.pinNote(ten) === '', kept());
F.setPinNote(nine, '');

F.setPinNote(shrine, 'x'.repeat(500));
check('at most 200 characters', F.pinNote(shrine).length === 200, F.pinNote(shrine).length);
F.setPinNote(shrine, 'x'.repeat(199) + '🔥🔥');
check('cut by characters: an emoji at the end kept whole', F.pinNote(shrine) === 'x'.repeat(199) + '🔥', F.pinNote(shrine).slice(195));
F.setPinNote(shrine, '   ');
check('an empty note removes it', F.pinNote(shrine) === '' && !(key in kept()), stored['totknotes.pinnotes']);

// ---- stamps and pins: as the save and the live game give them (stamps.js applyMarks, notes.js updateQuestMarkers)
const star = { symbol: 5, layer: 'surface', pos: [100, 200], slot: 0 };
const skull = { symbol: 7, layer: 'surface', pos: [300, 400], slot: 1 };
const red = { colour: 0, layer: 'surface', pos: [-50, 60], y: 120, slot: 0 };
const asMarker = {
  stamp: (s) => ({ type: 'stamp', stamp: s.symbol, layer: s.layer, pos: [s.pos[0], 0, s.pos[1]] }),
  pin: (p) => ({ type: 'pin', pin: p.colour, layer: p.layer, pos: [p.pos[0], p.y, p.pos[1]] }),
};
F.setPinNote(asMarker.stamp(star), 'shop here');
F.setPinNote(asMarker.stamp(skull), 'Lynel');
F.setPinNote(asMarker.pin(red), 'come back');
check('a stamp\'s note is kept by its symbol and place', kept()['stamp|5|surface|100|200'] === 'shop here', stored['totknotes.pinnotes']);
check('another stamp at the same place does not take it', F.pinNote(asMarker.stamp({ ...star, symbol: 2 })) === '');
check('...nor the key nearby.js gives (markerKey) for another symbol', F.pinNote(asMarker.stamp({ ...star, symbol: 2 }), 'stamp|surface|100|200') === '');
check('a pin\'s note found again', F.pinNote(asMarker.pin(red)) === 'come back');

// (readings a second apart: stamps, pins, the server's last save load, Link in the world)
const read = (stamps, pins, loaded = 100, inWorld = true, n = 1) => { for (let k = 0; k < n; k++) F.pruneMarkNotes(stamps, pins, loaded, inWorld); };
read([star, skull], [red]);
check('the first live reading removes nothing', Object.keys(kept()).length === 4, kept());
read([star], [red]);
check('a stamp just gone: its note still kept (not yet confirmed)', kept()['stamp|7|surface|300|400'] === 'Lynel');
read([star], [red]);
check('...two readings: still kept', kept()['stamp|7|surface|300|400'] === 'Lynel');
read([star], [red]);
check('...gone three readings in a row: its note goes', !('stamp|7|surface|300|400' in kept()) && kept()['stamp|5|surface|100|200'] === 'shop here', kept());
read([star], [{ ...red, pos: [10, 10] }], 100, true, 3);
check('a pin moved elsewhere: its note goes', F.pinNote(asMarker.pin(red)) === '', kept());
F.setPinNote(asMarker.pin(red), 'again');
read([star], [red]);
read([], [], 100, true, 3);
check('two marks gone at once (another save, a failed reading): nothing removed', kept()['stamp|5|surface|100|200'] === 'shop here'
      && F.pinNote(asMarker.pin(red)) === 'again', kept());
// (the audit's case: a save with one noted stamp, then a save with none)
read([star], []);
read([], [], 100, true, 1);
read([], [], 250, true, 3);
check('one mark gone as the game loads another save: its note kept', kept()['stamp|5|surface|100|200'] === 'shop here', kept());
read([star], [], 250);
read([], [], 250, false, 4);
check('one mark gone while Link is not in the world (loading): its note kept', kept()['stamp|5|surface|100|200'] === 'shop here', kept());
read([star], [], 250);
read([], [], 250, true, 1);
read([star], [], 250, true, 2);
check('a mark missing from one reading and back (a reading caught half way): its note kept', kept()['stamp|5|surface|100|200'] === 'shop here', kept());
F.marksLost();
read([], [red]);
check('after the game was not read: the next reading starts afresh, nothing removed', kept()['stamp|5|surface|100|200'] === 'shop here', kept());
check('the horse\'s left-over note is untouched', kept()['horse|surface|5|5'] === 'left over');

// ---- a pinned mark goes with its mark (the player, 2026-11-30: Route on a stamp, then Remove, left the map pinned to
// nothing): pinning goes by the icon's place (markerKey), which names no symbol
const diamond = { symbol: 3, layer: 'surface', pos: [700, 800], slot: 2 };
const dKey = F.markerKey(asMarker.stamp(diamond));
F.marksLost();
focus.icons.add(dKey);
changed = 0;
read([star, diamond], []);
read([star], [], 100, true, 2);
check('a pinned stamp just gone (no note): still pinned until confirmed', focus.icons.has(dKey));
read([star], [], 100, true, 1);
check('...gone three readings: unpinned, and the pins told', !focus.icons.has(dKey) && changed === 1, [...focus.icons]);
const other = { ...diamond, symbol: 4 };
focus.icons.add(dKey);
F.forgetMark(F.noteKey(asMarker.stamp(diamond)), F.markKeys([other], []));
check('removed with another of yours at that place: that one stays pinned', focus.icons.has(dKey));
F.forgetMark(F.noteKey(asMarker.stamp(diamond)), F.markKeys([star], []));
check('removed by the app (its Remove): unpinned at once', !focus.icons.has(dKey));
F.setPinNote(asMarker.pin(red), 'bye');
F.forgetMark(F.noteKey(asMarker.pin(red)), F.markKeys([], []));
check('...and its note gone with it', F.pinNote(asMarker.pin(red)) === '');
done();
