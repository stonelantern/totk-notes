// The quick search over every place and item.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- quick search

// Type a name, a kind or a region ("bubbul", "hebra shrine", "hylian shroom"): every word must be in an icon's name,
// its kind (the legend's label) or its region, or in what a chest holds where that may be told ("hylian shield", "old
// map": markers.js lootShown), or in a voice memory's narrator and number ("zelda 012"), and the matches are pinned as the
// legend pins (focus.js): Pin all, or
// only the ones not done (the icons; Compendium entries by their rows, or when nothing else was found); a row pins
// that one and shows it; Enter pins all, Escape clears. Searched: the icons the map
// draws (the places with an icon of their own, not the place names, whose shrines would come twice) and the
// Compendium's entries placed in the world (all their places pinned, as from their cards). An icon's region is the
// game's own map area (regionOf) and, for the search alone, the large name printed nearest to it (regionWords). Hide
// completed and Show undiscovered apply as on the map (markers.js togglesShow): with Show undiscovered off, what the
// game's map would not show yet is not found either.
const SEARCH_ROWS = 8;
const searchText = new WeakMap();      // marker -> its words, lower case
let regionLabels = null;

// The area an icon is in, as the game names it ("Death Mountain", "Gerudo Desert Sky", "West Necluda Depths"): its own grid
// of map areas (Ecosystem/FieldMapArea) at the icon's place, as on Link's card. importer.py looked it up for every icon of
// the game's files (m.region, without the word that ends its name in the sky and in the Depths, as the book's Regions page
// counts by it), nameAreas does for the icons the app makes as it runs, and a voice memory has the official app's (m.area).
// Until 2026-12-25 it was the nearest of the region names the map prints, a neighbour's for 591 of the 4,312 icons: the well
// at South Akkala Stable said Eldin.
const AREA_ENDS = { sky: ' Sky', depths: ' Depths' };
function regionOf(m) {
  if (m.area) return m.area;
  return m.region ? m.region + (AREA_ENDS[m.layer] || '') : '';
}

// The icons the app makes as it runs (your stamps, pins and medallions, where a quest's step points, a pinned Compendium
// entry's places: notes.js updateQuestMarkers) come with no area: the server looks theirs up in the same grid (GET
// /api/areas, areagrid.py), each place once, and an open card is filled again with it. Not the horse's: it moves up to 30
// times a second as it follows Link, and opens no card.
const AREAS_ASKED = 300;               // places in one question: 7 KB of address, where the server takes 64
const areaAt = new Map();              // 'sky,1200.5,-340.2' -> the area there, as m.region; '' where the game names none
const areaKey = (m) => `${m.layer},${m.pos[0].toFixed(1)},${m.pos[2].toFixed(1)}`;
let areasAsking = false, areasLater = 0, areasNot = 0;
async function nameAreas() {
  const bare = new Set();
  for (const m of state.markers) {
    if (m.region || m.area || m.type === 'horse') continue;
    const key = areaKey(m), a = areaAt.get(key);
    if (a) { m.region = a; searchText.delete(m); } else if (a == null) bare.add(key);
  }
  if (!bare.size || areasAsking || Date.now() < areasNot) return;
  const want = [...bare].slice(0, AREAS_ASKED);
  areasAsking = true;
  const res = await getJSON(`/api/areas?at=${want.join(';')}`).catch(() => null);
  areasAsking = false;
  if (!res) return;                    // (the server is going: asked again when the icons next change)
  if (res.wait) {                      // (it is still reading the grid)
    clearTimeout(areasLater);
    areasLater = setTimeout(nameAreas, 1000);
    return;
  }
  if (!res.areas) {                    // (it could not be read: read again when a game starts, so not asked for a minute)
    areasNot = Date.now() + 60000;
    return;
  }
  want.forEach((k, i) => areaAt.set(k, (res.areas[i] || '').replace(/ (Sky|Depths)$/, '')));
  nameAreas();
  if (typeof refreshCard === 'function') refreshCard();
}

// What a search finds an icon's place by: its area, and the large name printed nearest to it on the map. The two do not share
// their borders (Lake Floria and Lakeside Stable stand beside the name Faron, in West Necluda; South Akkala Stable's well
// stands beside the name Eldin), and a player asks for what the map says there: "faron shrine". Most areas have their large region
// in their own name. Of these three it is the game's: in its table of places (RSDB/Location) Death Mountain hangs on the same
// Skyview Tower as Eldin's name and Lake Hylia on the one of Faron's, and Hyrule Field is its MapArea_CentralHyrule.
const LARGE_REGION = { 'Death Mountain': 'Eldin', 'Lake Hylia': 'Faron', 'Hyrule Field': 'Central Hyrule' };
function regionWords(m) {
  return m.area || `${regionOf(m)} ${LARGE_REGION[m.region] || ''} ${nearestRegion(m)}`;
}

