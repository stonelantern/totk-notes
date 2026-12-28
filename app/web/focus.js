// Pinned icons: any icon, or a whole kind of them from the legend (all, or only the ones not yet collected), marked
// with the turning, pulsing beam ring the game's map puts around a quest it points out (the quest part's P_Effect_00
// with its Loop animation). While anything is pinned the map shows only the pinned icons and a few that help find
// your way (Skyview Towers, towns and stables, the region names, Link, your stamps and pins), unless "Show all" is on.
// Kept in the browser between runs. Compendium entries' places are pinned too (Pin nearest / Pin all on an entry's
// card): focus.entries holds {actor: 'all' or [place numbers]}, made into markers by notes.js updateQuestMarkers.
'use strict';

const focus = (() => {
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('totknotes.focus') || '{}'); } catch (e) { /* none */ }
  return { icons: new Set(saved.icons || []), kinds: saved.kinds || {}, entries: saved.entries || {}, showAll: !!saved.showAll,
           still: !!saved.still, ping: !!saved.ping, route: !!saved.route, foot: !!saved.foot };
})();
// Kept on the map while something is pinned, to find your way by.
// Shrines stay too (asked 2026-11-09): they are the fast-travel points next to whatever is pinned.
const FOCUS_KEEP = new Set(['tower', 'shrine', 'medallion', 'stamp', 'pin', 'quest']);
const FOCUS_KEEP_PLACES = new Set(['towns']);

function saveFocus() {
  try {
    localStorage.setItem('totknotes.focus', JSON.stringify({ icons: [...focus.icons], kinds: focus.kinds, entries: focus.entries,
                                                             showAll: focus.showAll, still: focus.still, ping: focus.ping, route: focus.route, foot: focus.foot }));
  } catch (e) { /* not kept */ }
}

function markerKey(m) {
  if (m.vid) return `voice|${m.vid}`;              // (two voice memories are told at one place, in the throne room)
  return `${m.type}|${m.layer}|${Math.round(m.pos[0])}|${Math.round(m.pos[2])}`;
}

// The legend kind a marker is shown under.
function kindOf(m) {
  if (m.type !== 'location') return m.type;
  const pi = placeIcon(m);
  return pi ? pi.group : 'location';
}

// Nothing counts as pinned while the Legend's None hides the pins (state.enabled.pinned, panel.js presets).
function focusActive() {
  if (state.enabled.pinned === false) return false;
  return focus.icons.size > 0 || Object.keys(focus.kinds).length > 0 || Object.keys(focus.entries).length > 0;
}

function isFocused(m, done) {
  if (m.type === 'entrypin') return true;          // there only while pinned
  if (focus.icons.has(markerKey(m))) return true;
  const mode = focus.kinds[kindOf(m)];
  return mode === 'all' || (mode === 'todo' && !done);
}

// For visibleMarkers (markers.js): whether a marker stays while something is pinned.
function focusKeeps(m, done) {
  if (!focusActive() || focus.showAll) return true;
  if (isFocused(m, done)) return true;
  if (FOCUS_KEEP.has(m.type)) return true;
  return m.type === 'location' && FOCUS_KEEP_PLACES.has(kindOf(m));
}

