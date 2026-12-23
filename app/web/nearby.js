// The Find tab's "nearest to find" list: what is worth going to next, its tiers and the player's order.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// What the map page has besides the map (nearby.js): the nearest things still to find, the compact window, and the
// notes over the map (the Compendium, the album, achievements). Uses core.js's state and drawing helpers.

// ---- nearest to find

// The markers on Link's layer of the kinds shown on the map (legend, "Show undiscovered" and "Hide done" as there),
// what matters most first (the tiers below, agreed with the player 2026-11-04): name, distance in metres (a world unit
// is a metre), height difference, and an arrow that points where it is from where the camera looks (straight up:
// ahead), or from north when the camera is not known.
const NEAREST = 6, COMPACT_NEAREST = 4;
// The main window shows at most this many pins, so that a whole pinned kind (all the Koroks, say) leaves rows for the
// rest; the compact window gives its rows to the pins, keeping one for the tracked quest.
const NEAREST_PINS = 3;

// The tiers, in order (the short name is Priority order's), with the small tag shown on the first row of each run (the rows below it share it; a run is a
// tier in reach or beyond it). Pins (the app's, focus.js, and the game's Stamp Box pins)
// and the tracked quest count at any distance; the others only within their kind's reach (NEAR_REACH): beyond it an
// item drops below everything in reach, so a Korok 20 m away is not hidden behind a dispenser 4 km away. Already done
// ones only fill the list when nothing else is left.
// `why` is the reason a row of the tier is in the list, as its tooltip says it ("Listed because ...").
const TIERS = [
  { id: 'pin', tag: 'Pin', short: 'Pins', label: 'Pinned', why: 'you pinned it' },
  { id: 'quest', tag: 'Track', short: 'Tracked quest', label: 'The tracked quest', why: 'it is where the quest you track points' },
  { id: 'tower', tag: 'Tower', short: 'Towers to activate', label: 'Skyview Towers not yet activated', why: 'this Skyview Tower is not activated yet' },
  { id: 'find', tag: 'New', short: 'Shrines, Lightroots to find', label: 'Shrines and Lightroots not yet found', why: 'you have not found it yet' },
  { id: 'clear', tag: 'Clear', short: 'Shrines to clear', label: 'Shrines found but not cleared', why: 'you found this shrine but have not cleared it' },
  { id: 'dispenser', tag: 'Device', short: 'Dispensers to activate', label: 'Device Dispensers not yet activated',
    why: 'this Device Dispenser is not activated yet (the game still shows its devices as ?)' },
  { id: 'quests', tag: 'Quest', short: 'Other quests', label: 'Other quests under way', why: 'it is where another quest under way points' },
  { id: 'bubbul', tag: 'Gem', short: 'Bubbul gems', label: 'Bubbul gems not collected', why: 'its Bubbul gem is not collected yet' },
  { id: 'collect', tag: 'Find', short: 'Koroks, caves, chests...', label: 'Koroks, caves, wells, chasms, Old map spots, Addison signs, voice memories and chests not done', why: 'it is not done yet' },
  { id: 'visit', tag: 'Visit', short: 'Places to visit', label: 'Places not yet visited', why: 'you have not been there yet' },
  { id: 'done', tag: 'Done', short: 'Done', label: 'Already done', why: 'nothing else is left nearby (this one is already done)' },
];
const TIER = Object.fromEntries(TIERS.map((t, k) => [t.id, k]));

