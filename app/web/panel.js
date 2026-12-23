// The side panel's Legend tab: presets, the icon grid and its counts, and the stats.
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- panel

function counts() {
  const out = {};
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i];
    const pi = m.type === 'location' && PARTS ? placeIcon(m) : null;
    const key = pi ? pi.group : m.type;
    const c = out[key] || (out[key] = { total: 0, done: 0, here: 0, hereDone: 0 });
    const d = pi ? placeFound(m, i) : state.done[i] === '1';
    c.total++; c.done += d;
    if (m.layer === state.layer) { c.here++; c.hereDone += d; }
  }
  return out;
}

function legendIcon(type) {
  // (the voice memories: the narrator of the layer on view)
  const key = TYPES[type].voice ? `${type}|${state.layer}` : type;
  let c = legendCanvases.get(key);
  if (!c) { c = legendIconDrawn(type); legendCanvases.set(key, c); }
  return c;
}

function legendIconDrawn(type) {
  const c = document.createElement('canvas');
  c.width = c.height = 44;
  const g = c.getContext('2d');
  const t = TYPES[type];
  if (t.text) {
    g.fillStyle = '#f1ecdc';
    g.font = '800 26px Rodin, sans-serif';
    g.textAlign = 'center';
    g.textBaseline = 'middle';
    g.fillText('Aa', 22, 23);
  } else if (t.path) {
    // A stretch of trail, as drawHeroPathGL draws it.
    g.strokeStyle = 'rgb(101, 224, 154)';
    g.lineWidth = 3;
    g.lineJoin = g.lineCap = 'round';
    g.beginPath();
    [[6, 34], [14, 22], [22, 27], [30, 13], [38, 10]].forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y)));
    g.stroke();
  } else if (t.live) {
    const sp = dragonSprite('Light', 30);
    if (sp) g.drawImage(sp.c, 22 - sp.half, 22 - sp.half, sp.half * 2, sp.half * 2);
  } else if (t.place && t.sample[0] === 'PaMapIconMiniGameGoalPoint_00') {
    const sp = shieldSprite(30, 1);
    if (sp) g.drawImage(sp.c, 22 - sp.half, 22 - sp.half, sp.half * 2, sp.half * 2);
  } else if (t.place) {
    const [part, frame] = t.sample, p = PARTS && PARTS[part];
    if (p) {
      const frames = frame == null ? {} : typeof frame === 'object' ? { ...frame } : { Pattern: frame };
      if (p.states.In) frames.In = p.states.In.length - 1;
      fitIcon(g, (x, y) => drawPartCached(part, x, y, 1.6,
        { frames, hide: ['P_Attention_00', 'P_AttentionAdd_00', 'P_Effect_00', 'P_Geoglyph_00'] }, `legend|${part}|${JSON.stringify(frame)}`));
    }
  } else {
    // The icon in its finished state, as the game shows it; the old-map spots as they are before their chest is
    // opened (opened, they are drawn faint, which the fitting below would take for nothing).
    const st = { shrine: 4, lightroot: 1, tower: 2 }[type] || 0;
    // (the base icon: not done, so without the check mark; only the discovery states fade an icon)
    const done = t.ghost ? !t.ghost(st, true) : false;
    // The Korok friend is the plain Korok (fitted exactly as the Korok's own entry is, so the two Koroks are the same size
    // and in the same place) with its x2 badge drawn on top: the badge is left out of the fitting.
    const as = t.legendAs || type, k = 90 / (TYPES[as].size * TYPES[as].scale);
    const who = t.voice && typeof voiceOfLayer === 'function' ? voiceOfLayer(state.layer) : undefined;
    fitIcon(g, (x, y) => drawMarker({ type: as, badge: t.legendBadge, who }, done, st, x, y, k, 0),
      t.legendBadge && ((x, y) => drawMarker({ type: as }, done, st, x, y, k, 0)));
  }
  return c;
}