// The rings, under the icons they surround: the quest icon's beam ring (PaMapIconChallenge_00's P_Effect_00) with
// its Loop, as the game's map shows it round the quest it points to: every 40 frames it starts at the icon's size,
// grows to 2.8 times by frame 10 and 3.2 by frame 30, shown fully to frame 20 and gone by 30, its two beams turning
// opposite ways. At the quest icon's own size (44 here) for a quest, in proportion for larger or smaller icons.
const FOCUS_PART = 'PaMapIconChallenge_00';
let focusHide = null;
// Also round the icons of the nearest-to-find row under the mouse (nearby.js nearHovered), on the layer shown.
function drawFocus(time) {
  if (!PARTS || !PARTS[FOCUS_PART]) return;
  if (!focusHide) focusHide = PARTS[FOCUS_PART].layers.map((l) => l.name).filter((n) => n !== 'P_Effect_00');
  // The ring's look made once per size and animation frame (mapgl.js partLayers' key) and only placed for each icon:
  // made again for every ring, 580 pinned icons took a frame from 3 ms to 15 (2026-11-06). Rings off the screen
  // (3.2 times the icon at their largest) are skipped.
  const opts = { frames: { In: 4, IsCurrentLayer: 1 }, time, hide: focusHide };
  // "Still rings" (the chip's option): the pins' rings held at frame 10 of the loop, where the ring is shown fully, so
  // nothing on the map animates because of them. The ring of a hovered row keeps turning.
  const still = { ...opts, time: 10 / UI_FPS };
  const gl = ctx === overlay.getContext('2d');
  const w = mapView.w, h = mapView.h;
  const ring = (m, o) => {
    // (a voice memory being told has its voice's ring instead, voice.js drawVoiceTold: this one opened and went within that one's
    // disc, and the two read as one tangle)
    if (m.vid && vring.told.has(m.vid)) return;
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    const s = iconSize(m.type) * 1.7;
    if (x < -s || y < -s || x > w + s || y > h + s) return;
    const px = iconSize(m.type) / TYPES.quest.size;
    if (gl) drawPartGL(FOCUS_PART, x, y, px, o, 'focusring');
    else drawPart(FOCUS_PART, x, y, px, o);
  };
  if (focusActive()) {
    // A held ring must not ask for 30 redraws a second (frameAnimated, frames.js), so the flag is put back after.
    const was = frameAnimated;
    for (const [m, done] of visibleMarkers()) if (isFocused(m, done)) ring(m, focus.still ? still : opts);
    if (focus.still) frameAnimated = was;
  }
  if (typeof nearHovered === 'function') for (const m of nearHovered()) if (m.layer === state.layer) ring(m, opts);
}
// The WebGL frame calls this name.
const drawFocusGL = drawFocus;

// ---- the farming route (the chip's "Route"): the pinned icons on the layer shown, in an order that keeps the walk
// short. Nearest-first from Link (else the map's centre), then 2-opt (reversing a stretch while that shortens the
// way); straight-line distance on the map, which ignores climbs. Solved again only when the pins or the start move
// (the start is rounded to 25 m), drawn as a numbered line on the 2D overlay.
function routeOrder(pts, start) {
  const n = pts.length, d = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const left = pts.map((_, i) => i), order = [];
  let cur = start;
  while (left.length) {
    let bi = 0, bd = Infinity;
    for (let k = 0; k < left.length; k++) { const v = d(cur, pts[left[k]]); if (v < bd) { bd = v; bi = k; } }
    order.push(left.splice(bi, 1)[0]);
    cur = pts[order[order.length - 1]];
  }
  // 2-opt on the open path start -> order[0] -> ... -> order[n-1]; capped so a huge pin set cannot stall a frame.
  const P = (i) => (i < 0 ? start : pts[order[i]]);
  let improved = true, rounds = 0;
  while (improved && rounds++ < 30 && n <= 400) {
    improved = false;
    for (let i = 0; i < n - 1; i++) {
      for (let j = i + 1; j < n; j++) {
        const before = d(P(i - 1), P(i)) + (j + 1 < n ? d(P(j), P(j + 1)) : 0);
        const after = d(P(i - 1), P(j)) + (j + 1 < n ? d(P(i), P(j + 1)) : 0);
        if (after < before - 1e-6) {
          for (let a = i, b = j; a < b; a++, b--) [order[a], order[b]] = [order[b], order[a]];
          improved = true;
        }
      }
    }
  }
  let total = 0, prev = start;
  for (const i of order) { total += d(prev, pts[i]); prev = pts[i]; }
  return { order, total };
}

// ---- keeping the route up to date. The ORDER is a plan that stays put while Link walks (so the numbers do not jump);
// it is made again only when a stop is added, the layer or the stamina changes, or Link is off it (a warp, or more than
// OFF_ROUTE units from every leg). A stop taken away (collected, or Link stood on it) just leaves the plan. Every
// frame only the first leg is drawn afresh from where Link is now; on foot it is searched again every 2 s once he has
// moved 50 units. "Collected" is known to the app only from the game's saves (a pickup leaves the route when the game
// saves), so a stop Link has stood within VISITED units of this session is dropped at once too (kept until the app is
// restarted; the pin stays on the map). But for a voice memory: the app itself finds it, some within 7 units only, and it
// leaves the route then (with the sensor off nothing finds it, and it goes as the others do).
const OFF_ROUTE = 300, VISITED = 15;
const routeStoodOn = (m, link) => !(m.type === 'voice' && voice.on) && Math.hypot(m.pos[0] - link[0], m.pos[2] - link[1]) < VISITED;
const routePlan = { solveKey: '', start: null, order: [], keys: new Set(), full: [] };
const routeAnchor = {};                // layer -> where Link last was on it (the start while he is elsewhere)
const routeVisited = new Set();