// The player's order of the tiers (Priority order, under the list), kept in the browser and shared with the other
// window as the other settings are; "Already done" always stays last. NEAR_RANK[tier] is a tier's place in it.
const NEAR_ORDER_KEY = 'totknotes.neartiers';
let nearOrder = loadNearOrder(), NEAR_RANK = nearRanks();
function loadNearOrder() {
  const ids = loadDefaultOrder();
  let saved = [];
  try { saved = JSON.parse(localStorage.getItem(NEAR_ORDER_KEY) || '[]'); } catch (e) { /* the default order */ }
  if (!Array.isArray(saved)) saved = [];
  // Unknown ids dropped, tiers added since kept in their default place at the end.
  const order = [...new Set(saved.filter((id) => ids.includes(id)))];
  for (const id of ids) if (!order.includes(id)) order.push(id);
  return order;
}
function nearRanks() {
  const rank = TIERS.map(() => TIERS.length);
  nearOrder.forEach((id, k) => { rank[TIER[id]] = k; });
  return rank;
}
function setNearOrder(order) {
  nearOrder = order;
  NEAR_RANK = nearRanks();
  try {
    if (order.join() === loadDefaultOrder().join()) localStorage.removeItem(NEAR_ORDER_KEY);
    else localStorage.setItem(NEAR_ORDER_KEY, JSON.stringify(order));
  } catch (e) { /* not kept */ }
  nearbyAt = 0;
  onLive();
}
function loadDefaultOrder() {
  return TIERS.map((t) => t.id).filter((id) => id !== 'done');
}

// How far each kind counts in its tier, in metres. Towers, shrines, dispensers, Bubbul gems, caves and Koroks as
// agreed with the player; the rest chosen to match (a Korok friends' walk is longer than a Korok's puzzle).
const NEAR_REACH = {
  tower: 1500, shrine: 1000, lightroot: 1000, dispenser: 600, questall: 1500, bubbul: 400, cave: 400, well: 400, chasm: 400,
  oldmap: 400, korok: 150, korok_carry: 300, addison: 300, chest: 150, voice: 300, place: 500,
};

// The player's own marks that are not things to find: not listed.
const NEAR_SKIP_TYPES = new Set(['horse', 'medallion', 'rip', 'lastloc', 'stamp']);

// A marker's tier, from its kind, the save's state digit (st) and whether it is done.
function tierOf(m, kind, st, done, i) {
  // (what is pinned, unless the Legend's None hides the pins: focus.js focusActive; the game's own pins always)
  const pins = state.enabled.pinned !== false;
  if (m.type === 'pin' || pins && (m.type === 'entrypin' || (focus.icons.size && focus.icons.has(keyOf(m))))) return TIER.pin;
  if (pins && !done && focus.kinds[kind]) return TIER.pin;
  if (done) return TIER.done;
  switch (m.type) {
    case 'quest': return TIER.quest;
    case 'tower': return TIER.tower;
    case 'shrine': return st < SHRINE_FOUND ? TIER.find : TIER.clear;
    case 'lightroot': return TIER.find;
    // Not yet seen: some item the game's map still shows as a ?; all known, nothing left to find out there.
    case 'dispenser': return state.seen && state.seen[i] && !state.seen[i].includes('0') ? TIER.done : TIER.dispenser;
    case 'questall': return TIER.quests;
    case 'bubbul': return TIER.bubbul;
    case 'location': return TIER.visit;
    default: return TIER.collect;
  }
}

// Each marker's key (focus.js markerKey), made once: building it for every marker four times a second took the list
// from 0.4 ms to 1.3 ms while anything was pinned or skipped. By the marker object, as the quest, pin and other
// markers the app adds are made anew when they change.
const markerKeys = new WeakMap();
function keyOf(m) {
  let k = markerKeys.get(m);
  if (k === undefined) markerKeys.set(m, k = markerKey(m));
  return k;
}

// Sorted by group (0 in reach, 1 out of reach, 2 done), then tier (in the player's order), then score: the distance
// weighed as in NEAR_WEIGHT (pins and the tracked quest by distance alone).
function nearBefore(a, b) {
  return a.group - b.group || NEAR_RANK[a.tier] - NEAR_RANK[b.tier] || a.score - b.score;
}

