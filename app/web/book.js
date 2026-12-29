// The book over the map: its views (Achievements, Regions, the Hyrule Compendium, the album, the Adventure Log, the
// Character Profiles; Autobuild's is autobuild.js) drawn by renderBook and wired by wireBook. Opening and closing it,
// and its state (`book`), are notes.js. Loaded before the panel features that use STAMP_NAMES and firstLine from here.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)

const STAMP_NAMES = ['Stamp: Sword', 'Stamp: Pot', 'Stamp: Person', 'Stamp: Diamond', 'Stamp: Heart', 'Stamp: Star',
                     'Stamp: Chest', 'Stamp: Skull', 'Stamp: Leaf', 'Stamp: Ore'];

function firstLine(text) {
  const t = (text || '').replace(/\s+/g, ' ').trim();
  return t.length > 90 ? `${t.slice(0, 88)}…` : t;
}

function adventureHtml() {
  if (!ADVENTURE) return '<p class="note">Loading.</p>';
  const qs = ADVENTURE.quests.map((q, i) => ({ ...questStep(i), i }));
  const cats = [...new Set(ADVENTURE.quests.map((q) => q.cat))];
  const tabs = cats.map((c) => {
    const all = qs.filter((x) => x.q.cat === c), done = all.filter((x) => x.done).length;
    return `<button data-qcat="${c}" class="${c === book.qcat ? 'on' : ''}">${escapeHtml(all[0].q.cat_name)} <small>${done} / ${all.length}</small></button>`;
  }).join('');
  const shown = qs.filter((x) => x.q.cat === book.qcat && (book.unstarted || x.started || x.done));
  // Under way first, then done; the game's own order within each.
  shown.sort((a, b) => (a.done - b.done) || (a.q.sort - b.q.sort));
  const rows = shown.map((x) => {
    const st = x.done ? 'Complete' : x.started ? 'Under way' : 'Not started';
    const text = x.done ? x.q.complete : x.step ? x.step.text : '';
    const go = !x.done && x.started && x.step && x.dests.length ? `<button class="btn" data-quest="${x.i}">Show on map</button>` : '';
    return `<div class="quest ${x.done ? 'won' : x.started ? '' : 'missing'}"><div class="qt"><b>${escapeHtml(x.q.name)}</b>` +
      `<span class="state">${st}</span>${go}</div>${text ? `<p>${escapeHtml(text).replace(/\n/g, ' ')}</p>` : ''}</div>`;
  }).join('');
  return `<div class="cats">${tabs}</div>` +
    `<label class="check"><input type="checkbox" id="bookunstarted" ${book.unstarted ? 'checked' : ''}> Include quests not started</label>` +
    `<div class="quests">${rows || '<p class="note">None yet.</p>'}</div>`;
}

// The version of a profile the game shows now (the server picks it from the game's own switch table), else the last.
function profileVersion(p, i) {
  const k = (state.pver || [])[i];
  return p.versions[k != null && k < p.versions.length ? k : p.versions.length - 1] || {};
}

function profilesHtml() {
  if (!ADVENTURE) return '<p class="note">Loading.</p>';
  const reg = state.profiles || '';
  const cards = ADVENTURE.profiles.map((p, i) => {
    const on = reg[i] === '1', v = profileVersion(p, i);
    const pic = v.icon ? `/assets/profiles/${encodeURIComponent(v.icon)}.png` : '';
    return `<button class="card banner ${on ? '' : 'missing'}" data-profile="${i}" title="${on ? escapeHtml(p.name) : 'Not registered yet'}">` +
      (pic ? `<img src="${pic}" alt="" loading="lazy">` : '') +
      `<span class="nm">${on ? escapeHtml(p.name) : '???'}</span></button>`;
  }).join('');
  const n = [...reg].filter((c) => c === '1').length;
  let entry = '';
  const p = ADVENTURE.profiles[book.profile];
  if (p && reg[book.profile] === '1') {
    // One version, as the game shows it: the one its story flags call for now (the server's pver).
    entry = `<div class="entry profile"><div><h3>${escapeHtml(p.name)}</h3>` + [profileVersion(p, book.profile)].map((v) =>
      `<div class="version">${v.picture ? `<img src="/assets/profiles/${encodeURIComponent(v.picture)}.png" alt="">` : ''}` +
      `<div><p class="state">${escapeHtml(v.alias)}</p><p>${escapeHtml(v.caption).replace(/\n/g, ' ')}</p></div></div>`).join('') +
      '</div></div>';
  }
  return `<p class="note">${n} of ${ADVENTURE.profiles.length} registered. A profile shows once the game adds it.</p>` +
    `<div class="cards">${cards}</div><div id="entry">${entry}</div>`;
}