// The on-foot part (route.js) for the first FOOT.maxStops stops of the plan, worked out in the background and drawn when
// ready. The result stays shown until a better one lands; a search still running when the layer or stamina changes, or
// Route / On foot is unticked, is cancelled.
const footState = { later: 0, lk: '', res: null, stops: null, keys: null, token: null, busy: false, startedAt: 0, failed: '',
                    first: null, ver: -1, firstToken: null, firstBusy: false, firstAt: 0, firstPos: null };
function footCancel() {
  for (const k of ['token', 'firstToken']) if (footState[k]) { footState[k].cancel = true; footState[k] = null; }
  footState.busy = footState.firstBusy = false;
}
function footReset() { footCancel(); Object.assign(footState, { res: null, stops: null, keys: null, failed: '', first: null }); }

// Returns {res, stops, first} when a route is ready, {failed: true} when the stops are too far apart, else null.
function footFor(head, startPos, link) {
  const lk = `${state.layer}|${state.stats ? state.stats.stamina : 3}`;
  if (footState.lk !== lk) { footReset(); footState.lk = lk; }
  const hk = head.map(markerKey), hs = hk.slice().sort().join(';'), now = performance.now();
  const wheels = (state.stats && state.stats.stamina) || 1;
  const ver = routePlan.version || 0;
  if ((!footState.res || footState.ver !== ver || hk.some((k) => !footState.keys.has(k))) && footState.failed !== hs + '|' + ver) {
    if (!footState.busy && now - footState.startedAt > 400) {
      footState.busy = true; footState.startedAt = now; footState.ver = ver;
      const token = { cancel: false }, mk = head.slice();
      footState.token = token;
      footRoute(state.layer, mk, startPos, wheels, token).then((res) => {
        if (token.cancel) return;
        footState.busy = false; footState.token = null;
        if (res) { footState.res = res; footState.stops = mk; footState.keys = new Set(mk.map(markerKey)); footState.failed = ''; footState.first = null; }
        else footState.failed = hs + '|' + ver;
        draw();
      }, () => { if (!token.cancel) { footState.busy = false; footState.failed = hs + '|' + ver; draw(); } });
    } else if (!footState.busy && !footState.later) {
      // One redraw for when the hold-off ends (before, every frame drawn meanwhile set another timer, each a redraw).
      footState.later = setTimeout(() => { footState.later = 0; draw(); }, Math.max(50, 400 - (now - footState.startedAt)) + 50);
    }
  }
  if (footState.res) {
    // The first leg again from where Link is now (every 2 s, once he has moved 50 units).
    const r = footState.res, remaining = new Set(hk);
    const firstIdx = r.order.find((i) => remaining.has(markerKey(footState.stops[i])));
    if (link && firstIdx !== undefined && !footState.firstBusy) {
      const target = footState.stops[firstIdx], tk = markerKey(target);
      const stale = !footState.first || footState.first.key !== tk ||
        (footState.firstPos && Math.hypot(link[0] - footState.firstPos[0], link[1] - footState.firstPos[1]) > 50);
      if (stale && now - footState.firstAt > 2000) {
        footState.firstBusy = true; footState.firstAt = now; footState.firstPos = link.slice();
        const token = { cancel: false };
        footState.firstToken = token;
        footRoute(state.layer, [target], link, wheels, token).then((one) => {
          if (token.cancel) return;
          footState.firstBusy = false; footState.firstToken = null;
          if (one) footState.first = { key: tk, leg: one.legs[0] };
          draw();
        }, () => { if (!token.cancel) { footState.firstBusy = false; draw(); } });
      }
    }
    return { res: r, stops: footState.stops, first: footState.first };
  }
  return footState.failed === hs + '|' + ver ? { failed: true } : null;
}

