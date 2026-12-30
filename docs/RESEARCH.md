# TotK Notes: the research record

How each thing the app reads was found: the game's file formats, its save, its memory and code, the map's look, and
the measurements behind the app's numbers. It is a lab notebook: entries are dated as they were found, and a later
entry can overturn an earlier one. The code is the reference for how the app works now (each module's docstring
says what it holds, and comments cite the section here a rule comes from); the project's front page is
[README.md](../README.md), and what changed when is [CHANGELOG.md](../CHANGELOG.md).

Paths in older entries may name the developer's own folders or a module's earlier place (`spike/` held the app's
game readers until 2026-11-23; `server.py` was split into modules the same day: CLAUDE.md "Layout").

## Contents

- [The app](#the-app)
  - [Sharing it: `dist/TotK-Notes.zip`](#sharing-it-disttotk-noteszip)
- [Spike (`spike/`)](#spike-spike)
  - [Map icons as the game draws them (`app/iconparts.py`, `app/layout.py`)](#map-icons-as-the-game-draws-them-appiconpartspy-applayoutpy)
  - [The map's pins](#the-maps-pins)
- [Dragon models (`app/dragonmodel.py`, `app/bfres.py`, `tools/mc_decode`)](#dragon-models-appdragonmodelpy-appbfrespy-toolsmc_decode)
- [Cache (`cache/`)](#cache-cache)
  - [`markers.json`](#markersjson)
  - [Goddess Statues, cooking pots and cherry trees (`importer.py prays`, `web/core.js` findOnly, 2026-11-30)](#goddess-statues-cooking-pots-and-cherry-trees-importerpy-prays-webcorejs-findonly-2026-11-30)
  - [Dungeon maps (`app/dungeonmaps.py`, `web/dungeon.js`, 2026-11-24)](#dungeon-maps-appdungeonmapspy-webdungeonjs-2026-11-24)
  - [Map tiles (`app/tilestore.py`, `vtiles/`)](#map-tiles-apptilestorepy-vtiles)
- [Reading the game's code (`spike/xref.py`)](#reading-the-games-code-spikexrefpy)
- [Save format notes (progress.sav)](#save-format-notes-progresssav)
- [Live memory](#live-memory)
  - [Game versions: a measured table, else worked out from the running game (`builds.py`, `autolayout.py`, 2026-11-12)](#game-versions-a-measured-table-else-worked-out-from-the-running-game-buildspy-autolayoutpy-2026-11-12)
    - [When a fast travel shows](#when-a-fast-travel-shows)
    - [The loading screen's own frame counters](#the-loading-screens-own-frame-counters)
    - [The loading screen's map pans](#the-loading-screens-map-pans)
    - [Finding the screen's objects fast](#finding-the-screens-objects-fast)
    - [The loading screen's icon warps in again after a long load](#the-loading-screens-icon-warps-in-again-after-a-long-load)
    - [The icons' layer order](#the-icons-layer-order)
    - [Dragons while the game is paused](#dragons-while-the-game-is-paused)
    - [Official and experimental versions](#official-and-experimental-versions)
    - [Which folder is the official recomp](#which-folder-is-the-official-recomp)
    - [Korok friends](#korok-friends)
    - [The current region](#the-current-region)
    - [The current place](#the-current-place)
    - [The camera's direction](#the-cameras-direction)
    - [The on-foot route's numbers](#the-on-foot-routes-numbers)
    - [The map's view cone, settled from the game's own frame](#the-maps-view-cone-settled-from-the-games-own-frame)
    - [The map's view cone](#the-maps-view-cone)
    - [A game folder that cannot be built](#a-game-folder-that-cannot-be-built)
    - [Nothing corrupts the player's data or setup](#nothing-corrupts-the-players-data-or-setup)
    - [What a player sees, and the map's weight](#what-a-player-sees-and-the-maps-weight)
    - [The map waits for the graphics card when the game fills it](#the-map-waits-for-the-graphics-card-when-the-game-fills-it)
    - [A player's report is enough](#a-players-report-is-enough)
    - [Memory and CPU](#memory-and-cpu)
    - [What is written into the game (pins, stamps, an Autobuild) on a build other than 1.4.3](#what-is-written-into-the-game-pins-stamps-an-autobuild-on-a-build-other-than-143)
    - [A port that keeps the game's memory in a window](#a-port-that-keeps-the-games-memory-in-a-window)
    - [The riding and fast-travel "words" are pointers](#the-riding-and-fast-travel-words-are-pointers)
  - [Every marker's done flag, live (`gamedata.py read_many`, `server.py live_done`, 2026-11-06)](#every-markers-done-flag-live-gamedatapy-read_many-serverpy-live_done-2026-11-06)
- [Voice memories (`app/voicememories.py`, `app/voicefiles.py`, `web/voice.js`, 1.5.0, 2026-12-22)](#voice-memories-appvoicememoriespy-appvoicefilespy-webvoicejs-150-2026-12-22)

## The app

Double-click **`TotK Notes.bat`**. It starts a small local server (`app/server.py`, on 127.0.0.1 only) and opens the
map in a window of its own: Windows' WebView2 (the Edge engine every Windows 10 and 11 PC has) through pywebview, when
the Python running it has pywebview (`build/venv` does, and the bat prefers it), else a Chrome/Edge app window
(`--chrome` asks for that). Closing the window stops the server; `--browser` opens the default browser instead. Only one
copy runs at a time (a named mutex): starting it again brings the running copy's window to the front.

The server answers only the app's own windows (2026-11-17, after an audit read `C:\Windows\win.ini` through it from a
request with a made-up Host header). Each run makes a secret key; the launcher opens its windows on the page with the
key (`server.entry_url`), which the server swaps for a cookie (named for the port, `SameSite=Strict`) on the first
request. Every request needs that cookie or the key in an `X-TotK-Key` header; the Host must be `127.0.0.1:<port>` (or
`localhost`), a request a browser marks as from another site (`Origin`, `Sec-Fetch-Site`) is refused, files are only
served from under their own folder (`server.inside`, after decoding), everything that changes something is a POST of
a JSON object, and the pages carry a Content-Security-Policy that runs no inline scripts. `spike/test_http.py` tries
each attack.

- Map of the surface, sky and Depths built from the game's own tiles, in the state the save shows them in (towers
  activated, Zora sludge, Wind Temple storm, Gerudo pyramid, the Thunderhead storm), with every marker from
  `cache/markers.json`.
- Shops, stables, cities, statues, forges, reliefs, Dragon Tears and the like drawn with the game's place icons, each
  kind with its own legend toggle (place names have theirs). The temples' entrances, the two Ancient Tech Labs and the
  Room of Awakening with their own icon parts (`PaMapIconDungeonLarge`, `PaMapIconLabo`, `PaMapIconStartPoint`),
  orange until visited and blue after, as the game colours them, shown at every zoom.
- Drawn with WebGL2 (`app/web/gl.js`, `mapgl.js`) as the game draws its map: every icon picture through its layout
  material as the game's shader does it (its textures, the pane's UVs or a projection from the pane, texture SRTs
  and wrap modes, the combiner stages, then black-to-white times the pane's alpha), all blended in linear light into
  an sRGB target and written to the page once a frame. Each icon look is prepared once per animation frame and only
  placed per marker, and quads are batched by texture: a frame takes about 4-5 ms at any zoom (it took up to 29 ms
  on the 2D canvas), Hero's Path included (its segments live on the GPU). The dragons' rails and pictures and the
  highlights stay on a 2D canvas over it. There is no other renderer (the 2D one was removed 2026-11-17): where WebGL2
  does not start the page says so and offers to draw without the graphics card (config.json `software_drawing`:
  `totknotes.py` starts WebView2 with SwiftShader, checked to give WebGL2 with float targets), and a graphics reset
  reloads the page (`webglcontextlost`).
- What shows at each zoom is what the game's map shows at its four levels (checked level by level on it): region
  names (Central Hyrule, Eldin) only at the farthest, area names (Faron Grasslands, Eldin Mountains) only at the
  next, towns and stables from there in, every other place name from the Near level; caves, wells, Koroks, Bubbul
  gems, Addison signs, dispensers and old-map spots from the Far level; shrines, towers, towns, statues, fountains,
  tears and the temples at every level. Stamps are drawn under the other icons, as the game does.
- Each Dragon's Tear with its geoglyph drawing, placed exactly as the game's code places it (read from the tears
  part, `PaMapIconDragonTears_00`, and checked against its panes in the running game's memory): the 350 x 450 pane
  centred on the tear, its texture projected at its own size through the material's texture SRT, which the Pattern
  animation sets per tear (translate, and a 45 degree turn for the curved blade and the Master Sword) and the Zoom
  animation per level (scale 1.08 nearer, 1.28 farthest, so 178 and 150 layout pixels across), in the pane's colour
  (255, 252, 198) at 80/255, shown at the two farthest levels.
- Misko's Treasure (the location table's `ArmorOfLambda` places), with the game's icon.
- Your stamps and pins from the game's map, live while the game runs (looked at in its memory 30 times a second, so
  one you set there shows here within a frame or two: "How soon a mark set in the game shows"; the save's copy
  otherwise), see "Live memory". A right click on the map opens the
  game's Stamp Box: a stamp or one of the six coloured pins chosen there is written into the game, whose map shows it
  the next time it is opened (and it is saved with the game); a right click on one of yours removes it.
- Hero's Path: where Link has been, from the slot's `footprint.sav` (and live, see below), drawn and played back as the game's code does it
  (`FootprintMgr`, read in `main.bin`). Each point is one u32 (main+0xc8e548): bits 20-31 |z| with bit 19 its sign,
  bits 6-18 |x| with bit 5 its sign, bits 3-4 the layer, bit 1 a death and bit 2 a warp (written at once where Link
  died or warped from; the next point is where he came back), in a ring buffer the game starts again once full.
  Every point is joined to the next, the line broken only around a death or a warp (that point and the ones either
  side of it are hidden), as wide as the zoom level says (4, 2, 1.5, 1 layout pixels, nearest first), drawn as the
  map layout's VisitMark panes add it onto the map: the path of every layer in (1, 36, 13), the layer shown in
  (15, 171, 72), and that blurred for a glow in (0, 255, 93) at 200/255, each a mask the lines make together (so
  crossings are no brighter). Playback (the game's controls: play and pause, three speeds, back and forward while
  held, Toggle display, a gauge to scrub) walks the game's figure (`PaMapIconPlayerDLC_00`) at the game's rates
  (points per frame by speed and zoom level, main+0x2d1711c), the line growing behind it and the map following it;
  at a warp it stops, the figure goes (its In backwards) as its Warp plays, then comes back where Link arrived the
  same way, 1.5 seconds each; at a death it goes and comes back without the warp, and the death mark
  (`PaMapIconDead_00`) stays at the latest death passed, in the muted look of the map layout's own Hero's Path
  instance of that part (`AppMap_00`'s `Pa_MapIconDeadDLC_00`: IsCurrentLayer frame 0, the dark red X; the R.I.P.
  mark on the map has frame 1's bright red). The gauge is the save's room for points (153,600): dim as
  far as the path is recorded, bright as far as playback has got, as the game's. The figure stands at the head
  whenever the path is shown (the newest point outside playback), coming and going with the path by its In (forwards
  as the path appears, also while its legend entry is hovered; backwards as it goes), and is its hollow outline
  (IsCurrentLayer frame 0) on another layer. Playback turns Follow Link off.
- R.I.P. (where Link last died: a position in `footprint.sav`) and Last Location (a position in `progress.sav`), with the
  game's icons, below a height of -100 in the Depths, otherwise on the layer of the nearest point of Hero's Path (a
  low sky island's height reads like the surface's). Both are read live from the game's data while it runs
  (server.py `live_spots`, main.js `noteSpots`), so the flag moves when the game moves it, not when it saves. Told apart from the save's other positions by where the game's map draws them. The Travel Medallions:
  Vector3Array `0x636B4637`, one place per medallion, which keeps its position after the medallion is taken back;
  whether one is there is IntArray `0xC6DC3B56` (-1 where none is). Both read live from the game, so a medallion
  shows the moment it is placed and goes the moment it is taken back, else from the last save; each on the layer whose ground (the map's height maps) is
  nearest its height, drawn with the game's warp marker part (`PaMapIconWarpMarker_00`) at every zoom and kept while
  icons are focused, as towers are. Link's horse: see "Link's horse" below.
- Map tile variants also follow the live flags (the same tower and story-region flags, read from the running game), so a tower's
  region appears the moment it opens, before any save.
  A tower's opening plays the game's own map-opening effect (layout Pa_AppMapOpenEf_00 and its SkyOpen animation, which is
  Download + Finish of the surface map key for key: 74 frames at 30 a second; served from the files by /api/mapopen). Four
  pictures of the region are added to the map under a parent alpha 0 -> 255 in 8 frames, hold, 0 at frame 74; P_CaptureSh
  grows to 1.15 about the region's centre. The region is the game's own mask of the tower, UI/Map/MainFieldOpenMask:
  G_OpenMask_NN on the surface (the region's shape), S_OpenMask_NN[_A|_B] in the sky (only the islands: the glow is on the
  sky islands). Each is 135 px to a 1000-unit tile and exactly the size of the bounding box of the tiles that name the
  tower (all 15 checked), so it lies at that box's corner (tilestore.py open_masks). The sky's A/B pair exists for the 9
  towers whose region has a sky story flag; the one chosen is the one the region's sky tiles are in (_A once the flag
  is true, as the tiles are named: inferred, the files do not say). Drawn inside the map's own WebGL pass, added in
  linear light (`web/mapgl.js` `drawTowerFxGL`; see below). Each layer plays it when on view; only for towers opened
  while the app watches. (The game plays the surface's, then about 2.5 s after it ends turns its map to the sky and
  plays the sky's: its Download, Finish and SkyOpen clocks watched in memory, 2026-11-16.)
  Only a FIRST activation plays it (user, 2026-11-11: swapping saves in the game must not trigger it): a tower counts as new
  only if the save file on show still has it closed, and not when the game has just loaded a save: server.py live_done
  sees a load as a jump of the play time counter (it only counts up in play) in the reading where the tiles change and
  sends tiles_load, so the page switches the map without the animation.
  History of the glow. Until 2026-11-16 the two pictures made from the layout capture (FBLayout_00: P_CaptureShBg,
  P_CaptureSh) were the mask blurred by a sigma of 9 layout pixels FITTED to a recording, and the four pictures were
  added in sRGB on a canvas of their own (mix-blend-mode: plus-lighter), on the belief that the map's linear-light blend
  could not reach the (30, 255, 255) a recording showed. Both were wrong (below): the colours had been sRGB-decoded
  before the sum, which made them far dimmer than the game's raw values.
  What the files say: the capture pane `N_CaptureSh_00` carries user data `CaptureOn` RGBA8, `CaptureScale` 0.25 and
  `MultiFilterFile` GuideKey_00, a parameter archive (AAMP) in `Pack/UIMultiFilter.pack` > `UI/MultiFilter.sarc` >
  `GuideKey_00.baglmf`: enabled steps reduce (order 0, `reduce_scale` 2), blur (`blur_type` 4, `blur_num` 7,
  `gaussian_kernel` 11) and expand (order 1, scale 2); the names are CRC32s of the game's own (`reduce_scale` and
  `gaussian_kernel` matched by trying word pairs; `blur_type` and `blur_num` are strings in the game's code). The
  blur shaders, read with Khronos' SPIR-V grammar (the vertex shader `72a4373390101f51` and the fragment shader
  `e440ecd7703fc0de` for the horizontal half, `7f9af44b7a52d159` and `ef91a51f74e78e1e` for the vertical): 4 bilinear
  samples along the axis, an inner pair at +-0.625 texel weighted 0.335329 (written into the shader) and an outer pair
  whose offset and weight are in a constant buffer the dump does not list. From a dump with the map open at 3840 x
  2160: GuideKey_00's reduce and expand are enabled but not active (`active` false), so the filter is the 7 blur
  rounds alone; the outer pair, solved from each pass's input and output picture of the bottom button bar's chain with
  the inner weights fixed (the outer then 0.164671): 2.268 to 2.296 texels over its 11 passes with detail (mean 2.285;
  each pass reproduced within 0.17 of a level).
  Settled from the game's own reveal (2026-11-16, the Hyrule Field tower, game at 3840 x 2160). A watcher (`spike/
  dumpwatch.py`) found the effect's animation controllers in the game's memory (Download, Finish and SkyOpen, matched by
  their `pai1` bytes as `app/loadingfade.py` does, depth 6 to 8 from the UI manager's screens; they exist before the
  reveal) and wrote two numbers of the recomp's own frame dump into the running program (`log_from` and `dump_frame`,
  from totk.exe's symbols; not the game's code), so the recomp logged every frame's passes as text from Download's
  first frame and took the pictures of one frame: Finish frame 8 of the surface's reveal in a first run, SkyOpen frame
  14 of the sky's in a second (whose 123 logged frames cover both). What they show:
  - The effect is drawn in the map's pass, into its r11g11b10f target, with the panes' colours as they are: outside the
    region green over blue in the glow is 0.27 to 0.28, (0, 72, 255) / 255 added in linear light.
  - Its panes' matrix is the map's (scale 2.2222 and offset (45, -75) layout px in that view, the same in every
    logged frame: the map does not zoom during the reveal). The effect's origin is the mask's centre and one layout
    unit is one mask pixel: a 540 x 405 quad there lands on the game's region within 2 to 6 px on every row checked.
  - The capture is made ONCE, as the reveal starts (Download's first frame; SkyOpen's first for the sky): the mask in
    white at the centre of a 1926 x 1605 RGBA8 target (one pixel a layout unit, at 4K as anywhere), 14 blur passes at
    that size, then one pass into the 482 x 401 picture the two panes draw. That pass reads a texture of one level, so
    it is one bilinear sample at each pixel's centre (not a mipmap's average: that puts the glow 1 to 2 units aside).
  - A numpy simulation of that chain, composed onto the frame's background, matches the game's frame on both sides of
    the region within 0.01 to 0.03 of linear light (median 3.6 sRGB levels over the glow, the rest the map's own
    variation under it); the sky frame likewise, with no bias. The app's own WebGL output, set to the game's view,
    puts the region's edges at 434 and 1483 px against the game's 434.5 and 1481 (at 1080 p) and its glow 14 to 55 px
    out within 0.02 (0.05 at the closest point on the right).
  - Each pane's alpha is clamped to 255 before the parent's, itself clamped: the parent's curve overshoots to 297 and
    P_CaptureShBg is drawn at exactly 180 / 255.
  - The two FBMap_00 panes (P_DummyMapOpenBg, P_DummyBorn) draw the MASK (the game replaces the texture), not a capture
    of the map. P_DummyMapOpenBg's second texture (CmnTexWallBoxPartsFiberB_00^r) is opaque, so it is flat (0, 150,
    255) at the mask's alpha. P_DummyBorn: the fibre Sd_CmnTexWallBoxPartsFiberB_00^s 1.8 times across its quad, the
    mask, and Abstract04^w 0.4 times across with its V moved BACK by the FLTS curve (0.7 - 0.19474 = 0.50526, the
    game's constant at frame 16), added (the gl.js three-texture reading; textures from timg/__Combined.bntx via
    /api/effecttex). That its quad is the mask's, as for the two panes above, is inferred.
  - The region names are drawn before the effect and the icons after; the app draws it between labels and markers.
  So the glow is in map space: it scales with the map, and at the app's usual zoom (far out from the game's reveal
  view) it is thinner on screen than in the game; at the same zoom they match. `server.ui_height` and the effect's
  own canvas are gone. Dropped (2026-11-16, the player does not see them in the game): the faint purple pulses on the map before the cyan in a recording of the game; this
  layout's animations have none, and a text log of every frame from the map screen's own In (AppMap_00_In, the
  watcher's `mapin`) to Finish frame 8 (48 frames, 2026-11-16) has no purple draw: the map's pass draws the same icons
  and map before Download as after; the passes found only before it are a black full-screen fade (a 12 x 12 white
  texture at colour 0) and a banner's capture chain (2860 x 480 down to 800 x 120 and back).
- Every map tile in the variant the game itself would show for the save, by the game's own rules (see "Map
  tiles"): towers' regions, the Zora sludge, the Wind Temple's and the Thunderhead Isles' storms, the Rito bridge,
  the Gerudo pyramid and Great Sky Island.
- The tracked quest (the one picked in the Adventure Log: UInt `539612120` in the save holds its name's hash) where
  it points next, as the game's map shows it, live while the game runs (`Live.TRACKED`, see Live memory); the other quests under way are an extra legend entry, off at first.
  Old-map spots as just their picture, without the focus circle and beam.
- Pinning: right-click an icon to pin it, or a legend entry to pin all of that kind or only the ones not collected.
  Pinned icons get the beam ring the game's map pulses round the quest it points to (`PaMapIconChallenge_00`'s
  `P_Effect_00` and its Loop, checked frame by frame against the game: every 40 frames it starts at the icon's size,
  grows to 2.8 times by frame 10 and 3.2 by frame 30, fully shown to frame 20 and gone by 30, its two beams turning
  opposite ways), sized to each icon as the quest icon's is to it, and the map then shows only them and a few icons to find your way by (towers, towns and stables,
  region names, Link, your stamps and pins), unless "Show all icons" is ticked in the chip above the map. Pinned
  icons show at every zoom, even those of kinds the map otherwise shows only zoomed in (Koroks, caves). While the map
  follows Link with icons pinned, it zooms to keep the nearest pinned icon on his layer in view, clear of the side
  panel and the bars over the map: out while it is far, in as he nears it, up to the map's nearest zoom level, easing
  there; the next pinned icon is taken once one is collected (pinned "not collected"). Zooming with the mouse wheel
  leaves the zoom to you until Follow Link is clicked again or the pins change.
- The main window and the compact one share their choices (the legend, Hide completed, Show undiscovered, the
  dragons' look, the pins): kept between runs and taken up by the other window the moment they change.
- Warps, with the game's own effects and timing. Fast travel follows the game's warp state, a word of Link's object
  in its memory (`Live.WARP`) that is 1 from the moment Travel is confirmed while he dissolves, 0 on the loading
  screen and 1 again while he forms where he went. The same word is 1 while he talks to someone (it marks the game
  holding Link in one of its scenes, and every word of his that changes with it changes the same way in a
  conversation), so a scene counts as fast travel only once he has been moved: more than 60 units between two
  readings, or onto another map. The warp of the loading screen's player icon (`PaLoadingFadeMapIconPlayer_00`'s
  Warp: a white streak and a broken, turning ring) then plays where he left and his arrow goes as that icon's does
  (its In backwards: up to 1.3 times, then to nothing); he stays hidden while he is away, and when he forms the warp
  plays there and his arrow comes back. Clicking an icon (left or right) plays the flash
  the game's map shows when an icon is chosen, as a shrine to travel to (`PaMapIconBtnTemplate_00`'s DecideEffect).
  Where the warp state cannot be read, a jump of over 60 units plays the warp at both ends. While the map follows
  Link it changes places as the loading screen does (`LoadingFade_00_MapChange`, 140 frames: the old capture shown to
  frame 30 and faded out by 70 over black, the new one faded in by 110, held to 140). Its timing was measured on two
  recordings of the game's loading screen beside the app's live readings, and now follows the screen's own frame counters
  (below; the timers are the fallback): the icon warps out when the game's Warp begins, the change starts when the
  game's MapChange does and the travel ends when the screen closes; the app's arrow and
  warps keep that clock (with Follow Link off too), not his forming in the world, which comes seconds later. The
  Follow Link chip (Link out of view) and a quick-search or Compendium pin out of view (the pin shown, then the map
  eases back to Link) use the same fade.
- Additive combiner stages are not clamped before the black-to-white step, as in the game: the warp ring's two beams
  overlapping come out near-white (254, 254, 232), as measured on the game's loading screen.
- The temple entrances' emblems glow in their colour, as on the game's map: a part's state animations are applied
  before its In animation, which wins where they disagree (their Color frames hide the emblem's glows, In shows them).
- Device Dispensers at every zoom, as the game's map shows them, with the devices each gives (`Banc/*/RecycleBox`), and the spots old maps mark in the Depths
  (`Banc/MinusField/TreasureMap`), done once their chest is open.
  Without "Show undiscovered": a dispenser shows once the game has set its own `RecycleBoxData.<dispenser>.IsVisit`
  Bool, which it does as Link comes near; its items show as ? until used (with "Show undiscovered" on, all its items).
  Found 2026-11-17 by snapshot and diff: the player walked Link toward one until it appeared on the game's map, and that
  Bool (0x7FE19C4E for the one in Hyrule Field) was the only field that changed besides the clocks and Hero's Path; the
  map's own test in the game's code (main+0x20FCC48) reads RecycleBoxData (0xE1131D95), the dispenser's member and IsVisit
  (0xA12707A2) and shows the icon only if it is set (after it, only where a bit at +0x51 of the map object is set, a
  radius test against a point and the map's scale: not identified, probably the minimap's range). The importer stores it as the dispenser's `show`, evaluated like
  the place icons' flags below (save and live). This replaces the rule of 2026-11-16 (shown once the Skyview Tower whose
  region covers it is open, by the game's region masks; the Depths' two by the lightroots' reveal), which came from an
  observation and is in no code of the game's: `server.dispenser_towers` and `mapgl.js depthsRevealedAt` are gone.
- Icons without Show undiscovered (2026-11-17): a shrine also shows once its place's `IsVisitLocation` is set, which
  the game does as Link comes near, while the shrine's own state stays at Appear (115 shrines are at Appear on a new
  game, which is why Appear alone is not the rule). Found by logging every Bool, Enum, Int and per-object flag with
  Link's position while the player walked to Tsutsu-um Shrine, Outskirt Stable Well and Coliseum Ruins Cave, each
  stopping when the game's map showed it: `IsVisitLocation.Dungeon042` at 17 m, the well's `IsVisitLocation.Well_0011`
  at 5 m, the cave's entrance flag and its place's `IsVisitLocation` together on stepping into the entrance (the place
  above it, Coliseum Ruins, was marked on the hill before). Wells and caves already showed by those flags. Towers take
  their place's `IsVisitLocation.TowerNN` the same way (not seen in the game: the save's two open towers were its only
  visited ones). The importer stores the flag as the shrine's or tower's `show` (`visit_show`), `discovered()` shows
  them by their state or by it. Special cases still to check are in PLANNED.md ("Map icons: when the game shows them").
- Places the game marks with an icon by a flag (the location table `RSDB/Location`'s `OverrideIconFlagHash`, 68 rows:
  the Crystal Refineries, the Forge Constructs and the Smithing Construct, the Great Fairy fountains, Malanya's spring, the
  shield-surfing goals, the Zonai relief walls, some Gerudo and Lurelin shops, the Hateno school and farm, ...) show
  without "Show undiscovered" once that flag holds, a Bool or a BoolExp (evaluated as the game does, `boolexp.py`), not
  once visited: the Crystal Refinery on the Great Sky Island once its Steward Construct is talked to
  (`IsAccessed_BatteryExchangeObj_FirstSkyIsland`), a Forge Construct once activated (`IsActivated_Minus00NN_NPCZonauGolem`;
  the Great Sky Island's flag has no known name and is read by its hash). The importer stores it as the place's `show`;
  `SaveState.show_tests` and `shown` evaluate it from the save and live (`live_done`), so the icon appears the moment the
  game sets the flag. Other places still show once visited (`IsVisitLocation`).
  Seven of these places have no LocationMarker, only a LocationArea, and were left out until 2026-11-17 (the player
  stood at the Mini Stable by the Digdogg Suspension Bridge, `HorseStableBranchOffice_Gerudo`, which the game's map
  shows and the app did not): the four Great Fairy Fountains (`WeaponCureSpring*`, shown by `Fairy_MapOpen*`), that
  Mini Stable, the sand-seal rental shop in the Gerudo Desert and South Mine. The importer now takes an area-only place
  whenever the table gives it an `OverrideIconType`. The game's own list of those types (the enum names at main+0x36D3058:
  None, Building, Castle, FairyFountain, HorseFairyFountain, ArmorOfLambda, ... JobField, 28 of them) was checked against
  `PLACE_BY_ICON` in web/markers.js: FairyFountain was the only one without a frame. It takes the fairy part's frame named
  for it (2, `MapIconFairy`, a closed bud); frame 0 (`MapIconFairyB`, an open flower) is the open fountain
  (2026-11-30, the player on the game's map: an opened fountain is the open flower, the others closed). A fountain is
  open once its Great Fairy has appeared: the flag her own placement names, `Npc_DressFairy_NN`'s Dynamic
  `AppearGmaeData` (the game's spelling). It is not by number: the fountain `WeaponCureSpring_DressFairy_01` (Tabantha)
  holds `Npc_DressFairy_01`, whose flag is `IsAppear_DressFairy_02`, and `_02` (Hyrule Field, south) the reverse;
  `WeaponCureSpring` holds `Npc_DressFairy_03` (`IsAppear_DressFairy_03`), `_00` holds `_00`. The importer takes the
  placed Great Fairy nearest each fountain (0 to 6 units off) as its `done` (`great_fairy`). The four fountains'
  `Fairy_MapOpen*` show flags were all false on every save on this PC (12 slots, both games), so their reveal
  together is the location table's, not yet seen live.
  A place shown by its flag is drawn at full strength, not faint until visited: the game never sets
  `IsVisitLocation` for the Crystal Refineries (every save here: the Lookout Landing refinery shown by its flag, its
  IsVisitLocation false), so faint-until-visited kept a refinery the player had unlocked looking undiscovered.
  The table's `HyruleCastle` row (Castle icon) has no area or marker in the map files and stays out (the castle's icon
  is `LargeDungeonHyruleCastle`'s). Icons the game adds from events at run time (`OneShotRegisterWithMapIcon` and the
  like: the Gerudo nest, the golf ball, the sages, Gerudo characters) are not drawn.
- Not done: the Old Map spots. The game marks one once its Old Map has been read; the item is one actor for all 31
  (`IsGet.Obj_TreasureMap_00`), so which spot is marked is kept elsewhere (to find by snapshot and diff while a map is
  read). Until then the app shows them all, as before.
- Adventure Log (Notes): every quest of the game's four lists (`RSDB/Challenge`, `app/adventure.py`) with its step
  from the save (`Step_<quest>`) and that step's text. Profiles: the Character Profiles, registered or not, with each version's
  title, caption and picture.
- The four dragons where they are flying right now (read from the game's memory twice a second), with the rail each
  one flies along from the game's files (`Set_DragonRail`); "Dragons" in the legend. Drawn as their own models flying
  their Wait loop, with a choice under the legend: **3D** (their full-detail models, live in WebGL2 over the map,
  skinned on the GPU) or **Pictures** (the Compendium pictures, also the fallback). They move as the game moves them: a dragon follows its rail exactly
  (its readings are within 0.1 units of it, facing its tangent; its record also holds its rotation and its speed,
  5 units a second), so between readings it is carried on along the rail at that speed, and its body follows the
  same rail behind the head, each bone at its distance back, the Wait loop's movement kept on top.
  Drawn larger than life when zoomed out (at least 190 px long, the pictures 64 px) so they are easy to find.
  See "Dragon models" below.
- Completed markers are dimmed (or hidden with "Hide completed"); "Show undiscovered" off leaves only what the game
  would show (shrines found, lightroots lit, the rest done); filters per type, remembered between runs.
- Progress panel from the save the game plays (no slot to pick): when a save is loaded (the live play time counter
  jumps) the game's Bools and Enums are compared with every slot's save and the one that matches is shown (the
  loaded one matches exactly); a slot the game writes takes over; without the game, the newest save. Refreshed
  within 3 s of the game saving. "This session" counts from the running game's first reading (live, so loading an
  older save goes back) and keeps a "Last session" summary when the game closes; from saves without the game.
- Hovering a legend entry shows that kind alone on the map, at any zoom, even when it is switched off.
- Regions (Notes): counts of every kind per region, per layer. The regions are the game's own map areas
  (`Ecosystem/FieldMapArea/*.beco`, `app/areas.py`), stored with each marker as `region`; an icon's card and the search name them
  too ("The area on an icon's card").
- Follow Link is a mode: moving the map, picking a layer or jumping somewhere pauses it ("Follow Link" in the layer
  bar, which dims the other layers while following); it follows again once Link moves, at once if he stood still when
  the map was last touched, else 4 s after.
- "Nearest to find": the closest things not yet done on Link's layer, with distance, height and an arrow from where
  the camera looks; click one to go to it.
- "Compact window": a small window that follows Link with the nearest four, over the game (windowed or borderless) from
  the start since 2026-12-25 (the player); its button turns that off, which is kept ("The Compact window on top").
- Compendium (all 509 entries from the game's own tables, `app/compendium.py`): registered or not from the save,
  your own photos where you took one, common locations and materials, and "Show where it is placed" to ring every
  placement on the map. Album: the photos in the save folder's `album/`. Achievements: milestones and a completion
  percentage worked out from the save.
- Link's live position, with Follow Link (the chip in the layer bar, its one switch); on another layer he shows as the game's hollow arrow, and inside a shrine
  at that shrine, also when the app starts with him already inside: the game names the map he is on (`Live.FIELD`,
  `Live.SHRINE`), and each shrine marker carries its map's name (`Dungeon000` ...) as `key`. His arrow is drawn 2.1
  times the layout's size, easing down to 80% of that past the full-map zoom.

- Autobuild (Notes): the save's Autobuild history (30 builds, newest first), each build's parts by the game's names
  (Zonai devices from `ActorMsg/Attachment`, items from `PouchContent`), and a code to share one; a code pasted there
  shows what it builds and can put it into the running game (`app/autobuild.py`: the `CmbAct` record format, the
  history's slots, the menu's order `0xD27F8651` and the favourites `0x67F4B46B`, found with the player's seven
  history favourites). A build put in becomes the menu's first history build and a favourite, in the slot of the
  build listed last that is not a favourite. The page is laid out as the game's Autobuild menu (`AutoBuilder_00`):
  its Favorites, Schematics and History tabs with its icons and words, each card the game's own picture of the build
  with its favourite badge (`AutoBuilderFavoriteMark`, coloured by its material: a purple ribbon, a cream star) and
  its label ("Favorites: 1 / 8", the schematic's name, "History: 1"). Build pictures: the menu draws one per build
  (`Draft_NNN.png`, 320 x 180, in the game's cache `<cache>/<user>/icon/`), and the IntArray `0x4058267A` (also in
  `direct_file_save_related.sav`) gives each history slot's number, given out again on every draw; the app copies
  them while the game runs, named by the build's record, so they last. Schematics: the 46 of
  `Game/BluePrint/AutoBuilderDraftOrder` (34 Yiga ones, from chests in the Depths' Yiga camps, and 12 from the
  Steward Constructs), each with a struct of Bools (IsOwned, IsFavorite, IsNew) in an unnamed game data struct whose
  members are named after them (found by favouriting the Hot-Air Balloon with the menu open: its IsFavorite was the
  one field that changed), with the game's own pictures (`Game/BluePrint/Texture/<actor>.png`) and names
  (`ActorMsg/AutoBuilderDraft`). A build the game has no picture of (another player's code) is drawn by the app
  (`web/build3d.js`): each part's model (`app/partmodel.py`: the actor's ModelInfo names `Model/<project>.<fmdb>
  .bfres.mc`, exported once into `<data>/parts`) placed by its record's first matrix (each part's 38 floats are three
  row-major 3 x 4 matrices, one per rigid body of the object, then 1 and 0; the other bodies are drawn at rest, as the
  game's pictures show them, see below), lit by the game's capture light for build
  pictures (`Component/CaptureParam/CaptureLight/Draft`: a directional light and a hemisphere light), seen as the
  game sees it: the game's picture camera is a 5 degree perspective view aimed at the build's origin, standing where
  the save's Vector3Array `0xC5BF2815` says for that history slot (`0xEF74DCA7`: the same direction nearer, the
  small icon's), found in the running game's memory (the GPU reads it there) as pictures were redrawn. Share codes
  carry those cameras (`TOTKAB1`; each card's QR button shows the code as a QR picture, and a QR picture opened, pasted or
  dropped on the page is read back: `abShowQr` / `abReadQr` in autobuild.js with qrcode.js and jsQR.js, loaded on first use); putting a build into the game writes them into its slot. Checked 2026-11-10: a copy of a build put into the
  game was drawn pixel for pixel as its original (with the cameras rounded to 4 decimals, 33 pixels differed).
  A code is held to what a build record is before it is shown or put in (`autobuild.check`, `decode`, 2026-11-17): it
  unpacks to one record and its cameras at most (a zlib stream that would unpack to more is refused unread), version 2,
  1 to 21 parts each named by an actor of the running game's own files (`Pack/Actor`), every float finite, at most 21
  glue links each joining two of its parts. Measured on the 180 records of this PC's saves and the 46 schematics: a
  link is 12 bytes, its bytes 8 and 9 the two parts. The page says why a code is refused.
  The moving parts (looked at 2026-11-16, `autobuild.placements`): the record's second and third matrices place an
  object's other rigid bodies, in its physics' AliasEntityList order (Sub, Sub2), each at the bone its
  RigidBodyControllerEntityParam unit tracks (TrackingBoneName: the Construct Head's head, the spring's head, the
  cooking pot's pan and the wagon's two axles all within 0.002 m of the bones' rest pose in the schematics). They
  are the physics state when the build was saved (the Small Wheel's wheel 0.015 to 0.163 m out along its axle, the
  steering wheel's 0 to 0.25 m off, different in every record), and the game's pictures do not show it: drawing
  those bodies where the matrices put them (the model's vertices weighted to the bodies of their bones) matched the
  player's own builds' pictures worse (outline 0.979 to 0.995 against 0.994 to 0.996 at rest) and, part kind by
  part kind, made the 34 schematics' pictures worse (the steering wheel down to -0.030) or no different. So every
  object is drawn in its rest pose; the attempt was taken out again. The part's model file is fetched with its
  format in the address (`build3d.js`), since a window holding an older copy drew nothing after a format change.
  How the game draws a build's picture (2026-11-16, two frame dumps while the Autobuild menu redrew missing pictures,
  `spike/dumpwatch.py files`; the data kept in `cache/work/build_capture/`): through its own deferred world renderer in
  a view of its own, at a fifth of the game's resolution (768 x 432 at 3840 x 2160, 256 x 144 at 1280 x 720, so the
  pictures differ a little with the player's resolution): a shadow map (1232 or 416 square), a G-buffer of five
  targets (one draw a part), lighting at half size, a half-float composite, a bloom pyramid, the tone map, an
  anti-aliasing pass (35 samples, edges only), each frame while the menu shows the build. The Draft file is that last
  8-bit picture sRGB-encoded and resampled to 320 x 180 (within 1.34 levels rms on the player's Draft_008: one frame,
  no accumulation). The tone map (fragment shader `9a7d2274e5abdf27`, read with spirv-dis): x = min(HDR, 10000) +
  bloom; L = 0.2989 r + 0.5866 g + 0.1145 b; e = 1 - exp(-L); each channel lerp(x e / L, 1 - exp(-x), e^2), clamped;
  then a saturation step about the largest channel, factor 0.99 + 0.18 (1 - (s - 1)^2) with s = 2/3 (r + g + b) (the
  0.99 and 0.18 from its constant buffer; the green and blue weights and the 2/3 are in a constant bank the dump does
  not list, solved from the pass's input and output: 0.73 levels rms on the build's 3,178 unclipped pixels, against 19.6
  without the curve). The lighting (looked at 2026-11-16): the composite pass draws 9 full-screen draws, one lighting
  shader each (one a material class: `7b00a8395fc831d1`, `bc03d788d0013a88`, `8691575ac63df0c7`, `4556392528e69af3`,
  `12e9b35a698042b6`, `835b8cf785d9b0b8`, `b92187a08fe52278`, `63d80257a8e9d5d1`, and the stencil-like `a34023feb140405f`),
  decompiled into `cache/work/build_capture/dec_<hash>.txt` by `spike/spvdec.py`. Their light constants (constant buffer
  c9) are exactly the app's `BUILD_LIGHT`, from `CaptureLight/Draft`: c9[5] the directional colour x 5.5 (5.5, 5.225,
  4.125), c9[1] / c9[2] the sky and ground colours x 1.5, c9[4] the direction in view space, c9[3] the view-space up. The
  first shader (the most common material) is a physically based model: the hemisphere light mixed ground to sky by the
  normal's height, the directional light x N.L x a 4-tap filtered shadow map (1232 or 416 square), GGX specular with the
  G-buffer's roughness and Schlick's Fresnel, and reflections from a 64 x 64 cube map (r11g11b10f, seven levels) at a
  level of 3 x roughness, with flags and parameters packed into the G-buffer's bits (t0 a material value; t1 albedo;
  t3 the normal; t5 emission). Put into the app the same day (`web/build3d.js`, replacing the fitted `BUILD_VEIL`,
  `BUILD_VEIL_COLOUR`, `BUILD_EXPOSURE` and `BUILD_EMISSION`), every number read, not fitted, except where marked:
  - The constants the dump does not list. A shader's own bank c1 is part of its program: the recomp keeps every program
    it has met in `shader-programs.bin` (record: stage, code length, c1 length, hash, the 0x880-byte control section,
    the code, c1; `tools/prepare_shaders.py` there). The lighting shader's record (offset 4493680) was found by the
    immediates 0.97, 0.83, 0.57 and 0.15 in its Maxwell code (bits 20 to 51 of an instruction word): c1 = 0.005 (the
    shadow lookup's offset along the normal), -0.001 (the shadow depth bias), 0.9 and 0.85 (the ambient and reflection
    occlusion ramps), -1/252 (roughness = 1 - gloss/252), 0.01 (the roughness floor), 0.04 (a dielectric's reflectance),
    0.7071 and -1/84 (the rim's direction, the reflection's Fresnel by gloss). The tone map's c1 the same way: 0.5866,
    0.1144, 0.666667 (the fit had found 0.5866, 0.1145, 2/3). The other constant buffers past their 16th vector (the
    dump's own cap, `cmp rsi, 0x10` in totk.exe's vk_dump) were read from the running game's memory at the addresses the
    dump gave, while the Autobuild menu drew Draft_008 (frame 2597 of `cache/work/build_capture/dump2597/`, 720p): the
    linear depth's scale (c4[14], c4[16]: near and far are the camera's distance -+ half the record box's diagonal,
    48.1966 and 54.7643 for that build), the pixel size (c4[18]), c13[31].w = 4, c9[52] = 0 (one shadow tap).
  - The reflection cube (texture 1036) is drawn every frame by sky shader `0fbe8910e033d2db` from two constants only,
    the capture light's sky and ground colours x 1.5: mix(ground, sky, clamp(0.5 + 0.5 sign(y) |y|^0.33)) for a
    direction of world height y, 128 x 128 a face, halved to 64, then halved again for each mip (its faces' ranges in the
    dump's images.txt agree). So the pictures do not depend on where Link is (and Draft_008 redrawn in another session
    came out byte for byte the same). `TOTK_DUMP_TEX=<texture id>` makes the dump write a texture (its first layer).
  - The materials (G-buffer shaders `e87028127d719c3a` and variants): the albedo is the `_a0` texture (BC1 sRGB); the
    normal map `_n0` gives the tangent-space normal in red and green ((v x 255 - 128) / 127; bitangent = cross(n, t) x
    the tangent's sign) and the gloss in blue (its bits 2 to 7 into the normal target's fourth byte); the metalness
    comes from the `_mt0` map's red, or is 0, or 1 in a variant (`26328d3a8a38ad63`, the Control Stick's
    Mt_Metal_ZonauParts_A and phong27: selected by a material option, whose names are 64-bit hashes in BFRES v10 and
    were not decoded, so the app draws those two as not metal); the emission is the `_e0` map's red squared x a colour x a
    strength (c11[12] x c11[30].y). Which texture feeds which sampler is the material's sampler dictionary (FMAT +0x38:
    `_a0`, `_n0`, `_mt0`, `_e0`, `bfres.py` 'samplers'); a common texture (`CmnTex_<hash>`) may stand in, read through the
    channel order in its header (bytes 0x14 to 0x17: 0 to 3 a channel, +8 on sRGB maps, 4 zero, 5 one), as the GPU's
    texture views in the dump show (a white 1 1 1 1, a flat normal r r 1 1). `app/partmodel.py` FORMAT 4 exports the
    normal and metal maps and the tangents. The emission colours and strengths were read from the running game for the
    four glowing Zonai materials of the dumped build (Zonai light (0.09, 1, 0) x 0.4, power marks (1, 0.45, 0) x 0.5 and
    (0.09, 0.8, 0) x 0.8); they are not in the models' parameters, animations or the actors' SpecialParts parameters, and
    where the game takes them from was not found; other materials fall back to their parameters' floats 64 to 66 x 0.4.
  - The lighting is a line-for-line transcription of `7b00a8395fc831d1` (the class every build pixel of Draft_008 uses:
    the G-buffer's class byte is 0 there), the tone map of `9a7d2274e5abdf27`; the bloom pyramid's largest value is
    0.0046 (linear) and is left out. The anti-aliasing pass (`cdc2bba1ab096d54`) is FXAA 3.11 in its quality form, and
    it is not edges only: on Draft_008's frame it changes 31% of the build's pixels and takes 43% of the pixel-to-pixel
    detail out. It is in the app (`B3_FXAA_FS`): its search steps (one pixel, then 1, 1, 1, 1, 1, 1.5, 2, 2, 2, 2, 4,
    8), -1/12 and its sub-pixel blend (smootherstep x 0.75) read from its bank c1 in shader-programs.bin; its luma
    weights and thresholds sit in a constant buffer the dump lists wrongly, so the transcription was run on the dump's
    own input frame: Rec. 601 weights with FXAA's standard thresholds (0.166, 0.0833) give the game's output frame
    within 1.10 levels rms (4.53 without the pass; 0.15 gives 1.09, not told apart). The picture is drawn at a fifth
    of the game's output size (`totk.ini` output_res, `/api/autobuild/picturesize`), then resampled in linear light and
    sRGB-encoded (the game's enlarging is bilinear: from its own last pass that gives its Draft_008 within 1.36 levels
    rms); the app hands the page 640 x 360 (the cards show it up to 320 page pixels wide, 640 screen pixels on a
    high-density screen), each pixel the area-weighted mean of the pixels it covers when smaller (`B3_OUT_FS`).
    Jagged edges, reported by the user twice on 2026-11-16: first from one bilinear sample per pixel of the 768 x 432
    picture (most of it skipped), then from the missing anti-aliasing pass (the drawings had two to three times the
    game's pixel-to-pixel detail). Measured after both fixes, as the mean |Laplacian| of the luma at 320 x 180 against
    the game's pictures: inside the builds 0.93 of the game's, along the outlines 0.77 (the Korok backpack aside, no
    build busier than the game's at its edges); drawing at twice the game's size (`BUILD_SUPER` 2) gave more detail
    but a larger error, so the app draws at the game's size. Two pitfalls met while measuring: the app's copies of the
    game's pictures follow the game, so a capture run at 1280 x 720 replaces them with 720p pictures (with about 2.3
    times less detail than the 4K ones; the Autobuild menu then redrew them at 4K after their files were deleted); and
    the page caches `/api/autobuild/pic` (fetch with a changing query when comparing).
  - Not read: the shadow map's framing (the game's is a perspective view of the light fitted to the build by rules not
    found; the app's is orthographic round the build's box, with the game's 5 mm bias and its texel density); the Key
    Crystal's own shader (`3c606ea9b911f8fe`: a dissolve and a parallax layer whose constants are past those the dump
    lists): drawn tinted by its c11[12] and whole, without its glow; translucent glass (the Zonai container), drawn
    opaque.
  Checked stage by stage against the dump at 256 x 144 (Draft_008's build, outline overlap 0.991): without the crystal,
  the albedo is 12.3 levels rms from the game's G-buffer and the normals 18 (texture detail: the exported maps are
  capped at 256 pixels), the lit picture 22.4, the tone-mapped one 16.5; the lighting itself, as the median ratio of lit
  colour to albedo, is the game's within 2% (7.59, 5.83, 6.02 against 7.45, 5.70, 5.89). Against the game's own
  pictures of the player's 25 builds (interior pixels; each drawn at the size the game drew it, 768 x 432, Draft_008
  256 x 144): mean 26.2 levels rms, from 39.9 with the fitted look; better on 22 of 25, worse on three. After the
  anti-aliasing pass, against the pictures the game redrew at 4K (all at 768 x 432): mean 23.6, outline overlap 0.986
  to 0.999 (the backpack 0.73). Per build, before the anti-aliasing pass (the picture's key, rms before -> after,
  outline overlap, parts):
    a92a   21.1 ->  10.6  IoU 0.988  Small Wheel x2
    7e94   26.2 ->  25.1  IoU 0.991  Ancient Ball, Hover Stone
    e390   29.0 ->  22.9  IoU 0.992  Ancient Ball, Hover Stone
    70bb   17.0 ->  16.4  IoU 0.992  Stone Rectangle, Hover Stone
    c093   14.8 ->  17.7  IoU 0.990  Stone Rectangle, Hover Stone
    ebe0   26.7 ->  29.9  IoU 0.991  Ancient Ball, Hover Stone
    a032   42.3 ->  38.8  IoU 0.990  Ancient Ball, Hover Stone
    751f   35.9 ->  35.0  IoU 0.820  Steering Stick, Fan x2
    fa98   27.3 ->   8.1  IoU 0.990  Wood Square x3
    abb3   20.4 ->   6.0  IoU 0.990  Wood Rectangle, Lumber
    ab10   28.9 ->  15.0  IoU 0.976  Wood x2, Balloon Envelope
    1cfc   22.0 ->  12.6  IoU 0.990  Apple x2, Lift Generator Wing A 01 Mini Game
    6054   80.4 ->  90.7  IoU 0.729  Apple, Korok Carry Passenger Pair
    1405   46.0 ->  23.3  IoU 0.988  Zonau Container, Steering Stick, Small Wheel x2
    180b   51.8 ->  29.9  IoU 0.979  Zonau Container, Small Wheel x2
    cbab   53.9 ->  33.1  IoU 0.983  Zonau Container, Small Wheel
    5ef6   63.4 ->  35.9  IoU 0.992  Zonau Container, Small Wheel x2
    cb22   44.0 ->  23.1  IoU 0.990  Zonau Container, Small Wheel x3
    c82b   53.4 ->  24.0  IoU 0.990  Zonau Container, Small Wheel
    b4e3   50.7 ->  24.4  IoU 0.991  Zonau Container, Small Wheel
    aca5   52.7 ->  26.7  IoU 0.981  Zonau Container, Steering Stick, Fan x4
    299e   39.0 ->  24.4  IoU 0.977  Zonau Container, Steering Stick, Fan x3
    7b69   39.3 ->  22.2  IoU 0.983  Zonau Container, Steering Stick, Fan x2
    0081   31.8 ->  26.1  IoU 0.972  Steering Stick, Fan x2
    191d   78.5 ->  32.3  IoU 0.990  Zonau Shrine Key Crystal, Steering Stick, Fan x2
  The last stretch (2026-11-17): the remaining error ranked by material first (each build drawn with one material left
  out, the error over the pixels that changed; `cache/work/build_capture/harness.js` abAttr, the "before" numbers in
  `refs_4k/before_2026-11-17.txt`): the Zonai container's insert and glass 44%, the Korok backpack 19%, the Hover Stone's
  panel 11%, the Ancient Ball's band 11%, the fan's body 5%. Then, from a capture of the Ancient Ball + Hover Stone build
  (frame 2250, `cache/work/build_capture/dump2250/`: its constants, shaders and the materials' full constant buffers read
  from memory; its pictures were lost to the dump's 2 GB cap, filled by the logged frames), stage by stage, the 25
  builds' mean against the game's 4K pictures (`refs_4k/`):
  - 23.6: the starting point (FXAA in).
  - 20.5: the layered materials (`BUILD_LAYER_READ`): the Hover Stone's panel (shader 9ff2037c6a0abffb) and the
    Ancient Ball's band (bf10feafc81cb7c4) show a second albedo (`_a1`) where the first's alpha is low, times the vertex
    colour's alpha (`_c0`), seen through a height map (`_gn0`, parallax by the view in the tangent frame), and glow by
    that weight^4 x the emission map x a colour x a strength (c11[13], c11[30].z, c11[30].w = 4, c11[25].zw and
    c11[26].xy, read from memory: green (0, 0.83, 0.39) x 1 and orange (1, 0.5, 0.05) x 6.76 to 7.60, the band's
    strength changing between frames: their mean). Hover Stone and Ancient Ball builds 12 to 37 -> 7 to 12. partmodel
    exports the second UVs, the vertex colour's alpha and the two maps (FORMAT 5; 8 now, with the faces and 'custom'
    entries below).
  - 20.0: decals (render state 'seal'): the game draws them over the G-buffer in a pass of their own (frame 2250's
    pass 56719, shaders f41e0c9df32c4989 and 4c968d68f3107269), reading copies of the G-buffer and mixing by a weight
    (the decal's albedo alpha; the vertex colour's alpha for the Hover Stone's edge, the one decal seen drawn by the
    second): albedo and normal (decoded, mixed, normalized) by the weight, the gloss toward the decal's, the metalness
    the surface's x (1 - weight), the emission toward the decal's (the first shader only); at weight 1 the decal's own
    values. The app does the same from copies of its targets (after the reviewer found that a plain blend kept the
    surface's metalness under decals: 18.16 with this, all other stages in).
  - 19.6: the Hover Stone's gear head (Mt_Metal_ZonauGearHead_A) is drawn by the metal = 1 variant in that frame: 30 to
    46 levels too red before.
  - 19.35: the textures' own mip levels (partmodel TEXTURES 6: every level the file holds, `<name>.<level>.png`): an
    alpha-cut texture keeps its holes at every level (a quarter of the fan fence's texels below half alpha at each),
    where averaged levels close them.
  - 18.35 (18.16 with the decals' mixing above): back faces culled on the alpha-cut materials (render state 'front' on 96 of the 97 materials): the fans'
    slots showed their own back faces (751f 18.3 -> 9.6, 0081 19.3 -> 9.8). On the opaque materials too it made every
    Zonai container build 12 levels worse: their open inner panels show their dark faces once culled, where the game
    covers them with its glass (render mode 'custom', blended after the lighting by a shader not captured) and their
    glow (a layered emission, its constants not read); so those stay two-sided until the glass is captured.
  Per build now (mean 18.16): a92a 2.6, 7e94 6.8, e390 7.6, 70bb 2.5, c093 3.0, ebe0 11.8, a032 10.3, 751f 8.6,
  fa98 2.2, abb3 1.8, ab10 10.1, 1cfc 5.7, 6054 89.4, 1405 22.1, 180b 30.3, cbab 33.6, 5ef6 34.9, cb22 23.1, c82b 24.7,
  b4e3 25.0, aca5 22.1, 299e 19.5, 7b69 18.3, 0081 8.7, 191d 29.2 (outline overlap 0.985 to 0.999, the backpack 0.73).
  Still not exact: the Zonai container's glass and glowing insert (two captures at its redraw missed: the game writes
  the picture's file several frames after drawing it, and logging, which would catch it, fills the dump's image cap);
  the Korok backpack (drawn from its physics' "_Object" model, placed apart from the game's and untinted: the game
  gives it a random Korok colour); the Key Crystal's own shader (tinted only); the Steering Stick's handle, which the
  game shows in another pose (its gold metal part covers it there; every part is kept at rest); the Ancient Ball's
  pulsing glow (the mean of two frames' strengths); the shadow map's framing.
- Icons: the window's is the game's Travel Medallion map marker, made from the player's own game files on the first run
  (`app/appicon.py`, also the page's favicon, so a Chrome app window shows it too); the program file's is the app's
  own drawing (`tools/make_icon.py`), as it ships with the program and so carries no game art.

`app/server.py [port]` runs only the server (default 8765), for opening in any browser.

Not done yet:
- **The Depths reveal** is the game's own, formula and inputs (2026-11-10): the formula is its shader, the inputs
  are the table it hands that shader, caught in memory while the mask was drawn (`spike/maskwatch.py`; rules and
  what is still open in `web/mapgl.js` and `PLANNED.md`, Test report, 1). The code that fills the table is not found;
  the rules were read off three captures and rebuild them exactly. What was known before: the game draws the dark mask at run time (shader
  `MinusFieldMapMask`, input `cCenter_Radius`) as metaballs: one per lit lightroot, scaled per lightroot
  (`ModelSceneExtensionParam/Default`'s `MinusFieldMapMaskParam.ArrivalPointMaskParam`, 152 entries by CheckPoint
  number: most 1.0, some 0.75 to 2.0), plus 11 extra ones that join groups of lightroots (`ExtendArrivalPointList`:
  a position, a radius of 1.2 to 10 and the lightroots each belongs to). The base radius and the threshold are in the
  game's code, not found yet; a save with lightroots still dark is needed to check them (the black areas left on a
  fully lit map are in the map tiles themselves).
- **Link's horse, partly.** Shown where it is, with the game's horse icon (`PaMapIconHorse_00`): the game's record of
  where the horse is (`Live.HORSE`, the live copy of the save's Vector3 `0x3E8BF898`) follows it a second or more
  behind, so the map follows the horse itself, every frame: its position calculator (`Live.HORSE_CALC`, found by
  scanning memory for that object type, a few seconds after the app starts, and taken as the horse nearest the
  record), with the record as the fallback until it is found. Hidden from the moment he
  mounts to the moment he gets off (`Live.RIDING`, two words of Link's object that are 1 just then), and while it is
  in a stable: put there just now, when no horse's calculator is in memory near the record although Link is within 120
  units of it (where the horse would be loaded), or as the last save tells (Int `0x8843D8D7`, the horse that is out,
  -1 for none) while the record has not moved since.
- **Pins' beams.** A pin set from the app shows on the minimap at once and on the game's map when it opens, on the
  ground as the game's map sets one; the beam of light only a scope-placed pin gets is started by the game's own code
  (see Live memory), which the app cannot run.
- The Light Dragon's mane is part of its model and is drawn; the separate `Enemy_Dragon_Light_Hair` actor is the
  piece the game makes only for cutscenes (`HairForEvent` in its ActorHolderParam), so the flying dragon has none.

### Sharing it: `dist/TotK-Notes.zip`

`build.py` (see its header for the build environment) makes `dist/TotK Notes/TotK Notes.exe` with its Python,
pywebview and files, the licence and the notices, zipped as `dist/TotK-Notes.zip`. It holds no game data. Unzip anywhere and run `TotK Notes.exe`:
- The game folder (the recomp's, with `romfs/` and `totk.exe`, or UltraTears', with `data/romfs/` and
  `UltraTears.exe`: `app/totkfmt.py` GAMES) is taken from a running game, else picked in a folder dialog once;
  `--choose` picks it again. A folder with none of those layouts can still be used: the picker then asks for the game's
  data and the saves (found under the folder, else pointed to), and keeps them in config.json's `custom` list
  (`totkfmt.custom_games`; the map and progress work, the live readings as the build allows). The gear in the panel's
  header does the same without `--choose` (`/api/game`, `/api/game/choose`, `/api/game/forget`, `/api/game/program` for a program named by the player, and
  `/api/game/report`; app/gamesetup.py). The running game is found by program name (`totkfmt.game_exes`), else by a
  program that lives under a folder the app knows the game by (`totkfmt.game_pids`). The romfs can be packed (`romfs.bin` + `index.json`, as both have it) or extracted to
  plain files; `romfs-patches/` replaces files as it does for the game. Both are TotK 1.4.3, so the data built from
  one serves the other: the saves (`profile/save` or `userdata/save`) and the live game follow whichever runs, else
  the one that ran last (`last_game` in config.json).
- The first run builds the app's data from that folder (`app/firstrun.py`: game data list, actors, markers, icons and
  fonts, tower regions; about 20 s) into `%LOCALAPPDATA%\TotK Notes`, showing its steps in the window. Map tiles are
  decoded as they are first shown. Data built by an older version is built again.
- Saves are read from `<game folder>/profile/save` (another player's of the recomp's four from the folder its totk.ini names:
  `totkfmt._of_profile`). Link's live position and the dragons' are read through the game's
  globals, found again in the running game's own code on every start (see Live memory), so a recomp built from another
  game version works too as long as the recomp keeps the Switch's memory layout (guest addresses = host addresses).
  Where they cannot be found the panel says so and the map works without the live arrow.

## Spike (`spike/`)

| Script | What it does |
|---|---|
| `harvest.py` | Recovers save field names: hashes strings from the game files, keeps those that match GameDataList. Writes `names.tsv`, `gdl.pkl`. |
| `actors.py` | Collects every placed actor of the surface, Depths and shrine interiors into `actors.pkl`. |
| `importer.py` | Builds `cache/markers.json`. `importer.py tiles` runs `tilerules.py`. |
| `tilerules.py` | The game's own rules for which variant of each map tile it shows, into `cache/tile_rules.json`. |
| `xref.py` | Reads the game's code offline (`cache/work/main.bin`): strings, the code that loads them, functions. |
| `report.py [slot]` | Prints a save slot's basics (hearts, rupees, position, shrines ...). |
| `progress.py [slot]` | Counts done markers of each type in a save. |
| `memprobe.py` | Reads the running game: `track` follows Link's position through the `chains.txt` its `chains` command writes. |
| `overview.py LAYER ZOOM [types]` | Stitches one zoom level and plots markers, to check alignment. |
| `astc.c` -> `astc.dll` | ASTC decoder + Switch block-linear unswizzle, and the closest maps without their squares (`llvm\bin\clang.exe -O2 -shared -o astc.dll astc.c`). |

`app/firstrun.py` runs a fresh import (what the packaged app does on first run): the game data list, `actors.py`,
`importer.py`, `importer.py ui`, `importer.py tiles`; intermediate files go to `cache/work/`. `harvest.py` (field names
for investigating saves) is separate. `importer.py ui` writes the game's map icons into `cache/icons`, its UI fonts
into `cache/fonts`, and `cache/icon_parts.json`.

### Map icons as the game draws them (`app/iconparts.py`, `app/layout.py`)

Each map icon is a UI layout part in `UI/LayoutArchive/Common...blarc` (`PaMapIconDungeon_00.bflyt` and so on):
stacked pictures, each a texture tinted by its material colour, with glows added on top. States are frames of the
part's animations, which the game picks: `PaMapIconDungeon_00_Color` frame 0 orange (found), 1 half blue
(opened), 2 blue (cleared); the same for Skyview Towers; `PaMapIconCave_00_Pattern` picks the S/M/L cave stamp;
`Loop` animations pulse the flash and glow layers. `iconparts.py` turns the layouts and animations into
`cache/icon_parts.json`, which the map draws layer by layer.

Everything the drawing needs comes from the files, not from names: pane positions and scales (multiplied down the
pane tree), each material's blend block (none: alpha over; Add/SrcAlpha/One: added glow; Add/DestColor/SrcAlpha:
the view cone, which brightens the map under it), its TEV stage (the glows combine their shape with the grey cloud
texture Kumo64: colour Replace takes the cloud, alpha Modulate keeps the shape), the second texture's transform and
its scroll from `Loop`, and each texture's channel selector (masks read as white with their value as alpha, the cloud
as opaque grey). Layout animations run at 30 frames a second, TotK's rate: Link's arrow flashes white and bursts its
glow once a second. Lightroots are the shrine part with `IconType` frame 1 (`ArrivalPoint` textures).

More from the files, checked against screenshots of the game's own map (`spike/gamectl.py` takes them and sends
keys; the recomp's default keys are in `runtime/libtotkrt-v2.a`, `input_map.o`: W A S D move, arrows camera, M map):
- Colours: layout colours are linear and the UI is written in sRGB, so the place names' (110, 90, 35) shows as
  (176, 159, 104), measured. Materials are lerp(black, white, texel) with both colours.
- Icons rest at their `Select` frame 0 (the small icon, soft glow); frame 1, the map cursor's, is the large one with
  the shimmering glows. Pane visibility is per pane (the player's hidden large arrow set stays hidden).
- Pane origins: the view cone's picture has its origin at its bottom edge, so the cone's tip sits on Link.
- Place names: `PaAppMapName_00`, fonts `nintendo_NTLG-DB` and `Nin-ZeldaBotW-Ancient`; which places are named, and
  how, comes from the location table `RSDB/Location` (category, parent, icon override), and where from the place's
  marker for the map's zoom level (`IsTargetZoomLevelNear` at the game's opening zoom, matched to the pixel). How the app
  draws them: "The names, alike at every fraction of a pixel", below.
- The camera: 12 bytes after the position in `[main+0x3a757f0]+0x2c8`; it circles Link at a fixed distance when
  the camera turns (checked by turning it).

- The layout archive carries the GLSL sources of TotK's own layout shaders (`bgsh/*.glsl`, chosen per material by
  `CombinerUserShaderVariation.glsl`) next to the compiled `__ArchiveShader.bnsh`. The alpha exponent seen in some
  compiled programs is `AlphaBoost_00/01`: pow(alpha x ExUserData0, ExUserData1). The map icons' materials use no user
  shader (no combiner flag), so they are drawn by the standard combiner: colour lerp(black, white, texel) x vertex
  colour, alpha multiplied straight through. Translated with the recomp's `totk_xlate.exe`, read with SPIRV-Cross.
- Added glows (blend Add/SrcAlpha/One) are summed in linear light, as the game's GPU does on its floating-point target (r11g11b10f: the frame dump, 'The map's view cone'), and
  added to what lies under them in linear light too (the icon's own pictures, else a typical map colour). Adding in
  sRGB instead made faint glow tails far too bright and wide (linear 0.003 is 10 sRGB levels). Checked on a cleared
  shrine at rest (within about 11 levels per channel, ring by ring) and under the cursor (the inner glow matches; the
  outer tail still reaches a little further than the game's).
- Loop animations include the panes' scale (exported as `sx` / `sy`), so the rings that pulse in the game's loops
  (the quest's beam ring, the Attention rings of statues, labs and fountains) grow as they do there.
- Addison signs have no map icon in the game: they are drawn as a cave stamp with the portrait of Hudson painted on
  the sign boards Addison holds up, cut from the boards' own texture (`TexToGo/Wood_CraftSignBoard_A_Alb`) by the
  importer, in its own colours (the stamp's brown tint leaves only a silhouette).
- The beam rings (the warp's, the quest marker's, an icon chosen) use their materials' thresholding alpha
  interpolation (flag bit 18 of the material, set on those three alone): the alpha is how far the texture's alpha lies
  from the black colour's alpha to the white's, so as the animations raise the black alpha the ring's fainter
  stretches drop out first and it breaks into turning arcs, as in the game, instead of fading evenly.
- Two textures are combined by the UI library's built-in shader, which the game program carries
  (`ui2d_BuildinShader_Nvn_Binary`, a BNSH at main+0x3996000 in this build; found by its name, 42 programs: none, one,
  and two textures in each of the 12 combiner modes, three groups). Translated with the recomp's `totk_xlate.exe
  --serve`, read with a small SPIR-V reader on Khronos' grammar files (2026-11-10). With t0 the first texture: Replace
  mix(t0, t1, t1.a), Modulate t0 x t1, Add t1 x t1.a + t0; the alpha is the larger of the two in every mode, the
  smaller when bit 7 of the material's shader word is set; then colour x (white - black) + black (the threshold's
  alpha through the same two constants), clamped alpha, times the vertex colour. `web/gl.js` says which materials
  take the smaller and how that was settled (the quest ring recorded in the game and drawn pixel by pixel).
- States combine: a picture placed by two animations (the Korok's `Type` x2 picture, then `Select`'s 1.6 scale)
  takes both, sizes multiplied and offsets scaled, not the last one alone.
- Hover: icons with a `Select` animation use its frame 1; the cave stamps (caves, wells, chests, Addison signs) have
  none and do not change under the game's cursor, so they and Bubbul gems grow by 1.4, the Zonai relief stamp's
  `Select` scale. The hovered icon is drawn above the others.
- Koroks and Bubbul gems are collectibles: at their full look until collected, then with the check mark of the game's cave
  stamps (`markers.js` `checkSpec`; at first they were faded until collected, without one). Caves, wells, Addison signs and
  chests keep the game's cave check mark when done.

Calibrated on the game's map rather than read from files (the game's code decides these): the player part is drawn
2.1 times its layout size, and the label fonts' own sizes are 33 and 23 pixels. Markers carry a `state` test where the icon depends on
more than done or not done (shrines: DungeonState Hidden, Appear, Open, Enter, Clear; lightroots: lit; towers:
open, activated).

Coordinates are shown as the game shows them: x, then -z (north), both truncated, then (int)(y - 106 + 0.5) (height above the
sea: rounded above it, rounded towards zero below it); four digits each. Checked against the game at two heights on
the surface and one in the Depths (y -374.14 shows -0479).

### Icon textures' smaller levels (`web/gl.js` glIconLevels, 2026-12-21)

The player saw a one-pixel yellow line outside the stamps' dark outline (the sword and the other symbols; 1.4.0 e).
What the game does, from its files and a frame of its own map:
- Every texture of the layout bank (`timg/__Combined.bntx` in `Common.Product.140.Nin_NX_NVN.blarc`) has one mip
  level: all 1,236, read from their BRTI headers (the u16 at +0x16). The recomp's frame dump shows the map's UI samplers
  as "mag L min L_mipN" with "levels 1": the game reads the full-size texture bilinearly, whatever the size drawn. At
  4K it draws the 38-unit stamp 76 pixels across from its 72 x 72 texture, so it never shrinks one.
- The stamps' textures (`MapIcon*_72x72^w`, ASTC 4x4 sRGB, channels R G B A) keep colour in their transparent texels:
  black in the ring next to the symbol, white from two texels out (the mean of each of the 10 stamps' transparent
  texels by distance from the symbol: 0 at one texel, 74 to 211 at two, 109 to 231 at three). Bilinear sampling
  reaches one texel, so the game never mixes that white into what it draws. Measured on the game's 4K screen (a skull
  stamp's left edge, outside in): map (56, 43, 7), one pixel (77, 63, 4), the outline (96, 79, 1) x 3, one pixel
  (133, 124, 35), the symbol (246, 246, 95). The outline is the material's black (30, 20, 0) as linear light;
  (77, 63, 4) is the map and the outline half and half. No yellow.
- The app draws icons at the game's proportions in a lower window (`iconScale`: the window's height / 1080), so
  usually smaller than the game's 4K, and WebGL then samples the texture's smaller levels. Those were the browser's
  `generateMipmap`, which averages the colours alone: a texel half covered by the outline and half by the hidden white
  came out grey at half alpha, and the stamp's material (yellow for white) made it a yellow rim; on the second level the
  white came in through bilinear sampling of the fully transparent texel beside the edge, from the third in the visible
  texels' own average too.
- Now the levels of a layout texture are made as the game's picture would shrink: each texel the area average of the
  ones it covers, colour weighted by alpha, in linear light for an sRGB texture, a fully transparent texel taking its
  visible neighbours' colour (so bilinear sampling within a level mixes in no colour that is not there), odd sizes by
  each texel's covered share. Weighting by the texture's alpha is the composite's own weight because no icon material
  that varies in colour has a black alpha above 0 (checked over every layer and state in `icon_parts.json`). The
  first level stays the game's own bytes.
- Not needed where the browser's levels are the same: the bank's `^s` (896) and `^d` (33) textures have the channel
  selector (1, 1, 1, R), white in every texel, and its `^r` (15) are (R, R, R, 1), opaque.
- Checked in the page on the game's map brown: at 2 device pixels per layout unit (the game's 4K) the skull's edge row
  is (59, 46, 6) (77, 62, 4) (96, 79, 0) x 2 (97, 80, 1) (133, 124, 35) (246, 246, 95), the game's within two levels;
  pixels bordering the background lighter than the outline, over the 10 stamps at 4 sub-pixel places each, before and
  after: at 1.5 device pixels a unit 75 and 0, at 1.25 196 and 0, at 1.0 538 and 0 (up to G 109 against the outline's
  79); at 0.9 a handful remain at G 82 to 83, where the outline is narrower than a pixel and an edge pixel holds some
  of the symbol. Cost: the first view's 232 textures, of which 97 (950,000 texels) get levels made here: 25 to 34 ms
  and 4 to 5 ms of reading back, once per texture as it is first drawn (90 to 120 ms for all 232).
  `spike/test_iconlevels.js` checks the rules on made-up textures and on the stamp's own (7 planted bugs caught).
- Trilinear filtering still mixes the first level's colours unweighted with the second's, and the first level keeps
  the game's hidden white. Measured whether that leaves a fringe: the stamp drawn at 5 device pixels a unit (the game's
  way, the first level magnified) and averaged 4 x 4 in linear light, against the map's own drawing at 1.25 (and at
  1.5, 1.0): in the ring outside the outline the drawing is within 0.6 to 1.5 levels of that on average; with the
  hidden texels made dark (a copy of the textures through a canvas) the same within 0.2, the worst pixels unchanged
  (those sit on the outline, where filtering blurs in some of the symbol's yellow, either way). Not worth changing the
  first level for.

## Dragon models (`app/dragonmodel.py`, `app/bfres.py`, `tools/mc_decode`)

The full-detail models: `Enemy_Dragon` for the elemental dragons (24,788 triangles; their actors name its distant
version `Enemy_Dragon_Far`, 7,774, with the same skeleton) with the `Enemy_Dragon_Animation` project's `Wait` loop
(320 frames); and `Enemy_Dragon_Light` (60,674 triangles; the flying Light Dragon's actor names it as its model
project, `Enemy_Dragon_Light_Far` being its distant version) with `Enemy_Dragon_Light_Animation`'s `Wait`. All four
on screen take about 1.4 ms a frame. Their textures (up to 4096 x 2048) are taken at the largest mip up to 1024. Models are `.bfres.mc`: a 12-byte MCPK header, the BFRES as a zstd frame
without its magic, then FMSH, the vertex and index buffers in Nintendo's MeshCodec. Those are unpacked by
`tools/mc_decode`, [dt-12345/MeshCodec](https://github.com/dt-12345/MeshCodec) with a one-file front end, built with the
recomp's own Clang (`tools/mc_decode/build.sh`). It is GPL-2.0, so TotK Notes runs it as a separate program and ships
it with its licence and the source location; the app's own code stays its own. Its output matched, byte for byte, the
Light Dragon's model as the game holds it in memory.

`app/bfres.py` reads BFRES version 10 (layouts in its docstring, worked out against the files and the game's loaded
copy): vertex buffers (attributes use only as many components as they need, the next one can start in the rest),
shapes, the skeleton (Euler rotations; a vertex's `_i0` indexes the smooth-then-rigid matrix list), material texture
names, skeletal animations (cubic curves, 16-bit keys, translation targets at 0x10 and rotation at 0x20) and
material animations (FMAA: colour, shader parameter, texture SRT and texture pattern animations; parameters are
named by hash in this version). A rigid shape's single bone index past 255 has its high byte in the attribute's
second component (the Light Dragon's eyes and antlers). Textures are TexToGo `.txtg`: each mip a zstd frame,
block-linear, BC1 or BC3 by its size. The models' UVs count v from the bottom.

How they look is the game's, from the material animations beside each model (`Enemy_Dragon.anim`,
`Enemy_Dragon_Light.anim`): `Dragon_Color_ftp`'s frames (Fire 0, Ice 1, Electric 2) give each elemental dragon its
body, horn and eye textures; the `EmmMskScroll_*_fcl` and `Dragon_Light_Luminance_fcl` colour animations give the
colour each material's emission map glows in (Dinraal orange, Naydra cyan, Farosh a flickering yellow-green; the three
share Dinraal's emission maps) and the matching `_fsp` animations its brightness. Every material is opaque with no
alpha test (each one's render info says so); the body albedo's alpha marks where the belly scales show instead
(`Scale_Stomach_Alb`, on the second UVs).

The first run writes `cache/dragons/` (about 15 MB): `dragons.json`, a `.bin` per model (vertices weighted to the bones
they use, and every other frame's skinning matrices) and the textures; `web/dragon3d.js` draws them.

## Cache (`cache/`)

### `markers.json`

```json
{"format": 1, "game": "1.4.3", "markers": [
  {"type": "shrine", "name": "Ukouh Shrine", "layer": "sky", "pos": [x, y, z],
   "done": {"enum": <hash of the shrine's DungeonState field>, "is": <hash of "Clear">}}
]}
```

- `type`: shrine, lightroot, tower, korok, korok_carry, bubbul, cave, well, chest, addison, location. Chests inside
  shrines and temples sit at the shrine's or temple's place on the map, named "Treasure chest · <shrine>".
  Addison's "done" test (his per-object flag) is not yet confirmed in game.
- `layer`: surface, sky or depths
- `pos`: world coordinates; the map uses x (east) and z (south)
- `done`: a test against `progress.sav`, with fields as the save's murmur3 hashes:
  - `{"bool": field}`: a Bool field is true
  - `{"enum": field, "is": value}`: an Enum field holds that value's hash
  - `{"flag": key}`: the per-object flag (Bool64bitKey) with that key is set
  - `{"any": [...]}`: one of several tests
- `puzzle`, `obj`, `link`, `from` (korok and korok_carry only): the Korok's puzzle kind (the game's name), its
  object (an actor, drawn in the tooltip), the other end of its line, and where a carried Korok sits; see below.

### The Room of Awakening's icon (`importer.py own_warp`, 2026-12-02)

The user saw the room's icon away from where the game's map shows it. The place `StartPoint_WakeupAltar` has no
`LocationMarker`; its only placement is a `LocationArea` in `Sky/StartIslandMerge2_Static` with Scale 1000 (a box of
half size 1000 over the whole Great Sky Island, present only while `Firstskyisland_OnDispLocationName` is false), at
x 349.7, z 1200.9, and the app drew the icon there. The room is 550 units south of that (z grows southward). The game's code pairs the place
with a warp position of its own: the strings `StartPoint_WakeupAltar` (main+0x2CD4535) and
`WarpPos_StartIsland_WakeupAltar` (data, main+0x371F1E0, in a table beside `WarpPoint_BlueprintShrine`, `HatenoLabo` and
`HatenoAncientCivilLabo_WarpPos`). The files put the room's fast-travel point `DgnObj_WarpPoint_Zonau_A_02` at
(369.5, 2386.5, 1752.6), exactly on one of the two `StartPos` named `StartPos_StartIsland_WakeupAltar` (the other at
341.7, 1757.3). The icon now sits on that warp point (`OWN_WARPS`: the place's start position name; the warp point
within a unit of it). The map code that sets the icon's position itself (the icon panes are made in main+0x3F2070,
`Pa_StartPoint_%02d`) was not traced; the player compared the app's map with the game's at the room, close up:
the same place (2026-12-02).

### Chest contents (`importer.py chest_loot`, 2026-11-24)

What a chest holds is its actor's `Dynamic.Drop__DropActor` (1531 of the 1572 chests over every map the app reads;
the other 41 name nothing), with `Drop__DropActor_Attachment` the material fused to a weapon (97). Named by the game's
own text: `ActorMsg/*.msbt` `<actor>_Name`, the pouch's first (1323 of them directly). The rest:
- Bundles and piles (`BombFruit_Bundle_B`, `LightBall_Large_Pile_A_01`, `SpObj_Rocket_Capsule_A_01_Bundle_A`, 208 in
  all, most with no actor pack of their own) are rows of `RSDB/PouchActorInfo.Product.143.rstbl.byml`: `BundleActor`
  (the item) and `BundleActorNum` (how many: 5 Bomb Flowers, 3 Rockets, 10 arrows). An actor pack's own
  `PouchContentParam` says the same where there is one.
- Old Maps (`Obj_TreasureMap_NN`, 31): the game names only `Obj_TreasureMap_00` ("Old Map").
- Ready-made dishes (`Item_Cook_C_17_Stamina_Lv2` ..., 24): the pouch table gives their ingredients
  (`ReadyMadeCookRawMaterials`), not their effect, and the actors' suffixes are not the effects' names (Stamina against
  StaminaRecover, Silent against QuietnessUp). The effect is the ingredients': each ingredient's pack has
  `GameParameter/CureParam/<actor>` with an `EffectType` (`Animal_Insect_H`: StaminaRecover); the first ingredient that
  has one gives it (2026-11-24: all 14 of the game's ready-made elixirs get one this way, and each has an icon of that
  name). Named as the game names a cooked dish: the effect's word (`StaticMsg/CookEffect.msbt` `<Effect>_Name`,
  "Energizing ") before the kind (`Item_Cook_C_17`: "Elixir"): "Energizing Elixir", "Sneaky Elixir". The Fairy Tonic
  (`Item_Cook_C_16_ReadyMade`) has no effect: its kind's name.
- **Pictures** (`importer.py loot_items`, the tooltip and Quick search): the game's own item icons,
  `UI/Tex/Icon/<actor>.bntx` (6,891 of them), exported by the first run for what the chests hold (283, 2 s more) as
  `icons/Item_<actor>.png`. Every one of the 1531 has one: the item's (a bundle's item), then the fused attachment's;
  a ready-made dish its effect's (`Item_Cook_C_17_StaminaRecover`, as cooked ones) or its kind's; every Old Map the
  first map's (`Obj_TreasureMap_00`) and every Yiga Schematic (`Obj_AutoBuilderDraftAssassin_NN`, 33) the first
  schematic's: the game's icons hold no other of them.
- **The 41 that name nothing** (all looked at, 2026-11-24): 35 inside temples and Hyrule Castle (`LargeDungeon`
  maps: Castle 16, Fire 6, Water 6, Wind 5, Lightning 2) and 6 on the surface that are not meant to be opened
  (`TBox_Field_Stone_CanNotOpen` 2, `TBox_Field_Iron_Opened` 3, `TBox_Field_Iron_Zonau_Opened` 1). Their map entries
  have no `Dynamic` at all, and no other actor links to them. A chest's own pack has a default: its `DropParam`
  (`TreasureBox`) lists `TreasureBox_Normal_Normal`, whose only element is `KeySmall` at 100%. Whether these chests
  really give a small key (the temples are not known to use keys) is not shown: left for a look in the game. The app
  says "Holds: unknown" for them (`web/markers.js lootOf`), so that searching "unknown" lists all 41 (to Pin all).
  The player looked at the 6 on the surface (2026-11-24): the three `TBox_Field_Iron_Opened` are in Misko's Cave of
  Chests, already opened by Priceen and Domidak in that quest; the `_Zonau_Opened` one stands behind a Zonai shutter
  in a Popla Foothills cave (a door opened from the other side, with a rock on a pressure plate); each
  `_CanNotOpen` shares its place with a real chest (a bow, arrows) that opens after the Kara Kara Bazaar part of
  Riju's quest. None of the 6 is a chest to open: the app leaves them out (`importer.NOT_CHESTS`), and "unknown"
  lists the 35 in the temples and the Castle.
- **The 35 were copies, gone** (2026-11-24, 'Dungeon maps' below): every temple and the Castle is in the game's files
  twice, as a scene of its own (`Banc/LargeDungeon/`, the map the 35 came from) and as the copy placed in the world
  that the game plays (`MainField/LargeDungeon`, `MainField/Castle`, `MinusField/LargeDungeon`). The copies' 57 chests
  were already on the map where they stand, each with its contents; the scenes' 59 were drawn a second time at their
  temple's middle (24 of them naming contents, often other contents than the copy's chest at the same spot). The
  importer leaves the scenes out: 1,507 chests, none "unknown" on 1.4.3.

#### What a chest's weapon becomes (`app/levelsensor.py`, 2026-11-24)

The player opened the Hyrule Castle chest at -342, 1093, 260, which the app said held a Knight's Claymore (its
`Drop__DropActor` is `Weapon_Lsword_113`), and got a Royal Claymore. The game turns a chest's weapon into a better one
of its series as the player gets stronger: its level sensor (BotW had one too; TotK's is new code and files).
- **The file**: the Bootup pack's `GameBalance/LevelSensorTargetDefine/Default.game__gamebalance__LevelSensorTargetDefine.bgyml`.
  `PointDefineList` (65): an enemy's GameData Ints by hash (`DefeatedNumGameDataHash`, `DefeatedNoDamageCountHash`,
  `GuardJustCountHash`, `JustAvoidCountHash`, `HeadShotCountHash`; all saved, SaveFileIndex 0), its `Point` (5 for an
  Electric Wizzrobe, 300 for a temple boss, 800 for Ganondorf), and for the bosses `MaxNum` (2) and
  `IsEnableBossPlayerSkillRate`. The rates at the top level: `NoDamageDefeatedRate` 0.5, `HeadShotRate` 0.5,
  `GuardJustRate` 1, `JustAvoidRate` 1, `BossPlayerSkillPonintRate` 0.1, `WeaponAttackPowerRate` 0.0075,
  `EnemyAttackPowerRate` 0.01. `WeaponGroupList` (116 series, `EquipmentType` Sword, LSword, Spear, Shield, Bow): each
  step an `ActorName`, a `ConvertPointThreshold` and a `Plus` (0, 1, 2); the claymores' series is the Traveler's at
  11/15/19, the Soldier's at 16/20/24, the Knight's (`Weapon_Lsword_113`) at 29/33/37, the Royal (`_124`) at 46/50/54.
  `EnemyGroupList`, `AttachmentGroupList` (horns by enemy) and `ShopWeaponGroupList` are the enemies', their fused
  materials' and a shop's.
- **The code** (1.4.3's main, `spike/xref.py`; the field names from the reflection visitors at 0x1da6xxx-0x1daaxxx,
  each `bl <accessor>` beside its name):
  - The param struct: `BossPlayerSkillPonintRate` +0xF8, `EnemyAttackPowerRate` +0xFC, `GuardJustRate` +0x100,
    `HeadShotRate` +0x104, `JustAvoidRate` +0x108, `NoDamageDefeatedRate` +0x10C, `WeaponAttackPowerRate` +0x110.
    A point element: its game data element +0x30, `MaxNum` +0x38, `Point` +0x3C, `IsEnableBossPlayerSkillRate` +0x40;
    its constructor (0x1da8d3c) writes `0xBF800000_0000000A` at +0x38: MaxNum 10 and Point -1 where the file gives none.
  - 0x22bde4, one enemy per call (round robin): its defeats from GameData (0 leaves its entry as it was), capped at
    MaxNum; base = Point x defeats; then for each of no-damage defeats, head shots, guard-justs and just-avoids that is
    1 or more, Point x count x rate. The just-avoids take `GuardJustRate`'s accessor (0x1da7afc), not
    `JustAvoidRate`'s (0x1da7b50): both are 1.0, so it changes nothing today.
  - 0x22b920, the sum: for each enemy whose base is above 0, bonus = guard + head shot + just-avoid + no-damage (that
    order, 32-bit floats), times `BossPlayerSkillPonintRate` where the element's flag holds, then total = (total +
    base) + min(base, bonus) (0x22ba5c, 0x22ba74). Stored at +4; +8 is total x `WeaponAttackPowerRate` (the weapons' level), +0xC total x
    `EnemyAttackPowerRate` (the enemies'). A value at +0x10 of 0 or more replaces the sum (a debug override).
  - 0x21c1498, a weapon by name (via 0x21c1b50, which first tries the enemy and attachment groups at the enemy
    level): in each `WeaponGroupList` series, the first step j short of the last whose threshold is below the weapon
    level and whose actor hash is the weapon's; then 0x21c26d0 gives the first step after j whose threshold is at or
    above the level, else the last step. Its actor replaces the weapon; a `Plus` of 1 or 2 calls 0x21c1f9c, which picks
    a bonus per equipment type with the game's random generator (0xc8b920): the bonus's kind is not predictable.
  - `IsLevelSensorTarget` is a placement field (the reflection of every placed actor, 0x17a19c, beside IsInWater):
    no chest of any map the app reads sets it, so every chest goes the same way.
- **The player's save** (2026-11-24): 7,720 points, weapon level 57.9. The Knight's Claymore: j = its first step (29),
  and every later step is below 57.9, so the last: the Royal Claymore at Plus 2, the weapon the player got. With that
  level, 472 of the 475 chests holding a weapon of a series give another weapon or a bonus.
- **The app**: the importer keeps the tables and each such chest's series (`markers.json` `levelsensor`, a chest's
  `upgrade`); the server works out the weapon level from the slot's save and names what each chest gives now
  (`savestate.chest_loot`: "Royal Claymore with a random bonus", the fused material kept); the page shows it in the
  tooltip and Quick search. It follows the save (each save the game writes), not the live game.
- **Not followed**: whether a chest's fused material is turned too (the enemies' are, by the enemy level, through
  `AttachmentGroupList`; the chest's route to 0x21c1b50 is through virtual calls not traced). The app keeps the
  material as placed. Shrine chests are taken to follow the same rule (no placement field says otherwise; not looked at
  in the game).

### Goddess Statues, cooking pots and cherry trees (`importer.py prays`, `web/core.js` findOnly, 2026-11-30)

Found through Quick search only, as agreed (PLANNED.md "Also agreed" 7): no legend entry, nothing on the map until
pinned. The game's map has no icon for any of them.
- **Which statues:** the ones Link can pray at, as the game decides it. An actor's ActorParam (or its `$parent`'s)
  names an attention sender, and Pray is offered when one of its clients is an `Action` of `ActionType: Pray`
  (`Attention/ClientParam/Statue_Pray`, `Statue_Pray_Large`, `StatueSuper`, in the actor's own pack). On 1.4.3, 18
  Goddess Statues:
  - the 11 `TwnObj_GoddesStatue_A_02` of the towns and stables (no name of their own in the game's text: "Goddess
    Statue" as the others');
  - the three Springs' (`A_10`, each placed twice at the same spot with its `_Courage`/`_Power`/`_Wisdom` copy: one
    marker);
  - the Forgotten Temple's (`TwnObj_SuperGoddesStatue_A_01`);
  - one on a sky island near Joku-u Shrine (`A_04`, through its parent `A_02`);
  - the Temple of Time Statue (`A_01`);
  - the Great Goddess Statue on Great Sky Island.

  Not prayable: the six `A_03` round the Temple of Time's statue (no attention sender). Also prayable but left out
  (not Goddess Statues): the Horned Statue (`TwnObj_DemonStatue_A_01`) and seven statues with no name in the game's text
  (`TwnObj_DemonStatue_C_01`-`06` in the Depths, `FldObj_AmosStatue_A_02` at Lookout Landing).
- **Cooking pots:** every `Item_CookSet*` actor (`Item_CookSet`, `_C`, `_PanOnly` and their `OnFire` lit versions:
  170, all with the game's Cook action, `Item_CookSet_Cook`). They are named as the game's Tips name them ("Cooking
  Pots", `StaticMsg/Tips.msbt Material_06_Name`), and lit or not by the actor's name. The map draws a pinned one with
  the pot's own item icon (`UI/Tex/Icon/Item_CookSet`).
- **Cherry-blossom trees:** `Obj_TreeCherry_A_01` (7) and `_CentralHyrule` (1), named by the game
  (`SheikahCameraTarget.msbt`).
- **Statue and tree icons:** drawn as the chests are, the game's cave-stamp frame with a Stamp Box stamp in it (heart,
  leaf), without its check mark.
- **Ores and Zonaite** need nothing new: their Compendium entries (Ore Deposit, Rare Ore Deposit, Luminous Stone
  Deposit, Zonaite Deposit) are found by Quick search and pinned with their places. The Compendium keeps at most 600
  places an entry (`compendium.py PLACES_PER_ENTRY`), so Ore Deposit (741 placed) is pinned at every second place and
  Zonaite Deposit (5,437) at every tenth.

### Dungeon maps (`app/dungeonmaps.py`, `web/dungeon.js`, 2026-11-24)

While Link is inside Hyrule Castle or a temple, the game's map is the place's own map, a floor at a time. How it is
made, all from the game's files except where said:

- **Which places have one.** `UI/Map` holds only `MainField` (the world's tiles), `MainFieldOpenMask` (the towers'
  regions), `HeightMap` and `LargeDungeon`. `UI/Map/LargeDungeon/` holds five maps: `LargeDungeonHyruleCastle` (1F,
  B1F, B2F, B3F), `LargeDungeonWind` (1F, B1F, B2F), `LargeDungeonFire` (1F to 5F), `LargeDungeonWater` (1F, B1F) and
  `LargeDungeonElectric` (the Lightning Temple: B1F, 1F to 7F), each with an `Outline`; `LargeDungeonSoul_data` (the
  Spirit Temple) is empty, so it has no map. No other place has a map of its own: shrines (`SmallDungeon`), caves,
  wells and the Depths show the world's map. So the list of "other areas where the game shows a different map" is
  these five, and nothing else in the files.
- **The pictures.** `<prefix>_<floor>.bntx` (3000 x 3000, ASTC, with alpha), the outline likewise, and a `_L` twin of
  each at 2100 x 2100 with thicker lines (the same picture, for a far zoom; when the game uses it is not known: the
  app draws the 3000 one). The program loads them by `UI/Map/LargeDungeon/%s.bntx` and `%s_L.bntx` (main 0x20f421c).
- **Floors.** `<prefix>_data.byml`: `Floor_1F` ... with `FloorNumber` (0 the 1F, -1 the B1F), `Texture.Opened` and
  `Type` 0; `Outline` with `Type` 1. `AreaInstanceIds` is empty in all. The game's floor tabs: the map layout
  `AppMap_00`'s `N_MapFloorTab_00`, nine `Pa_FloorTab_NN` parts 68 units apart, the top floor first; their words
  `LayoutMsg/AppMap_00` `Floor_B1F` "B1", `Floor_2F` "2F".
- **The settings.** `Game/LargeDungeonFloorDefaultSettingTable`: per dungeon its prefix (`DungeonType`), `ClearFlag`,
  `EnableWarpFlag` (`OpenWarpPoint_LargeDungeonThunder`: the only place that ties the `Electric` maps to the
  `Thunder` place; the Castle's is `IsVisitLocation.LargeDungeonHyruleCastle`), `DefaultZoomLevel` Near, zoom rates
  and `MapImageScale`: Water 1.4, Wind 1.5, Lightning 1.6, Castle 1.25, Fire none. The parser (main 0x207fb5c, the
  field filled at 0x207ff24) takes 1.0 for a missing one (its default at 0x2d14f38; the defaults before it are the
  zoom rates' 0.1, 0.28, 1.0). The Castle's row alone has a `DefaultFloor` (Floor_1F).
- **The dungeons are in the files twice.** `Banc/LargeDungeon/<place>_Static|Dynamic` is each dungeon as a scene of
  its own (`Work/Banc/Scene/LargeDungeon/...`, with a `GameBancParam` of its own), round its own origin. The game plays
  a copy placed in the world: `Banc/MainField/LargeDungeon/LargeDungeonThunder_*`, `..._LargeDungeonWater_AllinArea_*`,
  `..._LargeDungeonWind_*`, `Banc/MainField/Castle/Set_HyruleCastle_IslandGround_A_*` and
  `Banc/MinusField/LargeDungeon/LargeDungeonFire_*`, whose header names them prefabs
  (`Work/Banc/Scene/Prefab/LargeDungeonWind.bcett.json`). The copies have hashes of their own (none shared), their
  chests name their contents (the scenes' do for 24 of 59), and a few things were moved (three Castle chests 4.7
  units, two Castle chests not in the copy at all). The temples are entered with no load in the game, the copies are
  where the game has them, and the map pictures fit the scenes turned as the copies are (below); so the copies are
  the dungeons played, and the importer leaves the scenes out (it had drawn their 59 chests at each temple's middle,
  35 of them "Holds: unknown").
- **The copy is the scene turned and moved.** Pairing the actors the two have alone of their kind and size (85 to
  280 pairs a dungeon), one turn about the vertical and one shift fit them all within 0.05 units (Water within
  0.0004): Fire 45 degrees, Wind 45, Lightning 90, Water 160, Castle 0; the scene's origin lies in the world at Fire
  (1348.751, -618, -2822.751), Wind (-2859.5, 1485.434, -3005.5) (the middle of its main area), Lightning (-4538.554,
  28.665, 3611.561), Water (3382.432, 1827.395, -732.192), Castle (-213.999, 214.781, -1021.368). `placement` works it
  out at each build, so another build's files give their own. Where the game keeps this turn and shift was not found:
  none of the five shifts is a float of the program (searched to 0.05), nothing in the world's copy stands at the
  scene's origin (but the Wind Temple's areas), the location table and the scene files hold no transform, and the
  copies' `PhiveHeader` placement groups are of single groups. To confirm with a frame of the game's own (below).
- **The pictures are drawn round the scene, not the world.** Fitting each outline over the actors (a score that falls
  both when the actors leave the drawn part and when they cover too little of it): in the scenes' frame Fire fits at
  6.0 pixels a unit centred on the origin (0.655), in the world's frame at best 0.134; Fire's world extent (218 x 538
  units) cannot fill its square picture at one scale. In the scene's frame the scale is 6 x MapImageScale, centred on
  the origin to the 2-unit step of the search: Fire 6.0, Castle 7.5 (fit 7.5 to 7.6), Lightning 9.6, Water 8.4, Wind
  9.0 (its long axis lies along the picture's diagonal, where the outline fit is loose (9.6 at (14, 14) scores 0.981
  against 0.973); fitted floor by floor along that axis, the origin wins at 0.91). 6 = the main map's 3 layout units
  a world unit (the dungeon map layout `PaLargeDungeonMap_00`'s background `P_BG_00` is 36000 x 30000, the world's
  12,000 x 10,000 at 3) x 2; the 2 is measured, not read from the code. So a world point's pixel is
  1500 + 6 x MapImageScale x R^T (world - origin) (`to_texture`), and drawn over the pictures, the copies' chests lie
  in their rooms (51 of 54 on drawn pixels of their floor; the other three on parts of the dungeon its floor's
  picture does not draw, two of them the Wind Temple's outer platforms).
- **Areas.** An area actor's `Translate` is the middle of its bottom and its `Scale` its half size. The Lightning
  Temple's floor areas stack exactly so (1F from 128.7 up 2 x 7, 2F from 142.7 up 2 x 6, ... 7F from 230.7), and its
  place areas too (51.67 + 2 x 44 = 139.67, the next from 138.67, each one unit into the next); read as boxes round
  their Translate, 3 of the 48 chests of the Fire, Water, Wind and Castle copies lay in their place's areas, read so
  all 48. `RigidBodyShapeType` 3 is taken as an upright cylinder of radius Scale x (every such area has equal x and z);
  this reading is not checked against the game's own code, and other uses of areas in the app (the place list) read
  the game's live list instead.
- **Which floor.** The copies' `LargeDungeonFloorArea` actors (`FloorNumber`, none = 0; `Location`
  `LargeDungeonThunder_2F`, also a place of the location table, category SpotMiddle, under the dungeon's own place).
  A marker inside the dungeon's place areas is on the floor of the floor area it is in (of two that overlap, the one
  whose bottom is higher), else of the nearest (Wind's chests stand 1 unit below their floor area). 60 chests, 8
  Koroks and a shrine (the Castle's area takes in its grounds) are on a dungeon map.
- **What else the game's dungeon map shows** (2026-11-24: the player's look, and two frame dumps with
  `spike/dumpwatch.py now`, Hyrule Castle's B3 and the Water Temple's 1F). The world's icons round the dungeon, over
  the dark background (Sepapa Shrine, 390 units east of the Castle; Igoshon Shrine under the Water Temple), and the
  world's icons inside it on every floor: Serutabomac Shrine, which lies in the Castle's B1 floor area, is drawn on its
  B3 (the player: on every Castle floor). The dungeon's own world icon (its place's: 'Water Temple Entrance', at the
  place's position) on its entrance floor only. No place names. The app does the same (`dungeon.js dungeonShows`):
  a shrine the importer put in a dungeon shows on every floor, any other marker on the dungeon's layer outside every
  dungeon on every floor, and the dungeon's own place icon on one floor: the floor area it lies in (the Castle's: 1F)
  or else the floor of the dungeon's own warp point (each temple's lies on its 1F; their place icons stand outside
  every floor area). The chests and Koroks, which the game's map does not show, keep their floors, and those outside
  the dungeon are not on its map (the player, 2026-11-24).
  Nor are the chasms (the player: Hyrule Castle's is not on the game's map of it).
- **Link.** The game's place list (`places.py`, the live sample's `place.keys`) where it names the dungeon, and its
  floor where it holds a floor area's place; else his position in the same areas. Seen in the game (2026-11-24): in
  the Water Temple's 1F the list was `['LargeDungeonWater']`, on its B1 `['LargeDungeonWater_B1',
  'LargeDungeonWater']`. The Water Temple's 1F floor areas carry the dungeon's own place as their `Location`, so a
  floor's own place wins over a floor area named after the dungeon, and a dungeon the list names counts only where
  his position lies in its areas seen from above (two reads: a list a moment older than a fast travel must not keep
  him in the dungeon he left).
- **What the page does** (`web/dungeon.js`): while the map follows Link it shows where he is: his dungeon's map
  when he is in one, his floor when he changes floor (a floor picked by hand stays till then), the world map when he
  is in none. A temple's or the Castle's icon on the world map opens its map (its tooltip says so) and pauses Follow
  Link if he is elsewhere; when following picks up again, the map goes back to where he is. "World map" leaves it (and
  it does not come back until Link leaves and goes in again). Going to a place from the panel (Find, the Compendium)
  goes to its floor, or to the world map for a place outside. The markers the page adds (stamps, pins, quests,
  medallions, the horse) have no true height (a stamp's is 0), so they are on a dungeon's map when their place lies
  in it seen from above, on every floor. Only the pictures drawn are loaded, three at most kept (36 MB each decoded).
  The build's step for the pictures is optional (as the dragons'): a failure leaves no dungeon maps and a note.
  The map stays north up and the pictures are drawn turned (below); the world's tiles under the background, the
  outline under the floor. Not drawn there: the world's labels, Hero's Path and the Korok lines, the dragons. Not
  done: the Fire Temple's rails (`PaMapLargeDungeonFireRail_00`), the floor tabs' own pictures (`PaMapFloorTab_00`,
  with IsPlayerIcon and IsCheckPoint), the `_L` pictures, the game's zoom rates (the app opens the map whole), and
  whether the game shows the map only after `MapData.LargeDungeon.<Label>.IsGetMap`
  (`Scene/Component/LargeDungeonParam`).
- **Through a fast travel** (reported 2026-11-24: from the Castle to the Water Temple the map went dark with no
  picture and no Link, then panned): the page took Link's new dungeon the moment his position jumped, before the
  loading screen's map change, so it showed the temple's map round the Castle's spot and played the change over it.
  His place is now taken at the map change's black (its frame 70, `travel.js stepMapChange` calls
  `dungeon.js dungeonArrive`), or when the travel ends where the map does not change; until then the map and his
  arrow stay on the place he left, as for any travel. His arrow comes back as the game's loading screen closes, as
  before (the game's own timing, not a delay).
- **The game's own frame** (2026-11-24, the recomp's frame dump, `spike/dumpwatch.py files OUT NOMATCH 0`: dumps two
  frames after it runs; the Water Temple's map open on B1, as opened, dragged off centre). The dungeon map is drawn
  into its own 4500 x 2160 `rgb10a2` target (a 2250 x 1080 layout at 2 pixels a unit, pass 10, eight draws), then
  put on the screen: four 840 x 840 tiles of the world's map (scale 1.512), a 12 x 12 texture over a 36002 x 30002
  quad (not identified), `P_BG_00`, the outline and the floor (`P_Field_00`). Read from their constant buffers:
  - `P_BG_00`'s matrix is 1.512 x the identity at (-15035.4, -3348.16): the world's own pane, 3 layout units a world
    unit, its middle the world's origin, never turned. The Water Temple's origin through it lands at (307.31,
    -26.94).
  - `P_Field_00`'s matrix is 0.54 x a turn of 160 degrees at (307.302, -26.9353): the picture turned into the world's
    frame. Three world points through `to_texture` and this matrix land where `P_BG_00`'s puts them, within 0.01
    layout units. So the turn, the shift and 6 x MapImageScale are the game's (4.536 / 0.54 = 8.4 = 6 x 1.4: the 2
    is confirmed), and the game shows the map north up with the picture turned, not the view turned as the app had
    it: the app now draws it so (`dungeon.js dungeonPictureAngle`, `view.js` north up again).
  - The pictures drawn were the 2100 pixel `_L` ones at this zoom.
  - `P_BG_00`'s material colour reaches the shader as it is, (0, 0.00784, 0.05098), not sRGB-decoded (the app had
    decoded it, nearly black): the background's blue tops out at 36 of 1023 levels in the target, which the colour
    as it is gives.
  - Its texture: the fibre pattern (`CmnTexWallBoxPartsFiberB_00^r`, BC4, one channel) times the cloud
    (`Cloud512_01^o`, sRGB), each projected from the pane at its own size through its SRT (fibre 2, cloud 0.5: 128
    and 1024 / 3 world units a repeat), the cloud's V moved by `PaLargeDungeonMap_00_Loop` (0 to 1 every 300
    frames). Fitted on the target's pixels: the fibre so anchored at correlation 0.81 (0.005 fixed to the screen);
    the cloud, with the world tiles' floor taken out, best at 1024 / 3 (0.628; 384 0.622, 512 lower), its light 0.98
    of the formula's with the cloud sRGB-decoded. So where the fibre is dark the world's map shows through at 10 / 255,
    as on the game's screen (the sky islands' brown under the Water Temple).
  - The game's floor tabs stand at the map's left; the app's are there too, beside its side panel.

### Chasms (`importer.py`, `web/core.js` TYPES.chasm, 2026-11-24)

The game's map draws a chasm with an icon of its own, not a cave's (the player, 2026-11-24). Both are the cave icon
part `PaMapIconCave_00`, whose `Pattern` animation shows `MapIconCaveS_72x72` (frame 0, a well's ring),
`MapIconCaveM_72x72` (1, a cave's arch) or `MapIconCaveL_72x72` (2, a burst-shaped hole). The location table
(`RSDB/Location.Product.143.rstbl.byml`) gives each entrance's place a category: `CaveEntranceWell` (58),
`CaveEntranceNormal` (147) and `CaveEntranceSpecial` (36, the `DeepHole_*` places, every one named "... Chasm"). Chasms
were taken for caves (their entrance areas are tracked by the same `IsVisitLocationArea_CaveEntrance`); they are now
their own kind, with pattern 2, a Legend entry, a row in the Status tab and an Achievements goal of their own, and the
Caves goal no longer counts them.

### Korok puzzles (`importer.py korok_puzzles`, `web/korok.js`, 2026-11-24)

What a Korok's puzzle is, its object, and its two ends, from the game's files alone (spike scripts over every MainField actor,
`actors.MAPS`; nothing from other maps' sites).

- **The count.** The game's own table, `Banc/MainField/HiddenKorok/MainField.hiddenkorok.byml` (`HiddenKorok`: 800
  actor hashes with a position; `CarryKorok`: 100), matches the placed actors exactly: all 800 hidden Koroks
  (`Npc_HiddenKorokFly` and `Npc_HiddenKorokGround` across all of MainField's folders, `actors.MAPS`; the main,
  Cave, Sky and HiddenKorok folders alone hold 792) and the 100 `KorokCarryProgressKeeper`s. The table holds positions only.
- **The kinds have the game's own names.** A hidden Korok's `Dynamic.HideType` is a number (1 to 25, missing on 160).
  Its names are the enum `game::korok::HiddenKorokHideType`: the game's code holds them in the order of their values
  (main+0x36B2240 in 1.4.3: LiftUpRock, LeafEffect, Diving, TrackingFlower, TimeLimitRing, InvisibleKorok,
  MissingRock, Offering, KorokTarget, QuietlyTarget, QuietlyPot, AirlyJump, JizoUnderTheRoof,
  RepairAbandonedBuilding, EscapeFlower, SilhouettePazzle, SnowballOffering, KorokCatch, StickWall, PetitKorokCatch,
  PullOutPlug, Compass, StealthStatue, CeilingClipper, ReturnPushRock, BelRings, MakeFire; `importer.HIDE_TYPES`). The
  Korok's own `GameParameter/HiddenKorokParam` names them too, but in another order (its list is not by value). A
  first look had missed them (the name `HiddenKorok_HideType` in the code is only a field of the play statistics,
  `hidden_korok_appear`, main+0xF7BCE4). The order was checked against the map files: every kind lines up with what is
  placed at its Koroks (shares of its Koroks with the object within 2 / 5 / 12 m):
  - 0 LiftUpRock (no HideType, 160): `Obj_LiftRock{White,Gerudo,Eldin}_Korok_A_01` within 2 m of all.
  - 4 TimeLimitRing (34): `FldObj_KorokGoal_A_01` within 12 m of all, one to one, each linking to one
    `FldObj_KorokStartingBlock_A_01` (a stump with a leaf mark; 25 to 287 m away, median 73) and holding a
    `TimeLimit` (120 to 1600; the unit is not known, so no time is shown).
  - 11 AirlyJump (28): `FldObj_KorokGoalBlock_A_02` (a stump with a target) within 12 m of all, one to one, each
    linking to its starting stump, always higher (3 to 65 m, median 24).
  - 20 PullOutPlug (26): `FldObj_KorokBottle_A_02` within 2 m of all (with `FldObj_KorokPlug_A_01`,
    `FldObj_KorokPlugFloat_A_01`, `FldObj_Chain_KorokPlug_B`).
  - 9 QuietlyTarget (23): `FldObj_KorokTarget_A_01` within 2 m of all. 8 KorokTarget (41):
    `FldObj_KorokPinwheel_A_01` within 5 m of 37, targets within 12 m of 22.
  - 15 SilhouettePazzle (59): each `HiddenKorok_SilhouettePazzle_0NN` (a stone block; 59 of them) links ('Snapping') to
    its `_Anchor`, the place it fits, 3 m from its Korok for half of them, 18 m at most; the block lies 0 to 35 m
    from its place (median 8). `FldObj_KorokStone_A_01` (the stones outlining the shape) within 5 m of 57.
  - 6 MissingRock (48): `Obj_DecorationLiftRock*_Korok_A_01` within 5 m of 42. 7 Offering (19):
    `Obj_KorokPlate_A_01` within 5 m of 17, fruit beside them.
  - 3 TrackingFlower (45): `Obj_Plant_Korok_A_01` (a yellow flower) within 5 m of 39. 10 QuietlyPot (54):
    `Obj_KorokPot_A_01` (an acorn-shaped pot, a WeakObject: it breaks) within 2 m of 45, some on chains or vines.
    19 PetitKorokCatch (28): `FldObj_KorokCatchBase_A_01` (a dandelion stalk) and `FldObj_KorokCatchSeed_A_01` (its
    fluffy seed, moved by gusts: GustVelocity, Fluff_On) within 5 m of all. 24 ReturnPushRock (27):
    `FldObj_KorokStonePlace_A_01` (a forked stick) within 12 m of all. 12 JizoUnderTheRoof (7):
    `HiddenKorokCheckRoofActor` (its logic asks ExistRoof / NotExistRoof) at all. 25 BelRings (3): a village bell near
    two. 5 InvisibleKorok (38): its Korok moves on a rail (the Korok's `HiddenKorok_RailMove` condition: HideType 5).
  - 13 RepairAbandonedBuilding (8): each is two models at one place and turn (read from the map files: same
    Translate and Rotate), the whole shelter `FldObj_HyliaWoodRuinShelter_A_01` (`FldObj_SnowHyliaWoodRuinShelter_A_01`
    in Tabantha) and one with a gap in its roof, `_B_01`, `_C_01` or `_C_02`, within 1.8 m of the Korok; the loose
    plank `AsbObj_HyliaWoodRuinShelter_Wood_*` lies 4 to 15 m off and its `_Anchor`, where it goes, 3 to 4 m off.
    Drawn, `A_01` is the roof complete (alone or with the other: it covers the gap) and the other the broken roof the
    player finds (to "move the broken plank on top so it completes the roof": the player, 2026-11-24); so the picture
    is the broken one, and `A_01` is most likely what shows once solved (not seen). 12 JizoUnderTheRoof (7): the little statue `Obj_TravelersGuardianDeity_A_02` within 2.5 m of all (and
    `FldObj_HyliaWoodRuinShelter_D_02`, its roof's boards). 25 BelRings (3): the bells of two villages and Hyrule
    Castle's (`TwnObj_HyruleCastle_Bell_A_01`, 4.9 m). These, and the farthest of each kind above (flowers 17 m,
    pinwheels 14, a pattern's rocks 10, plates 7, pots 6), set `importer.PUZZLE_OBJECTS`' distances (2026-11-24, a
    count of what stands within 25 m of every Korok of a kind).
  - 2 Diving (26): the Korok floats 4 m over a ring of pads, 9 water lilies (`Obj_Plant_WaterLily_A_01/02`, 17) or 15
    lotus pads (`Obj_Plant_Lotus_A_02/03`, 6; one ring of 16 with another lotus), laid out the same way each time,
    within 8.8 m across (the nearest other pad 10.3 m off); the 2 in rivers (Faron Grasslands -105, 3439 and the
    Lanayru Great Spring 4188, 811) over 9 seaweeds (`Obj_Plant_WaterSeaweed_A_01`, 4 m below: the player's
    screenshot of one, 2026-11-24), which a search for lilies and lotus had missed. The pads are not in the map's own files but
    in its merged groups (`Banc/MainField/Merged/Mrg_<section>_MrgD100_*.bcett.byml`, 75,940 files, named by the
    `MergedActorD100` actors' `BancPath`: grouped plants and stones, each actor placed from the group's Translate; the
    65,958 groups are never turned or scaled), which a count over the map files alone did not see. The picture is the
    ring as it lies (each pad's Rotate and Scale, `importer.dive_ring`, the marker's `scene`): it matches the player's
    screenshot of one. Their words ("dive into the water here") stand.
  - Offering: one (East Necluda, 1847, -3342) has no plate model near; its offering goes before a stone owl statue
    (`FldObj_RuinStatueOwl_A_01`, 10.2 m off, a Mighty Banana `Item_Fruit_H` by it; the player: put a Mighty Banana on
    the plate in front of the statue). Its picture is the statue (`importer.PUZZLE_OBJECTS_ELSE`).
  - 1 LeafEffect (75), 5 InvisibleKorok, KorokCarry: no object of their own. The leaves and the invisible Korok's
    trail are particle effects (`Effect/HiddenKorok.esetb`: emitter sets `Npc_HiddenKorok_InvisibleMove_Sign`,
    `Korog_Sign` ..., textures `Korok_TreeLeaf_01_Fia`, `KiraKiraAnim` ..., the particle binary `PtclBin`), drawn by
    the game's effect system frame by frame; no picture. 17 KorokCatch (11): a starting stump near.
  - The Koroks' own looks are in their map entries: `KorokSkinColor`, `KorokMask`, `KorokLeftPlant`,
    `KorokRightPlant` (the dive at -2677, -892: skin 4, mask 2), the `UMiiParam`'s Dynamic values.
  - 23 CeilingClipper: Ascend up through the wooden log set in the ceiling; 18 StickWall: cling onto the Korok
    platform on the side of the wall (the player, who solved them, 2026-11-24). Their objects: 34
    `FldObj_KorokTooreRoofTree_Bottom_A_01` (a curved panel of bark) within 5 m of all, the Korok linking a
    `DestinationAnchor` 8 to 53 m away (its logic's `CeilingClipperGoalPos`); 6 `FldObj_KorokGoalBlock_A_01` (a stump
    with a leaf mark, the platform) within 12 m of all, linking nothing.
  The objects were looked at drawn from their own models (the Autobuild renderer, `web/build3d.js`), which is also how
  the tooltip shows them.
- **The rocks' colour** (found 2026-11-24, `partmodel.py terrain_albedo`, `decode_layer`). The Korok rocks
  (`Obj_LiftRock{White,Gerudo,Eldin}_A_01`, also the patterns' `Obj_DecorationLiftRock*`) share one material,
  `Mt_Rock_WhiteRock_A`, whose samplers are `tma` = `MaterialAlb`, `tmc` = `MaterialCmb` and `bake0`: the ground's own
  materials, `TexToGo/MaterialAlb.txtg` (121 layers of 1024 x 1024 px, 11 mip levels, ASTC 8 x 8) and
  `MaterialCmb.txtg` (121 layers, 10 levels). The vertices carry no layer number; the material's parameters do:
  floats 5, 6 and 25 are 4 for the white rock, 21 for the Gerudo one and 31 for Eldin's, the only parameters that
  differ between the three (the models are otherwise the same). Layer 4 is grey stone, 21 sandy brown, 31 reddish:
  the rocks' look in the game. The array file: a 0x50-byte header (width, height and layers u16 at 8, 10 and 12, mip
  levels byte 14, format byte 0x3C: 1 for these arrays, where the ordinary textures have 2 and 6 for 4 bits a pixel and
  5 and 7 for 8), then (u16 layer, u8 mip, u8 count) per piece, then (u32 size, u32 flags 6) per piece, then the zstd
  pieces, each mip's layers in turn. The layer is exported as `MaterialAlb_Layer004` and drawn with the model's own
  UVs; the `MaterialCmb` layer (normals and the like, its channels not known) is not used.
- **No picture of the Korok itself** (2026-11-24). For the kinds with no object, the Korok who appears would be the
  picture: the game has a whole Korok model, `Npc_Korogu_M_000` (body `UMii_Korogu_BodyC_M_000`, the hidden Koroks'
  own Body Type C Number0 in their `UMiiParam`; leaf mask, leaves, fruit) and the Korok backpack
  `UMii_Korogu_BackPack_C_000`, whose root bone stands for the Korok's `Spine_1` (its clavicles at the same
  (0.155, 0, +-0.09)). Drawn as they are, the body is white: a Korok's bark is coloured at run time by its skin
  colour (`UMiiParam` Korog SkinColor Dynamic; blackboard `KorokSkinColor` 5), the material animation
  `UMii_Korogu_Body_ColorChange_fcl` (5 skin colours, two colour parameters each, 0x2141b30325ea0319 and
  0xc330a3b6b40f27f3) through the Korok's own shader, which the build renderer does not have. So no picture for
  those yet; how the shader mixes the two colours into the texture is to be read from a frame dump of a Korok.
- **How the game colours a Korok** (frame dump of a Korok friend with its backpack, 2026-11-24, frame 25777, the
  character G-buffer pass 61; shaders decompiled with `spike/spvdec.py`):
  - The Korok's draws were told apart by their place: the mask, its nose and the mask's shadow carry a rigid matrix
    (c7) at the body's Head; the body and the backpack are skinned (c5, their bone palettes). The slots are the
    shader's texture handles: tcb hex = 2 x slot + 8 (0x26 slot 15 ... 0x2E slot 19).
  - The body (pipe 19, fs 184560bdb433b81a): the material's constant buffer c11 holds the skin's two colours at [12]
    and [13] (this Korok: (0.05, 0.07, 0.09) and (0.04, 0.06, 0.07), `UMii_Korogu_Body_ColorChange_fcl`'s frame 3,
    as its `KorokSkinColor` says; params 0x2141b30325ea0319 and 0xc330a3b6b40f27f3). The albedo written is, per
    channel, `w * c11[12] + (1 - w) * c11[13]`, w the albedo texture in slot 15: `Body_Alb`, 256x256 BC4, one plain
    channel (the colours linear). Slot 16 is its `_s0` map (BC4), slot 17 its normal map (BC5).
  - The nose (pipe 17): the same shader, at Head, with the face's own fcl (`UMii_Korogu_Face_ColorChange_fcl`, the
    same two parameters and skins); its w an sRGB BC1 (`CmnTex_a19b...`), read as linear channel by channel.
  - The mask (pipe 44, fs db9998081a0ac0b4): its texture (BC3 sRGB with a cut-out alpha) as it is, untinted. Its
    shadow shape (pipe 16) writes no colour.
  - The backpack (pipe 29, fs 752c4591fa34e9f6): c11[13] is the `Favorite_Color` frame and c11[14] the `Sub_Color_1`
    frame, both 9 for this one, its `KorokBackpackColor` ((0.164, 0.088, 0.078) and (0.286, 0.212, 0.181)). Albedo =
    `base * lerp(1, c11[13], m18) * lerp(1, c11[14], m19)` per channel: base slot 15 (`Body_Alb`, 512x512 BC1 sRGB),
    m18 and m19 the red of slots 18 and 19 (128x128 BC4). Slot 18 is `ClrMsk_00` (the bag) and 19 `ClrMsk_01` (the
    flap): the dump's bag is dark brown (the favourite) and its flap lighter (the second), and that is the material's
    own sampler order, `_cm0`, `_cm1`.
  - Gloss: these shaders take it from their `_s0` map's red (x a factor near 1), not from the normal map's blue as the
    Autobuild materials do.
  - The lantern glows orange by day (the emission target, tone-mapped (0.79, 0.54, 0.24)): the backpack's
    `NightGlow_fsp`, colour (1, 0.3, 0.08) x 5.28 to 6.14.
  - Where the parts go: the mask's matrix is the body's skin matrix (posed x inverse bind) for Head with Head's bind
    translation, (0, 0.5016, 0) in the body's space; the backpack's root the same for Spine_1, to 1e-4. So each part
    sits at the posed bone in the model's own axes (the bones' axes are turned against the model's). The Korok's
    leaves (`KorokLeftPlant`, `KorokRightPlant`): this one has 0 and 0 and no leaf was drawn on it (the sprout on top
    is the backpack's `Fruit_1`). A second dump (frame 1764 of a fresh start, the friend at (523, 161, 2196): skin 3,
    mask 0, backpack 5, leaves 1 and 1) has two leaf draws in one pipeline (rigid, the 64x64 `PlantL_C_000_Alb`): the
    one listed stands on the posed `Weapon_L` bone (Arm_2_L's skin matrix x Weapon_L's bind matrix) to 1e-4 in
    position, its axes within 25 degrees of that bone's (the hand's own pose), as the flying Korok holds its propeller
    leaf `UMii_Korogu_PlantL_C_002` on `Weapon_L` (`EquipmentUserParam`, an accessory). So 1 is a leaf in that hand,
    on the bone with its own axes (unlike the mask and backpack); the right one on `Weapon_R` (its matrix is not
    listed: the dump lists one draw's constants a pipeline). `PlantL_C_000` and `_C_001` (509 and 776 vertices, the
    same 1638 indices) cannot be told apart from the dump: `_C_000` is drawn.
  - The pose: no frame of the Korok's animations matched the dump's bones exactly (blended, and the head turns toward
    Link); the friend's actor plays 'Wait' by itself (`Component/ASInfo/DefaultPlayWait`), its passenger animation's
    `Default_Wait`.
  - The format byte 0x3C of a texture file: 2 BC1, 5 BC3, 6 BC4, 7 BC5 (matched with the formats the dump shows bound).
  The G-buffer's albedo target (pass 63's t1, sRGB) shows the Korok blue-grey, the leaf mask green, the backpack
  brown: the frame's whole look, kept in the scratch folder only (it is the user's game). Put into the app the same
  day: `partmodel.korok_figure` and `korok_export`, the Korok friends' pictures.
- **The hint effects of the swirling leaves and the invisible Korok** (2026-11-24). The hidden Korok's AI
  (`Pack/Actor/Npc_HiddenKorokFly`, `AI/HiddenKorok.brain.root.ainb`) shows a sign for both kinds
  (`ShowSignByHomePos`, `ShowSignFromHiddenKorok`; `HiddenKorokParam` names LeafEffect and InvisibleKorok): the
  emitter sets `Korog_Sign` (emitters Grass and Kira) and `Npc_HiddenKorok_InvisibleMove_Sign` (Grass_00,
  CrossStar_00, Glow_00) in `Effect/HiddenKorok.Nin_NX_NVN.esetb.byml.zs`. That file is a BYML of `Esets`, `Textures`
  (name and guid) and `PtclBin` (VFXB: ESTA, ESET, EMTR ..., no textures inside); an emitter names its textures by
  the guid (found by searching each EMTR for the `Textures` guids). The textures are ordinary `TexToGo/<name>.txtg`:
  the leaves `TreeLeaf_Alb` (112 x 177, format byte 0x3C 2: BC1 with see-through edges, a green leaf in its own
  colours), the sparkle `KiraKiraAnim` (384 x 128: three 128 x 128 frames, 0x3C 7: BC5, red the shape, green the
  soft alpha) and the glow `Glow07` (0x3C 5, but its view reads red, red, red, green, as BC5's two channels do: read
  as BC3 it is noise, as BC5 a soft round glow, so byte 5 is not always BC3). `dragonmodel.decode_txtg` misread them (its byte 0x13 test calls
  them one-channel); BC5 (0x3C 7) has been read as BC5 since (`partmodel.decode_map`). The
  emitters' colours and motion are in each EMTR, whose sections differ in length between emitters (not decoded; a
  green (0.2918, 0.5317, 0.1646) stands in both Grass emitters, its role unknown).
  Exported by the first run since 2026-11-24 (`app/korokfx.py`; shown in the tooltip for a few hours, then taken off
  at the player's word: the pieces side by side did not look like the game): each set's textures by the
  guids in its own emitters (the set's name is the first name after its ESET), normal maps left out: `Korog_Sign`
  (the swirling leaves) TreeLeaf_Alb and KiraKiraAnim, `Npc_HiddenKorok_InvisibleMove_Sign` the same and Glow07;
  exported by the first run as `effects/<texture>.png` and shown side by side in the tooltips of the 75 and the 38,
  the sparkle's three frames (as wide as three of its heights) played as a loop at 0.12 s a frame (the emitter's own
  speed is not read). Two-channel textures by their view (0, 0, 0, 1), not by the format byte; the leaf (BC1, byte
  0x13 0) by the format byte, as `partmodel.decode_map`'s one-channel test takes it for a mask.
- **The puzzles' hub.** `KorokAnswerResponce` (589) links a puzzle's parts (303 to Korok stones, 49 to rocks, 42 to
  plates, 33 to Koroks) and 66 Koroks link back to it; it does not lead from a Korok to a start, so it is not used.
- **Korok friends.** Each `KorokCarryPassenger_Pair` (the Korok to carry) links to its keeper (the save's
  `KorokCarryProgress`, the app's korok_carry marker, 3 m away for most, 112 m at most: the line and the hint start
  at the Korok itself, the marker's `from`) and its
  `KorokCarry_Destination` (the friend, 360 m away for half of them, 897 at most). Checked on the pair at
  (-696, 1574) and (-1025, 1857).
- **Links.** An actor's `Links` are `{Dst: hash, Name: 'Reference', ...}` on the source; `actors.py` keeps them as
  `links.pkl` (`{hash: [dst, ...]}`), a first-run leftover like `actors.pkl`.

### Link's map layer (`livedata.link_layer`, `web/view.js layerOf`, 2026-11-24)

The player, standing on a sky island at (-1398, 907, 1525): the game's map was on the sky, the app's (following Link)
on the surface, and the Link card named the surface's area (Hyrule Field). The app took the layer from his height
alone (the sky from 950); this island is at 907 and the sky's ground goes down to 422.6 (`mapmarks.PIN_Y`). The game's
own answer is in Hero's Path: its newest point is kept at Link as he moves (`live_heropath`: rewritten in place until
the next is added) and carries the layer the game has him on (bits 3 and 4: 0 sky, 1 surface, 2 depths). There it
was (-1397, 1525) with layer 0, the sky, read live. So Link's layer is that point's while it is within 30 units of him
across (both read in the same sample, the point's coordinates whole units); else (no path, a build where it is not
read, the point elsewhere) the layer whose ground under him is nearest (`mapmarks.ground_layer`), the rule the Travel
Medallions already used. The reading sends it as `layer`; the page puts it on Link's position (`pos.layer`, `main.js
placeLive`; inside a shrine the shrine's layer), which `layerOf` takes first, and the card's area is read on that
layer ("Central Hyrule Sky"). Not yet seen: the moment the game's layer changes while Link falls from an island to the
surface (whatever it is, the map now follows the game's).

The map's markers had the same rule for things outside the game's `Sky/` files (whose things are on the sky at any
height): a height from 422.6 to 993.5, where both layers have ground, now goes by the nearest ground
(`importer.Import.layer`). It moved 6 Device Dispensers (placed by their own table, with no file: at 522 to 933, each on
a sky island) and one chest (692 up, 10 m under a sky island's ground, 324 m over the surface's) onto the sky. The
Compendium's places use the same rule (`importer.map_layer`, `compendium.layer_of`: they had gone by height alone, so
a place on a low island was on the surface while Link, there, was on the sky; found by the review).

### Map tiles (`app/tilestore.py`, `vtiles/`)

The app decodes tiles from the game's files when they are first asked for (0.15 to 0.35 s for a 3000 px tile, without the
small squares of its compression: "The small squares of the closest map", below) and keeps the PNGs in `cache/vtiles/`:
only the variants a save needs are ever decoded. A build (`firstrun`) for another game folder
or tile decoder clears the folder.

**Two windows asking for one new tile** (2026-12-25). Both windows show the same map, so both ask for a tile that is not made
yet, and each request makes its own copy. Windows refuses to open a file in the moment it is given its name, as the rename still
holds it in a way the server's open does not share (it opened 0.08 ms later on the median, 18 at the most). A request that saw the
file there already and opened it then failed, and as the page never asked again, that square kept its coarser picture until the
app was started anew. The second copy, put in the first one's place (`os.replace`), made one more such moment, just as the first
was being sent. Now nobody looks whether a picture is there while a name is given (`TileStore.there` and `keep`, one lock), a
finished file is never touched again (`os.rename`, which Windows refuses where there is one; the second copy is thrown away), and
the page asks again after a second, three times in all (`web/tiles.js` `TILE_TRIES`). The mask of a tower's region, which both
windows ask for as it is revealed, is made the same way. Requests refused:

| | `os.replace`, as it was | `os.rename` alone | and nobody looking meanwhile |
|---|---|---|---|
| six at the same moment for each new piece, each opening it | 3,331 of 23,274 | 5,842 of 49,350 | 0 of 109,230 |
| two windows in step over HTTP, 240 requests a round | 379 of 14,400 | 1 of 26,640 | 0 of 221,760 |
| the two real windows over the whole surface, none of its tiles made (35 places, 0.7 s each) | 20 of 1,889; 6 squares left without their picture | 0 of 1,911 | 0 of 1,888 (the sky 0 of 2,046, the Depths 0 of 2,002) |

The lock costs nothing that shows: 30 cold tiles of level 3 asked for six at a time took 38.9 ms before and 37.9 after, one that is
there 11 µs. On the real page, with the first request of every tile made to fail: all 80 squares in view were without their
picture 5 s later before, none now. Letting the second request wait for the first copy was no faster, so it was not taken.

Measured 2026-11-30 (the game running beside it): decoding is the small part of a cold tile, writing its PNG the large
one (3000 px: decode 137 ms, PNG at zlib 6 448 ms; 840 px: 11 and 47 ms; 300 px: 2 and 9 ms), and every tile waited on
one lock, so a view's tiles were made one after another. Now `tiles.write_png` builds its rows with numpy (3.5 against
8.6 ms for 840 px, the same bytes) and the tiles and temples' maps use zlib level 1 (`tiles.FAST`: 19 against 52 ms
for 840 px, 449 against 334 kB, bytes on the same computer); each game tile has its own lock, held only for its decode.
Asked six at a time, as the browser does, cold: 12 tiles of 840 px 1.25 s before, about 0.55 s after; 32 pieces of
750 px 1.53 and about 0.66 s; 30 tiles of 300 px 0.47 and about 0.20 s (medians of 4 runs; the game's load makes them
vary by half). The first start's setup (`firstrun`): 64 s before, 48.7 s after; the temples' maps 10 to 2 s (also four
at a time), the icons and fonts 19 to 6 s (the fonts kept to the characters the app shows, `importer.font_chars`: three
fonts of 7,750 to 9,170 glyphs took 24 s to unhint and 4.7 MB for the page to load at every start; now 0.9 s and
200 kB, every kept glyph's outline and width the same). Not changed: the actors (11 s) and markers (12 s) steps parse
the game's map files in Python; a parser that unpacked whole containers at once gave the same results and was slower
(10.3 against 9.4 s for the 1,266 files), so it was not kept. In the browser pane, which holds image decoding back while
hidden, a view's tiles took about 0.5 s more than the server's time.

Tiles decode bit-exact with ARM's reference decoder, astcenc 5.7 (`-ds` for the sRGB tiles), checked tile by tile (as
the game stores them, `tiles.decode_bntx`; the two closest zooms are shown cleaned since 2026-12-22: "The small squares
of the closest map", below);
the recomp's own GPU decoder (runtime/astc_decode_spv.h, read with SPIRV-Cross) states the same. Two decoder bugs
fixed on the way: a short last group of trits or quints is padded with zero bits (it read on into the next field),
and in the quint group's special case (Q[2:1] = 11, Q[6:5] = 00) the third value carries the bits and the first two
are 4 (it had them the other way round). The second one put solid yellow and cream 8 x 8 or 12 x 12 squares (and
pink, violet and broken lines) wherever a block's colours or weights hit that case, most over Hebra and Tabantha.

Zoom 0 is also served as 4 x 4 pieces of 750 px so the map only decodes the pieces on screen; it keeps at most 140 large tiles or pieces and drops the oldest.
12 columns x 10 rows per zoom; tile (col, row) covers world x `-6000 + 1000*col` to `+1000`, z `-5000 + 1000*row`
to `+1000`. Tile size per zoom: 0 = 3000 px, 1 = 840, 2 = 300, 3 = 135, 4 = 27.
Surface and sky tiles come in variants, and the app names them as the game does (read from its code: main+0x9ef048
puts the name together, main+0x9eea88 the letters and parts; and checked against the names of the tiles the running
game has loaded). The rules are the game's table `UI/RelatedLocationListArray2` (in `Pack/Bootup`), one entry per tile
(`app/tilerules.py` -> `cache/tile_rules.json`):
- `LocationList`: the Skyview Towers over the tile, one F/T letter each in that order (F = unsurveyed grid or clouds,
  T = drawn), T once the tower has opened its map (`IsOpenCannon.TowerNN`).
- `DependFlagSet`: flags, each for the Ground or the Sky, one _A/_B part each: _A once the flag is true. A ground tile
  takes its ground parts; a sky tile its ground parts and then its sky parts (the sky map shows the ground through
  it). The flags are Bools or BoolExps, small programs in GameDataList that `app/boolexp.py` evaluates as the game
  does. They are: the Zora sludge `SageOfZora_IsAfter_TouchSecretStone_Exp`, the Wind Temple's storm
  `SageOfWind_CumulonimbusDel` (its boss beaten, or the game's end), the Rito bridge `RitoBridgeRepair_FinishRepair`,
  the Gerudo pyramid `SageOfGerudo_IsAfter_DungeonFind_Exp`, Great Sky Island's waters `Connect_FirstIsland_DrawWater`
  and its hidden island `FirstSkyIslandReturns_OnDisplayHiddenIsland`, and the storm over the Thunderhead Isles
  `GotoFironeZonauRemains_ZonauRemains_AppearsSkyIsland`.

A few files are never asked for: older variant sets of some east-coast tiles (one letter fewer, their sea lighter),
and a name that another variant extends (`S_.._T_A` beside `S_.._T_A_A`), a partial layer.

### The tiles as one picture (`web/gl.js mapCell`, `web/mapgl.js drawTilesGL`, 2026-12-21)

The player saw a line on the road west of the Jojon Shrine, which runs along the border x = 1000 between two tiles, then,
with a first fix in (tiles edge to edge instead of a quarter pixel over each other, commit 7b45adc, measured at one zoom
only), borders still showing at every zoom while the map follows Link.

The game's pictures run on across their borders. Every border between two tiles on the three layers at zooms 0 to 3
was measured: the step from one tile's last texel to the next one's first is 1.3 to 1.9 times the step between two texels
inside a tile, and it is that at the edges of the compression blocks inside the tiles too (ASTC, 12 x 12 texels at zoom
0, 8 x 8 below; surface 1.61 against 1.57, 1.27 against 1.29, 1.25 against 1.33, 1.30 against 1.38; the sky and the
Depths the same way), and a tile's border is always such an edge. No texel is missing or doubled and no brightness
jumps. Each tile has one level (its BRTI header) and is opaque. The small squares of slightly other colours seen close
up round fine detail are those blocks, the game's own (the app cleans them out of the two closest zooms since 2026-12-22:
"The small squares of the closest map", below).

What the app did wrong, each found by comparing frames read back from the canvas with the same tiles joined in one
texture, at 16 zooms (0.045 to 6 CSS pixels a unit at 150%) and six fractions of a pixel each:

- Each tile was smoothed alone. Between two texels a smoothed picture is a mix of both, but past a tile's edge there was
  nothing to mix with, so its last half texel stood still and a hard edge followed. A border's pixels were 40 to 55 levels of
  255 off at every zoom, where most of the map was off by 0 to 2; and the edge moved in whole pixels while the map moved in
  fractions, which is why it showed in motion. Now each cell (a tile, or a zoom-0 tile's piece) is drawn half a texel past
  its borders and fades out over the one texel that joins it to its neighbour, while the neighbour fades in: that mix,
  exactly. Drawn smaller, the map reads between two of its smaller levels, and each fades over its own texel. After: a
  border's pixels are off by as much as all others (0 to 2 at most, 0.01 to 0.07 on average).
- The browser halves a picture of odd size (375 to 187, 135 to 67) by reading one point for each new texel: a single texel
  in the middle of the picture, an even mix of two at its ends. A bright column's light came out 2.01 times in the
  middle, 1.49 at a quarter, 1.00 at the ends: thin lines doubled or lost in the middle of each tile and soft at its
  borders. `mapTexture` makes the smaller levels itself, each texel the average of what it covers (1.00 everywhere), at
  the same cost (3.7 ms a piece, either way). At those zooms the map still differs from the joined picture by up to 41
  levels in single pixels, evenly, borders or not: the two grids of texels lie differently over the same picture.
- The parts of a border's pixel cannot be added in the map's own target: r11g11b10f cuts off what does not fit its 5 bits of
  blue (6 of red and green), twice where there are two parts: up to 5 levels less blue along every border on bright
  ground. They are summed in 16-bit floats and copied once: only the strips along the borders, as a cell's inside is all
  its own and drawn at once.
- The Depths' covers were put at whole pixels: up to 42 levels off along the edge of what is revealed while the map moved.
  Each now holds 16 pixels of what lies past its borders and lies where it should: at most 2.
- Pieces new in view showed the blurrier tile for 31 to 37 ms, or 164 ms if not decoded yet (0.6 to 3.2% of the frames
  following at 30 units a second). What lies within 40 units of the view is now loaded: none in 1,439 frames. (An
  earlier count of none was wrong: it did not see pieces that had not loaded.)

A frame costs the same (0.45 ms of script, 2.3 ms with the graphics card's work, RTX 3090, 2100 x 1350 pixels). Without a
graphics card (totknotes.py SOFTWARE_ARGS) it takes 72 ms against 52 for the tiles side by side at a far zoom, 50 against
40 close up (where the old drawing also drew each tile under its pieces); summing everything had made that 120. Not known: how
the game itself smooths across its tiles' borders (a frame dump of its map would say). The measuring was done in a hidden
Chrome driven over its debugging port by node (`spike/test_tilesgpu.js` does the same with made-up pictures).

### The names, alike at every fraction of a pixel (`web/markers.js labelPicture`, `web/gl.js nameTexture`, 2026-12-22)

The player saw "similar behavior to the map tile issue" in the places' names (2026-12-21): they shimmered while the map
followed Link. Each was a picture of its text as fine as the screen, put where its place came, mostly at a fraction of a
pixel. Measured on frames read back from the page in a hidden Chrome (1400 x 900 at 150%), names alone on flat ground, at 16
fractions of a pixel and 16 zooms (0.045 to 6), against the same text drawn eight times finer and averaged under each
pixel. "Flicker" is how much a point that moves along with the name changes for an eye that blurs half a pixel (0.8 of
one), in % of the letters' contrast.

| | before | now | drawn exactly |
|---|---|---|---|
| light, least to most | 4.2 to 6.4% | 0.1% | 0 |
| sharpness (its light squared), least to most | 6.6 to 10.3% | 0.4 to 0.5% | 0.3 to 0.7% |
| edges (steps from pixel to pixel; three names), around their mean | 87 to 120% | 97 to 105% | 99 to 101% |
| flicker | 1.8 to 2.2% (1.2 to 1.5%) | 0.8 to 0.9% (0.3%) | |

It was the same at every zoom, as a name's picture is, and at 100, 125 and 200% and in windows of 640 x 520 and 2560 x 1440
(least at 200%: 1.6 and 2.5%). Followed past Crenel Peak in the page's own loop, 5 and 12 units a second, at 30 fps and
Unlocked: light 5.8 to 6.5% and edges 87 to 124% before, 0.1% and 98 to 104% now. Two causes:

- A picture's colour and its alpha are smoothed apart. Between two texels a letter's edge took in the black of the empty
  texel beside it, so a name lost its light halfway from one pixel to the next and had it back there.
- A picture as fine as the screen is sharp where its texels meet the pixels, and the average of two or four of them
  everywhere else.

A name's picture now holds no colours but two shares a texel: how much of it the letters cover, and how much their dark
edge (RG8; the shader gives them their colours). Shares can be smoothed, so the light stays. It is three times finer than the
screen, and each texel is already the average over a pixel's width, taken twice, so one reading a pixel gives what lies
under it. Tried and left: a finer picture read four times a pixel (light up to 4%), averaged once (flicker 1.5 to 1.8%),
twice finer (edges 94 to 110%).

The dark edge was drawn at 60%, and the smoothing put as much black again round every letter: with that gone, names
weighed 11 to 17% less on pale ground. It is now opaque, as the layout's black colour (30, 20, 0, 255) is, and a name
weighs what it did within 2% on pale ground and on dark (on pale ground within 3% outside its letters, on their rims and
inside them alike). The browser draws small letters bolder than large ones, 5 to 24% as fine as the screen and 1 to 5% three
times finer, and by how light their colour is: green as in the names' own colour, red 3% thinner. It also puts a text's line
on whole pixels of its canvas: names stood up to half a pixel off their place, now a sixth.

Names do not come and go as the map moves: over 200 places at 7 zooms the set and its places never changed. Zooming, one of
135 (Quarry Ruins) goes and comes back once, as a name left out for one neighbour makes room for another. The browser's own
smaller levels had no part in it: names are read at their full size.

Pictures are made only for names in view, a frame's time at a time with the tiles', and those out of view are let go of
past 64 MB. RTX 3090, a dense view of 44 names: a frame's names take 0.4 ms (0.6 before), the first frame of a view 30 to
72 ms (145 to 182 before, when all 461 of the layer were drawn; 270 in a 2560 x 1440 window, where the names now come over
five to seven frames of about 30 ms), 10 MB on the card (43 MB in that window). Without a graphics card a frame's names take
6 to 7 ms (7 to 17 before), and a view's first names four or five frames of 94 to 198 ms (one of 237 to 309 before; a frame
without names is 65).

The names' size follows the window's height, so while that is dragged every name has another size in each frame, more than
their pictures can be made in. A name's last picture then stands in, stretched, until its own is made; before it did, 17% of
the names in view were missing in a frame at 30 fps and 73% Unlocked (42 and 84% at worst; found by the reviewer).

Not known: whether the game draws the names' outline hard. Their font (`NormalS_00.bfcpx`) has a border of its own, 2 at size
30, where the app draws a soft edge; a frame dump of the game's map would say.

Found on the way (2026-12-22):
- The icons keep their light (within 1%, the Bubbul gems 2.4%), but the ones kept as pictures as fine as the screen lost and
  regained sharpness as the names did: the Koroks' edges 84 to 135% of their mean, the gems' 54 to 232% (layout icons, as the
  caves, 97 to 104%). DONE the same day: the next section.
- The map's canvas could be a pixel off its place on the screen, and the whole map was stretched to fit: fixed the same
  day, "The canvas, pixel for pixel", below.

### The icons kept as pictures, alike at every fraction of a pixel (`web/gl.js iconPicture`, `web/mapgl.js markerPicture`, 2026-12-22)

Found while the names were measured (above); the player had said nothing of them. Five kinds of icon were pictures as fine as
the screen: the Koroks and the Korok friends (`core.js TYPES` `crisp`: read smaller from their texture, their thin dark
outline goes pale), and the app's own pictures with a shadow or a halo, the Bubbul gems, the cooking pots and the
shield-surfing goals. Such a picture is sharp where its texels meet the screen's pixels, and the average of two or four of
them everywhere else. The Koroks were put on whole pixels once the map stood still; the others never were.

Measured on the page's own drawing in hidden browsers at each scaling of the screen (RTX 3090, the page 1400 x 900, the
icons' animations stopped): an icon alone on flat ground at 16 fractions of a pixel, against the same icon drawn twelve times
finer and averaged under each pixel. Its edges (the steps from pixel to pixel, squared and added up) in % of that average's,
least to most; in brackets on whole pixels, as the Koroks stood at rest (at 100% the browser drew the old Korok in one of two
ways: the better one):

| | Korok | Korok friend | Bubbul gem | cooking pot | shield |
|---|---|---|---|---|---|
| 100%, before | 58 to 104 (108) | 47 to 96 (100) | 53 to 294 (318) | 63 to 168 (179) | 38 to 162 (174) |
| now | 99 to 104 | 100 to 104 | 86 to 97 | 89 to 97 | 93 to 99 |
| 125%, before | 61 to 98 (70) | 56 to 97 (64) | 61 to 216 (100) | 66 to 127 (96) | 36 to 68 (46) |
| now | 100 to 105 | 101 to 105 | 85 to 92 | 90 to 96 | 97 to 102 |
| 150%, before | 69 to 115 (119) | 65 to 112 (116) | 51 to 252 (272) | 63 to 155 (166) | 63 to 134 (140) |
| now | 100 to 104 | 101 to 105 | 81 to 87 | 92 to 97 | 98 to 102 |
| 175%, before | 76 to 122 (87) | 75 to 125 (85) | 54 to 228 (98) | 66 to 118 (92) | 55 to 84 (63) |
| now | 101 to 104 | 101 to 104 | 79 to 92 | 92 to 98 | 98 to 101 |
| 200%, before | 78 to 124 (128) | 78 to 129 (132) | 44 to 220 (236) | 64 to 148 (158) | 73 to 132 (138) |
| now | 101 to 104 | 101 to 104 | 82 to 91 | 93 to 98 | 98 to 101 |

Their light was 88 to 103% of the average's and is 98 to 100%. At 125 and 175% the Koroks were blurred at rest too: their
picture came out a part of a pixel larger than its place. Windows of 640 x 520 and 2560 x 1440 were and are alike. In the
page's own loop, the map following a made-up Link at zooms 0.45, 1.2 and 3, an icon's edges went from 51 to 226% of their
mean, a Korok's from 80 to 139%; now from 93 to 109%, and from 98 to 102%.

A picture is now four times finer than the screen, and each of its texels already is what a pixel of the screen with its
middle there shows: one reading a pixel gives the icon from wherever it stands, at rest and on the move alike, and nothing is
put on whole pixels any more. What a pixel shows is the icon round its middle, weighed by the curve of Catmull and Rom, two
pixels either way, in linear light, the colours times their alpha. What an eye that blurs half a pixel sees of it is this far
from the icon's own picture (drawn twelve times finer, seen by the same eye; rms in % of the icon's contrast, at 150%; in
brackets the part that changes as the icon moves):

| | Korok | Korok friend | Bubbul gem | cooking pot | shield |
|---|---|---|---|---|---|
| before, moving | 3.6 (0.7) | 5.0 (1.0) | 4.0 (0.9) | 2.1 (0.6) | 5.8 (1.6) |
| before, on whole pixels | 2.4 | 3.3 | 3.9 | 1.7 | 3.8 |
| now, anywhere | 1.7 (0.3) | 2.2 (0.4) | 1.6 (0.4) | 1.2 (0.3) | 3.6 (0.6) |

It is nearer at the other scalings as well, moving and on whole pixels, but for the shield on whole pixels at 100 and 200%
(the same within 3%). What the eye notices of it at rest is the Bubbul gem: its leaves had specks (on whole pixels its edges
were up to three times the average's) and are smooth now. The player chose the Koroks' look at rest against the game's
(2026-11-14), so their dark outline was measured by itself, on pale ground of level 201: its darkest level along 96 rays,
averaged, at rest before and now. 107 and 118, 104 and 101, 97 and 75 at 100% (the page 802, 970 and 1330 high); 106 and 107
at 125% (730); 70 and 74, 68 and 55 at 150% (900 and 1440); 67 and 55 at 200% (1010). Drawn from their texture, with its
levels of 2026-12-21, the light ring round it is gone, but it is up to 19 levels paler than now.

Tried and left, the pixels weighed another way: by the plain average of what lies under each, the icons are 11 to 34% farther
from their own pictures and change 1.4 to 2.3 times as much as they move; in the names' way (a pixel's width, averaged twice)
32 to 83% farther, the Koroks farther than they had been at rest at 150 and 200%. The curve of Lanczos, three pixels either way,
is 14 to 31% nearer, but a Korok's edges come to 116 to 121%, and it draws lines of its own beside the dark ones, up to 8 levels
lighter inside a Korok and 10 inside a friend, where Catmull and Rom's draws no more than the plain average does. A sharper
cubic (C = 0.7) is nearer too, but that number would be one fitted to this measure. Pictures three times finer than the screen
are 9% farther on average (a gem up to 26%, and it loses up to 17% of its edges), five times as four, six times 2% nearer for
more than twice the texels. Eight bits of sRGB keep a halo's faintest light as well as half floats do.

A frame costs what it did (one page drawing a frame each way in turns): on the RTX 3090 5.8 ms with 207 of these icons in view
(5.9 before; theirs 1.2 of either) and 11.6 with 572 in a 2560 x 1440 window (12.8); without a graphics card 521 ms in one
browser and 857 in another with 194 of them (537 and 823 before; theirs 14 and 22, 37 and 54 before). A picture is made once
for a look and a size, in 2 to 7 ms (0.5 to 2.7 before). The icons' size follows the window's height, so while that is dragged
all five had to be made in every frame, 19 ms: one a frame is, the one made longest ago, and the others show their last picture
stretched until their turn. A dragged frame takes what it did (45 to 63 ms, 48 to 60 before).

`spike/test_iconpicturesgpu.js` checks it with made-up icons, on a graphics card or without one. Seen by the player in the app
the same day ("They look right").

Found on the way (2026-12-22):
- The Legend's Korok friend had lost the x2 that tells it from a Korok: a badge goes on a part only (`markers.js drawMarker`),
  and a Korok's look was handed out as a picture. It is a part again everywhere, and only the WebGL map makes a picture of it.
- The old pictures were kept by their size alone, so in a window moved to a screen of another scaling they stayed as fine as the
  first one's. The map's now follow the scaling. The part pictures and badges of the Legend and the cards (`images.js
  drawPartCached`, `markers.js badgeSprite`) are still kept by size alone.
- The game reads its texture once a pixel, so its own Koroks must change as its map moves: worked out from the texture, not
  recorded, their edges are 95 to 174% of the exact average's at 4K (54 pixels a Korok).
- Left as they are: an icon drawn from the game's layout may change the same way in a window where its texels meet the pixels one
  to one or two to one (the caves' in a page about 1364 high at 150%; worked out, not measured), and the names, averaged twice,
  would be crisper by this curve (not tried on them).

### The canvas, pixel for pixel (`web/view.js measureView`, `web/gl.js resize`, 2026-12-22)

The map's canvas was made from `clientWidth` and `clientHeight`, which the browser rounds to whole CSS pixels. Its place
on the screen is a whole number of screen pixels, so at some scalings of Windows the canvas was a pixel larger or smaller
than its place, and the browser stretched the whole map to fit. Found while the names were measured (above).

Read from WebView2 windows of the app's kind, made larger one screen pixel at a time (39 sizes at 150%, 10 at each other
scaling): the page gets the window's inside in CSS pixels, rounded up to a whole number, and that in screen pixels,
rounded up again. So the scaling alone says which sizes were off:

| Windows' scaling | the canvas | at these widths of the window's inside (heights alike) |
|---|---|---|
| 100, 150, 200% | always right | |
| 125% | a pixel too large | one in five (5n + 1) |
| 175% | a pixel too small | two in seven (7n + 4, 7n + 5) |
| 225% | a pixel too small | two in nine (9n + 1, 9n + 2) |

With the sizes of Windows' own frames that means: at 125% a maximised window was off in height on any screen 1080, 1440,
1800 or 2160 pixels high; at 175% both of the app's windows were off in width as they open; at 225% both in height. In an
ordinary browser, which the app falls back to, a zoomed page has a scaling of its own: on a 150% screen at 110% (165% in
all) and at 90%, a window as large as a maximised one was off (the app's own windows do not zoom: pywebview stops Ctrl and
the wheel). The first estimate, one width in three at 150% and one in two at 200%, came from boxes given
their sizes inside a page: no window gives its page such a size.

Before and after, on the app's own page in such a window (beside the screens, without the focus): the canvas read back
and compared with what Windows shows of the window. "Detail" is the steps from pixel to pixel, squared and added up, on
the screen in % of the canvas's own, in the softest and the sharpest seventh of the window.

| Scaling, the window's inside | canvas, its place | shown as drawn | detail kept | now |
|---|---|---|---|---|
| 125%, 1920 x 991 (maximised, Full HD) | 1920 x 993, 1920 x 992 | 73% of the pixels | 64 to 93% | 100%, 100% |
| 125%, 1381 x 846 | 1383 x 848, 1382 x 847 | 62% | 57 to 86% | 100%, 100% |
| 175%, 2426 x 1511 (as the main window opens) | 2427 x 1512, 2428 x 1512 | 72% | 64 to 92% | 100%, 100% |
| 175%, 711 x 916 (as the Compact window opens) | 712 x 917, 713 x 917 | 72% | 63 to 90% | 100%, 100% |
| 225%, 3122 x 1946 (as the main window opens) | 3123 x 1946, 3123 x 1947 | 76% | 66 to 93% | 100%, 100% |
| 150%, the page zoomed to 110%, 3840 x 2054 (maximised, 4K) | 3840 x 2054, 3840 x 2055 | 76% | 69 to 93% | 100%, 100% |

At the other sizes, and at 150%, both show every pixel as drawn. Stripes one pixel wide, the finest there is, kept 5 to 7%
of their contrast in the softest band. The softness stood still while the map moved: it did not pulse as the names had.

Now `measureView` takes the canvas's place from `getBoundingClientRect` times the scaling, rounded, and keeps it in CSS
pixels in `mapView`, exact and often a fraction (1105.6). Everything that needs the map's size takes it from there (the
drawing, the overlay, the dragons' canvas, the wheel's zoom on the mouse, what is in view), so one CSS pixel of the
drawing is exactly as many canvas pixels as the scaling says. `spike/test_mapsize.js`: single pixels drawn over the map
must be on the screen as drawn, in hidden browsers at four scalings (26 planted bugs caught, and the code of the day
before).

Not covered: a window on a second screen whose scaling is not the main one's. The app tells Windows that it knows one
scaling, the main screen's (pywebview's `SetProcessDPIAware`), so Windows itself resizes the whole window's picture
there, its text too: with the main screen at 150%, a window 1,385 pixels wide beside a 100% screen held a page of 2,079.

### The small squares of the closest map (2026-12-22)

The player asked whether the small squares of slightly other colours seen close up can be cleaned up: the tiles' own
compression blocks ("The tiles as one picture", above). They can, and the colours come out nearer to the original. The
game draws its map from these same pictures, so a cleaner one was the player's to choose: "Clean it up", after
before-and-after pictures of nine places (they hold the game's map, so they are kept outside the repository). It is the
one change the app makes to the game's own map pictures.

What the squares are: zoom 0 has 0.89 bit for a texel (ASTC, 12 x 12). On nine whole tiles 9 to 44% of the blocks are
one colour, stored exactly, and nearly all others two colours and a mask between them. A block full of thin lines
spends its bits on the mask and rounds its two colours for it, some to 12 steps from dark to bright: half a step is
then 4 to 14 levels of 255 (90th percentile). That rounding is the tint. Of the visibly tinted blocks beside even
ground that is stored exactly, 56 to 73% are off by less than their own half step and 75 to 84% by less than one and a
half. In the Lanayru Wetlands (world x 1812, z 126) a block says the water is (69, 80, 92), its exact neighbours say
(64, 83, 89).

Compared on nine real places of 500 x 500 units (busy ground, contour lines, a road, water, snow, a town, the desert,
the sky, the Depths) and on nine pictures whose original is known, compressed as the game's are (rms, levels of 255):

| | visible squares, real places | tint left on even ground | error on even ground | error on lines |
|---|---|---|---|---|
| as it is | 9.2% | 2.25 | 1.92 | 8.67 |
| each block's colour from zoom 1 | 11.8% | 3.08 | 2.44 | 8.82 |
| the blocks' edges smoothed | 0.7% | 1.99 | 1.70 | 8.64 |
| both | 0.8% | 2.85 | 2.23 | 8.79 |
| the colours moved within their rounding (chosen) | 0.9% | 1.50 | 1.42 | 8.61 |

A visible square is a block's edge, even along both its sides, with a step of 3 or more. Six of the nine originals are
the game's own map after an early version of the last method, which could favour it; the three drawn by a script say
the same (tint 2.45, 2.88, 2.14, 2.57 and 1.62 in the table's order).

- Zoom 1 is no truer picture. On even ground the two agree (0.0 to 0.1 on average, rms 0.5 to 0.9), but zoom 1 has
  blocks of its own, 9.5 units wide against 4, and beside lines the two are 5 to 18 apart: it draws the contour lines
  thicker and leaves some out.
- Smoothing the edges alone hides the blocks' outlines and leaves their tint.
- Going past the rounding (1.5 or 2 half steps) made lines worse.

How the app does it (`tiles.decode_clean`; the work is `astc_decode_clean` in `tools/astc/astc.c`), for zooms 0 and 1, once,
as `tilestore` decodes a tile, so that drawing costs nothing more:

- Each coarsely stored block's two colours are moved, each by no more than half its own step, to where the texels along
  the block's edges meet the neighbours' (least squares with a pull to the stored colour; an edge that a line crosses
  counts little). What is left of a step at an edge is then spread over 4 texels, as far as both blocks' rounding allows.
  In the example it arrives at (64, 83, 90). A colour stored exactly never moves.
- Half a step is half the way to the next level of each stored value, taken through the block's own way of storing a
  colour. A step that makes the two ends swap, or that turns the bit which a difference's value carries for the other
  one, is no rounding: counted at first, it gave 3 to 15% of a tile's blocks far too much room (up to 110 levels).
- A tile is cleaned with the five nearest rows of blocks of the eight tiles around it, the even and the odd blocks of
  the whole map in turn (two rounds of two turns, and one block more to look at). That is all a block's result depends
  on, so tiles cleaned one by one are the whole map cleaned at once: 2 x 2 tiles at four places, 0 texels apart.
  Cleaned alone, its borders came back as lines (the worst one: 27% of its edge in visible squares against 3% inside).
- The tiles around it are read in the variant its own name tells (the towers and story changes they share), and for what
  it does not tell as open and after. Against whichever variant fits best, that is a worse fit at 0.6% of the surface's
  borders and 0.4% of the sky's at zoom 0, 0.9% and 11.9% at zoom 1 (the sky's clouds where a tower is closed).
- The numbers in it were measured on the nine known pictures: each one halved or doubled changes the mean error by about
  0.01 at most, of the 0.12 gained (5.30 as stored, 5.18).

On the nine whole tiles of the places above, with the app's own code: visible squares from 1.1 to 21.2% of the even
edges down to 0.2 to 1.2% at zoom 0, and from 1.0 to 22.1% to 0.3 to 1.4% at zoom 1. Lines keep 97.9 to 99.9% of their
darkness and 98.8% or more of their sharpness. No texel ends further from the stored one than its block's rounding
(0.5 over at most: whole numbers), with the half steps worked out a second time from the specification, block by block, on
five whole tiles; no one-colour block changes. What stays: a small real patch of a third shade keeps 95% of the colour
it has now, and about one square in ten is still there, mostly where three colours meet.

What it costs: a 3000 px tile's decode takes 1.6 to 1.9 times as long as before on one thread, an 840 px one's 2.5 to
3.5 times, the eight tiles around it read (89-117 to 132-206 ms and 11 to 39 ms; 143-206 to 245-342 ms and 18 to 50 ms
with the game and other work keeping the processor 80% busy). The plain decoder was made twice as fast for it: the bits
read 64 at a time, a mask's places worked out once a block, the four channels at once; the same pictures bit for bit, on
all of the game's 6,446 map tiles and 31 million random blocks. Asked six at a time, cold, as the browser does, the game
running (medians of 5): one piece of a 3000 px tile 181 to 296 ms, 32 pieces of two tiles 391 to 574 ms, 12 tiles of 840
px 142 to 249 ms, 30 tiles of 300 px as before. A tile is made once; its PNG is 13% larger (zoom 0) or 9% (zoom 1), and
the memory used stays the same. A tower's reveal has its new pictures 0.12 to 0.34 s after it starts (0.09 to 0.24 s
before; one run each) when none is made yet; it waits up to 1.8 s for them under its glow. `firstrun.TILES_VERSION` 2
clears the tiles decoded before, once.

`spike/test_tileclean.py` packs made-up maps into blocks by the specification and checks the rules above on them, and
that the decoder still reads every kind of block as 1.3.0's did (34 planted bugs caught). A tile beside it that cannot be
read (a damaged or locked file) counts as none there: it fails for its own place only. Seen by the player in the app the
same day ("Looks right").

Left as they are: zooms 2 and 3 (not asked for: their blocks are 8 pixels wide on the screen at most, against up to 24 at
zoom 0; their tiles are not whole numbers of blocks, which `decode_clean` needs), and the temples' own maps, stored in
blocks of 4 x 4 with nine times the bits for a texel.

## Reading the game's code (`spike/xref.py`)

`cache/work/main.bin` is the game's `exefs/main`, decompressed with its relocations applied (the recomp's `nso.py`).
`xref.py` finds strings in it, the code that loads their address (ADRP + ADD/LDR pairs), callers of a function, and
disassembles functions (capstone, from `build/venv`). This is how the tile naming (`main+0x9ef048`, `0x9eea88`),
the geoglyph panes (`main+0x3f97c8`, the map screen's setup) and the tile table were found; the running game's
memory confirmed each.

## Save format notes (progress.sav)

- Header: magic `0x01020304`, version, offset of the data section.
- Hash table of (u32 field hash, u32 value) grouped by type; an entry with hash 0 starts a group (value = type
  index, order in `app/save.py`). Values that don't fit in 32 bits point into the data section.
- Bool64bitKey (per-object flags): one entry pointing to a sorted, zero-padded list of the u64 keys that are set.
  Keys are actor instance hashes from the map files.
- Struct members keyed by an actor (IsAppearKorok, IsTreasureBoxOpen, ...) use murmur3 of the actor's instance
  hash written in decimal.
- Play time: two UInt counters (`3849581924` = `0xE573F564`, `1066245510` = `0x3F8D9D86`) both grow in seconds; which
  one the game shows is not known yet. Compared over every save and backup (2026-11-09): in the recomp they tick alike
  and both stop at times (80 s counted in 127 s between two saves); on the main save the second is 58,180 s (16 h)
  ahead, a gap from before the recomp that stays constant in it, and about 137 s on a game begun in the recomp. So the
  first is the active time, the second the total.
- Quest destinations (RSDB/Challenge `Steps[].DestinationPoint`): a step can have several, each with a `BlackOutFlag`,
  a Bool or BoolExp that takes it off the map once true (Regional Phenomena: `SageOfFire_IsCompleted_Exp` and the three
  others; 18 quests have such steps). `adventure.py` keeps them all (`dests`) with the BoolExp programs (`exp`); the
  server evaluates them for the save and live (`qoff`). A step without a text (`IsNotChangeAdventureLog`) keeps the
  log's text of the step before.
- Character Profiles: `UI/CharaDirectoryParamTable/Default` in Bootup.pack gives the list's order and, per character,
  `SwitchParam`: [{Flag, Key}] tried in order, the first whose flag holds (none = always) naming the version shown.
- Shrines' DungeonState: Hidden, Appear, Open, Enter, Clear. Appear only means it stands in the world (115 of 152 on a
  new game); the map shows it from Open.
- The page's settings: `prefs.json` in the data folder (`server.py` prefs, `web/prefs.js`), because the window's own
  storage is tied to the server's port, which changes at every start.

## Which save the game is playing (1.4.0 f, 2026-12-21)

The app shows the save the running game loaded or last wrote (`livedata.played_check`, `savestate.match_slot`,
`savestate.pick_slot`). Until 1.3.0 it was found by matching the game's Bools and Enums with every slot's save, ties
broken by the play time nearest at or below the game's; an app started after the game had played past a later save of
the same playthrough (all flags alike) took that later one. Read on 1.4.3 (the main recomp) by Claude, driving the game:
- **The game's own word: `CaptionData.SelectedSavePathIndex`** (an Int of the GameDataList's CaptionData struct,
  hash 0x2834256B, SaveFileIndex -1: never saved, default -1; one copy, read with `get_unsaved`). The code: main+0xb49178
  (called from 0xb4904c, the save list's decide) sets it to the chosen list entry's slot and `SelectedSaveDataListBtnIndex`
  to the button's index; the list object is `[[main+0x3967728]]` (count +8, items +0x10; each entry's byte 0 is 5 and its
  word +4 the slot, newest first: 0, 4, 3, 2, 1, 5 matched the files' dates). main+0xcdaa3c sets it to -1. Its readers
  (0x3ecc68, 0xaa3900 `MapPartsScreen::AreaPane::CaptionMode`, 0xb453cc, 0xba3a68, 0xd3a96c) look the entry up for the
  caption shown beside the list.
- On the game: opening System > Load set it to -1; moving the cursor did not change it; selecting an entry (the "Load
  save data?" prompt) set that slot (4, then 3, 1); Cancel set -1 again; Load kept it, and the play time jumped to the
  save's own at once (slot 4: 400,577; slot 1: 395,964). A manual save into slot 0 after loading slot 4 left it at 4. So
  it names the slot of the last load from the game's list, or -1 once the list was opened since without loading. The
  title screen's Continue opens the same list ("Select save data to load.", then the same prompt): loading slot 3 from
  it set 3. Only the list's code writes the field, so a load made otherwise (a death's reload: not checked on the game)
  leaves it as it was.
- **The caption fields** (`CaptionData.Date.*`, `IsAutoSave`, `LocationName`: SaveFileIndex 2, caption.sav) in the live
  data change only when the game writes a save (the manual save's took the Save prompt's moment, 15:28:27, the file
  15:28:43) and at boot (they held slot 5's caption, the last the title read). Opening the list, its prompt and loads do
  not touch them, so they cannot tell a load from a write. `CaptionData.SerialNumber` is 0 in every caption.sav. The
  second play time counter (`PLAYTIME_TOTAL`) is per save too: a load sets it back.
- **Hero's Path**: after a load the live array is the loaded save's (slot 1: its 80,318 points), and the game adds a
  point every few seconds of play even with Link standing still (80,333 a minute later). A save whose last points the
  game's do not continue is another branch (slots 2 and 4 after loading slot 1). With Link standing still the points
  added are those a save made later at the same spot holds: after loading slot 4, the old slot 0 (made 24 s of play
  later, at the same spot) matched the live path. The path rules saves out; it cannot name the loaded one. The game
  wrote footprint.sav only when its contents had changed (a save whose path was the file's left it, mtime and hard links
  and all; the next, after loading another branch, wrote it).
- **The rule built** (`pick_slot`): candidates are the saves within LIVE_DONE_AGREE of the game's flags, not past its
  play time, and not ruled out by its path. At a load the app sees: the named slot if its play time is the game's (the
  seconds since the load, plus 3), else the one save whose play time is. At its first sight of a game: the named slot,
  unless a save written in this run of the game (its file's time after the process started, `livedata.game_start_time`)
  with a play time at or past the named one's is on the path: the newest of those, exact if written after the latest
  moment the load can have been (play time counts no faster than the clock: now - (game's play - named's play), 2 s for
  whole seconds), else a guess (a save written in this run before the slot was loaded again can share its flags and,
  with Link standing still, its path). The named slot itself written in this run is "saved it last". A save the game's
  path goes on from further than from the named slot's makes it a guess, that save shown: the game may have reloaded it
  without the list (a death's reload), or Link stood still where it was made (the old slot 0 above). Nothing named: the
  only save on the path, else 1.3.0's rule, a guess. A first sight is matched again when the game's word changes (it is
  set at the prompt, before Load is answered, and -1 again at Cancel). A guess says so in the header ("(a guess)") and
  in the status row "The save the game plays" with its reason; the report lists each candidate with what was weighed
  (`gamereport.played_report`). The reviewer's run (2026-12-21) found the death's reload, the prompt and the own-slot
  label; all three are handled as said.
- Checked on the game the same day with the new code: the app's first sight with slot 1 loaded 678 s of play before
  (slot 2, a later save of that playthrough, nearer in play time): slot 1, "the game loaded it"; after a manual save into
  slot 0: "the game saved it last"; a test server watching slot 3 loaded from the list: "the game loaded it"; the game
  started again and slot 3 loaded through the title's Continue, then the app's first sight: "the game loaded it".

## Live memory

Guest addresses are host addresses in the recomp; the main module is at `0x7000000000` (else found as the first
region of 16 MB or more holding a MOD0 header). UltraTears keeps guest = host too, with the main module at
`0x800000000` in read-write memory (its `src/runtime/rt.h`), the game's code intact: every signature is found there at
the same offsets. Link's position: `[main + 0x3ad9308] + 0x58` (three floats x, y, z), and 12
other chains (`spike/memprobe_cli.py chains` writes them to `chains.txt`). All 13 survived a game restart. These offsets are into the game's own program
(TotK 1.4.x, build id `277178b7`), not the recomp's, so they move only with a game update.

### Game versions: a measured table, else worked out from the running game (`builds.py`, `autolayout.py`, 2026-11-12)

How `livegame.Live` gets a running game's layout, in order of trust:

1. **1.4.3 itself**, by its build id (`builds.is_base`: `277178b7...` at main + 0x3568440): the class constants.
2. **A measured row** of `builds.py`, by build id: 1.0.0 (Weeping of the Empire) and 1.2.1 (the recomp 0.4.0 built
   from the 1.2.1 update; measured with a 3-minute recording at 10 Hz of the user walking, riding, fast travelling and
   going through a shrine). On 1.2.1 the globals moved but the objects are 1.4.3's nearly as they are: Link's
   transform 8 bytes earlier, the riding words and the fast-travel word where 1.4.3 has them counted from the
   transform (+ 0x3D0 and + 0x1D8C, + 0x23A4; 1.0.0: + 0x3B8 and + 0x1D74, + 0x2384), the camera's copy where 1.0.0
   has it. The fast-travel word is also on whenever the game takes Link out of the player's hands (17 s by his horse
   before mounting), on 1.0.0 as on 1.2.1. **1.1.0** has a row since 2026-12-24 (the recomp 0.5.4 built from it; until then 3 and 4 below were
   its way): Link's own object has its fields where 1.2.1 has them, by the code that uses them, the dragons are listed as in 1.0.0, and on the
   running game the row names exactly the places the search finds. Every row of the status list was confirmed there but the stamina's red
   stretch, riding by a ride of 59 m (the words off beside the horse, on from the saddle on), and three shrines gone into one after the other
   were each named right, from the first moment inside. The steps of the experimental version's guide that a player did while the app worked
   this version out are kept by the build id, and count with the row too (`health._guide_steps`).
3. **A layout kept from an earlier run** of that build (`layouts.json` in the data folder, by build id), used at
   once and checked against the first fresh search that finds Link (his transform must be where the search finds it).
   When it holds, the search's camera replaces the kept one (a kept camera place that reads Link's own position is
   dropped if the search finds none), and the copy beside the map's name is added once Link has walked with it
   (`Live._auto_kept_with`, `ahead_new`); the file is rewritten without it until then. A kept layout of an earlier
   version of the search (`autolayout.VERSION`) is not used. 1.1.0, 2026-11-13: a layout kept by version 2 had Link's
   own position for the camera (no cone) and no copy beside the map's name (late fast travel); the user saw it on a
   second start of the game. Two threads saving the file at once corrupted it (one temporary file): `keep` has a lock.
4. **A search of the running game** (`autolayout.discover`, about 1 s in a thread, again every 10 s until Link is
   found). Everything is told by what it holds, nothing by an address:
   - the objects: every pointer in the main program's data and bss (from the MOD0 header's read-only tables to the
     end of bss) that leads into committed memory outside the program: about 1,000 on 1.2.1, each read for 12 KiB;
   - the game data manager: the object with a (count, entries, names) descriptor whose name table holds the save's
     Int names, the one with that descriptor earliest in it (+ 0xD0 on every build measured);
   - Link: of the 3 x 4 transforms with an orthonormal rotation and a place in the world for a translation, the one
     whose translation the most places hold a copy of, to the float (34 as he stood still on 1.2.1, the camera's 7,
     every other 2 or fewer). Whole-number places are skipped (a 'transform' of 0s and -1s with (0, -1, 5) for a
     translation has hundreds of triples near it) and so are directions ((1, 0, 0)): both fooled the first runs;
   - only in a loaded world, and only with his camera (2026-11-13). The camera's own transform is the one with the
     next most copies (84 to Link's 438 on 1.1.0), a few units from him. Without Link in the world it has the most,
     and it was taken for him on 1.1.0 with the app open while the game was started: at the title screen, whose
     scene it drifts through (so it even passed for Link walking), and for the two seconds a save takes to put him
     down. That object follows Link in play, so the map showed "Link" a few units off with no camera, and the words
     counted from it never told a ride or a travel; the wrong layout was then kept. Now nothing of Link is looked
     for until the map's name is found (the title screen has none), and Link is taken only when a second transform
     with 5 or more copies stands 0.3 to 60 units from him: with the camera for Link there is none. Should a version
     have no such name or no such camera to find, one of the two is enough after six searches that did not find him
     with a save loaded (hearts or play time in the game's own data): the name without a camera, or a camera without
     the name, never neither, which is the title screen;
   - his own object: where the most of those copies are; his transform the first there (the same again 0x60 on: while
     he moves the first can be the one a frame behind, so if the one found has a twin 0x60 before it, that is his);
   - the independent copies (`CHAINS`): those outside his object, one per nearest pointer, pointers that alone
     lead to their object first;
   - the camera: the place that holds the camera transform's position (`cam_at`) right after a copy of Link's
     position, found from the camera's copies of its own position. The copy before it need only be within 3 units of
     him (`CAM_LAG`): the camera's object keeps his position a few frames behind while he walks, and a search made as
     he walked, which asked for it to be within 1 unit, found no camera (1.1.0, 2026-11-13). (A few units from Link
     was not enough either: while he walks, a copy of his own position a frame old passes for it, and reads as no
     camera once he stands);
   - the copy of his position beside the map's name (0xC8 after it on 1.0.0, 1.2.1 and 1.4.3), taken when it holds
     his position: `AHEAD`, below;
   - the map's name: the 16 bytes 0x50 before a `MinusField` that hold `MainField` (its first letter is cleared
     while Link is in a shrine); the shrine's name: the `DungeonNNN` most places hold, found by the search made
     while he is in one; the dragons: four records 0x68 apart behind the pointer 0x10 into an object, each a
     rotation and a place on a dragon's rail;
   - the riding words and the fast-travel word: a version has all three at its own distances from his transform,
     and they are told only at rest: the set is taken whose flag is 0 and whose two pointers (see below) are both
     null, 1.0.0's set first. On 1.2.1 the place of 1.0.0's fast-travel word holds a 3, which rules that set out
     (as a pointer's upper half it may even lead to memory the game has, so only "null" tells), while on 1.0.0 the
     other set's places hold 0 like anything unused. While Link rides or travels no set is at rest: none is taken,
     and they are asked for again once a second, a few reads (`autolayout.words` from `Live._auto_tick`; left to the
     next search 45 s on, two searches in a row fell into a travel on 1.1.0). If a ride or two travels then go by without them (the status list's own cues,
     `health_note`), the other distance is taken, once (`Live.auto_other`), and kept with the layout only after it
     has told a ride or a travel (`auto_proved`: any word that holds 0 passes for the other one). A jump counts as a
     missed travel only if Link was there until 20 s before it (a save loaded from the title screen is not one).
   A search that still lacks the dragons, the map's name, the save data or those words is repeated every 45 s, a dozen searches
   in all, then every ten minutes.
   The result has the shape of a row (`where`, `profile`), so the rest of `Live` reads through it unchanged, with
   `ANCHOR` set: Link's position is then his transform's, given only while a copy in another object agrees (two
   copies agreeing would prove nothing: two that only held where he stood agree for ever). It is `found` until Link
   has walked 5 units with a copy following, then `confirmed` (the copies that stayed behind are dropped) and kept.
   Walked: 30 units or more between two readings is the game moving him (a save loading, a travel), and the count
   starts again from there. A `found` layout that has not read Link for 20 s is searched for again and replaced.
   Checked on the running 1.1.0 game with a test server up before the game was started (2026-11-13, every search
   logged): nothing taken at the title screen (four searches) nor while the save loaded (the map's name there, Link
   not yet), then Link's own transform, camera and words, the same as a search at rest; and with the main recomp
   treated as an unknown version, 1.4.3's own places for the transform's object, the camera, the map's name, the
   words and `AHEAD`.
   On the live 1.2.1 game with the rows switched off (`TOTKNOTES_NO_ROWS=1`) the search found the row's own
   addresses for everything the row has, every status row lit, and the kept layout was used and checked after a
   restart of the server. `python app/autolayout.py` prints the search's result beside the row's (or 1.4.3's own
   layout) for the running game. `spike/test_autolayout.py` checks all of it on a made-up game (no game needed).

#### When a fast travel shows

(`Live.AHEAD`, 2026-11-13). Where the loading screen's own frame counters can be read
(the next sections) the page follows them. Where they cannot, it times a fast travel from the moment Link's position
jumps (`web/travel.js` TRAVEL: the icon warps out 12 frames later, a guess: see below). Which copy of the
position tells that moment matters, as each source read every 2 ms on the running main recomp showed: the copy beside
the map's name (`[main + 0x3a75a40] + 0x42c`) and the third chain take the destination as the loading screen begins,
1.3 to 1.9 s after the fast-travel word goes off; Link's transform and the first chain only 3.4 to 4.0 s later, 0.17 s
before the word comes on again as he forms. On 1.4.3 the two early copies outvote the first chain, so the app's
position jumps with the loading screen. On a measured row the transform has a vote too (`POS_MATRIX`) and stood with
the first chain against the one early copy; on a worked-out layout the transform is the position. Both gave the jump
3.4 to 4 s late, and the map's fade and the icon's warp with it (reported by the user: in step on the main recomp and
UltraTears, late on the others). `position()` now gives the copy beside the map's name while it is more than 60 units
from the rest (`_ahead`; for at most 90 s, should it ever stay apart). The rows name it (`AHEAD`); a search takes
the place 0xC8 after the map's name when it holds Link's position. With the main recomp treated as an unknown version
the app's position jumped with that copy on two travels, 0.9 and 1.4 s after the word went off, and the transform 5.4
and 1.4 s after that. Not run on 1.0.0, 1.1.0 or 1.2.1 since (the rows' copy is the one their chains already had).

The loading screen, measured from pictures (2026-11-13; the game window captured at 42 frames a second, each frame stamped
with the clock the memory readings use, the main recomp, two recordings of four fast travels each, one short in each).
Counted from the moment the fast-travel word drops, the loading screen's map is up 0.31 to 0.39 s later (0.35, to the
frame, in all eight), and the map starts to fade out 3.18, 3.08, 3.25 and 2.61 s later in the second recording (3.23,
3.63, 3.24 and 2.79 in the first): about 3.1 to 3.6 s on a long travel and 2.6 to 2.8 s on a short one, so no constant
after the word's drop is exact (the spread is 0.5 s). The UI runs its own frames (the old map holds 30 of the map
change's frames, which begins 21 frames after the icon's warp-out), so a hitching game stretches it. The app's position
on the main recomp (the two early copies outvoting the third chain) jumped 0.87, 0.56, 0.90 and 0.51 s after the drop
in the second recording; the timeline the page plays from that jump (icon 12 frames on, map change 21 frames later, the
map holding 30 frames) puts the fade at 2.97, 2.66, 3.00 and 2.61 s: early by 0.21, 0.42, 0.25 and 0.00 s. That is
the accuracy of the current timing on the main recomp, which the user sees as in step. Link's own transform jumps
1.9 to 6.0 s after the drop (the destination's distance), so it says nothing of the screen.
What did not hold: the first recording found 1,334 words of the game's state changing together 2.60 s before the fade
in four travels (within 0.06 s) and a static Bool at main + 0x3add330 that pulses at that moment; the second recording
found no word within 0.03 s of a fixed distance before the fade in all four travels, and the pulse came 2.3 to 2.7 s
before it. There is no one game event the fade follows; what it follows is the UI's own frame counter, which was found the same
evening (the next section; it was not within three pointers of the loading screen's static object: the screen is made
for each travel and kept in the UI manager's table).
Earlier the same day a table of seconds-after-the-word per build (`builds.TRAVEL_AT`, 3.05 s for 1.1.0) was added from
the user pressing a key at "the icon's teleport animation": the presses came 3.3 to 3.4 s after the word, which the
pictures show is the fade, not the icon, so the number was wrong and was removed again.

#### The warp's haze and a travel from beside a shrine (2026-11-24)

- **The haze.** The player saw an oval haze around Link's icon as it warps on the loading screen's map that the app
  did not draw. A frame dump at frame 10 of the icon's Warp (`spike/dumpwatch.py warp OUT 10`: the app's own
  loadingfade reading fires the dump, no text log) shows the loading layout's pass drawing the icon's three effect
  panes as the app does: P_Effect_06 (G_Beam, the ring), P_EfLine_12 (Ofx_Line, the streak) and P_EfLine_13
  (Ofx_Line with two Ohtasan_Elec, a 415 x 257 quad at that frame: the game's matrix scales 384 x 117 by 1.08 and
  2.2, the pane's animated w and its h). The haze is P_EfLine_13. Its fragment shader (83939914d77ac161) is: colour
  t0 + t1 x t1.a + t2 x t2.a, alpha t0.a with t1.a and then t2.a, each the smaller where the material's word sets bit 7
  (and bit 15), the larger otherwise; this material's word is 0x8080, both smaller. The app had a guess for three
  textures (colours summed, alphas multiplied), which made the line about three times fainter: now the game's
  (`gl.js` mode 3). Ofx_Line's alpha is 0.01 to 0.1 over most of the quad with a bright core, so the haze is faint
  and wide, as in the game's frame. The Ohtasan_Elec coordinates were checked against the game's texture matrices
  (rotation 45 and 30 degrees, scale 3.29 x 4 at the dumped frame, about the pane's UV): as the app's.
- **A travel from beside a shrine.** The page tells going into a shrine (a jump of hundreds of units from beside its
  door) from fast travel (a jump that lands where one can travel to). The places one can travel to were the shrine,
  tower and lightroot icons; the temples' entrances were not among them, so a travel from Serutabomac Shrine's door
  to the Water Temple was taken for going into Serutabomac, and Link was shown there for SHRINE_WAIT (12 s); his jump
  was then seen late, the travel began after the game had already brought him in, and his arrow waited for an arrival
  that had passed, until AWAY_MAX (45 s). Recorded with the player (the live stream and the page's state at each
  reading). The travel points are now the game's own warp points: every `DgnObj_WarpPoint_*` and the like in
  MainField and MinusField (302: 152 shrines, 15 towers, 120 lightroots, the temples' entrances, a few others), where
  Link stands within a unit after a travel; no shrine's inside start (152 `StartPos`) is within reach of one.

#### The loading screen's own frame counters

(`app/loadingfade.py`, `Live.loading_screen`, the live reading's `load`,
2026-11-13). The game keeps its UI screens in a manager's table of 91 entries. A fast travel's loading screen
(`UILoadingFadeScreen`, whose id is the number 0x012EA343) is made about a second before the fast-travel word falls
and freed when it closes: its entry is null between travels (so the objects around the class's static object, which
is only the screen's type, hold nothing). The screen's state byte (+0x16E) is 1 while it opens and 2 from the moment
the word falls (within 14 ms of it in four travels). It holds one controller for each of the layout's animations: an
object whose pointer at +0x18 points at the animation's data (the file's `pai1` section, byte for byte as the file
has it) and whose float at +0x20 is its frame, advancing 30 a second, with a state word at +0x24 (1 while it plays).
Those asked for: `PaLoadingFadeMapIconPlayer_00_Warp` (45 frames, the player icon's warp-out), `LoadingFade_00_MapChange`
(140: the old map to frame 30, black at 70, the new map in by 110) and `LoadingFade_00_Out` (30, the screen going). The
page needs nothing else: it starts each animation on its own clock from the frame the game is at (reading time minus
frame / 30), so a game that hitches stretches the page's animation as it does the game's.
- Found in any build from its own code and files, not from fixed addresses: the sequence that waits for the screen
  (`SeqExecuteOpenLoadingFade`, 0x1fdbcdc) asks the manager for it by that number, a movz/movk pair, with the manager's
  global loaded just before; the code is searched for the pair (`code_slots`: seven places in 1.4.3, through four
  globals, of which the manager's is first by votes, and each is tried until one is a manager: its table holds the
  number, mirrored from the game's own lookup at 0x3e9848, an open-addressing table of (id, index) pairs, here entry
  86 of 91). The animations are found by their bytes, read from the running game's own archive
  (`UI/LayoutArchive/Common.Product.*.blarc.zs`, by `RomFS`, which maps the revision number), among the objects
  reachable from the screen without going through the manager (55 ms for 7,800 objects, once a travel). Nothing is a
  table of the build: a build whose class layouts differ from 1.4.3's (the constants at the top of the file: the
  manager's count, table and lookup, the controller's data, frame and state, the screen's state byte) fails the
  checks (no manager, no entry for the number, no section matched) and says so in the report; it is then timed from
  Link's jump as before and the status list shows "Fast travel timing" as not read (experimental).
- Measured on the main recomp (1.4.3), eight travels, the controllers read every 3 to 5 ms: the screen is made 1.0 s
  before it opens; its Warp begins 0.96 to 1.21 s (four travels) and 1.00 to 2.23 s (four) after it opens, so no delay
  after the word or after the app's jump (0.5 to 0.9 s after the word) is right for all; its MapChange begins 0.778
  to 0.781 s (23.4 frames) after the Warp in four travels (0.71 to 0.79 in the other four, read more slowly); its Out
  begins 3.1 to 6.7 s after it opens (it follows the load) and the screen closes 1.0 s later, when the Out has
  played its 30 frames. The screen closes before the map change is done in seven of eight travels (the MapChange at
  frame 64 to 125 when it did; 140 in the one that took 10 s), so the icon's warp-in on the loading screen does not
  happen on a short load, and the page does not play one: the travel ends when the screen closes.
- Checked against pictures of the game window (the same four travels as the last four above, 34 pictures a second, each
  stamped with the clock of the readings; these four loads were long enough for the change to reach its frame 70, which
  the page's squeeze, added later the same day, leaves as it was; on a short load the page now plays the change's rest in
  the screen's Out and goes dark there while the game's screen does not): the darkest picture came within 0.03 s of the
  counter reaching MapChange
  frame 70 (-0.003, +0.026, +0.023 and -0.016 s), and the picture reaches half its brightness at frame 58, not 50, as a
  smoothstep fade blended in linear light gives (the same 0.26 s late in all four): the counters are what is on screen.
- The page (`web/travel.js` `noteLoad`, `travelStep`) works on an animation's start from the frame it is at; the icon goes
  when the Warp begins (the arrow stays where it was until then, up to 3 s with no screen, then the timers take over),
  the map change starts at the game's frame (the old map held, the new one in), the map shows the new spot in full as
  the Out's 30 frames play, and the travel ends when the screen's entry goes null. Simulated in the browser with the
  measured timeline: the icon at 0.994 s against the game's 1.0, the map change at 1.774 against 1.78, the end at 4.9.
- Run since on the 1.2.1 game and on Weeping of the Empire (1.0.0), the same day, through the test server: the manager,
  the entry (83 on both: 86 on 1.4.3) and the three controllers were found by the same code, with no table. Weeping's
  loading screen made no map change on the travels read (`MapChange` stayed at 0: a build whose screen differs), and
  its controllers' state word (+0x24) reads 1 from the screen's making, where 1.4.3's reads 0 until the animation
  plays: the first version took "state 1" for begun, so the page took the icon's Warp as begun at the screen's making
  and hid Link at once with no warp, then played the arrival as expected (reported by the user, 2026-11-13, worst on
  Weeping and 1.1.0; reproduced by replaying the recorded readings into the page). An animation is now begun when its
  frame is above 0 and either came from about nothing (below 1) or has moved since it was first seen: the state word
  is not used, nor is a frame left at its end by the screen before (140 on the map change at the making of some
  screens). `spike/test_loadingfade.py` has both cases.
- Confirmed on the other builds since: 1.1.0 read on five travels on 2026-11-13, SkyboundTOTK the same day ("The loading screen's icon
  warps in again"), and on 2026-12-24 UltraTears over three travels and 1.2.1, 1.1.0 and 1.0.0 over those of "Travel on game 1.2.1, 1.1.0
  and 1.0.0". The report
  (`gamereport.game_report`) carries the route (the
  globals the code gave, the entry found), the controllers matched and each travel's timeline, so a player's report
  says what failed. `spike/test_loadingfade.py` checks the finding and the reading on a made-up game, and that 1.4.3's
  real code gives 0x3960158 first.

#### The loading screen's map pans

(found 2026-11-13, `web/travel.js` `PAN`, `panOf`, `stepMapChange`). The screen holds two maps (the parts
`Pa_Map_00` and `_01`, each the game's own map widget) in two panes, `P_CaptureMap_00` and `_01`, which the layout's
`MapChange` only fades (opacity, frames 30 to 70 and 70 to 110). Pictures of the screen showed the maps drifting by a few
pixels, sideways on some travels and up or down on others; the panes' translation (+0x30, +0x34 of the pane objects the
screen keeps at +0x278 and +0x2b8) read every 5 ms over four travels (190 to 740 units long, east, west, north and
south) is what moves them, set by the game's code, not by an animation: the old map's pane goes 50 layout units along
minus the unit vector of Link's move (old spot to new, on the map; its length 49.6 on a travel of 266 units, 50.0 on
741, so the distance does not matter), the new map's pane starts at plus that and comes to 0, both on one easing over
the change's 140 frames. The easing read: 0.0137, 0.048, 0.103, 0.183, 0.292, 0.411, 0.524, 0.639, 0.765, 0.863, 0.925,
0.972, 0.995 at frames 12.5 to 132.4 in steps of 10: a quadratic in and out (2x^2 then 1 - 2(1-x)^2, x = frame / 140) is
within 0.02 of it everywhere (smoothstep is worse, 0.03 to 0.04). That is a fit to the readings, not the game's formula:
the code that sets the panes was not found (the map screen's own code was looked at first, by mistake, and the loading
screen's constructor at 0xad110c names the two map parts and the panes).

Changed 2026-11-13, after the user's test of 1.1.0 and Weeping of the Empire (1.1.0 read, three travels, then two more):
- The unit is the layout's size, not the 1280 first assumed (a Switch screen's width, never checked): the layout file
  (`blyt/LoadingFade_00.bflyt`, its `lyt1` and root pane) is 1920 by 1080 on 1.4.3 and 1.1.0, the running game's root pane
  object holds the same at +0x50 and +0x54 (read by name, `loadingfade.NAMED['root']`, so a layout made for another
  picture shape gives its own width), so 50 units are 2.6% of the screen's width, not 3.9%. Checked live on 1.1.0 during a change: the panes' ancestors (N_Base_00, N_BarInOut_00, N_MapOff_00, N_Map_00) and the panes themselves all have scale 1, 1 (+0x48), so the units are the root's. All 64 `romfs-patches-*` archives of that install (every screen shape, the pc and xbox prompts) hold the same three animations' `pai1` bytes and the same 1920 by 1080 `lyt1` for this screen as the base files, so a non-16:9 setting does not change what the app matches or the size it uses. Run in a letterboxed window (main recomp, totk.ini window_size 1920x1200, fullscreen 0, output_res 2560x1440, aspect fit, 2026-11-13): the root pane still read 1920 by 1080, the counters moved, the panes were read (one travel); the ini was put back as it was. A different output_res (a layout made for another shape, 2560x1080) was not run.
- The game's own panes are not the amount: on 1.1.0 they stopped partway on four of five travels (once at change frame
  14 with the screen's Out at 30; once at about frame 92 of a long load, the new pane 23% of the way from its place),
  while the counter went on. The page now takes only the way from them (the new pane's start, plus the unit vector,
  once it is 10 or more units from 0: `loadClock.dir`) and plays the amount on the easing above from the change's frame;
  where the panes cannot be read the way is Link's move on the map.
- Fitted to the time there is: the map change begins as the game's MapChange counter does, or, where that counter is not
  seen (Weeping: it read 0 on every travel; on 2026-12-24 it moved there as on 1.4.3), 23.4 frames after the Warp, as it began on 1.4.3 (23.3 to 23.4) and 1.1.0 (23
  to 24.5); and never after the screen's Out. When the Out begins before the change has played (the Out came at the
  change's frame 30 on 1.1.0, whose close came at frame 54 to 60; on the main recomp's long loads it comes at 110 or more),
  what is left of the change, to its frame 140, is played in the Out's 30 frames and never slower than the game's
  counter (`mapChange.squeeze`): the old map fades, the new one comes in and the pan completes as the screen goes. The
  game itself shows less of the change then. Asked for by the user ("fit it in the timings between the initial warp and
  the ending warp"); this is not the game's behaviour, a presentation choice. Simulated in the page with the real
  `applyLive`: counter or none, load ending at 3.0 s, 4.5 s and 7 s after the screen opens, and before the change begins.

#### Finding the screen's objects fast

(2026-11-13). The first travel after the app starts searches the objects reachable
from the screen (up to 12,000, depth 5; 16 ms on 1.1.0, found at once; a search to the end costs 25 to 180 ms by the
object count: 4,400 to 15,700 reads of about 8 microseconds, on 1.1.0's 49 screens). What it finds is kept as the
offsets from the screen to each object (`Screen.paths`, shown in the report), and the next screen is read by following
them and checking each object's own name or animation bytes (a few reads, no search: two travels on 1.1.0 made one
search). A build whose screen lacks one of the six things is searched for it up to 8 times on each of two screens and
then not waited for (`absent`, `ABSENT_TRAVELS`, in the report), so the cost is paid twice, not every travel. The
search is not in a thread: it ran only while the loading screen is up, where Link's marker is not shown.

#### The loading screen's icon warps in again after a long load

(SkyboundTOTK, three travels, 2026-11-13; counters read there through the 32-bit window, entry 83, as on 1.1.0). When the MapChange counter reaches 140 (a load of about 5 s or more after the change began) the Warp counter goes back to 1.7 and runs to 45 again, 3 s before the screen's Out on one travel, and the game's warp flag (Link formed) came 0.7 to 0.8 s before the Out on all three. `noteLoad` took the replay for a new start, which moved `loadClock.warp0` and with it the arrow's hide time: Link's arrow came back on the map for 0.3 s and was hidden again (reproduced in the page with the real `applyLive`: 62 ticks of 5 ms visible; none with the fix, which ignores a frame that goes back). A travel on its timers now ends when they have and the flag has risen, or 15 s later (`FORM_WAIT`). Also: the jump that starts a travel (`noteWarp`, `addReading`) counts height (3D distance over 60 units, as `placeLive` already did), so the light root straight below a shrine, which moved Link 0 units across the map under the same map name, plays its warps.

#### The icons' layer order

(2026-11-13, `web/view.js` `ICON_LAYERS`). The game's map draws its icon types in the order of the icon groups in `blyt/PaMapIcon_00.bflyt` (the Common layout archive; each `N_*Root_00` pane holds one part, a later pane over an earlier one), bottom to top: Dead (R.I.P.), DragonTears, Cave, Building, FairyFountain, ImportantShop, Shop, Korok, ZonauRelief, RecycleBox, TargetArmor, TargetTreasure, Stamp, Dungeon (shrines; the app's lightroots use this part), Labo, StartPoint, Cannon (its part is PaMapIconTower: the Skyview Towers), WarpMarker (medallions), LargeDungeon, Horse, GerudoNest, GerudoChara, Sage, Pin (Pa_Pin_00, then Pa_DungeonCheckPoint_00), Challenge, FrontierPoint, MiniGameGoalPoint, Player. The app drew in its marker lists' order, in batches by look (a batch at the place its first marker came), so shrines and towers could lie over icons the game draws over them (user: they are under others in the game). It now sorts by this order (stable; within a layer stamps first, then done ones, then the rest, as before); the app's chests and Bubbul gems, which the game has no icons for, go below all, any other non-game marker above all (but the voice memories' portraits: below). Which layer the game puts lightroots in is not known (the Depths' check-point part may be theirs); not compared by pictures.

The voice memories' portraits lie under all of them, the chests and gems too, since 2026-12-25 (`layerRank`): drawn above
all, as the app's other markers are, and 44 across, they hid what stood close by (the player). The price, over all 240 with
every kind shown, as portraits with less than a quarter in sight, less than half, and wholly in sight: 64, 92 and 75 at zoom
0.6; 20, 53 and 133 at 1.2; 11, 20 and 197 at 3; 3, 7 and 211 at 6. The icon under the mouse is still drawn over everything.

A done icon's check mark is drawn right after the icons of its look (`mapgl.js` `drawMarkersGL`), so an icon of another look
that covers it covers its mark, as with the marks inside the game's own icons. Until 2026-12-25 the marks came last, over
every icon: that of a found Bubbul gem hidden by a portrait stood on the portrait (the player, at -1111, -0432, 0022 and
-3477, 0440, 0278). Two done icons of one look that overlap still show both marks on top, as each layer of a look is drawn
for all its icons before the next one: both are done, so neither mark says anything wrong.

#### Dragons while the game is paused

(2026-11-13, `web/dragon3d.js` `track`). The 3D dragons are read twice a second and carried on between readings along their rail at the game's speed (5 units a second). With the game paused (a menu, the map) the game's dragons stand still, read live: the moves between readings 0.25 s apart were 1.3 units while playing and exactly 0.0 from the moment the pause was complete (with a slowing 2.0, 1.6, 0.7 around it), but the page kept carrying them on and pulled them back at every reading, a creep and a jump twice a second. A dragon that moved less than 60% of its speed between the last two readings is now not carried on (`run`) until a reading says it moves. Checked with a simulated reading sequence in the page (still head during a pause, no creeping ahead after the first reading; one second to move again after the pause) and against the live positions; not seen by eye in the game.

#### Official and experimental versions

(asked 2026-11-13, `server.py` `is_official`, `guide_of`, `spike/test_guide.py`). The one official version is the main recomp's game 1.4.3 (`LIVE.found == 'same'` in the folder of the game named 'TotK PC recomp'). Every other game, version or recomp is experimental: UltraTears (the same build id, another recomp), the measured rows of 1.0.0 and 1.2.1 (kept: they still read those builds without a search), worked-out layouts such as 1.1.0, Weeping of the Empire, SkyboundTOTK and any other. `live_health` carries `official` and `guide`; the live sample carries `experimental` ({done, total}), which makes the panel's line show "Experimental game version: n of m checks done" at all times, and the status list begins with the steps: stand in the world (row `pos`), walk a few steps (row `build`, only for a layout the app worked out), turn the camera (`camera`), go into a shrine and out (`map`), ride (`riding`, optional: not every save has a horse), fast travel (`warp`, with a note on whether the loading screen's own timing is read). A step is done when its row says ok, which the readings already set when the player does it: nothing new is detected for the guide. What was confirmed is kept per build id in `guide.json` (`GUIDE_VERSION`), so later sessions show those steps as done ('earlier') while the rows go on with their own state. The rest (rupees, found flags, chests, dragons) confirm themselves and are in the details. The report says official or experimental and lists the steps. Run on the main recomp treated as an unknown version (`TOTKNOTES_NO_ROWS=1`, its layout kept from an earlier search): all six steps went ok with the player's camera turn, shrine, ride and fast travel, and the official run shows no guide.

#### Which folder is the official recomp

(asked 2026-11-14, `server.py` `is_official`, `recomp_version`). The official version is valentderah's totk-pc-recomp (github) with the game's code at 1.4.3: the build id is the measured one (`found == 'same'`), the program is totk.exe, the folder's layout is the recomp's (`game_of` names it 'TotK PC recomp') and its installer (`TotK-Setup.exe` or `installer/`) is beside the program; since 2026-12-24 any of what its setup leaves there (`totkfmt.made_by_setup`: "The recomp 0.5.4", at the end of "Game versions"). The release number does not matter (the user, 2026-11-14): the `VERSION` file (`0.4.0+7a37fc3c` in the installed one) is only listed in the report. `totk.exe` also carries the paths of the author's source tree (`.../valentderah/Desktop/Projects/zelda-totk-port`, read 2026-11-14 near the end of its 267 MB), not used: scanning the file at every start would cost too much. Nothing offline can prove who made a folder; a copy of the installer would pass. A later release that keeps the game's code stays official; one that changes it is not 'same' and becomes experimental by itself; one that breaks a reading while the build id is the same shows it as a bad row in the status list.

#### Korok friends

(2026-11-14, `core.js` TYPES.korok_carry `legendAs`, `legendBadge`, `badgeSprite`, `fitIcon`'s `core`). The game's Korok icon is one pane (P_Korok_00) whose Type animation swaps its texture: Type 0 `MapIconKorok` (54 x 54 pixels, the Korok 46 x 42 in it) and Type 1 `MapIconKorok_x2` (71 x 56, the Korok tilted, about 44 x 44, with the x and the 2 drawn over its lower right in the same bitmap, the outlines joined: one connected shape). The two cannot be sized apart in the game's layout. On the map the Korok friend is the game's Type 1 as it was (the player liked it; a version with the plain Korok and an x2 badge was tried the same day and taken back). The legend draws the Korok friend as the plain Korok fitted exactly like the Korok's own entry (the same size and place) with an x2 badge drawn on top (the Korok's cream with a thin dark brown edge, the colours of the x2 in the game's picture as the map draws it, in the panel's heavy font), the badge left out of the fitting. The letters are the font's, not the game's; cutting the game's own x2 out of its picture (it overlaps the Korok's tail, a cut by columns worked) was built and taken back by the player as too hard to get right.

#### The current region

(asked 2026-11-14, not found in memory; the game's own areas looked at). The panel's Link card is to show the place he stands in. Looked for in the running game, with Link in the north-east (Akkala) and then in the Gerudo Desert (snapshots of every scalar GameData field, `snapdiff.py`): of 32 fields that changed, none is a region (counters, an angle, NPC flags). `MapRegion_*` and `MapArea_*` in the names are members of a struct of the map's data, not a current value. The names are in memory only in static tables: the paths `Work/Location/MapRegion_<name>.game__location__Location.gyml` in a table of strings (0x3412defab, 7 copies of the Gerudo one), pointed to by a table of pointers (0x149adf710 + 0x30 per region), pointed to in turn by a sorted array (0x149ae74b8): read-only data of the location table, nothing that says which is current. The game's own areas with shapes: the 160 grid files `Banc/MainField/<A-1>_Static|Dynamic.bcett.byml.zs` hold 635 `LocationArea` actors (Translate, Rotate, Scale, `Dynamic.Location` = the place's name, `RigidBodyShapeType` 0, 2 or 3 or none), all of places: 90 dungeons, 53 wells, about 190 caves by region, 25 Hyrule Castle rooms, the 15 towers, towns (Kakariko 14, Hateno 6, Rito 6, Gerudo 3 ...), spas, sky islands; the regions and map areas (`MapRegion_*`, `MapArea_*`, 16 + about 30) are only `LocationMarker` points (one each, no shape), like the `District` points of `MainField.locationarea.byml` the labels use. The area of a region is the game's own mask of its tower (`UI/Map/MainFieldOpenMask`, `G_OpenMask_NN`, see 'The map's tower regions' above; `tilestore.py open_masks`), 15 of them; whether a mask's tower gives the name the game shows on entering is not yet checked.

#### The area on an icon's card

(2026-12-25, the player's word on an offer of ours; `web/search.js` `regionOf`, `regionWords`, `nameAreas`, `server.py`
`/api/areas`, `areagrid.of`, `spike/test_search.js`.) An icon's card and the search's rows name the game's own map area at its place, from
the grid the Link card uses (`Ecosystem/FieldMapArea`), which every icon of the game's files has had as `region` since the Regions page.
In the sky and the Depths the name ends as the game's own do there: all 21 of its sky areas in " Sky", all 21 of the Depths in " Depths".

Until then they named the nearest of the 16 large names printed on the map, and such a name is a point, not an area. Of the 4,312 icons
591 had a neighbour's (196 in West Necluda, 80 in the Akkala Highlands, whose stable's well said Eldin, 68 in Central Hyrule's sky and Depths, 67 in
East Necluda, 55 in the Lanayru Wetlands, 40 in Hyrule Field, 39 in the Gerudo Highlands, 31 in Eldin Canyon ...), and 544 stand in the three
areas that the game counts to no region (Tabantha Frontier 260, Great Hyrule Forest 147, Hyrule Ridge 137).

**The grid's size was wrong until this day** (found by the review of this change). Its 10,000 x 8,000 cells are the field, one unit a cell: x
-5000 to 5000, z -4000 to 4000. `areas.py` had stretched it over the map's picture, 12,000 x 10,000, so away from the middle of the map
every place had the name of an area nearer the middle, on Link's card and the Regions page too, in every version up to 1.4.2. What shows the
right size: (1) 22 of the game's 23 `MapArea_*` labels stand in their own area, where 9 did (Eldin Mountains' stands 20 units
outside); (2) at all seven places where the location manager's live area changed on the logged flight ("The current place") the grid
changes the same way within 1 to 10 units, where it was up to 589 off; (3) the official app's own areas of the voice memories fit: Eldin's 14
stand in Eldin Canyon and the Eldin Mountains, Akkala's 11 in the Akkala Highlands and Deep Akkala. The checks had used a made-up grid with the same
wrong size; `spike/test_areagrid.py` now makes one as the game's file is, and measures it from the middle.

**Which area is in which region** is in the game's table of places (`RSDB/Location.Product.143.rstbl.byml.zs`): a region (`MapRegion_*`)
and an area (`MapArea_*`) with the same Skyview Tower (`DependenceLocationHash`) belong together.

| Region | Its areas |
|---|---|
| Eldin | Death Mountain, Eldin Canyon, Eldin Mountains |
| Akkala | Akkala Highlands, Deep Akkala, Akkala Sea |
| Lanayru | Lanayru Great Spring, Lanayru Sea |
| Necluda | East Necluda |
| Faron | Faron Grasslands, Lake Hylia, Faron Sea |
| Gerudo | Gerudo Desert |
| Hebra | Hebra Mountains |
| Central Hyrule | none |
| none | Hyrule Field; Gerudo Highlands; Great Hyrule Forest; Hyrule Ridge and Tabantha Frontier; Lanayru Wetlands and West Necluda; Mount Lanayru and Necluda Sea |

**A search knows more names than the card shows:** the area, its region where the area's own name does not say it (`LARGE_REGION`: Death
Mountain and Lake Hylia by the table; Hyrule Field, which the files call `MapArea_CentralHyrule`), and the large name nearest, which is what a
player reads beside the icon on the map. By the table alone 364 icons would have been lost to "faron": the Popla Foothills tower, Lakeside
Stable and Lake Floria stand beside that name and are in West Necluda. So nothing found before is lost, and more is found (icons
found by such a name, their own names left out, before and now: faron 541 and 541, akkala 273 and 353, eldin 566 and 601, lanayru 473 and 533,
necluda 474 and 743, central hyrule 840 and 948; death mountain none and 19, hyrule field none and 587). A word of an area's name can be
in a kind's too ("sky" in Skyview Towers, "great" in Great Fairy Fountains): it finds either.

**The icons the app makes as it runs** (stamps, pins, Travel Medallions, quests, pinned Compendium places) are in no file with an area: the
page asks the server for theirs, each place once, 300 in a question (a Compendium entry of 592 places: named 15 ms after it was
pinned). Not the horse's: it moves up to 30 times a second as it follows Link, which made 60 questions in 2 s, and it opens no card. A game whose grid cannot be read names none; the nearest large name stays the Link card's last resort (`nearestRegion`).

#### The Compact window on top

(2026-12-25, the player: on by default; `totknotes.py` `open_compact`, `topmost`, `web/notes.js`, `spike/test_compactwindow.js`,
`spike/test_hotkey.py`.) The window is made on top unless its button was turned off before (kept with the page's settings, `totknotes.compacttop`);
opened by the hotkey it is on top in any case. The app's window without WebView2 is a browser's, which is put on top once its page asks,
again after 1 and 3 seconds as Windows may not have its title yet. A page in a tab of an ordinary browser window asks for nothing by itself: that
would put all its other tabs over the game too (2026-12-28; the app's own window is told by WebView2's `chrome.webview`, the browser's popup by the name
it was opened with). Where the button was turned off the page asks how its window stands, as the hotkey may have shown it on top.
Whether it is on top is read from the window each time and never taken from Windows' answer: Windows says "done" and does nothing where the asking program has
no right to come to the front (its documentation asks for that right; on 2026-12-24 `spike/test_hotkey.py` met it while the player typed elsewhere, and
runs on a desktop of its own now). A press of the button, in the app's own window, and one of the hotkey give the app that right. A hotkey pressed again
before the page is there leaves the window shown, and two presses of the button at once open one window.

**pywebview's `window.on_top = ...` can stop the app for good.** It sets the window's property from the asking thread with Python's lock
held, and Windows makes that thread wait for the window's own; the window's own thread waits for the lock whenever its page asks for a
file or a reading (pywebview's `on_web_resource_request`). Both then wait for ever, as the threads' stacks show. Until now only a press of
the button at such a moment met it; asked for by the page as it loads, it stopped 3 of 10 openings of the real
window. Windows' own `SetWindowPos` through ctypes lets go of the lock first. Tried with 300 presses while the page asked for
things without a pause: the old way stood still within the first half second, the new one did them all in 5.1 s. The windows' other
calls (`show`, `restore`, `destroy`, `evaluate_js`) go through WinForms' `Invoke`, which lets go of the lock too. So a property of an open
window is never set through pywebview from another thread.

#### The current place

(found and built 2026-11-14, `app/places.py`, `server.py` `place_now` / sample key `place` / status row `place`, `web/nearby.js` `placeLine`, `spike/test_places.py`). The game's own answer to "where is Link", read from its location manager. How it was found: the game has a sequence query `SeqQueryGetCurrentLocation` (name method 0x200961c in 1.4.3); its logic (0x2009568) gets the `LocationMgr` component and calls a getter (0x1fb7758) on it. `LocationMgr` is a component with the name 'LocationMgr' (name method 0x1fb7d44, vtable at main + 0x36d7cf8, its name method the 10th slot); its one instance lives on the heap (0x17d0b47b0 in the measured run). The earlier search of every GameData field found no region because the value is not in GameData but in this object. The object (offsets from its start; `places.py` docstring): a list of the places Link is inside now (head at +0x18, count at +0x28, a pool of 32 entries of 0x68 bytes from +0x44, each a string with its own characters at +0xC, a flag byte at +0x54 and its list node at +0x58), a flag at +0x2929 that the getter tests (set: skip entries whose own flag is 0), and a base location string at +0xD48. The getter returns the head of the list (or the first entry that is on when the flag is set), else the default string. What the list holds (logged five times a second while the player visited towns, caves, shrines, the sky and the Depths): the game's LocationArea shapes Link stands in, up to three at once: towns (`Kakariko`, `Goron`, `Gerudo`, `Hateno`), towers (`Tower06`), caves (`Cave_HateruWest_0008`), shrine doors (`Dungeon0nn`, also in the sky and at towns' edges), sky islands (`SkyIsland00nn`, `SkyIslands_*`), lightroots (`CheckPoint0nn`); empty on open ground. Names come from the game's own `LocationMsg/Location` messages (`places.names_of`, 1,401 entries, 0.5 s; every key seen has one: Kakariko Village, Marakuguc Shrine, Sahasra Slope Skyview Tower, Lindor's Brow Cave). The base location is a `MapArea_*` or `MapRegion_*` string (Depths ones too: `MapArea_WestHateru_Underground`, `MapRegion_HyrulePrairie_Underground`; sky ones: `MapArea_TabantaFrontier_Sky`) that the game sets on arrival after a load (empty during the load) AND updates while Link moves. A first walk of 280 units that stayed inside one area showed no change, and that was taken wrongly for 'it does not follow him'; a flight of 11 minutes and 8,300 units (2026-11-14, East Necluda to Hebra at 150 to 550 units up, position every second, the manager's memory ten times a second) showed that it follows: EastHateru, WestHateru (at 2252, 1330), LanayruWetlands (1191, 970), WestHateru (903, 806), CentralHyrule (815, 756), HyruleHill (-1556, -996), TabantaFrontier (-2218, -1615), HeburaMountains (-3064, -2459). It is a live value of the game's own, at the level of the 23 `MapArea_*` names (the map's area names: Hyrule Ridge, West Necluda ...), not of the 16 `MapRegion_*` regions of the old region labels. Its rule is the area of the position in the game's own area grid (`app/areas.py`, FieldMapArea): at all seven of these changes the grid changes the same way within 1 to 10 units (worked out again on 2026-12-25; until then the grid was read at a wrong size, by which the base seemed to lead it or lag behind it, "The area on an icon's card"). Also changing in the manager's memory while flying, not understood: words at +0x2450 (almost every reading), +0x23f8 and +0x24a8. So the game does keep a live area in its location manager; whether it is what the game's own map or banner names has not been compared. The card shows: the shrine's name while Link is inside one (as before), else the first of the game's list, else the game's own map area at his position from its area grid (`app/areagrid.py`, `server.area_now`, sample key `area`, status row `area`, `spike/test_areagrid.py`; decided 2026-11-14 after the two flights below: exact, no delay, with the game's own names on the sky and Depths layers too), else, only where that grid cannot be read, the nearest region label (the old estimate). The grid is `Ecosystem/FieldMapArea/<layer>.beco` read from the running game's own files by `app/areas.py` (3 s in a background thread, 7 MB, 15 microseconds a lookup; the layer by height as the page does, under -150 the Depths, from 950 the sky); verified on the running 1.4.3 game (Lanayru Great Spring at 3321, 826, the API and the card's text and tooltip), 17 checks on a made-up grid. Not checked: other builds' files (the file names are 1.4.3's), the player's look at borders against the game's map. How it is found in any build (`places.Places`, in the background): the string 'LocationMgr' in the program's data, the function that loads it (ADRP + ADD + RET), the vtable slot that holds the function's address (a word in the program's data equal to its offset or its address), then a search of writable memory for words just below that slot (`memprobe.refs_to`, 3 to 4 s), and a hit counts only if what it points to has the structure above (a closed list, entries at the pool's places, every name inside its own entry; `places.parse`); every word in the program's data that holds the name method's address is tried (up to 8; on 1.4.3 there is one, 0x36d7d40); the object is read again with one 10 KB read at each poll, kept through up to two reads in a row that fail the structure (a read can land while the game changes the list), and searched for again if three in a row fail, every 10 s at first and less often after each search that finds nothing (up to a minute: a search reads all the game's writable memory). If the place names cannot be read the status row says so and the card keeps the estimate. Reviewed by an independent reader (2026-11-14): the torn-read, repeated-search, several-slot and race points above came from that review. A game whose class differs, or a port with 32-bit addresses (SkyboundTOTK's window), is declared unsupported with the reason in the report and the status row `Place Link is in` (shown, not counted as a problem), and the card keeps the estimate. Verified on the running 1.4.3 game: found in 4 s by signature at the measured address; the API said Kakariko Village in Kakariko and the card's text and tooltip followed; `test_places.py` (20 checks on made-up memory). Not checked: other builds (1.0.0, 1.2.1, UltraTears, Weeping, 1.1.0: whether the class and the name method's place match), the player's comparison with the game's banner at spots where two places overlap (the card shows the first of the list, as the game's getter does), and where the region itself comes from while walking (the game's area grid or the tower masks: not compared with the game's map at a spot where they differ). A second flight (2026-11-14, 19 minutes, 12,300 units, Hebra eastward, the player pressing F8 at each name banner and F9 with the map open, the game window copied to pictures at each press, 4 snapshots a second of the manager and every object within three pointers, a full snapshot before and after each change of the base): (1) the game showed no area-name banner at any of the 8 changes of the base location (the only banner seen was a quest notice, Marauders of Necluda / Monster Forces), and the map has no 'current area' caption (only Link's marker and its region labels), so the base is state the game keeps without showing it and there is nothing on screen to compare it with. (2) The three words that change at almost every reading (+0x23f8, +0x2450, +0x24a8, 0x58 apart) are not distances: they fall 30 a second whatever Link does, start at 9000.0 (300 s) and keep fixed offsets between them (621.7 and 3,045.9 frames), so they are countdown timers, most likely the banner cooldowns of the last three places shown (inferred, not proven); they are not the area rule. (3) No word in the manager's objects holds the area but its string: no value was a function of the area across the 8 changes. (4) Against the grid at the wrong size of then, the base was in the grid's area for 57% of the samples (76% on the first flight) and seemed to lag behind it; at the right size the first flight's changes agree with it, and this one's positions were not kept. Decision (the player, 2026-11-14): the Link card's region line uses the area grid, not the base location and not the nearest label. The scratch data of the two flights was kept until that was settled.

#### The camera's direction

(2026-11-14, `server.py` `Live.camera`, `CAMERA_FORWARD_BEFORE`, `spike/test_camera.py`). The app took the camera to look along the line from its position (12 bytes after Link's position in the object at the global 0x3A757F0, 1.4.3) to Link's, which is only right if the camera aims at him. The game's own camera forward vector is in the same object: a unit vector 0x60 before the camera's position (+0x274 against the position at +0x2D4), found by scanning the object and what it points to for unit vectors that line up with camera -> Link (29 in 0x1000 bytes; it matched to 0.0001 horizontally; the previous frame's, negated, is at +0x264, and the right and up vectors follow at +0x284 and +0x294). Over 1,384 readings in play (the camera turned all round, looking up and down, running, gliding, 75 s) it was exactly unit length every time and differed from the line by a median 0.8 degrees (90% under 2.1, 99% under 4.5, at most 7.9, when the camera was 0.8 m from Link looking straight down). The app now reads it, but trusts it only after it has agreed with the line (cosine 0.98 or more horizontally) in 30 readings (0.7 s in the test), so a build whose object differs keeps the line; a vector that is not of unit length, or looks straight up or down, is not used. On 1.2.1, 1.1.0 and 1.0.0 the same vector stands 0x5c before the camera's position (+0x22c against +0x288 in the object), measured on each on 2026-12-24, Link standing and the camera turning: of unit length in every one of 494, 454 and 731 readings, and horizontally in line with the camera and Link (the cosine 1.000000 in the median and 1.0000 at worst). The app does not read it there yet (PLANNED.md "Still open: the horse's own position") and keeps the line, which in play was the median 0.8 degrees off above and has no direction while the camera is within 0.3 m of Link: the cone is gone then. Not checked: aiming and lock-on cases (the player turned the camera and moved but the log cannot tell whether he aimed).

#### The on-foot route's numbers

(measured 2026-11-14, `web/route.js` `FOOT`, `spike/stamina_find.py`, `spike/onfoot_log.py`, `spike/onfoot_stats.py`). The route's constants were estimates ('the player's climb and stamina numbers are not in the game's data files'). Looked for in the files first: `Player.pack` holds only multipliers (`ConditionParam`: `ClimbSpeedUp`, `SwimSpeedUp`, `SwimAccelStaminaRate`, `WalkSpeedRate` ...), a few stamina amounts for drifting sand (`PlayerGameParam`: jump 310, move 400 a second), the player's actions as AI node files (`.ainb`: only which state follows which, no speeds), and no slope limit (the physics config names components, not numbers); the speeds come from the animations and the game's code. The one number the files do hold is the fall damage (`Life/DamageParameters/Player`, `FallDamageParameters`: `FallDamageStartHeight` 20 m, a minimum of 4 quarter hearts, 0.6 a metre, 2 a metre beyond 50 m): no damage up to 20 m (the route's old safe drop was 6 m). The rest was measured on the running 1.4.3 game. The game keeps stamina in units of 1,000 to a wheel (`PlayerStatus.MaxStamina` 3,000 for three wheels); `PlayerStatus.Stamina`, `ExtraStamina` and `IsTired` are in the game's data list, but the live tables hold no current stamina (they do: the game keeps a single copy of the fields it does not save, and the reader's check that two copies agree refused it; read by name since 2026-12-18, "Link's stamina" below), so it was found by narrowing (`stamina_find.py`: every float 3000.0 in the game's memory, 4,303 of them; keep those that fell when the player sprinted, rose when he rested, fell again, and were at 3000.0 once full: six words left, three copies of the stamina at 2243.7 after the second sprint, the others timers) and read with Link's position (`onfoot_log.py`, 54 readings a second, 0.7 s of Python a second). Two sessions (the player ran, dashed, rested, swam, glided, climbed a long wall, ran up slopes, dashed up slopes and fell; his F8 and F9 markers were only partly pressed, so every figure is taken from stretches picked by what Link did, not by the markers: `onfoot_stats.py`, medians of half-second windows). Results: run 5.54 m/s on the level (11 windows, 5.45 to 5.66); dash 8.12 m/s draining 302 a second (3,000 lasts 10 s); stamina comes back at 900 a second standing (median 899.7; a wheel in 1.1 s) and about 800 to 900 running, slower for the first second or two after it ran out (268 and 548 a second right after exhaustion); swimming in still water (the height does not change at all) goes 1.56 m/s and drains 30 a second (a third session with the helm off, 29 one-second windows: speed median 1.56, 1.53 to 1.59 for 80% of them, drain median -29.98; a wheel lasts 33 s and three wheels 156 m). The first two sessions had a Zora helm on (the player said so when asked, after the numbers were first put into the route), which speeds swimming: there the swim ramped from 2.9 to about 5 m/s over some 13 s, with the same drain of 30 a second, and dashing strokes cost 125 each. That first 4.75 m/s plateau went into the route and was taken out again the same day; the drain was not affected by the helm; gliding falls 3.30 m/s forward 10.7 m/s and drains 28 a second (22 windows); climbing straight up a wall goes 0.60 m/s and drains 24.6 a second, 39.6 a metre (49.8 m for 1,971 stamina over 161 windows, steady: so a wheel lasts 25.3 m of wall, not the 9 m of the old guess, and a metre takes 1.7 s, not 0.8); running up a slope slows the 3D speed to 5.47, 5.08, 4.69, 4.18, 3.94 m/s at rise over run 0.2, 0.4, 0.6, 0.8, 1.0 (52, 23, 13, 7, 2 windows: 1 + 0.32 x slope, a weighted least squares fit, in place of 1 + slope); free fall accelerates at 28.8 to 29.7 m/s squared (five falls) to about 62 m/s. In `route.js` the stamina is counted in eighths of a wheel (125 units): swimming and gliding now cost stamina (they were free, and a drop only needed one unit), a swimmer with none left cannot go on, resting is only allowed on land (a level lake bed had let the search rest in the water), a drop of 20 m or less is free fall, a taller one a glide opened at the top (3.3 m/s, 28 a second), and the walk regains stamina at 900 a second (it was 250). Checked in the page on the real search: 500 m of level ground takes 91 s (5.52 m/s average); on made-up grids a lake of 6 water cells (7 swim steps of 12.8 s, 3 units each) needs 21 units of stamina, takes 104.2 s and has no resting in the water, a drop of 40 m needs 3 units and takes 12.1 s over its cell, a wall of 25 m needs 8 units and takes 54.65 s (expected 54.7). A second look at the figures (2026-11-14, after the player asked whether the stamina test could be trusted): the stamina words are the real thing (a copy that also fell 28 a second while gliding and 30 while swimming, two copies equal in every one of some 48,000 readings, 3,000 when full, 302 a second when dashing, steps of 125 for swim strokes; they were still valid in a later session of the same run of the game while a second narrowing, later in the same run of the game, picked wrong words: a candidate counts only if its values are continuous); the gear was the open point (the Zora helm, above); a third session replicated the level figures within 1.5% (dash 8.04 m/s draining 299.6 a second, run 5.52 m/s, standing regeneration 895.9 a second). Climbing rests on one long wall (161 windows) and the steep end of the uphill fit on a few windows, and the logs of the first two sessions were deleted once the numbers were taken (the script `onfoot_stats.py` computes the same figures from new logs). Not measured: the steepest slope that is run (`walkSlope` 0.84 stays the route's own choice: the files hold no number, it depends on the ground's material, and slopes of 1.0 and 1.6 rise over run were run, one window each at 1.4 and 1.6), going down steep slopes, dash (not used by the route), the player's speed when the climb is sideways, and other gear (`ClimbSpeedUp` and the like are multipliers on these).

#### Link's stamina

(2026-12-18, the main recomp 0.5.2 with game 1.4.3: the Link card's wheel, `web/stamina.js`.) **By name.** The
GameDataList's `PlayerStatus` struct lists Link's status as members whose values are the fields' hashes: `Stamina`
(the Float `PlayerStatus.Stamina`), `MaxStamina`, `ExtraStamina`, `IsTired` (a Bool), `TemporaryExtraStamina`, with
`Energy` and its kin for the Zonai battery (`savefields.STAMINA` and the rest). `Stamina` and `IsTired` have
`SaveFileIndex` -1: not saved. The game keeps one copy of such a field; the word after its value, which holds the second
copy of a saved field, holds the default (`Stamina` read 3000.0 then 1000.0 with Link at rest, `Energy` 48000.0 then
3000.0), so `gamedata.GameData.get`, which takes a value only when its two copies agree (a saved field caught between
the game's two writes is refused), refused every stamina but 1,000: that is why the on-foot research above took the
live tables to hold none. `get_unsaved` reads the one value (`savefields.UNSAVED`). The word the narrowing had found in
"no known object" was this field's value. Link's own object holds the four hashes in the struct's order (+ 0xAAC from
the global of `livegame.Live.MATRIX`, 1.4.3) beside his own copy of the stamina (+ 0xAA4, and + 0xABC).

**Followed every frame.** `spike/dumpwatch.py stamina` recorded the named field, Link's own copy and the `IsTired`
entry's last four bytes at the live feed's pace (27,030 readings 4.5 ms apart over 122 s) while the player sprinted
until Link was out of breath, rested to full, and did it again. The named field changed once per frame the recomp
presented (1,377 of 1,644 changes one present apart): 5 a frame down while sprinting, 15 up refilling (60 frames a
second: 300 and 900 a second). It differed from Link's own copy in 644 readings, each by one frame's step and in the same
direction (the game writes his copy first), and for the 0.02 s while the save loaded (the field's default, 1,000).
`IsTired`'s value byte (+ 0x16 of its entry; the byte after it, the default, stayed 0) went to 1 the moment the stamina
reached 0 and back to 0 the moment it was full again, both times. `Live.stamina` reads all three at `MOMENT_PERIOD`.

**The HUD's wheel.** `PaStaminaGauge_00` (the layout archive): three rings, each a picture (`Stamina_00` to `02`, 82 x 82:
the thick first wheel, radius 10.1 to 25.9, then 28.8 to 34.0 and 36.7 to 40.0) drawn several times: a faint white
(`P_BaseGaugeWhite`, pane alpha 4) and a dark (`P_BaseGauge`, black at 200) base for the wheels Link has, the green
gauge (`P_GaugeMain`, (0, 227, 26)), the out-of-breath one (`P_GaugeRecover`, (80, 0, 0), its Loop pulsing to (150, 40,
0) once a second: 60 frames at 30 a second, brightest at 15 and 45), a red speed stretch (`P_GaugeSpeed`), a charge (`P_GaugeCharge`) and glows. Every one is drawn by the
game's own shader `CircleGaugeThreshold_00` (its source is in the archive, `bgsh/CircleGaugeThreshold_00.glsl`; layout.py
reads the material's name, flag bit 20, and the parameters, each picture's user data `__CUS_Vec2_0` to `_3` and
`__CUS_Float_0`, which the animations change through FLEU entries, layout target 2, the reader's new kind): with c1 =
clamp(Vec2_0.x - Vec2_0.y, Vec2_1), c2 = clamp(Vec2_2.x - Vec2_2.y, Vec2_3), the picture shows over the turns c2 to c1 +
step(1, Float_0) c2, counted from 12 o'clock counter-clockwise (atan(u, v) of the texture coordinates, v down the
picture), each edge softened over 0.008 of a turn; colour lerp(black, white, k), alpha min(k, the texel's) times the
pane's. The animations: `Gauge` sets each green ring's Vec2_0.x a hundredth a frame (ring n fills from frame 100 n),
`GaugeMax` the bases', `GaugeCharge` caps the green rings (Vec2_1.y: 1.01 at its last frame; the layout's own value caps
the first at 0.66) and shows the charge rings before its last frame, `GaugeSpeed` takes the red stretch off the end of
the green, `IsRecovering` (frame 1) shows the out-of-breath rings in the green's place, and `Gauge`'s colour keys turn
the green red below frame 11.

**What the game sets.** A frame of the game's own HUD (the recomp's frame dump, armed by `dumpwatch.py stamina` at the
first stamina between 1,200 and 1,800 on the way down: 1,800.0) showed the first wheel full, the second's arc from 12
o'clock counter-clockwise to 0.81 of a turn (0.80 and its soft edge), the third only dark, no charge rings and no cap:
`Gauge` at the stamina / 10, `GaugeMax` at the most / 10, `GaugeCharge` at its last frame. The sprint's red stretch ran
from 0.70 to 0.80: `GaugeSpeed` at frame 10, which the game's code sets (from the stamina's fall and the frame's
length: "The rest of the HUD's wheel" below, drawn since 1.4.0). The
dump's constant buffers hold only their first 16 values per draw group, so the shader's parameters themselves were not
in it. On the running game with Link at rest, the stamina set to 1,000 in his object (a data write, for the test) and
left to refill, the HUD's arcs, measured on screen captures of the wheel's region (`hud_track`, 343 in 2.4 s), matched
the named field from 1,000 to 3,000 within 5 to 20 (a frame of refill, and the capture's detector stopping short of
the soft edge); the HUD hides the wheel once full (the card keeps showing it, as it does the hearts). (A first
try held the stamina at 1,800 by writing it every few milliseconds while the game refilled it: the HUD showed 0.91 of
the second wheel against the field's 1,820 at the capture. Python's 2 ms sleep lasts about 15 ms on Windows, so the
value sawed between the write and the refill and the HUD's frame did not follow it down at once; the refill left alone
is the measurement above.) The card's wheel
is the shader's arithmetic per texel at the pictures' own 82 x 82, put together in linear light and shrunk to 20 pixels
(`spike/test_stamina.js` checks it against the dumped frame's arcs and the shader's rules).

**Cost.** Side by side over the same 30 s (`liveprof` with the reading switched off in one of two copies): Link at rest
6.56% of a core with it against 6.61% without (the sampler 6.31% and 6.28%); the stamina refilling (set to 300 every 4
s) 6.93% against 7.60%, the stream sending 20.8 readings a second against 1.2 (every frame while it moves; moving, it
sends every frame anyway). The page draws the wheel only when what it shows changes: 0.40 ms in the app's page (0.49
before keeping to the texels a ring covers), about 1% of a core while the stamina moves.

**Keys for Claude's own tests.** Keys sent to the game (SendInput, scan codes or virtual keys) move Link (W), open the
map (M) and the inventory (Tab), and act as B and X in the menus (Left Shift closed the map, Space toggled Hero's Path),
but in the field Link neither jumped (Space) nor sprinted (Left Shift held while W was) on 2026-12-18. The reason, seen
later the same day on the game's own controls screen (System, Basic Controls): this player's game has Jump on B (Left
Shift) and Put Away on X (Space), not the default X and B. Tried that way the same day: Left Shift jumped, and Space held
while W was held sprinted, 7.7 to 8.1 units a second, the stamina falling about 300 a second (as measured for the dash
above): Claude can drive a sprint, and so drain the stamina, without the player.

**The rest of the HUD's wheel** (2026-12-19, 1.4.0; `web/stamina.js`, `app/frametime.py`, `livegame.stamina_fall`).
Found in the game's code (1.4.3's main, `spike/xref.py` and a capstone disassembler) and the layout archive, and
checked on the running game the same day.
- *The extra stamina's wheels* (`PaExtraStaminaGauge_00`): yellow (240, 240, 12) rings of 38 layout pixels
  (`StaminaiEx_00`, 38 x 38), each drawn by the same shader over a dark ring that is a plain picture (no shader: shown
  whole, black at 200 over white at 4). The game's code (the extra gauge's update, 0x20eab54) sets their `Gauge` to
  min(ExtraStamina, 2,000) / 2,000 x 200 (0x44fa0000 = 2,000.0, 0x43480000 = 200.0): the extra / 10, two wheels of 1,000
  at most, the second shown from frame 100.01. `PlayerStatus.ExtraStamina` read 200.0 after an Enduring Elixir
  (`TemporaryExtraStamina` stayed 0 and the HUD's code does not read it). Where the HUD puts them: its layout
  `PlayerStatus3D_00` holds `Pa_StaminaGauge_00` and the pane `N_ExtraStaminaTarget_00` 60 to its left, under one
  parent (the code at 0xba781c keeps that target's place for the extra part, screen + 0x1d0); while the main wheel is
  hidden (full), at `N_ExtraStaminaTarget_01` near the screen's top left (seen on the game: the yellow wheel there
  after the elixir, at 0.2 of a turn; while Link sprinted it sat just left of the main wheel). The card's wheel always
  shows, so the card keeps them at the first place (the part's exported `at`, read from that layout). With two wheels
  the part's `Pattern` says which way they grow: in pattern 1 the first wheel's pictures move 38 to the left past `Gauge`
  frame 100 (FLPA keys, exported as `dx`) and the second takes the place; pattern 0 grows to the right. Seen on the game
  the same day (the extra stamina set to 1,500 in the game's memory, with the player's leave): beside the main wheel the
  game uses pattern 1 (the yellow measured from -117 to -60 layout units from the main wheel's centre in three captures
  while Link sprinted, the full first wheel at -98 and the half second at the place; one wheel at 500 gave -76 to -59;
  pattern 0 would have given -79 to -22, over the main wheel's rings), and at the top left pattern 0 (the first wheel
  stays, the second grows to its right). Which code sets the pattern was not found (the extra class never touches its
  +0x30); the placement decides it as far as seen. The extra update never plays its `GaugeFull`.
  *Setting the extra stamina for a test:* every GameData read goes first through the frame's pending writes (the Float
  table object at manager + 0x188, its getter 0x6e0860: entries (value, hash, mode) of 12 bytes at + 0x30, the count
  [+ 0x38] & 0xfffff, newest first; mode 0 sets, 1 adds) and only then through the table the app reads (entries at +
  0x10, 0x28 bytes, the value at + 0x1c; 0x6e06d8 inlines that step at 0x6e07d0). The player's stamina object adds
  "ExtraStamina = its own value" every frame, so a write into the app's table is undone within a frame (1.2 million
  writes over 30 s drew no yellow). Its own copy: that object holds the four flat hashes in a row (Stamina 0x6EECEA3A,
  MaxStamina 0xF9212C74, ExtraStamina 0x21044752, IsTired 0x19176D73, handed over by 0xd910d4), the float 3,000 at the
  ExtraStamina hash + 0x8 and the extra stamina at + 0xc: setting + 0xc is copied into GameData by the game and the HUD
  follows (found by scanning the game's writable memory for that run of hashes: one hit in 2.9 GiB). A write into the
  game's memory needs the player's leave each time.
- *The red stretch* (`GaugeSpeed`, the main wheel's per-frame update 0x2129604, its GaugeSpeed part 0x212994c): s =
  (the `Gauge` frame before this frame - the new one) x k, k = the frame-time object's +0x10 / its +0x0 (stored at the
  end of each update, +0xac, for the next). s at or below 0: frame 0 (hidden: `GaugeSpeed`'s FLVI shows the stretch from
  frame 1). Above it: 30 s kept between 1.4 (0x2d01ffc) and 10, except a fall of s >= 10 (100 stamina in one frame)
  while the update's flag (its second argument; one caller passes 1) is clear, or bit 22 of [[[main+0x395ea40]]+0x658]
  set: frame 0 (0x2129aa0). The frame-time object ([main+0x3ada848], loaded by 178 places in the code): floats +0x0 the
  frame's length in frames of a 30-a-second clock (0.208 at 144 frames a second), +0x4 its inverse, +0x8 the length in
  seconds, +0xC the frames a second, +0x10 to +0x18 the first three scaled by the game's speed (equal at the normal
  speed; read every 50 ms on the game: 0.236 to 0.342 within a second and a half of a sprint, the frame rate of this
  PC moving between 88 and 127). With the stamina's fall per second D, the frame lasting +0x0 / 30 s: the frame is D x [+0x10] / 10. A sprint
  falls 300 a second (measured again: 3,000 to 2,537 in 1.5 s), so 7.5 at 120 frames a second and the cap of 10 at 30
  or 60. Measured on the HUD (4K captures while Link sprinted, the arc's span read from the pixels): 0.0792 and 0.0736 of
  a turn, frames 7.5 and 7.0 (a span is g / 100 + 0.004) at 110 to 130 frames a second; the rule gives 7.5 and 6.9. Its
  colour pulses with the Loop: (255, 34, 9) at frame 0, (242, 73, 73) at 5, every 10 frames (the extra's (255, 34, 9)
  and (241, 120, 6)). The app reads the object's +0x10 with the stamina (`frametime.FrameTime`, found in any build by
  eight of those loads and checked by its own arithmetic at each reading) and the fall per second from its own readings
  (`stamina_fall`): the readings come at most 30 a second while the HUD takes each frame's fall, so the fall is the run
  of the last 0.2 s in which the stamina only fell (a pair of readings is off by up to a frame's length: the sprint's 300
  read as 195 to 376 two readings 50 ms apart, within 5% over the window); a drop of 100 or more between two readings is
  not a run (the code's own threshold), and a stamina unchanged for 50 ms has stopped. A value held for 50 ms or more
  is where a fall began, not part of it: the run starts at the next value's first reading (seen on the game, 2026-12-19:
  counted as falling time, the still readings before a sprint made the card's fall read 15, 78, 123, 185, 251 and 297 a
  second over the sprint's first 0.2 s, its stretch growing while the HUD's was whole; after, 153 at the first falling
  reading and 306 at the second, 34 ms in). At the end the card's stretch outlasts the HUD's by one or two readings (40
  to 75 ms: the 50 ms a value must hold, at the readings' pace). Not modelled: the caller's flag
  and bit 22 (a stretch the HUD shows for one frame or hides): a single smaller drop (60 at once) shows the longest
  stretch on the HUD for its one frame and on the card for 50 ms.
- *The flash when full* (`GaugeFull`, 0x2129bc0): when the stamina is at the most and the `Gauge` frame rose this frame,
  and `Born` (70 frames, the most growing) does not play, the update plays it from its start: `N_Glow_00`'s alpha from
  255 to 0 over 10 frames (a third of a second), its pictures `P_GaugeGlow_00` to `02` (`StaminaGlow_00` to `02`, 120 x
  120 against the rings' 82, white, normal blend) showing the rings' arcs. Seen on the game: a burst of captures after a
  sprint caught two frames where the wheel's box turned white (18,795 then 10,081 near-white pixels, no green), then
  green again; the HUD hides the wheel a little later. The card plays it from the reading where the stamina reached the
  most (within a reading, 33 ms, of the game's frame) and draws it at the UI's pace until it ends, as no reading comes
  while the stamina stays full.
- The objects (for another build): the main gauge object 0xb8 bytes (constructor 0xba7e44, vtable 0x37217b0) at screen +
  0x1b0, its animations (0xba7f2c) Gauge +0x30, GaugeMax +0x38, GaugeFull +0x40, GaugeCharge +0x48, GaugeSpeed +0x50,
  IsRecovering +0x58, ChargeColor +0x60, LoopCharge +0x68, DecideCharge +0x70, Born +0x78, Dead +0x80; the extra's 0x90
  bytes (0xba7d60, vtable 0x371cc90) at screen + 0x1c0, its (0xba7bd4) Pattern +0x30, Gauge +0x38, GaugeFull +0x40,
  GaugeCharge +0x48, GaugeSpeed +0x50, ChargeColor +0x58, LoopCharge +0x60, DecideCharge +0x68. A controller's vtable
  +0xd0 sets its frame, +0xc0 plays it; its frame is the float at +0x20.
- The card: the extra wheels and the main one are put together on one grid of texels in linear light (the extra drawn
  after the main, as the HUD's layout orders them), at the main rings' 20 pixels for 82; the line makes room for the
  extra wheels, and the flash's glow reaches 19 layout pixels past the rings on each side for its third of a second
  without moving the line (negative margins). Not drawn: the charge look (a jump's cost on the wheel while the stamina
  cannot pay it), `Born` and `Dead`.
- Checked on the running game (2026-12-19, later; the save's Enduring Elixir drunk, the game left without saving): a
  sprint captured whole every 0.3 s beside the page's readings. The HUD's stretch measured (outer ring, red against
  green by angle) 0.0806 and 0.0778 of a turn, g 7.7 and 7.4; that measure loses the arc's soft edges, and on the
  card's own drawing it reads g 8.0 as 7.4 and 8.5 as 7.7, while the card's readings at those moments gave 8.1 and 8.6:
  alike within a frame's jitter (the game's frame length read 0.27 to 0.36 frames of 30 within the sprint). The flash:
  the HUD's wheel white in the capture taken 1.0 to 1.04 s after the sprint ended, light green 0.14 s later, green
  again by 1.35 s; the card's from 0.97 to 1.27 s, its glow and fade alike. The elixir: `extra` 200, the HUD's yellow
  wheel at the top left from 12 o'clock to 0.2 of a turn over its dark ring, the card's the same left of its wheel;
  sprinting in a circle, the green reached 0 and the yellow fell from 200 to 0 in 0.65 s, `extraFall` up to 316 a
  second and its stretch up to 10, then Link out of breath.

#### The map's view cone, settled from the game's own frame

(2026-11-16, `web/gl.js` blend 'light', `web/images.js` `coneLight`, `web/mapgl.js` `coneTexture`). The cone is exactly its layout material: the texture `Nt_MapFovy_00` reads as white with its value as alpha (the game's texture view swizzle 1, 1, 1, R in the frame dump), the blend Add / DestColor / SrcAlpha gives dest x (1 + alpha) with alpha = the texture's x the pane's 200/255, and the map is drawn into a floating-point linear target (r11g11b10f, 2560 x 1440) that the frame's last pass encodes to sRGB and nothing else (the dumped linear target encoded as sRGB matches the screen within 1 level for 93 % of pixels, mean difference 0.39). Found with the recomp's frame dump (`TOTK_DUMP=14400 TOTK_DUMP_UBO=1 TOTK_DUMP_DIR=... TOTK_FPS_LIMIT=60 totk.exe`: the frame 4 minutes after start, the map open in the Depths, zoomed in, the cursor off Link): the map and its icons are one render pass (pass 2, 85 draws); the cone is the draw whose vertex buffer carries the colour scale 1/255 and the pane alpha 200/65,025 with the 192 x 192 texture, its model matrix a turn of 70.4 degrees about Link's arrow (screen 1138, 554). Each pixel's texture alpha computed from that matrix against the game's picture: over 39,824 fan pixels more than 70 px from Link (nearer, his icon's own glow is added) the layout's formula is within rms 1.08 levels on the grey Depths ground (sRGB 145, 145, 166), a free factor fits 0.794 against the layout's 0.7843, pixels inside the quad but outside the fan are unchanged (no x 1.25), and the screenshot model below (white over in sRGB at 0.18) is 4.5 levels off and a third of the light. So the measurement of 2026-11-15 below was wrong, not the file: its ground (the median of four shifted screenshots, taken after the recomp's FSR scaler) is the likeliest error; not re-checked on the surface. Both renderers now draw the formula: WebGL with the blend itself on its linear target, the 2D canvas (which draws on the map's own canvas) per pixel under the cone; checked in the page against the formula over six grounds and two turns (2D exact, WebGL within rms 0.3 levels, up to 9 on the fan's hard edge from texture filtering) and on the real player-icon path (a grey ground lifted by at most (27, 27, 31) against the formula's (30, 30, 34), Link's arrow covering the strongest texels; no GL error). `P_Light_01`, the faint second fan, now takes its own 8/255 (`iconparts.py` follows the layout's InfluencedAlpha flag, `layout.py` 'influenced'; it was 0.0246, x 0.7843 from its parent; no other layer of the 29 parts changed). The paragraphs that follow are the history of the search. The app's own map target (2026-11-16, `gl.js` resize): the user saw the app's cone in steps where the game's is smooth. Over the Depths' black the game's cone is the second fan alone (white over black at 8/255 of the texture's alpha: the first fan multiplies, and black times anything is black), rising 1, 2, 3 ... 39 levels in a frame grabbed from the game; the app's went 0, 13, 22, 28, 34: its target, though asked for as SRGB8_ALPHA8, kept 8 bits of linear light on this PC's browser (ANGLE on Direct3D 11; white at 0.005 over black gave 13, sRGB is 16). The map is now drawn into R11F_G11F_B10F, the game's own format, where the browser can draw into it (else half floats, else the sRGB target): the same fan rises one level at a time to 39, and faint whites over black land within a level of exact sRGB (the format's own rounding, which the game shares). Glows added past white are no longer clipped on the way, as in the game's float target.

#### The map's view cone

(measured 2026-11-15, `web/images.js` `CONE_ALPHA`, `coneCanvas`, `web/mapgl.js` `coneTexture`, `spike/map_burst.py`, `spike/cone_fit.py`). The cone (layer `P_Light_00` of `PaMapIconPlayer_00`: texture `Nt_MapFovy_00`, white, alpha 0 to 167 of 255, a fan pointing up with its pivot at the bottom centre, 192 x 192 layout px, pane alpha 0.7843, material blend Add / DestColor / SrcAlpha) was drawn as white light of 0.54 x alpha^2.5, a calibration from one screenshot over one ground colour. Measured again on the game's own map. The first attempt (four single screenshots at four headings) failed: the map has an idle animation (a large glow ring that pulses round the screen's centre, the icons' pulses) that changes each shot by far more than the cone; and with the map's cursor on Link the game draws only its reticle `[ . ]` over his icon, so there is no cone at all. What worked (`map_burst.py`, `cone_fit.py`): the cursor moved away from Link so his arrow and its cone show; at each of four camera headings (north, east, south, west, read from the game) the game window grabbed in full size for 8 s (70 to 130 frames) and averaged (which removes the animation); Link standing still, so his arrow marks the same point of the world in every shot and gives the exact shift between the shots (the map pans as the cursor moves; the shifts were 231 to 462 px); the ground is the per-pixel median of the shifted shots (the cone covers a different sector in each); the fan is fitted by least squares to the cone's own texture turned to each heading: 2.0 screen px per texture px at that zoom, pivot within 2 px of the arrow's centre, 36.4 grey levels per unit of texture alpha. Then 91,727 fan pixels (three shots; the fourth had the header bar rolled in) over a ground of (75, 61, 20): the brightness added is the same in red and in blue (R 19, G 19, B 25 at the strong end; white painted over predicts 1 : 1.08 : 1.32, a multiplicative lift 1.6 : 1.8 : 6.8, linear-light addition 1 : 0.8 : 0.4) and linear in the texture's alpha. Models by rms of the predicted colour (levels): no cone 10.4; the old 0.54 x alpha^2.5 5.86; the layout's material, dest x (1 + k a) in linear light, 7.04; white added in linear light 5.50; white added in sRGB 4.83; **white over the ground in sRGB with opacity 0.18 x the texture's alpha 4.60** (a free exponent gave 1.2 and 4.59, no better). The old formula gave a third of the light at a texture alpha of 0.25. The per-channel slopes are 0.192, 0.163 and 0.186. The layout's pane alpha (0.7843) times the texture's alpha would be four times as strong: the measured opacity is a quarter of it, which is not explained (the map layer may be composited at a fraction, but that would show in the ratio between channels, which it does not). (Superseded 2026-11-16: see the paragraph above.) The measurement above was made at the map's closest zoom. A second set at the map's farthest zoom (2026-11-15, two attempts with the tools above) gave nothing usable: with the cursor far from Link the map scrolled him off the screen, and with the cursor near him the arrow was not found in the pictures (the arrow's dark yellow, blue under 45, gave only about 200 pixels per shot spread over small icons, against about 1,500 for the arrow at the closest zoom; the detector at first took the camp skulls' pale yellow for it), and the four shots could not be shifted onto each other (the best correlation peaks were 0.37 to 0.40, and the first shot showed another screen state), so no cone was seen and no fit made. Whether the game draws the cone at the farthest zoom, and with which opacity, is not known; the app draws it at every zoom with the same opacity and the icon's own scale, as the layout's single part. Not checked: other zoom levels (and why that zoom failed: above), the Depths and sky layers' grounds, the cone drawn by the app against the game's picture side by side. with the player; `index.html` `#panel`, `style.css` from '---- the side panel, tabbed', `images.js` setPane / renderGame / renderFilters, `images.js` renderChips / placeLine). The panel is a header (title, the save, the gear), the Link card (`#live`: the state dot and `#livetext`, the compact window's icon, the place `#place`, the coordinates `#livecoord`, the vitals `#livevals`, the line `#healthline`), four tabs (`#ptabs`: Find, Notes, Legend, Status, the open one kept in localStorage `totknotes.ptab`) and panes (`.pane`, the only part that scrolls). Every id the code used before is still there. The game's own pieces are behind it: the Sheikah swirl strip `AppLine_00` and the ripple pattern `DecoPatternRipplesL800` as faint gold masks (`#panel > .t`), the vitals' `Nt_HeartNew_00`, `Nt_RupeeIconNew_00` and `Nt_ClockIcon_00` tinted, the place names' underline `LocationDeco_01` in the legend, and `IconShield_72x72` for the shield-surfing goal; the importer's `UI_ICONS` exports them and `firstrun.VERSION` 26 makes an install build them at its next start.

What the game's own code and files say about the cone (2026-11-15). The code does almost nothing to it: the player icon's controller (`0x20e1f1c`, found by the string 'PlayerRotate') only looks up the layout's animations PlayerRotate, LightRotate, AlphaOut, Type and IsCurrentLayer, and no code names the cone's panes (`P_Light_00`, `P_Light_01` are in no string of the game's code). LightRotate (`PaMapIconPlayer_00_LightRotate`) turns `P_Light_00` once round in 100 frames (the game sets its frame from the camera's heading), and no animation touches the cone's alpha or size, so the pixels come from the generic layout renderer and the layout file. The file holds nothing that explains the measured opacity (0.18, a quarter of the pane's alpha 0.7843): the four corner colours of both panes are white 255, the pane alpha is 200 of 255, the material has no combiner stages, and the blend numbers read in the layout format's order (Add, DestColor, SrcAlpha), which is the order the 433 plain alpha-over and 1,379 additive materials of the whole archive also decode in. One small correction to `iconparts.py`: the layout's flag byte 0 bit 1 of a parent says whether its alpha reaches its children, and `P_Light_00` has it clear, so `P_Light_01` is 8 of 255 = 0.0314, not the 0.0246 the export holds (0.7843 x 0.0314); it is a plain alpha-over of white at 3 % of the texture (changed in the export 2026-11-16). What turns these numbers into pixels is the UI's compiled shader (`bgsh/__ArchiveShader.bnsh` of the layout archive: binary, no source; the 21 user shaders beside it, such as `HDRCompose.glsl`, are readable and show the generic stage: the texture mixed between the material's black and white colours, times the pane's vertex colour, then `CalcAlphaProcess` on the alpha and `FinalAdjustmentFragmentColor`), and the render state the game sets for the blend; the recomp keeps translated copies of the shaders in `shader-cache` (SPIR-V) with a list in `data/shader_list.tsv`. The translated shaders were read on 2026-11-15 (the recomp's own `totk_xlate.exe --serve` run on the 143 distinct programs of `__ArchiveShader.bnsh`, keys as `tools/shader_census.py` makes them; the cache's file names are input ids, not those keys, so the cache could not be searched by key). The plain one-texture picture shader (variations 153 to 155, 512 bytes of code) outputs, per colour channel, mix(black, white, texture) x the pane's vertex colour, and for the alpha the same product raised to a power: (alpha x k) ^ p with k and p read from the fourth vec4 of the material's constant buffer (`FAbs`, `Log2`, a multiply, `Exp2`); the black and white colours are the buffer's second and third vec4. A variant with one texture and no such alpha step (variations 213 to 215) multiplies the three colour channels, not the alpha, by 1.25. Which variation the cone's material uses, and the values k and p (and the render target the blend works in) are set by the game's UI code when it fills the buffer and the render state, and were not read: the shader alone does not give the measured opacity, so `CONE_ALPHA` stays the measurement. The game's own UI code was then read (the library is the Switch's `nn::ui2d`: its typeinfo names are in the game; vtables found through them, `Material` at 0x357f218, `Picture` at 0x357fb08; the code was found by the immediate that builds `1/255`, 0x3b808081). `Material::SetupGraphics` (0x10d29f0, vtable slot 4) fills the material's two constant buffers in a mapped pool at [draw info + 0xc8][+0x38]: the vertex-side block at the material's +0x30 (the matrix copied from the draw info at +0x00, the texture transforms from +0x70, the colour scale at +0xd0: 1/255 three times and the pane's alpha byte / 65,025 at +0xdc, the vertex colours as 255.0 at +0x1d0) and the pixel-side block at the material's +0x34, written by 0x10d47d4: the combiner stage count at +0x00, the black colour at +0x10, the white colour at +0x20 (the layout's bytes over 255), the combiner's constant colours from +0x30, and at +0x120 onward the floats of a user shader (`__CUS_Float_0` to `_3`, written by 0x10d528c from the material's user data), which is where the alpha power (k, p) of shaders such as the one for variations 153 to 155 comes from: those are the layout's AlphaBoost user shader, not the plain picture. The plain picture is the shader of variations 213 to 215 (colour = mix(black, white, texture) x vertex colour x 1.25, alpha = texture x vertex colour; no alpha power). The cone's live `Material` object has the same flags as the plain pictures (0x415: one texture, no combiner stage, a blend) and the same variation field, so only its blend differs. Not settled: whether the cone's opacity comes from the 1.25, from the blend's colour term, or from the render target's colour handling. A frame of the game's own map (2026-11-15, 24 averaged frames, Link's arrow) shows its inner part at (254, 254, 177): red and green 254, not clamped to 255, so the x 1.25 is not simply applied to what the screen shows; this was not followed further. `CONE_ALPHA` stays the measurement.

A second look (2026-11-15, not settled). The blend: the recomp keeps each `NVNblendState` in the game's memory as one packed word (`runtime/nvn_obj.h` `blend_st`: target 3 bits, then the four factors 7 bits each and the two equations 3 bits each, NVN's own enum numbers). A scan of the running 1.4.3 game's memory for such words (318 million words read) found 1,002 alpha-over states (SrcAlpha, 1 - SrcAlpha), 338 additive ones (SrcAlpha, One), 79 that are exactly the cone's layout blend (DstColor x src + SrcAlpha x dst, the same for the alpha), 19 screens and 9 multiplies, beside a short preset list at 0x1846242e0 (alpha-over, replace, add, reverse subtract, multiply: the UI library's own presets, 0x28 apart). So the layout's (Add, DestColor, SrcAlpha) is kept as written, not swapped for a preset; this is consistent with the layout but does not prove that the cone's draw binds one of the 79, or into which target. On the map's ground that blend is a multiplicative lift (at most 1 + 0.7843 x 0.655 = 1.51), which cannot add more to blue than to red over a ground of (75, 61, 20) in any colour space, as the measurement shows; so either the picture under the cone when it is drawn is not the ground the screen shows (a later pass changes it, or the icons are drawn into a layer of their own), or the cone's colour is not the white the material says. The static route to the per-draw blend binding did not lead anywhere: the NVN proc `nvnCommandBufferBindBlendState` is stored through the GOT slot 0x396e308 (the loader at 0xbe1ce0) and only three functions load it, none of them the UI library's; the per-draw binding goes another way that was not found. `HDRCompose.glsl` is used by `PauseMenuBG_00` alone, so it is not the cone's. The burst screenshots were probably taken of the 3840 x 2160 fullscreen window (2.0 screen px per texture px is 3840 / 1920 for the 192 px texture at 192 layout px), which the recomp scales from its 2560 x 1440 game picture with FSR and sharpening 80 (`totk.ini`); that hardly changes a smooth fan's mean colour, but a single pixel such as the arrow's (254, 254, 177) may be the scaler's. What would settle it: the recomp's own frame dump (`runtime/vk_exec.h`: `TOTK_DUMP=<frame>` writes every render pass's targets as PNGs with `passes.txt` naming the pipelines and textures, `TOTK_DUMP_UBO` the constant buffers), taken with the map open, shows the passes the map is drawn in, the targets' formats and contents and the cone material's buffer, without the scaler; RenderDoc cannot run the recomp (PLANNED.md). Done 2026-11-16 (the paragraph that opens this record).

The app's own drawing (2026-11-15). The 2D canvas draws the measured model exactly (`coneCanvas`: white over in sRGB). The WebGL renderer, the one in use, blends in linear light, and `coneTexture` converts the opacity for a ground of sRGB 68 only, per channel: at the fan's strong end (texture alpha 167 of 255) it adds 22 levels over 68, like the model, but 46 over 20 (the model 28) and 57 over 5 (the model 29), and 14 over 100 (the model 18). Over the measured ground (75, 61, 20) it added (20, 24, 46) where the game adds (19, 19, 25): the blue about twice the game's, and darker grounds (the Depths) worse. Fixed the same day: a linear-light target cannot blend in sRGB, so `gl.js` `flushOver` (the 'over' blend, used by the cone alone) copies the box under each cone quad out of the target (`copyTexSubImage2D` into a texture of the target's size) and draws the quad with a shader that reads that copy at its own pixel, lays the picture over it in sRGB and writes the result back, blending off; it draws `coneCanvas`'s own picture, so both renderers draw the same thing. Checked in the page: a second instance of `gl.js` against the 2D canvas, the cone at full strength and turned at 0.6 fade over nine grounds (greys 5 to 240 and (75, 61, 20)): the same strongest lift on every ground ((21, 23, 28) over (75, 61, 20), 29 over 5, 2 over 240), the pictures within 3 levels per pixel (rms 0.14 to 0.64, the edges' filtering); on the running map no GL error, and a frame with the cone against one without lifts 64,663 pixels by at most 19 to 20 levels. Replaced the next day by the layout's own blend (the paragraph that opens this record); `flushOver` was removed.

The Find tab keeps the search box and Nearest to find, with chips under the list (`NEAR_CHIPS`: All, Shrines = shrine, lightroot, tower; Koroks = korok, korok_carry; Chests; Caves = cave, well; Gems = bubbul; Quests = quest, questall), kept in `totknotes.nearchip`; a pinned icon is listed whatever the chip, the compact window ignores them. Place names are not in the list (they are the map's text kind). Notes holds the book buttons, the progress list (five rows, `#statsmore` shows the rest, the live card has the numbers) and the session card. The Legend tab is a grid of the icons with the count under each, with presets (`presetOf`: Everything, Places = shrines, lightroots, towers, caves, wells, dispensers, place names and every kind with `place`, Collectibles = Koroks, Korok friends, Bubbul gems, chests, Addison signs, old map spots; the player's own marks are left as they are except under Everything) and Hide completed, which now hides only the collectibles (`HIDE_DONE_KINDS`: Koroks, Korok friends, chests, caves, wells, Bubbul gems, signs, old map spots) on the map and in the list. Status shows the health list (asked every two seconds only while its tab is open) with Copy report above it, the one place for the report (`reportbtn`, falling back to a text box when the clipboard is refused).

The gear shows the game setup in the panel's place (`#panel.setup`; the header's title and line stay, the gear becomes an X): cards for the Game (`/api/game`: name, folder, Choose game folder, Forget this setup for a game pointed to by hand), the Saves (the count found, where, automatic or set by the player, Change... = `POST /api/game/saves`, `gamereport.game_saves`: a folder dialog, `find_saves`, kept in config.json `saves` by game folder, the folder itself when its slots are directly in it (`totkfmt.chosen_saves`); `Use the automatic place` = `/api/game/saves/reset`; `totkfmt.save_root` and `save_files` follow it, read at each poll so at once; `spike/test_saves.py`) and the Program (running or not, the names the player added). The Link card's place is the region Link stands in (`nearby.js placeLine`: a shrine's name while inside one, else `regionOf`, the nearest region label on his layer, kept for 25 m of walking): an estimate near borders, flagged so in the card's tooltip and the checklist; the game's own region value was not found (see above). The icons chosen from the options: the Bubbul gem 30 pixels with a light halo (`TYPES.bubbul.halo`), the shield-surfing goal the shield in gold with a black outline and a glow (`shieldSprite`, drawn at full strength on the map as in the legend: at the 0.42 of a place not visited yet its gold looked washed out against the khaki map, which the player took for a different colour), the dragons' pictures round with a soft glow in the dragon's colour (`DRAGONS.glow`, `dragonSprite`), the Korok friend in the legend the plain Korok with an x2 badge (`legendAs`). Done collectibles carry the game's own check mark instead of fading (2026-11-14, `TYPES[..].checkDone`, `checkSpec`, `mapgl.js drawMarkersGL`'s `checks`): the Cave part (the one the cave stamps are) drawn without its `P_Stamp_00`, so the `P_KillSh_00` shadow and `P_Kill_00` mark come at the game's proportions (27 of 38 layout units, at the lower right), scaled to the icon's size over 38; the icons keep their full look until done (Koroks, Korok friends, Bubbul gems, old map spots, Misko's Treasure and the shield-surfing goals used to be faint). Device Dispensers have no done state (`done: {never: true}` in the markers), so none. The legend draws the base icon (done false). The Koroks' outline on the WebGL map (2026-11-14, `TYPES.korok.crisp`, `TYPES.korok_carry.crisp`): drawn from their texture the Korok's thin dark outline came out pale and washed out, with a light ring outside it, while the canvas drawing of the same part (`drawPartCached`) is crisp. Measured on the same icon over the same colour: the outer edge pixels were 142,135,105 and 157,144,100 in WebGL against 110,100,58 and 131,116,62 on the canvas; the picture itself has a nearly opaque 1 pixel black edge, so the GPU's filtering (mip levels, and the map's blending in linear light, which lightens a half-covered dark pixel) is what softened it. Making the transparent texels black (their colour is white in the file) changed one pixel only and was taken back. From then to 2026-12-22 `markerSpec` handed the WebGL map the canvas picture of the part (its normal run) as a sprite with `snap`, which `drawMarkersGL` copied to whole device pixels: the edge pixels equalled the canvas drawing's. Only while the view was still
(2026-11-17, `mapgl.js viewStill`: unchanged for 0.15 s, then one more frame was drawn): copied to whole pixels while the
map moved, the Koroks stepped a pixel at a time under Follow Link while the other icons glided. Measured in the page by
moving the view a third of a pixel a frame: every icon picture and part moved by exactly that at three zoom levels (329,
97 and 35 draws, none off), and the Koroks landed on whole device pixels once the view rested. (Since 2026-12-22 their picture
is finer than the screen and drawn where its place comes, moving or still: "The icons kept as pictures, alike at every fraction
of a pixel".) Any new kind of icon drawn at rounded places must go through the same test. Other icons are drawn as before; the same softness may show on other thin dark outlines. The part canvases `drawPartCached` makes now draw with `imageSmoothingQuality = 'high'`: the default (low, plain bilinear) skips texels when the 54 pixel picture is shrunk to about 23, which gave the Korok at rest stair-stepped edges where the hovered one (larger) was smooth. (A temporary switch, Old Korok look, let the player compare this with the earlier look, faint until found with no check mark and the texture drawing; the player kept this one and the switch was removed, 2026-11-14.) The compact window's Nearest to find bar carries the panel's ripple pattern in its bottom right corner (`#compactbar > .tex`, clipped to the bar's corners by its wrapper).

#### A game folder that cannot be built

(2026-11-14). `firstrun.run` replaces the earlier game's files step by step (the game data list, then the actors ...), so a build that stops halfway leaves data that is neither game's: the player chose a folder (Choose game folder, then pointed the app to another game's files by hand), the build stopped in its second step, and every start tried the same folder again with the working data already overwritten. `firstrun.fall_back` now runs after a failed build: the folder the app remembers goes back to the game the stamp (`built.json`) names, the stamp is rewritten with version 0 so that data is built again at the next start, a game pointed to by hand that failed is forgotten, and the setup page says so (`back` in `/api/setup`). A first run has nothing to go back to; the setup page then offers Choose another game folder (`POST /api/game/choose`, as the panel's Game setup does; used at the next start). A launch where the player gives up at the folder dialog ends with a message saying what the app needs (`totknotes.main`) instead of closing silently. `spike/test_fallback.py` checks it.

#### Nothing corrupts the player's data or setup

(2026-11-17, audit step 3). `config.json` (the game folder, the saves folders, the programs and the games pointed to by hand) is written whole or not at all (`totkfmt.write_json`: a file of its own, then put in its place) and changed one edit at a time (`totkfmt.editing_config`, under `CONFIG_LOCK`): written in place by several threads, a torn file lost the chosen game folder. A build marks the data as not built (`firstrun.invalidate`) and clears the decoded tiles (`cache/vtiles`, named by the game's file names only, so a build for another game or a new tile decoder must not keep them: a change to `tiles.py`'s decoder bumps `firstrun.TILES_VERSION`; since 2026-11-30 a build for the same game and decoder keeps them) before its first step, so closing the app mid-build leads to a new build, not to half-built data that passes `ready()`. A finished build removes what nothing reads again (`firstrun.LEFTOVERS`: `work/actors.pkl`, 58 MB, and the old `tile_regions.json`). The dragons are the one optional step: mc_decode stops after `dragonmodel.DECODE_TIMEOUT` (60 s; it takes 0.10 s per dragon model and 0.49 s for the game's largest model file), its own message is kept in the error, and a failed export keeps the build going with the dragons as pictures (the old `dragons.json` is removed first; the reason is in the stamp's `notes`). Data that was built but cannot be loaded (`server.load_data`) is shown on the setup page, with the data marked to be built again at the next start (`again` in `/api/setup`; the page's step names come from `firstrun.STEPS`). An Autobuild put-in whose write fails part way puts back what it had already written (`autobuild.Live.put`, keeping each place's old bytes before writing it). `spike/test_datasafety.py` checks all of it, and `test_writes.py` the put-in failing at each of its writes.
Since 2026-11-30 an update builds only what changed (`firstrun.plan`): each step has its own version (`STEP_VERSIONS`) and
the steps it reads from (`STEP_NEEDS`), and a step runs when its version changed or one it reads from runs; the actors
(removed after a build) are collected again for a step that reads them, without that counting as a change. A whole
build on 1.4.3 took 64 s (gdl 1, actors 11, markers 12, temple maps 10, icons and fonts 19, Compendium 5, Adventure Log 1,
dragons 5, tile rules 0); a change to the markers alone now takes the actors, markers, temple maps and icons (the
icons read the markers' chest items and Korok effects), 52 s by those times, one to the icons or the dragons alone 19
or 5 s, and every one keeps the decoded tiles, which the whole build cleared (the map decoded them again as it was
looked at). The temple maps never run without the markers (`STEP_REDOES`: a failed run empties markers.json's list).
Another game folder, another `VERSION` or a build that stopped still builds everything (`spike/test_rebuildplan.py`).

#### What a player sees, and the map's weight

(2026-11-17, audit step 4). A fast travel that followed the loading screen's frames ends when a reading loses them (`noteLoad`: the screen counts as closed) and in any case after `TRAVEL_MAX`; before, it could keep Link's arrow hidden and the map redrawing at full speed until a reload. The on-foot route's searches keep the times of the stops they reached when one cannot be reached, and stops that share a 20-unit cell are all goals (`route.js footSearch`, goals: cell -> [stops]). The map has one renderer, WebGL2 (above); a failed start of the page or a save that cannot be shown says what happened instead of a frozen page or "Server not reachable" (`showStop`, `pollProgress`). An Autobuild part that could not be fetched is asked for again, and a picture drawn without it is drawn again (`build3d.js`). Memory reads with a size read from the game are bounded (`loadingfade._crawl`; `gamedata.object_flags` searches again after a doubling wait). Lighter: tiles are let go by bytes for every level and variant (`evictTiles`, `TILE_MIN_BYTES`), cleared picture caches free their textures (`dropSprites`), the 3D dragons draw at 30 frames a second or when the view moves (`dragonFrame`), the dragons' poll no longer redraws the map twice a second with 3D dragons, and the route's hold-off sets one timer, not one per frame. Each frame's reason is counted (`noteFrame`: asked, view, link, smooth, animated) and the Copy report carries the window's frames a second by reason, so a window that redraws too often says why. Measured in play beside the game the same day: standing still 29-30 frames a second (the icons) at 21-27% of a core; following a moving Link up to 123 a second (the screen's rate: the view changes every refresh) at up to 74%, the 118-131 case of the audit. The Legend tab's Frame rate (`fpsPref`, kept as `totknotes.fps`) is now 30 fps by default, drawing at most UI_FPS frames a second, or Unlocked; dragging and the wheel are drawn at full rate either way for `INPUT_SMOOTH` seconds (checked in the page: 29 frames a second capped, 104 unlocked, 112 while dragging under the cap).

#### The map waits for the graphics card when the game fills it

(2026-12-24, after the player saw the map lag while turning the game's camera, just after the sensor's green ring came in; the
main recomp 0.5.4 full screen at 4K, a field of view of 140 and a limit of 144 frames a second, on an RTX 3090; the map in the
app's own window on another screen, Unlocked, its page timed through WebView2's debugging port.)

**Not the ring.** On one heavy view, the camera still and the map drawn at every step of the screen: with the ring 21 to 26
frames a second, without it 22. The page as it was before the ring, in turns with the new one in the same window: 73, 55 and
58 against 55, 58 and 59.

**What it is.** A game that does not reach its frame limit uses all of the graphics card, and Windows then gives the card to
the program in front first. Whatever is behind gets a turn about every 53 ms, however little it asks for: on that view the map
came out 19 to 29 times a second, a page that only clears its canvas 28 times, and a small box moved by the browser itself
stepped every 49 ms; with nothing new to show, the page's steps stayed at 7 ms. With the app's window in front instead, the
same view gave an even 144, and the game 107 to 110 instead of 130. The readings of the game were never the cause (as many a
second as the game drew frames, 95 in 100 within 20 ms of the last), nor was Windows' own compositor, which kept its 144. Why
it had not shown before: the game's log has the limit raised from 60 to 144 the evening before.

**Nothing in the app gets round it.** Tried on the same view, none better than without beyond the scatter of the runs: a
higher graphics priority for the browser's processes (`D3DKMTSetProcessSchedulingPriorityClass`, above normal and high, while
they run and from each one's first moments), a longer queue of pictures (`DXGIWaitableSwapChain`), no wait for the screen
(`DXGISwapChainPresentInterval0`, `--disable-gpu-vsync`), Windows putting the page's pieces together (`DelegatedCompositing`)
or not at all (`--disable-direct-composition`), a desynchronized canvas, and 30 frames a second instead of Unlocked. Drawing
without the card (SwiftShader) gives 9 a second and takes the game down to 96.

**Room on the card does,** which the game's own settings (F1) give. The camera turning all the time in Hyrule Field, 14 s each:

| The game's limit | Low Latency (Reflex) | The game | The map | Of its time in waits over 25 ms | The longest |
|---|---|---|---|---|---|
| 144 | off | 116 | 96 | 36% | 99 ms |
| 144 | on | 116 | 110 | 24% | 80 ms |
| 120 | off | 103 | 119 | 17% | 54 ms |
| 120 | on | 109 | 133 | 7% | 51 ms |
| 90 | off | 90 | 143 | 0 (one wait) | 28 ms |
| 72 | off | 72 | 142 | 0 | 16 ms |
| 60 | off | 60 | 127 | 0 | 22 ms |

So the map is even wherever the game holds its limit, and Reflex, which keeps the game's queue on the card short, helps where
it does not, at no cost to the game (on the heavy view, the camera still: 76 and 79 a second instead of 19 to 29, the game at
130 as before). (At 60 the map has nothing new to draw at some of the screen's steps.) The map itself takes 4 to 5% of the
card at 143 frames a second: the game ran at 124 on that view with it and 129 without.

**In the app:** the Legend tab's Frame rate says so in its hint, and the report's `map window` line gives, beside the frames a
second, how long the page's steps were (`frames.js noteStep`, `framesSaid`; `spike/test_framesteps.js`): half of them, 95 in
100 and the longest. Even steps of the screen's own length say that the page had its time; steps of 50 ms and more, that it
waited for the card.

#### A player's report is enough

(2026-11-17, audit step 5). The app keeps a log, `log.txt` in its data folder (`app/applog.py`, started by `totknotes.main`, or in the `--scratch` folder for a test server): everything printed, every traceback, and any thread or the program stopping on an error; 1 MB a file with two older ones kept. It notes each build step's time, the game the app attaches to and how its layout is known, the game closing, and every reading that fails (`health.note_failure`: logged with its traceback the first time and then at most once a minute while the same, as the readings run 250 times a second). An error is said with its kind, message and the app's line (`applog.describe`: "KeyError: 'x' at adventure.py:97", in the status list, the setup page and the report; before, the bare kind). The Copy report adds the app's version (`version.txt`, the build's time, written by `build.py`; 'source' from the scripts), the data's and the layout search's versions, a setup that is running or stopped, every failed reading of this run, and the log's last 40 lines with the player's folders, login and the server's key taken out (`applog.tail`). `spike/test_diagnose.py` checks it.

#### Memory and CPU

(2026-11-17, audit step 6, profiled on the running game). The server at rest: 1,016 MB to 255 MB, its peak 1,637 MB to 379 MB. numpy's OpenBLAS with one thread (`OPENBLAS_NUM_THREADS`, set before numpy is imported): 24 threads committed 792 MB at import and were slower (50 inverses of 300 x 300: 4.2 s against 0.11 s). One `RomFS` per game folder (`RomFS.shared`), one read of the game's code shared by the searches at attach (`gamecode.text_of`, kept 60 s), `gamecode.sites` a million instructions at a time, the pin search in 16 MB pieces (a region read whole took the peak to 2.8 GB) and in a thread outside the pins' lock. CPU: the horse calculators' vtable learning no longer runs on 1.4.3, where it took about 20 s of a core a minute, and searches again after a doubling wait elsewhere; horse scans that find none back off to `HORSE_BACKOFF` (they ran every half second); no horse scan at all while the horse is far from Link (the game has not loaded it; each scan reads all of its memory, 7 s of a core, and ran every 30 s), the found calculators are looked through `HORSE_LOOK` times a second (1.7 ms of every sample before); the medallions, R.I.P. and Last Location, the tracked quest, the horse out and the save check are read once a second (`_slow`). A sample's median went from 0.84 to 0.31 ms, and the server reading the game 250 times a second takes 7.7% of a core steady (60 s, the game running; it was 13-15% with spikes to 75-79% every 30 s, and 30.7% before the horse scans were stopped while the horse is far). The page: a fixed port (`APP_PORT` 47231, else any free one) so the window's cache and storage last; every file with an ETag and `no-cache` (a 304 when unchanged), tiles `no-store` (they are on disk already), gzip for JSON and text (markers 567 KB to 91 KB); `prefs.js` removes settings the server no longer has. The legend's icons are drawn once (`legendCanvases`: a rebuild went from 64 ms to 0.3 ms), tiles are decoded before their upload (`img.decode`, at most `DECODE_WAIT`).

#### The live readings' two paces

(2026-12-18, on the running game: the main recomp 0.5.2 with game 1.4.3, Link standing in the Depths; a test server
with one page's stream open, measured by `spike/liveprof.py`.) The sampler had grown to 12.4% of a core since the
audit's 7.7% (the places, the map area, the game's layer and fast travel's readings were added since): 208 readings a
second, 0.42 ms each (median), and once a second one of about 50 ms, `live_done` working its strings out over every
marker inside the live readings' lock while the feed stood still.

What each reading cost, at every reading (`liveprof.py ... prof`, the time of each `health._try` and `_slow` called
from `live_sample`): the position 95 us; what is found 95 (its once-a-second refresh, spread over the readings); the
places 34; the map area 26; the game's layer and the ground's 21 each; the horse 20; the riding word 20; the camera 19;
the facing 18; the loading screen 16; the map's name 16; the warp word 11. The same calls take about twice as long in
the server as in a tight loop (`position()` 43 us there, quiet): the sampler wakes every 4 ms onto a cold core.

What changed:
- Two paces (`livedata.MOMENT_PERIOD`, its comment says why 1/30 s): what the page's timed features use stays at every
  reading (the position, facing, camera, warp word, loading screen and map's name: travel.js compares the warp word,
  the map and the position of one reading, and `noteLoad` starts the travel's animations from the loading screen's
  own frame); what changes at moments (the places, the game's layer and the ground's, the map area, the horse, the
  riding word) is read at most every 1/30 s through `_slow`'s period, the last value sent in between, again at once for
  another run of the game. Two readings that share the name their failures are kept under (the status rows' keys:
  'riding', 'layer') keep their values under keys of their own.
- `live_done` keeps what it worked out while nothing it comes from changed (the flags read, the per-object flags, the
  save and the game data, by identity): only its reads are left each second, the working out comes back when a flag
  changes. The scalars it sends (rupees, play time, the temples) are still read at every refresh.
- `gamedata.read_many` works out its unpacker and whether the type is a vector once per call: `_vec` looked at the
  format's every character for each of the thousands of fields, most of the refresh's time (profiled).
- `memprobe.Proc.read` keeps a buffer for each size in each thread for reads of up to 4 KB: 2.9 us a read of 8 bytes
  instead of 3.8 (40,000 reads), the same bytes (`spike/test_memread.py`, with three threads at once).
- `Live.position`'s agreement of the copies stops at the first pair that agree instead of counting for every copy:
  the same answer on 200,000 made-up sets of copies (with duplicates, near and far ones).

Measured as `liveprof.py` says (the code before and after alternately, from a checkout of the earlier commit beside
this one, three runs each, 40 s of steady state after 20 s): the server's CPU 12.4% of a core (12.2 to 12.6) to 7.2%
(6.9 to 7.3); a reading 0.42 ms to 0.26 (median), 0.57 to 0.47 (95th percentile); the longest 50 to 52 ms to 22 to 23
(the save's agreement check every 20 s, which reads all of the game's Bools and Enums, is now the longest); 208 to 216
readings a second (each takes less time, at the same sleep). Link standing still: the stream sent about one reading a
second in both.

Link moving (the player walking him for four minutes): the before and after servers side by side over the same 60 s
(`liveprof.py` with `LIVEPROF_PORT` and `LIVEPROF_AT`), 13.2% of a core to 9.0%, the sampler alone 11.4% to 6.8%; both
streams sent about 100 readings a second (the game drew about 100 frames a second), 1.3 KB each. The rest of the after
figure, about 2% of a core, is making and sending those, which this did not change (sending only what changed in a
reading: PLANNED.md's roadmap). The code as committed, measured once more the same way: 7.23%, Link standing still.
Then two fast travels of the player's, recorded from the stream of a third test server: the loading screen's frames
came with every reading (1,506 readings, 9 ms apart, 14.5 at the 95th percentile), the position jumped about 2 s after
each screen opened, and the layer and the map area followed the jump within 20 ms and 4 ms (the Depths to the surface
and Hebra Mountains; then Hyrule Field).

The review of 2026-12-18 found that a value kept for 1/30 s could outlive the layout it was read with: a worked-out
layout switching to the other riding words (`health_note`, `Live.auto_other`) takes 'riding' out of what has been read
so that the new words prove themselves, and the old words' kept value put it back 4 ms later. `_slow` now keeps the
layout with each value (`LIVE.prof`, a new dict at every change) and reads again for another one, and for a clock that
went back. `spike/test_livetiers.py` covers the paces, those resets, the failures' names, the memo's every input and
the copies' agreement; twelve bugs planted one at a time each failed it.

What is left (`liveprof.py ... prof` after): the readings the timed features need, 4.3% of a core at every reading (the
position alone 2.3; the facing, camera, loading screen, map's name and warp word 0.3 to 0.5 each); what is found, once
a second, 1.1 (0.84 with read_many's change); the readings at moments 0.7 together; the rest of the once-a-second ones
and the status rows 0.6. Under the stack review's 3% (PLANNED.md "The stack, reviewed again") only a native sampler
would go: the every-reading set in C, as `armwatch.dll` arms fast travel, at the reads' own cost (2.1 us each as a bare
call, about 20 a reading), about 1% of a core instead of 4.3. The rest stays in Python, so the reader would be about
3% of a core with Link standing still and about 5% with him moving (the stream's 2%).

#### What is written into the game (pins, stamps, an Autobuild) on a build other than 1.4.3

(2026-11-12). On 1.4.3
they go to the places measured there (`livestamps.LiveMarks`'s shape search, `autobuild.LIVE_*`), as before. Before
this day any build without a row passed for those places, 1.2.1 among them, where Autobuild's are elsewhere (its order
array is 0x150 further on). On every other build they are found by their names instead, and nothing is measured:
- The map's five arrays and the Autobuild history, order and favourites are game data fields, so the manager has an
  entry for each by name. `gamedata.field_places(type, name, length)` gives the addresses behind the (count, pointer)
  pairs in that entry: two for a plain array (it and its second copy, + 0x20 in the entry, + 0x28 for the vector
  arrays), four for the BinaryArray of the history (per copy a list of (capacity 6688, pointer) for each of the 30
  records, then the records' sizes, 4 bytes each). A type's descriptor is told by its name table alone
  (`_table`: Vector2Array has one field, the stamps' places, so `_find`'s matching against the save cannot tell it).
- On game 1.2.1 the names lead to exactly the addresses the 1.4.3 shape search finds there for the marks, and what is
  behind them equalled the save in full: 300 stamp layers, symbols and places, 6 pin colours and places, 30 records
  with their sizes, the order and the favourites' bits.
- Reading needs nothing more (`marks_sample`, `capture_build_pictures`: the panel shows the game's own stamps and
  Autobuild history live on any build whose manager is known, rows and worked-out layouts alike).
- Writing needs a proof, once per run of the game (`mapmarks.write_proof`): Link in the world, and what the names
  lead to equal to one of the player's save slots, all of it (`livestamps.equals_save`, `autobuild.equals_save`).
  That holds right after a save is loaded or the game is saved; otherwise the Stamp Box and the Autobuild tab say
  "Save your game once, then try again". The title screen's default arrays do not count (no Link). The proof
  belongs to one attach of the app to the game (`_named`: by the reader object, which is made anew at every
  attach, not by the process id, which Windows gives out again), and is asked again at the write itself for the very
  game the addresses were just taken from (`_proved`; `NamedMarks.may_write`; `autobuild_put` holds `LIVE_LOCK` to
  the end of its write), so a game started again in the middle of a request is not written to. The addresses are
  asked of the game at every read and write, never kept. Lock order: the marks' own lock, then `LIVE_LOCK`
  (`write_proof` reads the marks outside `LIVE_LOCK` for that reason: held the other way round, a stamp placed
  while the page polled the marks could leave both requests waiting on each other).
- What is written is what 1.4.3 gets: both copies of each array; a stamp's place and layer before its symbol; a
  record before the order and the favourite flag. An Autobuild is not put into a slot whose record size is not
  6688 in both copies (an empty slot: what the game does with a record it has as size 0 was not measured): it takes
  the place of the last listed build that is no favourite, also where the history is not full. Writes go into the
  process the app follows (`LIVE.pid`), through what it is read through (`livestamps.write` adds the window's start
  for a `GuestProc`), not into the first program of that name.
- Checked with the user on the running 1.2.1 game: a stamp and a pin placed from the app showed on the game's map
  beside Link, with the 8 older stamps untouched, and were still there after saving and loading; both were removed
  again; a build put in (a copy of one of the history's own) was first in the Autobuild menu, a favourite, and
  built. `spike/test_marks.py` checks all of it on a made-up game. Tested by the user on 2026-11-13 through the
  app's own Stamp Box and Autobuild tab: stamps and a build put in on Weeping of the Empire, SkyboundTOTK (written
  through its window), the 1.2.1 game and UltraTears, all working; on game 1.1.0 (a worked-out layout) two builds
  were put in from the test page.
- 1.4.3 after the change, with the user on the running main recomp (2026-11-13): `spike/markscheck.py` printed the
  same addresses by name as the measured ones for all five mark arrays and for the history's records, order and
  favourites (so 1.4.3 could go by the names too); a stamp placed from the app showed on the game's map and was
  still there after saving and loading, then removed; a pin 60 m from Link showed (the first, 12 m from him, the
  game took away at once: see "The map's stamps and pins" below); a build put in was first in the Autobuild menu, a
  favourite, built, and still there after saving and loading.

#### A port that keeps the game's memory in a window

(SkyboundTOTK, 2026-11-12): its guest memory is one committed
region of 4 GiB at host 0x100000000000, the game's 32-bit addresses counted from its start (main at 0x8000000, a
subsdk at 0xC700000; its pointers are stored as those 32-bit addresses). `gamecode.attach` finds such a region when
no main program sits at host addresses, looks for the Switch programs in it on 64 KiB steps (0.3 s) and returns a
`memprobe.GuestProc`, which reads by the game's own addresses; everything else runs on it unchanged. SkyboundTOTK's
game is 1.0.0 with Weeping of the Empire's build id, so the 1.0.0 row applies: every status row read on the running
game. It was also the first check of the search on a second version: with no row the search found the row's manager,
map name, camera, dragons and transform there (its first pick of the riding and fast-travel words was wrong, which
led to the set rule above). Not covered: Zonaite (a 39-bit window at an offset, reserved rather than committed in
one piece, per its source; not run).

#### The riding and fast-travel "words" are pointers

(found on SkyboundTOTK, where the second riding word and the
fast-travel word stayed 0 through a recorded ride and travel). The first riding word is a flag (1). The other two are
the upper halves of 8-byte pointers that start 4 bytes before them: what Link rides, and something the game holds
while it has taken Link out of the player's hands (a travel's two phases, a talk). That is why they read 1 on the
recomp (heap at 0x1........), 16 on UltraTears and Weeping of the Empire (0x10........) and 0 on SkyboundTOTK (32-bit
pointers); a run whose heap landed at 0x2........ would have read 2, which the app took for unreadable. They are now
read as pointers, set or null (`Live._pointer_set`); the offsets in the rows and the class stay those of the words.
Replayed through `Live` with the 1.0.0 row, the SkyboundTOTK recording gives the ride from 63.7 s to 74.4 s and the
travel's phases at 14.6 to 21.2 s and 37.5 to 42.6 s, both confirmed by the status list's cues.

**The recomp's `VERSION` and the program that runs** (2026-12-22). The main recomp's folder is the kit that builds the
game's program from the player's own game (`TotK-Setup.exe`: hactool, the translator `bin/totk_xlate.exe`, ninja, its
LLVM and Python, the runtime's C sources in `runtime/`, a profile per game version in `data/`). Its update to 0.5.3
(`VERSION` 0.5.3+63570a36, written on 2026-12-14 with the kit's files) did not build `totk.exe` again: it is the build
dated 2026-11-01, with the SHA-256 recorded under 0.5.2 (657aa4df...7c, "Closing the map the way the game does"), and
the DLLs beside it (`SDL3.dll`, `libopus-0.dll`) are those of 2026-11-01 too (the kit's newer `SDL3.dll` waits in
`bin/`). So every check of 0.5.2 and 0.5.3 ran on one program, whether its note says 0.5.2 (those of 2026-12-18 and
2026-12-19 were written under 0.5.3) or 0.5.3; and `VERSION` names the kit, not always the program that runs.
The program's own build is said twice (read the same day). The setup's record beside it, `totk-install.json` (the
recomp's `installer/state.py`, format 1: each step's release, finish time in whole UTC seconds and length; the compile
step also the program's SHA-256 and, from 0.4.0 on, its CPU level), names 0.2.8+f469c5a for the compile step that
finished at 2026-11-01T05:50:44Z after 303.7 s with the SHA-256 of the running totk.exe, and 0.2.8+f469c5a as the last
release whose setup finished here; and the build writes the release into the program (`build_game.py`
`rt_port_version`, after `rt_game_version`, 143 as a 32-bit word, and the default profile's path), where
"0.2.8+f469c5a" stands at file offset 249,669,380. A setup run rewrites the record after each step it runs (the first
is the check, which runs every time: `installer/runner.py run_steps`), and the record's file is of 2026-11-01: the
folder's 0.4.0, 0.5.2 and 0.5.3 were its kit only, no setup has run in it since, and the program that ran in it since
is 0.2.8+f469c5a's. The 1.2.1 folder (installed by 0.4.0 into a folder of its
own) has no `VERSION`; its record and its program both name 0.4.0+7a37fc3c. The kit's compile step fingerprints the
release (`installer/steps.py` `Compile.key`), so a release's setup always builds the program again: a program built by
another release than `VERSION`'s means that release's setup has not run here, or not to its compile step. A setup
also copies its release into `build-kit/` (`installer/layout.py` KIT), so a folder a later setup installed may have
its `VERSION` only there.
The app tells them apart since (`health.program_build` and `game_note`: the status list's Game row;
`gamereport.program_report`: the report). The row takes the record's release when the program file was written while
that compile step ran: from its finish less its length to the end of its whole second, give or take 2 s (both
folders' programs were written 0.15 s past their record's second); outside that span it gives the dates and no
verdict, since a compile step run again over an unchanged build copies in the program linked before it. A kit counts as
come after the program only when it is a later release than the program's build: a later setup run from another
folder writes only `build-kit/`, and leaves an older release unpacked at the top (the review of 2026-12-22 found the
row would have called that an update). File times and two small files kept by theirs: 0.074 ms a row against 0.027
before, once a second. The report checks the program's SHA-256 against the record and reads the release written in
it, in one pass over the 280 MB: 0.27 s, against 0.30 s unbuffered and 0.15 s from the file cache for the hash alone
(a pattern that starts at the zero byte before the release took 0.96 s; it is looked for from its '+'), kept per
file (path, size, time) for the run. `spike/test_recompbuild.py` checks it on made-up folders.

**The recomp 0.5.4: another folder, another program, four players** (2026-12-23 and 24, after the player had installed it
anew; read off the folder it made, its files and the words in its program).

- *The folder.* RecompLauncher, which the releases bring since 0.5.2, unpacks the setup into the folder the player names and
  lets it install the game in `game/` inside that: `totk.exe`, `romfs/`, `profile/`, `totk.ini`, `totk-install.json`, `logs/` and
  `build-kit/`, the setup's own copy with its `VERSION` and `installer/`. The top has `TotK-Setup.exe`, `installer/` and
  `VERSION`, and no game. So the folder the app remembered was no game any more, and the one with the game had neither of the
  two things it knew an official one by: it was called experimental and offered no Travel, as 1.4.1 and before do with every
  game a setup since 0.5.0 installed into a folder of its own. Now `totkfmt.game_at` goes from a folder that held the game to the
  one inside it that holds it today (with its program there), and `totkfmt.made_by_setup` takes any of the four things a setup
  leaves (`SETUP_MARKS`), for `health.is_official`. The app's data are built once more
  for the moved folder, by themselves (52 s).
- *Set up by hand* (2026-12-24: the player had set up game 1.1.0 so that day, and asked about the folders; read off both installs and
  the setup's own files). The setup from GitHub (`TotK-Setup-<version>-windows.zip`) is a folder of its own. It asks for an install folder,
  which must be empty (`installer/steps.py`), and puts the game straight into that: the same files as in the launcher's `game/`, which
  is that setup run on a folder the launcher's step names itself (`installer/recomplauncher.py`, `GAME_DIR`). The setup's folder may be
  deleted after, as the player did: what is needed later is in the game's own `build-kit/` (`installer/layout.py`, "Build kit").
  The game's menu looks for a new release from there too (Updates, Check for updates: `installer/updates.py`, which downloads the
  new setup into `build-cache/update-setup/` and starts it on the game's folder; read in the files, not tried). So the app needs
  nothing of the setup's folder, and `SETUP_MARKS` finds two marks in the game's in either case.
- *The folders a player may name* for either (`totkfmt.find_games`): the game's own, the recomp's (the launcher's), and one that these
  are in. The first two were found before. The launcher's library was not looked into deep enough: it gave the first other game
  in it by name (here SkyboundTOTK), or none. And a folder of games could give another game's files, which look the same
  (`Pack/ZsDic.pack.zs`), for being first by name. Now several games are the player's to choose from, one with its program goes before
  files alone, and the setup's own folder is told from a game's (it led to the question about pointing the app to a game by hand). 4 ms
  for a library of 32 folders. The setup's window also writes the folder it last installed into to
  `%LOCALAPPDATA%\TotK Recomp\setup.json` ("dest"; not when the launcher runs it): the app does not read it.
- *The players.* Its menu (Game, Save profile) keeps the saves of four players apart: `profile/` is Player 1's, `profile/player-2/`
  to `player-4/` the others', and the one chosen stands in `totk.ini` as `profile_dir`, which the app follows
  (`totkfmt._of_profile`; `ini_value` reads the file as the recomp's own setup does: a key in any case, with or without `totk_`
  before it, its last line that has a value counts, in double quotes or not). A quick save goes to
  `profile/quicksave/slot/`, which is not taken for one of the save's slots.
- *The program.* `totk.exe` was built anew, the first other one since 2026-11-01 (207,918,592 bytes, SHA-256 3cda3908...999). The
  game is at the same addresses in it (main at 0x7000000000), and what the app reads is the game's own memory, so no reading
  depends on the program. Fast travel does: it gives the game pointers to five of its own functions, and the recomp runs
  such a pointer only where the function is in its table of lifted ones (`runtime/dispatch.h`; in the program file 228,250
  addresses, 8 bytes each, strictly ascending) and stops the game otherwise. `fasttravel._lacking` looks for the five in the file
  before Travel is offered, once for each program, and the report names those a program lacks: 0.5.4 has them all. They count only
  where all five stand in one such run of rising numbers, of at least 1,000: a number that happens to be in the file elsewhere is no table. So has
  UltraTears, which was first said to have none: they had been looked for at this recomp's 0x7000000000, and its main program sits
  at 0x800000000 ("Travel on other recomps, and on other versions"). The table is in the file's read-only data (13 of its 208 MB, looked
  through in 8 ms) and has the same form in the program 0.4.0 made on 2026-11-12, so the releases between are read alike.
- *Checked on the running game* (`spike/gamerun.py`: it plays by itself from a script, in the background, on a copy of the
  saves; runs of about a minute). Confirmed: Link's position (the one the game prints in its own log), his facing, the
  camera, the loading screen's counters, the place, the map area, hearts, rupees, stamina, what is found, chests and
  signs, the dragons, the save played, the map's name into a shrine; a pin and a stamp put in and taken out; the app's own fast
  travel to a lightroot (there after 8.2 s), to a medallion (7.7 s) and out of a shrine ("Travel from inside a shrine"); the
  voice memories' sensor. Riding was seen later that day as far as the saddle: the word off beside a horse, on with Link in the saddle, off
  after a travel from it. Not seen on it: a ride of any length, and a falling stamina.
- *Two old faults its quicker start showed* (the world is there 19 s after the program starts). With the app open before the game, the
  places of the save's fields were looked for at the title screen, where all hold their defaults: most were not found, the
  stamina's was taken for the word beside it (its default, 1,000), and the next look came 30 s later, so hearts, rupees and what is
  found came 17.6 s after Link. They are looked for again as soon as the game names the map he is on (`Live._gamedata`): 0.1
  to 1.0 s after him, in five runs. And as a save loads, the game's own stamina stands at that default for the first 3 to 4 s he
  is there, behind the loading screen: the card's wheel showed one wheel of three and flashed as it filled. The stamina is not
  read while that screen is up (`livedata.live_sample`), as the game shows no wheel there either.

### Every marker's done flag, live (`gamedata.py read_many`, `server.py live_done`, 2026-11-06)
The game's own copy of its save data also holds the Bools and Enums. Found by the same matching on the player's save
(`Live._gamedata`): the Bool descriptor is at manager + 0x10, 24-byte entries, the flag one byte at + 22 with its copy at
+ 23 (the finder had to step one byte at a time and sample true and false Bools by turns, or any byte that is always 1
looks like the flag); the Enum descriptor at manager + 0x250, 56-byte entries, the value (the enum value's name hash, as in
the save) a word at + 28 with its copy after it. Checked against the save: 20,470 of 20,478 Bools and all 1,645 Enums
agreed (the 8 were done in the game after its last save). A whole type is one read of its entries (the Bools 0.5 MB, the
Enums 0.1 MB) and the markers' tests (`SaveState.test_done` / `test_state`, shared with the save's evaluation) run on it:
one reading a second, at most 4 ms of the server's Python, a version (`dv`) in the live stream and the strings served by
`/api/live/done` only when it changes. (Which of the live readings work on the running game, each with why, is
`/api/live/health`, server.py `live_health`: the panel's live row opens it, and the stream's `health` counts the ones
that do not.) Used only while the game's data agrees with the shown slot's save on 98% of its
Bools and every Enum (checked every 20 s), a value caught mid-write keeps its last. Hero's Path is live too (2026-11-11): its UIntArray (153,600 points, 0x25ECBBFC) and last-index Int are in the game's data like
every other field (gamedata.py array_range reads a stretch of a long array: the whole in 22 ms, the new points in under 7),
read once a second under the same agreement check, only what is new since the last reading (a full read after a load or a
full ring), and sent when it changes (`/api/live/heropath`, `hp` in `/api/live/done`); the page shows it in place of the
file's, the save's again when the live reading stops. Checked: the file's path is a prefix of the live one, and the
incremental update equals a full read.

The per-object flags (Bool64bitKey: most chests, Addison signs, Old map spots) are live too (2026-11-11). The earlier
search found only the loaded save's list; scanning memory for the game's list of ALL its 130,375 keys (cache/work/gdl.pkl)
found the live table: sorted 16-byte entries (key, reset rule, flag bytes) behind a count and a pointer in the manager
(+ 0xC58). A set flag has byte 12 = 1 (and byte 14 = 2); `gamedata.py object_flags` finds the table and that byte by
matching the player's save (the descriptor whose keys hold the save's set keys; the byte that is non-zero for them) and
reads it in 1.5 ms. Checked: 133 of the save's 138 keys were set live (the other 5 are used by no marker), and a chest
opened in the game, not saved, flipped its icon within a second. The byte was first taken as the one set for 80% of the
save's keys; on 2026-11-17 (main recomp) the game had cleared 30 of a save's 106 since it was saved (21 of the blood-moon
kind, byte 8 = 88 where the others have 80; none a chest or a sign), so the table was taken for missing and the status
list said chests and signs did not work. The rule is now the other way round: the byte non-zero, with a single value,
for 20 or more entries (at most a quarter of the table), at least half of them the save's keys. Checked on the main
recomp only (byte 12 found, 76 set); not yet on UltraTears or the 1.2.1 game. (The amber "not saved yet" tick was removed the same day:
the game autosaves often.)

`app/gamecode.py` makes them survive one: the recomp keeps the game's ARM64 code mapped, and code that uses a global
loads its address with ADRP + ADD. `gamecode.py make` cuts the shortest unique stretch of code around each such use,
with addresses and branch targets masked out, into `app/live_sigs.json` (1 to 4 per global); on attaching, the
server finds each signature in the running game's code (0.4 s) and reads the global's address from it, the sites of
one global voting. A global with no use of its own moves with its nearest neighbour. The structures' field offsets
are taken to be unchanged; the chains must still agree for a position to be shown.

Save fields read live go by their names instead (`app/gamedata.py`), on any build: the game data manager holds one
descriptor per field type (its count, its entries, and a hash table of (name hash, entry index) pairs), each entry an
object of a fixed size with the value and a copy of it. For each type the descriptor, the entries' size and the
value's place in them are found by matching a few hundred fields of the player's save (Int: 0x28-byte entries, the
value at + 0x1C; Vector3: 0x40, + 0x24, in the build this was found in). Checked on all 5517 Ints of a save. The
horse that is out of the stables (Int `0x8843D8D7`), the horse's position (Vector3 `0x3E8BF898`) and the tracked
quest (UInt `TRACKED_QUEST`) are read this way, the fixed chains (`Live.HORSE_OUT`, `HORSE`, `TRACKED`) kept as the
fallback. The horses' position calculators are found by their vtable; where this build's (`Live.HORSE_CALC`) finds
none, the vtable is learned from the calculators' parameter names (`ActorPositionCalculatorParam/GameRomHorse...`):
the names are found in memory, then the words pointing at them, the word before each a calculator's vtable (one
whose object holds a position where the horse's is; about 17 s, once). Still build-bound: the offsets inside Link's
own object (`Live.WARP`, `Live.RIDING`, the transform), which are the same in every recomp of the same game version.

Writing them (2026-11-17): every value is checked before anything is written (`mapmarks.marks_check`: a finite
position inside the map's 12 x 10 sections, a symbol or colour inside the game's enums, a known kind), a removal
names the mark as the page showed it and removes nothing if that slot holds another one now (`livestamps.Changed`),
and each change goes out through a handle opened for it alone, checked to be the very process the arrays were read
from (`livestamps.open_writer`: the process's start time, as Windows reuses process ids), and closed after.

The map's stamps and pins (`app/livestamps.py`): the game data's arrays the map itself reads, each kept twice side
by side and updated together the moment one is set: stamp layers (300 u32 enum hashes), symbols 0x970 after them,
positions (x, z) 0x20370 after, pin colours (6, `Invalid, Red, Blue, Yellow, Green, Purple, LightBlue`) 0x50 before
and pin positions (x, y, z) 0x235D0 after. Found by that shape (a full search takes 2 to 3 s); the game data's other
copy of the stamps (the one matching the save, elsewhere in memory) is not what the map reads, and writing it shows
nothing. A pin has no layer, only a height. One set from the app gets the height the game's own map gives a pin
there: the map's height maps (`UI/Map/HeightMap/<G|S|U>_<col>-<row>.bhtmp`, per map tile and layer, a 16-byte header
then 100 x 100 (height, ground) float pairs, rows by z, 10 units a cell), the value of the cell the pin falls in, as is
(two pins set on the game's map matched it to every digit, 120.0828 and 169.2402). Where the cell has no ground (the
sky's open air), Link's height if he is on that layer, else 300 on the surface, 1500 in the sky, -500 in the Depths.
A pin read back is on the layer whose ground lies nearest its height there (the layers overlap: sky ground from 423,
surface up to 993). (Both until 2026-12-19: since then the app sets no pin where the game's map takes none, and the
Depths are told by the game's own rule: "Pins on every layer, and where a pin can go" below.) Pins set with the scope are where Link's view meets the world instead, and only those get the
beam of light the game plays when one is placed through the scope: an effect its own code starts at that moment, not
something the pin's data makes, so a pin set from the app (or on the game's map) shows no beam.
The game takes a pin away once Link has reached it (measured on the running 1.4.3 game, 2026-11-13, with pins
written around a standing Link): within 20 m of him across (kept at 20.1 m, gone at 19.5 m) and from about 25 m below
his feet to 28 m above (gone at 25 m below and 28 m above, kept at 26 m and 30 m). Measured again by bisection on 2026-11-14 (a Red pin written at an offset from a standing Link with the app's own writer, read back 0.25 s later; each edge narrowed to under 0.01 m): the region is a cylinder of radius 20.00 m (the same at heights of -20 to +27 m, along four directions and a diagonal), from 25.00 m below his feet to 30.00 m above; the 28 m of the first measurement was only a point it had tried inside the range (`mapmarks.PIN_REACHED` is now (20, -25, 30)). The game's own code for it was not found (the pin array's hash is not in the program; the constants were not found together). Inside that the pin is gone within
a frame of being written (6 ms): its colour back to `Invalid` and its place zeroed, in both copies. So a pin asked
for that near Link is not written, and the Stamp Box says why (`mapmarks.PIN_REACHED`, `marks_change`); a stamp has no
such rule.

The map Link is on: a short name at `[main + 0x3a75a40] + 0x364` (`Live.FIELD`), `MainField` outside and empty in a
shrine, and the shrine last entered at `+0x14c`, `+0x35c` and `+0x36c` of the objects at `main + 0x3a4fc48`,
`0x3a80678` and `0x3ada120` (`Live.SHRINE`, two must agree): together, the save's `Sequence_CurrentBanc` live. Found
by searching memory for `Dungeon029` with Link in Ishodag Shrine and for `MainField` outside it.

The tracked quest: `[[main + 0x3ad66b0] + 0x758] + 0x1148c` (`Live.TRACKED`), the quest name's murmur3 hash (0: none),
found by tracking another quest in the Adventure Log and seeing which words changed to its hash. (The game also keeps
the save's image in memory, the same (hash, value) table as the file; that copy changes only when it saves.)

The dragons: a table of four records 0x68 bytes apart at `[[main + 0x3a75a40] + 0x10] + 0x5cc` (also from
`0x3a757f0`), position first; found by `app/dragonscan.py` (float triples moving along a dragon's rail). Which
record is which dragon is told by the rail it is nearest; one more than 120 units from every rail is not shown.

## The map's pins

(2026-11-30, `app/iconparts.py` PARTS / STATE_ENDS, `web/markers.js` pinFrames / pinPhase / notePins, `spike/test_pinlook.js`.)
The player's pins are drawn with the game's own part for them, `PaAppMapPinBtn_00` in the Common layout archive (the
map's Pin icon group); until then the app tinted the pin textures with colours measured on screenshots. The part has
two sets of layers, the pin on the map's current layer (`N_IsCurrent_00`) and a smaller one for another layer
(`N_IsNotCurrent_00`, shown on every other layer since 2026-12-19: "Pins on every layer" below), each as a resting pin (`N_Btn_00`: shadow, the
glyph, the darkening pulse `P_IconLoop_00`, the glow) and a large one under the cursor (`N_BtnL_00`, with a flash),
switched by Select; above them a vertical beam (`GradationFire_00`, scaled 1.75 under the cursor). Its animations:
Pattern (6 frames: the colour, 0 red, 1 blue, 2 yellow, 3 green, 4 purple, 5 light blue, each with its own textures and
material colours, the layout itself being the light blue one); In (4 frames, the whole part fading up); LoopRandom
(1200 frames, 40 s at 30 a second: the glow's noise drifting, the flash and the darkening pulse); Sp (300 frames: a
ring growing every 30 frames and two light streaks; its group `N_Sp_00` is at alpha 0 from frame 90 on, so only frames
0 to 90 are exported); AlphaOut (16 frames, a fade out) and Decide (4, a press) are not used. The darkening pulse is
the one material of the map icons with the blend ReverseSubtract / SrcAlpha / One: what is under it, less the picture
times its alpha (`gl.js` 'sub'; the 2D canvas has no such operation and leaves it out). The loop's "Random" is taken to
mean each pin starts it at a frame of its own (the app: a fixed frame from the pin's colour and place). That In and Sp
play as a pin is placed is taken from their names and from the other icons' In; it is not seen in the game yet.
An exporter rule changed with it: a picture whose layout alpha is 0 got an absolute alpha from every animation touching
any pane above it, so the pin's In (which fades the whole part) put the Sp beam back to 0 after Sp had lit it; such a
state now gives a factor unless it animates the transparent panes themselves. Every combination of every state's frames
of the 29 other parts gives the same final alpha and visibility as before (checked by running both exporters).

#### Pins on every layer, and where a pin can go

(2026-12-19, game 1.4.3, the main recomp 0.5.2: `web/markers.js` EVERY_LAYER, `mapmarks.pin_layer` / `pin_spot`,
`spike/test_everylayer.js`, `spike/test_marks.py`.) **Every layer.** The game's map shows the player's pins on every
layer: on the layer it counts the pin on, at full size with its beam (the part's IsCurrentLayer frame 1); on the others
as the smaller pin of `N_IsNotCurrent_00` without a beam (frame 0, which also hides `GradationFire_00`). The map
screen's pin icons look that animation up by name from a table in the program's data, main+0x371ed38 (Select,
AlphaOut, Pattern, Sp, IsCurrentLayer; read at main+0x96f3b0 for the screen's pin icons, its array at +0x4c8). The
stamp's part has no such state, and a stamp shows only on its layer. Seen on the game the same day (pins written by
the app around Jojon Shrine, the game's map captured on each layer): a surface pin, a Depths pin, a pin on a low sky
island (489) and two old ones of the app's (-500 over a Depths black area, 1500 over the sky's open air) all showed
on every layer, each at full size on one; a stamp in the Depths showed only there. Placing plays the part's In and Sp
whatever layer is shown, so the rings show on another layer too, as the player saw.

**A pin's layer.** A pin keeps no layer, only a height. The game's "layer of a position" is main+0x401ad0 (pos, flag):
it reads `MapData.IsOpenGround` and `IsOpenUnderGround`, and returns 2 (the Depths) when (A - y) / B > 0.5 with A, B
the floats at +0x104 and +0x108 of an object of the environment manager (`[main+0x395dc20]` + 0xb8, + 0x28, + 0x150),
read live as -40 and 50: below y = -65; else 1 (the surface) when main+0x402180 gives under 0.4, that is y < H - 90 with
H the larger of two height grids the game keeps in memory (`+0x218` of the same manager object: 20 x 16 cells of 500
units from (-5000, -4000), and 150 + 100 x 80 cells of 100 units, both u16, each sampled between neighbours toward one
side); else 0 (the sky). The grids are in no file of the game's (searched by their bytes) and are not the map's height
maps (the 100-unit one is the surface's highest ground per cell to within 10 in half of the cells, up to 130 above in
5%). The app follows the Depths rule exactly and keeps the nearest ground between the surface and the sky, which is the
layer every pin the game's map sets sits on; the 1500 pin above showed it is not exact for others (the sky in
the game, the surface in the app) until the grids are read. How far that reaches (2026-12-21, from the map's height
maps, with the surface's highest ground per 100-unit block + 60 standing in for the game's H - 90, which the 100-unit
grid puts higher in 5% of its cells): 25 of the sky's 24,149 ground cells (0.1%) lie below it, the only sky ground the
game gives to the surface. So the gap is pins the game's map did not set (old app pins over open air, a scope's pin) and
those 25 cells for the app's own Stamp Box. Left for a later release (PLANNED.md "Release roadmap", 1.4.0 a): the grids
are made at run time, so being exact means reading them live, with a signature of their own for other builds.

**Where a pin can go.** The map screen reads the shown layer's height map tile under its cursor (main+0x215ad5c: the
cursor at +0x2d0 and +0x2d4, 1000-unit tiles of 100 x 100 cells, one tile loaded at a time at +0x3e0): the spot takes a
pin only if its cell has ground and main+0x401ad0 puts (x, the cell's height, z) on the shown layer; it writes the spot
(`Pos`, with the cell's height: the pin's height) and that Bool (hash 0xA625469C, a name in no file found) after setting
`Type` to `Invalid`. So no pin on the Depths' black areas (no ground in 47% of the Depths' cells) nor over the sky's open
air (98% of the sky's), and none on ground the layer function gives to another layer (surface ground below -65). The app's
Stamp Box refuses those (`pin_spot`; of the layer test only the Depths half, so a pin on sky ground the game gives to the
surface is not refused yet: the same grids), and its pins no longer get a made-up height (1500, 300, -500 where there was no
ground). Stamps keep no height and the code above sets none for them, and the game refuses a stamp nowhere its cursor
goes (2026-12-21, the game's own box driven by key, `spike/gamectl.py`: the map's cursor moved onto a Depths black area
at (248.1, -82.9), where the Depths' height map has no ground, then the same spot on the sky, its open air): the box
opened in both, its ten stamp buttons bright and its six pin buttons greyed, wrote its stamp preview there, and Set kept
a sword stamp on each layer (read back from the arrays, layers Underground and Sky, and seen on the game's map). The
app's own box takes a stamp anywhere on the map as before (`spike/test_marks.py` checks it is not given the pins'
rule).

#### The Stamp Box's buttons

(2026-12-18, `app/iconparts.py` PARTS, `web/stamps.js` stampBoxIcon / putOverLinear, `spike/test_stampbox.js`.) The
game's Stamp Box (`PaAppMapStampBox_00`) holds ten `PaAppMapStampListBtn_00` for the stamps and six for the pins. The
button's TexPattern gives each its picture and material colours: frames 0 to 9 the stamps in their symbols' order, 10
to 15 the pins red to light blue. The app's own Stamp Box draws each button's picture from that part (the pins'
colours had been measured on the game's screen, the stamps' yellow made by a CSS filter). The part's Invalid (frame 1)
hides the usual look (the bright glyph, its glow and shadow, and the button's usual background) and shows the glyph
alone (`P_Icon_01`, pane alpha 16, in the colour's own tint) over a disabled background. The game gives it to a pin
colour already on the map: on the game, with no pins placed the box read 6 / 6 and all six bright; with a red pin
placed (from the map, 1 km from Link) it read 5 / 6 and the red button had gone to that dull glyph (screen captures of
the box before and after; an earlier answer of the player's that it looked the same had described the pin on the map).
The game puts the glyph over the button in linear light, where 16/255 of it shows as a dull glyph; a canvas over the
page is put together in sRGB, where it all but vanishes, so the app puts that look over its button's own colour in
linear light and makes the pixels opaque (fitted where the usual look sits: the 16/255 glyph alone is below the fit's
threshold). It replaced a dimmed copy of the usual look (opacity 0.45, invented). Seen in passing then: while the
player was in the game's Stamp Box, the live pins read by the app went between none and one within a second and
changed colour (red, yellow, blue): the game's preview of the box's choice, written into its arrays (next section).

#### How soon a mark set in the game shows

(2026-12-19, game 1.4.3, the main recomp 0.5.2: `livestamps.LiveMarks.peek`, `mapmarks.marks_version`, the live
readings' `marks`, `web/stamps.js` noteMarks / askMarks; `spike/test_marks.py`, `test_livetiers.py`,
`test_marksnow.js`.) Driven through the game's own map by key (`spike/gamectl.py`), with a script reading the five
arrays every millisecond: the game writes a change about a frame after the key that makes it, while its map is open,
not when the map closes. Deleting a stamp from its menu (Delete stamp) wrote it 89 to 98 ms after the key went down.
The Stamp Box writes a preview of its choice at the map's cursor: opening it wrote a stamp of the chosen symbol 130 to
146 ms after its key; moving the choice rewrote it (another symbol), and onto a pin colour swapped it for a pin of that
colour; cancelling (B) removed it, about 90 ms after each key; confirming (A) wrote nothing more. The game's own map
draws that preview at the cursor ("Stamp · Set" with the stamp, "Pin · Set" with the pin and its beam). It fades the
preview pin in and plays the rings only at the Set: "The Stamp Box's choice and its Set" below. A save loaded from the game's menu (Spirit
Temple, its System tab's Load) emptied the arrays and then wrote the save's, 100 ms apart, each time with the play time
changing in the same reading (the page's two readings after it each carried that moment as `loaded`).

The page asked for the marks once a second (`pollMarks`), so a change came up to a second later: 16 changes made as
above, with a stand-in for the page asking as it did (the same request, a second after each reply), came 55 to 773 ms
after the game's write, 418 on average (a request takes about 2 ms). Now the live readings carry a number for the
marks, the CRC-32 of the five arrays' first copies (`marks_version`; two sets with the same CRC would leave the change
to the once-a-second asking), read at the readings' moment pace (`MOMENT_PERIOD`, 1/30 s) and outside `LIVE_LOCK`
(the marks' reader takes its own lock and then `LIVE_LOCK`, by the fields' names, as /api/marks does), and the page
asks for the marks the moment the number changes, one request at a time. The once-a-second asking stays: what judges a
mark's note gone counts its readings (focus.js pruneMarkNotes). The same 16 changes with a stand-in asking so came 1 to
38 ms after the game's write, 17 on average; the page itself, in the browser pane, took six 5 to 28 ms after. A look
reads the five arrays (19 us on the running game) and checks them (every value one of its enum's: 72 us more, 141 by the
fields' names, which also asks the game data where they are) only when their bytes changed; where they are no longer
the arrays it looks for them again, at most once a second. The reader's CPU with Link standing still on the surface
(`spike/liveprof.py ... cpu 40 25`, three runs each, alternately): the sampler's own time 6.0% of a core for 1.3.0 and
5.9% just before this change (1.4.0 c), 6.0 to 6.2% after it, so the looks add about 0.2 points; the whole server's
runs scattered between 5.9 and 8.4% for all three (medians 6.8 for 1.3.0, 6.4 before, 6.5 and 7.4 after), too much to
tell that apart. 1.3.0's 7.2% was measured with Link in the Depths.

The review of the change found that `loaded`, the moment the game last loaded a save, trailed a load by up to a second
(live_done's once-a-second look at the play time): asked within 1/30 s of the game changing its marks, a loaded save's
pins would have come with the old `loaded` and played their placing. `marks_sample` now looks at the play time itself,
as above.

#### The Stamp Box's choice and its Set

(2026-12-21, game 1.4.3, the main recomp: `livedata.stamp_box`, `mapmarks.marks_sample` / `settle_seconds`,
`frametime.FrameTime.seconds`, `web/markers.js` notePins / pinFrames; `spike/test_boxcursor.py`, `test_pinlook.js`.)
**What the game shows.** Captured from the game's window at about 65 a second around its map's cursor (a region
BitBlt), driving the box by key: when the box's choice moves onto a pin colour, the preview pin fades in over 0.12 s
(the pin part's In, 4 frames: its middle went from the stamp's 147 to the map's 100 and up to 197) and then rests with
its beam and no rings for as long as the box stays up (4.3 s watched). At Set the box closes and the rings play, three
pulses a second apart over 3 s (the part's Sp, 91 frames), with no second fade: the pin's middle never darkened. A
pin's own menu (Edit pin, then another colour in the box) does the same: the new colour fades in with no rings and the
rings play at its Set. Cancelled instead, the edited pin comes back fading in (In) with no rings (its middle went from
220 to 97 and back up over 0.14 s, then 4 s with no rings). In the arrays an Edit takes the pin away and puts it back
43 ms later as the box's preview of its own colour (the box cursor down for 36 ms between the pin's menu and the box),
the other colour replaces it, and the cancel puts it back 8 ms before the box cursor closes. A colour already on the map
is the box's dull button and writes no preview: the pin elsewhere stays. Choosing a pin with A plays the map's flash (a white ring and streak) on its own layer and, as a
smaller pin, on another (the Depths shown, a surface pin chosen), as for any icon.

**What tells the box is up.** Set writes nothing: the pins' arrays (both copies, and the game data's arrays found by
name, which on 1.4.3 are the same) and every scalar of the game data (snapdiff over the box open and closed, twice, with
`--all`) stayed the same. The UI manager's screen table does tell (loadingfade's, the one fast travel's menu check reads):
the screen 0x2D814BFA goes to state 2 when the box opens (0.14 s after the key) and back to 0 at Set or cancel, and stays
2 while the choice moves. Its id is the murmur3 hash (seed 0) of its layout's name, BoxCursor_00 (Boot.Product.blarc),
as every id the app reads is: 0x012EA343 LoadingFade_00, 0x6735FEF9 PauseMenuBG_00, 0xB35060D5 AppMenuBG_00, 0x257932C8
AppMenuOverlay_00, 0xEF4DD7AE Pouch_00, 0xF97AB744 PauseMenuOverlay_00. So it is the box cursor, which the inventory and
the map's dialogs and pin menus show too; over the map's own screen (AppMenuBG_00 up), only the Stamp Box and a pin's
menu add a pin while it is up. `livedata.stamp_box` reads the two (each looked up once for a manager), six reads at the
live readings' moment pace.

**The order of the writes.** Read every 0.5 ms: at the box's opening the cursor came 1 ms before the preview pin; at a
cancel the preview went 7 ms before the cursor's close once and 1 ms after it once (the game at 144 frames a second,
6.9 ms a frame). So a reading between the two could take a cancel for a Set. The marks' reply (`marks_sample`) is sent,
when its box or its pins changed, only once both have held for two of the game's frames: the frame length in seconds
from the frame-time object (+0x8, not scaled: with the map open the game's clock stops and the scaled three are 0; read
6.94 ms on the game with its map open), at most 0.25 s, two frames of 30 a second where it is not read. A change of the
stamps alone is sent at once. The live readings' number for the marks takes the box's state in, so the page asks when
the box closes. Cost: the 16 changes of stamps and pins timed for 1.4.0 d came 1 to 38 ms after the game's write (17 on average); six
pin changes made in the game's box after this came 20 to 47 ms after (34 on average), with the stand-in for the page asking as the page
does (`pinlag.py stream`).

**The page.** A pin that comes while the box is up plays In alone and is kept as the box's preview; when a reply shows
the box closed with it kept, it plays Sp alone (the Set; a fade still under way goes on); a cancel takes it away and
nothing plays; a pin that comes back in the reply where the box closes (an Edit cancelled) plays In alone; the app's own
pin plays both at once whatever the game shows, also in a reading taken while its change is under way; where the box is
not read, both at once as before. The review of the change found the Edit's cancel (the pin back took both) and a save
loaded while the reply settles (the play time is now looked at with each read, `_box_and_marks`). Checked on the running
game through a test server and the page in the browser pane: a green preview (In from its first reading, no Sp), its
Set 2.1 s later (Sp from that reading, no In); a purple preview and its cancel, nothing played.

## Fast travel from the app (route A) (2026-12-01)

The player asked for the map's own fast travel to be startable from the app, with Link's warp-out and the loading
screen exactly as when Travel is chosen on the game's map, and only if it needs nothing downloaded or installed and
keeps working as the recomp is updated (CLAUDE.md "Fast travel from the app's map"; PLANNED.md). All of this is read
only (the game's code through `spike/xref.py`, the running main recomp read with `gamecode.attach`); nothing was
written and no key was pressed. The route is gated on a supervised in-game test before it ships (PLANNED.md).

### What the game's Travel does (main.bin, game 1.4.3)
- The map's Travel handler (virtual method main+0x215b0c8, slot 49 of the vtable at main+0x372b158) builds the name
  `StartPos_%s` (shrines) or `StartPos_C%s` (cave-like points) and calls `main+0x1fd1700(helper, &name)`; a
  medallion-like point calls `main+0x1fd1470(helper, &pos, &rot)` instead. Only after that does it set
  `MapData.IsWarpRequested` (0x215be7c), which `Sequence/Map.module.ainb` reads only to close the menu, and clear
  [x19+0xcae]. CORRECTED by the audit (end of this section): the helper is UI screen 0x20, not "map screen + 0x3e0",
  and x19 is not the map screen (id 0x26) but an object of another class (vtable main+0x372b158).
- `main+0x1fd1700(helper, &name)`: looks the name up in the start-position tables (global main+0x3961b10 -> +0xc8
  then +0xd8), and on a hit calls `main+0x1fd147c(helper, &startpos, &endpos)` which fills the helper (pos/rot at
  helper+0x18..+0x38 from global main+0x395ea40, the name copied into the helper's buffer at +0x40, and one of the
  two event names the helper holds at +0x168 / +0x208, chosen by `Sequence_IsNeedTrigPadEndEvent`), builds the ~6.9 KB scene-change request (keys StartPos, StartRot,
  StartPosName, NextBanc) and queues it with the sequence manager (`main+0xcac4cc`, under its mutex, into a pooled
  intrusive list the game thread drains later). The dissolve and the loading screen come from the sequence manager
  processing that queued request in native code, not from any Sequence AINB: so getting the game thread to run
  `main+0x1fd1700` with a valid helper and an existing start-position name should give the full warp and loading
  screen. Still unverified: whether the queue accepts it with the game unpaused (the open map pauses it) and whether
  its state checks (`+0xa8` bits) refuse it in an event or a shrine.

### The dispatch mechanism route A rests on (`runtime/dispatch.h`)
- Every indirect branch in the recomped game code (a vtable call, a callback) resolves its target by GUEST address
  through one flat table (`rt_dispatch_lookup`, slot `(pc - lo) >> 2`), built once and read without locks. Guest
  memory sits at the same host addresses in the recomp process (main at host 0x7000000000 in the main recomp), so a
  function pointer in guest memory is `main_base + offset` (e.g. the map screen's vtable read live is 0x70036d70f8 =
  main+0x36d70f8). Therefore a guest function pointer the app writes into guest data, exactly as it writes stamps, is
  called as that game function on the game's own thread when the game branches through it -- no host code runs. This
  depends only on the game version's addresses (found by signature as the live reads are, `app/gamecode.py`), not on
  the recomp build, so a recomp update of the same game keeps working. The app writes NO executable code of its own:
  the only code that runs is the game's own `main+0x1fd1700` and an existing game forwarder, reached through dispatch.

### The UI screens are resident with the map CLOSED (live read 2026-12-01; the helper part CORRECTED by the audit)
- `uimgr = *(*(main+0x395dc70))`; `screens = *(uimgr+0x1e8)`; `count = screens[+0x50]` (55 live); `arr =
  *(screens+0x58)`; `screen(id) = arr[id*8]` (from getScreen `main+0x89f9b0`). With the map closed, screens 0x00 and
  0x02..0x36 are resident (only 0x01 and 0x0c null); the map is id 0x26 (`1fd147c` calls `getScreen(0x26)` right
  after queueing and, through `1fa8654`, sets its byte +0x1d = 1).
- WRONG as first written: "the helper is map screen + 0x3e0, so route A can reuse it". Map screen + 0x3e0 is an
  array of empty string slots (its +0x40 points at the shared empty string in main's read-only data, capacity 0):
  `1fd1700` on it would copy the name with a length of -1 into read-only memory and `1fd147c` would overwrite the
  slots with a position: a crash. The `add x20, x19, #0x3e0` at 0x215b520 belongs to another case of the handler's
  switch. The real helper is UI screen 0x20, also resident with the map closed (audit below). x1 is not a pointer to
  a C string either: `1fd1700` reads `ldr x2, [x1]`, so x1 points at an object whose first word is the `char*`.

### Handing the game the call (the remaining build work)
- The app cannot set CPU registers from outside; the this/args of an injected call must come from guest memory the
  game reads. So route A needs a game function the app can get the game thread to call that, given x0 = a block the
  app controls, calls `main+0x1fd1700(real_helper, &name)`. A scan of main.bin for "forwarder" functions whose first
  instructions load the call target and x1 (and, optionally, a new x0) only from the object they are passed found 27
  that set x1 and 210k candidates overall (`argcall.py`); the fitting one plus a small fake object laid out to match
  is the plumbing. (Audit: `argcall.py` was never committed, so the 27 cannot be reproduced, and the pattern quoted
  below, `ldr x8,[x0]; ldr x1,[x8,#off]; br x1`, puts the target itself in x1 and leaves x0 = the fake object: it
  does not give `1fd1700(helper, &name)`. The constraints the forwarder must meet are in the audit.)
- The app has no remote allocation today (it only reads/writes guest memory; `livestamps.open_writer` is
  PROCESS_VM_WRITE only). Scratch guest memory to hold the name string and the fake object is the open piece. A DATA
  page from VirtualAllocEx + WriteProcessMemory (no executable code, no CreateRemoteThread) stays within route A's "no
  injected code" spirit and is far less antivirus-sensitive than executable injection (route B); it is the likely
  choice but is the player's call (it allocates memory in their game process).
- The per-frame call site the app repoints (so the forwarder fires once and is then restored) is the other open
  piece: the resident UI screen array (`arr`) is one candidate -- replace a ticked screen's slot with the fake object,
  let it be called once, restore -- but whether closed/inactive screens are ticked each frame is unverified. (Audit:
  dropped. Every `getScreen(id)` caller, the game's own code and `app/loadingfade.py`, would get the fake object.)

### Status (as first written; the audit at the end of this section supersedes it)
- Settled: the dispatch mechanism; the travel function and request path; the map screen + helper resident when
  closed (reusable); a forwarder scan. Open: the forwarder + fake-object layout, scratch guest memory
  (VirtualAllocEx data page vs. reusing safe existing memory -- player decision), the per-frame repoint-and-restore
  point, and whether the queued request is accepted unpaused with the map closed. The first in-game test (gated,
  supervised): Link in the open world, the app triggers one travel to a nearby shrine, the player has saved first and
  watches for the dissolve and loading screen.

### Options considered (and why A)
All five were weighed with the player (2026-11-30, PLANNED.md "Fast travel from the app's map"). The player wants
Link's own warp-out and the loading screen, nothing to download or install, plug and play, and it must keep working as
the recomp is updated; a hook is fine only if it is temporary and writes nothing to disk. The player chose A and
rejected the "other two" (B and C).
- **A. A game function pointer written as data (chosen).** The app writes `main+0x1fd1700`'s guest address (and a
  forwarder's) into guest memory it controls; the game thread branches through it and the recomp's dispatch runs the
  real game function (above). No host/executable code is written at all; tied only to the game version's addresses
  (found by signature, so a recomp rebuild of the same game keeps working). Cost: days of reverse engineering to find
  the forwarder, the per-frame call site and scratch memory. Risk: a bad pointer or a request the queue refuses can
  crash or softlock (the player saves first).
- **B. A temporary host hook.** The app reroutes one per-frame recomp function to host code it writes into the
  process (VirtualAllocEx + WriteProcessMemory of EXECUTABLE code, run on a guest thread with its Cpu), which calls the
  travel function when asked. Works, but depends on the recomp runtime's own layout (table format, Cpu layout), so a
  runtime update can break it, and writing executable code into another process is the classic pattern antivirus
  flags. The fallback only if A finds no usable per-frame call. (Note: A with a VirtualAllocEx DATA page is NOT this
  -- B is defined by writing executable code.)
- **C. Drive the game's own map with keys.** No writes at all: the app brings the game to the front, opens the map,
  moves the cursor onto the point with held keys, picks and confirms Travel; the game does every check itself (no
  softlocks, the save untouched). Needs the cursor's live position, the map's open state, the layer, default key
  bindings; fragile against focus changes, the player's own key presses, rebinds and the map's zoom, and must abort on
  anything unexpected. The player did not want this.
- **Rejected -- forge the queued request directly.** Write the ~3.7 KB pooled scene-change node (with its
  self-pointing strings) straight into the sequence manager's intrusive list, without its mutex and bypassing the
  map's own checks. Crash and softlock risk; not pursued.
- **Rejected -- raw teleport (write Link's position).** No loading screen and not the game's fast travel; risks
  voiding out before terrain streams in, skipping quest triggers, and entering shrines/temples/the Great Sky Island
  out of order. Not "fast travel".

### Evidence behind the findings (live read, main recomp, game 1.4.3, 2026-12-01)
- Dispatch: `runtime/dispatch.h` -- one flat table, slot `(pc - lo) >> 2`, built once, read without locks; the live
  map screen's vtable read back as 0x70036d70f8 = main+0x36d70f8 (main at host 0x7000000000), confirming guest
  pointers are `main_base + offset`.
- UI screens: `uimgr = *(*(main+0x395dc70))` = 0x1362246f0; `screens = *(uimgr+0x1e8)`; `count = screens[+0x50]` = 55;
  `arr = *(screens+0x58)`; `screen(id) = arr[id*8]`. With the map CLOSED, ids 0x00 and 0x02..0x36 were resident (only
  0x01 and 0x0c null). Map = id 0x26; its helper at screen+0x3e0 was a live object (the region read back as an array
  of empty-SafeString entries {sentinel cstr ptr main+0x361dbf8, 0, 0x1ffffffff, 0} on a 0x20 stride). (Audit: that
  pattern is exactly why it is not the helper: see the audit.)
- Forwarders: `argcall.py` walked ~210k function starts symbolically (registers as expressions of the incoming x0,
  stack prologue allowed, stop at the first br/blr/bl) and found 27 whose call target and x1 come only from the passed
  object -- pattern `ldr x8,[x0]; ldr x1,[x8,#off]; br x1` and the like. One of these plus a crafted fake object is how
  the game thread is made to call `1fd1700(real_helper, &name)` with no injected code.

### What is NOT yet known (as first written; the audit's gates below replace this list)
- **Does the queue accept the request with the game unpaused?** The open map pauses the game; on the app's path the
  game is running. The sequence manager's state checks (bits at manager+0xa8, the current banc string at +0xb0) may
  refuse the request during an event, a shrine, a cutscene or a load. Unverified; needs the supervised test.
- **Is there a per-frame call the app can repoint?** The resident screen array is one candidate (replace a ticked
  screen's slot with the fake object, let it fire once, restore), but whether closed/inactive screens are ticked each
  frame is unverified. If they are not, an always-ticked global call site has to be found instead (a worse-case extra
  search). This is the biggest open risk to route A being feasible at all.
- **The exact helper layout.** The disassembly says `1fd147c` reads/writes helper +0x18/+0x20 (pos base, from global
  main+0x395ea40), +0x24/+0x2c/+0x30/+0x38 (pos/rot), +0x40 (the name buffer), and two banc SafeStrings at +0x168 and
  +0x208. The live helper dump (empty-SafeString pattern) was not fully reconciled with those offsets. Reusing the
  game's own helper sidesteps needing the full layout, but it must be confirmed that the game does not also touch that
  helper between the app's write and the game's call (a race), and the precise bytes to pass as x1 (a pointer to the
  name) still need pinning.
- **The forwarder + fake-object layout.** Which of the 27 forwarders fits, and whether a clean fake-object layout
  exists that routes x0 = fake object to `1fd1700(real_helper, &name)`, is designed on paper but not built or tested.
- **Scratch guest memory.** A VirtualAllocEx DATA page (no code, no remote thread) is the likely home for the name
  string and the fake object, but reusing existing safe guest memory instead is unproven, and whether the player wants
  any allocation in their game process at all is their call.
- **Restore-after-one-call timing.** The repointed pointer must be put back before the next frame, or the forwarder
  made idempotent / self-disabling, so a late restore does not fire the travel twice.
- **Destination names.** The start-position name strings differ by point type (`StartPos_%s` shrines, `StartPos_C%s`
  cave-like, a position path for medallion-like points); how the app maps each map destination to the right name is
  not yet enumerated.
- **Crash risk on the first real trigger** stands until the supervised test; a wrong pointer or a refused request can
  crash or softlock, so the player saves first.
- **Other recomps / game versions.** The addresses are found by signature so the trick should carry across recomp
  builds of the same game, but this was read only on the main recomp (1.4.3); it is unverified on UltraTears or on the
  older game builds, and each would be experimental until its supervised test.

### Audit (2026-12-01, same day; reads only, `spike/travel_audit.py offline` / `live` re-runs the checks)
An audit of the write-up above against the game's code and the running game (main recomp, 1.4.3; nothing written).
**The plan as written would have crashed the game on its first try**; the route itself still stands, and on the
corrected facts it needs less than the write-up thought (no scratch memory for the name).

**Corrected: the helper is UI screen 0x20, not map screen + 0x3e0.**
- The Travel handler is a switch on the chosen action (`[[x19+0x258]+0x60]`, table at main+0x2d170f4): case 4 goes
  to 0x215b520 (the `add x20, x19, #0x3e0` the first write-up took), case 5 (Travel) goes to 0x215b664. Travel then
  switches on the point's kind (`[x19+0x308]`, table at main+0x2d17104): kind 6 -> `StartPos_C%s` or `StartPos_%s`,
  kind 7 -> `StartPos_%s`, kind 15 -> a fixed name (`WarpPos_StartIsland_WakeupAltar`, `WarpPoint_BlueprintShrine`),
  kind 16 -> `1fd1470(helper, &pos, &rot)` (medallions). On every one of these paths the last write of x20 before the
  call is 0x215b69c: x20 = `getScreen(0x20)` passed through its vtable slot 0 with a type id (`main+0x1fd1ad0`,
  which returns the screen itself when the type matches). So the helper is UI screen 0x20 (vtable main+0x36d8f38, 19
  entries; its methods sit beside `1fd1700` at main+0x1fd1xxx: `1fd1700` is its own non-virtual method).
- Live, map closed (+0x18..+0x3f all zero suggests no travel yet this boot, not proven): screen 0x20 is resident; +0x40 = a `char*` to S+0x4c with capacity 256
  at +0x48 (the name buffer `1fd1700` expects); +0x168 = `DmF_SY_WarpIn` and +0x208 = `DmF_SY_PadEndAndWarp`
  (capacity 64 each: the warp-out events, chosen by `Sequence_IsNeedTrigPadEndEvent`; the request carries the event,
  which supports "the dissolve comes from the queued request"); +0x18..+0x3f all zero (the slots `1fd147c` fills).
  Map screen 0x26 + 0x3e0 instead holds empty-string slots whose +0x40 points at main+0x361dbf8 with capacity 0:
  `1fd1700` on it copies `min(len, cap - 1)` = -1 bytes into read-only memory.
- x19 of the handler is not the map screen either: its vtable is main+0x372b158 (built by `main+0xd93534`, a
  0xcb8-byte object made through a factory) while screen 0x26's is main+0x36d70f8. No object of that class was found
  in the first 0x3000 bytes of any resident screen, or one pointer from them, with the map closed.

**Corrected: x1.** `1fd1700` does `ldr x2, [x1]`: x1 points at an object whose first word is the `char*` (the
game passes a stack FixedSafeString-like {char*, capacity}). It also compares `[helper+0x40]` with `[x1]` and skips
its copy when they are equal. So the app can write the name into screen 0x20's own buffer (S+0x4c, up to 255 bytes,
NUL-terminated) and pass x1 = S+0x40: **no scratch memory is needed for the name**. A name the lookup does not find
returns before anything is touched (0x1fd1758 -> 0x1fd1778), so a wrong name is a no-op.

**Confirmed.** Guest addresses are host addresses (`runtime/cpu.h` "memory: guest addresses are host addresses";
`LD64(a)` is a plain load), so a data page anywhere in the process is readable by game code. Only
`Sequence/Map.module.ainb` names `IsWarpRequested` (all 21,745 AINB/ASB/event-flow files scanned, packs opened), so
the app's path not setting it should only skip the map's close step. The request size (0x1b20 bytes of stack) holds.

**New constraints the first write-up missed.**
- The dispatch table holds only the recomp's function starts (`recomp/gen.py`: seeds, every BL target, every
  materialised code address); `rt_dispatch_lookup` returns NULL elsewhere. Every address the app writes as a code
  pointer must be such a start, or the game dies. `1fd1700` is a BL target (its one caller is 0x215be48), so it is
  one in every recomp build; the forwarder should also be a BL target so that this survives rebuilds.
- Swapping a slot of the screen array (`arr`) is out: every `getScreen(id)` caller, the game's own code and
  `app/loadingfade.py`, would get the fake object. Swap one object's vtable pointer instead (it keeps its fields).
- The forwarder must leave x0 = screen 0x20, give x1 = S+0x40 (either `add x1, x0, #0x40` or a load from a field of
  S the app writes), and reach `1fd1700` through S's vtable (the fake vtable: the 19 real entries, plus the slot the
  forwarder calls set to `1fd1700`). A fake vtable needs about 160 bytes: S's name buffer has about 200 spare bytes
  after the name (unverified that nothing else writes its tail), or a VirtualAllocEx data page.
- After queueing, `1fd147c` calls `getScreen(0x26)` and, since the map screen is resident, runs `1fa8654` on it
  whenever the screen passes the type check at 0x1fd16f0 (likely, unverified) (byte +0x1d = 1, then `main+0xc8e32c`, a larger function with GameData checks). On the app's path the map is
  closed: what that does to a closed map is unknown.
- The queue (`main+0xcac4cc`) refuses when bit 11 of the manager's +0xa8 is set and sets bit 14 after a request is
  queued (live, in play: +0xa8 = 0x28000, bits 15 and 17). Whether a second request while one is pending is refused
  or harmless is not read yet; an outside program cannot promise to restore a pointer before the next frame, so this
  must be known.
- The map only offers Travel where the game allows it; calling `1fd1700` skips those checks. The point's own unlock
  (`EnableWarpFlag`, a per-point GameData flag name the map's data parser reads, main+0x207fd3c) and any "no fast travel
  now" state must be checked by the app from live GameData before it offers Travel. Where the map decides to offer
  Travel is not found yet.

**The plan, in gates (each stops route A if it fails):**
1. Offline: the UI manager's per-frame loop over the screens (which vtable slot, and whether hidden screens are
   skipped). If screen 0x20 is not called every frame while hidden, find another always-called object; if none, stop
   and report (route B is the player's fallback only if they agree).
2. Offline: a forwarder meeting the constraints above, among BL targets, found by a committed script; its signature
   for `gamecode.locate`.
3. Offline: a second request while one is pending (`cac4cc`/`cac698` and bit 14); `1fa8654`/`c8e32c` on a closed map;
   where the map decides to offer Travel (the checks to copy).
4. Live reads: the same layout on a fresh boot (screen 0x20's buffers before any map use) and after one normal travel
   from the game's map (S+0x18..+0x3f and the name filled as predicted).
5. A harmless write probe (player present): swap screen 0x20's vtable pointer to an exact copy and back, checking the
   swap, the restore and that nothing changes in play. This is the first write of a code pointer, so it is the
   player's call.
6. The supervised travel: saved first, Link in the open world, one travel to a nearby activated shrine; watch for the
   dissolve, the loading screen, the arrival, a closed map that still opens, and no second travel.
Carried over from the first list (each belongs to the gate named):
- Destination names (gate 3): for each point the app offers, its kind (6, 7, 15, 16) and the exact name it sends,
  checked against the start-position tables (main+0x3961b10 -> +0xc8, +0xd8) or the game's files. A wrong name is a
  no-op, so "nothing happened" is a failure the app must detect and report.
- Medallions (gate 2): kind 16 calls `1fd1470(helper, &pos, &rot)` = clear the helper's name (`ldr x8, [x0, #0x40];
  strb wzr, [x8]`), then `1fd147c(helper, &pos, &rot)`: three arguments, not two. Either the first version offers named
  points only (shrines, caves, the two fixed points) and says so, or gate 2 also finds a three-argument forwarder.
- Other builds and recomps (every gate): `1fd1700`, screen id 0x20, its +0x40/+0x48, its 19-entry vtable and the UI
  manager's global must each be found by signature or matched on the build; a build not measured is experimental with
  fast travel not offered. The report (`gamereport`) must carry each attempt: the addresses used, +0xa8 before and
  after, the vtable pointer written and restored, and how it ended.
- [Partly done, 2026-12-02: the app refuses in a loading screen, while Link warps, with a menu up and with the game
  paused; events, cutscenes and dialogue are NOT detected (see "Audit of 2026-12-02"). Until 2026-12-24 it refused inside a
  shrine too: "Travel from inside a shrine".]
- Refusal and detection (gate 6, after the first success): unpaused open world, during an event, in a shrine trial, in
  a cutscene, mid-load. The app restores the vtable pointer, blanks the name and tells the player if bit 14 does not
  appear within a short wait (its length measured at gate 6, not guessed).
- `app/loadingfade.py` reads another table (by hash 0x012EA343, through the global of SeqExecuteOpenLoadingFade) and its
  loading screen exists only while it shows, while screen 0x20 is there with nothing showing: not the same object
  (read from the code, not compared live), so the swap does not touch what the travel timing reads.
No game code is changed at any step. (SUPERSEDED by the hardened sequence at the end of this section: the vtable pointer stands for as long as the app is set up, not for one call, and two words of an allocator hook are written as well.)

### Gate 1 passed (2026-12-01, reads only; `spike/travel_audit.py gate1` / `gate1-live` re-run it)
The question was whether UI screen 0x20, the travel helper, is reached every frame while it is hidden, so that the
app can have the game call one of its vtable slots. It is, and the slot it is reached through does nothing today.

**The screen manager.** The object at `uimgr+0x1e8` (vtable main+0x36d95e8) is the UI screen manager: `+0x50` the
number of screens (55 live), `+0x58` the array `getScreen` indexes, `+0x60`/`+0x68` a byte per screen holding its own
index (0xff marks a dead slot: index 0x0c), `+0x70` a 256-bit mask of the screens that exist, `+0x90` the same of the
screens being closed. Its vtable slot 6, `main+0x1fd32ec`, is the per-frame pass: it walks index 0..54 (the index is
the screen id), skips a null slot and a slot whose byte is not its own index, and then
- with the screen's bit set in the closing mask at +0x90, calls the screen's vtable slot 6 and, if that returns true,
  its slot 3, clears the entry and both bits;
- else, with the screen's bit set in the mask at +0x70, sorts the id onto one of three lists held by the object
  `*(*(main+0x396a928))`: ids 0x00..0x16 are handled in the pass itself (one case calls the screen's slot 7 there),
  ids 0x17..0x2f that are in one of two fixed masks (0x8800_40000000 and 0x420_00000000) go on the list at +0x1c
  (count +0x24), and every other id -- screen 0x20 among them -- on the list at +0x2e (count +0x67). The lists are
  cleared at the top of the pass and rebuilt each frame.
- **The per-frame call.** `main+0xea5ed0` is the job that works through the list at +0x2e (an atomic index at
  list+0x68 hands each worker an entry, so several threads share it). For each id it does `screen = (*(uimgr+0x1e8)
  ->array)[id]`, loads the screen's vtable and calls **slot 7** with x0 = the screen and x1 = a per-frame context
  (`[arg+8]`). Ids 0x37 and 0x38 are terminators, not screens.
- **Screen 0x20's slot 7 is `main+0x1fd146c`, a bare `ret`.** The map screen's own slot 7 is `main+0xc8e084`, a real
  one, so the stub is this screen's: the game does no work there and nothing depends on its result (the return value
  is not read). It is called with x0 = screen 0x20 every frame, which is exactly the call route A needs, and
  replacing it in a copied vtable costs the game nothing.
- Live (main recomp, 1.4.3, in play with the map closed): the mask at manager+0x70 has bit 0x20 set (every resident
  screen: 0x00 and 0x02..0x36), the closing mask is empty, and the list at +0x2e held 0x20 in both frames sampled.

**What this changes for the rest of route A.** The forwarder (gate 2) is reached with x0 already the helper, so it
does not have to produce one; and because the vtable it is reached through is the app's own copy, anything the
forwarder loads from `[x0]` -- the vtable -- is memory the app controls. A forwarder of the shape "load the argument
and the call target from the object's vtable, keep x0" is therefore enough, and the audit's objection to the pattern
`ldr x8,[x0]; ldr x1,[x8,#off]; br x1` (that it puts the target in x1) applies only to that one shape. The scan at
gate 2 should look for both, and for one that takes its argument from a field of the screen the app can write
(+0x18..+0x3f are zero with no travel made yet, but `1fd147c` writes them during the travel itself).

### Gate 2 passed, on the second try: a pair of null globals gives the travel call its name (2026-12-01)
`spike/travel_forwarder.py --recomp FOLDER` is the committed scan (offline, reads only; it needs the recomp's
`exefs/main` and `recomp/`, and the `lz4` module the recomp's own nso.py imports). It takes every function start of
the recomp's lift -- 227,510 seeds from the recomp's own `recomp/module.py` plus the 69,568 BL targets of the image,
the rule in `recomp/gen.py`, so a candidate is a start in every recomp build of this game -- and runs each one
symbolically from the slot 7 call (x0 = screen 0x20, x1 = the game's per-frame context) to its branches, keeping
those that end in a branch the app can aim with x0 still the helper and x1 an address whose first word the app wrote.

**The scan had to be made honest first, twice.** It began with a self-test on sequences assembled in the file: the
shapes it must accept and the shapes it must refuse. That found four faults in it -- `ldp` unmodelled (the commonest
way a pair is loaded), direct branches and null checks ending the walk (so a thunk that adjusts an argument and jumps
on was invisible), a word of the screen's spare buffer not counted as the app's, and a load *through* such an address
wrongly counted as the app's, which had produced six hits that were not hits. With those fixed it reported a clean
zero, and that zero was still wrong: the model had no notion of a **global**. `adrp` fell through to the generic case
and became unknown, so every body of the form `if (g_fn) g_fn(this, g_arg)` was invisible. Globals are the obvious
place for a pair of values the app can write -- it writes the save's fields the same way -- and modelling them (a
page, the address of a global, a global's value, each classed writable or constant by the segment map in main.json,
with four more self-test cases) turned the zero into 1,234 entries and seven candidates. The lesson is the one the
first write-up had already taught: a scan's zero is worth only as much as the cases it is made to find.

**The find: `main+0x609848`.** Seven instructions (the three-instruction load twice, then the branch), a function start in every build (both a seed and a BL target):

    adrp x8, #0x3a27000 ; add x8, x8, #0xe0 ; ldr x2, [x8]     ; x2 = *(main+0x3a270e0)
    adrp x8, #0x3a27000 ; add x8, x8, #0xe8 ; ldr x1, [x8]     ; x1 = *(main+0x3a270e8)
    br x2

x0 is untouched. So with the app's copy of screen 0x20's vtable holding this at slot 7, every frame the game runs
`(*(main+0x3a270e0))(screen 0x20, *(main+0x3a270e8))`, and both of those words are the app's to write. Setting the
first to `main+0x1fd1700` and the second to `screen 0x20 + 0x40` -- the screen's own name holder -- is the whole
mechanism: **no scratch memory is needed for the name, and none for the argument either**. Because `1fd1700`
compares `[helper+0x40]` with `[x1]` and skips its copy when they are equal, passing the screen's own holder also
skips that copy.

**Live, both globals are zero** (main recomp, 1.4.3, in play), and `main+0x3a270e0` has exactly one code reference,
the stub itself. The stub is a deallocator thunk of the "call the installed free hook with its context" kind: over a
hundred `bl 0x609848` sites, some of them unguarded (`main+0x608564`). With the globals null every one of those
would branch to address 0, so none of them can be running in this build -- but that is the risk the design carries,
and it is why the name matters: a stray call while the name buffer holds a real destination would run `1fd1700` with
something else as the helper, writing into it and queueing a travel. With the buffer blank the same stray call is a
no-op, because a name the tables do not hold returns before anything is touched. So the app keeps the name blank
except for the one frame it means to travel.

The other six candidates all read globals that point at live game structures (274, 67, 30 code references), which
the app cannot borrow. Only this one is free.

**What is still open before anything is written** (gate 3, and the two reads that decide the design):
- The call fires every frame while the vtable is swapped, and an outside program cannot restore a pointer before the
  next frame. So what `main+0xcac4cc` does with a second request while bit 14 of the manager's +0xa8 is set, and
  whether `1fd147c` and `1fa8654` still run on a refused one, decides the whole sequence.
- Screen 0x20's slot 7 runs in the parallel list-C job, at the same time as screen 0x26's slot 7, and `1fd147c`
  writes screen 0x26 through `1fa8654`. Where the game's own Travel runs has to be read: if it sits inside 0x26's
  own update, the app's path is a race the game never has.
- Where the map decides to offer Travel, so the app checks the same before it offers it.

### Gate 3, the part that can be read offline (2026-12-01)
**The queue does not refuse a second request, so the app must not rely on it.** `main+0xcac4cc(manager, request)`
refuses only on bit 11 of manager+0xa8 and on `[request+0x1960] != -1`; it then calls `main+0xcac698` and, if that
succeeds, *sets* bit 14 of +0xa8. So **bit 14 is the result of queueing, not a guard against queueing again** -- the
audit's note that it "is set after a request is queued" is right, but it does not stop the next one. `cac698` itself
refuses on bit 0 of +0xa8, and otherwise compares the request's banc string (`[request+0x1a90]`) with the manager's
current one (`manager+0xb0`): it goes on only when the current one is empty or the two are equal and the request's
is not empty, which is what a travel inside the same field is. Whether bit 0 or bit 11 comes up once the scene
change is under way -- which is what would make a repeat harmless -- is not read yet and is the one thing left
before the sequence can be designed. The call fires every frame while the vtable is swapped and an outside program
cannot restore a pointer before the next frame, so repeats are certain, not hypothetical.

**What the travel writes into the map screen is three flag bytes.** `1fd147c` ends by running `main+0x1fa8654` on
screen 0x26: that sets its byte +0x1d and calls `main+0xc8e32c`, which writes only +0x18 and +0x1c of the screen and
otherwise reads GameData (the hash 0x7c138e1f) and works on its own stack. Screen 0x26's own per-frame slot 7,
`main+0xc8e084`, writes nothing to the screen and reads none of those bytes; it works through the context it is
passed. So the overlap between the app's path and the map screen's own update is three bytes of flags, each written
whole. That does not make the two safe to run at once -- `c8e32c` reads GameData from a worker thread, which the
game's own Travel does with the map open and the game paused -- but the screen's own update is not what it would
race with.

Still to read for gate 3: where the map decides to offer Travel (the checks the app must copy before it offers a
point), and the `EnableWarpFlag` of each point.

### Gate 4: three fast travels watched in the game (2026-12-01, reads only)
The player made three ordinary fast travels on the game's own map while `spike/travel_audit.py gate4` sampled the
running game at about 200 Hz and printed every change. (The first run of the watcher pointed at
`*(*(main+0x395dff0))`, which `c8e32c` reads and whose +0xa8 stays zero throughout: the sequence manager is
`*(*(main+0x395dff8))`, the object `main+0x1fd1648` hands to the queue. Corrected, and the constant now says so.)

**Everything route A assumes about the helper was confirmed.** On each travel, UI screen 0x20's name buffer held the
name the Travel handler built -- `StartPos_CDungeon133`, `StartPos_CDungeon127`, `StartPos_CheckPoint126` -- and its
+0x18..+0x3f changed at the same moment, which is `1fd147c` writing the start and end positions into the helper. So
screen 0x20 is the helper, its +0x40 holder is where the name goes, and those bytes are a reliable sign that the call
has gone through. The two globals route A borrows read zero throughout.

**It also showed what a name looks like for each kind of point:** a shrine is `StartPos_C` + `Dungeon133` (the
cave-like case, kind 6) and a Depths lightroot is `StartPos_` + `CheckPoint126` (kind 7). The app can build these
from the point's own id.

**And it answered the question the code could not: nothing blocks a repeat.** The state word +0xa8 held bits 15 and
17 the whole time (0x28000). Per travel it did this:

      +0 ms      bit 14 up            the request is queued
      +11 ms     bit 14 down          the manager has already taken it -- within one frame at 30 fps
      +6.4 s     bit 0 up, 5 ms       the scene change itself
      +13 s      bit 14 up, 5 ms      a second request (the arrival's own)
      +14 s      the name is blanked by the game

Bit 14 lasts about 11 milliseconds and bit 0 about 5, so neither is a lasting "busy" flag: a second request on the
next frame would be accepted, exactly as `cac4cc` and `cac698` read. The app must therefore fire exactly once, and
cannot do it by writing and unwriting the name, which is several bytes and would still stand for a whole frame.

**The sequence this settles.** The one-shot is the target global, not the name:
1. Build the copy of screen 0x20's vtable in the tail of its own name buffer (8-byte aligned, at +0x90): the 19 real
   entries, with slot 7 set to `main+0x609848`.
2. Write `*(main+0x3a270e8)` = screen+0x40 (its own name holder) and `*(main+0x3a270e0)` = `main+0x1fd146c`, the bare
   `ret` that is screen 0x20's own slot 7 today. The stub is now harmless.
3. Swap the screen's vtable pointer to the copy. Every frame now calls `ret`: nothing happens, and nothing in the
   game depends on that slot's result.
4. Write the destination name into the buffer at +0x4c. Still harmless, because the target is still `ret`.
5. Arm: one aligned 8-byte write, `*(main+0x3a270e0)` = `main+0x1fd1700`.
6. Watch screen 0x20's +0x18..+0x3f from a thread of its own. The instant they change the call has gone through;
   disarm with one aligned 8-byte write back to the `ret` stub, and blank the name.
7. Put the vtable pointer back, then zero both globals.
The armed window is at most one frame and the disarm is a single write, so exactly one request is queued. Arming and
disarming are each one aligned word, which is what makes this exact rather than a race the app hopes to win.
[SUPERSEDED, 2026-12-02: one aligned word each, yes, but how soon the disarm lands after the call is a measured
latency, not exact, and its margin against a frame depends on the frame rate (see "Audit of 2026-12-02").]

### The sequence, hardened before any write (2026-12-01)
Three things were checked after the sequence above was first written down, and each changed it.

**1. Every user of the two globals, and of the struct they sit in.** `xref` over main+0x3a27090..0x3a27110 gives 34
sites. The struct is one allocator hook: +0xd8 and +0xe0 are function pointers for two operations and +0xe8 is the
context they share, beside flags at +0xb8..+0xd0 that other code does set. **Nothing in the image writes +0xe0 or
+0xe8** -- every one of the ten sites that names them only reads -- so the game never installs this hook in this
build, which is why both are zero, and zero is the exact value to restore rather than a guess. The ten readers of
+0xe8 all do the same thing: they load it as a context and pass it as x1 to a virtual call on another object they
have already null-checked (`ldr x0,[x20+0x80]; cbz x0, skip; ... blr [x0+0x68]`). None of them tests the context
itself, so a non-null +0xe8 does not by itself switch anything on. Even so the app sets +0xe8 only inside the armed
window, not for the whole sequence, which keeps it non-null for about one frame instead of several seconds.

**2. The disarm must not depend on the helper's positions changing.** They are Link's position and the
destination's, so travelling to the point Link already stands on would write the same bytes and the app would never
see its call: it would leave the travel armed and the game would queue one every frame. Instead the app writes a
sentinel into helper+0x18 before arming (only `1fd147c` writes those bytes, and it overwrites them at the start of
its own work, so the sentinel is safe and restorable) and watches for the sentinel to go. Bit 14's rising edge is a
second witness [NOT BUILT: the shipped code watches the sentinel alone], and a hard deadline disarms whatever happens. Arming, watching and disarming are one tight loop
with nothing else in it.

**3. The copy must carry the two words before the vtable.** `main+0x36d8f38 - 0x10` holds the offset-to-top and the
typeinfo pointer, which any `dynamic_cast` or `typeid` on the screen reads. So the copy is 21 words: it goes at
screen+0x90, the vtable pointer the app writes is screen+0xa0, and the 19 entries end at +0x137. Both bounds hold:
the longest name the game itself puts in that buffer, `WarpPos_StartIsland_WakeupAltar`, ends at +0x6b, well before
+0x90; and sead's string code writes a NUL at buffer[capacity-1] = +0x14b, past the copy's end. The screen is
re-read from the screen array before every attempt and the attempt refused unless its vtable pointer is still
main+0x36d8f38, because a reload would leave the globals pointing into freed memory. Every pointer the app writes
is one aligned 8-byte write of its own, never part of a block that spans it, since a worker thread reads the vtable
pointer every frame.

**Gate 5 is a canary, not just a swap.** The planned probe (copy the vtable pointer and put it back) tests only the
swap. Instead the app runs the whole sequence with a harmless target and counts:
- `main+0x11e26f4` -- `mov w8, #0x5f7ffff0; str w8, [x1]; mov w0, wzr; ret` -- writes a fixed constant through x1
  and touches nothing else. The app points the argument global at a spare word A of the name-buffer tail, arms, and
  the instant A holds the constant it points the argument global at a second word B and disarms. **B must never
  change**: if it does, a second call came after the first, which is the one thing the design claims cannot happen.
  About twenty runs, with one run where detection is skipped on purpose so the deadline is exercised.
- A smaller first probe is `main+0x1fd1450`, screen 0x20's own vtable slot 2, which is `str <the real vtable>, [x0];
  ret`: as a target it writes the screen's own correct vtable pointer back, so it proves the whole chain and puts
  the game back as it was in the same instant.
Either way this is the first time a code pointer is written, so it is the player's call. No memory is allocated in
the game process: the copy lives in screen 0x20's own name buffer.

**Still on gate 6's list, because the canary cannot answer it:** `1fd1700` would run with the game unpaused on a
list-C worker thread, while the game's own Travel runs with the map open and the game paused, and `c8e32c` reads
GameData from that thread; and the travel leaves three flag bytes set on a closed map screen. **Before shipping:**
the map's own checks for offering Travel, `EnableWarpFlag` among them, or the app could warp Link to a shrine he has
never activated.

### The review's four blocking holes, and what closed them (2026-12-01)
An independent review of the plan before any write found four things that would have been written down as settled
without being. Each was read, and each changed the record.

**1. "With the globals null none of those call sites can be running" covered only the unguarded ones.** The worry
was that the guarded ones test the hook itself, so arming would switch them on and `1fd1700` would run with a freed
object as the helper. All 110 callers of `main+0x609848` were classified: 66 call it with no guard at all, and the
44 guarded ones all test **the pointer being freed** (`ldr x0,[x19,#0x30]; cbz x0, skip; bl 0x609848`), the ordinary
`if (p) free(p)` shape. **None of them names the hook page within ten instructions of the call.** So the hook is not
what gates them, and the argument becomes stronger than it was: any one of those 110 sites, reached in this build,
would branch to address 0 and kill the game at once. The game runs for hours, so none of them is reached -- and the
app re-proves it on every build and every run by refusing to arm unless both globals read zero. What remains is that
a site could be reached for the very first time during the one armed frame; that is the risk the player is told
about, and it is not reducible further from outside.

**2. "Nothing in the image writes +0xe0 or +0xe8" was proved by the wrong method.** `xref.refs` only matches an
ADRP with an add or load on the same register within eight instructions, and the struct's base is the ADRP page
itself, so an installer of the form `adrp x0,#0x3a27000; bl set_hook` would have been invisible. Redone over the
whole page: 981 ADRP sites reach it, 25 of them store, and not one store lands on +0xe0 or +0xe8 (they go to +0x88,
+0xb8, +0xc8, +0x120, +0x160, +0x1f8, +0x228, +0x238, +0x268, +0xb70, +0xc68, +0xc98, +0xca8, +0xcb8, +0xd98,
+0xde8, +0xdf0). [CORRECTED 2026-12-02: 22 of the 26, not all; see "Audit of 2026-12-02".] All 26 calls that take the page as x0 are `main+0x2bb73a0` / `main+0x2bb73b0`, the C++ static-guard
acquire and release, which store no function pointer. The live check before arming is what actually carries this,
since it holds on any build.

**3. The vtable's 19 entries had no stated method.** Read from the image: slots 0..18 are code, slots 19 and 20 are
both zero, and slot 21 begins another class's vtable (`main+0x1fd1c20`). So 19 is right, the copy is 21 words, and
the two words before `main+0x36d8f38` are both zero -- this build has no typeinfo pointers, so nothing can
`dynamic_cast` the screen and the copy cannot break one. `refs 0x36d8f38` gives only the constructor
(`main+0xd15e54`) and slot 2 (`main+0x1fd1450`), so nothing type-checks the screen by its vtable pointer either.

**4. Nothing recovered a swap left behind if the app died while armed.** Killed in Task Manager or crashed, it would
leave the copy installed and the target global at `1fd1700`, and the game would queue a travel every frame for ever.
The app therefore recovers at start, before anything else: if screen 0x20's vtable pointer is not
`main+0x36d8f38`, put the real one back, and then zero both globals -- repair, never refuse.

**Also folded in.** The armed window is not "at most one frame" by assertion: gate 5 measures the time from the
call landing to the disarm, at the highest frame rate the app offers, and counts how often a second call slips in;
the claim stands or falls on that number, not on the design. The canary's two words go at screen+0x138 and +0x140,
clear of the copy (which ends at +0x137) and of the NUL sead writes at +0x14b. The app refuses any name of 0x44
bytes or more, which no game name reaches (`WarpPos_StartIsland_WakeupAltar` is 31). Before arming it checks, live
and in one go: the screen's +0x48 capacity is 0x100, its +0x168 and +0x208 hold `DmF_SY_WarpIn` and
`DmF_SY_PadEndAndWarp`, its slot 7 is the bare `ret`, the four instruction words at `main+0x609848` are what this
build's image says, both globals are zero, and the start-position root `*(main+0x3961b10)` is not null -- `1fd1700`
dereferences it, so arming at the title screen or during a boot would be a null dereference. [2026-12-24: that word is the
loader's table entry, which is never null; the root is one step further, and null only for the first seconds of the
game: "Travel on game 1.2.1, 1.1.0 and 1.0.0".] And the whole premise
that a guest pointer is a host pointer was read from **one** recomp's runtime; CLAUDE.md records that SkyboundTOTK
keeps the game in a 4 GiB window at host 0x100000000000 with 32-bit game addresses, which is a different world. So
this is the main recomp's alone until another is measured, and the arm/watch/disarm loop never runs under
`LIVE_LOCK`.

### Gate 5 passed: the canary, measured (2026-12-01, the player's go; the first writes into the game)
`spike/travel_probe.py` runs the whole route A sequence with `main+0x11e26f4` as the target -- four instructions
that write the constant 0x5f7ffff0 through x1 and touch nothing else -- instead of the travel call. Nothing of the
travel is involved; the point is to measure the claim the design rests on and cannot prove on paper.

The pre-arm gate reads thirteen things from the running game and refuses unless every one holds (the screen's own
vtable and its bare `ret` at slot 7, slots 19 and 20 zero, the name holder and its 0x100 capacity, the two warp-out
event names, a name shorter than 0x44, the stub's and the canary's own instruction words against this build's
image, both globals zero, the start-position root not null, and the screen on the per-frame list). It passed.

**First run: nothing fired, and the game was untouched.** The copy had been built verbatim from the screen's own
vtable and slot 7 never changed to the stub, so the game went on calling the bare `ret`. That accident was the
smallest possible first write -- an exact copy swapped in and out -- and it showed the swap itself is safe and
reversible.

**With slot 7 set, 100 arms out of 100 fired.** Time from arming to the call landing: 0.5 to 23.6 ms, which is the
next frame. Time from seeing it to the disarm write completing: **0.02 to 0.07 ms**. Not one of the hundred had a
further call. Against a frame of 16 ms or more that is a margin of over two hundred, which is why the one-shot
holds; it is measured, not assumed. [SUPERSEDED, 2026-12-02: measured in a process of its own, which flattered it
badly; and this game runs at 88 to 144 frames a second here, a frame of 7 to 11 ms, not 16 (see "Audit of 2026-12-02").]

**The control is what makes those hundred zeros mean anything.** On an ordinary run the argument is repointed at the
second word and the target disarmed in the same breath, so a zero there would prove only that nothing landed in
those few microseconds. The control repoints and then stays armed for a third of a second, ten frames and more: its
second word came back 0x5f7ffff0. So the call does repeat every frame when left armed, and the zeros above are the
disarm's doing. Written the first way -- repoint, wait, disarm -- the control came back zero and proved nothing;
that is the shape of test that passes while measuring nothing.

Everything was put back after every run and checked: the screen's vtable pointer, both globals and the buffer's
tail bytes. `travel_probe.py check` afterwards passes and `recover` finds nothing to repair.

Left for gate 6, which only a real travel can answer: `1fd1700` runs unpaused on a list-C worker thread while the
game's own Travel runs with the map open and the game paused, and `c8e32c` reads GameData from that thread; and the
travel leaves three flag bytes set on a closed map screen.

### Gate 6 passed: the app made the game fast travel (2026-12-01, the player's go, watching)
`spike/travel_probe.py travel StartPos_CDungeon133`, with Link in the Depths and the game saved first.

- The pre-arm gate's thirteen checks passed; the sequence manager's state word was 0x28000 before and after.
- The call went through **5.6 ms after arming** -- the next frame -- and was disarmed **0.03 ms** later.
- `1fd147c` filled the helper: +0x18 held Link's position at the moment of the call, (-2844.2, -516.6, -629.0),
  which is the Depths; +0x24 the destination, (-593.9, 91.3, -1551.3); +0x30 its rotation.
- **Link is now at (-593.9, 91.3, -1551.3)**, read back through all three of the app's position chains, which
  agree. He travelled from the Depths to the shrine.
- Everything was put back and checked afterwards: screen 0x20's vtable pointer is its own again, both globals are
  zero, the name buffer is as it was, and the game went on running.

So the whole of route A works: the app makes the running game perform its own fast travel, with the game's own
code, no executable code written anywhere, no memory allocated in its process, and nothing left behind. The one
thing the app wrote that the game did not already have is two words of an allocator hook that this build leaves
null and never writes, plus one object's vtable pointer, for about five milliseconds.

Bit 14 of the state word was not caught, which is a gap in the watcher rather than in the travel: the loop stops
polling it the moment the sentinel moves, and the pulse measured at gate 4 lasts 11 ms. Nothing turns on it.

**What is left before this ships** (none of it about whether the mechanism works):
- The map's own checks for offering Travel, `EnableWarpFlag` above all: the start-position tables hold every point,
  so without those checks the app could warp Link to a shrine he has never activated. The app's importer already
  finds all 302 warp points (`DgnObj_WarpPoint_*`), so the names and flags can come from the game's own files.
- The app's side of it: offering only points the player has, building the name per kind (gate 4), the status row,
  the report carrying each attempt, and a refusal while the map is open or a load is under way.
- Other builds: all of this is the main recomp's (game 1.4.3). Every address is found by signature, but the safety
  proof -- the hook's callers, its two globals being null, the screen's layout -- has to be re-read per build, and
  SkyboundTOTK's 4 GiB window with 32-bit game addresses is a different world again. A build that has not been
  measured offers no Travel.

The player, watching: it looked like an ordinary fast travel. So the warp-out dissolve and the loading screen play
as they do from the game's own map, which is what they asked for on 2026-11-30 and the reason route A was chosen
over writing Link's position.

### Where the destinations come from (2026-12-01, the game's own files)
The app must offer a point only if the game would, and send the exact name the game's own Travel handler would
build. Both come from the game's files, not from a guess.

- **The names and their places.** `main+0x2c3cde6` is the format `Banc/%s/StartPos/%s.startpos.byml`, and those
  files are the table `1fd1700` looks up: `Banc/MainField/StartPos/MainField.startpos.byml.zs` holds 408 entries of
  which 366 begin `StartPos_`, `MinusField` 124 (`StartPos_CheckPoint000` to `123`, the lightroots), `LargeDungeon`
  10 (the temples). Each entry is keyed by the name and maps a map-grid cell to `{Rot, Trans}`. `StartPos_CDungeon133`
  -- the destination gate 6 travelled to -- is there, with the position Link arrived at. So the app can enumerate
  every destination the game knows, with its exact name, from the files; it does not have to build the name from a
  rule and hope. The kinds gate 4 saw fit: a shrine is `StartPos_C` + `Dungeon133` and a lightroot `StartPos_` +
  `CheckPoint126`, which is what `main+0x2c2d6c4` (`StartPos_C%s`) and its sibling format.
- **Not from the placed actors.** `DgnObj_WarpPoint_*` (308 of them, which the importer already collects) carry no
  name and no flag -- only `CheckPointNo` on the 120 lightroots -- so they give the place and nothing else.
- **Whether a point is unlocked** is `EnableWarpFlag`, a GameData flag name the map's own data parser reads
  (`main+0x207fb5c`, beside `ClearFlag`, `DungeonType`, `MapImageScale` and the zoom levels, which is the dungeon
  map data `app/dungeonmaps.py` already reads). The per-shrine file holding it has not been found yet; the temples'
  flags are plain in GameData (`EnableWarpLargeDungeonFire` and its five siblings). What the app already has is each
  shrine's own state enum (`Dungeon000` and so on: Hidden, Appear, Open, Enter, Clear) and each lightroot's
  `CheckPoint000`, read from the save and live, which is the same information the map draws its icons from. The
  state at which the game starts offering Travel still has to be pinned down rather than assumed -- it is the one
  piece of the app's side that is not yet exact, and offering a point the player has not unlocked is the mistake
  that matters, so nothing is offered until it is.

**The destination names are exact, with nothing to guess (2026-12-01).** The handler picks the prefix from the
point's own sub-kind, read through `main+0x20f7098` at 0x215bdec: 6 takes `StartPos_C%s` (main+0x2c2d6c4) and 8
takes `StartPos_%s` (main+0x2caaea8); anything else bails. The app does not have to work that rule out, because
**no name exists in both forms**: of the tables' keys, 152 are `StartPos_CDungeonNNN` (the shrines, which is how
many shrines the importer finds), 120 are `StartPos_CheckPointNNN` (the lightroots, likewise), and there is not one
case where both `StartPos_CX` and `StartPos_X` are present. So the app looks the key up and sends what is there.
The 152 `_Gate` variants are a second position per shrine and are not what Travel sends: gate 6 sent
`StartPos_CDungeon133` and Link arrived at the shrine's entrance.

**`EnableWarpFlag` is the temples' alone (2026-12-01).** It sits in
`Game/LargeDungeonFloorDefaultSettingTable/...bgyml`, the file `app/dungeonmaps.py` already reads, which has six
rows -- the five temples and Hyrule Castle -- beside `ClearFlag`, `DungeonType`, `MapImageScale` and the zoom
levels, exactly the fields `main+0x207fb5c` parses. Its values are GameData flag names the app can read as it reads
any other: `OpenWarpPoint_LargeDungeonWater`, `...Fire`, `...Wind`, `...Thunder`, `...Soul` (all Bool, all in
names.tsv) and `IsVisitLocation.LargeDungeonHyruleCastle`. There is **no such file for shrines**, so the hunt for a
per-shrine `EnableWarpFlag` was a hunt for something that does not exist. A shrine's and a lightroot's unlock has to
come from their own state, which the app already reads (the shrine enum `DungeonNNN`: Hidden, Appear, Open, Enter,
Clear; and `CheckPointNNN`). Which state the game starts offering Travel at is the last thing not yet exact, and it
is settled the way CLAUDE.md settles such things: the player puts the map cursor on a shrine of each state and says
whether Travel is offered. Until then the app offers no shrine.

### The quiet measurement was the wrong one (2026-12-01)
Gate 5's numbers -- the disarm landing 0.02 to 0.07 ms after the call, no arm ever firing twice -- were made in a
process of its own, which is not where the app does this. `spike/travel_load.py` runs the same canary inside a real
server (`server.scratch` for its own settings, three threads asking it for live readings so the sampler really
runs), and the picture changed completely:

    on its own          disarm 0.02 to 0.07 ms     0 of 100 arms fired twice
    inside the server   disarm 0.06 to 31.66 ms    6 of 40 arms fired twice

Six in forty. Python switches between threads about every 5 ms and the collector can stop them all for tens of
milliseconds, and the disarm has to land inside one frame. Shipped on the quiet number, this would have travelled
twice about one time in seven, and the gate 6 test would not have shown it: that travel was made from a process of
its own too.

`fasttravel.tight()` is the fix and is used for the window alone: the collector off, the switch interval cut to a
fifth of a millisecond, the thread lifted to THREAD_PRIORITY_HIGHEST, and all three put back afterwards whatever
happens. [FALSE, 2026-12-02: the thread was never lifted -- SetThreadPriority failed with error 6, unchecked -- so
the 200 clean arms below were made with the collector and the switch interval alone (see "Audit of 2026-12-02").] Measured again inside the server, 200 arms:

    inside the server, tight   disarm 0.03 to 3.58 ms    0 of 200 arms fired twice

3.58 ms at worst against a frame of 16 ms or more. The control still fires a further call every time, so the two
hundred zeros are the disarm's doing and not an absence of calls. 200 clean runs put the rate below about 1.5%,
which is a bound and not a proof of zero; what a double would cost is one more travel to the same place, not a
crash. The lesson is the one this work keeps teaching: a measurement made somewhere other than where the code runs
is not a measurement of that code.

### What the review of the finished feature found (2026-12-01)
An independent review before the feature was shown to the player. It blocked, and rightly: one defect would have
offered Travel on builds nobody measured.

- **Fail-open.** `memprobe.pid_of_any` answers `(pid, name)`, so taking it for a number gave a tuple that is always
  truthy; the app then opened nothing and raised `ctypes.ArgumentError`, which is neither `Refused` nor `OSError`.
  The status list's `_try` turned that into `None`, the row read "ready", and the card offered Travel on UltraTears
  or Weeping. `why_not` now catches everything and `_try` is given a refusal as its default, so an unexpected
  failure leaves the feature off rather than on. The same shape -- a reading that fails reading as permission --
  is worth looking for wherever the app guards a write.
- **The gate could not refuse.** `recover()` ran before `check()` and zeroed the two globals unconditionally, so by
  the time the gate tested "both words are null" -- the check that stands for the hook's call sites being dead --
  it was testing its own work. Recovery now repairs only what it can see is the app's own (`_ours`: the vtable
  pointer aimed at the copy, the words holding only what this app writes), and the gate reads a clean game.
- **Recovery was unreachable.** It was called only from `_go`, and after a crash the gate refuses, the row goes off
  and the button disappears -- so `_go` never runs and the leftover is never repaired, which is the one state that
  makes the game queue a travel every frame for ever. It is now called from `server.warm_live`, as the app attaches.
- **The unwind's order could kill the game.** The disarm sat in the `try`, not the `finally`, and the vtable pointer
  was put back immediately before the two words were zeroed: a worker caught between loading slot 7 and the stub's
  own `ldr x2` would branch to address 0. `_unwind` now makes the target harmless, puts the vtable back, waits three
  frames and only then zeroes, and it runs from a `finally`.
- **Two apps could fight.** The lock was per process, while the player's app and a test server (CLAUDE.md's own
  recipe) are two processes sharing those two words. A named Windows mutex now makes them take turns. [Not for
  recovery, until the audit of 2026-12-02: recover() took neither the lock nor the mutex (see "Audit of 2026-12-02").]
- Also fixed: a latched status row (one refusal hid the button for the rest of the run), handles left open by
  `why_not` once a second, `names()` caching an empty set after a failed read, a late call reported as a failure
  *and* its helper bytes written back over, and `report()` never reaching `gamereport` at all -- which was the
  "every attempt is in the report" promise, unkept.
- **A claim the evidence did not support.** The module's own docstring quoted the 0.02 to 0.07 ms figure, the one
  measured in a process of its own that the load run had already shown was wrong. It now quotes the server numbers.

**The tests let four ordering bugs through**, which is the part worth keeping. They asserted the state at the end
and that the arm was followed by a disarm, and nothing about the order of the setup: a copy without the stub in slot
7 (the accident of gate 5's first run), the vtable swapped while the target was still null, a wrong argument word,
and the globals zeroed before the vtable went back all passed. `spike/test_fasttravel.py` now reads the whole
ordered list of writes and checks the order itself, plus a write that fails part way through and a name too long;
all four planted bugs fail it now.

**Which shrines the app offers, and why the question is parked (2026-12-01).** The card offers Travel only where the
save says the point is done. The state the game itself starts offering Travel at is Open rather than Clear, going by
the app's own earlier measurement (`web/core.js`: a shrine is on the game's map from Open on, its entrance touched),
but that was measured for the icon appearing, not for Travel, so it is an inference and the app does not act on one
here: offering a point the player has not unlocked would be a working travel to somewhere they have not earned.
Settling it needs a save with shrines at Open or Enter, and **all 152 shrines are Clear in all six of this player's
slots**, so it cannot be settled here and costs them nothing meanwhile. It is parked rather than open: whoever has a
part-played save can put the game's map cursor on a shrine of each state and see whether Travel is offered.

### The app brings the game forward itself (2026-12-01, the player asked) -- WITHDRAWN, see below
The first travel made through the app's own route was refused because the game was at zero frames a second: this
recomp's `assume_focus = 0` pauses it whenever its window is not in front, which is every time the player clicks
the app's map. Asking the player to change that setting would have been asking them to work around the app.

Measured instead: `Sequence_IsPause` reads 0 at that moment, so the pause is the recomp holding its frame loop and
not anything in the game's own data; the game's window is a single visible top-level one of its process ("TotK
Recomp"); `SetForegroundWindow` on it succeeded and the game was drawing again **within 0.4 s**. So `fasttravel.wake`
brings the game forward and waits for the per-frame counter to move, up to 1.5 s. The player pressing Travel is what
makes that allowed and expected: the app is the foreground window at that moment, which is when Windows lets a
program hand the front to another, and the player is about to watch a travel anyway. The game is left in front
afterwards. The status list never calls it -- it must not take the front once a second -- so the drawing test sits in
`go()` and not in the shared gate, and the button stays offered while the game is merely behind the app.

**Then the travel through the app's own route worked**: `POST /api/travel {"key": "Dungeon127"}` came back ok in
11.2 ms with the game behind the app, and Link went from the shrine at (-593.9, 91.3, -1551.3) to
(1759.4, 1029.7, 1208.7). Two of the app's three position chains showed the new place at once and the third still
the old one, which is the game writing where he is going as the loading screen begins, 3.4 to 4.0 s before it moves
him (livegame.Live, measured 2026-11-13).

### What the app can and cannot see of an open menu (2026-12-01, the player asked)
The question was what a travel asked for from the app would do while the inventory or the map is open, since the
game's own map closes itself before a teleport. Driven with `spike/gamectl.py` (the game brought to the front, keys
tapped, a screenshot to prove the menu really opened) and watched with `spike/menuwatch.py`:

- **The game keeps drawing with a menu open.** A menu pauses the world, not the frame loop, so the liveness check
  `fasttravel.drawing` says yes throughout and would not hold a travel back.
- **The queue would accept the request.** The sequence manager's state word reads 0x28000 -- bits 15 and 17, bit 11
  clear -- with nothing open, with the map open and with the pause menu open alike. Bit 11 is the one that makes
  `main+0xcac4cc` refuse, so the game would take a travel in any of the three.
- **Nothing cheap tells a menu apart.** `Sequence_IsPause` reads 0 (and now and then None, a reading that failed,
  with and without a menu, so None says nothing); the three per-frame screen id lists are byte for byte the same;
  and no byte of the first 0x600 of either the map screen's or the helper's object changes when the map opens and
  comes back when it closes.
- **So the menu would stay up.** `Sequence/Map.module.ainb` is the only file in the game that reads
  `MapData.IsWarpRequested`, and it reads it only to close the menu; the app's path does not set it. The inventory
  has no such step at all, so it would certainly not close itself.

**The lead for the signal.** `app/loadingfade.py` already solves "is this UI screen showing?" for the loading
screen, and not through the screen-manager array the rest of this work uses: it looks the screen up by its id hash
in the UI manager's own table (`MGR_LOOKUP`, `MGR_TABLE`), where an entry exists only while the screen is there, and
reads its state byte at +0x16E (1 opening, 2 open, 3 closing, 0 closed). Those are different objects from the
array's -- which is why nothing in the array's first 0x600 bytes moved. Doing the same for the map and pause-menu
screens is what a refusal should key on.

**The other way round** is worth weighing when that is built: the app could set `MapData.IsWarpRequested` as well,
which is exactly what makes the game's own map close itself, and its travel would then behave as the map's does
rather than being refused. That is one more field write into the game, so it is measured before it is trusted, not
assumed.

### Telling an open menu apart, and what closing it would take (2026-12-01)
**The signal is the UI manager's own screen table**, the one `app/loadingfade.py` already reads -- not the screen
manager's array, where every screen is resident all the time. Each entry has a state byte at +0x16E (0 closed, 1
opening, 2 open, 3 closing). Driven with `spike/gamectl.py` and diffed:

      the map open (M)           0x6735fef9, 0xb35060d5, 0x257932c8 turn on
      the pause menu open (Tab)  0x6735fef9, 0xef4dd7ae, 0xf97ab744, 0x2d814bfa turn on

`0x6735fef9` is in both, so it is the "a menu is up" reading, and the others tell the tabs apart. (M does not open a
map of its own: it opens the pause menu on its Map tab, which the screenshot's own tab bar shows. So the map and the
inventory are one menu, which is what makes the player's rule -- close the map, refuse the inventory -- a question
of which tab.) These ids were read live on this build. [2026-12-24: each is the murmur3 hash of the screen's layout,
`PauseMenuBG_00`, `AppMenuBG_00` and so on, the same in 1.2.1, 1.1.0 and 1.0.0: "Travel on game 1.2.1, 1.1.0 and 1.0.0".]

**Setting `MapData.IsWarpRequested` does not close the map.** [2026-12-07: alone, and as far as measured; see "Closing the map the way the game does".] It is a real GameData Bool (hash 1140507180,
`SaveFileIndex` -1, so it is never written to a save) and the app can write it as it writes any field. Written with
the map open and nothing else happening, the menu stayed in state 2 for the three seconds it was watched. That fits
what the handler does: the game sets the flag *after* it has queued the scene change, so the map module reads it as
"the warp now under way is mine", not as "close yourself". Closing the map the way the game does therefore means
queueing the travel first and setting the flag straight after, in that order -- which is still untested.

**Not settled, and it stopped the test: the game took no more key presses.** After the window had been raised by
`SetForegroundWindow` (which `fasttravel.wake` does), the game went on drawing at 144 fps with its window in front,
but `gamectl` taps -- A, B, M, Tab -- changed nothing, where M had opened the map a few minutes earlier. So either
the raise leaves the window foreground without the activation the game's input needs, or something else changed.
That matters beyond this test: if a travel driven from the app leaves the game drawing but not taking input, the
player has to click it themselves anyway, and `wake` would be doing half a job. It needs the player to say whether
the game responds to them after an app-driven travel.

### Withdrawn: the app must not bring the game forward (2026-12-01)
[2026-12-07: the cause was not the bring-forward; it is built again, from the foreground process only. See "The game
brought forward when Travel is pressed".]
The section "The app brings the game forward itself" is wrong and the code it describes is gone. Raising the game's window with a bare
`SetForegroundWindow` **wedged the player's game**: it went on drawing at 144 fps with its window in front and then
took no input at all, not a key and not a button, and had to be closed and started again. The 0.4 s measurement
that section quotes was real -- the game did start drawing again -- which is exactly what made it look like it had
worked. Drawing was the only thing checked.

Why: Windows only lets a process set the foreground when it has just had input, and otherwise raises the window
without activating it. `spike/gamectl.py front` does it the documented way -- an Alt tap first so the change is
allowed, then `ShowWindow`, then `SetForegroundWindow`, then a check that it really is in front -- and that had
worked earlier in the same session, which is what made the bare call look sufficient.

The app does not do it either way now. `fasttravel.ready` only asks whether the game is drawing, and a travel into
a paused game is refused with what the player can do about it: click the game, or set `assume_focus = 1` in its
totk.ini so it keeps running behind other windows. Injecting an Alt tap into someone's session to save them a
click is not a trade worth making when getting it wrong costs them their game, and nothing the app offers should be
able to wedge the thing it is reading.

**The menu reading, checked (2026-12-01).** On a game started again after the one that was wedged, all six screen
ids resolve to the same places in the UI manager's table as when they were measured (indices 35, 37, 49, 54, 57,
83), each with a screen object and a state byte reading 0 with nothing open. So the ids are the game's own and
stable across runs, not addresses. Three attempts to catch a menu open on the running game found none, so what a
live read cannot show -- the answer when a state byte says 1, 2 or 3 -- is checked on a made-up UI manager in
`spike/test_fasttravel.py` instead, and trusted by planting two bugs in it: counting only state 2 as open, and
preferring the frame over the tab (which would say "a menu" where it should say "the map").

### Audit of 2026-12-02 (everything route A built, checked end to end)
At the player's request, the whole of this session's work was audited: two independent reviews -- one of the shipped
code, one of the tests and of this record -- and measurements of the running game, reads only except where said.
Fixed in commit b06f56b and the ones after it.

**Safety: checks that let a travel or an offer through when they could not tell.**
- *Another recomp could be driven.* `builds.is_base` matches the build id, and UltraTears runs game 1.4.3 with its
  globals at the same addresses (PLANNED.md), so it said yes there; `_open` also fell back to any game program
  running. A different recomp has a lift of its own, and nobody has checked that the stub and the travel call are
  function starts of it. `fasttravel._official` now requires the main recomp's own totk.exe with its installer
  beside it -- the rule `health.is_official` uses -- and the fallback is gone. (Since 2026-12-24 the program that runs is
  asked itself whether it has them, `_lacks`, whatever its name, and `_official` is gone: "Travel on other recomps, and on
  other versions".)
- *The server trusted the page.* "Only a shrine or lightroot the save says is done" lived in `card.js` alone; any
  page holding the server's key could send any of the tables' hundreds of start positions, minigames and story
  events included. `livedata.travel_to` now takes only `DungeonNNN` and `CheckPointNNN` keys and checks the marker's
  own done test against the live game data (`_unlocked`), refusing when it cannot tell.
- *Unreadable meant "go".* An unreadable loading screen, warp, map name or menu state let a travel through, and
  `menu_open` answered "nothing open" both when it saw none and when it could not see -- the first 0.6 s after the
  app attaches (measured), before the UI manager is found. Each now refuses; `menu_open` says `UNREAD`. A mutex that
  cannot be created is no longer taken as got.
- *Recovery could unwind a live travel.* `recover()`, called from `server.warm_live`, took neither the process lock
  nor the mutex, so a second copy of the app starting up mid-travel would have taken the setup out from under it.
  It now holds both (`_turn`). It also repairs the app's own words left pointing at an older screen after a save is
  loaded over a crash, and never touches a value that is not one the app writes.
- *The unwind could be skipped.* A read failing in the last look after the disarm skipped `_unwind`, leaving the
  vtable swapped. The unwind now runs whatever that read does; the copy carries the real words before the vtable
  and the two zero words after its last slot (23 words, ending at +0x147).

**Measured, and the record was wrong.**
- *The thread priority was never raised.* `SetThreadPriority(GetCurrentThread(), 2)` failed with error 6 (invalid
  handle) because ctypes passed the 64-bit pseudo-handle as a 32-bit int, and `GetThreadPriority` read back
  0x7FFFFFFF, its error value. Nothing checked either. Every clean run was therefore made with the collector off and
  the switch interval cut, and nothing else. The calls now carry real argument types on an instance of kernel32 of
  their own, and the lift is read back (verified: 0, then 2 inside the window, then 0); it ships **off**
  (`fasttravel.RAISE`), because what ships must be what was measured, until a back-to-back comparison shows it
  narrows the disarm's worst case. Two attempts at that comparison found the game paused behind another window.
- *The numbers quoted for the travel came from other code.* `spike/travel_load.py` ran the probe's own loop, with
  an unwind in the order `_unwind`'s docstring calls able to branch to address 0, and the 200 clean arms were made
  before the unwind was fixed. `fasttravel._armed` is now the one arm/watch/disarm core, and the shipped travel, the
  canary and the gate 6 command all go through it. Measured again through it, inside a real server with live
  readings going: **200 of 200 arms fired, none twice; the call landed 0.1 to 61.4 ms after arming; the disarm
  0.05 to 5.98 ms after the call was seen** (this includes the canary's own extra write, so the travel's is
  shorter); the control fired a further call, as it must.
- *The margin is thinner than written.* This game runs at 88 frames a second while being watched (median frame
  11.1 ms, 5th percentile 10.1 ms, measured from the per-frame list's counter) and at up to 144 with the map up, a
  frame of 6.9 ms. The worst disarm, 6.0 ms, is therefore within one frame but not by much at the highest rate,
  where "a margin of over two hundred" (gate 5) is simply false. A second call needs the disarm to miss a whole
  frame; none did in 200, which bounds the rate below about 1.5% at this load, not at zero. What a second request
  for the same place would do is NOT known: it has never been observed, and "one more travel, not a crash" earlier
  in this record was an inference.
- *The status check held the live lock 8.8 ms a second*, 8.3 of it a Windows process snapshot to find a game the
  app was already attached to; it runs inside `live_sample`'s `with LIVE_LOCK:`. It now borrows livegame's process:
  **0.072 ms** median. `Game.on_list` looks for 3 ms at most when the screen is not listed, not 50.
- *A detail of the hook's proof.* "All 26 calls that take the page as x0 are the static-guard pair" was wrong: 22
  are; the other four are two import thunks with x0 at +0xdc8, a hash lookup at +0xde8 that stores nothing, and a
  constructor storing at +0xdf8 and +0xe00. None reaches +0xe0 or +0xe8, so the conclusion stands.
  `spike/travel_audit.py hook` now re-runs the caller classification and the page's store scan; until this audit
  both were scratch scripts that could not be re-run.

**The player's side.**
- Every exit of `travel_to` goes through `_answer`: the player gets plain words (`PLAIN`, with a fallback), and the
  reason code, the game's pid and any detail are kept for the report and written to the log. Before, the early
  refusals reached the card in the app's own words and none of them was recorded; the menu ones were dead code.
- Attempts survive the game being restarted; an earlier version wiped them as the game went away, losing exactly
  the attempts that led to a crash.
- One refusal no longer hides the Travel button for a minute (the row stays "ok" while Travel is on offer), the
  card keeps its message across a re-render, and no longer adds a second full stop.
- *With this recomp's `assume_focus = 0`, Travel from the app's own window cannot work*: clicking the app pauses
  the game, and the app will not bring it forward (that wedged it once). The paused-game refusal now says so
  instead of advising the player to "press Travel again", which could never have worked.

**Tests.** `spike/test_fasttravel.py` was rebuilt from the measured layout written out in the test, not from the
module's constants, and checks the order of the writes (the copy's contents, harmless target before the swap,
argument before the swap, name before arming, one arm, the disarm next, the vtable back before either word is
zeroed and only after the settle), recovery's order and what it must not touch, the program check, every refusal of
`travel_to` with its words and its record, the menu states and `tight()`'s restore. 21 bugs were planted, one per
safety property; each fails it. One first got through -- an earlier `tight()` in the same run had broken the
baseline it was compared against -- and the check now sets its own. `spike/test_travelscan.py` judges each shape
itself instead of comparing the scan with its own expectations, so a flipped expectation no longer passes.

**Still not covered.** Events, cutscenes and dialogue are not detected: the game never offers Travel during them,
and the app has no reading that says one is running. Closing the game's map the way the game does (queue first,
then `MapData.IsWarpRequested`) is not built. [Built and watched 2026-12-07: "Closing the map the way the game does".] The priority lift is unmeasured on the shipped core. The integrated
path -- the card, the server, `fasttravel.go` as it is now -- has not made a live travel since these fixes, and
PLANNED.md gates 1.3.0 on one supervised run of it.

### Closing the map the way the game does, and a travel that waits for a paused game (2026-12-07)
The player asked for both: Travel with the game's map open should close it as the game's own Travel does (the
inventory still refused), and Travel should work with `assume_focus = 0` as well as with 1. The recomp had been updated
to 0.5.2 two days before (its `VERSION` file `0.5.2+a08476d1`; `TotK-Setup.exe` and a fresh `totk.ini` dated
2026-12-05, whose own comment now gives `assume_focus = 1` -- the game runs on behind other windows -- as the default;
`totk.exe` 280,270,848 bytes, dated 2026-11-01, sha256 657aa4df...7c). On 0.5.2 (the same session, the game running): the
read-only gate passes; the canary fired 20 of 20 with the map closed and 10 of 10 with it open, never twice, the
disarm 0.02 to 0.16 ms after the hit -- so the per-frame call the route borrows runs while the map is up.

**What the game's map Travel does after queueing** (main+0x215be44..+0x215be94, read again offline): it calls
`main+0x1fd1700(helper, &name)`, then looks up the struct `MapData` (hash 0xa642eddc) and sets its member
`IsWarpRequested` (0x0c1cb149) to 1 through `main+0x923d20`, then clears the byte at +0xcae of its own object. That
setter does not store the value: it puts the write on a list the GameData manager applies later (an atomic
increment at manager +0xa0), so the end value is what a direct write gives, a frame later. The byte at +0xcae, read in
the object's per-frame update (main+0x917f4c), gates the map's cursor and zoom work while the screen is not closing;
it is set to 1 at main+0x84f604. Clearing it stops the map responding while it closes. Not written by the app until
the recording below says it matters.

**What `Sequence/Map.module.ainb` does with the flag** (`spike/ainb_read.py`, which reads the graph from the game's
files; the layout in its docstring was worked out from this file alone). Each frame while the map is up, node 98 runs
two children together; one of them, a Bool selector (n12) on `MapData.IsOpenMessageDialog`, does nothing while a
dialog is up and otherwise goes to a Bool selector (n36) on `MapData.IsWarpRequested`. Its True branch (n119 -> n29)
is the close: the menu category set, the map's update switched off, the screens closed with the pause menu's
background (`PlusMinusPauseOff.module`). Once closed, a selector on the same flag (n120 -> n121) leaves the pause
without an event (`ChangeGamePauseWithoutEvent.module`), waits for `SeqQueryIsPlayingMainEvent` -- the warp-out
event -- and only then sets the flag back (n37). So the game clears it itself, after the warp has begun.

**Why the flag alone did not close the map (2026-12-02).** [2026-12-07: the guess below about a dialog edge is
wrong -- see "What the game's own Travel does, recorded" just after; kept as it was written.] That test was sound: it ran at 01:19, right after key
presses had opened and closed the map (01:18), and the game took no input only from about 01:25, after a script of
mine had looped on key presses. With the flag set and no dialog up, the map stayed open for three seconds. The likely
reading is that the selectors choose a branch when they are entered, not every frame: in the game the flag is set
while the "Travel here?" dialog is up, and the map goes down the warp branch when the dialog closes and n36 is
entered again. If so, the app must give the graph that same edge -- the dialog flag up for a frame, then down, with
the warp flag set -- and not only the flag. That is NOT measured: `spike/maprecord.py` (reads only) records a travel
the player makes from the game's own map, every change of both flags, every menu screen's state, the travel helper
being filled and Link starting to warp, by the game's frame counter, and the app's close is written to repeat what it
shows.

What must hold, whatever the sequence turns out to be: the map tab's screens open (state 2) and every other tab's
closed, `IsOpenMessageDialog` readable and false, the flag written only after the travel is seen to go through and
the map seen still open just before; a flag left set with no travel would close the next map the player opens and
leave the pause waiting for an event that never comes. `SeqQueryIsPlayingMainEvent`, the game's own "an event is
playing" query, is also the lead for refusing during cutscenes and dialogue.

**The waiting travel** (`livedata._wait_for_game`; built and checked 2026-12-07, run on the game the same day: see
"The game brought forward when Travel is pressed" below). A travel
asked for while the game is not drawing is no longer refused: the server keeps one waiting travel, looks every
quarter of a second whether the game draws (`fasttravel.Game.drawing`, the same look the travel itself makes) on a
thread of its own, never under the live lock, and once it draws -- the player has clicked the game -- asks for the
travel again from the start,
so a menu opened or a load begun meanwhile refuses it as at first. It ends by itself after a minute (`WAIT_FOR`, the
player's time to switch windows, not a measurement), on Cancel, or when a newer request comes. The last look
and the commitment to travel are one step under the wait's lock: a cancel or a request before it ends the wait, and
after it a cancel is answered "too late" and a new request is refused while that travel runs, so one press never
travels twice and a cancel the player saw accepted never travels (a review found the gap between the two,
2026-12-07). A read that fails while waiting ends the wait with the error kept for the report; it does not travel. The card shows the
seconds left and Cancel in place of Travel (`card.js waitForGame`). Every outcome is in the report. Checked by
`spike/test_fasttravel.py` (waiting: planted bugs, each caught) and `spike/test_travelwait.js` (five).
[Corrected the same day: the first version compared `Game.frames()` -- the per-frame list's hand-out counter at +0x68
-- read a quarter of a second apart. The recording below showed that counter equal at every one of its reads, game
running or not: it counts within a frame and starts again at the next, so only reads in quick succession see it move,
which is why `drawing()` spins. That wait would have run out every time. The test's made-up game counted every read,
which is how the mistake passed; its counter now behaves as the game's, and the old comparison fails nine checks.]
The recomp's own `totk.ini` warns that a load interrupted by the window losing focus can stop for good, so the card
asks the player to stay in the game until Link arrives.

**What the game's own Travel does, recorded** (2026-12-07, `spike/maprecord.py`, reads only; the player travelled
from the game's own map while it ran). The first recording read the flags by name, a lookup per read, and was too
slow to see `IsWarpRequested` set at all. The second reads both flags at their own addresses (`GameData.address`,
both bytes of each) about every millisecond, with the menu screens' state bytes. In ms from the travel being queued,
the map open before it (the menu's frame and both map screens at 2, every other screen at 0, both flags 0/0):

      -121  0x2D814BFA to 2: the "Travel here?" dialog (so that "inventory" id is also the map's dialog layer)
         0  the travel helper filled: the travel queued
        +1  IsWarpRequested 1/0 -- its first byte 1, the byte after it still 0
       +10  Link warping
       +16  0x2D814BFA to 0: the dialog closed
       +17  IsWarpRequested 0/0: the game cleared it, one frame after setting it
       +43  0x257932C8 to 0, the frame and 0xB35060D5 to 3 (closing)
       +58  all closed

`IsOpenMessageDialog` stayed 0 throughout, the dialog showing or not: the guess above, that the map's graph needs the
dialog flag to rise and fall, is wrong. What the 2026-12-02 test did differently was to write both bytes (1/1), with
no travel queued first. The game's setter leaves 1/0, and the byte after the value is not a plain copy that follows it
within the frame (gamedata.get answers None while the two differ, "caught between the two writes", which is right for
the fields it reads and is why this flag is read at its address here).

**The app's close, the game's way** (watched 2026-12-07). With the map open on its own the app travelled (route A,
`fasttravel.go`) and then wrote the flag's first byte alone, 1 -- the state the game's setter leaves. The game did the
rest exactly as for its own Travel: Link warping 7 ms after the write, the flag 0/0 at 16 ms, the map's screens
closing at 54 ms and closed at 71 ms. Link arrived and the player found the controls working; the byte at +0xcae of
the map's object (which the game's handler also clears) was not written. The same through the app's real path, a test
server's `/api/travel` with the map open: `"map": "closed"`, Link at Kyononis Shrine, controls working. A travel with
the map closed the same day (Gasas Shrine) went through in 12 ms. Which of the two differences mattered (the order or
the second byte) was not separated: the app does what the game does, both.

As built (`livedata.map_close_plan`, `fasttravel._close_map`): everything is found under the live lock before the
travel -- the screens' objects, both flags' addresses, both flags 0/0 -- so that nothing between the travel and the
write waits for that lock; the map with its dialog layer up, an inventory screen up, or a map screen opening or closing
is refused with its own words (the report keeps which reading refused it: the dialog's layer and the dialog flag are
two different signs). After the travel has gone the same state is read again through the travel's own handle and the
byte written; the app waits up to `MAP_CLEAR` (1.5 s, a bound, not a calibration: the game takes 16 ms) for the game
to clear the flag and the map to start closing, and puts the flag back to 0 itself if the game never took it, since a
flag left set would close the next map the player opened. The write comes once the travel's setup is put back, about
0.1 s after the game took the call, where the game's own is within a millisecond; the watched runs were made so.
Every outcome is the answer's `map` and goes into the report and the log. Once, the gate refused a travel as "a
dialog is open on the map" a few seconds after the player opened the map, and passed on the same map moments later;
which sign fired was not kept then (it is now).

**Travels never reached the log** (found the same day): `health.note_travel` and the start's repair of a setup left
behind called `applog.note` with the text alone, but it takes an error to write the traceback of; the call raised and
was swallowed. The report kept every attempt (its own list), the log none. They print now, as the log's other lines do.

### The game brought forward when Travel is pressed (2026-12-07, the player asked)
With `assume_focus = 0` the waiting travel worked as built on its first real run once the game drew during the wait
(16:44:23, the call taken in 16 ms): the player pressed Travel in the app, clicked the game, and Link travelled. The
player had expected the app to hand the game the front itself, which is what the withdrawn section of 2026-12-01 had
tried. The input loss then was not the bring-forward: the game took no input from about 01:25, after a research
script of mine had looped on key presses, and the bare `SetForegroundWindow` was made from a process that was not in
front, which Windows does not allow to activate another window (the section's own "Why").

Measured first, supervised: `spike/bringforward.py` opens a small Tk window without taking the focus (SW_SHOWNOACTIVATE)
whose one button calls `SetForegroundWindow` on the game's window and logs the answer. The player clicked it with the
game paused behind it: the call returned 1, the game was drawing 5 ms later, and every key the player then pressed
worked normally. The rule Windows applies is that the process owning the foreground window may hand it on; a button
pressed in that process's own window is exactly that case.

As built (`fasttravel.bring_forward`): only when the window in front belongs to the app's own process (the app window
runs the server in the same process, `totknotes.py`), only the game's visible top-level window with no owner, and
never in a loop; any other case says why and the card asks the player to click the game, as before (a browser tab is
another process, so there the card still asks). `livedata.travel_to` calls it when the game is found paused and then
waits for the game to draw exactly as the waiting travel does, every check made again; the answer's `why` is
'bringing the game forward', or the reason it was not is kept in the report's `detail`. Run on the game with the app
restarted (2026-12-07): Travel pressed on a shrine's card with the app in front and the game paused, the game came to
the front by itself and Link travelled; the player's keys worked.

**No card had shown Travel since 2026-12-01.** `web/card.js` asked `state.live.travel`, but `state.live` is Link's
position alone (`applyLive` keeps `res.pos` there); the reading's `travel` was never kept anywhere. The card's checks
had set `state.live = {travel: true}` themselves, so they passed. Every travel through the app until then had been
made through `/api/travel` directly. The flag is now `state.canTravel`, set from each reading by `main.js noteTravel`
(also false when the game is not running or the stream drops), and `spike/test_card.js` feeds `noteTravel` readings
shaped as the server sends them and checks that `applyLive` calls it before it can return; reverting either half
fails it.

### Travel on every icon the game's map travels to (2026-12-07, the player asked)
The player found the Skyview Towers had no Travel and asked for it on every icon the game's map can travel to. The
game's own travel points are its placed warp points (`DgnObj_WarpPoint_*` and the like in MainField and MinusField:
302, 300 distinct, since the Spirit Temple's and one Depths point are placed twice). Each was paired with the nearest
landing spot in the start-position tables (`fasttravel.starts`, the files main+0x1fd1700 looks up):

    152 shrines      StartPos_CDungeonNNN       0.21 units or less
    120 lightroots   StartPos_CheckPointNNN     0.19 or less
     15 towers       StartPos_TowerNN           0.08 or less
      5 temples      StartPos_LargeDungeon*     0.1 or less (Fire, Water, Wind, Thunder, Soul)
      8 others       none of that form          the Hateno Ancient Tech Lab (26 units from its place), the Room of
                                                Awakening (28 from StartPos_StartIsland_WakeupAltar), the Spirit
                                                Temple's four construct depots, and two points beside Forge Constructs
                                                (the lab, the room and the Central Mine's, one of the two: see
                                                "Three by names of their own" below)

Two destinations of that form stand on no warp point: Hyrule Castle (306 units) and Tarrey Town's race (436); the
game's map travels to neither. So a travel point is exactly an icon whose key names a destination standing on a
warp point within a unit (`importer.Import.add_travel`, `TRAVEL_NEAR`): 292 on 1.4.3, nothing listed by hand (and three
by names of their own, below: 295 in all). A shrine's place label carries its key too; the icon takes it.

Each icon's test is evaluated as the done tests are, from the save and live (`SaveState.travel_open`, the progress
reply's and `/api/live/done`'s `travel`, the page's `state.travelOpen`); the card offers Travel where it holds, and the
server checks it again (`livedata._unlocked`), refusing any key with no travel icon ('that is not a place'). A temple
entrance's click opens its map and now its card over it, which holds Travel.

**What unlocks each: the game's own rule (2026-12-07, second pass; the player asked that the app follow the game's
rules exactly).** The first pass took each point's `done` (a shrine cleared, a tower launched) as the safe side. The
rule is in the map's code: the function that writes the button guide under the cursor (main+0x2155190, the
`Guide_%s` labels, all "Travel" in `LayoutMsg/AppMap_00.msbt`) switches on the icon's kind (the kind names at
main+0x372B610+0x178: 5 Cannon, 6 Dungeon, 7 LargeDungeon, 15 StartPoint, 16 Labo, 23 WarpMarker) and shows Travel
only when:

    every kind      IsGet.Obj_Warp first (main+0x3d01a0: struct IsGet, member Obj_Warp); no item text, not the
                    Travel Medallion (that is Obj_WarpDLC); every save here has it
    Cannon          IsActivateCannon.<tower> (main+0x21568e0)
    Dungeon, sub 6  DungeonState.<shrine> Open, Enter or Clear; or, while Hidden or Appear,
    (a shrine)      KeyCrystalDungeonState.<shrine> == PointAndActiveWarp (main+0x215693c; every shrine has a member)
    Dungeon, sub 8  ArrivalPointState.<lightroot> == Open (Close: none; main+0x21577b0)
    (a lightroot)
    LargeDungeon    the temple's row of the dungeon settings by its name (Water 1 ... Castle 6, main+0x2158200, the
                    rows at +0x18 + index x 0x208, main+0x406ccc): its EnableWarpFlag
    StartPoint      nothing more (main+0x2157fe0); its second record's icon exists only with
                    OpenWarpPoint_BlueprintShrine (main+0x20fa8d0)
    Labo            UpgradeOfPurahPad1_WarpPoint_StartUp (main+0x21582c4)
    WarpMarker      nothing more (main+0x2157fe0)

So a shrine the player has opened or entered offers Travel before it is cleared, which the first pass missed, and a
crystal shrine whose crystal has woken its warp offers it while still Hidden or Appear. The importer writes these
tests (`importer.Import.add_travel`, the `all` and `any` forms), and `spike/test_travelpoints.py` checks each state.

**Three by names of their own (2026-12-07).** The travel handler (main+0x215b664) sends kind 15 by the record's
index from the table main+0x371F220: `WarpPos_StartIsland_WakeupAltar` (the Room of Awakening) or
`WarpPoint_BlueprintShrine` (the Great Abandoned Central Mine), through the same main+0x1fd1700 as the start
positions; both names are in the tables (`fasttravel.starts` now takes every key), each within a unit of a warp
point. Kind 16, the Hateno lab, goes through main+0x1fd1470 with a position and rotation, the record's +0xB4 and
+0xC0; the map's data reader fills them (main+0x96f780) with the Trans and Rot of `HatenoAncientCivilLabo_WarpPos` in
`[main+0x3961B10]+0xC8`, the very table main+0x1fd1700 looks names up in first. A travel by that name therefore lands
Link on the same spot facing the same way; the one difference is that the name route keeps the name as the travel's
own, where main+0x1fd1470 leaves it blank. The importer pairs the three with their places in `OWN_TRAVEL` and stores
each point's name as `dest`, which `livedata.travel_to` sends.

**The Akkala lab, the Central Mine and Hyrule Castle (2026-12-07, the player's questions).**
- The Akkala Ancient Tech Lab is no travel point and has no icon on the game's map: kind 16 has one record, Hateno's
  (the map's code names only `HatenoLabo`, main+0x371F230), and the location table gives `AncientLabo` an area and
  no marker (category SpotSmallArtifact). The app drew a lab icon there until now (`importer.OWN_ICONS`); it is gone,
  and the place keeps its name label.
- The Great Abandoned Central Mine (`MinusField_BluePrintShrine`, SpotBigOther, only zoom-level markers) is a place
  name in the files, but the game's map draws its kind-15 record, the Room of Awakening's StartPoint part (the player
  saw the same icon at both), at the Trans of `WarpPoint_BlueprintShrine` (main+0x96f654), once
  `OpenWarpPoint_BlueprintShrine` is set (main+0x20fa8d0). The importer adds that icon on the Depths warp point
  under that landing spot (`Import.add_start_icons`, `OWN_POINTS`), shown by that flag; its card takes Travel by
  the name, as the Room's. The place's name label stays where it was.
- Hyrule Castle is never a travel point, and nothing unlocks it later. Its icon is the location table's
  `OverrideIconType` Castle, a Building icon (kind 17; its record list at the map screen's +0xAB0/+0xAB8), whose guide
  branch (main+0x215624c) shows no Travel. The kind-7 (LargeDungeon) list that does travel is built with its count
  fixed at five (main+0x3f2070): the five temples. The castle's row in the dungeon settings and its
  `StartPos_LargeDungeonHyruleCastle` (306 units from any warp point) serve its own map, not the world map's Travel.
  The shrines inside the castle are shrines and travel as every shrine does.

**Not reached.** The Travel Medallions (kind 23): the handler reads their position and rotation from the save
(`MapData.IconData.<member>[index].Pos` and `.Rot`, main+0x215bb4c) and calls main+0x1fd1470 with them; there is no
name to send, and the app's stub passes the target's address as the third argument, so a call with a rotation needs a
mechanism of its own. Of the two warp points beside Forge Constructs, the one at (-821.8, -417.8, 1940.6) is the
Central Mine's (`WarpPoint_BlueprintShrine`); the other (2945.8, -348.5, 3339.8) and the Spirit Temple's four depots
have no name in the tables within a unit and belong to no icon kind the guide offers Travel on.

What the medallions' travel reads, from the code and the GameDataList (2026-12-07): `MapData` (0xA642EDDC) member
`IconData` (0x4895B920) member 0x79C4DE59 is a struct of three arrays, one entry per medallion: `Pos` is the
Vector3Array 0x636B4637 the app already reads as `savefields.MEDALLIONS`, `Rot` is 0x91DF205D (the "turns" beside
it), and member 0x01A2D418 is the IntArray 0xC6DC3B56 (`MEDALLION_SET`, -1 where none is placed). The handler takes
the selected icon's index (the map screen's +0x30C) into those arrays, writes it to the travel helper's +0x150, and
calls main+0x1fd1470(helper, &Pos[i], &Rot[i]); then the same close of the map as every Travel (main+0x215be4c).
After the arrival, main+0x2000340 reads the helper's +0x150: while it is an index, it compares `Pos[i]` with where
the travel ended and writes the new place back if they differ, then sets +0x150 to -1. The guide sends kind 23 to the
StartPoint branch (main+0x2157fe0): Travel once `IsGet.Obj_Warp` is set, for every medallion that is on the map.

A call with a position and a rotation the stub can reach: main+0x283340c is a whole function, `if [x0+0xF8]:
x2 = x1 + 0x60; br [[x0] + 0xD8]` (w3 is set from w2, which main+0x1fd147c does not read). Entered from the stub
with x1 = the app's argument, it would call slot 27 of the screen's vtable with (screen, x1, x1 + 0x60), so a copy of
the vtable with slot 27 = main+0x1fd1470 makes the medallion's travel. Slot 27 lies 0xD8 past the vtable pointer, too
far for the screen's name buffer to hold the copy together with the position and the rotation 0x60 apart, so the
copy and the pair need memory of the app's own in the game's process. Built with the player's go-ahead: "Travel to a
Travel Medallion" below.

### Travel to a Travel Medallion (2026-12-07, the player asked)

The app's medallion travel is the game's own call, main+0x1fd1470(helper, &Pos[i], &Rot[i]), reached through the
stub and the thunk above (`fasttravel.go_medallion`):

- A page of the app's own in the game's process (`VirtualAllocEx`, 0x1000 bytes, read and write). It holds:
  - the 16 bytes `TotKNotes pose 1` at its start, which is how a setup left behind is known as the app's;
  - at +0x10, the two words before the screen's vtable;
  - at +0x20, a copy of the vtable's 19 slots, with slot 7 = the stub, slots 19 to 26 zero and slot 27 = main+0x1fd1470;
  - the medallion's `Pos` at +0x100 and its `Rot` 0x60 after it.
  The recomp's loads are plain host loads, so the game's code reads it as its own.
- Armed as every Travel, with these differences:
  - the stub's target is the thunk and its argument is the page's position;
  - the screen's vtable pointer is the page's +0x20;
  - the thunk's guard, the screen's +0xF8, is set to 1;
  - the helper's +0x150 is set to the medallion's index, as the game's handler does.
- When the call has gone through (the sentinel at +0x18 is overwritten), the vtable, the target and the argument are
  put back as for every Travel, with one more settle (0.1 s) between making the target harmless and putting the
  vtable pointer back: unlike the stub, the thunk reads the vtable pointer itself, so a frame caught between the stub
  and the thunk's load would otherwise branch through the real vtable's +0xD8, inside another class's (review,
  2026-12-07). Then the guard gets its old value (0), and the page is freed once the screen no longer points into it.
- If the call did not go through, +0x150 and the copied head get their old values back. Whether it went through is
  read once more after the unwind's settle, when no call can still be on its way, so a call that landed during the
  unwind is not undone.
- An index of the app's own left in +0x150 (the sentinel beside it) is taken out before every travel, by name or to a
  medallion, and as the app attaches: left there, the arrival step would move that medallion to wherever the next
  warp ends. One that the call itself took (the sentinel overwritten) is left alone even if no travel followed: the
  game's own handler leaves the very same state after the same call, so the app adds nothing the game's Travel
  does not, and the gate refuses a travel wherever the game would not start one.
- A setup left behind by a crash is repaired by the same rules: the page is found by its magic, through the vtable
  pointer or the argument; the index is cleared only where the sentinel shows that the app set it.
- Only a placed medallion has Travel, and only once the game's travel test passes: `IsGet.Obj_Warp`, kind 23's
  StartPoint branch, `markers.json` `medallion_travel`. Its `Pos` and `Rot` are the live arrays; a position past
  10,000 units or a turn past 7 radians is refused.

Measured on 1.4.3 (the main recomp 0.5.2), 2026-12-07:

- The canary (`spike/travel_probe.py medal`; slot 27 = main+0x281d510, a three-instruction function of the game's own
  that writes 0 through x2) fired 20 times out of 20:
  - 1.0 to 17.5 ms after arming;
  - disarmed in 0.02 to 0.06 ms;
  - never called again;
  - the control stayed silent;
  - every page was freed.
- A real travel to medallion 0, compared with the game's own Travel to it from the same save:
  - both landed Link at (4115.97, 211.44, -2692.37), its stored `Pos`, facing yaw -1.0835, its stored `Rot`;
  - in both, +0x150 was -1 afterwards (the game's own still showed 0 four seconds after the jump; the app's was back by
    then), and `Pos`, `Rot` and the placed flags were unchanged;
  - the app's call went through in 15.1 ms; a second travel, after the review's changes above, in 12.9 ms, with
    the same landing and facing (its +0x150 stayed 0 for about five seconds, as the game's own did);
  - afterwards the screen had its own vtable again, the globals and the guard read 0, and no page with the magic was
    left in the process.

### The disarm outside Python (2026-12-07)
The timing test the release was waiting for (`spike/travel_load.py 300 --priority off`, then `on`: 300 arms of the
canary each inside a real server, three threads asking it for live readings) found what it was meant to rule out:

    priority off, arming 3 s after the server started   300 of 300 fired   disarm median 0.17 ms, worst 47.24 ms   1 twice
    priority on,  the same                              300 of 300 fired   disarm median 0.19 ms, worst 68.48 ms   1 twice
    priority off, arming 60 s after it started          300 of 300 fired   disarm worst 0.64 ms                    0 twice

The lift to THREAD_PRIORITY_HIGHEST changed nothing (it stays off, `fasttravel.RAISE`). Both doubles were early in
their run, and the 60 s run had none, so the cause was in the server's first seconds. A probe in a server of its own
timed the gaps in a thread that only slept and read the clock: up to 54 ms between 0 and 9 s after it attached to the
game, while `places.Places._find` (about 6 s) and `livestamps.LiveMarks._search` (4 to 7 s) ran; up to 70 ms while a
page loaded its 577 files; none at all over 180 s of steady streaming. Those searches spend their time in long calls
into C that hold Python's lock throughout, and `sys.setswitchinterval` cannot take it from a thread inside one: the
disarm, ready to run, waited for the lock, and the game called the armed target again meanwhile.

So the arm, the watch and the disarm left Python. `tools/armwatch/armwatch.c` (built with the recomp's own clang into
`app/armwatch.dll`) does all three in one call, `arm_watch`, which ctypes makes with the lock let go; it disarms
whatever happened before, and says which write or read failed. `fasttravel._arm_native` is the only way a real game
is armed, and a real game without the DLL is refused (`check`). The checks' made-up games go through the Python loop
they always used (`_arm_python`), since they live in this process and are read through their own `read()`.

The same first seconds also broke the look at whether the game is drawing (`Game.drawing`, 80 ms watching the
per-frame counter, which moves only during a short part of each frame): held up past its whole window, it answered
"paused" about a game that was drawing, 9 times in 63 asks over a server's first 15 s. Counting only the time it
spent looking brought that to 4 and 2 of 57, not to none: under that load every read waited for the lock, the reads
came out milliseconds apart and fell between the counter's moves. So that look is the DLL's too (`watch_change`, one
continuous spin), and the same probe then gave 0 of 136. A Travel pressed in the app's first seconds would otherwise
have been refused with "the game paused again".

Measured on 1.4.3 (the main recomp 0.5.2) after the change, the game in front:

- `travel_load.py 300 --settle 3` (arming from 3.6 s after the server started, inside its searches): 300 of 300
  fired, 0 to 18.8 ms after arming, disarmed 0.01 to 0.06 ms after the call (median 0.04), 0 called twice; the
  control, held armed a third of a second after the repoint, was called again, as it must be.
- `travel_probe.py medal` (the medallion's path, through the app's page): 20 of 20, disarmed in 0.01 to 0.04 ms, 0
  called twice, the control called again; the gate passed afterwards and nothing was left in the game.
- A real travel by name to the Spirit Temple (`fasttravel.go`): through in 6.7 ms, Link at (1402.62, -491.8,
  3214.56) as after the game's own Travel, the screen's own vtable back and both borrowed words 0.

`spike/test_armwatch.py` runs the DLL against a real second process that counts every call made while armed, and
makes the case it exists for: another thread holding the lock (a sort of three million numbers, about 0.7 s) when
the call comes is one call through the DLL and many through the Python loop. Ten bugs planted in the C source and
seven in the Python side each failed a check, but for one that behaves as the original (watch_change's first read
unchecked: its loop's own read fails the same way).

The review of the change (2026-12-07): the DLL must be committed, as `astc.dll` is (the GitHub build compiles neither);
a check that matched three of the error messages by the word "arm" let a dropped arm check through (now exact); a DLL
that is there but will not load now leaves its own reason in the log, not only "missing"; the refusal got the
player's words in `livedata.PLAIN`; a watch size other than 4 or 8 has its own error (-5).

### Travel from inside a shrine (2026-12-24, the player asked)
Until 1.4.1 the app refused a travel while Link was inside a shrine: a precaution of the first version (2026-12-01) that nobody
had tried. The player tried it on the game's own map, which travels from there as from anywhere, and the game's code and files
say the same. The rule for offering Travel asks about the icon alone ("What unlocks each", above). The Travel handler
(main+0x215b664 to 0x215be94) has no branch for where Link is and calls the same `1fd1700` as the app, which itself queues the
name of the map to come (`NextBanc`) with the place and the turn. And none of the 152 shrines' own settings
(`Scene/Component/SmallDungeonParam`, over the one `SmallDungeonBase`) says anything of travelling. So `livedata.travel_to` takes a
travel asked for on `MainField`, `MinusField` and any `DungeonNNN` (`TRAVEL_FROM`); the title screen's map and the opening's
are what it still refuses.

Checked on the running game (0.5.4, by itself with `spike/gamerun.py`):
- Out of Kyononis Shrine to its own gate, once by the app (through in 16 ms) and once from the game's own map: the same place
  (-205.98, 126.58, -451.93), Link's facing and the camera's the same to the last digit read, the same pictures on the way (the
  blue strands, the loading screen). After the app's, Link walked straight back in.
- Into Kamizun Shrine ("Proving Grounds: Beginner") and from inside it to Kyononis Shrine, both by the app: the game's quick
  saves before and after differ in 36 of 576,964 words: places and directions, clocks, counters and one flag of a talk. What he
  carries is the same.
- Not seen by the app: a Proving Grounds shrine not done yet, which takes his things at the door. Every save on this PC has all 152
  done, and a done one leaves him his things. The player knows it from the game (2026-12-24): it gives them back on a travel exactly
  as when he walks out. That comes after the request, which is the game's own either way.

For a test that goes into a shrine: a travel to it puts Link 1.94 to 1.97 m in front of the gate with his back to it, never more
than 0.08 m to the side (all 152, from the start-position table's Trans and Rot and the shrines' places). The gate is walked
into and asks for no button, so the stick straight back for 2.2 s takes him in (the player's tip).

### Travel on other recomps, and on other versions (2026-12-24, the player asked)
Until then only valentderah's recomp was offered it, by its name and its folder: nobody had looked into another ("Audit of
2026-12-02"). The player asked that a recomp being experimental should not cost it the feature. Two questions decide it, and neither is
the recomp's name.

**Can this program be handed the game's functions?** It can if they are in its own table of lifted functions, so it is asked
(`fasttravel._lacking`), at the address its main program sits at: all five must stand in one run of rising addresses, which such a table is (228,250
of them in both programs here, all five in each once; found in 9 and 8 ms). UltraTears 0.4.0 runs game 1.4.3 with main at 0x800000000 and has all
five. Its source agrees: `rt_dispatch` (`src/runtime/dispatch.c`) looks an address up in the sorted table and stops the game at one that
is not there, as valentderah's does; and it reads the game's memory with plain loads (`LD64`, `cpu.h`), so the game's code sees the page the app
allocates for a medallion. A program that keeps the game's memory in a window of its own addresses (SkyboundTOTK, `memprobe.GuestProc`)
is refused before that: the game's addresses are not the program's there, and such a page would be out of the game's sight. Of a recomp nobody has
tried yet this much can be told before a travel, and no more: that it has the functions. Whether its game sees a page the app allocates (only a
travel to a medallion needs one) shows when the first such travel is made.

Checked on UltraTears by itself, without a window or a sound, on a copy of its saves (`spike/gamerun.py` with its folder), pressed on the app's own
page: to a shrine (Link stood at its gate 20 s after the press, loading included), from inside that shrine to a Travel Medallion (on it to
the hundredth of a unit), and with the game's map open, which closed as after the game's own Travel. The app's three requests went through in 9,
16 and 16 ms. Every other row of its status list was confirmed or read there too.

**Are the two borrowed words free in this version of the game?** They are in 1.4.3 alone, of the four versions looked into. They are the
memory hooks of the game's menu library (NintendoWare Ui2d: a function that frees, and what is handed to it). 1.4.3 reads them and never writes
them ("The sequence, hardened before any write"). 1.2.1, 1.1.0 and 1.0.0 do write them: the library's start (1.2.1 main+0xe4ed30, 1.1.0
main+0xe49d70, 1.0.0 main+0xe1afd0) sets all three (allocate, free, context), and the game calls it with its own before it takes a menu's layout
down or builds one, and with zeros after (1.2.1 main+0x107f714, 1.1.0 main+0x108fd0c, which 57 places call in each). A travel's loading screen is itself such a layout. A word of the
app's there would be overwritten in the middle, or the app's own clean-up would leave the game calling address 0. That the words read 0
between two menus, which the app's check would see, says nothing. So this way is 1.4.3's alone, and those versions have one of their
own, built the same day (the next section).

All else a travel needs was found in all three, by matching 1.4.3's code (eight instructions at a time, addresses masked). The screen is 0x20 in
all four, its manager's and its own fields are at the same offsets (+0x1e8, +0x50, +0x58; +0x18, +0x40, the medallion's index +0x150).

| | 1.4.3 | 1.2.1 | 1.1.0 | 1.0.0 |
|:--|:--|:--|:--|:--|
| the travel by name (helper, &name) | 0x1fd1700 | 0x198ce64 | 0x199c644 | 0x19437fc |
| the travel to a pose (helper, &pos, &rot) | 0x1fd1470 | 0x198ca5c | 0x199c23c | 0x1943438 |
| the map's own Travel handler | 0x215b0c8 | 0x1afaec0 | 0x1b09f40 | 0x1aac818 |
| the screen's vtable, its slot 7 (a bare `ret`) | 0x36d8f38, 0x1fd146c | 0x4391788, 0x2807760 | 0x43944c8, 0x280dde8 | 0x42c5ef8, 0x27a3e74 |
| the UI manager's global (through the loader's table) | 0x395dc70 | 0x462e180 | 0x4630a68 | 0x4557a20 |
| the per-frame lists' global (through the table), the long one's count | 0x396a928, +0x67 | 0x46398a8, +0x67 | 0x463c168, +0x66 | 0x4563018, +0x66 |
| the sequence manager's global (through the table) | 0x395dff8 | 0x462e3e8 | 0x4630cd8 | 0x4557b30 |
| the start positions' global (through the table) | 0x3961b10 | 0x4631658 | 0x4633f50 | 0x455adf0 |
| the thunk to a pose: the word it tests, its slot | 0x283340c, +0xf8, 27 | 0x2a3f120, +0x100, 26 | 0x2a44e00, +0x100, 26 | 0x29ccacc, +0x100, 26 |
| the stub over the two words | 0x609848 | 0xfa4f94 | 0xfd3948 | 0xfac850 |

No other function start of 1.2.1 and 1.0.0 will do as the stub does: `spike/travel_forwarder.py`'s search over all of them (247,000 and 243,000; a
word the loader fills counted as the address it holds) finds, besides it, five in each that hand over a target and an argument of the app's.
Three go through an object of the game's own. The other two take theirs from the screen's own words, and then take down what lies beside
those, where the screen has its name: the nearest (1.2.1 main+0xf6a8fc, 1.0.0 main+0x86d450) calls through +0xb0 with +0xa8 and even clears that
after its one call, but goes on to free what is at +0x40, +0x60 and +0x80. Two functions in a row do: the next section.

### Travel on game 1.2.1, 1.1.0 and 1.0.0 (2026-12-24, the player asked)
These versions write the two words the way above goes through, so theirs is another one: two functions of the game's own in a row, fed from a
page of data the app allocates in the game's process. As before no code of the game's is changed and none of the app's runs in it. The app
writes data, and every function pointer in that data is the start of one of the game's own functions, which its recomp has lifted.

**The search**, in 1.2.1 and 1.0.0 (1.1.0 came after it: below). No single function will do (the section above). For two in a row every function start of both versions was followed along all its
paths, stepping into direct calls: once entered as the screen's empty slot 7 is (x0 = the screen), once as a method of an object of the
app's own. The app's to fill were the free tail of the screen's name buffer and whatever a word of the app's points at; written down was
each call made through a register, with its target, its arguments, and what the path writes. Entered with the screen, 228 functions of 1.2.1
and 229 of 1.0.0 make one call through an object of the app's and read nothing of the game's. In each version 11 of those then put 0 over the
very word they took the object from, once the call has come back, and write nothing else: one call, ended by the game itself, which is what
a travel wants. One of the 11 hands the screen on as well, and its word, +0x90, is past any name. It gives the screen as the second argument
though, where the travel call wants it first, so a second function has to put them in order: 170 functions of 1.2.1 hand on two words of an
object of the app's, and the one used calls through a slot past the 19 real ones of the screen's vtable, so that the object it hands on can be
the screen itself. Both are the same bytes in the three versions, each there once (`fasttravel.FIRST_WORDS`, `SECOND_WORDS`):

    first   1.2.1 main+0x2a8ee64, 1.1.0 main+0x2a951b8,     second   1.2.1 main+0x21ce614, 1.1.0 main+0x21d8974,
            1.0.0 main+0x2a1c68c                                     1.0.0 main+0x21598d4
            x0 = [screen + 0x90]; if it is 0, return                 x0 = [object + 8]; x1 = [object + 0x10]
            call [[x0] + 0x20]                                       branch to [[x0] + 0xe0]
            [screen + 0x90] = 0; return

(1.4.3 has the second, at main+0x27d07e4, and no copy of the first.)

**What the app writes** (`fasttravel._paired`), in this order:
1. Its page, whole, and reads it back: a magic; a copy of the screen's vtable whose slot 7 is the first function and whose slot 28 (+0xe0, past
   the real ones) is the travel call; an object of three words, a vtable pointer, the screen and the argument, with a small vtable whose slot
   4 (+0x20) is the second function; a medallion's position and rotation; and what the screen held before.
2. The screen's vtable pointer, to the copy. From the next frame on the first function runs, finds 0 at +0x90 and returns, as the bare
   `ret` did.
3. The sentinel in the helper's first word (+0x18), which the travel call overwrites, and the name.
4. The trigger: the object's address at +0x90, one aligned 8-byte write. The game's next frame makes the call and clears the trigger itself.

So nothing of the app's has to be on time. 1.4.3's stub calls again every frame until the app disarms it, which took `armwatch.dll`; here a
thread held up for a second changes nothing, and an app that dies leaves the game with one travel at the most.

**Why those words are free.** The screen's name buffer is +0x4c to +0x14b. Whatever else has to do with the screen touches it as text alone,
and only a name of 68 letters would reach +0x90: the longest of the game's 538 start positions has 45
(`StartPos_GerudoCanyon_ColdEnduranceComparison`). The travel call also puts a 0 at +0x14b, past what the app uses. In 1.2.1 and 1.0.0 the
whole buffer read 0 in the world before a first travel, and nothing but the name after one.

**A medallion** goes by its position, as on 1.4.3, through these versions' own thunk (the table above): slot 28 is the thunk, slot 26 the travel
by a position, and the word the thunk tests is +0x100, 1 while the app needs it.

**Taking it out** (`fasttravel._unpair`). When the game has cleared the trigger the call has returned, and everything can go back at once; the
page is given back once the game has begun three new frames, as a worker may have loaded the vtable pointer and not yet the slot. When it has
not (no call within half a second), the app clears the trigger and then waits for new frames too: a frame may stand between the two functions,
whose second reads the screen's vtable pointer once more, and with the real one back by then would branch through slot 28 of a vtable of 19.
With its trigger at 0 the pair does nothing for as long as it stays. So where the game stops drawing just then (paused, or hanging) it is left
in, and the next look takes it out: the next travel, or the next start of the app (`_leftovers`). Only a medallion's index comes out at once:
no call reads it (neither travel call nor what both go on to touches +0x150, in any of the four versions), and a travel by the game's own map
before that next look would have moved the medallion to where it ended. The vtable pointer goes back last, so that by it alone a pair is known
for the app's, and the page has what the screen held before. Where it is not the page's any more, the game has made its screens anew, and
nothing is written to what stands there now. A call held up by such a pause and made as the game goes on is not made twice: the page is marked
when the app has to say that Link did not travel, and a travel asked for again finds that he has (`TRAVELLED`).

**A new frame is counted, not timed** (`fasttravel.Game.begins`). The counter at +0x68, by which the job's workers take the entries of the
lists, goes back to 0 in one place, as the pass at the start of a frame begins to make the lists anew (1.4.3 main+0x1fd3340, 1.2.1
main+0x280a020, 1.1.0 main+0x2810620, 1.0.0 main+0x27a66b0); the workers only raise it; and no other function touches the lists but those that make and free them.
So a counter that has moved and is no higher than before has been at 0 in between, which is a new frame, however long the game stood still
meanwhile. And the frame before is over by then: a worker asks for its next entry only when its last call has returned, so that a counter that
stands at its full height has no call under way. It stood there each time it went back to 0, at the number of entries and 5 more (two of the
job's own, and one for each of three workers): 13,224 frames on 1.2.1, 13,192 on 1.1.0 and 9,331 on 1.0.0, with Link standing, through nine travels, inside a
shrine and with the map open (`spike/travel_pair.py counter`). Until the review of 2026-12-24 the app waited 0.1 s and then looked whether the
game drew; a pause ending inside that look would have passed for three frames.

**The name stays where the game's own travel leaves it.** 1.2.1 and 1.1.0 blank its first letter as the loading screen reaches its last state;
1.0.0 leaves it until the next travel.

**Weeping of the Empire's program** keeps its table of lifted functions in another form: 16 bytes for each, the function's offset into the
main program and beside it where the program's own code for it is, ascending by the offset (`fasttravel._lacking` reads both forms). A pointer
that is not in it ends the game there as well.

**Checked, on 1.2.1 and 1.0.0.** Offline: the lifted code of both functions, the thunk and the travel calls in both programs is the plain translation of the
game's, with no patch of the recomp's on them, and all five are in each program's table. The app's steps run against a made-up game that is
held up or pauses at any step of its own (`spike/test_travelpair.py`), and each of 98 faults planted in the app's code makes a check fail (105 with 1.1.0's row; five of the 98 were in what held it back from releases, below, which is gone). On
the running games, by themselves, silent, on copies of the saves (`spike/gamerun.py`; the recomp 0.4.0 with 1.2.1, and Weeping of the Empire
with 1.0.0):
- The pair in and nothing armed for 2 s: the game goes on, the trigger stays 0.
- Harmless calls, as `spike/travel_pair.py canary` makes them (the target is the screen's own slot 2, on an object in the page): 80 of 80 made
  once on each, every byte of the screen as before, seen after 1 to 18 ms on 1.2.1 and 12 to 36 ms on 1.0.0.
- Travels through the app's own request, six on each. Four by a script: to a shrine, from inside it to a Skyview Tower, to a Travel Medallion,
  and with the game's map open, which closed, to another shrine. Taken after 16 to 18 ms on 1.2.1 and 18 to 22 on 1.0.0; one loading screen
  each, and Link then where the game puts him (its start position, the medallion's own), to the tenth of a unit. The first of the four shows
  less than the others: the saves began at that very shrine, so he stood there before it too. The medallion's index was out again after it.
  Asked again at once, each was refused ("Link is already travelling"), and so was one with the inventory open. Link walked and the menus
  opened afterwards. Then two on the cards of the app's page, a shrine or a tower and a medallion, where Link arrived as well (17 ms on 1.2.1,
  13 and 14 on 1.0.0). The script's run on 1.4.3 went as before the change (16 to 17 ms), its shrine far from Link.
- Harmless calls with the whole game stopped at a random moment round each (`spike/travel_pair.py pauses`: every thread wherever it is, for
  0.02 to 1.6 s), 40 on each: 17 made at once, 5 given up on and 18 left in the game and taken out at the next look on 1.2.1; 13, 9 and 18 on
  1.0.0. Every byte of the screen was as before each time, and the game went on.
- After the review, five more travels on each, every one to where Link was not: to a shrine; to a Skyview Tower; to a shrine with the whole
  game stopped for 0.3 s as the app wrote the trigger (made as it went on: 310 and 357 ms); and to a tower and to a Travel Medallion with it
  stopped for 1.2 s, where the app said that it waits for the game, left the pair in it without an index, and made the travel by itself once
  the game went on (17 to 23 ms). One loading screen each, and Link arrived. Then, with the code as it is now, 40 harmless calls and the
  script's four travels once more: as before (16 to 18 ms on 1.2.1, 19 to 22 on 1.0.0). UltraTears and 1.4.3, whose own way shares the checks
  before a travel, went to a shrine, a tower and a medallion as they did (16 to 17 ms). The player's own saves, settings and logs of both
  games (3,361 files) were the same before and after.
- As a player does it, at the player's word (the app's own window beside each game's, a real click on the card's Travel, real keys in the
  game; the game with its own settings but for the size of its window and no sound, on copies of the saves): eight travels on each. From the
  Depths on 1.2.1, from the surface on 1.0.0, to a shrine; from inside it to a tower; to a medallion; with the game's map open; after the
  game's own Travel from its map; after a save made then had been loaded in the same session; and two with the game pausing behind other
  windows (0.4.0's `assume_focus` 0, Weeping's `game.pause_unfocused` 1), one of them with its map open. There the app had the game in front
  0.05 to 0.1 s after the click and the travel went through within a second; the game heard the keyboard afterwards. Taken after 16 to 18 ms
  on 1.2.1 and 19 to 30 on 1.0.0; one loading screen each (counted on 14 of the 16), up as long after the click as after the game's own
  Travel, 5 to 6 s. Refused, with the reason on the card: with the inventory open, while a save was loading, and while Link was still stepping
  into a shrine ("Link is already travelling."). The game's own Travel, its menus, walking, its autosaves, a save and its loading went as ever,
  at 60 frames a second, and nothing of the app's was left in the travel screen after any of them.
- The app's data built from each version's own files has the same 295 icons a travel may go to, at the same places and with the same names, as
  1.4.3's.

**1.1.0** (the same day, once the player had set up a recomp 0.5.4 with it; build `d5ad6ac7...`). Its places were found from both of the others:
the two functions, the thunk and the travel to a pose by their own instructions (`spike/travel_pair.py find`), the rest by pairing its
code with 1.2.1's and 1.0.0's, addresses aside. The first four are the same instructions in all three versions; the travel by name and all it
calls are 1.2.1's; every function that fetches the travel screen has its counterpart; the screen has 1.2.1's size, and the job that calls slot 7
is 1.0.0's (its count at +0x66). It has a measured row in `app/builds.py` since, where the app worked its layout out before: "Game versions".
Checked on the running game as the others were, silent, on copies of the main game's save (which 1.1.0 loads):
- By itself: 40 harmless calls, each made once, after 1 to 20 ms; 40 more with the whole game stopped at a random moment (14 made at once, 6
  given up on, 20 left in the game and taken out at the next look; every byte of the screen as before each time); nine travels, one loading
  screen each: to shrines, from inside one to a tower, to a medallion, with the game's map open, which closed (16 to 18 ms), and three with the
  game stopped as the app wrote (308 ms, and two by the wait once it went on). A second one asked for while Link travels, and one with the
  inventory open, were refused. Three more in the last run, two of them out of shrines (16 to 17 ms).
- As a player does it, with the packaged program in its own window: 15 travels with real clicks, 16 to 18 ms, one loading screen each. All of the
  above but the stopped game, and out of a second shrine, after the game's own Travel from its map, after a save made then had been loaded,
  **from the saddle of a horse** (it stays where it stood, on the map too), **hanging from a ledge**, and four with the game pausing behind other
  windows (`TOTK_ASSUME_FOCUS=0`), where the app had it in front 0.05 s after the click. Refused, with the reason on the card: while Link was
  still stepping into a shrine, with the inventory open, and while a save was loading.
- In a talk (by accident: Link had spoken to someone at the stable's fire): refused every time in three spells of 4 s, nothing written, with "Link is already
  travelling" for its reason, since the game's word for a travel is set in a talk too ("The riding and fast-travel "words" are pointers").
- The app's data built from 1.1.0's own files: the same 295 places to travel to, at the same places and with the same names, and the game knows
  each by its name.

The packaged program, which held Travel back on these versions until the player's word (2026-12-24: into the next release, once 1.1.0 is
tested), offers it on all three: tried with it on 1.2.1 (from the saddle, and to a medallion) and on 1.0.0 (to a medallion and to a shrine) too, and
from the saddle on 1.4.3, whose own way had not been tried there (3.5 ms).

The loading screen's counters are read in the three as on 1.4.3, all six objects, and so are the menus: a screen's id is the murmur3 hash of its
layout's name (`PauseMenuBG_00`, `AppMenuBG_00`, `AppMenuOverlay_00`, `Pouch_00`, `PauseMenuOverlay_00`, `BoxCursor_00`), layouts all four
versions have.

**The start positions.** The travel call looks its name up through a pointer it does not test. `check()` was to refuse while that is null, but
read the loader's table entry, which never is; it now follows it as the game does, on every version. On 1.4.3 it is null for the first 9 s
of the game and set by the title screen. So what keeps a travel from the title screen is `travel_to`'s own look at whether Link is in the
world.

**For another version**: `spike/travel_pair.py find` gives the two functions, the thunk and the travel by a position in an unpacked main
program; the other places are found by comparing with the table above. They go into its row in `app/builds.py` ('travel'), and before a
travel goes through them the harmless calls (`canary`) run on that game. What helps to find them (the screen's constructor also gives its
size):

| | 1.4.3 | 1.2.1 | 1.1.0 | 1.0.0 |
|:--|:--|:--|:--|:--|
| what both travels go on to (helper, &pos, &rot) | 0x1fd147c | 0x198ca68 | 0x199c248 | 0x1943444 |
| the screen's constructor | 0xd15e54 | 0x11b5b40, size 0x258 | 0x11bcc20, size 0x258 | 0x1176490, size 0x208 |
| its slot 2, the harmless call's target | 0x1fd1450 | 0x28076e8 | 0x280dd70 | 0x27a3dfc |
| what makes the per-frame lists, and the job that calls slot 7 | 0x1fd32ec, 0xea5ed0 | 0x2809fd4, 0xcd194c | 0x28105d4, 0xcec868 | 0x27a6664, 0xc83f5c |
| the scene change's queue | 0xcac4cc | 0x11f0700 | 0x11f6fcc | 0x11e5300 |

## Voice memories (`app/voicememories.py`, `app/voicefiles.py`, `web/voice.js`, 1.5.0, 2026-12-22)

Nintendo's Zelda Notes tells 240 short voiced memories where Link comes near their places: Zelda 150 on the surface, Rauru
35 in the sky, Kohga 55 in the Depths. None of it is in the game's files (1.4.3 looked through 2026-12-21), and there is no
Switch 2 here, so all that is said of the official app below was read off players' public recordings of it, watched in a
browser; no sound or picture of them was kept. What the player decided and each way the feature departs from the official
app: PLANNED.md "Voice memories".

### How near: 7 units from a thing, up to 15 in a wide place

From a recording of 110 finds with the phone beside the game (a player's, public). Forty of its map views were laid over
the app's own map tiles (normalised cross-correlation, 0.85 to 0.98 for most), which gives each view's scale and the memory
in it; Link's arrow was followed every quarter second. The sheet "Voice memory located." comes 0.3 to 4.3 s after the
arrow's last move, whatever the arrow does: the official app looks on a timer of its own, and the 2.5 s beat of its sensor
fits every one. So the radius of each find lies between how far Link was at the sheet and how far he was one beat before
(his way taken as straight between the arrow's updates, 2.75 s apart). The finds on level ground with the map open:

| Zelda | at the sheet | one beat before |     | Zelda | at the sheet | one beat before |
|------:|-------------:|----------------:|-----|------:|-------------:|----------------:|
|    40 |         11.4 |            16.1 |     |   126 |          9.4 |            23.9 |
|    45 |         11.0 |            20.9 |     |   128 |         10.8 |            15.0 |
|   113 |         13.6 |            19.3 |     |   132 |          7.2 |            15.9 |
|   114 |         14.6 |            25.6 |     |   135 |          5.8 |            28.9 |
|   117 |         11.7 |            27.1 |     |   148 |         13.3 |            26.2 |
|   125 |          8.1 |            22.6 |     |       |              |                 |

The farthest find was made at 14.6 and the nearest look without one at 15.0, each good to about a unit. (This replaces the "10 to 22" of the
first two memories read off a stream.) Finds that fit less well have their reason in the picture: 34 and 78 while diving, 12 and 124
while climbing, 16 while the map was being zoomed, and those with the map just opened, whose sheet comes 1.5 to 5.7 s later. One has
none: Zelda 120, within 15 for about 7 s before it was found.

**Each memory has its own distance** (2026-12-28, the player's idea). Until 2026-12-25 the app took 15 for all of them, then 7, by what the player
had seen in videos of the official app: the survey team's memory (Zelda 69) is found on walking in at the hall's door, the fountain's (14)
on touching its round wall. Both are right, each for its kind. Ten of the eleven above are told at a wide place with nothing in it to walk up
to: before a stable, an oasis, a wood, a shore, a ruin, graves in the water. The eleventh is a statue and was found at 7.2 (132), and a
statue is what the odd one out, 120, is about. On the game's own models, cut at 0.5, 1.2 and 2 units over the floor and looked at in 72 directions from
the memory's place, the hall's door stands 7.5 from its middle and the fountain's round wall 7.0 to 8.5. So a memory is found where one
has reached what it is about (`near` in `spike/voice_subjects.tsv`; `spike/voice_merge.py` takes it into `voice_memories.json`):
- within 7 for a thing one walks up to: a statue, a device, a grave, a small thing or an open hut (53 of them);
- for a larger one as far as it reaches round its middle, measured in the same way (21, from 8 to 13: the fountain 9, with Link's own width;
  the Depths' storehouses 13);
- within 15 for a place that is all round Link: a view, a wood, a village, an island, and whatever reaches as far (157);
- inside its room alone for what is told in a house with walls (9, below).

The rule is ours. It fits these finds and the player's two; no recording shows the official distance of each memory.

**The houses count inside** (the player, 2026-12-28, of the hall of Lookout Landing, Zelda 69: only when going inside the room; then of the others).
Within 7 of its middle lie not only the
room but also, behind a wall, two ledges that run along the house outside at the height of its floor, from 6.0 off the middle on, on the north and the
south side, and the outer walls for one who climbs them; and in the game it was found from both ledges (below). So it has no
distance but a room, told by its heights and its outline on the map (`voicememories.beyond`): x -238.0 to -224.8, z -156.3 to -145.5, the inner faces of the walls in the
models `TwnObj_BaseCampObservatory_A_01` and `_A_04` (rays from the middle, 0.7 to 3 over the floor at seven places along each wall; the outer faces are 0.2 to
1.3 farther out, and before the closed door his middle is 0.7 short of the room), and 131.0 to 139.5 high: from under its floor (which is 131.3 to 131.9) to where
its roof is lowest (139.7, at the corners), so that nobody on the roof is in it. In a room where he stands counts, not his way: between two readings a way can
cross a corner of the house from outside.

Eight more are told in a house with walls in which both guides stood, and were found through them: Zelda 63 (the hut), 78 (the Goron house), 80 (the
smithy), 104 and 105 (the smith's room and the inn of Zora's Domain), 138 (the tailor's shop), 143 (the Hateno lab's upper room, also from the room below it)
and 147 (Zelda's house). They stand askew or are round, so a room is an outline of any shape. It was taken from the models of each house (all that the game's
files place within 20 units), cut from 0.6 to 1.5 over the floor: the inner face of a straight wall by rays along it, for a crooked one the middle between
its faces, and the line across an open doorway (78, 80, 104, 105 have no door). Proof, on a grid of 0.1 with the doors shut: where a body 0.3
round can come to from outside is nowhere in the outline, and where it can come to from the middle is all in it. The lowest roof over the rooms is 2.3 to 6.1
over their floors. Not so: the dye shop (139), in front of which both guides stood, and Impa's house (130), one of them before its door; the open huts and
stalls (32, 33, 79) and the room in a well (146), whose walls let nobody near from outside. In the game: the hall, walked into; and the eight the same
day, Link set down in each room by a travel to a place of the test's own: each was found as he came to stand there. Set down 1.7 outside the hut (63) and
0.2 outside the smithy's open side (80), both within 7 of the place, he did not find them.

**Height counts.** In the same recording Zelda 4, 45 above Zelda 5, is not found with it; Zelda 10, 130 above Zelda 9, is found
only after an Ascend; and both dives find theirs near the ground. So the distance is the one through the air.

**The app looks at Link's whole way.** The official app looks once a beat and can miss a place he runs past. The live readings
come 4 to 13 ms apart, and between two of them the straight way is looked at (`voicememories.way_off`; not for a room, above), unless it is longer
than 60 units or a second (a travel, a load) or a loading screen is up. A look at every place takes 0.11 ms (240
memories, 2026-12-28; 0.24 while the walls of far houses were looked at too: `ROOM_REACH`); `Memories.seen` holds how far Link may go before anything can change, so a reading costs 0.7 us on average as he walks
about Lookout Landing.

### The sensor: a beat of 2.5 s, one pulse or two

On the page "The sensor below will react when you get close to a voice memory", every 2.50 s: one pulse far, two of them 0.27
to 0.33 s apart near. The step between them is at about 40 units (one pulse at 47 and 49, two at 33 to 39). Players'
"stronger and more frequent" is that second pulse; the beat does not change. The page says "Searching for voice memory..." in
both states and "Voice memory detected nearby." for the last 0.3 to 1.1 s before some finds. Single pulses are still heard 140
units from any memory, and no recording shows a silent sensor that is on, so the reach is the app's own choice.
Looked for again on 2026-12-25 (Nintendo's support page, both wikis, reviews): no number is published. To choose by: of the
9,000 x 7,800 units the land lies in, seen from above, 100 units round every memory of Zelda's are 5%, 120 are 7%, 150 are
10%, 200 are 17%; half of her 150 have another one within 190. Under 140 the sensor is deafer than the official one was
heard to be. The player tried them on the map and chose 40 and 100 (2026-12-25; 40 and 200 before): `voicememories.py SENSOR_NEAR`,
`SENSOR_FAR`. A memory stands in the middle of its thing, up to 14.1 from the lists' place, so that whoever follows a guide could
stand just out of its reach. For 24 memories, where one of the two lists' own spots is out of it, `voice_memories.json`
keeps the lists' place too: the memory is found within 7 of it (`FOUND_NEAR`), and the sensor goes by the nearer of the two. One
guide's spot is left a step short (Kohga 31, 8.0). (The first list of 2026-12-28, that of 1.5.0, kept it for 31, wherever a list's own spot was less than
a step inside: "Each memory's own distance, walked", below, has why no more.)

The official pulse, near 2,320 Hz, is in no file here. In its place stand the game's own Shrine Sensor sounds, from the
player's copy (`Sound/Resource/Stream/Sys_Item_PuruaSensor_Low`, `_Mid`, `_High`): Low for one pulse, High for two, Mid when
one is found. They are BWAV files with Nintendo's DSP-ADPCM, decoded by `app/bwav.py`, whose docstring has the format
(`spike/test_bwav.py`: samples worked out by hand from the format's rule).

The sensor's picture is the game's HUD Shrine Sensor (layout `EnvironmentInfo_00`): a disc 63 across with the icon's parts at
48 (`SeekSensor_00^s`, its arcs `_01` to `_03`) in gold (217, 190, 0), and the wave `G_Beam^s`: size 64 at frame 2, 88 at
10, 99 at 40; opaque to frame 16, gone at 24. The app had it so round the sensor's icon until 2026-12-25; the ring there is
now the map's (next section, "In its other places").

### The sensor's pulse on the map (2026-12-24)

It was the HUD's wave in gold, and looked plain beside the rings the map has already (the player, trying it). It is now the
ring that opens round an icon clicked, alone and in the sensor's green, with a faint glow; white stays an icon clicked, gold one
pinned (`web/voice.js` `voicePulsePart`, `drawVoicePulse`; `spike/test_voicepulse.js`). Colours here are the layouts' own,
linear light of 255, as white/black: the shader gives black + (white - black) x the beams, 1 where there is one, 2 where two
cross.

**The ring:** layer `P_Effect_00` of `PaMapIconBtnTemplate_00` under `DecideEffect` and `Select: 1`: the picture `G_Beam^s`
twice, turned opposite ways, 10.8 to 91.8 wide x 1.5, broken into dashes as it goes, gone at frame 24. The streaks
`P_EfLine_01` and `_02` are left out. An icon clicked has it in (90, 134, 255)/(0, 68, 255), one pinned in
(255, 229, 62)/(17, 9, 0) (`PaMapIconChallenge_00`).

**The game's greens for a sensor** (`UI/LayoutArchive/Common.Product`):
- On the map, the icon while it looks for what the player chose (`PaAppMapSensor_00`, `IconChange` 1): the icon and its arcs
  `P_Icon2_04` to `_07` in (15, 171, 72), on the screen (69, 214, 145); the glow behind them, `P_Icon2_02`
  (`SeekSensorPlusGlow_all^s`), in (23, 255, 42), on the screen (85, 255, 113), at 64 of 255. The Shrine Sensor's is
  (40, 147, 255).
- In the HUD (`EnvironmentInfo_00`, `SensorPattern` 1) the icon stays gold, (217, 190, 0). Its glows are (15, 171, 72), from
  nothing to full between 50 and 70 of `SensorGauge`'s 100, and its wave is (65, 143, 93)/(5, 64, 27).
- Elsewhere: (15, 171, 72) with a glow of (5, 64, 27) in the Compendium, with one of (0, 255, 93) on Hero's Path;
  (0, 255, 102)/(17, 9, 0) round an item's box.

**The glow's shape.** The icon's glow pictures are its arcs' own pictures blurred: a Gaussian of 3.0 of their 72 pixels,
brightened to a peak of 128 to 131 of 255 (fitted; 4.4 to 4.8 of 255 left over). So the ring's glow is its own picture blurred
by 3 of its 114 pixels and brought to half (blurred, its peak is 0.631), and as on the game's map it has 64 of 255 of that
light. It has four times the blur as room all round: cut at the picture's border it shows as a faint square. The HUD's other
glows, `Nt_CircleLine64Blur_00^s` and `CircleLineBlur^s`, are a thin line with a halo: behind this ring the line fills the gaps
of its dashes.

**Which green.** One beam has the icon's green and two its glow's, so the black is (7, 87, 102). How far the ring is from the
white and from the gold one at its frame 9, on the app's own map (CIE 1976, where 2 is just seen side by side): Hyrule Field 63
and 44, Hebra 66 and 48, the sky 42 and 32, the Depths 30 and 28, where the white and the gold one are only 3 apart. Five pixels
out from the ring the glow is 5 to 9 from the ground.

**Which glow.** The player chose this one of seven (2026-12-24). Built first was the same glow at full, as the HUD's sensor has
its own once what it looks for is close: 18 to 28 from the ground five pixels out, and the ring itself paler by it (55 and 38 on
Hyrule Field, 25 and 24 in the Depths). The other five: no glow; one 1.6 times as strong as the full one, which makes the ring a
band; all of it in (23, 255, 42); (23, 255, 42)/(15, 171, 72), a lime; (15, 171, 72)/(5, 64, 27), a mint. The HUD wave's own two
colours come out nearly white as a ring. The sensor's icon keeps its gold.

**In its other places** (2026-12-25; the player, trying the voice memories, found the old wave blurred and did not want it
anywhere). The wave is the picture `G_Beam^s` drawn once and without the threshold, so its edge is as soft as the picture's. It
still stood round the sensor's icon, on the sheet of a memory just found and on the book's page, and, unmoving and in gold,
round the icon on the map of the memory in the player.
- Round the icon on the map this ring opened every 2.5 s for one version, and for another a gold one was always there. Now the
  narrator's voice is: the next section.
- Round the sensor's icon it is worked out for a small canvas of the page, as the map's renderer draws on nothing but the map
  (`voiceWaves`, `voiceRingPicture`): the same part, frame for frame, with the shader's own arithmetic (two textures added, the
  alpha thresholded) and its light added in linear light to the dark ground it stands on, the sheet's or the page foot's
  (`VOICE_GROUND`). Against the map's renderer on both, 160 pixels wide, with the game's own picture: at frames 13 to 23 no pixel
  is more than 3 of 255 off, 0.7 to 0.9 on average; at frames 6 to 9, where the graphics card reads a smaller copy of the picture,
  single pixels are up to 24 off, 0.8 to 1.1 on average. A frame takes about 1 ms. It is 62 across at its widest: at 68 it met the
  words beside it and the picture under it, at 83 it went over the sheet's edge.

**The map in the sheet** (2026-12-25) is the map's tiles as CSS backgrounds (`voiceMapCss`). On a screen scaled to 125, 150 or 175%
two of them mostly meet inside a pixel, where each covers its part only and the dark ground behind came through as a thin line.
Laying them on whole pixels did not do, as the sheet itself begins on a fraction of one: in the sheets of eight memories at the three
scalings most of the lines were still 9 to 29 of 255 levels off the pixels beside them. With the same tiles once more behind, a pixel
larger on each side, all of them are under half a level off, at 100% too.

### The noise meter, and the ring of a memory being told (2026-12-25)

The ring round the icon of the memory being told was gold, and too like a pinned icon's. The player asked whether it could
follow the sound. The game has a picture of sound of its own: the meter in the HUD's corner of how much noise Link makes, a
violet line on a dark disc that lies nearly still as he stands and rises in waves as he runs. The ring is that line, bent
down both sides of the portrait, with the narrator's loudness for his (`web/voice.js` `voiceWave`, `drawVoiceTold`;
`web/gl.js` `soundRing`; `web/voiceplay.js` `voiceLoud`; `spike/test_voicering.js`).

**The meter's layout** (`EnvironmentInfo_00`): `P_NoiseBase_00`, a disc 63 across, black at 200 of 255; `P_NoiseGauge_01`,
the line, 96 x 96 in (188, 32, 255), added; `P_NoiseCapture_00`, its glow in (255, 0, 238), added, through the filter
`NoiseGauge_00`; the disc masks both. `EnvironmentInfo_00_Noise` (100 frames) takes the line's alpha from 255 to 220. The
line is in no file: the game draws it in every frame into `FBLayout_01` (64 x 1.5 x the layout's scale, 144 pixels) as a
strip of 128 points, twice, 2w and then w thick, where w is 1.5 pixels x that scale.

**Its shader** is `noise_gauge_line` (`AglShader.sharcb` in `Shader/ApplicationPackage...sarc.zs`): program 23 of the list at
0x60278, whose first binary is number 162 of the records {size, stage, 0, size - 0x10, code offset, ...}; the code is at
0x62000 and that offset, after a header of 0x30. The recomp's `totk_xlate.exe JOBS.json OUTDIR` translates it (JOBS: a list
of {key, stage, debug, code (a path), c1 (hex), tex, img, attr, fout}), then `spirv-opt -O` and `spirv-cross --version 450`.
The vertex shader takes x from 0 to 1, draws it at 2x - 1, and as high as

    sin(pi x) (0.05 + a) 0.15 (the sum over k = 0 to 15 of 0.9^k sin(2 pi x (30 a + k) + (k + 1) z + phase k))

where a is the loudness, 0 to 1, and z was 0 in every reading. So it is held at both ends, and has more waves the louder it
is.

**In the running game** (1.4.3) the gauge is at G = u64(u64(u64(main + 0x3a6b2c0) + 0x128) + 0xa70), its constants (0x140
bytes, two buffers in turn) at u64(G + 0x2f8): 128, a, z, 0.15, then the 16 waves as (0.9^k, phase, 0, a constant). Each
phase turns by a step of its own in every frame, the same one over all of 479 frames, at 80 a second: so it goes by frames,
and the console has 30 of them a second. The 16 steps are `VOICE_STEPS`.

**How it moves** (9,621 readings on a test game): 0 while Link stands, 0.85 to 0.92 running, 0.94 to 1.00 sprinting, 0.1 to
0.3 for moments after a landing or a swing of his sword. It changes 30 times a second. Up it goes 0.03, 0.27, 0.56, 0.70,
0.77, 0.81, 0.82, most of the way in a tenth of a second; down 0.88, 0.61, 0.46, 0.36, 0.29, 0.23, 0.17, 0.15, and the rest
in about a second.

**On the game's screen** (14 pictures of that game) the brightest violet is about rgb(154, 77, 178), in linear light 0.73 of
its blue in red and 0.15 to 0.18 in green: the layout's (188, 32, 255) as linear light, as all layouts' colours are, which is
rgb(223, 99, 255) at full strength. The glow is only a faint haze.

**The ring** is in the icon's units (the portrait's edge is at 22). From the game are the line's formula and steps, its
colours, the disc's 200 of 255 and the 128 points: down one side they are 93 units long, where the meter's line has 96. Of
the app's own choice:
- The line lies 29.5 from the middle and the disc ends at 40. It swings 22 to the meter's 1, which has 48 there: for the room
  between portrait and disc. In 12,208 moments of 20 memories its furthest point was 33 from the middle in half of them,
  under 41 in 95 of 100 and 48 at most; it is past the disc's edge in 8 of 100.
- It is 1.8 wide, and its glow is a Gaussian of 3 units at 0.12 of the layout's light, as faint as in the pictures. Tried
  first at 0.5, it made the line a neon sign.
- It always has the waves of a loudness of 0.2. A voice rises and falls several times a second, and with it the whole pattern
  ran to and fro along the ring.

**How loud** is read off the memory's sound file, not off what plays: both windows show the ring and one of them sounds. Of
its levels, 20 ms each, 1 is the loudest twentieth's (recordings and narrators differ), and those a twentieth of a second to
either side of the moment count, the nearest most: a rise takes a tenth of a second, as the meter's, but nothing lags. In the
page, with a real recording, the ring goes with the file's loudness at a correlation of 0.993, and 0.992 in the Compact
window; a file is fetched and decoded in 37 to 58 ms, off the page's thread. The levels are kept by the file (`voiceHeard`),
as news of another memory make the page forget all it knows of the sounds: the line fell flat for a moment then. The line
costs nothing that can be measured (a frame takes 1.545 ms with it and 1.58 without).

**Where and when it stands:** from the memory's sheet on until it is told or paused, coming out from behind the portrait in
10 frames and going back there. Only where the map shows the icon (`markerShown`, as the pinned icons' rings): there is none
round nothing when the map is zoomed out past 0.3, the kind is off in the Legend, others are pinned or the icons are hidden.
Under the mouse, and after "Show on the map", the icon is drawn 1.4 times as large, and the ring with it. A journey asks for
its places on the map and turns the kind on in the Legend, as "Show on the map" does; the ring is round the next place from
the start of the way there. It lies under all icons, and a pinned memory has no gold ring while it is told (`focus.js`
`drawFocus`): opening within the disc, that one and the line were one tangle. That ring is back in the frame after the line's
last: the pins' rings are drawn first in a frame, so `drawVoiceTold` asks for one more. Without it, and with nothing else on
the map that moves, it stayed away until something did (at 4 places of 12).

**Drawn** by a shader of its own: each pixel goes by its distance to the nearest piece of the line, so the line is as sharp
at any size. A pixel looks at the 16 pieces to either side of its direction; those further on make a difference only where
the portrait lies. The page draws its frames in `R11F_G11F_B10F`, whose blue has five bits: 3 of 255 levels off in a bright
blue is that, not the shader. This is the map's sixth program; begun one after another they took 449 ms from a cold start
(454 to the first frame), five of them 434 (438), and all six begun side by side 364 (399): `gl.js` `glPrograms`. A driver
that refuses this one costs the ring and not the map: the start goes on without it, and the log says why (`setup`,
`core.js`).

**The gold ring before it**, for one version, was the ring of an icon clicked held at its frame 14, where it has begun to
break up, with its two beams turning on. The game has no ring that does this. Every ring of its layouts with a `Loop` opens
outward again and again, from 0.25 to 0.8 of its size in 40 frames, in (255, 229, 62)/(17, 9, 0): quests
(`PaMapIconChallenge_00`, `PaChallengeMark_00`), an item's box, the daily challenge, horses, checkpoints, targets. Only the
wave of the HUD's sensor (`EnvironmentInfo_00`, `P_SensorWave_00` and `_01`) turns and does nothing else, its two beams once
round in 240 frames and opposite ways. All of them turn at 1.5 degrees a frame and break up in the same way: an alpha
threshold that rises over two beams of uneven strength. Light added to a pale ground turns white, so it needed a shade under
it. Snow is the palest the surface gets: a thousandth of its tiles' pixels are lighter than (201, 200, 179).

### The places

Zelda Wiki and Zelda Dungeon each list all 240 with the coordinates of the game's HUD (`spike/voice_places.tsv`); written down
apart, they agree within 14.3 units across, median 4.2, but for four slips (Rauru 2 and 14, Zelda 5 and 123), each settled by the
other list and what the game has there (`spike/voice_merge.py SLIPS`). A place is the middle of the two, or since 2026-12-25 that of what
the memory is about (below). Its height is the listed one plus 105.5 (the HUD's zero; the median against the game's ground is
105.5, 105.3 and 104.0 for Rauru, Zelda and Kohga), or the ground's own where the lists stood on it (within 1.65 units) and it is
as high at the place itself (within 3); for 106 the map's ground is not what one stands on (caves, buildings, an island's upper floor). At 16 the
two lists' heights are more than 3 apart, as one of them stood on the thing itself (a pedestal, a roof): there the lower one counts. Since each
memory has its own distance a wrong height would cost finds, so on 2026-12-28 the 83 found at less than 15 were held against the floors of
all the models that stand there: good to about a unit (before, Castle Town's fountain had been 4.1 too high, the castle's gates 4.5). Of
the 35 the recording above shows on its map,
the official icons stand within about 6 units of the lists' places, on the whole 0.4 east and 3 south. The titles are in the
game's 15 languages: 2,876 different ones (compared without accents, signs and spaces), none shared by two memories.

**What a memory is about** (2026-12-25; the player saw that Castle Town's fountain had its icon beside it, 3.8 units off). For all
240 the title, the official app's picture of the place and what the game's files put round it (553,845 objects in
`Banc/MainField` and `MinusField`, names from the game's own texts) were looked at for the one thing meant. 121 have one, and
their place is its middle (`spike/voice_subjects.tsv` names each; `spike/voice_merge.py` works them out in 10 s): for 62 the middle
of the box round the object's model as it stands in the world; for 27 the object's own origin, where the model reaches far to
one side (a rock with its room in it, a camp) or it has none; for 6 the middle of a group (the trees of Mellie's Plum Garden, the carp of a
pond, the balloons Kohga came down with, his poes, puffshrooms and fireflies); for Revali's
Landing the great crest on its deck, found among the pieces of the landing's model; for 25 the official icon (below). They
moved by 0.2 to 14.1 units, median 3.2. None may move farther than 14.6 from the lists' middle, the farthest off a find was seen, and
whoever stands at either list's own coordinates must find it, there or by the second spot ("The sensor", above; `spike/test_voice.py
check_places`). The first 114 were looked at on the map's closest tiles, old place and
new: the new ones stand in the middle of the fountain, the plaza's statue, the heart-shaped pond, the king's grave, Impa's house,
the castle's rooms, the Depths' storehouses, mines and lightroots. The other seven came with the distances of 2026-12-28: at 7 units the
middle of a few animals or plants matters (Zelda 48 and 131, Kohga 1, 3, 7, 11 and 30).

**Where the official app has its icons.** Ten of those things also have an icon measured on the recording's map (Zelda 12, 33,
78, 95, 107, 120, 132, 136, 138, 146; an even shift of 2.7 units, which all 35 share, taken off): 0.4 to 4.8 units from the
thing's middle, median 1.6, on the whole not to one side. So a small thing that stands alone (a statue, a hut, a man, a room) has
its icon on it, while before stables, large houses, schools and labs it stands in front, where one walks up. The other 25 of the
35 are of that kind, or have no one thing to take the middle of (a peak, an oasis, a wood, the castle's library): theirs is the
official place as measured, good to about 1.5 units.

**119 keep the lists' place.** Views, woods, water, skies, and ways have no one thing in the middle. Others are too large or too far
from where both lists stand: the castle's gates (Zelda 1, 15 off), the skeletons of 22 and 55, a cherry tree 34 off (39), a
well 28 off (43), a tower's axis 19 off (68), a signboard 19 off (86), two labs (92, 142: 22 and 17 to 20 off), a goddess statue 45
off (93: the memory is at the town's entrance), a workshop 34 off (97), a ship-shaped house 21 off (119). 54 and 103 stood right
already (the lookout's platform, the throne room; its king is 12 off), 118's woman moves with the story, 149 is on the Deku Tree.

**The area under a title** (2026-12-25) is what the official app writes there: Hyrule Castle for Zelda 1 to 13, Great Sky Island for
Rauru 1 to 13, and for Kohga the part of his story (`voice_merge.py AREAS`, 36 runs of numbers, read off the recording of
all 240; Zelda 135's is not in it and lies among its like). Until then the page named the nearest of the map's region labels,
another one for 51 of the 185 of Zelda and Rauru: the king's grave on the Great Plateau was in Faron, the Master Sword in Eldin.
The map's other icons have the game's own areas since the same day ("The area on an icon's card").

### Checked on the running game

With the packaged program beside game 1.4.3 (2026-12-23, driven by a script):
- **The map's name** (`Live.map_name`) is `MainField` on the surface, in the sky and in the Depths; inside a shrine it is the
  shrine's own (`Dungeon005`), whose coordinates are its own too, and there the sensor is silent.
- **The sensor:** 666 readings of a tour through the three layers all agree with the distances worked out from the places. Walking
  up to Kohga 1: one pulse at 44.3 and 40.9 units, two from 36.3, found inside 15 (the distances of that day: "The sensor", above).
- **22 places gone to** (7 of Zelda's, 8 of Rauru's, 7 of Kohga's), by fast travel and then on foot: all found. For 17 of them the
  distance at the find was read off: 10.5 to 14.9 units. At 15 of those 17 Link then stood within 1.4 units of the listed
  height. Zelda 14 was 4 above the ground beside it (the fountain of Castle Town; right since 2026-12-28). Zelda 67 is 9 below the ground of Lookout
  Landing, likely in the shelter there, and was found from above. Zelda 149 is up on the Great Deku Tree: 16 below it the
  sensor says near, and an Ascend from there leads to it; the game's own files have a start position for Link 1.2 units
  from it (`StartPos` in `F-2_Dynamic`, 430.0, 268.2, -2146.7).
- **In a temple or the Castle** a memory is on that one's own map and floor (`dungeonmaps`): Rauru 19 and 27, Kohga 28, Zelda 8 to 13
  (the same floors with the places of 2026-12-25; the 22 above were gone to at the lists' places).
- **The beat** is 2.50 s to the millisecond while Link stands still, and only one of the two windows chimes.
- **What leaves the speakers**, read off Windows' output meter with the app's volume at 3%: chimes 0.0038 (Low), 0.0034 (Mid) and
  0.0028 (High), a memory 0.026, the same with the window minimised.

**Each memory's own distance, walked** (2026-12-28: the code of 1.5.0 beside game 1.4.3, which played by itself from a script on a copy of the
saves, `spike/gamerun.py`). Eleven memories, found 20 times in six runs; every find, and each of 12,032 readings of the sensor, is what
`voice_memories.json` gives when worked out apart from the app.
- **On foot** a memory is found in the first reading inside its distance: at 6.93 to 7.00 of 7 (Zelda 150; Rauru 2 and 21 and Kohga 13 where the
  guides stand, 12 to 14 from the thing's middle; Rauru 2 has no such spot any more, below), 8.94 to 8.98 of 9 (Zelda 14), 14.99 of 15 (Kohga 47). The reading 0.04 s before was
  still 0.12 to 0.37 outside.
- **After a travel** (Zelda 68 and 142, Kohga 2 and 9) it is found in the reading in which the loading screen ends. Zelda 67 is found from the ground over its
  shelter (14.2 of 15). Zelda 143, 21.6 over the place one lands at, and Kohga 47 from 17 off are not.
- **The fountain from four sides** (Zelda 14). Its round wall stops Link's body 7.7 to 8.3 from the middle. From the north, the north-west and the
  south-west it was found at 9.0, 0.7 to 1.3 before that: on touching it, as the player had seen in the official app. From the north-east,
  where the Kyononis Shrine is, at 10.7, 2.4 before the wall: there a second spot counted, the lists' place, 3.8 from the middle, which it had
  only because one list's own coordinates (8.2 and 4.7 from the middle) were less than a step inside its 9. The same day such a spot was taken
  from it and from Rauru 2 and Zelda 31, 50, 83, 115 and 124, whose guides' coordinates all lie within their own distance (the closest calls:
  8.8 of 9, Rauru 2, and 14.7 of 15, Zelda 31 and 115; the HUD's numbers are whole, so a last step may be wanted there). The same walk replayed finds the
  fountain at 8.8, 0.5 before the wall, from the north-east too, and as before from the other three (`spike/test_voice.py check_fountain`, from 24 sides).
- **The hall's room** (Zelda 69: up a stair and behind a door; the player had set a Travel Medallion before that door). In front of the closed door Link's body
  is stopped 7.7 from the middle: not found. The door opened (A), the game itself walks him 0.8 in, and it is found in that step, as he comes through the
  frame at x -238.0; the reading before was 0.1 outside. With 7 for a distance, as in 1.5.0, it was also found from the ledges outside the north and the south wall,
  at 6.6, where he was put by the medallion's own travel with another place given. With the room in its stead (the same day): from neither ledge, nor in the
  attic over the room (its floor at 144.6); at the door as before, and on the room's gallery, 5.5 over its floor. Each of the 3,265 readings of the sensor in
  these three runs is as the rule says, worked out apart from the app. The ground right under the room could not be tried, as the game puts him beside the house.
  (A short press of A was not always taken there either: held for 30 frames it was.)

### The player's sound files

- **Which memory a file is** (`voicefiles.Matcher`): by the narrator and number in its name or its folders', or by its title in
  any of the languages. A name that is a title and nothing else is that memory, whatever number stands with it (an album's
  track number runs on through the three narrators). All 240 in the 15 languages under four ways of naming: none
  wrong or unsure, 1.0 s. A full set whose names say nothing is taken in its order only after the player agrees.
- **What is in it** is the page's to say, as only the window's own player knows what it can play. The sound is read once at the
  import: its level every 0.02 s; where someone speaks (28 dB under the loud moments, and 6 dB over the quiet ones); and
  its shape for the time line. A whole file decodes to 20 MB of memory a minute, so only a short one is read whole: a longer one, and
  every film, in pieces ("The player's own recording" below).
- **One long recording whose sound is not known** (in another language) and that shows no titles is cut at its n - 1 longest
  pauses, n the narrator's count or the span in its name, and only where the shortest of them is 1.25 times the longest pause left
  inside a memory (or 1 s, with none left). Every part is stored as a file of its own.
- **The first real recording failed on that** (2026-12-23: all 240 in one MP3 of 83:50, put together from many): between two
  memories it pauses 0.56 to 3.2 s (half of them under 1.14), and Rauru and Kohga pause as long inside theirs (up to 1.56 s; 30
  of these are 0.9 s or more). What tells the two apart is what lies in the pause. Between two memories there is nothing, every
  sample zero (240 such silences, 0.54 to 3.2 s as the page reads them); inside one a trace of its own sound stays (-96 dB, the
  last bit of 16; the longest nothing in one: 0.02 s, of 1,680 pauses). So a recording is first cut by how long its pauses are
  wholly silent (`voiceSilent`, level 1e-6; a silence counts from 0.3 s on, and must stand out by the same 1.25), and by their
  length only where that says nothing. A part is then all there is from one silence to the next: a sound too soft to count as
  speech is still the memory's (Kohga 37 ends on one that dies away for 1.08 s; cut by its words, it lost the last 0.6 s).
- **One memory was in it twice in a row** (Rauru 31), so it had 241 parts. Two parts are the same sound where their loudness goes the
  same way (`voiceSame`: correlation of the levels at 0.02 s, over half a second's shift): 0.998 for that pair, 0.974 read half a
  step apart, against at most 0.35 for 1,500 other pairs and 0.32 for all neighbours. Up to three such are left out.
- **Each number checked** without ears: a speech recogniser (whisper.cpp, its base English model, on this PC) wrote down all 241
  parts, and the words of each memory's title were looked for in them. At its own number they come up 747 (weighed by how rare a
  word is), one place off at most 128. Memory by memory, 85 fit their own part better than the five on each side; for the other 155
  the beginning was read, and is about what the title says (the three labyrinths by their guardians: courage, wisdom, power).
  Each of the 240 files the app made was then compared with its place in the recording: the same sound, nothing left off.
  Reading and cutting takes 9 s in the window, copying the 240 files 0.4 s.
- **The words**: a .srt, .vtt, .lrc or .txt named as the sound; one text with many memories, each under its title, works too.
  Plain text is given its times: the time someone speaks is shared out by letters, then each border between two lines is
  put on the pause that fits best (`voiceplay.js voiceTimes`). That is an estimate, and the page says so. Tried with the
  recogniser's texts of that whole recording (2026-12-23), as one .srt of 417 lines beside it and as one .txt with each memory
  under its narrator and number: all 240 got their own words both times, every line inside its sound.

### The player's own recording

One video of the official app's screen holds everything: the sound, and the whole text of a memory, which that app shows while it is
told. So the player gives one file of any kind (2026-12-23), and the app does the rest: `voicematch.py` (which memory a sound is,
whether a text is right), `voiceread.py` (the words off a picture), `web/voicemedia.js` (sound and pictures out of the file),
`voiceimport.js` and `voicefiles.py` (the steps). All was measured on one recording of all 240 in English (84 minutes; a film of
1280 x 720, H.264 and AAC, and an MP3 of the same) and on films and sounds made up for the tests.

**What the app carries of a memory** is neither its sound nor its words. `voice_prints.json` (57 KB, made by `spike/voice_prints.py`)
has for each a **print**, how loud its English recording is ten times a second in 16 steps of 3 dB, and a **code** of its whole text
(scrypt, a tenth of a second and 32 MB a try, 64 bits kept): one for the whole, never one for a line or a word, as those could
be tried one by one. The texts the codes were made of were read off the recording's pictures, and each compared with them by eye;
one memory, where the picture does not settle which of two ways of writing is meant, has two codes. Two prints, Rauru 1 and Kohga 1, first
carried half a second of a sound effect that the recording has where the narrator changes, right up to the first word; a second recording,
without it, showed that, and that the other 238 begin and end alike in both (2026-12-28; `voice_prints.py` takes readings of some
memories alone, so only these two were made anew).

**A memory by its sound.** The levels of a file (in the band under 4 kHz, whatever its kind) are laid along every print, and the
likeness is the correlation of the two. Of the 240: their own print 0.98 at least, another's at the same place 0.70 at most; made bad on
purpose (360 trials) 0.97 in a room with echo and hiss, 0.87 in a far one, 0.98 at 8 kbit/s, 0.73 with music as loud as the voice.
In the MP3 the least is 0.93, in the film 0.95. In 340 minutes of speech that is no memory, five places come to 0.73 to 0.76. So 0.8 is
that memory, and 0.73 to 0.8 is a perhaps, which its title or its words settle, or the player. All 84 minutes against all 240
prints: 1.3 s.

**A piece missing.** A recording begun too late or ended too early, or a memory stopped while it was told, can still sound like itself:
with its first second gone 93 of the 240 are at 0.8 or more, with its last second gone 132, with its first two 19. What is missing or
wrong is told by laying the print along the sound piece by piece ("What is wrong with a sound, and where" below).

**Nothing else goes with a memory** (`voiceimport.js voiceAlone`, 2026-12-28). A memory is cut out with 0.25 s before its first word and 0.5
after its last, as far as the recording is silent there. In the second recording a phone's click lies 0.1 s before the first word of one in
nine, and in the first one that effect before two of them. So where something is heard in that margin, the cut goes to the quietest moment
between it and the voice; where there is none for 0.3 s, it goes to the voice's own first moment, as nothing of the memory lasts that long
before its place (0.13 s at most, a stutter). Of the 482 cuts in the two recordings 29 are changed by it, none by more than a click or that
effect, and none goes into a word. The page where a memory is put right by hand offers the same cut for one that is in the app already.

Heard is what is less than 25 dB under the memory's loudest moment, or else less than 9.5 dB over its own quietest twentieth, which is as loud as the recording
itself where nobody speaks (`voiceQuiet`; never less than 14 dB under the loudest, for a memory without a pause). Without the second a recording with a
hiss lost every margin (the review of 2026-12-28): with a noise 24 dB under the voice laid over the two, 158 and 175 of the 241 cuts of each were narrower,
with one 20 dB under it all; now 2 and 8, and 2 and 3. As they are, the two recordings are cut as before.

**The words off a picture.** Windows' own text recognition (`Windows.Media.Ocr`, through the `winrt` packages; offline) reads the
picture; the memory's text is the lines that begin at one left edge and stand evenly under each other. That part is read again at
three sizes (37, 52 and 74 pixels from line to line), the slips Windows is known for are put right (`tidy`), pictures of a scrolled
text are laid over each other by their lines, and what the readings disagree on is tried against the code, the likeliest first (6
tries a picture, 40 at the end). Memories of 240 read to the letter, by how many lines the whole picture has:

| 720 | 540 | 480 | 432 | 360 | 720, read with Spanish text recognition |
|----:|----:|----:|----:|----:|----:|
| 239 | 237 | 239 | 228 | 59 | 226 |

The one that is missing at 720 is Zelda 58, whose last word stands under that film's lower edge: it has to be typed, and the code
then says that it is right. (The phone's screen filled the picture's height there. An earlier note said 720 lines were needed: that was
before the readings at several sizes and the code.) Two films as a phone held upright makes them, put together from the same pictures
(1080 x 2370 in H.264, 170 s; 720 x 1580 in VP9, 160 s): each whole memory found and its words to the letter, 10 of 10 and 9 of 9, in 3.5
and 1.5 s; only those cut off at the films' ends were said to lack a piece.

**A Windows that reads no English** (2026-12-28). Text recognition is a part of each of Windows' languages (`Language.OCR~~~en-US~0.0.1.0`, one of
Microsoft's Features on Demand; its data are 0.2 MB). Windows puts in that of the language it was set up with and of those added since, and who
makes an image of Windows may leave it out. That of any language in Latin letters reads English (the table's last column; `voiceocr.tag_for`), so
what lacks it is a Windows in Japanese, Chinese, Korean, Russian and the like without English beside it, or one that parts were taken out of.
There the sounds came in without their words and pictures, and the app said why only where there was no text recognition at all.

It does not come with the app: Windows' own is not to be had apart from Windows, and a free one (Tesseract) would double the download for
everybody. So the import's first page, and its list, have a button there. The app starts Windows' own tool for its parts (`DISM /Online
/Add-Capability`, which takes it from Windows Update with what it depends on, as Microsoft's page on Features on Demand says) as an administrator,
so Windows asks the player, and waits for its answer: 0, or 3010 (done, and a restart of Windows wanted), else a number for what went wrong. Where
English is not to be seen after a good answer, the page says to restart the PC (3010) or to open the app again (0), and on the import's list to add the
sounds first, as that list goes with the app. Error 1223 from the shell: Windows' question was answered with no or not at all, or by an account that
may not add to this Windows. After each of these the page has the way by hand through Windows' settings as well, and the log a line. The language
Windows is shown in stays. Then the words that are not right yet are read, in the language the film's titles are in, and nothing else of the
list is touched: not what the player has written either.

Checked with a made-up Windows and a made-up tool (`spike/test_voiceocr.py`, `test_voicehttp.py`, `test_voiceimport.js`; 71 planted faults), and the
start of a program by the shell with a real one. Not tried: the real adding, as this PC has English, and whether an app that is open sees it at once.

**By the title in the picture**, where the sound says nothing: another language, or a poor recording. The titles are known in the game's
15 languages (`voicefiles.Titles`). What is said is first parted at the wholly silent pauses, as no memory reaches over one. Then one
picture of each part is looked at, two of one of 18 to 50 s, where two memories have room (the two shortest are 9 and 11 s long, the
longest is 36), every one of a longer part, and all the others where one of these shows no title. Where a part shows two titles, the
pictures after the pauses between them tell at which of these the one memory ends; a title can be up still as the next memory begins (0.1 s
later in 8 of 79 looked at, 0.6 s later in none), so a picture counts from 0.6 s on. A part without a title that stands exactly where
one number is missing between two others gets that number, ticked but to be checked. With the sound's answer taken away, the film
above gave all 240: 234 by their titles, 6 by their place (Kohga's "Education", six titles alike but for a number, which cannot be
read surely), 239 of them cut as by their sound and one 0.6 s short. With a constant hiss laid over it besides, as a microphone's,
nothing is wholly silent and all is one part: 234 found, 227 of them cut right, the six of "Education" missing. There are no prints or
codes for other languages: their words stay as they were read, and the page says so. Not tried on a recording in another language: there
is none here.

**Taking a file apart.** mediabunny (MPL-2.0, the published file, unchanged) opens the containers, and the window's own WebCodecs
decode; a file of any size is read in pieces, from the disk or through the app's server, never whole. The sound is measured a minute at
a time, each piece begun 0.4 s early, as a decoder needs what came before (an MP3's up to ten frames, an Opus's 0.08 s). A memory's
sound is **copied, not made anew**: its packets, from the one that sounds at its beginning on. (The library's own way to cut takes along
what the decoder needs before that, 0.2 s of an MP3 and 0.4 s of an Opus, which then stood in the file: the words came that much too
early.) Every one of the 240 kept files was decoded and laid against its words' times: they begin within 0.04 s, and end within 0.04 s but
for two soft endings (0.14 and 0.26 s).

**How long it takes** on this PC, in the packaged program: the film (509 MB) 15 to 34 s until its list is up, the same with the window
minimised; the MP3 5 s; keeping them 4 s (77 MB). A film of one memory: 2 s for four of them. 240 separate files in a random order,
their names saying nothing: 6 to 8 s, each on its own memory and kept byte for byte. The film told by its titles alone, in a Chrome
beside a test server: 24 to 29 s (466 pictures), and 76 s with the hiss (1,367).

**A lost connection.** With very many requests one after another Windows turned a new connection to the app's own server down now and
then (2 of 3,392, and once 4 of 1,600; each after a second, the server never hears of it; the cause was not found, and a plain client
making 16,800 never saw it). So the import's requests are asked again, up to three times, and asking twice changes nothing. A file's own
length and bytes are asked for again as well: before that, one of many files could be called one that cannot be played.

### The picture of what a memory is about

The official app shows one over each memory's text, with the title across its foot. Nintendo's pictures are in no file here and not in this app;
the player's own film has them. So since 2026-12-28 the import takes each one out of the film, takes off what is written on it, and keeps it
beside the sound, in the player's own folder (`web/voicepic.js`, `voiceread.page`, `voicefiles.Import.page` and `add_scene`). Measured on two
recordings of all 240 at 720 lines, whose pages are 325 and 343 pixels wide, in line distances P of the text (37.25 and 36 pixels):

- **The page.** Its left edge is 0.56 P left of the text, its right one 8.17 or 8.98 P to the right, within 0.05 on every page. The picture stands
  still on it, from its top edge on; the title and the text scroll over it, and a page stays where it is all through its telling (12 of them,
  ten moments each). 1.3 s into the memory 234 of 240 are not scrolled in one recording, 81 in the other, whose others are up to 3.57 P up.
- **The picture's foot** fades into the page's ground: whole down to 4.9 P above the first line of a text that is not scrolled, half at 4.4, gone at
  3.75. Taken down to 4.6.
- **The title's** one line stands 4.35 to 3.65 P above the first line, each further one 0.71 higher, the area's small line 0.51 above them and up to
  7.6 P long.
- **Scrolled up**, the whole picture goes paler: it gives 0.2287 of itself to the ground for each P (214 memories, one recording's against the
  other's). That is taken out again; with more than 0.7 of it gone (3.06 P) no picture is made.

**Where the page stands** is told by its text, read as for the words: its left edge, its line distance and its first line, which is right on all
480 pages, held against a reading at twice the size. What helped: the lines of one text are of one size, and a line on the same steps above
the first one read belongs to it. That it is the official app's page is told by the cross at its top left corner, looked for by its shape
(`voiceread.cross`): found on all 480, at least 0.41 alike, 5% of them under 0.68, half over 0.85, while 2,880 looks elsewhere came to 0.64 at most.
One picture alone is not sure, so the pages of a film must have it at one place: at least three of them and half of all, and 0.6 alike or more in the
middle one of these; what is under 0.4 is no cross. (Until the review of 2026-12-28 any sign that three pages had at one place would do. The
two recordings' own pages, taken three at a time, are refused once in a thousand by this, four or more never.) Windows reads it as a letter on 59 of the 480
only. The title was read on 223 and 227 of 240 pages and the area's line not on 79 and 31: where they are not, the measured places above are taken.

**What is looked at.** One moment of each memory, 1.3 s into it, and up to three others where no page is seen there. But only a page that is not scrolled
yet says how far the film's others are, and in a film of a few memories there may be none among those: so a film of fewer than ten is looked at at all four
moments, and each picture is taken from the least scrolled page at least a second into its memory (before that a film may still blend in from
the memory before). Where all of them are scrolled at every moment, the page's width says how far: a text that is not scrolled begins 0.907 and 0.917 of
that width under the cross in the two recordings, whose pages are 9.5 and 8.7 P wide (`VPAGE.tall`, 0.912: 0.05 P off in both; taken only for pages 8.3
to 10 P wide, as nothing is known of others). Tried with pieces cut out of both recordings with one, two or three memories in them: their 14 pictures are of the
same size as those the whole recordings gave, to two pixels. A film that has shown no page in a dozen memories is of another kind and is left: one of all 240 cost 960 looks. The app's log
gets one line of all this, with the first error (`voicefiles.seen_line`), so that a player's report tells why there are no pictures.

**What is written on it** is near white and thin: in the title's strip and the area's, whatever is lighter than the picture without its light parts
narrower than 0.17 P (a morphological opening), with a rim of 0.09 P for what a film leaves round its letters; and the cross with its
shadow. Those pixels are made anew of the clear ones round them, each counted by 1 / its distance to the fourth. Where the text stands elsewhere in the other recording, that one
shows what was under the letters (147 pages): there the new pixels are 15.1 of 255 off on the average, the untouched ones 12.0, which is what the
two films differ by themselves. Masks grown from sure strokes, and smoothed or straight fills, were no better (15.2 to 15.3). It takes 0.04 s for a page
326 pixels wide, 0.15 s for one of 489 (a film of 1,080 lines) and 0.28 at most, as a picture is made 600 wide at most.

**What comes of it:** 240 pictures of 240 from one recording and 238 from the other, where two pages are scrolled 3.15 and 3.57 P up
(Zelda 20 and 31). For all of them it takes 18 s to look and 22 s to cut (70 s in all with two imports at once), and they are about 9 KB
each. A film whose pages do not look like this gives none, and its sounds and words come in as ever. `spike/test_voicepic.js` draws such
pages round a made-up picture in a hidden browser and compares what comes out with that picture.

### A picture the game takes itself

A trial of 2026-12-28 on the main recomp (game 1.4.3), nothing of it in the app: the player asked for the memories' pictures without having to bring any. The
official ones are pictures of the game itself at each place. Of the 238 looked at, about 25 show a person, an animal or something that moves, the others a place or
a thing that always stands there. So the game can take them again, once its camera stands where theirs stood. It played by itself for this
(`spike/gamerun.py`: in the background, on a copy of the saves), and all of what follows was done from another process, with no change to its code.

- **The camera put anywhere.** The game's camera component takes an eye and a target of its own for one frame: three doubles each at +0x180 and +0x198, which its
  update uses in place of its pose and clears (the recomp's `runtime/freecam.c` names the fields, for its free camera). Written once a
  millisecond, the view stands still where it is told, in play and in the Purah Pad's camera. The component is found by its shape: eye (+0xe8) and target
  (+0x110) as doubles near Link, a level up vector (+0x128), then 0.1, 25,000, 0.8727 (a view of 50 degrees) and 1.7778 as floats: two of them, in 4 to 6 s over
  2.4 GB. The same pose stands once more 0x78 before each: taken for a component too, the writes spoil the real one's near plane.
  Its up vector (+0x128, three floats) is not always the world's: in some rooms and after some travels it leans, by 20 degrees in the hall of Lookout
  Landing, and the picture with it. The game adds an offset to it (+0x200, three floats): up less that lean keeps the horizon level (2026-12-29).
- **The photo.** The camera is on the ability wheel, one to the right of the top: L held, the right stick there. A takes the photo, A again keeps
  it: under a second later it is in the save's `album/`, 1280 x 720 whatever the window's size, without the HUD and without Link.
- **The time of day** is in the save's UInt64 0xEF10B80F, whose lower half is a float, the seconds since midnight (83,874.43 = 23:17:54). The hour (Int
  0x449B3BA6), the minute (Int 0x2106FA19) and the second (Float 0x878AEE40) are copies of it: right in all six slots, but changing them alone does nothing. With all
  four changed in the copy the game began at noon.
- **What stood in the picture**: the sages' avatars, gone with `PlayerStatus.Companion.<Wind, Fire, Water, Electric, Soul>.IsSummon` at 0 in the copy; and the
  Travel Medallion's ring where Link was set down, so he is set down behind the camera.
- **Where the official camera stood**, looked for in the running game: its window's picture (340 pixels wide) against the official one by their edges in eight
  directions, each place measured against those round it, so that another light costs 1% while a wrong view is 0.27 to 0.68 alike. 61 views
  at random round the place, then small moves from the best four, whose changes tell the next one: 217 views in 51 s, 0.80 alike at the end, where a made-up
  game came to 0.97. A new view shows in the window after 77 to 105 ms with the
  game's limit at 120 frames a second (84 to 183 with 60): read sooner, the picture is still the one before, which spoiled the first search.

One place was tried, Castle Town's fountain (Zelda 14). The search came to the eye -252.5, 136.8, -401.3, looking 5.0 degrees west of north and 11.4 down, 1.2 times
enlarged: the same picture at a glance, though not the very spot (the castle's gate behind stands a little higher in the official one). The next day's better way
(the section below) has it: -255.8, 138.4, -392.4, looking 1.2 degrees east of north and 16.4 down through the game's own lens, 0.6 of the guide's pixels off.

### The memories' pictures, taken in the game

The player's decision of 2026-12-29: the app brings a picture of its own of what each of the 240 memories is about. They are photographs taken here, in the
game, at the place, from where the official app's picture of that memory was taken: that one was the guide, and nothing of it is in them. They
are in a repository of their own, `stonelantern/totk-notes-pictures`, with a table of where each was taken from (`cameras.tsv`); this repository and the
program hold none. `app/voicepictures.py` fetches the set once, in the background, when the app starts (12.9 MB: one zip, whose number, size
and SHA-256 are in `SET`), and keeps it in the data folder. Where it is not there yet the picture out of the player's own film shows as before, and the
narrator's portrait where there is none either. A new set is a new number: a release `v<number>` there, and `SET` here.

They were taken as the trial of the day before had it ("A picture the game takes itself"): the game played by itself on a copy of the saves, and everything was
done from another process, with no change to its code.

- **Where the camera stood.** Link is set down at the place by a travel. Then views round it go by, 30 a second (a view shows three or four of
  the game's frames after it was written, so a picture is filed under its view by counting those frames), at first 230 of them, none from under the ground (the game's own heights), and each is compared
  with the guide by the first stage of a learned matcher (RoMa, on the graphics card): how much of the guide is found in it, and whether it lies there as one picture would,
  enlarged, moved and turned; fog, sky and grass are found anywhere, in no order. Where nothing is alike enough it climbs from the best eight, turned, moved and zoomed as the map between the two says.
  From the view most like the guide the camera is worked out: more views of our own beside and above it, farther off by and by until most of what the guide shows is seen one or two degrees apart, give each of
  its points a place in the world (our own sharp pictures match each other to a pixel, so one match with the guide's blurred one is enough), and
  one camera alone sees those places where the guide has them (its place, direction and lens: P3P in random sets of points, then least
  squares). The view is set there, compared again, and so on until the guide's points lie on ours, mostly in two or three steps: 0.44 of the guide's 340 pixels off in the middle
  (median of 191 places), about 21 seconds a place, 13 to 15 of them the travel. The first way, which took the places from where the guide's own points were found in several of our views, failed on
  every second blurred guide. The other 49: 14 were set by eye or worked out from what stands where in the game's files (a bird, a small thing far away, a picture whose guide shows nothing sharp), the rest mostly by the likeness of the pictures alone (below); for seven of them the points had fitted from a wrong place (a balloon or a maze alike from several sides, a
  thing that stood elsewhere, somebody who moves), which only the eye and the likeness told.
- **The lens.** The recomp's factor for the field of view (its settings page, +60) multiplies the game's own angle, and that is not always 50 degrees high: 55 in some rooms and corners, 35 while
  someone speaks (a float of the camera component, at +0x13C). So what is held is an angle: the factor is worked out anew from the game's own whenever that changes. It was found late: nine of the first photographs were a tenth
  too large or too small, their cameras having been worked out with Link at one spot and used with him at another.
- **Alike from several sides.** A balloon (Kohga's 1) looks the same from each of its four ribs, and there are two: the points in its picture fit eight places. Views from all round both, aimed so that the balloon stands where the guide has it and
  rated as below, told the right one (0.64; the next best 0.50, and 0.17 where the points had put it).
  Two of the mazes are alike turned by half a circle but for a few walls: the points of the guide fitted from the wrong side as well (Rauru's 25, Zelda's 56), and a sunrise was taken for a sunset. The camera turned round
  the maze's middle by 90, 180 and 270 degrees, and each side looked at at some hours, showed it (Rauru's 25 is 0.81 alike from the right side, 0.64 from the other, and the sun stands on the horizon where the guide has it). What gave it away was the horizon: other hills, and the sun where it could not be.
- **Exact by the pictures themselves.** Laid on its guide, a photograph is rated by how alike the two are: the edges of both made even (what is brighter or darker than its surroundings, in units of how much that varies there), and
  compared where the guide is sharp (its lower part mostly is not); 1 is the same, 0 nothing in common. That is what showed the lens. Where another size or place of the photograph was more alike, the camera was looked for once more by this measure alone:
  70 views round where it stood, the best eighth of them say where to look next (its place, direction and lens; the world stood still, 30 views a second), half a minute a place. 41 places have their camera from it.
- **A level camera.** The game's camera has an up vector of its own (+0x128 of the component), and in rooms and after some travels it leans by up to 20 degrees; the official pictures are level.
  The offset at +0x200 is added to it: up less that vector, written while a view is held.
- **The light.** After a jump of the clock the light follows slowly, through the hours between; but an arrival by a travel with the clock already set has
  that hour's light at once (the same 0.1 and 10 s after it). So each hour tried is a travel. The clock is one float, the seconds since midnight, that everything else follows. The hour
  of a guide is told by its colours: the change of the upper and the lower half's colours from noon to each hour was measured on eight views at the castle,
  and tells for a photograph which hour would bring it nearest to its guide; that one is taken next, until they agree. The pink of the evening is 19:00 to 19:30.
  The last pass went over the 122 places in the open whose light the clock changes, all hours of the day under a clear sky and under an overcast one, rated by light and likeness together: 39 got a photograph nearer to their guide by it. Where the light alone was to be tried, without a journey for each hour, the world's own speed (below, "What moves") brings it round: after the clock's jump, 20 times as fast for 0.8 s leaves half
  a step of the 61.7 (of 255) that lie between the two hours' colours; at the usual speed it stays 3.6 behind, 60 times is worse, and 1.6 s at 20 once went 30 off. All hours of a place are one journey so. A guide's colours alone do not tell the morning from the evening: both halves of the day are tried, and the shadows' side decides. The sun goes behind clouds meanwhile, so the look nearest the guide is itself the photograph, not one taken again at that hour.
- **The weather.** Each region's chances are in `Pack/Bootup.Nin_NX_NVN.pack.zs`, `WorldMgr/ResClimate/*.game__wm__ResClimate.bgyml` (52 climates;
  the weather of 18 changes): in memory seven ints (`BlueskyRate`, `CloudyRate`, `HeavyRainRate`, `RainRate`, `StormRate`, `SuperHeavyRainRate`,
  `ThunderRainRate`), `BlueSkyRainType` (a shower out of a blue sky) four bytes before them, and after them a byte each for `BloodyMoonBluesky`, `DayLockBlueSky`
  and `NightLockBlueSky`. The chances count only when the weather is next drawn; the two last switches at 1 make every hour clear at once. Dragonhead Island's storm
  (`RyutojimaSkyClimate`, thunder at 100) is left as it is: the official pictures have it too. With the rain's chance at 100 it snows where it is cold (Zelda's 24).
- **The world as the official pictures have it.** They show Gerudo Desert without its sand shroud, Riju on her throne, and Lurelin rebuilt, which the copy of the save had not. What stands somewhere, and when, is said by the map files
  themselves: an actor's `Presence` names a field or an expression (`BoolExp` in `GameData/GameDataList`, a little program: 1 and 12 read an enum, 0 a flag, 10 another expression, 2 is the value it is compared with, 3 and, 4 or,
  5 not). So for Lurelin: `TauraChallenge001_IsCompleted_Exp` takes the pirates, their smoke and (with `UotoriPirateShip_Broken`) their ship away, the enum 0x21BDC7F0 at `Complete`; `Uotori_RevivePlan_Groundwork` and `Revive_Inn`, `_LeaderHouse`,
  `_PrivateHouse`, `_Restaurant`, `_TreasureShop` put the houses up, `Uotori_RevivePlan_ActorCreateControl` and `Revive_FinaleEvent_Finish` the people. For the desert: the enum `Step_SageOfGerudo` at `Complete`, with the flags its story sets on the way
  (`SageOfGerudo_ClearAfter`, `_PyramidBoot` and the like). All of them only in the copy.
- **A quest's state, for one picture.** Some of what the pictures show is there only before, during or after one quest, and no save has it all at once. The
  running copy's own fields are written instead (each found by its hash: "Finding a field"), while Link is far away: the game asks who and what is there when it
  loads a square of the map, so he then travels in, the photograph is taken, and the fields are put back. Which field it is, is said by the same `Presence`, and where
  that has none, by the square's own logic (`Logic/F-3_….logic.root.ainb` and the like: their strings name the actors they make and the fields they ask). What was needed: the golden horse
  at its stable (Zelda's 26: the enum 0x19D011D4 at `NotReady`) and the smith's great sword (80: 0x7617E941, the same), both gone once their quests are done; the mud over the
  Zora's reservoir (100: `SageOfZora_WashAroundVillageSlime` and `SageOfZora_WashZoraDungeonSlime` at 0); the snow on Hebra's mine (Kohga's 43: `Step_SageOfWind` at an early step,
  `SageOfWind_IsRitoVillageSnow` 1); the isles in the storm (Rauru's 33 to 35: `GotoFironeZonauRemains_ZonauRemains_AppearsSkyIsland` 1, the enum 0x3D31691E at `Complete`, under a sky that
  is always cloudy); a shrine that has shown but not been opened (Rauru's 23: its enum at `Appear`), a switch whose lamp is orange until the shrine it calls has come (Rauru's 30: `SkyIsland0015_DungeonAppeared` 0), two constructs folded up asleep at their forges, as nobody has woken them yet (Kohga's 10 and 33: `IsActivated_Minus0013_NPCZonauGolem` and `IsActivated_Minus0018_NPCZonauGolem` 0, with Link twenty units away: nearer, a green
  circle comes up before them), the stone ring of a diving isle before
  anyone told of it, with the green light in it that goes out once the isle has been used (Rauru's 28: `DivingSkyIsland_Explained`, `DivingSkyIsland_HeardAboutDedication` and `SkyIsland0001_Activated` 0), the stone figure in the hall where Mineru's body was put together (Kohga's 35: all
  the `SageOfSoul_…` flags at 0), the gates of the horse race, which stand only while one is run (Zelda's 112: `MiniGame_HorseRace_CreateCheckPoint` 1), a postman out of the way of the well he stands before (43: `NpcRitoPostman008_Hide` 1), the white goats of Tabantha Bridge Stable, back with their keeper
  (36: `Tribune03_Goat_Comeback` and `Tribune03_IsAfterTalkHatago006` 1, `Step_Tribune03` at `Complete`). The band at Woodland Stable (Zelda's 74) came with nine enums at `Complete`, its horn player and its drummer too; its leader alone with his
  wagon, as the official picture has him, with no state of `Tribune16_*` that was tried.
- **The Depths before their light.** Some of the official pictures of the Depths were taken with the Lightroots there still unlit: black behind the poes (Kohga's 3), a Lightroot closed over its glow in the dark (2). A root's enum
  (`Close` or `Open`) written into the running copy changes the root's own model, but the ground round it stays as bright as it was, wherever Link is meanwhile: what is lit is worked out when a save is loaded. So the game was started once
  more on a copy of the save with all 120 at `Close`, and all 55 places of the Depths were taken in it too; Kohga's 2, 3 and 30 are from there, the others from the lit Depths, as their guides are.
- **Wind and haze** are in the same climates: `WindPower`, a float 564 bytes before the chances (at 30 a flag flies: Zelda's 65), and `FogType`, an int 580 bytes before them (`Mist` 0, `SandDust` 1 in ten of the 52;
  found by comparing the climates' records with the files, 2026-12-30). 11 photographs were taken in the mist and 8 in the dust, as their guides were; the others in their region's own (the column `haze`). The haze is at its thickest right after an arrival: the sun rising over the desert (Zelda's 57, 4:02) threw its rays, and their flares into the lens, only
  some four minutes of the game's time later (11 s at 20 times the speed).
- **An overcast sky.** Many of the official pictures were taken under one: the light is even, and the far hills stand paler. The chance `CloudyRate` at 100 makes it, and the next journey arrives in it. 18 of the photographs were taken in it (the column `sky` of `cameras.tsv`).
- **Who is spoken to.** Three look at whoever speaks to them (Zelda's 78, 134 and 138): Link speaks to them, standing beside the camera, and the view is held through the talk, whose text is left out with the HUD.
  While someone speaks the game narrows its field of view by 1.43 on its own account (measured by matching a picture of the talk with one of before it; the component's angle says the same), so the held view is widened by as much.
- **What Link puts down.** Two pictures show a Zonai device (Kohga's 27, a steering stick, and 37, a flame emitter at work). One that he takes out of his bag comes to stand ahead of him in the direction in which the
  game's camera looks, not the way he faces, and is turned that way: the emitter's middle 2.47 units ahead, the stick's foot 3.32. A blow switches the emitter on. The blue ring of an arrival lies on the
  ground for minutes after it, so he arrives outside the picture and walks there.
- **What stood elsewhere.** Two of the official pictures show a Zonai balloon where the game does not put it: on its stand (Kohga's 19), and with the stand some two units from their places (15). There the camera is that of what cannot be moved, the rack
  beside them: four corners of its grooves, their places in the world known from three of our own views, gave it (0.004 of the width off at most, the likeness then 0.63 where the balloon had led it astray at 0.05). The place of a thing is in memory some forty
  times, alone and in matrices; all of them written anew while the world stands still put it elsewhere. A thing at rest is drawn there only once Link has travelled there again.
- **What moves.** Dinraal over the Depths (Kohga's 45) was put where the official picture has it: of the four dragons' records ("Every marker's done flag, live (`gamedata.py read_many`, `server.py live_done`, 2026-11-06)": the
  position, and the speed just after it) the speed is written anew each frame while Link is near, but stays as another process writes it while he is far.
  So with Link far away the speed takes the dragon along its rail to a little before the place; then he travels there, and it flies past at its own
  5 units a second. With Link near it throws balls of fire, which one vertex shader draws (its id begins 56): left out as the HUD is. With Link
  far off there are none, but then the dragon is a coarser model. The doors of the castle's gate (Zelda's 1) are there only while he is near (87 units away they were missing), and he must not arrive between them: they fly off their hinges. The poes (Kohga's 3) stand where the map files have them (`MinusRupee_00`), so that camera was
  first worked out from their places alone, then by the likeness (above) once they burned in the dark, and of 90 pictures the one was kept in which their flames stand as in the official one. What walks, flies or swims is stood still for its photograph by the
  game's own speed of time: behind the frame-time object ("Link's stamina": [main+0x3ada848]) stand six pairs of floats from +0xB0, a speed and
  a wish for it (NaN: none). Each frame the game puts the wish, or 1, into the speed, and multiplies the first three (+0xB0, +0xB8, +0xC0) into
  the frame lengths that the world goes by (+0x20, +0x50 and +0x80; the first, +0x10, stays). A speed written over and over, faster than the
  frames come, is what the world runs at: at 0.001 it stands still while the pictures go on being drawn and the camera can be moved
  (found 2026-12-29, 1.4.3, by writing each of the twelve for an eighth of a second and reading the four lengths meanwhile). Of people, animals and machines that do something now and then a row of pictures was taken, and rated by the likeness above (the turning beams of Rauru's 10 and Kohga's 22 at the guide's angle; the golden horse of Zelda's 26, whose breath shows in the cold; the flower lady of Zelda's 110 shades her eyes every fifteen seconds or so, from 7 to 19 o'clock), of the animals two dozen each, and the best one kept; the deep fireflies of Kohga's 30 (`Animal_Insect_AI`) flee for good when Link comes near, and at their own place a deep Evermean wakes: they were taken where ten others gather, with Link 23 units away: the world stood still, the light of each
  found in views from four places (rays that meet), and a ring of views taken round each, until one stood as in the official picture; a carp's leap (Zelda's 131) was
  found by the white of its splash, looked for in every picture; the drifting balls of water at the Water Temple (Rauru's 18) and a stroke of lightning (34) were taken out of such a row of pictures too.
- **The dark.** The official pictures of the Depths are brighter than the game's window shows the same place. So a photograph of the Depths is made brighter by one factor in linear light: the one
  that brings the means of its 24 fields nearest to the guide's, where that is a tenth better than none (two, a bright thing before the dark, by eye), and never more than 3, but for a lake seen from high above it (Kohga's 52: 11; the column `brightened` of `cameras.tsv`). Four (Zelda's 131, Kohga's 14, 30 and 45) are a part cut out of a larger picture, whose camera could not be brought as near. Nothing else is done to any of them.
- **What only shows with Link near.** The stone ring of Rauru's 23 is lit green only while he stands in the area round it (6 units from its middle): he stands beside the camera there. A Gibdo's wing that lay in Zelda's 48 was picked up by him first.
- **What is left out of one.** The dead vines before the cave of Zelda's 60 are burnt away in the official picture, for good, as nothing in the save says: one vertex shader draws them (its id begins 94db4; found by leaving out a sixteenth of all shaders at a time,
  then a sixteenth of that), and it is left out as the HUD is.
- **What is not in them**: the HUD, left out by the recomp's own list of shaders to skip, and Link, who is set down behind the camera
  (streaks of light stand where he arrived for more than a minute; where they would show he arrives elsewhere and walks up). They are the game's window at 1920 x 1080, drawn at twice that each way, made smaller to 960 x 540.

### What is wrong with a sound, and where

The player asked (2026-12-24) that the app shows what is wrong with a recording, sound or words, so that it is easy to put right by hand.
`voicecheck.compare` says for one memory [kind, at, long]: its start or end is missing, a piece of it is skipped, it stops and goes on, it
is silent where the memory speaks, something else is heard, or it is another memory. The print is laid along the sound step by step by
the cheapest way (dynamic programming): each step costs how far its loudness is off, a step left out costs less than one that does
not fit, and every break costs as much as thirteen steps left out, so that only a real one is made. Then every step is compared with how loud
this very sound usually is at that step: echo, hiss and music under all of it are its usual. It takes about 30 ms a memory, 90 at most.

**A stutter is no fault** (2026-12-28). A second recording of all 240, a phone's, stops now and then in the middle of a word, for 0.05 to 0.16 s
(54 such holes in 45 memories; the first recording has 6 in 5), is late by as much, and right again after the next pause, which is shorter. Within
a memory it is so 0.07 s late or early (median), 0.16 in one of ten, 0.4 at most. Every word is there; but each step of the print was looked
for at its exact place, and the app said of 43 of the 240 that something was wrong. Now the steps are followed to where they are
(`voicecheck.followed`: up to 0.4 s from their place, each change of lateness at a cost of its own), a piece that is missing or passed over counts
from 0.35 s on, and something else is heard only where three steps in a second are louder than they should be. So nothing is said of any of
the 480 in the two, and half a second of silence is still told in 118 of 120. What that cost should be was measured: at 1.5, memories made
to stutter five times as often gave 21 false alarms in 240, at 1.0 seven, at 0.5 only 44 of those 120 silences were told.

Measured on the first recording, each memory made bad on purpose at a place chosen by a fixed seed (2026-12-24; these numbers 2026-12-28):

| What was done | Told, of 120 |
|:--|--:|
| the start missing for 0.5, 1, 2, 5 s | 120, 120, 120, 120 |
| the end missing for as long | 120, 120, 120, 120 |
| stopped for 0.5, 1, 2 s, then going on | 119, 120, 120 |
| silent for 0.5, 1, 2 s while it goes on | 118, 119, 110 |
| 0.5, 1, 2 s skipped | 117, 118, 107 |
| a tone over it as loud as the voice, 0.7 and 1.5 s | 33, 103 |
| a tone twice as loud, 1.5 s | 120 |

Most of those not told as what they are lie a word or two from an end: all up to that end is then said to be missing. Places and lengths are
right to a tenth of a second. The same 240 whole, in seven qualities (as they are; very quiet; in a room with echo and hiss; in a far one; their
loudness levelled out; music 20 and 10 dB under the voice): nothing is said of any of the 1,680.

**One that is not there whole is still known** (`voicecheck.find`). `voicematch.find` compares whole courses: of eight memories spoilt in a
recording made for a trial it knew four and did not speak of the others. So where no whole one is, windows of 4 s of every print are
looked for, and the print goes on from there both ways as long as that saves something. 1,200 memories spoilt in fifteen ways (cut to a
half or a third, 2 or 5 s missing at the start, 3 at the end, stopped for 1.5 or 6 s, 2 or 5 s skipped, 2 s silent; halves in a room, a far
one, with music, levelled out), eight to a recording and 1.5 s apart: 1,170 known surely, 17 perhaps, 13 not, none taken for another. Where they begin
and end is right to 1.5 s in 1,070 of the 1,170; the others keep what lies past a long silence out, or a little of the next one in, and can be moved by
hand. Speech that is no memory (the recording backwards, and its breaths shuffled, 40 minutes each; the first in a far room; the second
levelled out): nothing in the first two, one place taken for a memory in the third, four perhaps in the fourth.

One that is known by its whole course is taken for whole only where both its ends are its own (`voicecheck._whole`): its first and its last two
seconds, followed as above and each change of lateness counted, may be 3.3 decibels off on the average. The 466 whole ones of the two
recordings are under 3.0; of 1,440 whose first or last two seconds were made another memory's, none was under 3.2.

**The words.** The code says only whether a whole text is right (one code for each memory, slow to try: the player's rule). What helps to find
the mistake comes from elsewhere: every word of a memory's text that the game's own English texts never use is shown, those first and
alone that are one of Windows' usual misreadings away from a word they do use. With one letter misread on purpose in one of the 240 texts, 718
times in all, the word is pointed out in 712 (0.07 others beside it on the average). And all 240 begin with a capital letter and end with
a sign, so that a text that does not has lost something there: the page says so (Zelda 58 of that film, whose last word it never shows). Whether a
text is in English at all is told by the same words: of each memory's at least 0.91 are the game's, of the game's own texts in seven other
languages at most 0.59.

**Putting it right** (`web/voicefix.js`; the book's Voice Memories page, "N to put right", "Fix"; the import's list, "Put it right"). Each fault
is a sentence with a place to hear it; the sound is a wave whose two ends can be dragged, moved by tenths and heard; where the recording has more
of the memory than was taken one press takes that. For that a memory is cut out of a recording with up to 4 s more on both sides
(`VOICE_SPARE`), and its entry says where in its file it begins and ends ("from", "to"); the times of its lines are the file's, so that moving an
end moves none. Words are written and checked there, and the moment each line begins is set by pressing as it is heard: a press comes late, so the
line begins where the voice last set in up to 0.8 s before it. A fault that is no fault can be called fine.
Tried in a hidden browser on a scratch server (2026-12-24) with a recording of eight memories, six of them spoilt (the start or the end
missing, a stop, a tone over the voice, a piece skipped, a silence): all eight found, each of the six with what was done to it and where to 0.3 s,
nothing said of the two whole ones; kept, listed, opened, their ends dragged with a real mouse and put back by the one press. The film of all 240 in 33 s: no word of a fault in any sound, 239 texts right, one listed.

**Another memory's sound under this one's name** (the player's file, or ends dragged onto the neighbour). Laid along a sound that is not its own a print still
fits here and there, and `compare` alone then speaks of missing pieces: in 23 of 720 pairs of the recording's memories. So where something is
wrong, the page's comparison (`voicefiles.heard`) also asks `find` which memory lies there: all 720 are then named as the one they are.
Where the recording holds both, one after the other, the neighbour's stretch is named each time (238), and the place of the wanted one is right each time
(236: two are not beside each other there). The other way round, none of 1,600 spoilt memories is said to be another one, and of the 240 whole ones nothing
is said. It takes about 0.13 s.

### The subtitles, as the game writes the voice in the temples

The Compact window's subtitles are the game's layout `MessageDungeon_00` and its animation `In` (30 frames a second;
`UI/LayoutArchive/Common.Product.140.Nin_NX_NVN.blarc.zs`), at half its size:
- the text (132, 250, 234), clear at frame 10 and full from 50 to 160, gone at 190, with shades in (12, 64, 0), slowly growing to
  1.1 over 270 frames;
- a white flash as it comes and goes (`P_OverRay_00`: 0 at frame 2, full at 22, 80 of 255 from 42 to 140, full at 160, 0 at 210),
  and a light (0, 195, 149) through a drifting cloud (`Kumo64_00^r`);
- behind it the shade `MessageSh_00^s` (a quarter of 443 x 223, mirrored) in (0, 166, 163), and nine ancient letters of the
  fourteen `Ancient2_*` in (0, 193, 106) with a glow, drawn at random each time; going out they grow to 1.16.

Lines come faster than the game's (0.5 s in place of 1.3), as spoken lines follow each other every few seconds. The game's
fonts are kept for the Latin scripts (`importer.FONT_RANGES`): Japanese, Korean, Russian and Chinese words are drawn in
Windows' own font.

### Two windows, and a window behind the game

- **One of them sounds.** What plays is one record in the windows' shared storage, and the window whose name stands in it sounds.
  At a `storage` event a window reads what stands there now, not what the event brought: of two written at the same moment
  Chromium tells each window of the other's, and by that both would fall silent. A second key says which window chimes.
- **A minimised window holds its first sound back** (WebView2 159, 2026-12-23): in a window that is hidden and has played nothing
  since it opened, the browser puts off loading any sound file until the window is shown (it stays at `loadstart`). Behind
  another window it plays either way (WebView2 calls a covered window visible). The chimes are not files of an `<audio>` and
  sound at once. A muted tenth of a second played while the window was seen lifts it, but only in a window seen for about
  a second: minimised sooner, as when the player goes straight into the game, the browser stops the muted file and the next
  memory found stays silent (seen in the packaged program). A live stream has nothing to load: an `<audio>` with an
  AudioContext's `createMediaStreamDestination()` plays within 1 ms, muted, in a window never seen, and after it a file
  plays 51 to 67 ms after it is asked for. So the page plays such a silent stream once, as soon as the player has sounds
  (`voiceplay.js voiceWake`); checked with the program minimised at its start.
- Sound without a click needs `--autoplay-policy=no-user-gesture-required` (`totknotes.SOUND_ARGS`): the browser's rule is
  that a page makes none until it has been clicked.
