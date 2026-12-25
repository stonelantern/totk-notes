// An icon's card: a left click on an icon on the map opens a small card beside it (the player's list of 2026-11-30,
// item 8: "a consistent system; not every icon needs one"). Every card has the same parts, in this order, each only
// where it has something to say:
//   1. the icon as the map draws it, its name, its kind and region;
//   2. its state from the game's own flags (completed, opened, visited, open), as a tag;
//   3. what the app knows of it: a chest's contents, a Korok's puzzle, a dispenser's devices, a detail line;
//   4. where it is from Link, and its coordinates as the game writes them;
//   5. your note on it;
//   6. what can be done with it: Pin or Unpin, Add or Edit the note, Route, and for your own stamps and pins, Remove.
// No card for the icons whose tooltip already says everything (CARD_NOT_KINDS: R.I.P., the last location, the horse)
// and the place names (not icons); a temple entrance's click opens its own map with its card over it (input.js). The
// right click keeps the Stamp Box (stamps.js). The card of an icon the game's map travels to can also travel there
// (canTravelTo below, app/fasttravel.py), a placed Travel Medallion's too (2026-12-07).
'use strict';

const CARD_NOT_KINDS = new Set(['rip', 'lastloc', 'horse']);
// A kind's name for one of it (the Legend's labels are plural); places by their Legend group.
const CARD_KIND = {
  shrine: 'Shrine', lightroot: 'Lightroot', tower: 'Skyview Tower', korok: 'Korok', korok_carry: 'Korok friends',
  bubbul: 'Bubbul gem', cave: 'Cave', well: 'Well', chasm: 'Chasm', addison: 'Addison sign', dispenser: 'Device Dispenser',
  oldmap: 'Old map spot', stamp: 'Your stamp', pin: 'Your pin', entrypin: 'Pinned Compendium place', quest: 'Tracked quest',
  questall: 'Quest under way', chest: 'Treasure chest', statue: 'Goddess Statue', cookpot: 'Cooking pot',
  cherry: 'Cherry-blossom tree', shops: 'Shop or inn', towns: 'Town or stable', bargainer: 'Bargainer statue',
  forge: 'Forge Construct', refinery: 'Crystal Refinery', fairy: 'Great Fairy Fountain', tears: "Dragon's Tear",
  relief: 'Zonai relief', minigame: 'Shield-surfing goal', misko: "Misko's Treasure", temples: 'Temple entrance',
  labs: 'Ancient tech lab', start: 'Travel point', voice: 'Voice memory',
};
const LAYER_WORDS = { surface: 'the Surface', sky: 'the Sky', depths: 'the Depths' };
// The words of a state, [done, not done], by what each kind's done flag is (importer.py: a shrine's DungeonState
// Clear, a lightroot's ArrivalPointState Open, a tower's IsActivateCannon, a cave entrance's IsVisitLocationArea, a
// chest's IsTreasureBoxOpen, an old map spot's chest, a fountain's Great Fairy appearing: markers.js PLACE_OPEN).
const CARD_STATE = {
  shrine: ['Completed', 'Not found yet'], lightroot: ['Lit', 'Not lit'], tower: ['Activated', 'Not activated'],
  korok: ['Found', 'Not found yet'], korok_carry: ['Done', 'Not done yet'], bubbul: ['Gem collected', 'Not collected'],
  cave: ['Visited', 'Not visited yet'], well: ['Visited', 'Not visited yet'], chasm: ['Visited', 'Not visited yet'],
  addison: ['Done', 'Not done yet'], chest: ['Opened', 'Not opened'], oldmap: ['Treasure found', 'Not found yet'],
  fairy: ['Open', 'Closed'], minigame: ['Done', 'Not done yet'], misko: ['Treasure found', 'Not found yet'],
  voice: ['Found', 'Not found yet'],
};
// (m: its marker; key: its noteKey, by which it is found again when the markers are made again: pinning, a save
// loaded, a live reading of the stamps)
// (html: what it was last filled with; icon: its picture and the state it shows; down: the mouse held on it; busy: a
// removal on its way to the game; timer: its update once a second)
const card = { m: null, key: '', el: null, html: '', icon: null, down: false, busy: false, timer: 0, wait: null };