// How the list weighs what is in the same tier (agreed with the player 2026-11-06), chosen to be mild: only the order
// changes, the distance shown stays the straight one. A climb or drop of `climb` metres or more (the ▲ the rows show)
// counts as extra distance, a climb `up` times its height, a drop (glided) `down` times, and this also decides whether
// a thing is within its kind's reach. Then the direction: straight behind where the camera looks (Link's facing when
// the camera is not known) counts `facing` more (1.3 times as far), straight ahead as is. And things within `wayWidth`
// metres of the straight way to the nearest pin (else the tracked quest; nearer Link, within a third of how far along
// it they are), and before it, count `way` times as far.
// `clusterMin` or more of a kind within `clusterRadius` metres of a row's one make one row that pins them all.
const NEAR_WEIGHT = { climb: 15, up: 2, down: 0.25, facing: 0.3, wayWidth: 120, way: 0.75, clusterRadius: 100, clusterMin: 3 };
// The kinds collected in numbers, which make clusters.
const CLUSTER_KINDS = new Set(['korok', 'korok_carry', 'cave', 'well', 'chasm', 'oldmap', 'addison', 'chest', 'bubbul']);
// The way's end: the nearest pin found by the window's last list (250 ms old at most), else the tracked quest.
const nearWayPin = new Map();     // compact or not -> marker

// Keeps the n first of `list` by `before`, adding e (one insertion, no sort of the whole list).
function keepFirst(list, e, n, before) {
  if (list.length >= n && before(list[list.length - 1], e) <= 0) return;
  let k = list.length;
  while (k > 0 && before(list[k - 1], e) > 0) k--;
  list.splice(k, 0, e);
  if (list.length > n) list.pop();
}

// Rows the player skipped (a right click on one), by marker key (focus.js), until "Show again": kept in the browser
// and shared with the other window, as the other settings are.
const NEAR_SKIP_KEY = 'totknotes.nearskip';
let nearSkipped = loadNearSkipped(), nearSkipHits = 0;   // hits: the skipped ones that still exist
function loadNearSkipped() {
  try { return new Set(JSON.parse(localStorage.getItem(NEAR_SKIP_KEY) || '[]')); } catch (e) { return new Set(); }
}
function saveNearSkipped() {
  try { localStorage.setItem(NEAR_SKIP_KEY, JSON.stringify([...nearSkipped])); } catch (e) { /* not kept */ }
  nearbyAt = 0;
  onLive();
}
addEventListener('storage', (e) => {
  if (e.key === NEAR_SKIP_KEY) { nearSkipped = loadNearSkipped(); nearbyAt = 0; onLive(); }
  if (e.key === NEAR_ORDER_KEY) { nearOrder = loadNearOrder(); NEAR_RANK = nearRanks(); renderNearOrder(); nearbyAt = 0; onLive(); }
});

// The chips under the list pick the kinds it lists (All: every kind shown on the map, as before); kept in the browser.
const NEAR_CHIPS = [['all', 'All', null], ['shrines', 'Shrines', ['shrine', 'lightroot', 'tower']], ['koroks', 'Koroks', ['korok', 'korok_carry']],
  ['chests', 'Chests', ['chest']], ['caves', 'Caves', ['cave', 'well', 'chasm']], ['gems', 'Gems', ['bubbul']], ['quests', 'Quests', ['quest', 'questall']],
  ['voices', 'Voices', ['voice']]];
const NEAR_CHIP_KEY = 'totknotes.nearchip';
let nearChip = (() => {
  try { const k = localStorage.getItem(NEAR_CHIP_KEY); return NEAR_CHIPS.some((c) => c[0] === k) ? k : 'all'; } catch (e) { return 'all'; }
})();
function nearKinds() {
  const c = NEAR_CHIPS.find((x) => x[0] === nearChip);
  return c && c[2] ? new Set(c[2]) : null;
}
function renderChips() {
  const box = $('nchips');
  box.innerHTML = NEAR_CHIPS.map(([id, label]) => `<span data-id="${id}" class="${id === nearChip ? 'on' : ''}">${label}</span>`).join('');
  for (const b of box.querySelectorAll('span')) {
    b.onclick = () => {
      nearChip = b.dataset.id;
      try { localStorage.setItem(NEAR_CHIP_KEY, nearChip); } catch (e) { /* not kept */ }
      renderChips();
      nearbyAt = 0;
      onLive();
    };
  }
}
renderChips();

