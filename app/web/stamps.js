// The game's stamps and pins, read live, and the Stamp Box that writes them into the game.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- the game's stamps and pins, live (server /api/marks, app/livestamps.py)

// While the game runs, its map's stamps and pins are read from it every second, so one set there shows here at once
// (the save's copy is used otherwise). A right click on the map opens the game's Stamp Box: a stamp or pin chosen
// there is written into the game, where its map shows it the next time it is opened; a right click on one of yours
// offers to remove it.
const marksLive = { on: false, sig: '' };

async function pollMarks() {
  try {
    applyMarks(await getJSON('/api/marks'));
  } catch (e) { /* server restarting */ }
  setTimeout(pollMarks, document.hidden ? 5000 : 1000);
}

// mine: the reply to the app's own change (POST /api/marks), not a reading of the game: it judges no note.
// Not read: while the game runs (a save loading, the title screen) the last ones read stay; once it does not run, the
// save's (main.js pollProgress), pins too (none showed without the game before: the player's list of 2026-11-30, 11).
function applyMarks(r, mine = false) {
  if (!(r && r.live)) {
    if (marksLive.on && state.running) return;
    const was = marksLive.on;
    marksLive.on = false;
    if (typeof marksLost === 'function') marksLost();
    if (!was) return;
    state.stamps = state.stampsSaved || [];
    state.pins = state.pinsSaved || [];
    marksLive.sig = '';
    updateQuestMarkers();
    renderFilters();
    draw();
    return;
  }
  marksLive.on = true;
  // (every reading, the same or not: a removed mark's note goes once it has stayed gone a few readings, focus.js)
  // (Link in the world, out of any loading screen the game's frames show: travel.js loadClock)
  const inWorld = !!state.live && !(typeof loadClock !== 'undefined' && loadClock.on);
  if (!mine && typeof pruneMarkNotes === 'function') pruneMarkNotes(r.stamps, r.pins, r.loaded == null ? null : r.loaded, inWorld);
  // (a pin that appeared plays its placing: markers.js notePins; the app's own change carries no load time)
  notePins(r.pins, mine && pinsBefore ? pinsBefore.loaded : (r.loaded == null ? null : r.loaded));
  const sig = JSON.stringify([r.stamps, r.pins]);
  if (sig === marksLive.sig) return;
  state.stamps = r.stamps;
  state.pins = r.pins;
  updateQuestMarkers();
  renderFilters();
  draw();
  // (kept only once drawn: a reading that failed part way is taken again by the next poll, not skipped as the same)
  marksLive.sig = sig;
}
pollMarks();

const STAMP_ICONS = ['MapIconWeapon_72x72~w', 'MapIconCuisine_72x72~w', 'MapIconHuman_72x72~w', 'MapIconSquare_72x72~w',
                     'MapIconHeart_72x72~w', 'MapIconStar_72x72~w', 'MapIconTreasureBox_72x72~w', 'MapIconSkull_72x72~w',
                     'MapIconLeaf_72x72~w', 'MapIconOre_72x72~w'];

// A change to the game's stamps or pins (POST /api/marks: place, move or remove), taken up at once when it is made.
// Returns '' or why it was not (the Stamp Box and an icon's card, card.js, say it).
async function postMarks(body) {
  try {
    const r = await fetch('/api/marks', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                          body: JSON.stringify(body) }).then((x) => x.json());
    if (!r.ok) return r.error || (r.live === false ? 'The game is not running.' : 'Could not place it.');
    marksLive.sig = '';
    applyMarks(r, true);
    return '';
  } catch (e) { return 'Server not reachable.'; }
}

// What removes one of the player's stamps or pins (m: its marker), naming the mark as the map shows it: the server
// removes nothing if the game has changed that slot since.
function removeMarkBody(m) {
  return m.type === 'stamp'
    ? { action: 'remove', kind: 'stamp', slot: m.slot, pos: [m.pos[0], m.pos[2]], symbol: m.stamp }
    : { action: 'remove', kind: 'pin', slot: m.slot, pos: [m.pos[0], m.pos[1], m.pos[2]], colour: m.pin };
}

// Takes one of the player's marks (m: its marker) off the game's map; once done, its note and pinning go with it
// (focus.js forgetMark). Returns '' or why it was not.
async function removeMark(m) {
  const err = await postMarks(removeMarkBody(m));
  if (!err && typeof forgetMark === 'function') forgetMark(noteKey(m), markKeys(state.stamps, state.pins));
  return err;
}

function closeStampBox() {
  const box = $('stampbox');
  if (box) box.hidden = true;
}