// Legend icons are drawn large on a canvas of their own, cut to what their solid picture covers (glows and shadows,
// fainter than SOLID, left out of the measure but kept) and fitted to the same size, so that every icon reads the
// same size whatever its layout's margins, and none is cropped (the Korok friend's x2, the Dragon's Tear's top).
// (`solid`: the alpha that counts as the picture; an icon drawn faint, as one not found yet, needs a lower one: card.js)
const LEGEND_FIT = 30, SOLID = 140;
function fitIcon(g, draw, core = null, solid = SOLID) {
  const N = 240, big = document.createElement('canvas');
  big.width = big.height = N;
  const bg = big.getContext('2d', { willReadFrequently: true });
  const saved = ctx;
  ctx = bg;
  // `core`, when given, is what is measured and fitted (the icon without its badge); `draw` is what is copied.
  try { (core || draw)(N / 2, N / 2); } finally { ctx = saved; }
  const d = bg.getImageData(0, 0, N, N).data;
  let x0 = N, y0 = N, x1 = -1, y1 = -1;
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) {
    if (d[(y * N + x) * 4 + 3] >= solid) { x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); }
  }
  if (x1 < 0) return;
  const f = Math.min(LEGEND_FIT / (Math.max(x1 - x0, y1 - y0) + 1), 1);
  // Centred on what it covers; the whole canvas is copied so the glows around it come along.
  const cx = (x0 + x1 + 1) / 2, cy = (y0 + y1 + 1) / 2;
  if (core) {
    // (centred on the part without the badge, so it sits where the same part sits in its own entry)
    bg.clearRect(0, 0, N, N);
    ctx = bg;
    try { draw(N / 2, N / 2); } finally { ctx = saved; }
  }
  g.drawImage(big, 22 - cx * f, 22 - cy * f, N * f, N * f);
}

// The legend's presets: what each shows. Places are the icons of places and of the game's map; collectibles the things
// collected in numbers. The player's own marks (R.I.P., Last Location, horse, stamps, quests, Hero's Path, dragons) stay as
// they are under Places and Collectibles, and Everything turns them on. None turns every kind off and hides what is
// pinned too (an empty map, the player, 2026-11-30: "None" left icons showing); Pinned only turns every kind off but
// what is pinned (icons, kinds and Compendium places, focus.js) still shows. Any other preset or a kind switched on
// shows the pins again (state.enabled.pinned).
const LEGEND_PLACES = new Set(['shrine', 'lightroot', 'tower', 'cave', 'well', 'chasm', 'dispenser', 'location']);
const LEGEND_COLLECT = new Set(['korok', 'korok_carry', 'bubbul', 'chest', 'addison', 'oldmap', 'voice']);
function legendKinds() {
  return Object.entries(TYPES).filter(([, t]) => t.legend !== false).map(([k]) => k);
}
function presetOf(k) {
  const place = (kind) => LEGEND_PLACES.has(kind) || !!TYPES[kind].place, collect = (kind) => LEGEND_COLLECT.has(kind);
  return { all: () => true, none: () => false, pinned: () => false, places: (kind) => place(kind) ? true : collect(kind) ? false : state.enabled[kind],
           collect: (kind) => collect(kind) ? true : place(kind) ? false : state.enabled[kind] }[k];
}
function presetNow(kinds = legendKinds()) {
  const pins = state.enabled.pinned !== false;
  return ['all', 'places', 'collect', 'pinned', 'none'].find((k) => {
    const f = presetOf(k);
    return (k === 'none' ? !pins : pins) && kinds.every((kind) => !!f(kind) === !!state.enabled[kind]);
  }) || null;
}
// A kind that an update brought (voice memories, 1.5.0) is as the preset has it that all the others are on: who had chosen
// None, Pinned only or Places finds the map as it was. In a choice of the player's own it is as TYPES has it.
function presetNewKinds() {
  let kept = null;
  try { kept = JSON.parse(localStorage.getItem('totknotes.types2')); } catch (e) { /* none kept */ }
  const had = kept ? legendKinds().filter((k) => k in kept) : [], p = had.length ? presetNow(had) : null;
  if (p) for (const k of legendKinds()) state.enabled[k] = !!presetOf(p)(k);
}
presetNewKinds();
for (const b of document.querySelectorAll('#presets button')) {
  b.onclick = () => {
    const f = presetOf(b.dataset.k), before = {};
    for (const kind of legendKinds()) before[kind] = f(kind);
    for (const kind of legendKinds()) state.enabled[kind] = !!before[kind];
    state.enabled.pinned = b.dataset.k !== 'none';
    pinsChanged();
  };
}
// After the pins were shown or hidden: the map, the legend and what follows the pins (the chip, the Compendium places).
function pinsChanged() {
  savePrefs(); renderFilters(); dragonLookUI();
  if (typeof renderFocusChip === 'function') renderFocusChip();
  if (typeof labelLayout !== 'undefined') labelLayout.key = '';      // (place names hide while something is pinned)
  draw();
}

