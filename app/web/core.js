// The map page's core: the kinds of icons (TYPES), the page's state, the canvas and the overlay, small helpers and
// the stop screen. Loaded first of the map's scripts (index.html: the order of the <script> tags matters; each later
// file uses what the earlier ones declare).
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
// TotK Notes map viewer: a canvas over the game's own map tiles (12 x 10 sections of 1000 world units, five
// resolutions), drawn with the game's map icons and UI font. Markers from /api/markers, their state from
// /api/progress, Link from /api/live.
'use strict';

const X0 = -6000, Z0 = -5000, SECTION = 1000, COLS = 12, ROWS = 10;
const LEVELS = [3.0, 0.84, 0.3, 0.135, 0.027];   // tile pixels per world unit at zoom 0..4
const MIN_SCALE = 0.04, MAX_SCALE = 6;
// The game's map has four zoom levels (Nearest, Near, Far, Farthest); the app zooms smoothly and takes the level the
// game would be at: Far from FAR_SCALE, Near from NEAR_SCALE, Nearest from NEAREST_SCALE screen pixels per unit at
// 1080p (the game's levels are 2.7, 0.84, 0.36 and 0.135).
const NEAREST_SCALE = 1.6, NEAR_SCALE = 0.6, FAR_SCALE = 0.3;
function mapLevel() {
  return state.scale >= NEAREST_SCALE ? 0 : state.scale >= NEAR_SCALE ? 1 : state.scale >= FAR_SCALE ? 2 : 3;
}
const SEA_LEVEL = 106;                           // the game shows height as y - 106, rounded