function drawRoute() {
  if (!focus.route || !focusActive() || state.hideIcons || state.solo) { footCancel(); return; }
  const layer = state.layer, live = state.live && layerOf(state.live) === layer;
  const link = live ? [state.live[0], state.live[2]] : null;
  if (link) routeAnchor[layer] = link;
  // The stops still to do: pinned, not collected (the save) and not stood on (this session).
  const marks = []; let doneN = 0;
  for (const [m, done] of visibleMarkers()) {
    if (!isFocused(m, done) || otherLayer(m)) continue;          // (the stops on this layer only)
    const k = markerKey(m);
    if (link && !done && routeStoodOn(m, link)) routeVisited.add(k);
    if (done || routeVisited.has(k)) doneN++; else marks.push(m);
  }
  const lab = document.querySelector('#focuschip label[data-route]');
  const note = (t) => {
    if (!lab) return;
    lab.title = t + (doneN ? ` ${doneN} pinned stop${doneN > 1 ? 's' : ''} already done ${doneN > 1 ? 'are' : 'is'} left out.` : '') +
      ' A collected stop leaves the route when the game saves (or when you have stood on it).';
  };
  if (!marks.length) { note('Nothing left to visit.'); return; }
  // The plan: made again only when something new makes the old one wrong.
  const keys = marks.map(markerKey), have = routePlan.keys;
  const solveKey = `${layer}|${state.stats ? state.stats.stamina : 3}`;
  let need = routePlan.solveKey !== solveKey || keys.some((k) => !have.has(k));
  if (!need && link && routePlan.full.length) {
    let best = Infinity;
    const f = routePlan.full;
    for (let k = 0; k + 1 < f.length && best > OFF_ROUTE; k++) {
      const [ax, az] = f[k], dx = f[k + 1][0] - ax, dz = f[k + 1][1] - az, l2 = dx * dx + dz * dz || 1;
      const t = Math.max(0, Math.min(1, ((link[0] - ax) * dx + (link[1] - az) * dz) / l2));
      best = Math.min(best, Math.hypot(link[0] - ax - t * dx, link[1] - az - t * dz));
    }
    if (best > OFF_ROUTE) need = true;                 // a warp, or well off the way
  }
  if (need) {
    const start = link || routeAnchor[layer] || [state.cx, state.cz];
    const pts = marks.map((m) => [m.pos[0], m.pos[2]]), o = routeOrder(pts, start);
    routePlan.solveKey = solveKey; routePlan.start = start;
    routePlan.order = o.order.map((i) => marks[i]);
    routePlan.keys = new Set(keys);
    routePlan.full = [start, ...o.order.map((i) => pts[i])];
    routePlan.total = o.total;
    routePlan.version = (routePlan.version || 0) + 1;       // the foot route follows a new plan too
  } else {
    const live = new Set(keys);
    routePlan.order = routePlan.order.filter((m) => live.has(markerKey(m)));
  }
  const order = routePlan.order, pts = order.map((m) => [m.pos[0], m.pos[2]]);
  const from = link || routePlan.start;
  const onFoot = focus.foot && layer !== 'sky';
  const headN = Math.min(order.length, FOOT.maxStops);
  const foot = onFoot ? footFor(order.slice(0, headN), from, link) : (footCancel(), null);
  const ready = foot && foot.res ? foot : null;
  ctx.save();
  ctx.lineJoin = 'round';
  const strokeLine = (line, gap) => {
    ctx.beginPath();
    line.forEach(([px, pz], k) => { const [x, y] = toScreen(px, pz); if (k) ctx.lineTo(x, y); else ctx.moveTo(x, y); });
    ctx.strokeStyle = 'rgba(0, 0, 0, .55)'; ctx.lineWidth = 5; ctx.setLineDash([]); ctx.stroke();
    ctx.strokeStyle = gap ? 'rgba(255, 140, 110, .95)' : 'rgba(255, 228, 138, .95)'; ctx.lineWidth = 2.5; ctx.setLineDash([9, 6]); ctx.stroke();
  };
  let seq;                                             // the stops in the order shown, as [x, z]
  if (ready) {
    const r = ready.res, remaining = new Set(order.slice(0, headN).map(markerKey));
    let ord = r.order.slice(), legs = r.legs.slice();
    while (ord.length && !remaining.has(markerKey(ready.stops[ord[0]]))) { ord.shift(); legs.shift(); }   // reached or collected
    if (legs.length && ready.first && ord.length && ready.first.key === markerKey(ready.stops[ord[0]])) legs[0] = ready.first.leg;
    else if (legs.length && link) legs[0] = { ...legs[0], pts: [link, ...legs[0].pts] };
    for (const leg of legs) strokeLine(leg.pts, leg.gap);
    seq = ord.filter((i) => remaining.has(markerKey(ready.stops[i]))).map((i) => [ready.stops[i].pos[0], ready.stops[i].pos[2]]);
    const tail = pts.slice(headN);
    if (tail.length && seq.length) strokeLine([seq[seq.length - 1], ...tail], false);
    seq = seq.concat(tail);
  } else {
    seq = pts;
    strokeLine([from, ...seq], false);
  }
  ctx.setLineDash([]);
  ctx.font = 'bold 11px sans-serif'; ctx.textAlign = 'center'; ctx.textBaseline = 'middle';
  seq.forEach((pt, k) => {
    if (seq.length > 60 && k % 5 && k !== seq.length - 1) return;       // keep a long route readable
    const [sx, sy] = toScreen(pt[0], pt[1]);
    ctx.beginPath(); ctx.arc(sx + 12, sy - 12, 8, 0, Math.PI * 2);
    ctx.fillStyle = 'rgba(40, 30, 10, .9)'; ctx.fill();
    ctx.strokeStyle = 'rgba(255, 228, 138, .95)'; ctx.lineWidth = 1.5; ctx.stroke();
    ctx.fillStyle = '#ffeaa0'; ctx.fillText(String(k + 1), sx + 12, sy - 11.5);
  });
  ctx.restore();
  // The length goes in the chip's Route label tooltip (kept off the map to stay uncluttered).
  const len = routePlan.total >= 1000 ? (routePlan.total / 1000).toFixed(1) + ' km' : Math.round(routePlan.total) + ' m';
  const mins = (t) => `${Math.floor(t / 60)} min ${Math.round(t % 60)} s`;
  const where = link ? '' : routeAnchor[layer] ? ' Link is not on this layer: the route starts where he last was on it.' : ' Starting from where the map was when the route was made.';
  if (ready) {
    const r = ready.res;
    note(`${seq.length} stops left; ${headN} on foot: about ${mins(r.seconds)} walking` +
      (r.gaps ? `, plus ${r.gaps} leg${r.gaps > 1 ? 's' : ''} with no walking way found (red, straight)` : '') +
      (order.length > headN ? `; the other ${order.length - headN} stops are joined straight.` : '.') + where);
  } else {
    note((focus.foot && layer === 'sky' ? 'No walking route in the sky: straight route shown.'
      : foot && foot.failed ? 'These stops are too far apart to search on foot: straight route shown.'
      : focus.foot ? 'Working out the walk... (the straight route is shown meanwhile)'
      : `${order.length} stops, about ${len} from the start.`) + where);
  }
}