// [words, 'ok' | 'todo'] or null: the marker's state as the card's tag.
function cardState(m, done, st, i) {
  const kind = kindOf(m);
  if (m.type === 'location') {
    const w = CARD_STATE[kind];
    if (w) return done ? [w[0], 'ok'] : [w[1], 'todo'];
    return placeFound(m, i) ? ['Visited', 'ok'] : ['Not visited yet', 'todo'];
  }
  // (a shrine or tower the game's map shows, by its own state or Link having been near: markers.js discovered)
  if (m.type === 'shrine' && !done && discovered(m, done, st, i)) return ['Found, not completed', 'todo'];
  if (m.type === 'tower' && !done && discovered(m, done, st, i)) return ['Found, not activated', 'todo'];
  if (m.type === 'dispenser') return discovered(m, done, st, i) ? ['Found', 'ok'] : ['Not found yet', 'todo'];
  const w = CARD_STATE[m.type];
  return w ? (done ? [w[0], 'ok'] : [w[1], 'todo']) : null;
}

// The icon as the map draws it now (its state, its check mark, faint while not found), fitted as the Legend's are.
function cardIcon(m, done, st) {
  const c = document.createElement('canvas');
  c.width = c.height = 44;
  const t = TYPES[m.type];
  const k = 90 / ((m.type === 'location' ? TYPES.location.size : t.size) * (t.scale || 1));
  // (a lower alpha counts as the picture: an icon not found yet is drawn at 0.42)
  fitIcon(c.getContext('2d'), (x, y) => drawMarker(m, done, st, x, y, k, 0), null, 40);
  return c;
}

function cardRows(m, done, st, i) {
  const kind = kindOf(m), region = typeof regionOf === 'function' ? regionOf(m) : '';
  const name = placeName(m), what = CARD_KIND[kind] || (TYPES[kind] && TYPES[kind].label) || '';
  const sub = [what !== name ? what : '', region].filter(Boolean).join(' · ');
  const tag = cardState(m, done, st, i);
  const facts = [];
  if (m.type === 'voice') facts.push(voiceCardHtml(m));             // (who tells it, and its player: voiceplay.js)
  else if (m.detail) facts.push(`<div class="cfact">${escapeHtml(m.detail)}</div>`);
  if (m.contents) facts.push(`<div class="cfact devs">${dispenserHtml(m, i)}</div>`);
  if (lootShown(m, done, i)) facts.push(lootHtml(m, i));
  if (m.type === 'korok' || m.type === 'korok_carry') {
    facts.push(korokPicture(m));
    // (where it is from Link is the card's own line below)
    for (const r of korokTipRows(m)) if (!r.startsWith('From Link')) facts.push(`<div class="cfact">${escapeHtml(r)}</div>`);
  }
  const note = noteAllowed(m) ? pinNote(m) : '';
  return `<div class="chead"><span class="cicon"></span><div><div class="cname">${escapeHtml(name)}</div>
      <div class="csub">${escapeHtml(sub)}</div></div><button class="cclose" title="Close (Esc)">×</button></div>
    ${tag ? `<div class="ctag ${tag[1]}">${escapeHtml(tag[0])}</div>` : ''}
    ${facts.join('')}
    <div class="cwhere"></div>
    <div class="ccoord">${gameCoords(m.pos)}</div>
    ${note ? `<div class="cnote">✎ ${escapeHtml(note)}</div>` : ''}
    <div class="cnoteedit" hidden><input type="text" maxlength="${PIN_NOTE_MAX}" placeholder="Your note (empty removes it)"
      value="${escapeHtml(note)}"><button data-act="notesave">Save</button></div>
    <div class="cacts">${cardActions(m, done, i).map(([act, words, title]) =>
      `<button data-act="${act}" title="${escapeHtml(title)}">${escapeHtml(words)}</button>`).join('')}</div>
    <div class="cmsg" hidden></div>`;
}

// Where it is from Link ('' without the game): the one line that changes as he moves, set apart from the rest.
function cardWhere(m) {
  if (!state.live) return '';
  const at = layerOf(state.live);
  return at === m.layer ? `From Link: ${wayTo(state.live, m.pos)}.` : `In ${LAYER_WORDS[m.layer] || m.layer}; Link is in ${LAYER_WORDS[at] || at}.`;
}

