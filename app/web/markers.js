// What the map shows on it: which markers are discovered and visible, their icons and sprites, pins, badges,
// place labels, and Link's arrow (render() draws a frame).
// (Part of what was app.js until 2026-11-23, split by feature for readers: audit step 9.)
'use strict';
function render() {
  measureView();
  renderGL();
  for (const c of toRelease.splice(0)) GLR.release(c);
  // (an icon's card stays beside its icon, moved with the map's own frames: card.js)
  if (typeof placeCard === 'function') placeCard();
}

// Whether the game would show a marker yet: shrines once found (DungeonState past Hidden), lightroots once lit,
// towers once found; everything else once done (a Korok found, a cave entered, a chest opened).
// A Device Dispenser's items as the game's map shows them: the name of each the player has had from it, a ? for the
// others (server.py `seen`, from the save: the game's own record, set by Put in, not by being near). With "Show
// undiscovered" on, all of them (the view that shows what is not found yet; the player's choice, 2026-11-16).
function dispenserItems(m, i) {
  if (state.showUndiscovered) return m.contents;
  const bits = state.seen && state.seen[i];
  // No record for it (the saves not read yet, or a data folder built before this existed): the names, no claims.
  if (!bits) return m.contents;
  return m.contents.map((c, k) => (bits[k] === '1' ? c : '?'));
}

// The same as tooltip lines: each device known with the game's own item icon of its capsule (UI/Tex/Icon/<capsule>,
// the importer's Item_<actor>.png) beside its name, a ? for the others.
function dispenserHtml(m, i) {
  return dispenserItems(m, i).map((name, k) => {
    const actor = name !== '?' && m.devices && m.devices[k];
    const img = actor ? `<img src="/assets/icons/${encodeURIComponent(`Item_${actor}`)}.png" alt="">` : '<span class="q">?</span>';
    return `<span class="dev">${img}${name !== '?' ? escapeHtml(name) : ''}</span>`;
  }).join('');
}

function discovered(m, done, st, i) {
  // Shrines and towers also once Link has been near: their place's IsVisitLocation (the importer's `show`,
  // state.mapShown), which the game sets as he comes near and from which its map shows them (a shrine 17 m away,
  // 2026-11-17, its own state still Appear).
  const near = m.gate && state.mapShown[i] === '1';
  if (m.type === 'shrine') return st >= SHRINE_FOUND || near;
  if (m.type === 'tower') return st > 0 || near;
  if (m.type === 'lightroot') return st === 1;
  // A Device Dispenser: as the game's map shows it, once its own IsVisit flag is set, which the game does as Link comes
  // near (the importer's `show`, state.mapShown; the map's test in the game's code reads only that flag). Its items
  // stay a ? until used. A build without the dispenser's record shows it always.
  if (m.type === 'dispenser') return m.gate ? state.mapShown[i] === '1' : true;
  // Nothing to find at these: always shown (the old map spots, as the targets they are).
  if (['oldmap', 'quest', 'questall', 'stamp', 'pin', 'rip', 'lastloc', 'medallion', 'horse', 'entrypin'].includes(m.type)) return true;
  if (TYPES[m.type] && TYPES[m.type].findOnly) return true;         // (a statue, a pot, a tree: core.js)
  return done;
}

// The Dragon's Tears' geoglyph drawings, as the game's map draws them (the importer's glyph, from the tears part's
// layout and animations): the texture (192 px) at its own size through the material's texture SRT, so
// 192 / scale layout pixels across (scale 1.08 at the nearer zoom level it shows at, 1.28 at the farthest), the tear
// at (a, b) from its centre in picture widths, turned by rot degrees about the tear. Faded by the part's Zoom
// animation, whose frames are the zoom levels from the nearest: hidden, hidden, 0.31, 0.31. Its colour, GLYPH_COLOR,
// is what the game's result needs in the canvas's sRGB blend: the pane's (255, 252, 198) is linear and blended in
// linear light, near-neutral white on the game's map ((76, 64, 27) to (167, 163, 139) along the Master Sword).
const GLYPH_TEX = 192, GLYPH_COLOR = [255, 255, 248, 255];