function togglePin(m) {
  const key = markerKey(m);
  if (focus.icons.has(key)) focus.icons.delete(key); else focus.icons.add(key);
  focusChanged();
}

// ---- a note of your own on an icon (Map Genie's custom notes; PLANNED.md "notes on pins"): a short text kept by the
// icon's key (noteKey) under totknotes.pinnotes, shown in the icon's tooltip (input.js hoverAt) and its Nearest row
// (nearby.js). Written from the right-click box (stamps.js); writing one does not pin the icon (the player,
// 2026-11-30: a note is not a pin). It goes when its text is emptied. The game's own placed icons take one, and the
// player's stamps and pins on the game's map: a stamp's or pin's note is kept by its kind, symbol or colour and place,
// and goes when that mark is taken off the map (pruneMarkNotes). The other kinds the app makes from the save or the
// live game (the horse, a medallion, a quest's step, R.I.P., the last location, a Compendium place) move or go on
// their own, and their notes would be left behind.
const PIN_NOTE_MAX = 200;
const NOTE_NOT_KINDS = new Set(['quest', 'questall', 'rip', 'lastloc', 'medallion', 'horse', 'entrypin']);
// A note's key: an icon's markerKey; a stamp's or pin's also says which symbol or colour it is, so that another mark
// put at the same place does not take its note.
function noteKey(m) {
  if (m.type === 'stamp') return `stamp|${m.stamp}|${m.layer}|${Math.round(m.pos[0])}|${Math.round(m.pos[2])}`;
  if (m.type === 'pin') return `pin|${m.pin}|${m.layer}|${Math.round(m.pos[0])}|${Math.round(m.pos[2])}`;
  return markerKey(m);
}
const pinNotes = (() => {
  try { const v = JSON.parse(localStorage.getItem('totknotes.pinnotes') || '{}'); return v && typeof v === 'object' && !Array.isArray(v) ? v : {}; } catch (e) { return {}; }
})();
function noteAllowed(m) {
  return !!m && !NOTE_NOT_KINDS.has(m.type) && !!TYPES[m.type] && !TYPES[m.type].live && !TYPES[m.type].path;
}
function pinNote(m, key) {
  if (!noteAllowed(m)) return '';
  const t = pinNotes[MARK_KINDS.has(m.type) || !key ? noteKey(m) : key];
  return typeof t === 'string' ? t : '';
}
function setPinNote(m, text) {
  if (!noteAllowed(m)) return;
  // (cut by characters, not UTF-16 units, so an emoji at the end is not split in half)
  const key = noteKey(m), t = Array.from(String(text || '').replace(/\s+/g, ' ').trim()).slice(0, PIN_NOTE_MAX).join('').trim();
  if (t) pinNotes[key] = t; else delete pinNotes[key];
  saveNotes();
  draw();
  pinNotesShown();
}
function saveNotes() {
  try { localStorage.setItem('totknotes.pinnotes', JSON.stringify(pinNotes)); } catch (e) { /* not kept */ }
}
// The stamps' and pins' notes go with their marks (stamps.js applyMarks gives every live reading: one a second, and one
// at once when the game changes its marks). Judged
// only on live readings (the save's copy is not the game's map now, and the pins have none), when one mark went and
// nothing else changed but perhaps one put elsewhere (a pin moved: its note goes too), as the game removes marks one at
// a time, and only once the mark has stayed gone for MARK_GONE_READS readings in a row with Link in the world and no
// save loaded meanwhile (the reading's `loaded`: the server's play time jump, livedata.py): loading another save, a
// loading screen or a reading caught half way changes the marks without any being removed (audit 2026-11-30: a save
// with one noted stamp, then one with none, looked like that stamp removed). A note whose mark is not on the map when
// the app opens stays: nothing says it was removed.
const MARK_KINDS = new Set(['stamp', 'pin']);
const MARK_GONE_READS = 3;
let marksBefore = null;            // {keys, loaded} of the last live reading taken as the map's, or null
let markGone = null;               // {key, reads}: a mark seen going, not yet confirmed
function markKeys(stamps, pins) {
  return new Set([...(stamps || []).map((s) => noteKey({ type: 'stamp', stamp: s.symbol, layer: s.layer, pos: [s.pos[0], 0, s.pos[1]] })),
                  ...(pins || []).map((p) => noteKey({ type: 'pin', pin: p.colour, layer: p.layer, pos: [p.pos[0], p.y, p.pos[1]] }))]);
}
function pruneMarkNotes(stamps, pins, loaded, inWorld) {
  const now = markKeys(stamps, pins), before = marksBefore;
  // (Link not in the world, or a save loaded since: the next readings start afresh)
  if (!inWorld || (before && before.loaded !== loaded)) { marksLost(); marksBefore = { keys: now, loaded }; return; }
  if (markGone) {
    // (the mark back, or anything else changed: not a removal)
    if (now.has(markGone.key) || now.size !== before.keys.size) { markGone = null; marksBefore = { keys: now, loaded }; return; }
    if (++markGone.reads < MARK_GONE_READS) return;
    const key = markGone.key;
    markGone = null;
    marksBefore = { keys: now, loaded };
    forgetMark(key, now);
    return;
  }
  if (before) {
    const gone = [...before.keys].filter((k) => !now.has(k)), added = [...now].filter((k) => !before.keys.has(k));
    if (gone.length === 1 && added.length <= 1 && (gone[0] in pinNotes || focus.icons.has(markPinKey(gone[0])))) {
      markGone = { key: gone[0], reads: 1 };
      marksBefore = { keys: now, loaded };
      return;
    }
  }
  marksBefore = { keys: now, loaded };
}
// A stamp or pin taken off the game's map (key: its noteKey; marks: the noteKeys of those still on it): its note goes,
// and so does pinning it (the player, 2026-11-30: Route on a stamp, then Remove, left the map pinned to nothing),
// unless another of the player's marks lies at that place (pinning goes by markerKey, which names no symbol).
function markPinKey(key) {
  const p = key.split('|');
  return [p[0], ...p.slice(2)].join('|');
}
function forgetMark(key, marks) {
  if (key in pinNotes) {
    delete pinNotes[key];
    saveNotes();
    pinNotesShown();
  }
  const pk = markPinKey(key);
  if (focus.icons.has(pk) && ![...marks].some((k) => markPinKey(k) === pk)) {
    focus.icons.delete(pk);
    focusChanged();
  }
}
// (no live reading: the next one starts afresh, as the game may have changed meanwhile)
function marksLost() { marksBefore = null; markGone = null; }
// The Nearest rows are made again at once (else they show the old note until the next live reading).
function pinNotesShown() {
  if (typeof onLive === 'function' && typeof nearbyAt !== 'undefined') { nearbyAt = 0; onLive(); }
}
// A note written in the app's other window.
addEventListener('storage', (e) => {
  if (e.key !== 'totknotes.pinnotes') return;
  let v = {};
  try { v = JSON.parse(e.newValue || '{}'); } catch (err) { return; }
  if (!v || typeof v !== 'object' || Array.isArray(v)) return;      // not a set of notes: this window's kept
  for (const k of Object.keys(pinNotes)) delete pinNotes[k];
  for (const [k, t] of Object.entries(v)) if (typeof t === 'string') pinNotes[k] = t;
  draw();
  pinNotesShown();
});