// [action, words, tooltip] for each button that applies to it.
function cardActions(m, done, i) {
  const out = [], t = TYPES[m.type];
  const pinnable = !t.live && !t.path && m.type !== 'entrypin';
  const pinned = pinnable && focus.icons.has(markerKey(m));
  if (pinnable) out.push(['pin', pinned ? 'Unpin' : 'Pin', pinned ? 'Take it off your pinned icons' : 'Pin it: rings it and keeps it on the map']);
  if (noteAllowed(m)) out.push(['note', pinNote(m) ? 'Edit note' : 'Add note', 'A note of your own, shown in its tooltip (it does not pin it)']);
  if (pinnable && !(pinned && focus.route)) {
    out.push(['route', 'Route', 'Pin it and draw the route through your pinned icons on this layer, from Link']);
  }
  if ((m.type === 'stamp' || m.type === 'pin') && m.slot != null) {
    out.push(['remove', 'Remove', "Take it off the game's map"]);
  }
  if (canTravelTo(m, i) || (card.wait && card.wait.key === m.key)) {
    out.push(card.wait && card.wait.key === m.key
      ? ['travelcancel', 'Cancel', 'Stop waiting for the game: Link stays where he is']
      : ['travel', 'Travel', 'Fast travel there in the game, as its own map does']);
  }
  return out;
}

// Whether the app can make the game fast travel to this icon (i, its index): one the game's map travels to, whose
// travel test holds for the save as the game has it now (state.travelOpen, from importer.add_travel, the game's map's
// own rule: a shrine opened, a lightroot lit, a tower activated, a temple's warp point open), with the game running and
// the app able to drive it (state.canTravel, the status row). The server checks it all again (livedata.travel_to).
// A placed Travel Medallion: the game's map offers Travel on every one once the Purah Pad has its travel
// (state.travelOpen.medallion, importer.add_travel); it is on the map only while placed (mapmarks.medallion_spots).
function canTravelTo(m, i) {
  if (m.type === 'medallion') return !!(state.canTravel && m.key && state.travelOpen && state.travelOpen.medallion === '1');
  return !!(state.canTravel && m.key && state.travelOpen && state.travelOpen[i] === '1');
}

// The card's marker as visibleMarkers has it now ([m, done, st, i]) or null once it is gone from the map.
function cardEntry() {
  if (!card.m) return null;
  let i = state.markers.indexOf(card.m);
  if (i < 0) i = state.markers.findIndex((x) => x.type === card.m.type && noteKey(x) === card.key);
  if (i < 0) return null;
  card.m = state.markers[i];
  // (a temple entrance's card stays while its own map is up, whichever floor is on view: the entrance is drawn on
  // its floor alone, and Link inside opens the map on his; review, 2026-12-07)
  if (card.m.type === 'location' && state.dungeon && state.dungeon.key === card.m.key) {
    return placeShown(i) || [card.m, state.done[i] === '1', 0, i];
  }
  return card.m.type === 'location' ? placeShown(i) : markerShown(i);
}

// Whether filling the card again now would get in the player's way: the mouse held on it (a click half made), a note
// being written, a removal on its way.
function cardBusy() {
  const el = card.el, a = document.activeElement, edit = el && el.querySelector('.cnoteedit');
  return card.down || card.busy || !!(edit && !edit.hidden) || !!(el && a && el.contains(a) && a.tagName === 'INPUT');
}

// The card filled from its marker. force: at once (after the player's own action); else (the update once a second, a
// picture come in) only when nothing is in the way (cardBusy), and only when its text changed. Where it is from Link and
// its picture are set on their own, the rest left as it is, so a button keeps the mouse and its tooltip.
function renderCard(force = false) {
  const e = cardEntry();
  if (!e) { closeCard(); return; }
  const [m, done, st, i] = e, el = card.el;
  const html = cardRows(m, done, st, i);
  if (html !== card.html && (force || !cardBusy())) {
    card.html = html;
    el.innerHTML = html;
    wireCard(m);
    // What the last Travel answered stays on the card until it shows another icon: rewriting the card's rows
    // dropped it, sometimes before it could be read.
    const msg = el.querySelector('.cmsg');
    if (msg && card.said && card.said.key === card.key) { msg.textContent = card.said.text; msg.hidden = false; }
  }
  const where = el.querySelector('.cwhere'), w = cardWhere(m);
  if (where && where.textContent !== w) where.textContent = w;
  // (the picture drawn again only when its state changes)
  const sig = `${card.key}|${done ? 1 : 0}|${st}|${otherLayer(m) ? 1 : 0}`;
  if (!card.icon || card.icon.sig !== sig) card.icon = { sig, c: cardIcon(m, done, st) };
  const slot = el.querySelector('.cicon');
  if (slot && slot.firstChild !== card.icon.c) slot.replaceChildren(card.icon.c);
  placeCard();
}