// The place Link is in, for the panel's Link card (main.js applyLive): a shrine's name while he is inside one, else the
// place the game's own list says he is inside (res.place, read from its location manager: a town, a cave, a shrine's
// door, a tower; server.py, places.py), else the map area he stands in (res.area: the game's own area grid at his
// position, exact with no delay: server.py, areagrid.py; on the sky and the Depths layers with the game's own names,
// 'Hyrule Ridge Sky', 'West Necluda Depths'), else, where that grid is not read, the region he stands in: the nearest
// of the game's region labels on his layer (regionOf), an estimate near the borders between regions. (The game also
// keeps a base location that follows him, but it changes 500 to 900 units after the grid's borders and is shown
// nowhere: docs/RESEARCH.md 'The current place'.) placeSource says which it was, for the card's tooltip.
let placeCache = { x: 0, z: 0, layer: '', text: '' };
let placeSource = '';
const PLACE_TITLES = {
  game: "Where Link is: the place the game's own list says he is inside (read from the running game)",
  shrine: 'Where Link is: the shrine he is inside',
  area: "Where Link is: the game's map area at his position (from the game's own area grid)",
  estimate: "Where Link is: the nearest of the game's region names (an estimate near the borders between regions)",
};
function placeLine(res) {
  placeSource = '';
  if (res.shrine) { placeSource = 'shrine'; return res.shrine; }
  if (res.place && res.place.name) { placeSource = 'game'; return res.place.name; }
  if (res.area) { placeSource = 'area'; return res.area; }
  if (!state.markers.length) return '';
  placeSource = 'estimate';
  const layer = layerOf(res.pos), x = res.pos[0], z = res.pos[2];
  // (the region labels are the surface's and the sky's: below the ground the region above would be named as his place)
  if (layer === 'depths') return 'The Depths';
  if (placeCache.layer === layer && Math.hypot(x - placeCache.x, z - placeCache.z) < 25) return placeCache.text;
  placeCache = { x, z, layer, text: regionOf({ layer, pos: res.pos }) };
  return placeCache.text;
}

