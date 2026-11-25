// Checks the notes on pinned icons (app/web/focus.js pinNote, setPinNote, noteAllowed): a note is kept by the icon's
// key in totknotes.pinnotes, written trimmed and at most 200 characters, and writing one pins the icon; an empty one
// removes the note and leaves the pin; the kinds the app makes from the save or the live game (the game's stamps and
// pins, the horse, a medallion, a quest's step, a Compendium place, the dragons) take none, a note left under such a
// key included. The tooltip and the Nearest row were checked in the page (2026-11-24).
//
//   node spike/test_pinnotes.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadParts } = require('./jskit');

const stored = {};
const localStorage = { getItem: (k) => (k in stored ? stored[k] : null), setItem: (k, v) => { stored[k] = String(v); } };
stored['totknotes.pinnotes'] = JSON.stringify({ 'horse|surface|5|5': 'left over' });
let changed = 0, drawn = 0;
const focus = { icons: new Set() };
const TYPES = { shrine: {}, chest: {}, horse: {}, stamp: {}, pin: {}, medallion: {}, quest: {}, entrypin: {},
                dragon: { live: true }, heropath: { path: true } };
const F = loadParts(['focus.js'], ['markerKey', 'PIN_NOTE_MAX', 'NOTE_NOT_KINDS', 'pinNotes', 'noteAllowed', 'pinNote', 'setPinNote', 'pinNotesShown'],
                    { localStorage, focus, TYPES, focusChanged: () => changed++, draw: () => drawn++ });
// (the Nearest rows are made again through onLive: not loaded here, so typeof finds none)

const shrine = { type: 'shrine', layer: 'surface', pos: [-4537.6, 262, -2879.7] };
const key = F.markerKey(shrine);
check('a placed icon takes a note', F.noteAllowed(shrine) && F.noteAllowed({ type: 'chest' }));
for (const t of ['stamp', 'pin', 'horse', 'medallion', 'quest', 'entrypin', 'dragon', 'heropath', 'nosuchkind']) {
  check(`no note on a ${t}`, !F.noteAllowed({ type: t, layer: 'surface', pos: [0, 0, 0] }));
}
check('a note kept under a horse\'s key is not shown', F.pinNote({ type: 'horse', layer: 'surface', pos: [5, 0, 5] }) === '');

F.setPinNote(shrine, '  come back   with\n a fire weapon  ');
check('written trimmed, its spaces made one', F.pinNote(shrine) === 'come back with a fire weapon', F.pinNote(shrine));
check('...kept in totknotes.pinnotes by the icon\'s key', JSON.parse(stored['totknotes.pinnotes'])[key] === 'come back with a fire weapon',
      stored['totknotes.pinnotes']);
check('...and the icon pinned', focus.icons.has(key) && changed === 1, [...focus.icons]);
check('the same note found by the key given (nearby.js keyOf)', F.pinNote(shrine, key) === 'come back with a fire weapon');

F.setPinNote(shrine, 'x'.repeat(500));
check('at most 200 characters', F.pinNote(shrine).length === 200 && changed === 1 && drawn === 1, F.pinNote(shrine).length);

F.setPinNote(shrine, 'x'.repeat(199) + '🔥🔥');
check('cut by characters: an emoji at the end kept whole', F.pinNote(shrine) === 'x'.repeat(199) + '🔥', F.pinNote(shrine).slice(195));

F.setPinNote(shrine, '   ');
check('an empty note removes it', F.pinNote(shrine) === '' && !(key in JSON.parse(stored['totknotes.pinnotes'])), stored['totknotes.pinnotes']);
check('...and leaves the pin', focus.icons.has(key));

F.setPinNote({ type: 'stamp', layer: 'surface', pos: [1, 0, 1] }, 'nope');
check('a stamp\'s note is not written', !Object.keys(JSON.parse(stored['totknotes.pinnotes'])).some((k) => k.startsWith('stamp|')));
done();