// Places the game marks with an icon instead of a name, from the location table: shops by category, the rest by
// OverrideIconType, each matched to the frame of the game's icon part whose texture is named for it (the parts'
// Pattern animations: MapIconShopInn, MapIconBuildingStableInn, MapIconImportantShopEnergy, ...).
const SHOP = 'PaMapIconShop_00', BUILDING = 'PaMapIconBuilding_00', IMPORTANT = 'PaMapIconImportantShop_00';
// Each with the legend entry (TYPES) it is shown under.
const PLACE_BY_CATEGORY = {
  ShopInn: [SHOP, 0, 'shops'], ShopGeneral: [SHOP, 1, 'shops'], ShopArmor: [SHOP, 2, 'shops'],
  ShopDye: [SHOP, 3, 'shops'], ShopJewelry: [SHOP, 4, 'shops'],
  City: [BUILDING, 0, 'towns'], Stable: [BUILDING, 1, 'towns'],
};
const PLACE_BY_ICON = {
  TreasureBoxShop: [SHOP, 6, 'shops'], CookingShop: [SHOP, 7, 'shops'], HorseStableBranchOffice: [SHOP, 8, 'shops'],
  Farm: [SHOP, 9, 'shops'], School: [SHOP, 10, 'shops'], InvestigatingGroupBase: [SHOP, 12, 'shops'],
  Bar: [SHOP, 15, 'shops'], ScrapShop: [SHOP, 13, 'shops'], RentalZarashiShop: [SHOP, 13, 'shops'],
  FigureGallery: [SHOP, 13, 'shops'],
  EvilStatue: [IMPORTANT, 0, 'bargainer'], SmallEvilStatue: [IMPORTANT, 0, 'bargainer'],
  ForgeShop: [IMPORTANT, 2, 'forge'], SmeltShop: [IMPORTANT, 2, 'forge'], BatteryExchangeShop: [IMPORTANT, 3, 'refinery'],
  Castle: [BUILDING, 2, 'towns'], PlayerHouse: [BUILDING, 4, 'towns'], NewspaperPublisher: [BUILDING, 5, 'towns'],
  Building: [BUILDING, 3, 'towns'], JobField: [BUILDING, 3, 'towns'],
  // The fairy part's frames: 0 MapIconFairyB (an open flower), 1 MapIconMarlon (Malanya), 2 MapIconFairy (a closed
  // bud). A Great Fairy Fountain shows closed until open, then the open flower (PLACE_OPEN), as the player saw on the
  // game's map (2026-11-30); its done is its Great Fairy's appearance (importer.py great_fairy).
  FairyFountain: ['PaMapIconFairyFountain_00', 2, 'fairy'],
  HorseFairyFountain: ['PaMapIconFairyFountain_00', 1, 'fairy'],
  ZonauRelief: ['PaMapIconZonauRelief_00', null, 'relief'], MiniGameGoal: ['PaMapIconMiniGameGoalPoint_00', null, 'minigame'],
  Circuit_Ichikara: ['PaMapIconMiniGameGoalPoint_00', null, 'minigame'],
  Circuit_Uotori: ['PaMapIconMiniGameGoalPoint_00', null, 'minigame'],
  // Places with icons of their own (the importer's OWN_ICONS): the temple entrances, by the DungeonLarge part's Type
  // frames (Rito, Goron, Zora, Gerudo, Mineru's), the tech labs and the Room of Awakening; their Color frames go from
  // orange (not yet visited) to blue, as the shrines' do.
  LargeDungeonWind: ['PaMapIconDungeonLarge_00', { Type: 0 }, 'temples', true],
  LargeDungeonFire: ['PaMapIconDungeonLarge_00', { Type: 1 }, 'temples', true],
  LargeDungeonWater: ['PaMapIconDungeonLarge_00', { Type: 2 }, 'temples', true],
  LargeDungeonThunder: ['PaMapIconDungeonLarge_00', { Type: 3 }, 'temples', true],
  LargeDungeonSoul: ['PaMapIconDungeonLarge_00', { Type: 4 }, 'temples', true],
  Labo: ['PaMapIconLabo_00', {}, 'labs', true],
  ArmorOfLambda: ['PaMapIconTargetArmor_00', null, 'misko'],
  StartPoint: ['PaMapIconStartPoint_00', {}, 'start', true],
};
const placeIcons = new Map();
function placeIcon(m) {
  if (placeIcons.has(m)) return placeIcons.get(m);
  let pi = null;
  const hit = PLACE_BY_ICON[m.icon] || PLACE_BY_CATEGORY[m.cat];
  if (hit) {
    const f = hit[1];
    pi = { part: hit[0], frames: f == null ? {} : typeof f === 'object' ? { ...f } : { Pattern: f }, hide: [], group: hit[2],
           color: !!hit[3] };
  } else if (m.cat === 'DragonTears') {
    // DragonTears01..11 are the part's eleven geoglyph frames. Its large geoglyph drawing is left out: the game
    // scales it with the map in code, at a size the layout does not give.
    const n = parseInt(m.name.replace(/\D/g, ''), 10) - 1;
    // Its geoglyph drawing is drawn on its own, under everything, at the geoglyph's size (mapgl.js drawGeoglyphsGL).
    pi = { part: 'PaMapIconDragonTears_00', frames: { Pattern: Math.min(Math.max(n, 0), 10) }, hide: ['P_Geoglyph_00'],
           group: 'tears' };
  }
  if (pi) {
    // Shown as the game leaves them once they have appeared: the In animation's last frame, without the focus ring
    // and beam its FocusIn animation brings up for a place the game is pointing out.
    const inFrames = PARTS && PARTS[pi.part] && PARTS[pi.part].states.In;
    if (inFrames) pi.frames.In = inFrames.length - 1;
    pi.hide.push('P_Attention_00', 'P_AttentionAdd_00', 'P_Effect_00');
    // Shops and the like inside a city show only close up; the rest with the place names.
    // The tears show at every zoom, as on the game's map, where their drawings are shown only when zoomed out.
    // The temple entrances, labs and the Room of Awakening are landmarks, shown at every zoom like the tears.
    // As on the game's map: everything at every level but the shops and such inside a city, from the Near level.
    pi.zoom = m.incity ? NEAR_SCALE : 0;
  }
  placeIcons.set(m, pi);
  return pi;
}

// The Pattern frame of a place's icon once it is done, where it differs (OverrideIconType: the fountain's open flower).
const PLACE_OPEN = { FairyFountain: 0 };
// A place's state in visibleMarkers: shown on the game's map by a flag of its own (state.mapShown).
const PLACE_SHOWN = 1;
// Whether the Legend counts a place (state.markers[i]) as found: visited, or shown on the game's map by a flag of its
// own (a Crystal Refinery after its Steward Construct is talked to: the game never marks it visited). A fountain
// counts once open (its done), not once its icon is on the map.
function placeFound(m, i) {
  return state.done[i] === '1' || (!!m.gate && state.mapShown[i] === '1' && PLACE_OPEN[m.icon] == null);
}

// A name for places the game knows only by an internal one.
function placeName(m) {
  if (/^ZonauRelief_/.test(m.name)) return 'Zonai Relief';
  if (/^DragonTears\d/.test(m.name)) return "Dragon's Tear";
  if (/^ShieldSurfing_/.test(m.name)) return 'Shield-Surfing Goal';
  if (m.icon === 'ArmorOfLambda') return `Misko's Treasure · ${m.name}`;
  return m.name;
}

// state.solo: a legend entry under the mouse, shown alone, at every zoom and even when switched off. Pinned icons
// (focus.js) show at every zoom too, as the quest the game points out does.
// What "Hide completed" hides once it is done: the things collected in numbers (not the shrines, towers, places).
const HIDE_DONE_KINDS = new Set(['korok', 'korok_carry', 'chest', 'cave', 'well', 'chasm', 'bubbul', 'addison', 'oldmap']);
function pinnedHere(m, done) {
  return typeof isFocused === 'function' && focusActive() && isFocused(m, done);
}
function visibleMarkers() {
  const out = [];
  for (let i = 0; i < state.markers.length; i++) {
    const shown = state.markers[i].type === 'location' ? placeShown(i) : markerShown(i);
    if (shown) out.push(shown);
  }
  return out;
}