function nearest(n, compact) {
  if (!state.live || !state.markers.length) return [];
  const [lx, ly, lz] = state.live, layer = layerOf(state.live), W = NEAR_WEIGHT;
  // Where the camera looks (frames.js addReading: its angle from north, clockwise), else where Link faces.
  const cam = state.shown && state.shown.cam;
  const dir = cam != null ? [Math.sin(cam), -Math.cos(cam)] : state.facing ? state.facing : null;
  const dirLen = dir ? Math.hypot(dir[0], dir[1]) || 1 : 1;
  let way = nearWayPin.get(!!compact);
  if (!way || way.layer !== layer) {
    way = null;
    for (let k = state.markers.length - 1; k >= 0; k--) {
      const m = state.markers[k];
      if (m.type !== 'quest' || m.layer !== layer) continue;
      if (!way || Math.hypot(m.pos[0] - lx, m.pos[2] - lz) < Math.hypot(way.pos[0] - lx, way.pos[2] - lz)) way = m;
    }
  }
  const wx = way ? way.pos[0] - lx : 0, wz = way ? way.pos[2] - lz : 0, wl2 = wx * wx + wz * wz;
  const pins = [], rest = [], byKind = new Map(), nk = compact ? null : nearKinds();
  let quest = null;
  nearSkipHits = 0;
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i];
    if (nearSkipped.size && nearSkipped.has(keyOf(m))) { nearSkipHits++; continue; }
    if (m.layer !== layer || NEAR_SKIP_TYPES.has(m.type)) continue;
    let kind = m.type;
    if (m.type === 'location') {
      const pi = PARTS && placeIcon(m);
      if (!pi) continue;
      kind = pi.group;
    }
    if (TYPES[kind].text) continue;
    const done = state.done[i] === '1', st = +(state.states[i] || 0);
    // A kind off in the Legend (or one found only through search, core.js findOnly) still lists what is pinned of it,
    // as the map shows it (markers.js markerShown, focus.js isFocused: a kind pinned "all" keeps its done ones too; by
    // the cached key here, as isFocused's markerKey for every chest four times a second is what keyOf saves).
    // (pinsOn: not `pins`, the list of pinned rows above, which a flag of that name hid: every reading threw, 2026-11-30)
    const pinsOn = state.enabled.pinned !== false, km = pinsOn && focus.kinds[kind];
    if (m.type === 'entrypin' && !pinsOn) continue;          // (the Legend's None hides the pinned Compendium places)
    if (!state.enabled[kind] && !(pinsOn && focus.icons.size && focus.icons.has(keyOf(m))) && !(km === 'all' || (km === 'todo' && !done))) continue;
    if (done && state.hideDone && HIDE_DONE_KINDS.has(kind)) continue;
    if (!state.showUndiscovered && m.type !== 'location' && !discovered(m, done, st, i)) continue;
    const ex = m.pos[0] - lx, ez = m.pos[2] - lz, d = Math.hypot(ex, ez), dy = m.pos[1] - ly;
    const tier = tierOf(m, kind, st, done, i);
    // (the chip's kinds: a pin is listed whatever the chip)
    if (nk && tier !== TIER.pin && !nk.has(kind)) continue;
    const e = { i, m, kind, d, dy, tier, group: 0, score: d };
    if (tier === TIER.pin) { keepFirst(pins, e, n, nearBefore); continue; }
    // The tracked quest can point to several places at once (questStep): the nearest one takes its row.
    if (tier === TIER.quest) { if (!quest || e.d < quest.d) quest = e; continue; }
    const cost = d + (dy >= W.climb ? dy * W.up : dy <= -W.climb ? -dy * W.down : 0);
    const reach = NEAR_REACH[m.type === 'location' ? 'place' : m.type];
    e.group = tier === TIER.done ? 2 : cost <= reach ? 0 : 1;
    let f = 1;
    if (dir && d > 1) {
      const cos = (ex * dir[0] + ez * dir[1]) / (d * dirLen);
      f += W.facing * (1 - cos) / 2;
      e.ahead = cos > 0.8;
    }
    if (wl2 > 1 && m !== way) {
      const t = (ex * wx + ez * wz) / wl2;
      // Within a band that widens from Link (a third of the way along, so that near him not everything is on it).
      const wl = Math.sqrt(wl2);
      if (t > 0 && t < 1 && Math.abs(ex * wz - ez * wx) / wl <= Math.min(W.wayWidth, t * wl / 3)) {
        f *= W.way;
        e.onWay = way;
      }
    }
    e.score = cost * f;
    keepFirst(rest, e, 3 * n, nearBefore);
    if (!done && CLUSTER_KINDS.has(kind)) {
      let list = byKind.get(kind);
      if (!list) byKind.set(kind, list = []);
      list.push(e);
    }
  }
  nearWayPin.set(!!compact, pins.length ? pins[0].m : null);
  // Clusters: a row of a kind collected in numbers takes in the others of its kind close to it (rows further down
  // that are among them go).
  const used = new Set(), merged = [];
  for (const e of rest) {
    if (used.has(e.i)) continue;
    const near = e.group < 2 && byKind.get(e.kind);
    if (near) {
      const x = e.m.pos[0], z = e.m.pos[2], R = W.clusterRadius;
      const members = near.filter((o) => !used.has(o.i) && Math.abs(o.m.pos[0] - x) <= R && Math.abs(o.m.pos[2] - z) <= R &&
        Math.hypot(o.m.pos[0] - x, o.m.pos[2] - z) <= R);
      if (members.length >= W.clusterMin) {
        for (const o of members) used.add(o.i);
        merged.push({ ...e, cluster: members.map((o) => o.m) });
        continue;
      }
    }
    used.add(e.i);
    merged.push(e);
  }
  // The pins (capped as above) and the rest in the player's order; the tracked quest always keeps a row.
  const cap = Math.min(compact ? n : NEAREST_PINS, n - (quest ? 1 : 0));
  const list = pins.slice(0, cap).concat(merged).sort(nearBefore);
  if (!quest) return list.slice(0, n);
  list.splice(n - 1);
  keepFirst(list, quest, n, nearBefore);
  return list;
}

// Each kind's legend icon as an image URL, made once the icon parts are in.
const legendIcons = new Map();
function smallIcon(kind) {
  const key = TYPES[kind].voice ? `${kind}|${state.layer}` : kind;       // (as legendIcon has them)
  let e = legendIcons.get(key);
  if (!e || !e.ok) {
    e = { url: legendIcon(kind).toDataURL(), ok: !!PARTS && images.size > 0 && [...images.values()].every((im) => im.ok) };
    legendIcons.set(key, e);
  }
  return e.url;
}

