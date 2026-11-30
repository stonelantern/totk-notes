// The dragons' live positions and their look (pictures or 3D models: dragon3d.js).
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- dragons

// The four dragons, as the game has them right now (read from its memory by the server), each as its Hyrule
// Compendium picture in a ring of its colour, with the rail it flies along (from the game's files) traced faintly.
// The game's own map does not show them. Read twice a second: they fly about 5 units a second.
const DRAGONS = {
  // ring: the rails' colour; glow: the picture's (the Light Dragon's ring is near white, which read as a white outline)
  Light:    { name: 'Light Dragon', ring: [240, 244, 255], glow: [255, 236, 160] },
  Fire:     { name: 'Dinraal', ring: [255, 110, 50], glow: [255, 110, 50] },
  Electric: { name: 'Farosh', ring: [250, 220, 60], glow: [250, 220, 60] },
  Ice:      { name: 'Naydra', ring: [120, 210, 255], glow: [120, 210, 255] },
};
const dragonState = { list: [], rails: null };

// The dragons the map shows. The game's map never shows them, and the only record the save keeps of the player having
// met one is its Hyrule Compendium entry (the save's names were searched for any other, 2026-11-09): so without "Show
// undiscovered" a dragon is on the map once it is in the Compendium (state.dragonBook: the entry's number by kind).
function dragonKnown(d) {
  if (state.showUndiscovered) return true;
  const i = (state.dragonBook || {})[d.kind];
  return i != null && (state.compendium || '')[i] > '0';
}
function shownDragons() {
  return dragonState.list.filter(dragonKnown);
}

function dragonCount() {
  const n = shownDragons().length;
  return { here: 0, hereDone: 0, total: n, done: n, text: n ? `${n} flying` : '—' };
}

async function pollDragons() {
  if (state.enabled.dragon) {
    try {
      if (!dragonState.rails) dragonState.rails = await getJSON('/api/dragons/rails');
      const before = dragonState.list.length, was = dragonState.sig;
      dragonState.list = (await getJSON('/api/dragons')).dragons || [];
      // What the overlay draws of them besides the 3D models: their rails, chosen by where each dragon is (drawDragons'
      // onRail) and on which layer; told by the layer and the 100-unit cell each is in.
      dragonState.sig = dragonState.list.map((d) => (d.pos ? `${d.kind}:${dragonOnLayer(d.pos)}:${Math.round(d.pos[0] / 100)},${Math.round(d.pos[2] / 100)}` : d.kind)).join();
      if (typeof Dragon3D !== 'undefined') Dragon3D.track(dragonState.list);
      if (before !== dragonState.list.length) renderFilters();
      // The map is drawn again for the dragons' pictures and the legend's count; the 3D dragons draw themselves
      // (dragonFrame), so with them the map is not redrawn twice a second for nothing.
      if (before !== dragonState.list.length || was !== dragonState.sig || dragonLook() !== '3d') draw();
    } catch (e) { /* server restarting */ }
  } else if (dragonState.list.length) {
    dragonState.list = [];
  }
  setTimeout(pollDragons, 500);
}

// How the dragons are drawn: their models live ('3d', the default), or the Compendium pictures, which are also what
// shows while the models load or where they cannot be drawn.
let dragonLookPref = (() => {
  try { return localStorage.getItem('totknotes.dragonlook') === 'pictures' ? 'pictures' : '3d'; } catch (e) { return '3d'; }
})();
function dragonLook() {
  if (dragonLookPref === 'pictures' || typeof Dragon3D === 'undefined' || !Dragon3D.ready) return 'pictures';
  return dragonLookPref;
}

function dragonLookUI() {
  const seg = $('dragonlook');
  seg.hidden = typeof Dragon3D === 'undefined' || !Dragon3D.ready || !state.enabled.dragon;
  for (const b of seg.querySelectorAll('button')) b.classList.toggle('on', b.dataset.look === dragonLook());
}
for (const b of document.querySelectorAll('#dragonlook button')) {
  b.onclick = () => {
    dragonLookPref = b.dataset.look;
    try { localStorage.setItem('totknotes.dragonlook', dragonLookPref); } catch (e) { /* not kept */ }
    dragonLookUI();
    draw();
  };
}