// Icons are drawn as the game draws them: each is a UI layout part (cache/icon_parts.json, exported by
// app/iconparts.py from PaMapIcon*.bflyt and their animations): stacked pictures, each a game texture tinted by
// its material colour, glows added on top, and a state picked as a frame of the part's animations (shrines: the
// Color animation's frame 0 orange, 1 half blue, 2 blue). `frames(state, done)` gives those frames from the
// marker's save state; `ghost` draws a marker the player has not found yet faintly (the game does not show those at
// all); `checkUnlessDone` hides the check mark layers until done. Parts are drawn at their layout size, as the
// game draws them on a 1080-pixel-high screen (`scale` 1); `size` is the visible icon's size, for hovering. `zoom` is the map scale from which a type appears, as in the game.
const SHRINE_COLOR = [0, 0, 1, 1, 2];     // DungeonState Hidden, Appear, Open, Enter, Clear -> Color frame
// A shrine is on the game's map from Open on (its entrance touched: the travel gate). Appear only means the shrine
// stands in the world (Hidden ones wait for their shrine quest): the user's save 51 minutes into a new game ("Early
// Game Backup") has 115 shrines at Appear and 4 cleared, and the game's map showed none but those. Before 2026-11-09
// Appear counted as found, so that save showed 115 shrines the player had never seen.
const SHRINE_FOUND = 2;
const CAVE_CHECK = ['P_Kill_00', 'P_KillSh_00'];
// `crisp`: on the map the icon is drawn from a picture made of its part (mapgl.js markerPicture, gl.js iconPicture), not from its
// texture: read from the texture's smaller levels, the Koroks' thin dark outline comes out pale, where the game's is crisp.
// (From 2026-11-14 to 2026-12-22 that picture was as fine as the screen and put on whole pixels while the map stood still:
// as crisp then, and blurred while it moved.)
const TYPES = {
  shrine:      { label: 'Shrines', part: 'PaMapIconDungeon_00', size: 63, scale: 1, on: true, zoom: 0,
                 frames: (st) => ({ IconType: 0, Color: SHRINE_COLOR[st] }), ghost: (st) => st < SHRINE_FOUND },
  // Lightroots are the shrine part with its IconType animation at frame 1 (the ArrivalPoint textures, ArrivalPoint
  // being the lightroots' save field); lit like a cleared shrine, unlit like an undiscovered one.
  lightroot:   { label: 'Lightroots', part: 'PaMapIconDungeon_00', size: 63, scale: 1, on: true, zoom: 0,
                 frames: (st) => ({ IconType: 1, Color: st === 1 ? 2 : 0 }), ghost: (st) => st !== 1 },
  tower:       { label: 'Skyview Towers', part: 'PaMapIconTower_00', size: 63, scale: 1, on: true, zoom: 0,
                 frames: (st) => ({ Color: Math.min(2, st) }) },
  korok:       { label: 'Koroks', part: 'PaMapIconKorok_00', size: 27, scale: 1, on: true, zoom: FAR_SCALE,
                 frames: () => ({ Type: 0 }), checkDone: true, crisp: true },
  // On the map the Korok friend is the game's own Type 1 picture (MapIconKorok_x2: a Korok with the "x2" drawn over its
  // lower right, one texture in one pane, so the two cannot be sized apart); the player liked it as it was (2026-11-14).
  // The legend draws it as the plain Korok, the same size and shape as the Korok's own entry, with the "x2" added
  // beside it as a badge of its own (`legendAs`, `legendBadge`; badgeSprite): drawn in the panel's font in the colours of the game's own x2 (BADGE_FILL, BADGE_EDGE); cutting the game's own x2 out of its picture was tried and taken back (2026-11-14).
  // `h` is the badge's text height, `dx`, `dy` its centre from the Korok's, in layout units.
  korok_carry: { label: 'Korok friends', part: 'PaMapIconKorok_00', size: 34, scale: 1, on: true, zoom: FAR_SCALE,
                 frames: () => ({ Type: 1 }), checkDone: true, crisp: true,
                 legendAs: 'korok', legendBadge: { text: 'x2', dx: 6, dy: 7, h: 10 } },
  // Collectibles carry the game's check mark once collected (`checkDone`, checkSpec), as the cave stamps do, and keep their
  // full look until then (they used to be faint until collected); the legend shows the icon without it.
  // (the gem's pale blue sat among the shrines' blue glows: 30 pixels with a soft light halo, 2026-11-14)
  bubbul:      { label: 'Bubbul gems', icon: 'Item_CaveMasterMedal', size: 30, scale: 1, on: true, zoom: FAR_SCALE, halo: 'rgba(255, 240, 170, .95)',
                 checkDone: true },
  cave:        { label: 'Caves', part: 'PaMapIconCave_00', size: 38, scale: 1, on: true, zoom: FAR_SCALE,
                 frames: () => ({ Pattern: 1 }), checkUnlessDone: CAVE_CHECK },
  well:        { label: 'Wells', part: 'PaMapIconCave_00', size: 38, scale: 1, on: true, zoom: FAR_SCALE,
                 frames: () => ({ Pattern: 0 }), checkUnlessDone: CAVE_CHECK },
  // Chasms: the game's cave icon in its third pattern (MapIconCaveL: a burst-shaped hole), importer.py. Once found
  // (`zoomFound`: done, Link has been in it) at every zoom, as landmarks (the player, 2026-11-30); until then only
  // from the Far level, as the caves.
  chasm:       { label: 'Chasms', part: 'PaMapIconCave_00', size: 38, scale: 1, on: true, zoom: FAR_SCALE, zoomFound: 0,
                 frames: () => ({ Pattern: 2 }), checkUnlessDone: CAVE_CHECK },
  // No map icon of their own in the game: drawn as the game draws cave stamps, with the portrait of Hudson painted on
  // the sign boards Addison holds up (the boards' own texture, importer: HudsonSign_00).
  addison:     { label: 'Addison signs', part: 'PaMapIconCave_00', size: 38, scale: 1, on: true, zoom: FAR_SCALE,
                 frames: () => ({ Pattern: 1 }), tex: { P_Stamp_00: 'HudsonSign_00~w' }, checkUnlessDone: CAVE_CHECK,
                 // In the painting's own colours (the stamp's brown tint leaves only a silhouette of him).
                 plain: ['P_Stamp_00'] },
  // Device Dispensers (the game's RecycleBox part), shown wherever they are and at every zoom, as the game's map does.
  dispenser:   { label: 'Device Dispensers', part: 'PaMapIconRecycleBox_00', size: 35, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4 }) },
  // Voice memories (voice.js): each narrator's portrait. Found ones stay with Hide completed on: they are there to be
  // played again.
  voice:       { label: 'Voice memories', voice: true, size: 44, scale: 1, on: true, zoom: FAR_SCALE },
  // The spots old maps mark in the Depths (PaMapIconTargetTreasure), with the check mark once their chest is open.
  // Just the spot's picture: the blue circle and beam around it are the part's FocusIn look, for a spot being pointed out.
  oldmap:      { label: 'Old map spots', part: 'PaMapIconTargetTreasure_00', size: 46, scale: 1, on: true, zoom: FAR_SCALE,
                 frames: () => ({ In: 4 }), checkDone: true,
                 hide: ['P_Attention_00', 'P_AttentionAdd_00', 'P_Effect_00'] },
  // Where Link last fell (R.I.P.) and his Last Location, from the save, with the game's icons.
  rip:         { label: 'R.I.P.', part: 'PaMapIconDead_00', size: 48, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4, IsCurrentLayer: 1 }) },
  lastloc:     { label: 'Last Location', part: 'PaMapIconFrontierPoint_00', size: 48, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4 }) },
  // Link's horse where he left it (live, livegame.Live.HORSE), with the game's horse icon; not while he rides it.
  horse:       { label: 'Horse', part: 'PaMapIconHorse_00', size: 48, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4, HorseState: 0 }) },
  // The Travel Medallions where Link placed them (live, else from the save), as the game's map shows them.
  medallion:   { label: 'Travel Medallion', part: 'PaMapIconWarpMarker_00', size: 48, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4 }) },
  // The stamps placed on the game's map (from the save), as the game draws them.
  stamp:       { label: 'Your stamps', part: 'PaMapIconStamp_00', size: 38, scale: 1, on: true, zoom: 0,
                 frames: (st) => ({ In: 4, Pattern: st }) },
  // The six coloured pins of the game's Stamp Box, live from the game (stamps.js, pollMarks), drawn with the game's pin
  // part at their colour's frame, its loop and its placing (markers.js pinFrames).
  pin:         { label: 'Your pins', part: 'PaAppMapPinBtn_00', pinPart: true, size: 40, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4, IsCurrentLayer: 1 }) },
  // Compendium entries' places pinned from their cards (focus.js focus.entries, compendium.js updateEntryPins): the game's
  // map has no icon for them, so drawn as this app shows an entry's places (compendium.js drawHighlights' gold dot) with the
  // pins' beam ring. Not in the legend; there only while pinned.
  entrypin:    { label: 'Pinned Compendium places', dot: true, legend: false, size: 36, scale: 1, on: true, zoom: 0 },
  // Where each quest under way points next (its current step's destination), with the game's quest icon.
  // The quest the player tracks, as the game's map shows it (its only quest marker); the others under way are an
  // extra the game does not have, off at first. Without the turning beam ring (P_Effect_00), which the game shows
  // only while it points the quest out.
  quest:       { label: 'Tracked quest', part: 'PaMapIconChallenge_00', size: 44, scale: 1, on: true, zoom: 0,
                 frames: () => ({ In: 4, IsCurrentLayer: 1 }), hide: ['P_Effect_00'] },
  questall:    { label: 'Other quests under way', part: 'PaMapIconChallenge_00', size: 44, scale: 1, on: false, zoom: 0,
                 frames: () => ({ In: 4, IsCurrentLayer: 1 }), hide: ['P_Effect_00'] },
  chest:       { label: 'Treasure chests', part: 'PaMapIconCave_00', size: 38, scale: 1, on: false, zoom: 0.3,
                 frames: () => ({ Pattern: 1 }), tex: { P_Stamp_00: 'MapIconTreasureBox_72x72~w' }, checkUnlessDone: CAVE_CHECK },
  location:    { label: 'Place names', text: true, on: true, zoom: 0.2, size: 58, scale: 1 },   // regions named below `zoom`
  // The places the game marks with an icon (placeIcon), one entry each in the legend: `sample` is the icon shown there.
  shops:       { label: 'Shops & inns', place: true, on: true, sample: ['PaMapIconShop_00', 0] },
  towns:       { label: 'Towns & stables', place: true, on: true, sample: ['PaMapIconBuilding_00', 1] },
  bargainer:   { label: 'Bargainer statues', place: true, on: true, sample: ['PaMapIconImportantShop_00', 0] },
  forge:       { label: 'Forge constructs', place: true, on: true, sample: ['PaMapIconImportantShop_00', 2] },
  refinery:    { label: 'Crystal refineries', place: true, on: true, sample: ['PaMapIconImportantShop_00', 3] },
  fairy:       { label: 'Fairy fountains', place: true, on: true, sample: ['PaMapIconFairyFountain_00', 2] },
  tears:       { label: "Dragon's Tears", place: true, on: true, sample: ['PaMapIconDragonTears_00', 0] },
  relief:      { label: 'Zonai reliefs', place: true, on: true, sample: ['PaMapIconZonauRelief_00'] },
  // (`checkSize`: the icon's own size in layout units where it is not the 58 of the places: Misko's X is 46 wide)
  minigame:    { label: 'Shield-surfing goals', place: true, on: true, sample: ['PaMapIconMiniGameGoalPoint_00'], checkDone: true },
  misko:       { label: "Misko's Treasure", place: true, on: true, sample: ['PaMapIconTargetArmor_00'], checkDone: true, checkSize: 46 },
  temples:     { label: 'Temple entrances', place: true, on: true, sample: ['PaMapIconDungeonLarge_00', { Type: 0, Color: 2 }] },
  labs:        { label: 'Ancient tech labs', place: true, on: true, sample: ['PaMapIconLabo_00', { Color: 2 }] },
  // (the Room of Awakening and the Great Abandoned Central Mine: the game draws both with its StartPoint icon, so the
  // group is named for what they are, not for the Room alone, which put the mine down as the Room in Find and its card)
  start:       { label: 'Special travel points', place: true, on: true, sample: ['PaMapIconStartPoint_00', { Color: 2 }] },
  // Found through Quick search only (PLANNED.md "Also agreed" 7; `findOnly`): no legend entry (the rule: no more legend
  // entries) and nothing on the map until pinned (markers.js markerShown), then shown like any pin, at every zoom and
  // in Nearest; nothing to collect, so always "discovered". The game's map has no icon for them: a cooking pot is its
  // own item icon (UI/Tex/Icon/Item_CookSet), the statues and trees the game's cave-stamp frame with the Stamp Box's
  // heart and leaf stamps in it, as the chests are drawn with its treasure-box stamp (without its check mark:
  // nothing to do there).
  statue:      { label: 'Goddess Statues', findOnly: true, legend: false, on: false, part: 'PaMapIconCave_00', size: 38, scale: 1,
                 zoom: 0, frames: () => ({ Pattern: 1 }), tex: { P_Stamp_00: 'MapIconHeart_72x72~w' }, hide: CAVE_CHECK },
  cookpot:     { label: 'Cooking pots', findOnly: true, legend: false, on: false, icon: 'Item_Item_CookSet', size: 34, scale: 1,
                 zoom: 0 },
  cherry:      { label: 'Cherry-blossom trees', findOnly: true, legend: false, on: false, part: 'PaMapIconCave_00', size: 38,
                 scale: 1, zoom: 0, frames: () => ({ Pattern: 1 }), tex: { P_Stamp_00: 'MapIconLeaf_72x72~w' }, hide: CAVE_CHECK },
  // Where Link has been (the save's footprint.sav; heropath.js draws it): off at first, as the game's mode is.
  heropath:    { label: "Hero's Path", path: true, on: false, size: 30, scale: 1, zoom: 0 },
  // Read live from the game (server /api/dragons); not markers.
  dragon:      { label: 'Dragons', live: true, on: true, icon: 'Dragon_Light', size: 64, scale: 1, zoom: 0 },
};
for (const t of Object.values(TYPES)) if (t.place) Object.assign(t, { size: 58, scale: 1, zoom: 0.2 });
// Link: the player part as the game shows him on the layer he is on (Type 1, IsCurrentLayer 1): the yellow arrow
// that flashes white and bursts a glow once per 30-frame loop (one second), turned with him (N_PlayerRotate_00),
// and the view cone (P_Light_00), turned with the camera, brightening the map under it.
// The game draws the player's part larger than its layout on the full map: its arrow measures 30 pixels across at
// 1080p there, 2.1 times the layout's.
const PLAYER = { part: 'PaMapIconPlayer_00', frames: { Type: 1, IsCurrentLayer: 1 }, scale: 2.1 };
// Zoomed out past the full map, the arrow eases down to 80% of that by the farthest zoom: at full size it covered
// too much of the map there.
const PLAYER_FAR = [0.12, 0.8];
function playerScale() {
  const k = Math.min(1, Math.max(0, (state.scale - MIN_SCALE) / (PLAYER_FAR[0] - MIN_SCALE)));
  return PLAYER.scale * (PLAYER_FAR[1] + (1 - PLAYER_FAR[1]) * k);
}
let PARTS = null;