function pinKind(kind, mode) {
  if (mode) focus.kinds[kind] = mode; else delete focus.kinds[kind];
  // A kind's markers pinned one by one go with it.
  if (!mode) for (const key of [...focus.icons]) if (key.startsWith(`${kind}|`)) focus.icons.delete(key);
  focusChanged();
}

// How much is pinned, to tell a pin added from one taken away (focusChanged): icons, kinds, and each entry's places
// (all of an entry counting as more than any list of them).
function pinCount() {
  return focus.icons.size + Object.keys(focus.kinds).length
    + Object.values(focus.entries).reduce((n, w) => n + (w === 'all' ? 1e6 : w.length), 0);
}
let pinsSeen = pinCount();
function focusChanged() {
  // Pinning asks to see it: the pins the Legend's None hid show again (panel.js presets); unpinning does not.
  const n = pinCount(), added = n > pinsSeen;
  pinsSeen = n;
  if (state.enabled.pinned === false && added) {
    state.enabled.pinned = true;
    savePrefs();
    if (typeof renderFilters === 'function') renderFilters();
  }
  if (typeof pinZoom !== 'undefined') pinZoom.off = false;
  if (typeof updateEntryPins === 'function') updateEntryPins();
  saveFocus();
  renderFocusChip();
  if (typeof labelLayout !== 'undefined') labelLayout.key = '';
  draw();
}

