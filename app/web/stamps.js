// The game's stamps and pins, read live, and the Stamp Box that writes them into the game.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- the game's stamps and pins, live (server /api/marks, app/livestamps.py)

// While the game runs, its map's stamps and pins are read from it (the save's copy is used otherwise). The live
// readings carry a number that changes whenever they do (`marks`: the server looks at the game's arrays 30 times a
// second, mapmarks.marks_version), and a change asks for them at once (noteMarks): one set in the game shows here a
// frame or two after the game has it (1.4.0 d; asked only every second before, they came 0.42 s later on average and up
// to a second, measured on the game's own map, 2026-12-19). They are still asked for every second: what judges a mark's
// note gone counts those readings (focus.js pruneMarkNotes), and a stream that carries no number (the arrays not found
// yet) has nothing else. A right click on the map opens the game's Stamp Box: a stamp or pin chosen there is written
// into the game, where its map shows it the next time it is opened; a right click on one of yours offers to remove it.
// seen: the live readings' last number; asking: a request under way; again: another asked for meanwhile; epoch: counts
// the app's own changes; posting: how many of them are under way.
const marksLive = { on: false, sig: '', seen: undefined, asking: false, again: false, epoch: 0, posting: 0 };

// One request for the marks at a time, and one more once it is answered if they were asked for meanwhile, so the
// newest reading is always the last taken. A reply to a request made before one of the app's own changes was taken
// up (postMarks) is dropped: it may not have that change yet, and would show the map without it until the next.
async function askMarks() {
  if (marksLive.asking) { marksLive.again = true; return; }
  marksLive.asking = true;
  try {
    do {
      marksLive.again = false;
      const epoch = marksLive.epoch;
      try {
        const r = await getJSON('/api/marks');
        // (dropped, it is asked again: the game may have changed them since the app's change was read)
        if (epoch === marksLive.epoch) applyMarks(r); else marksLive.again = true;
      } catch (e) { /* server restarting */ }
    } while (marksLive.again);
  } finally { marksLive.asking = false; }
}

async function pollMarks() {
  await askMarks();
  setTimeout(pollMarks, document.hidden ? 5000 : 1000);
}