// A place (state.markers[i], type location) as visibleMarkers takes it: [m, done, state, i] if the map shows its icon
// now, else null (also asked by an icon's card, card.js, which closes once its icon is gone).
function placeShown(i) {
  const m = state.markers[i], solo = state.solo;
  // (a dungeon's map draws the world's place icons too, never their names: dungeon.js dungeonShows)
  const pi = (state.dungeon ? dungeonShows(m) : m.layer === state.layer) && placeIcon(m);
  if (!pi) return null;
  const done = state.done[i] === '1';
  if (solo ? solo !== pi.group : !state.enabled[pi.group] && !pinnedHere(m, done)) return null;
  if (!solo && state.scale < pi.zoom && !pinnedHere(m, done)) return null;
  if (!togglesShow(m, pi.group, done, 0, i)) return null;
  if (!solo && typeof focusKeeps === 'function' && !focusKeeps(m, done)) return null;
  // (a place's state: 1 once the game's map shows it by a flag of its own, PLACE_SHOWN; markerSpec)
  return [m, done, m.gate && state.mapShown[i] === '1' ? PLACE_SHOWN : 0, i];
}

// What a chest holds (m.loot, the game's words: importer.py chest_loot), where it may be told: the game's map never
// says, so only with Show undiscovered on, or once the chest is opened (done). The tooltip and Quick search ask this.
// A chest whose contents the game's files do not name holds "unknown", which a search finds ("unknown": all of them, to
// look at in the game and Pin all). On 1.4.3 there is none since 2026-11-24: the 35 there were were copies from the
// temples' and the Castle's own scenes, which the game does not play, and the 6 others are not there to be opened
// (docs/RESEARCH.md "Chest contents", "Dungeon maps"); another build's files may still have some.
// A chest's weapon is not always what was placed in it: the game turns it into a better one of its series as the
// player defeats more enemies (app/levelsensor.py). The server names, for the save, what each such chest gives now
// (state.loot, by marker index: [words, icons]; savestate.chest_loot); the placed weapon's words are the rest.
const LOOT_UNKNOWN = 'unknown';
const lootNow = (i) => (i != null && state.loot && state.loot[i]) || null;
const lootOf = (m, i) => (lootNow(i) || [m.loot])[0] || (m.type === 'chest' ? LOOT_UNKNOWN : '');
const lootItems = (m, i) => (lootNow(i) || [null, m.items])[1] || [];
function lootShown(m, done, i) {
  return !!lootOf(m, i) && (state.showUndiscovered || done);
}
// The game's item icon of what it holds (m.items: the item, then a weapon's fused attachment; importer.py loot_items),
// as the first run exported it (icons/Item_<actor>.png).
const lootIconUrl = (actor) => `/assets/icons/${encodeURIComponent(`Item_${actor}`)}.png`;
function lootHtml(m, i) {
  // (an icon the first run could not export is left out, not shown broken: the listener below; an inline onerror is
  // refused by the page's script policy, server.py)
  const pics = lootItems(m, i).map((a) => `<img class="lootpic" src="${lootIconUrl(a)}" alt="">`).join('');
  return `<div class="more devs"><span class="dev">${pics}Holds: ${escapeHtml(lootOf(m, i))}</span></div>`;
}
// (a picture's error does not bubble: caught on its way down)
addEventListener('error', (e) => { if (e.target && e.target.classList && e.target.classList.contains('lootpic')) e.target.remove(); }, true);

// Whether Hide completed and Show undiscovered leave a marker of this kind (its Legend kind: a place's icon group)
// shown: the map and Quick search ask the same (the player, 2026-11-24: a search listed what the map hid).
// As the game's map: a place it marks with an icon of its own shows once the flag the location table names holds (the
// Crystal Refinery once its Steward Construct is talked to, a Forge Construct once activated: server.py show_tests,
// state.mapShown), the other places once visited; any other marker as discovered() says.
function togglesShow(m, kind, done, st, i) {
  if (done && state.hideDone && HIDE_DONE_KINDS.has(kind)) return false;
  if (state.showUndiscovered) return true;
  return m.type === 'location' ? (m.gate ? state.mapShown[i] === '1' : done) : discovered(m, done, st, i);
}

// The kinds the game's map shows on every layer, not only their own: the player's pins. On another layer it draws one
// with its part's IsCurrentLayer frame 0 (N_IsNotCurrent_00: a smaller pin, no beam), on its own layer frame 1; the
// map screen's pin icons look that animation up by name (main+0x96f3b0, its names Select, AlphaOut, Pattern, Sp,
// IsCurrentLayer at main+0x371ed38, game 1.4.3). A stamp's part has no such state, and the game shows a stamp only on
// its own layer (seen on the game, docs/RESEARCH.md "The map's pins").
const EVERY_LAYER = new Set(['pin']);
// Whether m is one of those seen from another layer of the world's map: drawn with that look, and left out of what
// works on the layer shown (the route's stops, the pins' auto-zoom: focus.js drawRoute, input.js). The Legend's own
// pin has no layer: its usual look.
function otherLayer(m) {
  return EVERY_LAYER.has(m.type) && m.layer != null && !state.dungeon && m.layer !== state.layer;
}

// One marker that is not a place (state.markers[i]) as visibleMarkers takes it: [m, done, state, i] if the map shows
// it now, else null. Also used alone for the few markers a feature follows each frame (korok.js, the puzzle lines).
// A pinned icon shows whether or not its kind is on in the Legend: pinning asks for it (the treasure chests are off by
// default, and 41 chests pinned from a search showed nothing, 2026-11-24); Show undiscovered, Hide completed and a
// soloed kind still apply.
function markerShown(i) {
  const m = state.markers[i], t = TYPES[m.type], solo = state.solo;
  if (t.text) return null;
  // (a dungeon's map: what is on its floor on view, whatever layer the importer gave it; the world's: its layer's,
  // and the kinds the game's map shows on every layer: EVERY_LAYER)
  if (state.dungeon ? !dungeonShows(m) : m.layer !== state.layer && !EVERY_LAYER.has(m.type)) return null;
  const done = state.done[i] === '1', st = m.stamp != null ? m.stamp : +(state.states[i] || 0);
  if (m.type === 'entrypin' && !focusActive()) return null;            // (pins hidden by the Legend's None)
  if (solo ? solo !== m.type : !state.enabled[m.type] && !pinnedHere(m, done)) return null;
  const zoom = t.zoomFound != null && done ? t.zoomFound : t.zoom;
  if (!solo && state.scale < zoom && !pinnedHere(m, done)) return null;
  if (!togglesShow(m, m.type, done, st, i)) return null;
  if (!solo && typeof focusKeeps === 'function' && !focusKeeps(m, done)) return null;
  return [m, done, st, i];
}