const $ = (id) => document.getElementById(id);
// Text made safe to put into HTML (the one helper: an earlier copy in another file was silently replaced by this one).
function escapeHtml(s) {
  return String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
}
const canvas = $('canvas');
// What stops the map, over everything (index.html #stop): a title, the words, buttons [label, fn], a note.
function showStop(title, text, buttons = [], note = '') {
  $('stoptitle').textContent = title;
  $('stoptext').textContent = text;
  $('stopnote').textContent = note;
  const b = $('stopbtns');
  b.replaceChildren(...buttons.map(([label, fn]) => {
    const el = document.createElement('button');
    el.className = 'btn gold';
    el.textContent = label;
    el.addEventListener('click', fn);
    return el;
  }));
  $('stop').hidden = false;
}

// The map is drawn with WebGL2 (gl.js, mapgl.js), with a 2D canvas laid over it for the dragons' rails and pictures
// and the highlights. There is no other renderer: a second one on the 2D canvas, for a browser without WebGL2, was
// hundreds of lines that had to match the game a second way, and was removed (audit 2026-11-17). Where WebGL2 does not
// start, the app window can be opened again with software drawing (totknotes.py: Windows' WebView2 then draws with
// SwiftShader, checked on this PC to give WebGL2 with float targets), else the player is told the graphics driver is the cause.
// A start where it does not come up is tried again by itself: a player saw the card at one start of the app and
// not at the next (2026-11-24; the graphics card busy with the game, or the browser's graphics process starting late).
// Two ways it fails, told apart because they are not the same trouble:
// - gl.js never ran (GLR not there): the window did not get the script. Not the graphics card: seen 2026-12-07 at a
//   start of the app beside the running game, in the first two seconds and in the one retry 1.5 s later, while a
//   "Try again" four minutes on drew the map from the same files. So it is tried three times, 1.5, 3 and 6 s apart,
//   and the card then says what happened, with no graphics advice.
// - WebGL2 would not start (GLR.failure): the graphics card or its driver, tried once more as before.
// Why it failed goes to the app's log either way (/api/pagelog), for the report: for a missing gl.js, what the window
// got for it (glWhy), since "did not load" alone could not tell a refused request from a broken answer.
const GL_ON = typeof GLR !== 'undefined' && GLR.init(canvas);
const GL_MISSING = typeof GLR === 'undefined';
const GL_RETRY = 'totknotes.glretry';
const GL_RETRY_WAITS = { missing: [1.5, 3, 6], gpu: [1.5] };
const overlay = document.createElement('canvas');
overlay.id = 'overlay';
canvas.after(overlay);
let ctx = overlay.getContext('2d');     // swapped for a legend icon's canvas while it is drawn

