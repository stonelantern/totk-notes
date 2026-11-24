// Skyview Tower regions on hover (PLANNED.md "Next features" 8): with Show undiscovered off, the mouse over a part of the
// map whose Skyview Tower is not activated yet outlines that tower's region and names the tower, with its distance from
// Link, in the tooltip. Nothing is drawn while the mouse is elsewhere (no lines kept on the map). The region is the
// game's own mask of the tower (UI/Map/MainFieldOpenMask, the ground's: tilestore.py open_masks, as the reveal plays it,
// mapgl.js), 135 pixels to a 1000-unit section and placed at its tiles' box; the outline is traced through the mask's
// own edge (alpha half way) with marching squares. On the sky layer the same region is outlined: a tower opens its
// region's surface and sky at once.
'use strict';

const AREA_PX = 135;                   // mask pixels per SECTION (tilestore.py open_masks: checked for all 15 towers)
const areaMasks = new Map();           // tower -> {ok, alpha, w, h, x0, z0, k, segs}
let areaHover = null;                  // {tower, marker} under the mouse, or null

// A tower's mask, read once (null while it is fetched, or if it cannot be).
function areaMask(tw) {
  const have = areaMasks.get(tw);
  if (have) return have.ok ? have : null;
  const a = { ok: false };
  areaMasks.set(tw, a);
  const box = MAPMASKS && MAPMASKS.towers[tw];
  if (!box) return null;
  const img = new Image();
  img.onload = () => {
    const w = img.width, h = img.height, c = document.createElement('canvas');
    c.width = w; c.height = h;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(img, 0, 0);
    const px = g.getImageData(0, 0, w, h).data, alpha = new Uint8Array(w * h);
    for (let i = 0; i < w * h; i++) alpha[i] = px[4 * i + 3];
    Object.assign(a, { ok: true, alpha, w, h, x0: X0 + box.col * SECTION, z0: Z0 + box.row * SECTION, k: SECTION / AREA_PX });
    a.segs = areaOutline(a);
    if (areaHover && areaHover.tower === tw) draw();
  };
  img.onerror = () => areaMasks.delete(tw);          // (asked again at the next hover)
  img.src = `/tiles/surface/openmask/${Number(tw.slice(5))}.png`;
  return null;
}

// The region's outline as world segments [x0, z0, x1, z1, ...]: marching squares over the pixels' centres at alpha 128,
// the mask padded with empty pixels so that the outline closes at its edge.
function areaOutline(a) {
  const { alpha, w, h, x0, z0, k } = a, T = 128, out = [];
  const v = (x, y) => (x < 0 || y < 0 || x >= w || y >= h ? 0 : alpha[y * w + x]);
  // A point on edge e of the cell whose top-left pixel is (x, y): 0 top, 1 right, 2 bottom, 3 left.
  const pt = (x, y, e, c) => {
    const [ax, ay, bx, by] = [[x, y, x + 1, y], [x + 1, y, x + 1, y + 1], [x, y + 1, x + 1, y + 1], [x, y, x, y + 1]][e];
    const va = c[[0, 1, 3, 0][e]], vb = c[[1, 2, 2, 3][e]];
    const t = vb === va ? 0.5 : (T - va) / (vb - va);
    return [x0 + (ax + (bx - ax) * t + 0.5) * k, z0 + (ay + (by - ay) * t + 0.5) * k];
  };
  const CASES = [[], [[3, 0]], [[0, 1]], [[3, 1]], [[1, 2]], [[3, 0], [1, 2]], [[0, 2]], [[3, 2]],
                 [[2, 3]], [[0, 2]], [[0, 1], [2, 3]], [[1, 2]], [[1, 3]], [[0, 1]], [[0, 3]], []];
  for (let y = -1; y < h; y++) {
    for (let x = -1; x < w; x++) {
      const c = [v(x, y), v(x + 1, y), v(x + 1, y + 1), v(x, y + 1)];
      const i = (c[0] >= T) | ((c[1] >= T) << 1) | ((c[2] >= T) << 2) | ((c[3] >= T) << 3);
      for (const [e0, e1] of CASES[i]) out.push(...pt(x, y, e0, c), ...pt(x, y, e1, c));
    }
  }
  return new Float32Array(out);
}

// The tower marker named by a mask's key (importer.py gives towers their key, TowerNN).
function towerMarker(tw) {
  return state.markers.find((m) => m.type === 'tower' && m.key === tw) || null;
}

// The not yet activated tower whose region is at (wx, wz) on the map, or null: only with Show undiscovered off, on the
// surface and the sky.
function towerAreaAt(wx, wz) {
  if (state.showUndiscovered || !MAPMASKS || state.layer === 'depths') return null;
  const col = Math.floor((wx - X0) / SECTION), row = Math.floor((wz - Z0) / SECTION);
  const cr = `${String(col).padStart(2, '0')}-${String(row).padStart(2, '0')}`;
  for (const tw of MAPMASKS.tiles[cr] || []) {
    const m = towerMarker(tw), i = m ? state.markers.indexOf(m) : -1;
    if (!m || state.done[i] === '1') continue;             // (activated: its region is revealed)
    const a = areaMask(tw);
    if (!a) continue;
    const px = Math.floor((wx - a.x0) / a.k), py = Math.floor((wz - a.z0) / a.k);
    if (px >= 0 && py >= 0 && px < a.w && py < a.h && a.alpha[py * a.w + px] >= 128) return { tower: tw, marker: m };
  }
  return null;
}

// The tooltip's lines for a region (input.js hoverAt, where no icon is under the mouse).
function towerAreaRows(hit) {
  const m = hit.marker, rows = [`<div><span class="todo">◇</span> ${escapeHtml(placeName(m))}</div>`,
    '<div class="more">Not on your map yet: activate this Skyview Tower to reveal it.</div>'];
  if (state.live) rows.push(`<div class="more">From Link: ${escapeHtml(wayTo(state.live, m.pos))}.</div>`);
  return rows.join('');
}

// The hovered region's outline, over the map (mapgl.js renderGL, the 2D overlay).
function drawTowerArea() {
  if (!areaHover || !state.mouse || state.showUndiscovered) return;
  const a = areaMask(areaHover.tower);
  if (!a || !a.segs.length) return;
  const s = a.segs;
  ctx.save();
  ctx.beginPath();
  for (let i = 0; i < s.length; i += 4) {
    const [ax, ay] = toScreen(s[i], s[i + 1]), [bx, by] = toScreen(s[i + 2], s[i + 3]);
    ctx.moveTo(ax, ay);
    ctx.lineTo(bx, by);
  }
  ctx.lineCap = 'round';
  ctx.strokeStyle = 'rgba(0, 0, 0, .5)';
  ctx.lineWidth = 4;
  ctx.stroke();
  ctx.strokeStyle = 'rgba(255, 228, 138, .95)';
  ctx.lineWidth = 2;
  ctx.stroke();
  ctx.restore();
}