function wireCard(m) {
  const el = card.el;
  if (m.type === 'voice') voiceShow();
  el.querySelector('.cclose').onclick = closeCard;
  const edit = el.querySelector('.cnoteedit'), input = edit.querySelector('input'), msg = el.querySelector('.cmsg');
  const saveNote = () => { setPinNote(m, input.value); renderCard(true); };
  input.onkeydown = (ev) => {
    if (ev.key === 'Enter') { ev.preventDefault(); saveNote(); }
    // (Esc leaves the note as it was and keeps the card)
    if (ev.key === 'Escape') { ev.stopPropagation(); card.html = ''; renderCard(true); }
  };
  for (const b of el.querySelectorAll('[data-act]')) {
    b.onclick = async () => {
      const act = b.dataset.act;
      if (act === 'pin') { togglePin(m); renderCard(true); } else if (act === 'route') {
        if (!focus.icons.has(markerKey(m))) togglePin(m);
        focus.route = true;
        saveFocus();
        renderFocusChip();
        draw();
        renderCard(true);
      } else if (act === 'note') {
        edit.hidden = false;
        b.hidden = true;
        placeCard();
        input.focus();
        input.select();
      } else if (act === 'notesave') saveNote();
      else if (act === 'travel') {
        b.disabled = true;
        card.busy = true;
        msg.textContent = 'Travelling...';
        msg.hidden = false;
        let r;
        try {
          r = await fetch('/api/travel', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                           body: JSON.stringify({ key: m.key }) }).then((x) => x.json());
        } catch (e) { r = { ok: false, why: 'the app could not reach the server' }; }
        card.busy = false;
        if (r && r.ok) closeCard();
        else if (r && r.waiting) waitForGame(m.key, r.n, r.why);
        else {
          // (the server's words are whole sentences already; kept on the card so that a re-render does not wipe them)
          card.said = { key: card.key, text: (r && r.why) || 'It did not go through. Link has not moved.' };
          msg.textContent = card.said.text;
          b.disabled = false;
        }
      } else if (act === 'travelcancel') {
        b.disabled = true;
        await fetch('/api/travel', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                     body: JSON.stringify({ cancel: true }) }).catch(() => null);
      }
      else if (act === 'remove') {
        b.disabled = true;
        card.busy = true;
        const err = await removeMark(m);
        card.busy = false;
        if (err) { msg.textContent = err; msg.hidden = false; b.disabled = false; } else closeCard();
      }
    };
  }
}

// The game was paused behind the app (its assume_focus = 0), so the server waits for the player to click it and then
// travels (livedata._wait_for_game). The card says so, its Travel button becomes Cancel, and it asks the server twice a
// second how the wait stands, until the answer numbered n is in: the card closes if Link went, else it says why not.
// The wait goes on with the card closed; only the card's own words follow it.
function waitForGame(key, n, words) {
  card.wait = { key, n };
  const say = (text) => {
    card.said = { key: card.key, text };
    card.html = '';
    renderCard(true);
  };
  say(words);
  let lost = 0;
  const poll = async () => {
    if (!card.wait || card.wait.n !== n) return;
    let st = null;
    try { st = await fetch('/api/travel').then((x) => x.json()); } catch (e) { st = null; }
    if (st && st.waiting && st.n === n) {
      if (cardShowsKey(key)) {
        // (only the message line: a whole re-render twice a second would wipe a note being typed)
        card.said = { key: card.key, text: st.going ? 'Travelling...' : `${words} (${Math.ceil(st.left)} s)` };
        const msg = card.el.querySelector('.cmsg');
        if (msg) { msg.textContent = card.said.text; msg.hidden = false; }
      }
      setTimeout(poll, 500);
      return;
    }
    // (the server not answering: asked again for as long as the wait could last, then given up)
    if (st === null && ++lost < 90) { setTimeout(poll, 1000); return; }
    card.wait = null;
    if (st === null) { if (cardShowsKey(key)) say('The app lost touch with its server; look at the game.'); return; }
    const last = st.last && st.last.n === n ? st.last : null;
    if (!cardShowsKey(key)) return;
    if (last && last.ok) closeCard();
    else say((last && last.why) || 'It did not go through. Link has not moved.');
  };
  setTimeout(poll, 500);
}