function bearing(m) {
  // On the map north is up (-z); the camera's angle is measured the same way (frames.js addReading).
  const a = Math.atan2(m.pos[0] - state.live[0], -(m.pos[2] - state.live[2]));
  const cam = state.shown && state.shown.cam;
  return cam == null ? a : a - cam;
}

// Hovering a row points its icon out on the map (nearHovered, drawn by focus.js drawFocus with the quest's beam ring,
// the game's way of pointing an icon out) and holds the list still, so that a row does not move under the mouse.
const nearHover = { ol: null, keys: null };
function nearHovered() {
  if (!nearHover.keys) return [];
  const out = [];
  for (let i = 0; i < state.markers.length; i++) {
    if (nearHover.keys.has(keyOf(state.markers[i]))) out.push(state.markers[i]);
  }
  return out;
}
function setNearHover(ol, li) {
  const keys = li && li.dataset.keys ? li.dataset.keys.split('\n') : null;
  const was = nearHover.keys ? [...nearHover.keys].join('\n') : '';
  nearHover.ol = keys ? ol : null;
  nearHover.keys = keys ? new Set(keys) : null;
  if ((keys ? keys.join('\n') : '') !== was) draw();
}
for (const id of ['nearby', 'compactnearby']) {
  const ol = $(id);
  ol.addEventListener('pointermove', (ev) => setNearHover(ol, ev.target.closest('li')));
  ol.addEventListener('mouseleave', () => { setNearHover(ol, null); nearbyAt = 0; onLive(); });
}

function renderNearby(ol, n, compact) {
  if (nearHover.ol === ol) return ol.children.length;
  const list = nearest(n, compact);
  ol.innerHTML = '';
  let prevRun = -1;
  for (const e of list) {
    const li = document.createElement('li');
    const img = document.createElement('img');
    // A pinned Compendium place: the entry's own picture (the game's), there being no map icon for it.
    img.src = e.m.actor ? `/assets/compendium/${encodeURIComponent(e.m.actor)}.png` : e.m.who ? voiceIconUrl(e.m.who) : smallIcon(e.kind);
    li.appendChild(img);
    const dy = Math.round(e.dy);
    const name = e.cluster ? `${e.cluster.length} ${TYPES[e.kind].label}` : e.m.type === 'location' ? placeName(e.m) : e.m.name;
    const tier = TIERS[e.tier];
    const members = e.cluster || [e.m];
    li.dataset.keys = members.map(keyOf).join('\n');
    // Your note on it (focus.js pinNote), a short line under its name (the whole note in the row's tooltip).
    const note = !e.cluster && typeof pinNote === 'function' ? pinNote(e.m, keyOf(e.m)) : '';
    li.insertAdjacentHTML('beforeend', `<span class="name">${escapeHtml(name)}${note ? `<small class="pnote">${escapeHtml(note)}</small>` : ''}</span>` +
      (e.tier * 3 + e.group !== prevRun ? `<span class="tier${e.group ? ' far' : ''}">${tier.tag}</span>` : '') +
      `<span class="dist">${e.d < 1000 ? `${Math.round(e.d)} m` : `${(e.d / 1000).toFixed(1)} km`}` +
      `${Math.abs(dy) >= 15 ? `<small>${dy > 0 ? '▲' : '▼'}${Math.abs(dy)}</small>` : ''}</span>` +
      `<span class="arrow" style="transform: rotate(${bearing(e.m) - Math.PI / 2}rad)">➤</span>`);
    // The tooltip, one fact a line (rewritten 2026-11-09: the old one ran the kind, the tier and the hints together):
    // what it is, how far, why it is in the list, what moved it up, and what the mouse does.
    const kindLabel = TYPES[e.kind].label, far = e.d < 1000 ? `${Math.round(e.d)} m` : `${(e.d / 1000).toFixed(1)} km`;
    const up = [e.ahead ? 'it is ahead of you' : '', e.onWay ? `it is on the way to ${e.onWay.name}` : ''].filter(Boolean).join(' and ');
    li.title = [
      e.cluster ? `${name} close together (within ${NEAR_WEIGHT.clusterRadius} m); the nearest one is shown`
                : name === kindLabel || `${name}s` === kindLabel ? name : `${name} (${kindLabel})`,
      note ? `Your note: ${note}` : '',
      `${far} away${Math.abs(dy) >= 15 ? `, ${Math.abs(dy)} m ${dy > 0 ? 'above' : 'below'} you` : ''}`,
      `Listed because ${tier.why}${e.group === 1 ? '; ranked lower, being farther than this kind usually counts' : ''}`,
      up ? `Moved up because ${up}` : '',
      `Click: ${e.cluster ? 'pin them all' : 'show it on the map'} · Right-click: skip ${e.cluster ? 'them' : 'it'}`,
    ].filter(Boolean).join('\n');
    li.onclick = () => {
      if (e.cluster) {
        for (const m of e.cluster) focus.icons.add(keyOf(m));
        focusChanged();
      }
      focusMarker(state.markers.indexOf(e.m));
    };
    prevRun = e.tier * 3 + e.group;
    li.oncontextmenu = (ev) => {
      ev.preventDefault();
      for (const m of members) nearSkipped.add(keyOf(m));
      setNearHover(ol, null);
      saveNearSkipped();
    };
    ol.appendChild(li);
  }
  return list.length;
}