// What a start does next, from how it failed and how many times this window has tried already: {wait} seconds before
// loading the page again, or {card} once the tries are used up.
function glNext(missing, tries) {
  const waits = GL_RETRY_WAITS[missing ? 'missing' : 'gpu'];
  return tries < waits.length ? { wait: waits[tries] } : { card: missing ? 'missing' : 'gpu' };
}

// For the log: what the window got when it asked for gl.js (its resource timing: status 0 is no answer at all), and
// what the server answers when asked again now. Never throws.
async function glWhy() {
  let got = 'no request for it seen';
  try {
    const e = performance.getEntriesByType('resource').find((r) => /\/gl\.js(\?|$)/.test(r.name));
    if (e) {
      got = `the window got status ${e.responseStatus ?? '?'}, ${e.transferSize} bytes over the wire, ` +
            `${e.decodedBodySize} decoded, in ${Math.round(e.duration)} ms`;
    }
  } catch (err) { got = `no timing (${err.message})`; }
  let now;
  try {
    const r = await fetch('gl.js', { cache: 'no-store' });
    now = `asked again: status ${r.status}, ${(await r.text()).length} characters`;
  } catch (err) { now = `asked again: ${err.message}`; }
  return `gl.js did not run (${got}; ${now})`;
}

// (no storage: Infinity, so no retry -- a reload that would not see the count would try again for ever)
const glTries = (() => { try { return Number(sessionStorage.getItem(GL_RETRY)) || 0; } catch (e) { return Infinity; } })();
const glPlan = GL_ON ? null : glNext(GL_MISSING, glTries);
if (GL_ON) {
  try { sessionStorage.removeItem(GL_RETRY); } catch (e) { /* (no storage: nothing kept) */ }
}
if (!GL_ON || GLR.failure) {              // (a failure with the map drawn: an ornament it has to do without, gl.js setup)
  (GL_MISSING ? glWhy() : Promise.resolve(GLR.failure))
    .then((why) => fetch('/api/pagelog', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                           body: JSON.stringify({ what: 'webgl', detail: `${why}${Number.isFinite(glTries) ? ` (start ${glTries + 1})` : ''}` }) }))
    .catch(() => {});
}
// ("Try again" on a card starts the count anew: the player is there to see it)
const glReload = () => { try { sessionStorage.removeItem(GL_RETRY); } catch (e) { /* (nothing kept) */ } location.reload(); };
const glRetry = glPlan && glPlan.wait != null && (() => {
  try { sessionStorage.setItem(GL_RETRY, String(glTries + 1)); return sessionStorage.getItem(GL_RETRY) === String(glTries + 1); } catch (e) { return false; }
})();
if (glRetry) {
  showStop('Starting the map', "The map's drawing did not start; trying again.");
  setTimeout(() => location.reload(), glPlan.wait * 1000);
} else if (GL_MISSING) {
  showStop('The map did not load',
           'This window did not get the part of TotK Notes that draws the map, though it tried several times. ' +
           'That is not the graphics card.',
           [['Try again', glReload]],
           'Try again usually brings it. If it does not, close TotK Notes and open it again.');
} else if (!GL_ON) {
  const software = async () => {
    let res = {};
    try { res = await postJSON('/api/window/software', {}); } catch (e) { /* (no app window: the server alone) */ }
    $('stopnote').textContent = res.ok
      ? 'Saved. Close TotK Notes and open it again: the map is then drawn without the graphics card (slower, but it works).'
      : 'Drawing without the graphics card is on already and did not help, or this window cannot switch to it: updating the graphics driver is what is left.';
  };
  showStop('The map cannot be drawn',
           'TotK Notes draws its map with WebGL2, and this window could not start it. That is usually an old or blocked ' +
           'graphics driver: updating it (from NVIDIA, AMD or Intel, or Windows Update) fixes it.',
           [['Try again', glReload], ['Draw without the graphics card', software]],
           'Drawing without the graphics card works on any PC, only more slowly.');
}
// A graphics reset (a driver update or crash, Windows restarting the GPU): every WebGL picture is lost at once, the
// map's, the dragons' and Autobuild's. The page is loaded again, which builds them all anew (the settings are the
// server's, prefs.js): when the browser gives the graphics back, or after RESET_WAIT seconds if it does not say so.
// Before, the map stayed black until the window was reloaded by hand (audit 2026-11-17, G-1).
const RESET_WAIT = 3;
canvas.addEventListener('webglcontextlost', (e) => {
  e.preventDefault();
  showStop('Redrawing the map', 'The graphics were reset (a driver update, or Windows restarting the graphics card).');
  setTimeout(() => location.reload(), RESET_WAIT * 1000);
});
canvas.addEventListener('webglcontextrestored', () => location.reload());