// The chip above the map while something is pinned: one line with what is pinned, Options and Unpin all; the
// switches are in a small panel that Options opens under it (and a click elsewhere closes).
let chipOpen = false;
addEventListener('mousedown', (e) => {
  const chip = $('focuschip');
  if (chipOpen && chip && !chip.contains(e.target)) { chipOpen = false; renderFocusChip(); }
});
function renderFocusChip() {
  let chip = $('focuschip');
  if (!chip) {
    chip = document.createElement('div');
    chip.id = 'focuschip';
    document.body.appendChild(chip);
  }
  chip.hidden = !focusActive();
  if (chip.hidden) return;
  const kinds = Object.entries(focus.kinds).map(([k, mode]) =>
    `${escapeHtml((TYPES[k] && TYPES[k].label) || k)}${mode === 'todo' ? ' (not collected)' : ''}`);
  const entries = Object.entries(focus.entries).map(([actor, which]) =>
    `${escapeHtml(typeof entryName === 'function' ? entryName(actor) : actor)} (${which === 'all' ? 'all' : which.length})`);
  const what = [...kinds, ...entries, ...(focus.icons.size ? [`${focus.icons.size} icon${focus.icons.size > 1 ? 's' : ''}`] : [])];
  // The compact window has room for one name: the first, and how many more.
  const small = document.body.classList.contains('compact');
  const text = small && what.length > 1 ? `${what[0]} +${what.length - 1}` : what.join(', ');
  const on = [focus.showAll, focus.still, focus.ping, focus.route, focus.foot].filter(Boolean).length;
  chip.innerHTML = `<span class="what" title="Pinned: ${what.join(', ')}"><small>Pinned</small>${text}</span>
    <button class="optbtn${chipOpen ? ' on' : ''}" title="Show all icons, Still rings, Ping near, Route, On foot">Options${on ? ` (${on})` : ''}</button>
    <button class="unpin">Unpin all</button>
    <div class="opts" ${chipOpen ? '' : 'hidden'}>
    <label title="Keep every other icon on the map too"><input type="checkbox" ${focus.showAll ? 'checked' : ''}> Show all icons</label>
    <label title="Hold the pins' rings still instead of turning and pulsing"><input type="checkbox" ${focus.still ? 'checked' : ''}> Still rings</label>
    <label title="A soft ping when Link comes within 40 m of a pinned icon, and a falling one when he leaves it (90 m)"><input type="checkbox" ${focus.ping ? 'checked' : ''}> Ping near</label>
    <label data-route title="Draw the shortest order to visit the pinned icons on this layer, from Link"><input type="checkbox" ${focus.route ? 'checked' : ''}> Route</label>
    <label title="Route on foot: climbs and stamina count, so it may go round a mountain (speeds and stamina measured on the game; ground and cliffs from the game's map, not currents, devices or items)"><input type="checkbox" ${focus.foot ? 'checked' : ''}> On foot</label>
    </div>`;
  chip.querySelector('.optbtn').onclick = () => { chipOpen = !chipOpen; renderFocusChip(); };
  const boxes = chip.querySelectorAll('input');
  boxes[3].onchange = (e) => { focus.route = e.target.checked; saveFocus(); renderFocusChip(); draw(); };
  boxes[4].onchange = (e) => { focus.foot = e.target.checked; saveFocus(); renderFocusChip(); draw(); };
  boxes[0].onchange = (e) => { focus.showAll = e.target.checked; focusChanged(); };
  boxes[1].onchange = (e) => { focus.still = e.target.checked; focusChanged(); };
  boxes[2].onchange = (e) => { focus.ping = e.target.checked; pingSound(true); focusChanged(); };
  chip.querySelector('.unpin').onclick = () => { chipOpen = false; focus.icons.clear(); focus.kinds = {}; focus.entries = {}; focusChanged(); };
}
renderFocusChip();