function focusMarker(i) {
  const m = state.markers[i];
  if (!m) return;
  pauseFollow();
  if (typeof dungeonGoTo === 'function') dungeonGoTo(m.pos, m);
  if (m.layer !== state.layer && !state.dungeon) setLayer(m.layer);
  state.cx = m.pos[0];
  state.cz = m.pos[2];
  state.scale = Math.max(state.scale, 0.6);
  state.selected = i;
  draw();
}

// A soft ping (off by default: "Ping near" in the pinned chip) when Link comes within PING_NEAR m of a pinned icon on
// his layer; it rings again only after he has gone PING_AWAY m away from it, and that leaving has its own sound, the
// tone falling instead of rising and quieter (asked 2026-11-10). Short sine tones, made here.
const PING_NEAR = 40, PING_AWAY = 90, pinged = new Set();
let pingCtx = null;
function pingSound(test, leaving = false) {
  try {
    pingCtx = pingCtx || new (window.AudioContext || window.webkitAudioContext)();
    if (pingCtx.state === 'suspended') pingCtx.resume();
    const o = pingCtx.createOscillator(), g = pingCtx.createGain(), t = pingCtx.currentTime;
    o.type = 'sine';
    o.frequency.setValueAtTime(leaving ? 1320 : 880, t);
    o.frequency.exponentialRampToValueAtTime(leaving ? 660 : 1320, t + (leaving ? 0.2 : 0.12));
    g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime((test ? 0.12 : 0.08) * (leaving ? 0.7 : 1), t + 0.02);
    g.gain.exponentialRampToValueAtTime(0.0001, t + 0.45);
    o.connect(g).connect(pingCtx.destination);
    o.start(t);
    o.stop(t + 0.5);
  } catch (e) { /* no sound here */ }
}
let pingSeeded = false;
function pingCheck() {
  if (!focus.ping || !focusActive() || !state.live) { pingSeeded = false; return; }
  const [lx, , lz] = state.live, layer = layerOf(state.live);
  let ring = false, left = false;
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i];
    if (m.layer !== layer) continue;
    const key = keyOf(m);
    if (!isFocused(m, state.done[i] === '1')) { if (pinged.size) pinged.delete(key); continue; }   // unpinned: forgotten
    const d = Math.hypot(m.pos[0] - lx, m.pos[2] - lz);
    if (d < PING_NEAR) { if (!pinged.has(key)) { pinged.add(key); ring = true; } }
    else if (d > PING_AWAY && pinged.delete(key)) left = true;   // only a pin he had come near: one that pinged
  }
  // The first check (the app starting, the option turned on) only notes what is already near: no ping for those.
  if (!pingSeeded) { pingSeeded = true; return; }
  // Both windows share the option and see the same pins: the one that rings first holds the other off for 2 s (each
  // sound by its own key, so coming near one pin does not silence leaving another). Coming near wins a tie.
  const once = (key) => {
    let last = 0;
    try { last = +localStorage.getItem(key) || 0; } catch (e) { /* none */ }
    if (Date.now() - last < 2000) return false;
    try { localStorage.setItem(key, String(Date.now())); } catch (e) { /* none */ }
    return true;
  };
  if (ring) { if (once('totknotes.pingat')) pingSound(false); }
  else if (left && once('totknotes.leaveat')) pingSound(false, true);
}