function openStampBox(sx, sy) {
  let box = $('stampbox');
  if (!box) {
    box = document.createElement('div');
    box.id = 'stampbox';
    document.body.appendChild(box);
    addEventListener('mousedown', (e) => { if (!box.contains(e.target)) closeStampBox(); });
    addEventListener('keydown', (e) => { if (e.key === 'Escape') closeStampBox(); });
  }
  const [wx, wz] = toWorld(sx, sy);
  const layer = state.layer;
  // A stamp or pin of the player's under the mouse: offered for removal.
  const hit = state.selected >= 0 ? state.markers[state.selected] : null;
  const mine = hit && (hit.type === 'stamp' || hit.type === 'pin') && hit.slot != null ? hit : null;
  const placed = new Set((state.pins || []).map((p) => p.colour));
  const stamps = (state.stamps || []).length;
  box.innerHTML = `<div class="sbtitle">Stamp Box</div>
    <div class="sbrow">${STAMP_ICONS.map((n, i) =>
      `<button data-stamp="${i}" title="${escapeHtml(STAMP_NAMES[i])}"><img src="/assets/icons/${encodeURIComponent(n)}.png"></button>`).join('')}
      <span class="sbcount">${300 - stamps} / 300</span></div>
    <div class="sbrow pins">${PIN_COLORS.map((c, i) =>
      `<button data-pin="${i}" title="${PIN_NAMES[i]}${placed.has(i) ? ' (moves it here)' : ''}" class="${placed.has(i) ? 'used' : ''}"
        style="--pin: rgb(${c}); --mark: url('/assets/icons/${encodeURIComponent(pinTex(i, '00'))}.png')"><i></i></button>`).join('')}
      <span class="sbcount">${6 - placed.size} / 6</span></div>
    ${mine ? `<button class="sbremove" data-remove="1">Remove ${escapeHtml(mine.name)}</button>` : ''}
    ${hit && typeof togglePin === 'function' ? `<button class="sbremove" data-pinicon="1">${focus.icons.has(markerKey(hit)) ? 'Unpin' : 'Pin'} ${escapeHtml(placeName(hit))}</button>` : ''}
    ${typeof noteAllowed === 'function' && noteAllowed(hit) ? `<button class="sbremove sbnotebtn" data-noteicon="1">${pinNote(hit) ? 'Edit the note' : 'Add a note'}</button>
      <div class="sbnoteedit" hidden><input type="text" maxlength="${PIN_NOTE_MAX}" placeholder="Your note (empty removes it)"
        value="${escapeHtml(pinNote(hit))}"><button class="sbremove" data-notesave="1">Save</button></div>` : ''}
    <div class="sbnote">${marksLive.on ? 'Placed in your game: its map shows it the next time you open it.'
                                      : 'Start the game to place stamps and pins in it.'}</div>`;
  box.hidden = false;
  box.style.left = `${Math.min(sx + 8, innerWidth - box.offsetWidth - 8)}px`;
  box.style.top = `${Math.min(sy + 8, innerHeight - box.offsetHeight - 8)}px`;
  const send = async (body) => {
    const err = await postMarks(body);
    if (err) box.querySelector('.sbnote').textContent = err; else closeStampBox();
  };
  for (const b of box.querySelectorAll('[data-stamp]')) {
    b.onclick = () => send({ action: 'stamp', pos: [wx, wz], layer, symbol: +b.dataset.stamp });
  }
  for (const b of box.querySelectorAll('[data-pin]')) {
    // Link's own height when he is on this layer: the game places a pin at the height of the ground under it.
    const y = state.live && layerOf(state.live) === layer ? state.live[1] : null;
    b.onclick = () => send({ action: 'pin', pos: [wx, wz], layer, colour: +b.dataset.pin, y });
  }
  const pinb = box.querySelector('[data-pinicon]');
  if (pinb) pinb.onclick = () => { togglePin(hit); closeStampBox(); };
  // The note's field opens in the box (which is moved up if it now runs off the window); Enter or Save keeps it.
  const noteb = box.querySelector('[data-noteicon]');
  if (noteb) {
    const edit = box.querySelector('.sbnoteedit'), input = edit.querySelector('input');
    const save = () => { setPinNote(hit, input.value); closeStampBox(); };
    noteb.onclick = () => {
      noteb.hidden = true;
      edit.hidden = false;
      box.style.left = `${Math.max(8, Math.min(sx + 8, innerWidth - box.offsetWidth - 8))}px`;
      box.style.top = `${Math.max(8, Math.min(sy + 8, innerHeight - box.offsetHeight - 8))}px`;
      input.focus();
      input.select();
    };
    edit.querySelector('[data-notesave]').onclick = save;
    input.onkeydown = (e) => { if (e.key === 'Enter') { e.preventDefault(); save(); } };
  }
  const rm = box.querySelector('[data-remove]');
  if (rm) {
    rm.onclick = async () => {
      const err = await removeMark(mine);
      if (err) box.querySelector('.sbnote').textContent = err; else closeStampBox();
    };
  }
}

canvas.addEventListener('contextmenu', (e) => {
  e.preventDefault();
  if (typeof closeCard === 'function') closeCard();
  hoverAt(e.clientX, e.clientY);
  decideEffect();
  openStampBox(e.clientX, e.clientY);
});