// A Compendium card shows the player's own photo where there is one, else the game's picture: a picture that cannot
// be loaded swaps to its data-fallback. One listener for the whole book (error events do not bubble, so it listens
// as they go down), as the page runs no inline handlers (the server's Content-Security-Policy forbids them).
$('bookbody').addEventListener('error', (e) => {
  const img = e.target;
  if (img.tagName === 'IMG' && img.dataset.fallback) {
    img.src = img.dataset.fallback;
    delete img.dataset.fallback;
  }
}, true);

function renderBook() {
  bookDraw();
  if (typeof tourDrawn === 'function') tourDrawn();        // (tour.js is loaded last)
}
function bookDraw() {
  const body = $('bookbody');
  if (book.view === 'regions') body.innerHTML = regionsHtml();
  else if (book.view === 'compendium') body.innerHTML = compendiumHtml();
  else if (book.view === 'album') body.innerHTML = albumHtml();
  else if (book.view === 'adventure') body.innerHTML = adventureHtml();
  else if (book.view === 'profiles') body.innerHTML = profilesHtml();
  else if (book.view === 'autobuild') {
    // With the page already up only its list is written again: the code bar keeps what was typed and shown.
    const list = body.querySelector('#ablist');
    if (list && book.autobuild) {
      list.innerHTML = autobuildListHtml();
      wireAutobuildList(list);
      return;
    }
    body.innerHTML = autobuildHtml();
  } else if (book.view === 'voice') { voiceRender(body); return; }        // (voice.js, voiceimport.js: wired there)
  else body.innerHTML = achievementsHtml();
  wireBook(body);
}

// Counts per region: the game's map areas (app/areas.py), each with how many of every kind are done there, on one
// layer at a time. A region's row goes to it on the map.
const REGION_KINDS = ['shrine', 'lightroot', 'tower', 'korok', 'korok_carry', 'bubbul', 'cave', 'well', 'chasm', 'addison', 'chest',
                      'location'];

function regionStats(layer) {
  const out = new Map();
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i];
    if (m.layer !== layer || !m.region || !REGION_KINDS.includes(m.type)) continue;
    let r = out.get(m.region);
    if (!r) out.set(m.region, r = { name: m.region, kinds: {}, x: 0, z: 0, n: 0, done: 0 });
    const k = r.kinds[m.type] || (r.kinds[m.type] = [0, 0]);
    const d = state.done[i] === '1';
    k[0]++; k[1] += d;
    r.n++; r.done += d; r.x += m.pos[0]; r.z += m.pos[2];
  }
  return [...out.values()].sort((a, b) => a.name.localeCompare(b.name));
}

function regionsHtml() {
  const layer = book.layer || state.layer;
  const regions = regionStats(layer);
  const kinds = REGION_KINDS.filter((k) => regions.some((r) => r.kinds[k]));
  const label = { surface: 'Surface', sky: 'Sky', depths: 'Depths' };
  const tabs = Object.keys(label).map((l) => `<button data-layer="${l}" class="${l === layer ? 'on' : ''}">${label[l]}</button>`).join('');
  const head = kinds.map((k) => `<th title="${TYPES[k].label}"><img src="${smallIcon(k)}" alt="${TYPES[k].label}"></th>`).join('');
  const rows = regions.map((r) => {
    const cells = kinds.map((k) => {
      const c = r.kinds[k];
      return `<td class="${c && c[1] === c[0] ? 'full' : ''}">${c ? `${c[1]}<small>/${c[0]}</small>` : ''}</td>`;
    }).join('');
    const pct = r.n ? Math.floor(r.done / r.n * 100) : 0;
    return `<tr data-region="${escapeHtml(r.name)}"><th>${escapeHtml(r.name)}</th>${cells}<td class="pct ${pct === 100 ? 'full' : ''}">${pct}%</td></tr>`;
  }).join('');
  return `<div class="cats">${tabs}</div><p class="note">Regions are the game's own map areas. Place names count as visited. Click a region to go there.</p>` +
    `<table class="regions"><thead><tr><th></th>${head}<th>Done</th></tr></thead><tbody>${rows}</tbody></table>`;
}