// The game draws map icons at their layout size on a 1080-pixel-high screen, whatever the zoom: the same here,
// for the window's height.
function iconScale() {
  return Math.max(0.6, Math.min(1.4, innerHeight / 1080));
}

// On-screen size of a type's icon, for drawing and for hovering.
function iconSize(type) {
  const t = TYPES[type];
  return t.size * t.scale * iconScale();
}

// selected: the marker under the mouse, drawn as the game draws the icon under its map cursor (Select frame 1:
// the large icon with its glows); every other icon rests at Select frame 0.
// Icons whose part has no Select animation (the cave stamps; caves do not change under the game's cursor) and the
// plain pictures grow by HOVER_GROW instead: the Zonai relief stamp's Select scale, the nearest such icon that has one.
const HOVER_GROW = 1.4;

// The game's own check mark, as its cave stamps show it once the cave is cleared (the Cave part's P_KillSh_00 shadow and
// P_Kill_00 mark, 27 of the stamp's 38 layout units, at its lower right), laid over any icon that has a done state: the same
// part without its stamp, at the icon's size over 38. `size` is the icon's size on the screen in pixels.
function checkSpec(size, alpha) {
  const px = size / 38;
  return { part: 'PaMapIconCave_00', px, opts: { frames: { Pattern: 1 }, hide: ['P_Stamp_00'], alpha, time: 0 },
           key: `check|${Math.round(px * 1000)}|${alpha}` };
}

// How a marker is drawn: {part, px, opts, key} (a layout part, opts as drawPart's, key naming its look) or {sprite}
// (a picture with its shadow: {c, half}).
function markerSpec(m, done, st, k, time, alphaMul = 1, selected = false) {
  const t = TYPES[m.type];
  if (t.dot) return null;               // drawn by compendium.js drawHighlights
  if (m.type === 'location') {
    const pi = placeIcon(m);
    if (!pi) return null;
    if (pi.group === 'minigame' && m.icon === 'MiniGameGoal') {
      // (always at full strength, as the legend draws it: at the faint 0.42 of a place not visited yet the gold looked washed
      // out on the map, a different colour from the legend's; the other places keep their faint look)
      const size = 36 * k * (selected ? HOVER_GROW : 1), sp = shieldSprite(size, alphaMul);
      return sp ? { sprite: sp, check: done ? checkSpec(size, alphaMul) : null } : null;
    }
    const own = PARTS && PARTS[pi.part] && PARTS[pi.part].states.Select;
    const open = PLACE_OPEN[m.icon];
    const frames = { ...pi.frames, ...(pi.color ? { Color: done ? 2 : 0 } : {}), ...(own ? { Select: selected ? 1 : 0 } : {}),
                     ...(open != null && done ? { Pattern: open } : {}) };
    const px = k * (selected && !own ? HOVER_GROW : 1), gt = TYPES[pi.group];
    // Faint until visited, but at full strength once the game's map shows it by a flag of its own (st PLACE_SHOWN: a
    // Crystal Refinery after its Steward Construct is talked to, which the game never marks visited, 2026-11-30) and
    // for the kinds whose look says done in another way (Color frames, the check mark).
    const full = done || st === PLACE_SHOWN || pi.color || (gt && gt.checkDone);
    return { part: pi.part, px, check: gt && gt.checkDone && done ? checkSpec((gt.checkSize || gt.size) * px, alphaMul) : null,
             opts: { frames, alpha: (full ? 1 : 0.42) * alphaMul, time, hide: pi.hide || null },
             key: `place|${pi.part}|${JSON.stringify(frames)}|${full ? 1 : 0}|${alphaMul}|${selected ? 1 : 0}` };
  }
  const ghost = t.ghost && t.ghost(st, done);
  const alpha = (ghost ? 0.42 : 1) * alphaMul;
  if (t.part) {
    const name = partOf(m.type, st), part = PARTS && PARTS[name];
    const own = part && part.states.Select;
    // (a pin: its colour and placing frames, its loop from its own phase: pinFrames, pinPhase; a kind shown on every
    // layer: its look for another layer there, EVERY_LAYER)
    const frames = Object.assign(t.frames ? t.frames(st, done) : {}, own ? { Select: selected ? 1 : 0 } : {},
                                 t.pinPart ? pinFrames(m) : {},
                                 otherLayer(m) ? { IsCurrentLayer: 0 } : {});
    const phase = t.pinPart ? pinPhase(m) : 0;
    const px = t.scale * k * (selected && !own ? HOVER_GROW : 1);
    const spec = { part: name, px, check: t.checkDone && done ? checkSpec(t.size * px, alphaMul) : null, phase,
                   opts: { frames, tex: t.tex, plain: t.plain, alpha, time: time + phase,
                           hide: [...(t.hide || []), ...(t.checkUnlessDone && !done ? t.checkUnlessDone : [])] },
                   key: `${m.type}|${st}|${done ? 1 : 0}|${alphaMul}|${selected ? 1 : 0}` +
                        (t.pinPart || EVERY_LAYER.has(m.type) ? `|${JSON.stringify(frames)}` : '') };
    if (t.crisp) {
      // The canvas picture of the part (its normal run), as a sprite snapped to whole pixels. Not drawn yet: asked again.
      const q = [];
      drawPartCached(name, 0, 0, px, spec.opts, spec.key, q);
      const run = q.find((e) => !e.add);
      if (!run) return null;
      return { sprite: { c: run.c, half: run.s / 2, snap: true }, check: spec.check };
    }
    return spec;
  }
  const size = t.size * t.scale * k * (selected ? HOVER_GROW : 1), sp = plainSprite(t, size, alpha, false);
  return sp ? { sprite: sp, check: t.checkDone && done ? checkSpec(size, alphaMul) : null } : null;
}