function loadFlag(key, fallback) {
  try { const v = localStorage.getItem(key); return v == null ? fallback : v === '1'; } catch (e) { return fallback; }
}

// Follow Link is on until the player chooses (asked 2026-11-13); the chip's click keeps the choice.
function storedFollow() {
  try {
    const v = localStorage.getItem('totknotes.follow');
    return v === null ? true : v === '1';
  } catch (e) { return true; }
}

const state = {
  layer: 'surface',
  cx: -250, cz: 0, scale: 0.12,
  markers: [], done: '', states: '', seen: {}, mapShown: {}, travelOpen: {}, version: null, slot: '',
  enabled: loadPrefs(),
  hideDone: loadFlag('totknotes.hidedone', false),
  // Off unless the player turns it on: the map then shows what the game's own map shows for the save (nothing on a
  // new game), and everything there is once it is ticked (asked 2026-11-09; it was on at first before).
  showUndiscovered: loadFlag('totknotes.undiscovered', false),
  live: null, facing: null, shown: null, running: false, canTravel: false, follow: storedFollow(),
  mouse: null, selected: -1,
  // The dungeon map on view ({key, floor}: dungeon.js) and the dungeon and floor Link is in.
  dungeon: null, linkDungeon: null,
  dungeonList: [],          // (the dungeons' maps from /api/markers; main() hands them to dungeon.js, setDungeons)
};

function loadPrefs() {
  const out = {};
  for (const [k, t] of Object.entries(TYPES)) out[k] = t.on;
  try { Object.assign(out, JSON.parse(localStorage.getItem('totknotes.types2') || '{}')); } catch (e) { /* defaults */ }
  // No switch for these: on, but for the kinds shown only while pinned (findOnly).
  for (const [k, t] of Object.entries(TYPES)) if (t.legend === false) out[k] = !t.findOnly;
  // Not a kind: whether what is pinned shows (focus.js focusActive). Only the Legend's None hides it (panel.js presets).
  out.pinned = out.pinned !== false;
  return out;
}
function savePrefs() {
  try { localStorage.setItem('totknotes.types2', JSON.stringify(state.enabled)); } catch (e) { /* not kept */ }
}