// The Compendium as the game files it: five categories, numbered across them. A registered entry shows the photo
// the player took (the save folder's picturebook/), else the game's own picture; one not registered is greyed.
const STATE_TEXT = ['Not registered', 'Photographed', 'Bought'];

function compendiumHtml() {
  const es = book.entries || [], reg = state.compendium || '';
  const cats = [...new Set(es.map((e) => e.cat))];
  const tabs = cats.map((c) => {
    const all = es.filter((e) => e.cat === c), got = all.filter((e) => reg[e.no - 1] > '0').length;
    return `<button data-cat="${c}" class="${c === book.cat ? 'on' : ''}">${c} <small>${got} / ${all.length}</small></button>`;
  }).join('');
  const shown = es.filter((e) => e.cat === book.cat && (!book.missing || !(reg[e.no - 1] > '0')));
  const cards = shown.map((e) => {
    const st = +(reg[e.no - 1] || 0);
    const src = `/assets/compendium/${encodeURIComponent(e.actor)}.png`;
    const own = st === 1 ? `/save/picturebook/${encodeURIComponent(e.actor)}_Icon.jpg` : null;
    return `<button class="card ${st ? '' : 'missing'}" data-no="${e.no}" title="${escapeHtml(e.name)}">` +
      `<img src="${own || src}" ${own ? `data-fallback="${src}"` : ''} alt="" loading="lazy">` +
      `<span class="no">No. ${String(e.no).padStart(3, '0')}</span><span class="nm">${escapeHtml(e.name)}</span></button>`;
  }).join('');
  return `<div class="cats">${tabs}</div>` +
    `<label class="check"><input type="checkbox" id="bookmissing" ${book.missing ? 'checked' : ''}> Missing only</label>` +
    `<div class="cards">${cards || '<p class="note">Every entry here is registered.</p>'}</div>` +
    `<div id="entry"></div>`;
}

function entryHtml(e) {
  const st = +((state.compendium || '')[e.no - 1] || 0);
  const list = (xs) => xs.length ? xs.map(escapeHtml).join(', ') : 'Unknown';
  return `<div class="entry"><img src="/assets/compendium/${encodeURIComponent(e.actor)}.png" alt="">` +
    `<div><h3>No. ${String(e.no).padStart(3, '0')} · ${escapeHtml(e.name)}</h3>` +
    `<p class="state s${st}">${STATE_TEXT[st]}</p>` +
    `<p>${escapeHtml(e.caption).replace(/\n/g, ' ')}</p>` +
    `<p><b>Common locations</b> ${list(e.locations)}</p>` +
    (e.drops.length ? `<p><b>Recoverable materials</b> ${list(e.drops)}</p>` : '') +
    (e.places.length ? `<div class="row"><button class="btn" data-show="${e.no}">Show where it is placed (${e.places.length})</button>` +
      `<button class="btn" data-pinentry="nearest" title="Pin the one nearest Link">Pin nearest</button>` +
      `<button class="btn" data-pinentry="all">Pin all</button>` +
      (focus.entries[e.actor] ? `<button class="btn" data-pinentry="none">Unpin (${entryPinCount(e)})</button>` : '') + '</div>'
      : '<p class="note">Not placed in the world: it appears through events, drops, shops or at random.</p>') +
    '</div></div>';
}