// A live reading (main.js applyLive): its number for the marks changed (another set, or none read now) asks for them.
function noteMarks(res) {
  const v = res.marks == null ? null : res.marks;
  if (v === marksLive.seen) return;
  marksLive.seen = v;
  askMarks();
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
  // (a pin that appeared plays its placing, or its In alone as the game's Stamp Box's choice while that is up:
  // markers.js notePins; the app's own change carries no load time, and a reading taken while it is under way may
  // already hold its pin, which is the app's own too: marksLive.posting)
  notePins(r.pins, mine && pinsBefore ? pinsBefore.loaded : (r.loaded == null ? null : r.loaded), r.box == null ? null : r.box,
           mine || marksLive.posting > 0);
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

// The Stamp Box's buttons' pictures as the game's own Stamp Box draws them: its button part, PaAppMapStampListBtn_00
// (iconparts.py), at the frame of its TexPattern the game gives each button (0 to 9 the stamps in their symbols' order,
// 10 to 15 the pins red to light blue: each frame's own textures and material colours, the stamps' yellow, the pins'
// glow and shadow), and its Invalid at frame 0 (the usual look). Their colours were measured on the game's screen
// before (the player's list of 2026-11-30, 11: from the game's files). The page's button is their frame. Drawn once
// each; again when a picture arrives (images.js iconsArrived).
// A pin colour already on the map has the part's Invalid at frame 1, as the game's own box shows it (seen on the game,
// 2026-12-18: once a red pin was placed, the red button went to that look and the count to 5 / 6): its glyph alone, at
// 16/255 of the colour's own tint, fitted where the usual look sits. The game puts that over the button in linear
// light, where it shows as a dull glyph; a canvas is put over the page in sRGB, where 16/255 all but vanishes, so it
// is put over the button's own colour (bg: sRGB bytes) in linear light here (putOverLinear).
const STAMP_BOX_PART = 'PaAppMapStampListBtn_00', STAMP_BOX_PINS = 10;
const stampBoxIcons = new Map();
function stampBoxIcon(frame, placed = false, bg = null) {
  const key = placed ? `${frame}|placed|${bg}` : `${frame}`;
  let c = stampBoxIcons.get(key);
  if (!c) {
    c = document.createElement('canvas');
    c.width = c.height = 44;
    const g = c.getContext('2d', { willReadFrequently: true });
    const look = (invalid) => (x, y) => drawPart(STAMP_BOX_PART, x, y, 1, { frames: { TexPattern: frame, Invalid: invalid } });
    fitIcon(g, look(placed ? 1 : 0), placed ? look(0) : null);
    if (placed && bg) putOverLinear(g, bg);
    stampBoxIcons.set(key, c);
  }
  return c;
}

// The picture on g put over a colour (bg: sRGB bytes) in linear light, as the game's UI puts its pictures together,
// each pixel it covers made opaque: the page then shows those colours as they are.
function putOverLinear(g, bg) {
  const w = g.canvas.width, h = g.canvas.height;
  const im = g.getImageData(0, 0, w, h), d = im.data;
  const under = bg.map((v) => LINEAR[v]);
  for (let i = 0; i < d.length; i += 4) {
    const a = d[i + 3] / 255;
    if (!a) continue;
    for (let k = 0; k < 3; k++) d[i + k] = toSRGB(LINEAR[d[i + k]] * a + under[k] * (1 - a));
    d[i + 3] = 255;
  }
  g.putImageData(im, 0, 0);
}

// The colour a button shows behind its picture: its own background over the box's (both from the style sheet, as the
// page puts them together), sRGB bytes.
function stampBoxBehind(button, box) {
  const rgba = (el) => {
    const v = (getComputedStyle(el).backgroundColor.match(/[\d.]+/g) || ['0', '0', '0', '0']).map(Number);
    return v.length < 4 ? [...v, 1] : v;
  };
  const b = rgba(button), o = rgba(box);
  return [0, 1, 2].map((k) => Math.round(b[k] * b[3] + o[k] * (1 - b[3])));
}

// A change to the game's stamps or pins (POST /api/marks: place, move or remove), taken up at once when it is made.
// Returns '' or why it was not (the Stamp Box and an icon's card, card.js, say it).
async function postMarks(body) {
  marksLive.posting++;
  try {
    const r = await fetch('/api/marks', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                          body: JSON.stringify(body) }).then((x) => x.json());
    if (!r.ok) return r.error || (r.live === false ? 'The game is not running.' : 'Could not place it.');
    marksLive.sig = '';
    marksLive.epoch++;
    applyMarks(r, true);
    return '';
  } catch (e) { return 'Server not reachable.'; } finally { marksLive.posting--; }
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
    <div class="sbrow">${STAMP_NAMES.map((n, i) => `<button data-stamp="${i}" title="${escapeHtml(n)}"></button>`).join('')}
      <span class="sbcount">${300 - stamps} / 300</span></div>
    <div class="sbrow pins">${PIN_NAMES.map((n, i) =>
      `<button data-pin="${i}" title="${n}${placed.has(i) ? ' (moves it here)' : ''}"></button>`).join('')}
      <span class="sbcount">${6 - placed.size} / 6</span></div>
    ${mine ? `<button class="sbremove" data-remove="1">Remove ${escapeHtml(mine.name)}</button>` : ''}
    ${hit && typeof togglePin === 'function' ? `<button class="sbremove" data-pinicon="1">${focus.icons.has(markerKey(hit)) ? 'Unpin' : 'Pin'} ${escapeHtml(placeName(hit))}</button>` : ''}
    ${typeof noteAllowed === 'function' && noteAllowed(hit) ? `<button class="sbremove sbnotebtn" data-noteicon="1">${pinNote(hit) ? 'Edit the note' : 'Add a note'}</button>
      <div class="sbnoteedit" hidden><input type="text" maxlength="${PIN_NOTE_MAX}" placeholder="Your note (empty removes it)"
        value="${escapeHtml(pinNote(hit))}"><button class="sbremove" data-notesave="1">Save</button></div>` : ''}
    <div class="sbnote">${marksLive.on ? 'Placed in your game: its map shows it the next time you open it.'
                                      : 'Start the game to place stamps and pins in it.'}</div>`;
  for (const b of box.querySelectorAll('[data-stamp]')) b.append(stampBoxIcon(+b.dataset.stamp));
  for (const b of box.querySelectorAll('[data-pin]')) {
    b.append(stampBoxIcon(STAMP_BOX_PINS + +b.dataset.pin, placed.has(+b.dataset.pin), stampBoxBehind(b, box)));
  }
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
    // (the server puts it on the ground under the spot, or says why the game's map takes no pin there: mapmarks.pin_spot)
    b.onclick = () => send({ action: 'pin', pos: [wx, wz], layer, colour: +b.dataset.pin });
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