// The nearest of the game's 16 region names on a layer (the Depths take the surface's above them): for the search, and an
// estimate for Link's card where the grid is not read (nearby.js placeLine).
function nearestRegion(m) {
  if (!regionLabels) {
    regionLabels = { sky: [], surface: [] };
    for (const r of state.markers) {
      if (r.type === 'location' && r.cat === 'Region') regionLabels[r.layer === 'sky' ? 'sky' : 'surface'].push(r);
    }
  }
  let best = null, bd = Infinity;
  for (const r of regionLabels[m.layer === 'sky' ? 'sky' : 'surface']) {
    const d = (r.pos[0] - m.pos[0]) ** 2 + (r.pos[2] - m.pos[2]) ** 2;
    if (d < bd) { bd = d; best = r; }
  }
  return best ? placeName(best) : '';
}

// A marker's legend kind and name, or null when search leaves it out.
function searchable(m) {
  if (m.type === 'entrypin') return null;
  let kind = m.type;
  if (m.type === 'location') {
    const pi = PARTS && placeIcon(m);
    if (!pi) return null;
    kind = pi.group;
  }
  if (!TYPES[kind] || TYPES[kind].text) return null;
  return { kind, name: m.type === 'location' ? placeName(m) : m.name };
}

function searchWords(m, s, i) {
  let t = searchText.get(m);
  if (t === undefined) {
    const kind = TYPES[s.kind].label, where = regionWords(m);
    t = { all: `${s.name} ${m.who ? m.detail : ''} ${kind} ${where}`.toLowerCase(), kind: `${kind} ${where}`.toLowerCase() };
    searchText.set(m, t);
  }
  // (what a chest holds is not kept: it changes with the save, markers.js lootOf)
  return { ...t, loot: lootOf(m, i).toLowerCase() };
}

const search = { markers: [], entries: [] };