function albumHtml() {
  const ps = book.album || [];
  if (!ps.length) return '<p class="note">No photos in the album yet.</p>';
  if (book.photo >= 0) {
    const p = ps[book.photo];
    return `<div class="photo"><img src="/save/album/${encodeURIComponent(p.photo)}" alt="">` +
      `<div class="row"><button class="btn" data-step="-1">‹</button>` +
      `<span>${book.photo + 1} / ${ps.length} · ${new Date(p.time * 1000).toLocaleString()}</span>` +
      `<button class="btn" data-step="1">›</button><button class="btn" data-step="0">Back</button></div></div>`;
  }
  return `<div class="thumbs">${ps.map((p, i) => `<button data-photo="${i}"><img src="/save/album/${encodeURIComponent(p.thumb)}" alt="" loading="lazy"></button>`).join('')}</div>`;
}

// Zelda Notes' medals ("My Play Data" in the Nintendo Switch App, for the Nintendo Switch 2 Edition) that the save can
// count, with their names, what they count and their four tiers as Zelda Notes has them (the Zelda Wiki's list,
// read 2026-11-10); 'all' is a tier reached with every one there is. The others need counters not found in the
// save yet (enemies defeated, materials, weapons, rupees collected, Zonai and sage powers, distance, meals) or are
// Zelda Notes' own (voice memories, its navigation, Daily Bonus, amiibo, Item Box). Extraordinary Designer counts
// designs of yours scanned worldwide; here, as the user asked, the builds put into the game with this app's
// Autobuild import (counted by the page, totknotes.abimports, kept with the other settings).
const MEDAL_TIERS = ['Bronze', 'Silver', 'Gold', 'Master'];
function medalsOf(st) {
  const c = st.counts, got = (k) => (c[k] ? c[k][1] : 0), all = (k) => (c[k] ? c[k][0] : 0);
  let imports = 0;
  try { imports = +localStorage.getItem('totknotes.abimports') || 0; } catch (e) { /* none */ }
  return [
    ['Citizen of Hyrule', 'Time spent in Hyrule (hours)', Math.floor((st.playtime || 0) / 3600), [20, 60, 100, 200]],
    ['Treasure Hunter', 'Treasure chests opened (the chests on the map)', got('chest'), [100, 300, 500, 1000]],
    ['Quest Challenger', 'Quests and adventures cleared', st.quests ? st.quests[0] : 0, [50, 100, 200, st.quests ? st.quests[1] : 0]],
    ['Shrine Seeker', 'Shrines of Light cleared', got('shrine'), [40, 80, 120, all('shrine')]],
    ['Lightroot Fan', 'Lightroots activated', got('lightroot'), [20, 40, 80, all('lightroot')]],
    ['Traveler', 'Locations visited', st.places[0], [100, 500, 1000, st.places[1]]],
    ['Korok Seeker', 'Hidden Koroks found', got('korok'), [100, 200, 400, all('korok')]],
    ['Korok Transport', 'Traveling Koroks reunited', got('korok_carry'), [20, 40, 80, all('korok_carry')]],
    ['Signboard Foundation', 'Times Addison was assisted', got('addison'), [20, 40, 60, all('addison')]],
    ['Extraordinary Designer', 'Builds put into the game with the Autobuild import', imports, [10, 100, 1000, 10000]],
  ];
}