// The live models' overlay, drawn every frame while it is shown.
// The 3D dragons' own canvas: drawn again when the map's view moved (they must stay on the map as it pans), and else
// at the game's 30 frames a second (their animations are sampled at UI_FPS, dragonmodel.py), not at the display's
// rate, which drew every dragon 120 to 144 times a second on a fast monitor (audit 2026-11-17).
const dragonLast = { key: '', step: -1 };
function dragonFrame() {
  if (typeof Dragon3D !== 'undefined' && Dragon3D.ready) {
    const shown = shownDragons();
    const show = dragonLook() === '3d' && shown.length > 0 &&
      (state.solo ? state.solo === 'dragon' : state.enabled.dragon);
    const key = `${show}|${state.cx},${state.cz},${state.scale},${state.layer},${canvas.width}x${canvas.height}`;
    const step = Math.floor(performance.now() / 1000 * UI_FPS);
    if (key !== dragonLast.key || (show && step !== dragonLast.step)) {
      dragonLast.key = key;
      dragonLast.step = step;
      Dragon3D.drawLive(shown, show);
    }
  }
  requestAnimationFrame(dragonFrame);
}

// Surface and sky share the dragons above ground; the Depths show those flying through them.
function dragonOnLayer(pos) {
  return state.layer === 'depths' ? pos[1] < -150 : pos[1] >= -150;
}

const dragonSprites = new Map();
function dragonSprite(kind, s) {
  const key = `${kind}|${Math.round(s * 10)}`;
  if (dragonSprites.has(key)) return dragonSprites.get(key);
  const img = icon(`Dragon_${kind}`);
  if (!img) return null;
  const dpr = devicePixelRatio, half = Math.ceil(s / 2 + 14);
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(half * 2 * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, half * dpr, half * dpr);
  const [r, gr, b] = DRAGONS[kind].glow, rad = s / 2;
  // The glow (twice, for its strength), a thin dark edge, then the round picture (the soft glow look chosen from the options).
  g.shadowColor = `rgba(${r}, ${gr}, ${b}, .8)`;
  g.shadowBlur = 11;
  g.fillStyle = '#000';
  for (let i = 0; i < 2; i++) { g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.fill(); }
  g.shadowColor = 'transparent';
  g.fillStyle = 'rgba(0, 0, 0, .75)';
  g.beginPath(); g.arc(0, 0, rad + 1, 0, Math.PI * 2); g.fill();
  g.save();
  g.beginPath(); g.arc(0, 0, rad, 0, Math.PI * 2); g.clip();
  g.drawImage(img, -rad, -rad, s, s);
  g.restore();
  const sp = { c, half };
  dragonSprites.set(key, sp);
  return sp;
}

// The dragons' rails, drawn once per zoom, layer and set of rails into a picture of their own that each frame only
// places; drawn straight onto the map instead when zoomed in so far that the picture would be too large.
const railPicture = { key: '', c: null, x0: 0, z0: 0, pad: 4 };
// The dashes belong to the map, not the screen: their length is set in map units for the zoom's power of two (10 and
// 7 pixels at that zoom, up to 1.4 times that between two), so while Follow Link eases the zoom in and out the dashes
// stay on the same stretches of the rail instead of sliding along it (asked 2026-11-09).
function strokeRails(g, rails, at) {
  g.save();
  const k = state.scale / 2 ** Math.round(Math.log2(state.scale));
  g.setLineDash([10 * k, 7 * k]);
  g.lineCap = 'round';
  for (const [rail, ring] of rails) {
    const [r, gr, b] = ring;
    g.beginPath();
    rail.line.forEach((p, i) => { const [x, y] = at(p); if (i) g.lineTo(x, y); else g.moveTo(x, y); });
    if (rail.closed) g.closePath();
    // A dark edge under the colour, so the route reads on light ground (Gerudo's sand, Hebra's snow) as on dark.
    g.strokeStyle = 'rgba(20, 14, 0, .22)';
    g.lineWidth = 3.5;
    g.stroke();
    g.strokeStyle = `rgba(${r}, ${gr}, ${b}, .42)`;
    g.lineWidth = 1.6;
    g.stroke();
  }
  g.restore();
}