let nearbyAt = 0;
function onLive() {
  sessionWatch();
  const now = performance.now();
  if (now - nearbyAt < 250) return;
  nearbyAt = now;
  pingCheck();
  if (COMPACT) {
    renderNearby($('compactnearby'), COMPACT_NEAREST, true);
    const b = $('compactskip'), text = `Show ${nearSkipHits} skipped again`;
    b.hidden = !nearSkipHits;
    if (nearSkipHits && b.textContent !== text) b.textContent = text;
    return;
  }
  const n = renderNearby($('nearby'), NEAREST, false);
  const note = $('nearbynote');
  const text = !state.live ? 'Shown while the game is running.'
    : !n && nearKinds() && ![...nearKinds()].some((k) => state.enabled[k]) ? `${[...nearKinds()].map((k) => TYPES[k] ? TYPES[k].label : k).join(' and ')} are off in the Legend tab.`
    : nearChip === 'voices' && !state.showUndiscovered ? 'Those not found yet are listed with Show undiscovered on. The sensor leads you to them either way.'
    : !n ? 'Nothing left of the kinds shown here.'
    : state.shown && state.shown.cam != null ? 'Arrows: from where the camera looks.' : 'Arrows: from north.';
  // Made again only when what it says changes: rebuilt four times a second, its links were replaced between the press
  // and the release of a click, which was then lost (audit 2026-11-17).
  const sig = `${text}|${nearSkipHits}`;
  if (note.dataset.sig === sig) return;
  note.dataset.sig = sig;
  note.textContent = text;
  if (nearSkipHits) {
    const a = document.createElement('a');
    a.href = '#';
    a.textContent = `Show ${nearSkipHits} skipped again`;
    a.onclick = (ev) => { ev.preventDefault(); nearSkipped.clear(); saveNearSkipped(); };
    note.append(' ', a);
  }
  const o = document.createElement('a');
  o.href = '#';
  o.textContent = 'Priority order';
  o.onclick = (ev) => { ev.preventDefault(); $('nearorder').hidden = !$('nearorder').hidden; renderNearOrder(); };
  note.append(' ', o);
}

// Priority order: the tiers in the player's order, each moved up or down a place; Reset puts back the agreed order.
function renderNearOrder() {
  const box = $('nearorder');
  if (!box || box.hidden) return;
  const custom = nearOrder.join() !== loadDefaultOrder().join();
  box.innerHTML = '<ol>' + nearOrder.map((id, k) => {
    const t = TIERS[TIER[id]];
    return `<li><span class="tier">${t.tag}</span><span class="name" title="${escapeHtml(t.label)}">${escapeHtml(t.short)}</span>` +
      `<button data-k="${k}" data-move="-1" title="Earlier"${k === 0 ? ' disabled' : ''}>▲</button>` +
      `<button data-k="${k}" data-move="1" title="Later"${k === nearOrder.length - 1 ? ' disabled' : ''}>▼</button></li>`;
  }).join('') + '</ol>' +
    '<div class="note">Then what is farther than its kind counts, then what is done.' +
    `${custom ? ' <a href="#" data-reset="1">Reset</a>' : ''}</div>`;
  for (const b of box.querySelectorAll('button')) {
    b.onclick = () => {
      const k = +b.dataset.k, j = k + +b.dataset.move, order = nearOrder.slice();
      [order[k], order[j]] = [order[j], order[k]];
      setNearOrder(order);
      renderNearOrder();
    };
  }
  const reset = box.querySelector('[data-reset]');
  if (reset) reset.onclick = (ev) => { ev.preventDefault(); setNearOrder(loadDefaultOrder()); renderNearOrder(); };
}