// Whether the open card is the one of the place with this game key.
function cardShowsKey(key) {
  return !!card.m && !card.el.hidden && card.m.key === key;
}

// Beside its icon, on the side with room, inside the window; it follows the icon as the map moves. A memory's player or Hero's
// Path's bar at the window's foot is left clear where the card has room above it.
function placeCard() {
  const el = card.el, m = card.m;
  if (!el || !m) return;
  const [x, y] = toScreen(m.pos[0], m.pos[2]), r = canvas.getBoundingClientRect();
  const sx = r.left + x, sy = r.top + y, gap = iconSize(m.type === 'location' ? 'location' : m.type) * 0.5 + 10;
  const w = el.offsetWidth, h = el.offsetHeight;
  let left = sx + gap, top = sy - 24;
  if (left + w > innerWidth - 8) left = sx - gap - w;
  if (left < 8) {
    // (no room on either side, as in the Compact window: under the icon, or over it, so as not to cover it)
    left = sx - w / 2;
    top = sy + gap + h <= innerHeight - 8 || sy - gap - h < 8 ? sy + gap : sy - gap - h;
  } else {
    for (const id of FLOATING) {
      const o = $(id), b = o && o !== el && !o.hidden && o.getBoundingClientRect();
      if (b && left < b.right + 8 && left + w > b.left - 8 && b.top - 16 >= h) top = Math.min(top, b.top - 8 - h);
    }
  }
  el.style.left = `${Math.max(8, Math.min(left, innerWidth - w - 8))}px`;
  el.style.top = `${Math.max(8, Math.min(top, innerHeight - h - 8))}px`;
}

// A left click on the map (input.js): the card of the icon under the mouse (state.selected), or none.
function openCard() {
  const m = state.selected >= 0 ? state.markers[state.selected] : null;
  if (!m || CARD_NOT_KINDS.has(m.type) || (m.type === 'location' && !placeIcon(m))) { closeCard(); return; }
  if (!card.el) {
    card.el = document.createElement('div');
    card.el.id = 'card';
    document.body.appendChild(card.el);
    card.el.addEventListener('mousedown', () => { card.down = true; });
    addEventListener('mouseup', () => { card.down = false; });
    addEventListener('keydown', cardKey);
  }
  card.m = m;
  if (card.key !== noteKey(m)) card.said = null;
  card.key = noteKey(m);
  card.html = '';
  card.el.hidden = false;
  toFront(card.el);
  $('tip').hidden = true;
  renderCard(true);
  // (its state and where it is from Link once a second; where it stands follows the map's frames: markers.js render)
  clearInterval(card.timer);
  if (card.m) card.timer = setInterval(() => renderCard(), 1000);
}

// The windows that can lie over each other on the map: an icon's card, wherever its icon is, a memory's player and Hero's Path's
// bar at the map's foot. The one pressed or opened last is in front (style.css .front), so that its × can be reached.
const FLOATING = ['card', 'voicebar', 'heropathbar'];
function toFront(el) {
  for (const id of FLOATING) { const o = $(id); if (o) o.classList.toggle('front', o === el); }
}
addEventListener('pointerdown', (e) => {
  const el = e.target.closest && e.target.closest(FLOATING.map((id) => `#${id}`).join());
  if (el) toFront(el);
}, true);

// Esc closes the card, not when it was meant for a field elsewhere (the search box) or a menu open over the map.
function cardKey(e) {
  if (e.key !== 'Escape' || !card.m) return;
  const t = e.target;
  if (t && /^(INPUT|TEXTAREA|SELECT)$/.test(t.tagName) && !card.el.contains(t)) return;
  for (const id of ['stampbox', 'popmenu']) { const o = $(id); if (o && !o.hidden) return; }
  closeCard();
}

function closeCard() {
  card.m = null;
  card.html = '';
  clearInterval(card.timer);
  if (card.el) card.el.hidden = true;
  if (typeof voiceBar === 'function') voiceBar();       // (a memory's player goes on in the bar over the map)
}

// Whether the card shows this marker (its tooltip is not shown over it: input.js hoverAt).
function cardShows(m) {
  return !!m && !!card.m && (card.m === m || (m.type === card.m.type && noteKey(m) === card.key));
}

// Filled again when something it shows arrives later (a Korok's picture: korok.js).
function refreshCard() {
  if (card.m) renderCard();
}