// queue: as for drawPartCached, the pictures are added to it instead of drawn.
function drawMarker(m, done, st, x, y, k, time, alphaMul = 1, selected = false, queue = null) {
  const spec = markerSpec(m, done, st, k, time, alphaMul, selected);
  if (!spec) return;
  if (spec.part) {
    drawPartCached(spec.part, x, y, spec.px, spec.opts, spec.key, queue);
    if (spec.check) drawPartCached(spec.check.part, x, y, spec.check.px, spec.check.opts, spec.check.key, queue);
    const b = m.badge;       // (only the legend gives one: legendIcon)
    // The badge grows with the Korok under the cursor (Select frame 1: 43.2 against 27 layout units, 1.6 times).
    if (b) {
      const g = selected ? 1.6 : 1, sp = badgeSprite(b.text, b.h * spec.px * g, spec.opts.alpha);
      const bx = x + b.dx * spec.px * g - sp.half, by = y + b.dy * spec.px * g - sp.half;
      if (queue) queue.push({ c: sp.c, x: bx, y: by, s: sp.half * 2, add: false });
      else ctx.drawImage(sp.c, bx, by, sp.half * 2, sp.half * 2);
    }
    return;
  }
  const sp = spec.sprite;
  if (queue) queue.push({ c: sp.c, x: x - sp.half, y: y - sp.half, s: sp.half * 2, add: false });
  else ctx.drawImage(sp.c, x - sp.half, y - sp.half, sp.half * 2, sp.half * 2);
  if (spec.check) drawPartCached(spec.check.part, x, y, spec.check.px, spec.check.opts, spec.check.key, queue);
}

// A pin as the game's map shows one: its own part, PaAppMapPinBtn_00 (iconparts.py), at its colour's Pattern frame (0
// red to 5 light blue: each colour's textures and material colours are the game's). Resting, it plays the part's
// LoopRandom (40 s: the glow's noise drifting, the darkening pulse of P_IconLoop_00), which the game starts at a frame
// of its own for each pin; here a fixed frame from the pin's colour and place (pinPhase), so that pins do not pulse
// together and a pin keeps its phase from one drawing to the next. A pin placed while the app watches plays In (the
// fade-in, 4 frames) and then Sp (the beam rings: a ring every 30 frames, the group shown for frames 1 to 89 of the
// game's 30 a second), from when the app first saw it (pinPlaced: stamps.js notes it; a pin there at the first reading,
// or after a save load, plays nothing). The game's own Stamp Box parts them (seen on the game, 2026-12-21: docs/
// RESEARCH.md "The Stamp Box's choice and its Set"): while it is up, the pin chosen in it is in the game's arrays as a
// preview, which the game's map fades in (In) with no rings; the rings (Sp alone, with no second fade) play when the
// box is closed with that pin kept, its Set, and a cancel takes the pin away. A pin's own menu (Edit pin) does the
// same. So a pin that comes while the box is up (the marks' `box`, mapmarks.py) plays In alone and waits for the box
// to close (pinPreviews).
const PIN_NAMES = ['Red pin', 'Blue pin', 'Yellow pin', 'Green pin', 'Purple pin', 'Light blue pin'];
const PIN_LOOP_FRAMES = 1200;           // LoopRandom: 40 s
const PIN_IN_FRAMES = 4;
const PIN_SP_FRAMES = 90;              // (iconparts.py STATE_ENDS)
// pinKey -> {at, sp}: when its In and its Sp began (performance.now() / 1000; null: that one does not play)
const pinPlaced = new Map();
const pinPreviews = new Set();         // the pins the game's Stamp Box shows as its choice while it is up (pinKey)
function pinTex(colour, part) {
  const n = colour ? String(colour + 1) : '';
  return `Nt_MapPinNew${n}F_${part}${colour === 5 || part === 'Glow' ? '~s' : '~w'}`;
}
function pinKey(m) {
  return `${m.pin}|${m.layer}|${Math.round(m.pos[0])}|${Math.round(m.pos[2])}`;
}
// The loop's starting point for a pin, in seconds: a fixed fraction of the loop from its colour and place.
function pinPhase(m) {
  if (!m.pos) return 0;                  // (the Legend's pin, which is at no place)
  let h = 2166136261;
  for (const c of pinKey(m)) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return ((h >>> 0) % PIN_LOOP_FRAMES) / UI_FPS;
}
// The part's frames for a pin now: its colour, and In and Sp while it is being placed.
function pinFrames(m, now = performance.now() / 1000) {
  const out = { Pattern: m.pin != null ? m.pin : 0 };
  const key = m.pos ? pinKey(m) : null;
  const p = key != null ? pinPlaced.get(key) : undefined;
  if (p == null) return out;
  const fin = p.at == null ? null : Math.floor((now - p.at) * UI_FPS);
  if (p.sp == null) {                    // (the box's preview: its In alone)
    if (fin > PIN_IN_FRAMES) { pinPlaced.delete(key); return out; }
    out.In = fin;
    return out;
  }
  const f = Math.floor((now - p.sp) * UI_FPS);
  if (f > PIN_SP_FRAMES) { pinPlaced.delete(key); return out; }
  if (fin != null) out.In = Math.min(PIN_IN_FRAMES, fin);
  out.Sp = f;
  return out;
}
// A live reading's pins (stamps.js applyMarks): the ones that were not there in the last reading are being placed.
// None for the first reading or after the game loaded a save (loaded: mapmarks.py, the play time jump). box: whether
// the game's Stamp Box was up as they were read (null where that is not read: In and Sp together, as before);
// mine: the reply to the app's own change, whose new pin plays both at once whatever the game shows.
let pinsBefore = null;
function notePins(pins, loaded, box = null, mine = false) {
  const now = performance.now() / 1000;
  const keys = new Set((pins || []).map((p) => pinKey({ pin: p.colour, layer: p.layer, pos: [p.pos[0], p.y, p.pos[1]] })));
  if (pinsBefore && pinsBefore.loaded === loaded) {
    // The box closed in this reading: its choice kept is its Set, which plays the rings alone (a fade still under way
    // goes on); a pin that came back is one whose Edit it cancelled, which the game fades in again with no rings (seen
    // on the game, 2026-12-21: Edit pin, another colour, cancel).
    const closed = pinsBefore.box === true && box === false;
    for (const k of keys) {
      if (pinsBefore.keys.has(k)) continue;
      const preview = box === true && !mine;
      pinPlaced.set(k, { at: now, sp: preview || (closed && !mine) ? null : now });
      if (preview) pinPreviews.add(k);
    }
    if (closed) for (const k of pinPreviews) if (keys.has(k)) {
      const p = pinPlaced.get(k);
      pinPlaced.set(k, { at: p && p.sp == null ? p.at : null, sp: now });
    }
  }
  // (a preview lasts while the box is up: one it took away, the box closed or no longer read, ends it; and a pin gone
  // from the game plays nothing more)
  for (const k of [...pinPreviews]) if (box !== true || !keys.has(k)) pinPreviews.delete(k);
  for (const k of [...pinPlaced.keys()]) if (!keys.has(k)) pinPlaced.delete(k);
  pinsBefore = { keys, loaded, box };
}