function runSearch() {
  const box = $('searchres'), q = $('search').value.trim().toLowerCase();
  const words = q.split(/\s+/).filter(Boolean);
  // A word naming a kind ("shrine", "cave", "bubbul") asks for that kind, not for names with it in (the chests in
  // shrines, the Bubbul Frogs' caves); or for an area with that word in its name, as "sky" is in Skyview Towers and "great"
  // in Great Fairy Fountains (searchWords: t.kind holds the area's words too).
  const kindWord = words.map((w) => Object.values(TYPES).some((t) => !t.text && t.legend !== false && t.label.toLowerCase().includes(w)));
  if (!words.length) { box.hidden = true; search.markers = []; search.entries = []; return; }
  // The Compendium comes in on the first search (then searched again, once it is in).
  if (!compendiumByActor) loadCompendium().then(() => { if (compendiumByActor) runSearch(); });
  const from = state.live || [state.cx, 0, state.cz], layer = state.live ? layerOf(state.live) : state.layer;
  const markers = [];
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i], s = searchable(m);
    if (!s) continue;
    const done = state.done[i] === '1', st = m.stamp != null ? m.stamp : +(state.states[i] || 0);
    if (!togglesShow(m, s.kind, done, st, i)) continue;
    const t = searchWords(m, s, i), loot = lootShown(m, done, i);
    // (a word naming a kind still finds a chest that holds it: "shield", "old map")
    if (!words.every((w, k) => (kindWord[k] ? t.kind : t.all).includes(w) || (loot && t.loot.includes(w)))) continue;
    const d = Math.hypot(m.pos[0] - from[0], m.pos[2] - from[2]);
    markers.push({ i, m, kind: s.kind, name: loot ? `${s.name}: ${lootOf(m, i)}` : s.name, loot, done, d, far: m.layer !== layer });
  }
  markers.sort((a, b) => a.far - b.far || a.d - b.d);
  const entries = (book.entries || []).filter((e) => e.places.length &&
    words.every((w) => `${e.name} ${e.cat} compendium`.toLowerCase().includes(w)));
  search.markers = markers;
  search.entries = entries;
  const todo = markers.filter((e) => !e.done).length;
  const what = [markers.length ? `${markers.length} icon${markers.length > 1 ? 's' : ''}` : '',
                entries.length ? `${entries.length} Compendium entr${entries.length > 1 ? 'ies' : 'y'}` : ''].filter(Boolean);
  if (!what.length) { box.hidden = false; box.innerHTML = '<div class="note">Nothing found.</div>'; return; }
  let html = `<div class="acts"><span>${what.join(', ')}</span><button class="btn" data-pinall="all">Pin all</button>` +
    (todo && todo < markers.length ? `<button class="btn" data-pinall="todo">Pin ${todo} not done</button>` : '') + '</div>';
  html += '<ol class="nearby">';
  let rows = 0;
  for (const e of entries.slice(0, 3)) {
    html += `<li data-entry="${escapeHtml(e.actor)}" title="Pin all its places (${e.places.length})">` +
      `<img src="/assets/compendium/${encodeURIComponent(e.actor)}.png" alt=""><span class="name">${escapeHtml(e.name)}</span>` +
      `<span class="dist">Compendium · ${e.places.length}</span></li>`;
    rows++;
  }
  for (const e of markers.slice(0, SEARCH_ROWS - rows)) {
    const region = regionOf(e.m);
    html += `<li data-i="${e.i}" title="${escapeHtml(`${TYPES[e.kind].label}${e.m.who ? ` · ${e.m.detail}` : ''}${region ? ` · ${region}` : ''}${e.done ? ' · done' : ''}`)}\nClick: pin it">` +
      // (a chest whose contents are shown: the item's own icon, as the row names it; the chest's if it cannot be had)
      (e.loot && lootItems(e.m, e.i).length
        ? `<img src="${lootIconUrl(lootItems(e.m, e.i)[0])}" alt="" data-fallback="${e.kind}">` : `<img src="${e.m.who ? voiceIconUrl(e.m.who) : smallIcon(e.kind)}" alt="">`) +
      `<span class="name">${escapeHtml(e.name)}</span>` +
      `<span class="dist">${e.far ? escapeHtml(e.m.layer) : e.d < 1000 ? `${Math.round(e.d)} m` : `${(e.d / 1000).toFixed(1)} km`}</span></li>`;
    rows++;
  }
  html += '</ol>';
  const more = markers.length + entries.length - rows;
  if (more > 0) html += `<div class="note">and ${more} more</div>`;
  box.innerHTML = html;
  box.hidden = false;
  for (const im of box.querySelectorAll('img[data-fallback]')) {
    im.onerror = () => { im.onerror = null; im.src = smallIcon(im.dataset.fallback); };
  }
  for (const b of box.querySelectorAll('[data-pinall]')) b.onclick = () => pinSearch(b.dataset.pinall);
  for (const li of box.querySelectorAll('li[data-entry]')) {
    li.onclick = () => { const e = compendiumByActor.get(li.dataset.entry); endSearch(); pinEntry(e, 'all'); };
  }
  for (const li of box.querySelectorAll('li[data-i]')) {
    li.onclick = () => {
      const i = +li.dataset.i;
      focus.icons.add(keyOf(state.markers[i]));
      endSearch();
      focusChanged();
      const m = state.markers[i];
      if (!followToPin(m.layer, [m.pos[0], m.pos[2]])) focusMarker(i);
    };
  }
}

// The nearest of some places ([x, z, layer]) to Link on his layer: the one the map shows first (followToPin).
function nearestToLink(places) {
  if (!state.live) return null;
  const here = layerOf(state.live);
  let best = null, bd = Infinity;
  for (const p of places) {
    const d = p[2] === here ? Math.hypot(p[0] - state.live[0], p[1] - state.live[2]) : Infinity;
    if (d < bd) { bd = d; best = p; }
  }
  return best;
}

function pinSearch(mode) {
  const layers = new Set(), places = [];
  for (const e of search.markers) {
    if (mode === 'all' || !e.done) { focus.icons.add(keyOf(e.m)); layers.add(e.m.layer); places.push([e.m.pos[0], e.m.pos[2], e.m.layer]); }
  }
  // The Compendium entries found are pinned by their own rows, or by these when nothing else was found.
  if (!search.markers.length) {
    for (const e of search.entries) {
      focus.entries[e.actor] = 'all';
      for (const p of e.places || []) { layers.add(p[3]); places.push([p[0], p[2], p[3]]); }
    }
  }
  endSearch();
  focusChanged();
  // Following Link, the auto-zoom takes in the nearest of them (when any lies on his layer), shown first.
  const near = nearestToLink(places);
  if (state.live && layers.has(layerOf(state.live))) followToPin(layerOf(state.live), near && [near[0], near[1]]);
}

function endSearch() {
  $('search').value = '';
  $('search').blur();
  runSearch();
}

$('search').addEventListener('focus', () => { loadCompendium().then(runSearch); });
$('search').addEventListener('input', runSearch);
$('search').addEventListener('keydown', (e) => {
  if (e.key === 'Enter' && (search.markers.length || search.entries.length)) pinSearch('all');
  if (e.key === 'Escape') endSearch();
});