function drawDragons(w, h) {
  const list = shownDragons();
  if ((state.solo ? state.solo !== 'dragon' : !state.enabled.dragon) || !list.length) return;
  const k = iconScale(), s = TYPES.dragon.size * k;
  const rails = [];
  for (const d of list) {
    if (!dragonOnLayer(d.pos) || !dragonState.rails) continue;
    // The rail it is on (the Light Dragon has several, one at a time): found once per reading of the dragons. The one
    // the reading names (d.rail, the same the 3D body follows: dragon3d.js track), else the one nearest to it (the
    // line and the body were on two of the Light Dragon's rails where they come close, 2026-11-30).
    if (d.onRail === undefined) {
      const named = d.rail && dragonState.rails.find((r) => r.name === d.rail);
      d.onRail = named ? [named, 0] : dragonState.rails.filter((r) => r.kind === d.kind)
        .map((r) => [r, Math.min(...r.line.map((p) => Math.hypot(p[0] - d.pos[0], p[1] - d.pos[1], p[2] - d.pos[2])))])
        .sort((a, b) => a[1] - b[1])[0] || null;
    }
    if (d.onRail) rails.push([d.onRail[0], DRAGONS[d.kind].ring]);
  }
  if (rails.length) {
    const dpr = devicePixelRatio, pad = railPicture.pad;
    let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
    for (const [rail] of rails) for (const p of rail.line) {
      x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); z0 = Math.min(z0, p[2]); z1 = Math.max(z1, p[2]);
    }
    const pw = Math.ceil(((x1 - x0) * state.scale + 2 * pad) * dpr), ph = Math.ceil(((z1 - z0) * state.scale + 2 * pad) * dpr);
    if (pw <= 3072 && ph <= 3072) {
      const key = `${state.scale}|${dpr}|${rails.map(([r]) => dragonState.rails.indexOf(r)).join()}`;
      if (railPicture.key !== key) {
        const c = railPicture.c || (railPicture.c = document.createElement('canvas'));
        c.width = pw; c.height = ph;
        const g = c.getContext('2d');
        g.setTransform(dpr, 0, 0, dpr, 0, 0);
        strokeRails(g, rails, (p) => [(p[0] - x0) * state.scale + pad, (p[2] - z0) * state.scale + pad]);
        Object.assign(railPicture, { key, x0, z0 });
      }
      // Placed where the map is, to the fraction of a pixel. (Until 2026-11-13 it was put on whole device pixels:
      // the map under it moves by fractions while it follows a walking Link, so the lines stepped against it, up to
      // half a pixel either way, which showed as a jitter.)
      const [sx, sy] = toScreen(railPicture.x0, railPicture.z0);
      ctx.drawImage(railPicture.c, sx - pad, sy - pad, railPicture.c.width / dpr, railPicture.c.height / dpr);
    } else {
      strokeRails(ctx, rails, (p) => toScreen(p[0], p[2]));
    }
  }
  const look = dragonLook();
  if (look === '3d') return;          // the overlay draws them (dragonFrame)
  for (const d of list) {
    if (!dragonOnLayer(d.pos)) continue;
    const [x, y] = toScreen(d.pos[0], d.pos[2]);
    if (x < -s || y < -s || x > w + s || y > h + s) continue;
    const sp = dragonSprite(d.kind, s);
    if (sp) ctx.drawImage(sp.c, x - sp.half, y - sp.half, sp.half * 2, sp.half * 2);
  }
}