// A badge as the game's x2 is drawn on the Korok friend: the text in the Korok's cream with a thin dark brown edge, in the heavy
// face of the panel's own font. The two colours are those of the x2 in the game's own picture as the map draws it (the
// commonest opaque colours of its pixels, read from the drawn icon: 248,224,168 and 64,48,0).
// Drawn once per size and opacity, as a square picture ({c, half}) like the other sprites.
const BADGE_FILL = '#f8e0a8', BADGE_EDGE = '#403000';
const badgeSprites = new Map();
function badgeSprite(text, h, alpha) {
  const key = `${text}|${Math.round(h * 10)}|${alpha}`;
  let sp = badgeSprites.get(key);
  if (sp) return sp;
  const dpr = devicePixelRatio, line = Math.max(1, h * 0.14);
  const g0 = document.createElement('canvas').getContext('2d');
  g0.font = `800 ${h * 1.25}px Rodin, sans-serif`;
  const half = Math.ceil(Math.max(g0.measureText(text).width, h * 1.25) / 2 + line + 2);
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(half * 2 * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, half * dpr, half * dpr);
  g.globalAlpha = alpha;
  g.font = `800 ${h * 1.25}px Rodin, sans-serif`;
  g.textAlign = 'center';
  g.textBaseline = 'middle';
  g.lineJoin = 'round';
  g.lineWidth = line * 2;
  g.strokeStyle = BADGE_EDGE;
  g.strokeText(text, 0, 0);
  g.fillStyle = BADGE_FILL;
  g.fillText(text, 0, 0);
  sp = { c, half };
  // (not kept while the face is still loading: the first draws would stay in a fallback face)
  if (!document.fonts.check('800 12px Rodin')) return sp;
  if (badgeSprites.size > 200) dropSprites(badgeSprites);
  badgeSprites.set(key, sp);
  return sp;
}

// The shield-surfing goal's icon: the game's shield picture (IconShield_72x72, the one of its shortcut guide), tinted gold,
// with a black outline and a soft glow, so that it does not look like the Last Location's flag (chosen from the options,
// 2026-11-14). Drawn once per size and opacity, as a square picture ({c, half}) like the other sprites.
const shieldSprites = new Map();
function shieldSprite(s, alpha) {
  const key = `${Math.round(s * 10)}|${alpha}`;
  let sp = shieldSprites.get(key);
  if (sp) return sp;
  const img = icon('IconShield_72x72~s');
  if (!img) return null;
  const dpr = devicePixelRatio, half = Math.ceil(s / 2 + 10), w = Math.ceil(s * dpr);
  const tint = (colour) => {
    const t = document.createElement('canvas');
    t.width = t.height = w;
    const tg = t.getContext('2d');
    tg.drawImage(img, 0, 0, w, w);
    tg.globalCompositeOperation = 'source-in';
    tg.fillStyle = colour;
    tg.fillRect(0, 0, w, w);
    return t;
  };
  const gold = tint('#f2cd62'), black = tint('#000');
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(half * 2 * dpr);
  const g = c.getContext('2d');
  g.globalAlpha = alpha;
  const at = (dx, dy) => [half * dpr - w / 2 + dx * dpr, half * dpr - w / 2 + dy * dpr];
  g.shadowColor = 'rgba(255, 228, 138, .85)';
  g.shadowBlur = 8 * dpr;
  g.drawImage(gold, ...at(0, 0));
  g.shadowColor = 'transparent';
  for (const [dx, dy] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) g.drawImage(black, ...at(dx, dy));
  g.drawImage(gold, ...at(0, 0));
  sp = { c, half };
  if (shieldSprites.size > 100) dropSprites(shieldSprites);
  shieldSprites.set(key, sp);
  return sp;
}

// A plain picture with its shadow (and check mark), drawn once per size: a blurred shadow per icon per frame is slow.
const plainSprites = new Map();
function plainSprite(t, s, alpha, check) {
  const key = `${t.icon}|${Math.round(s * 100)}|${alpha}|${check ? 1 : 0}`;
  let sp = plainSprites.get(key);
  if (sp) return sp;
  const img = icon(t.icon), ck = icon(CHECK);
  if (!img || (check && !ck)) return null;
  const half = Math.ceil(s / 2 + 8), dpr = devicePixelRatio;
  const c = document.createElement('canvas');
  c.width = c.height = Math.ceil(half * 2 * dpr);
  const g = c.getContext('2d');
  g.setTransform(dpr, 0, 0, dpr, half * dpr, half * dpr);
  g.globalAlpha = alpha;
  if (t.halo) {
    // a light halo (twice, for its strength) under a thin dark edge
    g.shadowColor = t.halo;
    g.shadowBlur = 6 * dpr;
    g.drawImage(img, -s / 2, -s / 2, s, s);
    g.drawImage(img, -s / 2, -s / 2, s, s);
    g.shadowColor = 'rgba(0, 0, 0, .9)';
    g.shadowBlur = 2 * dpr;
  } else {
    g.shadowColor = 'rgba(0, 0, 0, .8)';
    g.shadowBlur = 4 * dpr;
  }
  g.drawImage(img, -s / 2, -s / 2, s, s);
  g.globalAlpha = 1;
  g.shadowColor = 'transparent';
  if (check) {
    const cs = Math.max(11, s * 0.55);
    g.drawImage(ck, s / 2 - cs * 0.8, s / 2 - cs * 0.8, cs, cs);
  }
  sp = { c, half };
  if (plainSprites.size > 400) dropSprites(plainSprites);
  plainSprites.set(key, sp);
  return sp;
}