// Pins made or taken away in the app's other window (the main one or the compact one).
addEventListener('storage', (e) => {
  if (e.key !== 'totknotes.focus') return;
  let saved = {};
  try { saved = JSON.parse(e.newValue || '{}'); } catch (err) { /* none */ }
  focus.icons = new Set(saved.icons || []);
  focus.kinds = saved.kinds || {};
  focus.entries = saved.entries || {};
  focus.showAll = !!saved.showAll;
  focus.still = !!saved.still;
  focus.ping = !!saved.ping;
  focus.route = !!saved.route;
  focus.foot = !!saved.foot;
  pinsSeen = pinCount();           // (that window showed the pins again itself if it pinned something: types2)
  if (typeof updateEntryPins === 'function') updateEntryPins();
  renderFocusChip();
  if (typeof labelLayout !== 'undefined') labelLayout.key = '';
  if (typeof renderFilters === 'function') renderFilters();
  draw();
});

// A small menu at the mouse.
function popMenu(sx, sy, title, items) {
  let menu = $('popmenu');
  if (!menu) {
    menu = document.createElement('div');
    menu.id = 'popmenu';
    document.body.appendChild(menu);
    addEventListener('mousedown', (e) => { if (!menu.contains(e.target)) menu.hidden = true; });
    addEventListener('keydown', (e) => { if (e.key === 'Escape') menu.hidden = true; });
  }
  menu.innerHTML = `<div class="pmtitle">${escapeHtml(title)}</div>` +
    items.map((it, i) => `<button data-i="${i}">${escapeHtml(it[0])}</button>`).join('');
  menu.hidden = false;
  menu.style.left = `${Math.min(sx + 4, innerWidth - menu.offsetWidth - 8)}px`;
  menu.style.top = `${Math.min(sy + 4, innerHeight - menu.offsetHeight - 8)}px`;
  for (const b of menu.querySelectorAll('button')) b.onclick = () => { menu.hidden = true; items[+b.dataset.i][1](); };
}

// Right-clicking a legend entry: pin that kind.
$('filters').addEventListener('contextmenu', (e) => {
  const li = e.target.closest('li');
  if (!li) return;
  e.preventDefault();
  const kind = li.dataset.kind;
  if (!kind || !TYPES[kind] || TYPES[kind].live || TYPES[kind].path) return;
  const mode = focus.kinds[kind];
  const items = [['Pin all of them', () => pinKind(kind, 'all')], ['Pin the ones not collected', () => pinKind(kind, 'todo')]];
  if (mode) items.push(['Unpin them', () => pinKind(kind, null)]);
  popMenu(e.clientX, e.clientY, TYPES[kind].label, items);
});

// Compendium places pinned in an earlier run: made into markers once the Compendium is in (compendium.js).
if (Object.keys(focus.entries).length) updateEntryPins();