// The other goals: every collection the map counts, and the story's own (temples, Dragon's Tears, the Depths, ...).
function goalsOf(st) {
  const c = st.counts, got = (k) => (c[k] ? c[k][1] : 0), all = (k) => (c[k] ? c[k][0] : 0);
  const book_ = st.compendium || [0, 0], reg = state.compendium || '';
  // Device Dispensers: every device of every dispenser known (state.seen, one 0/1 per device).
  let dev = 0, devAll = 0;
  for (const s of Object.values(state.seen || {})) { devAll += s.length; dev += [...s].filter((b) => b === '1').length; }
  // The four dragons, by their Compendium entries.
  const dragons = Object.values(state.dragonBook || {});
  const prof = state.profiles || '';
  // The Depths revealed: the share of the Depths' map its mask shows (mapgl.js depthsMask, from the lightroots lit).
  let depthsPct = 0;
  if (typeof depthsMask === 'function') { depthsMask(); depthsPct = Math.round(depths.share * 1000) / 10; }
  const temples = st.temples || [0, 5], tears = st.tears || [0, 12];
  // [name, what, done, goal, a collection (counts towards the % complete)]
  return [
    ['Skyview Towers', 'Activate every tower', got('tower'), all('tower'), true],
    ['Temples', 'Clear the five temples', temples[0], temples[1], true],
    ['Dragon\'s Tears', 'Find every memory', tears[0], tears[1], true],
    ['The Depths revealed', 'How much of the Depths\' map shows (%)', depthsPct, 100, true],
    ['Every Korok', 'All Korok seeds', st.korok_seeds[0], st.korok_seeds[1], true],
    ['Korok seeds', 'Enough to fill every inventory slot', st.korok_seeds[0], 421, false],
    ['Caves', 'Enter every cave', got('cave'), all('cave'), true],
    ['Wells', 'Enter every well', got('well'), all('well'), true],
    ['Chasms', 'Visit every chasm', got('chasm'), all('chasm'), true],
    ['Bubbul gems', 'Every Bubbul frog', got('bubbul'), all('bubbul'), true],
    ['Every chest', 'Open every chest on the map', got('chest'), all('chest'), true],
    ['Old maps', 'Open every chest an old map marks', got('oldmap'), all('oldmap'), true],
    ['Device Dispensers', 'Know every device of every dispenser', dev, devAll, true],
    ['Compendium', 'Register every entry', book_[0], book_[1], true],
    ['Dragons', 'All four dragons in the Compendium', dragons.filter((i) => reg[i] > '0').length, dragons.length, true],
    ['Character profiles', 'Every profile registered', [...prof].filter((b) => b === '1').length, prof.length, true],
    ['Heart containers', 'The most hearts there are (40)', st.max_hearts, 40, false],
    ['Stamina', 'Three full wheels', st.stamina, 3, false],
    ['Rupees', 'Hold 100,000 rupees', st.rupees || 0, 100000, false],
  ];
}

function achievementsHtml() {
  const st = state.stats;
  if (!st) return '<p class="note">Waiting for the save.</p>';
  const medals = medalsOf(st), goals = goalsOf(st);
  // A medal's tier: the last threshold reached, and the bar runs to the next one.
  const medalRows = medals.map(([name, what, v, tiers]) => {
    let t = -1;
    tiers.forEach((x, k) => { if (x && v >= x) t = k; });
    const next = t + 1 < tiers.length ? tiers[t + 1] : tiers[tiers.length - 1];
    const prev = t >= 0 ? tiers[t] : 0;
    const f = t + 1 >= tiers.length ? 1 : next > prev ? Math.max(0, Math.min(1, (v - prev) / (next - prev))) : 0;
    const tier = t >= 0 ? MEDAL_TIERS[t] : '';
    return `<div class="goal medal ${t >= 0 ? 'won' : ''}"><div class="gt"><b>${name}</b><span>${what}</span></div>` +
      `<div class="mt">${tier ? `<em class="tier t${t}">${tier}</em>` : '<em class="tier">No medal yet</em>'}` +
      `<div class="bar"><i style="width:${(f * 100).toFixed(1)}%"></i></div></div>` +
      `<span class="gv">${Number(v).toLocaleString()}${t + 1 < tiers.length ? ` / ${Number(next).toLocaleString()} for ${MEDAL_TIERS[t + 1]}` : ''}</span></div>`;
  }).join('');
  const goalRows = goals.map(([name, what, v, goal]) => {
    const f = goal ? Math.min(1, v / goal) : 0;
    return `<div class="goal ${f >= 1 ? 'won' : ''}"><div class="gt"><b>${name}</b><span>${what}</span></div>` +
      `<div class="bar"><i style="width:${(f * 100).toFixed(1)}%"></i></div>` +
      `<span class="gv">${Number(v).toLocaleString()} / ${Number(goal).toLocaleString()}</span></div>`;
  }).join('');
  // Completion: the collections taken together (shrines, lightroots, places, Addison and the travelling Koroks from
  // the medals' full counts too), each as its share done.
  const c = st.counts, share = (a, b) => (b ? Math.min(1, a / b) : null);
  const parts = goals.filter((g) => g[4]).map((g) => share(g[2], g[3]))
    .concat(['shrine', 'lightroot', 'addison', 'korok_carry'].map((k) => (c[k] ? share(c[k][1], c[k][0]) : null)), [share(st.places[0], st.places[1])])
    .filter((x) => x != null);
  const pct = parts.reduce((s, x) => s + x, 0) / Math.max(1, parts.length) * 100;
  const medalsWon = medals.filter((m) => m[3][0] && m[2] >= m[3][0]).length;
  const masters = medals.filter((m) => m[3][3] && m[2] >= m[3][3]).length;
  const won = goals.filter((g) => g[3] && g[2] >= g[3]).length;
  return `<div class="overall"><span class="pct">${pct.toFixed(1)}%</span><span>complete · ${won} of ${goals.length} goals</span></div>` +
    `<h3 class="achh">Zelda Notes medals <span>${medalsWon} of ${medals.length} earned · ${masters} at Master</span></h3>${medalRows}` +
    `<h3 class="achh">Completion</h3>${goalRows}`;
}