// Place names as the game's map draws them (PaAppMapName_00): the name in the NormalS font (nintendo_NTLG-DB) at
// 0.75 of its size in the layout's colour (110, 90, 35) -> sRGB (176, 159, 104), and under it, 22 layout pixels
// lower, the same name in Hylian (Ancient font, 0.68) in (74, 77, 32) -> (147, 149, 100); both measured the same on
// the game's own map. Sizes are layout pixels on a 1080-pixel-high screen, as for the icons.
const LABEL = { color: [110, 90, 35], ancient: [74, 77, 32], shadow: [30, 20, 0] };
// Label sizes are the NormalS and Ancient fonts' own sizes (33 and 23 pixels, measured against the game's map)
// times the scales of the label styles. Label styles: the frames of PaAppMapName_00's Type animation (text scale 0.75 / 0.7 / 0.88, Hylian 0.68 / 0.6 /
// 0.68 at 22 / 21 / 26 below), picked by the place's category in the game's location table (RSDB/Location): ruins
// (Spot...Artifact) small, big spots large, the rest normal, as on the game's map. Cities and stables are named
// small under their icon with no Hylian line, as Lookout Landing is.
const LABEL_STYLES = {
  normal: { size: 33 * 0.75, ancientSize: 23 * 0.68, ancientDy: 22 },
  small:  { size: 33 * 0.7, ancientSize: 23 * 0.6, ancientDy: 21 },
  big:    { size: 33 * 0.88, ancientSize: 23 * 0.68, ancientDy: 26 },
  city:   { size: 33 * 0.52, ancientSize: 0, ancientDy: 0, below: 24 },
};

// Which style names a place, or null for none: shops, shrines, lightroots, caves, wells, towers and Dragon Tears are
// icons on the game's map, not names; regions and abstract areas (Hyrule Field) are named only far out.
function labelStyle(m) {
  const c = m.cat || '';
  if (/^(Shop|Shrine|CheckPoint|CaveEntrance|Tower|DragonTears)/.test(c) || m.icon) return null;
  // As the game's map names places at its four levels (checked on it level by level): the regions (Central Hyrule,
  // Eldin) only at the farthest, the areas (MapArea_*: Faron Grasslands, Eldin Mountains) only at the next, towns
  // and stables from that level in, every other place from the Near level in.
  const level = mapLevel();
  // While icons are pinned (focus.js), only the region and area names, and the towns', stay.
  const focused = typeof focusActive === 'function' && focusActive() && !focus.showAll;
  if (c === 'Region') return level === 3 ? 'big' : null;
  if (m.loctype === 'Abstract') return level === 2 ? 'big' : null;
  if (c === 'City' || c === 'Stable') return level <= 2 ? 'city' : null;
  if (level > 1 || focused) return null;
  // Places inside a city (Lookout Landing's stable and statue) are named only close up.
  if (m.incity && state.scale < 2) return null;
  if (c === 'City' || c === 'Stable') return 'city';
  if (/Artifact$/.test(c)) return 'small';
  if (/^SpotBig/.test(c)) return 'big';
  return 'normal';
}

// How a name looks at the size names have now (labelLook), measured once, with its picture (labelPicture), drawn once it comes
// into view: by name and style.
const labelLooks = new Map();
let labelLayout = { key: '', shown: [] };
const labelPen = document.createElement('canvas').getContext('2d');       // measures the text, and draws it
// The names' pictures hold this many texels in all (two bytes each), and may hold so many before those out of view are let go
// of (mapgl.js drawLabelsGL): 64 MB. A name takes 140,000 in a window 900 pixels high at 150%, 330,000 on a 4K screen.
let labelTexels = 0;
const LABEL_TEXELS = 32e6;

// width, up, down: how much room the name takes round its place's point when names are laid out (CSS pixels). lines: the
// name, and the Hylian under it: what is written where (words: [text, x]; y; CSS pixels from the point), and the strip of
// the name's picture that holds it: w x h texels from the row `row` down, whose corner lies left, top texels from the
// point (`per` of them a CSS pixel). box: how far the strips reach from the point (left, top, right, bottom; CSS pixels).
// was: its look before the window's height, the screen or the fonts changed, whose picture stands in, stretched, until this
// one has its own (mapgl.js drawLabelsGL): names left out until then were gone while the window's height was dragged.
function labelLook(name, k, styleName = 'normal') {
  const key = `${name}|${styleName}`, per = devicePixelRatio * GLR.NAME_FINER, last = labelLooks.get(key);
  if (last && last.k === k && last.per === per && !last.stale) return last;
  const st = LABEL_STYLES[styleName], fs = st.size * k, as = st.ancientSize * k, g = labelPen;
  const below = (st.below || 0) * k;            // (the place's point is at the name's middle; city names sit under their icon)
  // Round the ink, a strip leaves room for the edge's blur (three of its standard deviations: k screen pixels each, labelPicture),
  // for the averaging (gl.js nameTexture) and for the browser's rounding, a pixel each.
  const pad = (3 * k + 2) * GLR.NAME_FINER;
  const e = { k, per, width: 0, up: fs / 2 - below, down: fs / 2 + st.ancientDy * k + below + 4, lines: [], w: 0, h: 0,
              box: [Infinity, Infinity, -Infinity, -Infinity], picture: null, drawn: 0, stale: false,
              was: [last, last && last.was].find((o) => o && o.picture) || null };
  g.textAlign = 'left';
  g.textBaseline = 'middle';
  const line = (font, color, texts, gap, y) => {
    g.font = font;
    const m = texts.map((t) => g.measureText(t)), width = m.reduce((sum, t) => sum + t.width, 0) + gap * (texts.length - 1);
    let x = -width / 2, x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    const words = texts.map((t, i) => {
      const at = x;
      x0 = Math.min(x0, at - m[i].actualBoundingBoxLeft);
      y0 = Math.min(y0, y - m[i].actualBoundingBoxAscent);
      x1 = Math.max(x1, at + m[i].actualBoundingBoxRight);
      y1 = Math.max(y1, y + m[i].actualBoundingBoxDescent);
      x += m[i].width + gap;
      return [t, at];
    });
    const l = { font, words, y, color: [...color.map((v) => v / 255), 1], row: e.h,
                left: Math.floor(x0 * per - pad), top: Math.floor(y0 * per - pad) };
    l.w = Math.ceil(x1 * per + pad) - l.left;
    l.h = Math.ceil(y1 * per + pad) - l.top;
    e.lines.push(l);
    e.w = Math.max(e.w, l.w);
    e.h += l.h;
    e.box = [Math.min(e.box[0], l.left / per), Math.min(e.box[1], l.top / per),
             Math.max(e.box[2], (l.left + l.w) / per), Math.max(e.box[3], (l.top + l.h) / per)];
    return width;
  };
  e.width = line(`${fs}px NTLG, Rodin, sans-serif`, LABEL.color, [name], 0, below);
  // The Hylian font draws a space as a bar; the game's line leaves a gap between words.
  if (as) line(`${as}px Hylian, sans-serif`, LABEL.ancient, name.toUpperCase().split(' '), as * 0.5, below + st.ancientDy * k);
  labelLooks.set(key, e);
  return e;
}