function renderFilters() {
  const c = counts();
  const ul = $('filters');
  ul.innerHTML = '';
  for (const [k, t] of Object.entries(TYPES)) {
    if (t.legend === false) continue;
    const n = k === 'dragon' ? dragonCount() : k === 'heropath' ? (typeof heroPathCount === 'function' ? heroPathCount() : null) : c[k];
    if (!n) continue;
    const li = document.createElement('li');
    li.className = state.enabled[k] ? '' : 'off';
    li.dataset.kind = k;
    // Place names: the name with the game's underline under it (the map's own look), the others their icon.
    if (t.text) li.insertAdjacentHTML('beforeend', '<div class="nmc">Hateno<i></i></div>');
    else li.appendChild(legendIcon(k));
    const full = n.text || (n.here ? `${n.hereDone} / ${n.here}` : '—');
    li.insertAdjacentHTML('beforeend', `<span class="name">${t.label}</span>` +
      `<span class="count">${n.text || (n.here ? `${n.hereDone}` : '—')}</span>`);
    li.dataset.full = `${t.label} · ${full}`;
    li.title = k === 'dragon' ? Object.values(DRAGONS).map((d) => d.name).join(', ') : `${t.label}\nAll layers: ${n.done} of ${n.total}`;
    li.onclick = () => {
      state.enabled[k] = !state.enabled[k];
      // (a kind switched on after None: the pins show again)
      if (state.enabled[k] && state.enabled.pinned === false) { state.enabled.pinned = true; pinsChanged(); return; }
      savePrefs(); renderFilters(); dragonLookUI(); draw();
    };
    // Hovering an entry shows that kind alone on the map, and its name and count below the grid.
    li.onmouseenter = () => { state.solo = k; $('legname').textContent = li.dataset.full; draw(); };
    li.onmouseleave = () => { if (state.solo === k) { state.solo = null; draw(); } $('legname').textContent = 'Tap to show or hide; hover for the name.'; };
    ul.appendChild(li);
  }
  const now = presetNow();
  for (const b of document.querySelectorAll('#presets button')) b.classList.toggle('on', b.dataset.k === now);
}

function hms(sec) {
  const h = Math.floor(sec / 3600), m = Math.floor(sec / 60) % 60;
  return `${h}h ${String(m).padStart(2, '0')}m`;
}

function renderStats(st) {
  const c = st.counts;
  const frac = (a, b) => `<span class="${a === b ? 'full' : ''}">${a} / ${b}</span>`;
  const pair = (k) => (c[k] ? frac(c[k][1], c[k][0]) : '—');
  const rows = [
    ['Shrines', pair('shrine')],
    ['Lightroots', pair('lightroot')],
    ['Skyview Towers', pair('tower')],
    ['Korok seeds', frac(st.korok_seeds[0], st.korok_seeds[1])],
    ['Bubbul gems', pair('bubbul')],
    ['Caves', pair('cave')],
    ['Wells', pair('well')],
    ['Chasms', pair('chasm')],
    ['Addison signs', pair('addison')],
    ['Treasure chests', pair('chest')],
    ['Places visited', frac(st.places[0], st.places[1])],
    ['Compendium', st.compendium ? frac(st.compendium[0], st.compendium[1]) : '—'],
    // Both of the save's play time counters (server.py PLAYTIME, PLAYTIME_TOTAL): the game shows neither.
    ['Play time', st.playtime != null ? hms(st.playtime) : '—'],
    ['Total play time', st.playtime_total != null ? hms(st.playtime_total) : '—'],
    ['Heart containers', `${st.max_hearts}`],
    ['Stamina vessels', `${st.stamina}`],
    ['Rupees', st.rupees != null ? st.rupees.toLocaleString() : '—'],
  ];
  $('stats').innerHTML = rows.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('');
}
$('statsmore').onclick = () => { const short = $('stats').classList.toggle('short'); $('statsmore').textContent = short ? 'Show all' : 'Show fewer'; };

// The save shown is always the one the game plays (server.py played_check), or the newest without the game: there
// is no slot to pick (asked 2026-11-10). The header says which, and when the slot is only the app's guess (how:
// savestate.pick_slot's 'guess', the Status tab's row "The save the game plays" says more).
function renderSlots(slots, current, played, how) {
  const when = slots.find((s) => s.slot === current);
  const guess = played && how === 'guess';
  $('saveinfo').textContent = `Slot ${current} · ${played ? (guess ? 'in the game (a guess)' : 'in the game') : 'newest save'}` +
    (when ? ` · saved ${new Date(when.mtime * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}` : '');
  $('saveinfo').title = guess ? 'The game has not told the app for sure which save it plays (the Status tab\'s row "The save the game plays" says why): the next save or load in the game settles it'
    : played ? 'The save the running game loaded or last wrote' : 'The game is not running (or its save is not found yet): the newest save';
}