function wireBook(body) {
  wireAutobuild(body);
  for (const b of body.querySelectorAll('.cats [data-layer]')) b.onclick = () => { book.layer = b.dataset.layer; renderBook(); };
  for (const tr of body.querySelectorAll('[data-region]')) {
    tr.onclick = () => {
      const layer = book.layer || state.layer, r = regionStats(layer).find((x) => x.name === tr.dataset.region);
      if (!r) return;
      closeBook();
      pauseFollow();
      if (state.dungeon && typeof leaveDungeon === 'function') leaveDungeon();     // (a region: the world map's)
      if (layer !== state.layer) setLayer(layer);
      state.cx = r.x / r.n;
      state.cz = r.z / r.n;
      state.scale = Math.max(state.scale, 0.22);
      draw();
    };
  }
  for (const b of body.querySelectorAll('[data-cat]')) b.onclick = () => { book.cat = b.dataset.cat; renderBook(); };
  const miss = body.querySelector('#bookmissing');
  if (miss) miss.onchange = () => { book.missing = miss.checked; renderBook(); };
  for (const b of body.querySelectorAll('[data-no]')) {
    b.onclick = () => {
      const e = book.entries[+b.dataset.no - 1];
      body.querySelector('#entry').innerHTML = entryHtml(e);
      const show = body.querySelector('[data-show]');
      if (show) show.onclick = () => showPlaces(e);
      for (const pb of body.querySelectorAll('[data-pinentry]')) pb.onclick = () => pinEntry(e, pb.dataset.pinentry);
      body.querySelector('#entry').scrollIntoView({ block: 'nearest' });
    };
  }
  for (const b of body.querySelectorAll('[data-photo]')) b.onclick = () => { book.photo = +b.dataset.photo; renderBook(); };
  for (const b of body.querySelectorAll('[data-qcat]')) b.onclick = () => { book.qcat = +b.dataset.qcat; renderBook(); };
  const unst = body.querySelector('#bookunstarted');
  if (unst) unst.onchange = () => { book.unstarted = unst.checked; renderBook(); };
  for (const b of body.querySelectorAll('[data-profile]')) b.onclick = () => { book.profile = +b.dataset.profile; renderBook(); };
  for (const b of body.querySelectorAll('[data-quest]')) {
    b.onclick = () => {
      const i = state.markers.findIndex((m) => (m.type === 'quest' || m.type === 'questall') && m.quest === +b.dataset.quest);
      if (i >= 0) { closeBook(); focusMarker(i); }
    };
  }
  for (const b of body.querySelectorAll('[data-step]')) {
    b.onclick = () => {
      const s = +b.dataset.step;
      book.photo = s ? (book.photo + s + book.album.length) % book.album.length : -1;
      renderBook();
    };
  }
}