// A name's picture, drawn the first time it is asked for: gl.js nameTexture says what it holds and why. The letters are green
// also because the browser draws them as bold as in their own colour (it thickens small text by how light its colour is: in
// red they came out 3% thinner, measured 2026-12-22).
function labelPicture(e) {
  if (e.picture) return e.picture;
  const g = labelPen;
  g.canvas.width = e.w;            // (which empties the canvas and sets the pen back)
  g.canvas.height = e.h;
  g.fillStyle = '#000';
  g.fillRect(0, 0, e.w, e.h);
  g.textAlign = 'left';
  g.textBaseline = 'middle';
  g.fillStyle = '#0f0';
  // The dark edge the game's text has: its layout's black colour, opaque there. (It was drawn at 60% until 2026-12-22, and the
  // smoothing put as much black again round every letter: opaque and without that, a name weighs what it did, within 2% on
  // pale ground and on dark.)
  g.shadowColor = '#f00';
  g.shadowBlur = 2 * e.k * GLR.NAME_FINER;
  for (const l of e.lines) {
    g.setTransform(e.per, 0, 0, e.per, -l.left, l.row - l.top);
    g.font = l.font;
    for (const [text, x] of l.words) g.fillText(text, x, l.y);
  }
  e.picture = GLR.nameTexture(g.canvas);
  labelTexels += e.w * e.h;
  if (e.was) dropLabelPicture(e.was);
  e.was = null;
  return e.picture;
}
function dropLabelPicture(e) {
  if (!e.picture) return;
  toRelease.push(e.picture);       // (freed once the frame being drawn is out: render)
  e.picture = null;
  labelTexels -= e.w * e.h;
}
// Every name to be measured and drawn again, as one of the game's fonts arrives (main.js watchFonts).
function remeasureLabels() {
  for (const e of labelLooks.values()) e.stale = true;
  labelLayout = { key: '', shown: [] };
}

// Where a name sits: the place's marker for the map's zoom level when it has one (the game's opening zoom, 0.84
// screen pixels per unit at 1080p, is its Near level), else its main marker.
function labelPos(m) {
  if (!m.zpos) return [m.pos[0], m.pos[2]];
  // (the icons' own zoom bands, mapLevel: these were written out again as numbers, audit C73)
  return m.zpos[['Nearest', 'Near', 'Far', 'Farthest'][mapLevel()]] || [m.pos[0], m.pos[2]];
}

// Which names show: decided in map space for the current zoom, in the markers' fixed order, so panning (and following
// Link) never changes the set; only zooming does. Measuring them is all it takes: a name's picture waits until it is in view
// (drawing all of a layer's, 461 on the surface, held up the frame that first named them for 145 to 270 ms).
function layoutLabels(k) {
  const key = `${state.layer}|${state.scale.toFixed(5)}|${k}|${devicePixelRatio}`;
  if (labelLayout.key === key) return labelLayout.shown;
  const taken = [], shown = [];
  for (let i = 0; i < state.markers.length; i++) {
    const m = state.markers[i];
    if (m.type !== 'location' || m.layer !== state.layer) continue;
    // Names the game has no text for keep their internal name (DragonTears01): skipped.
    if (!m.name.includes(' ') && /\d|_/.test(m.name)) continue;
    const style = labelStyle(m);
    if (!style) continue;
    const e = labelLook(m.name, k, style);
    const hw = (e.width / 2 + 6) / state.scale;
    const [px, pz] = labelPos(m);
    const box = [px - hw, pz - e.up / state.scale, px + hw, pz + e.down / state.scale];
    if (taken.some((b) => box[0] < b[2] && box[2] > b[0] && box[1] < b[3] && box[3] > b[1])) continue;
    taken.push(box);
    shown.push([m, e, px, pz]);
  }
  labelLayout = { key, shown };
  return shown;
}


function drawLink(now) {
  if (!state.live) return;
  const where = (state.shown && state.shown.layer) || layerOf(state.live);   // where he left, on a fast travel
  const hint = $('hint');
  // On another layer the game still shows him, as the hollow arrow of its IsCurrentLayer frame 0; on a dungeon's map,
  // hollow on another floor, and not at all outside it (dungeon.js).
  const ld = state.linkDungeon, dg = state.dungeon;
  if (dg && (!ld || ld.key !== dg.key)) { hint.hidden = true; return; }
  const here = dg ? ld.floor === dg.floor : where === state.layer;
  hint.hidden = here || !!dg;
  if (!here && !dg) {
    hint.textContent = `Link is ${{ sky: 'in the sky', depths: 'in the Depths', surface: 'on the surface' }[where]} — show`;
    hint.onclick = () => setLayer(where);
  }
  // Pointing the way he faces: the arrow is drawn pointing up (north, -z on screen).
  const f = state.facing || [0, -1];
  const s = state.shown || { x: state.live[0], z: state.live[2], angle: Math.atan2(f[0], -f[1]) };
  const [x, y] = toScreen(s.x, s.z);
  const look = linkWarpLook(now / 1000);
  if (!look) return;
  drawPart(PLAYER.part, x, y, playerScale() * iconScale() * look.scale, {
    frames: { ...PLAYER.frames, IsCurrentLayer: here ? 1 : 0 }, time: now / 1000, alpha: look.alpha,
    turns: { N_PlayerRotate_00: s.angle, P_Light_00: s.cam },
    hide: s.cam == null ? ['P_Light_00', 'P_Light_01'] : null,
  });
}
