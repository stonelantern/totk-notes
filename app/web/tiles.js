// The map tiles: loading, decoding, and evicting them by bytes (the GPU upload is mapgl.js).
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
// ---- tiles

// Tiles stay in memory while they are drawn; those not drawn in this frame are let go, the longest unused first, once
// all tiles together hold more than TILE_SCREENS times what the last frame drew (at least TILE_MIN_BYTES), so long
// zooming around never piles up gigabytes of decoded images and their textures (the browser starts losing or garbling
// them on the GPU past that). Counted in bytes (each texture with its mip levels, 4/3 of its pixels' 4 bytes), and for
// every zoom level and every variant: only the two largest levels were let go before, so the level 2 tiles (about
// 170 MB with mip levels) and the variants a tower's reveal replaced stayed on the graphics card for the page's life
// (audit 2026-11-17). The 120 small tiles of the overview (level 3) are kept: they are what shows while others load.
// Going back to a tile let go loads it again from the app's own server, quickly.
const tileCache = new Map();
const TILE_SCREENS = 3, TILE_MIN_BYTES = 100e6;      // (100 MB: the 40 largest tiles the earlier rule kept at least)
let tileFrame = 0, tileBytes = 0, bytesInFrame = 0, bytesInLastFrame = 0;
const DECODE_WAIT = 0.5;      // seconds a tile waits for its decode before it is drawn anyway (a bound, not a timing)
// A tile that could not be had is asked for again after TILE_RETRY seconds, TILE_TRIES times in all, as a pinned entry's
// picture is (compendium.js): one failed request left its square unsharp until the app was started again (2026-12-25).
// Bounds, not timings.
const TILE_RETRY = 1, TILE_TRIES = 3;

function tileAt(key) {
  let t = tileCache.get(key);
  if (!t) {
    t = { img: new Image(), ok: false, used: tileFrame - 1, bytes: 0, keep: /^[a-z]+\/3\//.test(key) };
    // Decoded before it is taken (img.decode, off the page's thread): the first upload of an image not yet decoded
    // decodes it there, inside a frame, a hitch while zooming in over new tiles (audit 2026-11-17, 5.3).
    // (A page in the background may hold decode() back until it shows: after DECODE_WAIT seconds the tile is taken as it is.)
    t.img.onload = () => Promise.race([t.img.decode(), new Promise((r) => setTimeout(r, DECODE_WAIT * 1000))]).catch(() => {}).then(() => {
      if (tileCache.get(key) !== t) return;          // (let go meanwhile)
      t.ok = true;
      t.bytes = t.img.naturalWidth * t.img.naturalHeight * 4 * 4 / 3;
      tileBytes += t.bytes;
      draw();
    });
    const [path, v] = key.split('|'), src = `/tiles/${path}.png?v=${encodeURIComponent(v || '')}`;
    let tries = 1;
    t.img.onerror = () => {
      if (tries++ < TILE_TRIES) setTimeout(() => { if (tileCache.get(key) === t) t.img.src = src; }, TILE_RETRY * 1000);
    };
    t.img.src = src;
    tileCache.set(key, t);
  }
  if (t.used !== tileFrame) bytesInFrame += t.bytes;
  t.used = tileFrame;
  return t;
}

// Takes new tile variants. Live (a tower opened in the game), each tile that changed plays the game's blue reveal
// (mapgl.js) when its layer is on view.
function setTileVariants(next, animate) {
  const prev = state.tileVariants;
  if (animate && prev && next && typeof startTowerFx === 'function' && MAPMASKS && !state.showUndiscovered) {
    // A reveal is a tower opening: a tile's tower letters (F closed, T open, tilestore.py) change F -> T and nothing else.
    // Anything else (another save loaded, the game rewound, a story change of a tile's A/B parts) is not one, and a
    // change that has a letter going T -> F anywhere is taken as a whole as the game's data changing under the page.
    const tiles = [], towers = new Set();
    let reveal = true;
    for (const layer of ['surface', 'sky']) {
      for (const cr of Object.keys(next[layer] || {})) {
        const from = (prev[layer] || {})[cr], to = next[layer][cr];
        if (!from || !to || from === to) continue;
        const [fl, ...fr] = from.split('_'), [tl, ...tr] = to.split('_');
        const names = MAPMASKS.tiles[cr] || [];
        if (fl.length !== tl.length || ![...fl].every((ch, i) => ch === tl[i] || (ch === 'F' && tl[i] === 'T'))) { reveal = false; continue; }
        // A tile whose letters stay the same but its A/B parts change is a story change, not a tower.
        if (fl === tl) continue;
        // A first activation only: the save on show still has the tower closed (one already open there, as when a later
        // save is loaded in the game, is not new), and the game did not just load a save (tiles_load, server.py).
        [...fl].forEach((ch, i) => {
          if (ch === tl[i] || !names[i]) return;
          const sv = savedTiles && savedTiles[layer] && savedTiles[layer][cr];
          if (!sv || sv.split('_')[0][i] !== 'T') towers.add(names[i]);
        });
        tiles.push([layer, cr, from, to]);
      }
    }
    if (reveal && towers.size) startTowerFx(next, towers, tiles);
  }
  state.tileVariants = next;
}

// The variant of a tile for the current save (towers activated, regions cleared): '' before a save is read, which
// the server serves as the finished state. With "Show undiscovered" every layer shows its finished map (every
// tower's region surveyed, every story change made), as the Depths show all of their map then (asked 2026-11-10).
function variant(layer, cr) {
  const v = state.showUndiscovered ? state.finishedTiles : state.tileVariants;
  // A tile whose tower reveal is playing keeps its old variant until the blue glow covers it (mapgl.js).
  const old = !state.showUndiscovered && typeof fxVariant === 'function' ? fxVariant(layer, cr) : null;
  return old || (v && v[layer] && v[layer][cr]) || '';
}

function tile(layer, level, col, row) {
  const cr = `${String(col).padStart(2, '0')}-${String(row).padStart(2, '0')}`;
  return tileAt(`${layer}/${level}/${cr}|${variant(layer, cr)}`);
}

// A piece of a zoom-0 tile: the 3000 px tiles are stored as 4 x 4 pieces of 750 px (i across, j down).
const PIECES = 4;
function piece(layer, col, row, i, j) {
  const cr = `${String(col).padStart(2, '0')}-${String(row).padStart(2, '0')}`;
  return tileAt(`${layer}/0s/${cr}-${i}-${j}|${variant(layer, cr)}`);
}

function evictTiles() {
  bytesInLastFrame = bytesInFrame;
  bytesInFrame = 0;
  const budget = Math.max(TILE_MIN_BYTES, TILE_SCREENS * bytesInLastFrame);
  if (tileBytes <= budget) return;
  const old = [...tileCache.entries()].filter(([, t]) => !t.keep && t.used < tileFrame);
  old.sort((a, b) => a[1].used - b[1].used);
  for (const [key, t] of old) {
    if (tileBytes <= budget) break;
    GLR.release(t.img);
    t.img.onload = t.img.onerror = null;         // (an emptied address is an error to the browser too)
    t.img.src = '';
    tileCache.delete(key);
    tileBytes -= t.bytes;
  }
}

function preload(layer) {
  for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) tile(layer, 3, c, r);
}

function levelFor(scale) {
  const need = scale * devicePixelRatio;
  for (let i = LEVELS.length - 1; i >= 0; i--) if (LEVELS[i] >= need) return i;
  return 0;
}
