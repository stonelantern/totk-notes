# TotK Notes: working notes for Claude

A companion map app for the TotK PC recomp (game 1.4.3; the recomp 0.5.4 since 2026-12-23, whose program totk.exe is the first built anew
since 2026-11-01: checked on the game on 2026-12-24, all but a longer ride and a falling stamina (docs/RESEARCH.md "The recomp 0.5.4", at the end of
"Game versions"); every earlier check ran on the one program of 2026-11-01, under the kits 0.4.0 to 0.5.3 ("The recomp's `VERSION` and
the program that runs", there too); `assume_focus` 1 by default since 0.5.2; this PC's folders are in `CLAUDE.local.md`, kept out of
the repository), in the spirit of Nintendo's Zelda Notes. It also works with UltraTears (its own folder, `UltraTears.exe`,
main at 0x800000000): `app/totkfmt.py` GAMES holds both folder layouts; saves and live data follow the one running. Read this first; read `docs/RESEARCH.md` (the full technical record: formats, offsets,
how each thing was found) only for the section you need, and `PLANNED.md` for the backlog and measured performance.

## Goals and rules (from the user)
- Mimic the game exactly, built from the game's own files and code (icons, animations, colours); never invent looks.
  The game's files and code are the source of truth; recordings and screenshots only prove that the work matches (user, 2026-11-11).
- Work on any build of the game / any recomp that runs it: find things by signature or by matching the save, not by
  fixed offsets (app/gamecode.py relocates globals; app/gamedata.py finds save fields live by name).
- No changes to the game's code unless the user agrees (a code patch for the Daily Bonus was offered and parked).
- Keep the UI uncluttered: new features go where the player already looks (tabs, cards), not more legend entries.
- Approximation is the very last resort (user, 2026-11-13). Take a value from the game's own code, files or live state;
  where a version has to be searched for, the search is measured and verified so that the result is exact once it has
  finished, not a guess kept running. A calibrated constant (a delay, a radius, a threshold) must say how it was
  measured and by what: a human pressing a key is not a measurement of a loading screen (it scatters by a second).
  A game version the app cannot be exact on is shown as experimental, and the app walks the player through a short
  test that lets it map what it needs; the report feature (`gamereport.game_report`) must carry everything needed to find
  the cause of a problem from a player's report alone.
- Never send the user's email to any service.
- Allowed: moving Link in the game for tests (`spike/gamerun.py`: by itself, in the background, on a copy of the saves;
  `spike/gamectl.py`: with the game in front), downloading needed tools.
- In-game steps only the user can do (open a menu, place/remove a medallion, save): take a snapshot, ask with
  AskUserQuestion, then diff. This worked well (see "Finding a field" below).
- The user wants plain-language explanations of results; measure before and after for performance work.
- Notes never go stale (the user, 2026-12-17). When something is done, tested (by Claude or the player) or released,
  change in the same turn every note that still calls it open, untested, left or next: search CLAUDE.md, PLANNED.md
  and README.md for its name and for "left", "to do", "not yet", "still", "waits", and rewrite or mark DONE what they
  say. Adding a "done" sentence beside the old "left" one is how three notes went stale over 1.2.0 (CLAUDE.md called
  fast travel unchecked on 0.5.2 ten days after it ran there). `PLANNED.md` "Release roadmap" is the one list of what is
  open; a release ends by bringing it and "Where things stand" (below) up to date, and `spike/check_notes.py` (run by
  `run_tests.py`) fails while either is behind `updates.RELEASE`.
- Keep `Features and Test Checklist.html` current: whenever a feature is added, changed or fixed, add or edit its item in the `DATA` list in the same turn (a new stable `id`, flag `g` = needs the game running; no "new" tags, the user tests in bulk), so the user's ticks, flags and notes (kept by id in the browser) survive.
  Every string in `DATA` is a single-quoted JavaScript string: an apostrophe inside it must be written `\'` (a bare one,
  as in "the game's", ends the string and the whole page shows no checklist: it happened three times, 2026-11-13). Write
  the row's text in a script file with `\\'` (or edit with the Edit tool) and ALWAYS run
  `build/venv/Scripts/python.exe spike/check_checklist.py` after touching the file; it must say "no problems".

## Layout
- The server, split 2026-11-23 (audit step 9; each module's docstring says what it holds):
  - `app/server.py`: HTTP only (the routes, the key and cookie guard, prefs, serving files), starting (`init_data`,
    `warm_live`, `serve`, `scratch`).
  - `app/appstate.py`: the shared state (`STATE`, `TILES`, `SETUP`, `CACHE`, the prefs/layouts/guide files,
    `game_root`). Every module reads it as `appstate.NAME` when used, never `from appstate import`: tests and `scratch`
    set it there.
  - `app/savefields.py`: the save fields' hashes and pure helpers. `app/savestate.py`: `SaveState` (a slot's
    progress).
  - `app/livegame.py`: `class Live` (reading the running game) with the one `LIVE` and `LIVE_LOCK`.
  - `app/livedata.py`: what the page is sent live (`LiveFeed`, `live_done`, Hero's Path, `live_sample`).
  - `app/health.py`: the status list, failures, official/experimental and the guide.
  - `app/mapmarks.py`: stamps, pins, the Autobuild put-in and `write_proof`.
  - `app/gameassets.py`: rails, the map-open effect, part models. `app/gamereport.py`: Game setup answers and the
    report.
  - Modules import each other as `import mod` and use `mod.NAME` at call time (import loops are fine that way).
    Patch a name where it lives: `testkit.patched` refuses a name its object does not have.
- `app/totknotes.py`: the launcher (pywebview windows: main + compact `?compact=1`). `app/hotkey.py`: the Compact
  window's hotkey (RegisterHotKey in a thread of its own; `totknotes.compact_toggle` shows the window without taking the
  focus; config.json "compact_hotkey"; `spike/test_hotkey.py`). The window opens on top of the game unless its button was turned off
  (`totknotes.compacttop`; by the hotkey always on top; `web/notes.js`, `spike/test_compactwindow.js`). An open window's property is never
  set through pywebview from another thread: `w.on_top = ...` could stop the whole app (docs/RESEARCH.md "The Compact window on top").
- `app/updates.py`: the update in one click (2026-11-24) from the GitHub releases of `stonelantern/totk-notes`, and
  `RELEASE`, the version's only number (build.py writes it into version.txt; docs/RELEASING.md). Its
  docstring's contract between versions (the asset `TotK-Notes.zip` with its `.sha256`, `--finish-update <pid>
  <folder>` handled at the top of `totknotes.main`, `update/result.json`) is frozen from 1.0.0 on: the installed
  version runs the first half of every later update. `spike/test_updates.py` checks every case on a made-up
  release; `spike/update_e2e.py OLD_FOLDER NEW_ZIP` swaps two real builds in a temporary folder (windows hidden by
  `TOTKNOTES_TEST_HIDDEN=1`; `--rollback` with a build made to hang). The organization, repository and asset names
  are frozen with it: renamed, every installed copy would refuse the downloads. From the first release on, every data file the app keeps (prefs.json, config.json,
  layouts.json, guide.json, the notes) must still be read by the next version: the "no old formats" rule of before
  the release ends there.
- `app/gamesetup.py`: finding the game folder at start and the picker for a game the app has no layout for (also the panel's gear, `gamereport.game_choose`).
  The panel's gear shows the Game setup cards in the panel's place (Game, Saves with Change..., Program); a saves folder the player
  chose is kept in config.json "saves" and `totkfmt.save_root` / `save_files` follow it (`spike/test_saves.py`). The recomp is installed
  two ways: by RecompLauncher (`game/` inside the recomp's folder in its library), or by hand with GitHub's setup (straight into the folder the
  player names; the setup's own is often deleted). `totkfmt.find_games` takes the game's folder, the recomp's or one they are in;
  several games are the player's to choose from. A folder that
  held the game and now holds it in one inside it (RecompLauncher's `game/`) is followed by `totkfmt.game_at`; the saves of the
  recomp's four players by `profile_dir` in its totk.ini (`totkfmt.ini_value`, `_of_profile`). Never put `'profile'` or the
  game's folder together by hand: `save_root`, `cache_root`, `appstate.game_root`.
- `app/builds.py`: the layout of each measured game version (1.0.0: Weeping of the Empire; 1.1.0 and 1.2.1: the main
  recomp built from them), found by build id; 1.4.3 is `livegame.Live`'s class constants. A new version = a new row, measured as in PLANNED.md.
- `app/firstrun.py`: builds `cache/` from the game's files; a build that stops goes back to the earlier game (`fall_back`, `spike/test_fallback.py`: a wrong game folder once left the app unable to start).
- `app/gamecode.py attach` + `memprobe.GuestProc`: a port that keeps the game's memory in one window (SkyboundTOTK:
  4 GiB at host 0x100000000000, 32-bit game addresses) is read by the game's own addresses; open a game with
  `gamecode.attach(mp.Proc(pid))`, not `main_base` alone. The second riding word and the fast-travel word are the
  upper halves of pointers (docs/RESEARCH.md "Game versions"): read with `Live._pointer_set`, never compared with 1 or 16.
- Pins, stamps and Autobuild put-in: on 1.4.3 at its measured places; on every other build by the fields' names
  (`gamedata.field_places`, `livestamps.NamedMarks`, `autobuild.NamedLive`), read freely, written only after
  `mapmarks.write_proof` (what the names lead to equals a save slot, with Link in the world). The saves on this PC are
  test saves: no copy is needed before a write test (user, 2026-11-13). The game removes a pin once Link is within 20 m of it (docs/RESEARCH.md "The
  map's stamps and pins"): place a test pin farther from him. `spike/test_marks.py` checks it offline; `spike/markscheck.py`
  compares names with measured places on the running game (reads only).
- `app/autolayout.py`: a build with no row has its layout worked out from the running game (docs/RESEARCH.md "Game versions"),
  kept in `layouts.json` once Link walking confirmed it. Link is looked for only in a loaded world (the map's name
  is there) and taken only with his camera beside him: at the title screen and while a save loads the camera's own
  transform is what the most places hold, and it was taken for Link (1.1.0, 2026-11-13). A search is good when made
  in play; test a layout change by starting the game with a test server already up (title screen, then a save).
  A layout kept by an older search is the likeliest cause of a live feature missing on a worked-out version: copy
  `cache/layouts.json` to a scratch file for the test server, as `PREFS_FILE`, and set `autolayout.VERSION` when the
  search's rules change. `python app/autolayout.py` compares the search with the row on the running game; `spike/test_autolayout.py` checks
  it on a made-up game. `TOTKNOTES_NO_ROWS=1` makes a server treat every build as unknown (set `appstate.LAYOUTS_FILE`
  to a scratch file with it, as `PREFS_FILE`). A test server samples the game only while something asks it to
  (`/api/live` or the stream): poll it during a play test, and log every `autolayout.discover` result (wrap it).
- Official and experimental: only valentderah's totk-pc-recomp with game 1.4.3 is official (`health.is_official`: the build id, the program totk.exe and anything the recomp's setup leaves in its folder, `totkfmt.made_by_setup`; the release number does not matter; the "main recomp"); every other game,
  version or recomp is experimental and its status list opens with the guide's steps (`guide_of`, kept per build in
  `guide.json`; `spike/test_guide.py`). Being experimental turns no feature off (the player, 2026-12-24): what a feature needs is
  looked for in the running game or program, and where it is missing the status row says why. A test server must redirect `appstate.GUIDE_FILE` to a scratch file.
- A new release of the recomp builds the game's program anew. Every reading is of the game's own memory and does not depend on it; fast
  travel gives the game pointers to five of its functions, which must be in the program's own table (`fasttravel.CODE_POINTERS`,
  `_lacks`: looked for before Travel is offered). After an update: `spike/gamerun.py`, and the list in docs/RESEARCH.md
  "The recomp 0.5.4". A travel may begin in the world or inside a shrine (`livedata.TRAVEL_FROM`). Travel is offered on any recomp of
  game 1.4.3, 1.2.1, 1.1.0 or 1.0.0 whose program has them (UltraTears too, at its own main address), and on no other version. The three older
  ones go another way, `fasttravel._paired`, since they write the two words that 1.4.3's borrows themselves; their places are in their rows
  of `app/builds.py` ('travel'), measured one by one (docs/RESEARCH.md "Travel on game 1.2.1, 1.1.0 and 1.0.0"; `spike/test_travelpair.py`,
  `spike/travel_pair.py`). What the game may still be reading there is taken back once it has begun new frames (`Game.begins`), never after
  a time: it can stand still for any.
- Fast travel follows the loading screen's own frame counters, read from the game (`app/loadingfade.py`, the live reading's
  `load`, docs/RESEARCH.md "When a fast travel shows"): the UI manager's table (found through the code that asks for the screen's
  id, 0x012EA343), the screen's entry, its animation controllers matched to the running game's own `pai1` data, each
  frame a float at +0x20 that rises 30 a second. The page starts each animation from the frame the game is at
  (`noteLoad`, `travelStep`); the map change is fitted into the screen's Out when the load ends early (`mapChange.squeeze`),
  and starts 23.4 frames after the Warp where its own counter does not move. Read on 1.4.3 (UltraTears too), 1.2.1, 1.1.0 and Weeping of the
  Empire; a build whose class layouts differ is not read and says why in
  the report and the status row "Fast travel timing" (experimental), and is then timed from the moment the position
  jumps (web/travel.js TRAVEL: approximate, the Warp began 1.0 to 2.2 s after the screen opened while the jump comes
  0.5 to 0.9 s after it, so no delay is right for all). The jump is the copy of Link's position beside the map's
  name (`Live.AHEAD`, docs/RESEARCH.md "Game versions"; a new row needs it). Human key presses were not a measurement of any of it.
- The game folder's files are listed at every start (`totkfmt.RomFS`): with loose files (SkyboundTOTK, 304,207 of
  them) that took 24 s through os.walk and takes 0.7 s through os.scandir (`_files_under`). Time the start with a
  profile before blaming new code.
- Link's map layer is the game's own, not his height (a sky island stands as low as 423): the newest Hero's Path
  point's layer while it is at him (`livedata.link_layer`, sample key `layer`; the page reads it through
  `view.js layerOf`, which takes `pos.layer` first), else the nearest ground (`mapmarks.ground_layer`). Markers outside
  the game's `Sky/` files go by the nearest ground at heights both layers share (`importer.Import.layer`).
- `app/dungeonmaps.py`: the temples' and Hyrule Castle's own maps (`UI/Map/LargeDungeon`, docs/RESEARCH.md "Dungeon
  maps"): each dungeon is in the files twice, as a scene of its own (`Banc/LargeDungeon/`, not played: the importer
  leaves it out) and as the copy placed in the world (played); the maps are drawn round the scene, so a world point
  goes to a picture's pixel through the copy's turn and shift (worked out by pairing the two) and 6 x MapImageScale
  pixels a unit. An area's Translate is the middle of its bottom, its Scale its half size. `web/dungeon.js` shows them
  (`state.dungeon`; the view stays north up and the picture is drawn turned, as the game's frame dump showed); a fast
  travel changes it at the map change's black (`dungeonArrive`); `spike/test_dungeonmaps.py`, `spike/test_dungeon.js`.
- `app/places.py`: the places Link is inside, read from the game's own `LocationMgr` list (docs/RESEARCH.md "The current place"):
  found in any build by the string 'LocationMgr', its name method and vtable slot, validated by the object's structure
  (`places.parse`); `spike/test_places.py`. It also holds a live base location (a `MapArea_*` string that follows Link and changes where
  the area grid does: docs/RESEARCH.md), not used. `app/areagrid.py`: the card's
  region line, the game's own map area at Link's position from `Ecosystem/FieldMapArea` (app/areas.py; the grid is the field, one unit a
  cell, x -5000 to 5000 and z -4000 to 4000, not the map picture's 12,000 x 10,000); the
  nearest region label is only the fallback where that grid is not read; `spike/test_areagrid.py`. Every icon's card and the search name
  that area too (`web/search.js regionOf`: the marker's `region`, or for the icons the page makes itself what `/api/areas` says, `nameAreas`);
  the search alone also knows the large name nearest and the region (`regionWords`; docs/RESEARCH.md "The area on an icon's card").
- Voice memories (1.5.0; docs/RESEARCH.md "Voice memories", and PLANNED.md "Voice memories" names each departure from the
  official app): `app/voicememories.py` (the 240 places of `voice_memories.json`, what is found, the sensor;
  `MEMORIES.note` runs at every live reading; the places, and how near each is found, are made by `spike/voice_merge.py` from what each memory is
  about, `spike/voice_subjects.tsv`: for 121 the middle of that thing in the game's files, for 25 of these the official app's own icon), `app/voicefiles.py` (the
  import of the player's recording or sound files, copied with their pictures
  into `voices/` and named in `voice.json`, both the player's own: no build of the data may touch them), `app/voicematch.py` (which
  memory a sound is, by its loudness, and whether a text is right to the letter: `voice_prints.json`, made by
  `spike/voice_prints.py`), `app/voicecheck.py` (what is wrong with a sound and where, one of which only a part is there, words perhaps
  misread), `app/voicepictures.py` (the app's own picture of what each is about: photographs taken in the game, in a repository of their own,
  `stonelantern/totk-notes-pictures`, fetched once at the start; docs/RESEARCH.md "The memories' pictures, taken in the game"), `app/voiceocr.py` (what Windows
  reads English with on this PC, and the button that has it add that), `app/voiceread.py` (the words read off a film's picture with Windows' text recognition, through
  `winrt`, and where the official app's page stands in it), `app/bwav.py` (the game's BWAV sounds, for the sensor's chimes). The page: `web/voice.js` (places, icons, sensor, the
  line of the game's noise meter that the voice moves round its icon, the book's page), `voiceplay.js` (the player, one record both
  windows share through localStorage; how loud it is told at any moment, `voiceLoud`; the found sheet, the journey, the
  subtitles), `voicemedia.js` (sound and pictures out of a film or a long recording, in pieces, with `mediabunny.min.mjs`, MPL-2.0,
  as published), `voicepic.js` (the picture of what a memory is about, cut out of the player's film and freed of its letters: docs/RESEARCH.md "The picture
  of what a memory is about"; shown only until the app's own are there), `voiceimport.js` (the import's steps and its list) and `voicefix.js` (a memory put right by hand). How near a memory is found
  is its own: 7 units from a thing, as far as a larger one reaches, 15 in a wide place; the nine told in a house with walls only inside it (`beyond`: an outline and two heights from the game's models); for 24, which a guide's own coordinates would miss, also within 7 (`FOUND_NEAR`) of where the guides stand. The
  sensor's two distances are the player's (40 and 100: `voicememories.SENSOR_NEAR`, `SENSOR_FAR`). The repository carries narrators, numbers, titles, places, areas, and
  of each English memory a loudness curve and ONE code of its whole text, never Nintendo's sound or words (nor codes of
  lines or words, which could be tried one by one), and no picture of a memory: ours are in the repository of their own, and the official app's nowhere; tests use made-up texts, and neither notes nor the app's wording say where
  recordings can be had, nor name a video something was measured from (the player, 2026-12-24). A minimised WebView2 window holds
  back its first sound file (`voiceWake` lifts it); test pages play aloud: mute `voiceAudio` and `vimpAudio`, and empty
  `voiceChime`, at each load. A hidden Chrome plays no sound without a click
  (`--autoplay-policy=no-user-gesture-required --mute-audio`).
- `app/frametime.py`: the game's frame-time object, whose scaled frame length the HUD's stamina wheel times its red
  sprint stretch with (`web/stamina.js gaugeSpeed`, docs/RESEARCH.md "The rest of the HUD's wheel"), and whose unscaled
  seconds (they run on while the map stops the game's clock) time the marks' settling (`mapmarks.settle_seconds`: the
  game's Stamp Box, `livedata.stamp_box`, docs/RESEARCH.md "The Stamp Box's choice and its Set"): found in any build by
  eight masked loads of its global (`spike/frametime_sigs.py` remakes them from `cache/work/main.bin`), checked at each
  reading by the object's own arithmetic; the stamina's fall per second is `livegame.stamina_fall`, from the reader's own
  timed readings. `spike/test_frametime.py`, `spike/test_staminafx.js`.
- `web/route.js` `FOOT`: the on-foot route's speeds, stamina costs and fall are measured on the game (docs/RESEARCH.md "The on-foot
  route's numbers"; `spike/stamina_find.py`, `onfoot_log.py`, `onfoot_stats.py` redo it for another build); stamina is
  1,000 to a wheel. The current stamina is the GameData field `PlayerStatus.Stamina`, which the game does not save: it
  keeps one copy (the word after it is the default), so it is read with `gamedata.GameData.get_unsaved`, as `IsTired`
  is (`livegame.Live.stamina`; docs/RESEARCH.md "Link's stamina"). The Link card draws it with the game's own HUD
  wheel (`web/stamina.js`: `PaStaminaGauge_00` through the game's shader `CircleGaugeThreshold_00`).
- The map's view cone is its layout material, map x (1 + 0.7843 x the texture's alpha) in linear light (`gl.js` blend
  'light', `images.js` `coneLight`), settled 2026-11-16 from a frame of the game's own GPU work, which overturned a
  screenshot fit (docs/RESEARCH.md "The map's view cone"). For how the game draws something, use the recomp's frame dump, not
  screenshots: start totk.exe with `TOTK_DUMP=<frame> TOTK_DUMP_UBO=1 TOTK_DUMP_DIR=<scratch> TOTK_FPS_LIMIT=60` (the
  user closes the game first; frame 14400 = 4 minutes), have the screen up at that moment, then read `passes.txt` (each
  pass's draws, shaders, textures, constant buffers) and the PNGs (float targets are stored linear; the last pass is the
  screen). It does not show blend states; the game's memory holds them (docs/RESEARCH.md, the cone's "second look"). For
  something that plays once (a tower's reveal), `spike/dumpwatch.py` sets the dump's frame and its text log's first frame
  in the running program at the animation's own frame (docs/RESEARCH.md 'Tower reveal'); sampled textures' PNGs lose their alpha
  (images.txt has the real values), and logged frames' constant buffers are partly overwritten (trust the dumped frame's).
- `app/gamedata.py`: the running game's GameData read by field hash (scalars and arrays), found by matching a save.
- `app/web/`: plain scripts that share one window, loaded in `index.html`'s order (it matters: a file uses what the
  earlier ones declare; a top-level call to a later file's function fails at load). Each opens with what it holds.
  The map (was `app.js`, split 2026-11-23): `core.js` (TYPES, state, helpers) → `images.js` → `tiles.js` → `view.js`
  → `frames.js` (draw, the frame loop, the fps setting) → `travel.js` (fast travel) → `markers.js` (what is drawn,
  render) → `korok.js` (Korok puzzles: words, lines, the hint at a start; data from `importer.py korok_puzzles`) → `input.js` → `dragons.js` → `panel.js` (Legend) → `stamina.js` (the Link card's stamina wheel) → `main.js` (server calls, live readings, tabs, main()).
  Then `mapgl.js` + `gl.js` (the WebGL renderer), `dungeon.js` (the temples' maps), `dragon3d.js`, `build3d.js`, and the panel's features (was
  `extras.js`): `book.js` (the book's views: Achievements, Regions, Compendium, album, Adventure Log, profiles),
  `search.js`, `nearby.js` (Find), `notes.js` (compact window, notes, the book's opening and state), `stamps.js`,
  `heropath.js`, `autobuild.js` (+ QR), `compendium.js`; then `route.js`, `focus.js` (pinning, pin auto-zoom), `card.js`
  (an icon's card on a left click; `toFront`: of the windows that float over the map the one pressed last is in front, which holds only
  for those outside `#map`, a fixed layer of its own; `spike/test_card.js`), `voice.js`, `voiceplay.js`, `voicemedia.js`, `voicepic.js`, `voiceimport.js` and `voicefix.js` (voice memories), and
  `tour.js` last (the first-start tour, and the tours of the book's pages, which open with their page the first time and again by its ?:
  so far the Voice Memories'; a big new feature with a page of its own gets one, a list in its `TOURS` (the player, 2026-12-28); a renamed or
  moved element they point at fails `spike/test_tour.py` or `spike/test_pagetour.js`). The side
  panel is tabbed (Find / Notes / Legend / Status under the Link card).
- `app/` also holds everything the app ships that reads the game (moved from `spike/` 2026-11-23, audit step 9): the
  save reader `save.py`, `totkfmt.py` (romfs, zstd, SARC, config), `memprobe.py`, `gamecode.py`, `tiles.py` (+
  `astc.dll`), `importer.py` → markers.json, `iconparts.py`, `dragonmodel.py`, `adventure.py`, `compendium.py` ... and
  `live_sigs.json`. The build takes only `app/` (`build.py --paths`).
- `spike/`: research only, nothing of it ships: `xref.py` (offline disassembly of `cache/work/main.bin`), `gamerun.py`,
  `gamectl.py`, `snapdiff.py`, the `*_cli.py` research commands of memprobe, gamecode (`make`/`locate` the signatures) and dragonscan,
  `owndesktop.py` (test windows out of the player's way) and the tests. A research script that imports the app's modules puts `app/` on its path itself.
- Documents: `README.md` (the front page: players first, then contributors; its pictures are in `docs/pictures/`, taken again by
  `spike/readme_pictures.js` when a page they show has changed, and seen by the player before they are pushed), `docs/RELEASING.md` (how a
  release is made, and how its text is written), `CHANGELOG.md`, `docs/RESEARCH.md` (the research
  record, dated; code comments cite its sections), `PLANNED.md` (the backlog). `.gitignore`
  keeps `cache/` (built from Nintendo's files: never publish it), `build/` and `dist/` out of the repository, and
  the files kept only on this PC: `Features and Test Checklist.html`, `AUDIT 2026-11-17.md` (2026-11-30, the user).
- `tools/astc/astc.c`: the source of `app/astc.dll` (the map tiles' ASTC decoder; for the two closest zooms it also takes out
  the small squares of their compression, the one change to the game's own map pictures and the player's choice of
  2026-12-22: docs/RESEARCH.md "The small squares of the closest map", `spike/test_tileclean.py`).
  `tools/armwatch/armwatch.c`: the source of `app/armwatch.dll`, fast travel's arm, watch and disarm outside Python's lock
  (`fasttravel._arm_native`; `spike/test_armwatch.py` runs it against a real second process). Both are built with clang (the recomp's own
  `llvm\bin\clang.exe -O2 -shared`) and committed as binaries.
- `cache/`: data built from the user's game files (markers, icons, tiles, dragons); regenerable. `cache/work/`:
  `main.bin`/`main.json` (decompressed main, for xref.py), `names.tsv` (known field names), `gdl.pkl`.
- `.github/workflows/build.yml`: the same build on GitHub's Windows machines (by hand, or a tag `v` + `RELEASE`, which
  also makes a draft release; docs/RELEASING.md). Code signing is parked (the player, 2026-12-17: no free
  way the project qualifies for); were it added, what is signed must come from this build.
- `build.py` → `dist/TotK Notes/` and `dist/TotK-Notes.zip` (the shared build; it keeps its data in
  `%LOCALAPPDATA%/TotK Notes`, built on first run from the recomp's game files).

## Running and testing
- Python: `build/venv/Scripts/python.exe` (3.13; numpy, capstone, pywebview, pyinstaller, backports.zstd). The
  system `python` is not on PATH in the Bash tool; the recomp's own `python\` lacks numpy.
- The user's app runs from `TotK Notes.bat` (port 47231, `server.APP_PORT`, else a free one). Do not restart it; test with a second server:
  `build/venv/Scripts/python.exe app/server.py 8799 --scratch <scratchpad folder>` (run in background, from `app/`;
  `--scratch` puts its prefs/guide/layouts files there, layouts copied from the app's). It prints the address to open
  with this run's key (`http://127.0.0.1:8799/?key=...`): open that in the built-in browser (use 127.0.0.1, not
  localhost: localhost costs 0.2 s per request in curl). The server answers nothing without the key (2026-11-17,
  `Handler.guard`): scripts and curl send it as an `X-TotK-Key` header; POST bodies must be JSON. Its log is `log.txt` in the scratch folder (the app's own: `log.txt` in its data folder; `app/applog.py`).
- Tests: `build/venv/Scripts/python.exe spike/run_tests.py` runs every `spike/test_*.py`, `check_checklist.py`,
  `check_notes.py` and `spike/test_*.js` (exit code 1 if any fails); `spike/test_http.py` checks what the server refuses (paths, Host, Origin,
  bodies). The JS checks run the page's own scripts under node (`build/tools/node/node.exe`, portable v26.13.1, not
  installed in Windows; without node they show as SKIP): `spike/jskit.js` loads a whole script or cuts named
  declarations out of the page's scripts (`loadParts(files, names)`), so a rename or a move fails the check, or runs whole
  files in one window (`loadPage`); `spike/gpukit.js` runs a check in a hidden Chrome or Edge, and can give its page files at
  http://localhost without a server (`onCard(..., files)`: WebCodecs works only at such an address; `spike/test_voicemedia.js`);
  `spike/voicekit.js` is a made-up browser on a clock of its own for one or two windows
  (localStorage, `<audio>`, the live readings), so minutes of playing take no time. Python checks share `spike/testkit.py`: `check`,
  `scratch()` (a `totknotes-test-*` folder, always removed), `patched(obj, name=value)` (put back after the block: use it
  for every change to a shipped module), `save_bytes` (a progress.sav from scratch, byte-checked against a real slot)
  and `Memory` (a made-up process). A check must never touch the app's data folder, the game's saves or config.json.
- The browser pane is often hidden: requestAnimationFrame does not run there. Set a viewport (resize_window
  1400x900) and drive frames with `requestAnimationFrame = cb => setTimeout(() => cb(performance.now()), 7)`.
- In-game tests: `spike/gamerun.py SCRIPT.txt SECONDS FOLDER` (since 2026-12-24; a fourth word, another game's folder, runs that one:
  UltraTears, the recomp with game 1.2.1 or 1.1.0, Weeping of the Empire) has the game play by itself in a small window
  behind the others, silent, on a copy of the saves, its buttons from a file, and ends it: about 20 s until Link is in the world, then
  SECONDS. The player's saves, settings and log stay as they are. Its docstring has the script's format and how a test server is
  pointed at the copy. Say in the chat when such a run begins and when the last one is over: the player cannot start the game
  meanwhile.
- Tests with real windows (the app's own, the packaged program): `spike/owndesktop.py SECONDS OUTPUT_FILE PROGRAM [ARGS...]` runs them on a
  Windows desktop of their own, never seen and never in front of the player's game; a window that is only made hidden takes the focus for an
  instant (2026-12-25).
- After changes: rebuild with `build/venv/Scripts/python.exe build.py > build/last_build.log` (about 30 s) and tell
  the user to restart the app.
- Saves: `profile/save/<uid>/slot_0N/progress.sav` (+ `footprint.sav`, `caption.jpg`) in the game's folder (since the recomp's
  0.5.4 that is `game/` inside the recomp's), working copy in `profile/save-tx/work/`, the recomp's own backups in
  `profile/save-backup/` (leave them).

## Editing conventions
- Most files are CRLF. Python edit scripts must use `open(p, encoding='utf8', newline='')` and replace `\n` with the
  file's newline; plain text-mode writes on Windows also produce CRLF. Heredocs: watch `\\n` escaping and never write
  NUL bytes (an earlier `'\\0'` did).
- Comments explain how a thing was found or why, in full sentences (house style); keep it.
- Scratch files go in the session scratchpad, never in the project; delete them when done.

## Lessons from past sessions (do not repeat these)
- Performance: the user wants every change that is a straight gain built (no worse feel, no new risk), measured before
  and after on the real thing (a cold start beside the running game, a zoom sequence in the browser pane), with the
  numbers written where the change is. Already done, keep: the frame rate setting (30 fps default), tile uploads capped
  per frame with the coarser tile showing meanwhile (`mapgl.js tileTexture`: the coarser one is never held back, and a
  reveal's `fxWarm` counts a tile ready only once uploaded), Hero's Path sent as a delta (`livedata.heropath_reply`:
  epoch, first, from; never send the whole path per point again), `server.warm_live` (the first readings at start),
  legend icons cached, gzip/ETag, no work under `LIVE_LOCK` that is not a reading.
- Nothing ships from `spike/`; never put `spike/` back on an app module's path. Research scripts add `app/` themselves.
- Tests: `spike/run_tests.py` before and after every change; a new test is only trusted once a deliberately planted bug
  in the code it covers makes it fail (done for every test written 2026-11-23). Expected values come from the rules
  and measurements, never from the code's own constants (`testkit.save_bytes` keeps its own copy of the save layout for
  that reason). Use `testkit.patched` for any change to a module, `scratch()` for files.
- Made-up ground for the route: land at exactly one height over 60 cells is water to `route.js` (a lake's surface);
  tilt it. A diagonal step is 28 m: the route takes a face up to 23.8 m as walkable there (known, not changed).
- A test server reads live progress only after something asked `/api/progress` (it needs the save as its base): a curl
  test that skips it sees `{"ver": null}` and nothing is wrong.
- The browser pane's resource timing keeps only 250 entries (icons and tiles fill it): time page events by polling
  page state (`state.live`, `marksLive.on`, `liveDone.on`) instead.
- Edits: Python heredocs lose backslashes (`\'`, `\s`, a backslash before a newline joins lines); write strings with
  backslashes through the Edit tool. `sed -i` turns CRLF files into LF. Removing a project file: send it to the Recycle
  Bin (PowerShell `Microsoft.VisualBasic.FileIO.FileSystem.DeleteFile(..., 'SendToRecycleBin')`), not `rm`.
- Moving a function between modules: pyflakes does not see `mod.name`. `memprobe.refs_to` went to `spike/` with the
  research commands (2026-11-23) and the place Link is in silently stopped being found (its search caught every
  error); `spike/test_names.py` now checks every such name. A background search that catches errors must keep the
  error for the report (`places.Places.error`), never only keep "looking".
- Splitting or moving page code: a declaration must load before every file whose callbacks can use it, not only
  before its load-time calls. A server reply can arrive between two scripts loading; a callback reaching a name from
  a later file throws, and a `.catch(() => {})` hides it (the book's views had landed in heropath.js after their
  users: moved to book.js, 2026-11-24). The final review compared the split against the pre-split copy, file by file.
  `main()` runs as main.js loads, with some twenty scripts still to come: since 2026-12-22 it waits for them (`await
  pageReady()`, a minute at most, then the card) before its work, as a slow script left the page stopped on "COMPACT is
  not defined"; a frame can still be
  drawn before they come (a picture arriving calls `draw()`), so what a frame reaches in a later file is behind `typeof`.
  `spike/test_loadorder.js` checks both; `spike/loadorder.py` holds each script after main.js back on the real page,
  where any callback that slips shows in the console.
- Shared WebGL pieces live at the top of `gl.js` (loaded first): `glProgram` (`glPrograms` for several: begun side by side they are
  ready sooner, so a new program of the map's goes into its list in `setup`), `GL_FULLSCREEN_VS`, `GL_SRGB_ENCODE`,
  `glIconLevels`. Use them in a new shader instead of another copy. The map's tiles are drawn as one picture cut into cells
  (`GLR.mapCell`, between `mapBegin` and `mapEnd`; docs/RESEARCH.md "The tiles as one picture"): drawn with `GLR.picture`,
  their borders show. A place's name is no coloured picture either: its texture holds two shares a texel, letters and dark
  edge (`GLR.nameTexture`, `nameLine`; docs/RESEARCH.md "The names, alike at every fraction of a pixel"); drawn as a picture, it
  pulses as it moves. A texture whose transparent texels hold other colours
  than its visible ones (the game's `~w` and `~t` icons) never gets the browser's `generateMipmap` where it is drawn
  smaller: that averages colours alone and brought the stamps' hidden white in as a yellow rim (1.4.0 e; the game's
  layout textures have one level, read bilinearly). The `~s`, `~d` and `~r` ones keep it (white everywhere, or opaque).
- Checking the packaged program (`dist/TotK Notes/TotK Notes.exe`): it holds a single-instance mutex, so with the
  user's app running it only brings that window to the front (do it only when theirs is closed, and say a window
  will open). A version bump makes it rebuild its data first (about 45 s, in its `log.txt`); a PrintWindow capture
  of its window by title shows the page without taking focus; close it with CloseMainWindow, not a kill.
- Something the player sees while the map moves is measured at every zoom and at fractions of a pixel, against the ideal,
  before it is called fixed (the tiles' borders, 2026-12-21: the first fix was measured at one zoom only, and they still
  showed). A hidden browser does it without the pane or a window (`spike/gpukit.js`, as `spike/test_tilesgpu.js` and
  `spike/test_placenamesgpu.js` use it).
- A fault that comes rarely is made common before a fix for it counts: a map square refused to one of two windows looked cured over HTTP
  (379 of 14,400 requests before, none after) while its cause was still there, and six threads in step on the code itself met that
  once in eight (2026-12-25; docs/RESEARCH.md "Map tiles", `spike/test_tilestore.py test_naming`).
- The map's size is `mapView` (`view.js measureView`), exact and often a fraction of a CSS pixel, never
  `canvas.clientWidth`, which is rounded: a canvas a pixel off its place has the whole map stretched by the browser
  (docs/RESEARCH.md "The canvas, pixel for pixel"; `spike/test_mapsize.js`). Which sizes were off was first estimated with
  boxes made up inside a page, and no window has those: ask a real one.
- Reviews (the `reviewer` and `audit` agents) found real defects every time on 2026-11-23 (tests passing for the wrong
  reason, a stale reply taken, a save's path mixed with another's): run one on every substantial change.

## Finding a field (worked recipe)
Snapshot every GameData table (entries plus the arrays they point to) via the manager global (0x3AD66B0 in this
build) before and after the user's in-game action, diff, and look the hashes up in `cache/work/names.tsv`. Ignore
`Sequence_IsPause` / pause counters and Vector3 camera noise. Then confirm on every save slot with `app/save.py`.
Example: Travel Medallions = Vector3Array 0x636B4637 positions + IntArray 0xC6DC3B56 (-1 = not placed).
`spike/snapdiff.py snap OUT.pkl` / `diff A.pkl B.pkl` does the snapshot and the diff for every scalar field (2026-11-11).

## Where things stand (2026-12-30)
- Released: 1.0.0 (2026-11-30), 1.1.0, 1.1.1, 1.2.0 (2026-12-07, fast travel from the map), 1.3.0 (2026-12-18, live
  first, the stamina wheel), 1.4.0 (2026-12-22, the pins and the stamina as the game's own, the map seamless and
  sharp), 1.4.1 (2026-12-22, a slow start's fix, the game's program in the Status tab), 1.4.2 (2026-12-24, on top of 1.4.1:
  the recomp 0.5.4, Travel from inside a shrine), 1.5.0 (2026-12-28, voice memories, Travel in UltraTears and on game 1.2.1, 1.1.0 and
  1.0.0), 1.5.1 (2026-12-28, a tour of the Voice Memories page, the memories told in a house found inside it alone) and 1.5.2 (2026-12-30, a picture
  of what each voice memory is about, taken in the game and fetched by the app). What is open, next and
  waiting on the player: `PLANNED.md` "Release roadmap" (next: the last of the player's own test of the voice memories; 1.6.0; 2.0.0, the map
  on a phone or tablet, comes after every other feature). Claude runs the in-game tests itself (the player, 2026-12-18). The audit (`AUDIT
  2026-11-17.md`) is done, all nine steps of its order of work (0.3); `app/` is clean under pyflakes (`requirements.txt`), keep it so.
- Settings are kept by the server (`prefs.json`, `web/prefs.js`), not only in the window's storage; a test server keeps
  its own (`--scratch`). A change to what one build step writes bumps that step in `firstrun.STEP_VERSIONS`: the next start builds
  only it and the steps that read it (`STEP_NEEDS`; `spike/test_rebuildplan.py`); `firstrun.VERSION` rebuilds all
  (about a minute), `TILES_VERSION` clears the decoded tiles.
- Slot 0's save holds a hidden Daily Bonus key item from a test (harmless).

## Multi-model workflow

### The main chat — primary developer and coordinator (Opus 5.5; 2026-12-19)
- The main chat runs on Opus 5.5, one strong model (the player's sessions, 2026-12; Sonnet main with an Opus advisor
  was tried, and the advisor tool ends on 2027-01-05, Claude Code recommending a single strong model). Opus costs
  exactly twice Sonnet at every rate, but this project's work is judgment all the way through (offsets, signatures,
  "exact or experimental"). The larger, risk-free saving is keeping chats short.
- The main chat owns requirements, planning, implementation, debugging, integration, and final verification, and every
  implementation decision.
- It must understand the existing architecture before proposing changes. Prefer extending established patterns over introducing unnecessary abstractions or duplicate systems.
- It integrates feedback from the subagents and the reviewer, resolves disagreements, and ensures the finished implementation meets the user's requirements.

### Haiku — Specialized subagents
Use the subagents in `.claude/agents/` for focused tasks:

- `search`: Read-only codebase exploration, locating relevant implementations, tracing dependencies, and identifying existing patterns.
- `tests`: Runs relevant tests and checks, reports failures, and identifies missing test coverage.
- `audit`: Read-only independent review of code changes for bugs, regressions, missed requirements, and consistency with existing architecture.

Guidelines:
- Delegate only when the task is substantial enough to justify it.
- Do not spawn agents for trivial lookups or single-file changes.
- Avoid redundant searches, duplicate test runs, and unnecessary delegation.
- Keep subagent responses concise. Never paste entire files or lengthy logs into the main context.
- Subagents must not independently modify implementation files unless explicitly authorized.
- Do not run Haiku's audit and Opus's independent review for the same changes by default. Use both only when the complexity or risk justifies independent reviews.

### Opus — Independent reviewer (`reviewer` agent, `model: opus`)

Use the `reviewer` agent in `.claude/agents/` once per substantial change, after it works and before declaring it done.
Give it the changed files and the intent; it reads the real code and returns findings (correctness, regressions,
compatibility, architecture fit, product quality). Skip it for small fixes (Haiku's `audit` is enough) and do not run both
on the same change unless the risk justifies it.

- The main chat keeps ownership: weigh each finding against the code, fix the confirmed defects, ignore preferences that are not
  justified, and avoid refactors unrelated to the task.
- A second opinion before building (a risky design, an approach that would be costly to undo) or when the same error
  comes back twice: write the plan or the two failed attempts down and give that, with the files, to `reviewer`. It
  starts fresh and reads only what it is given and the code, so it costs a fraction of the old advisor tool, which
  re-read the whole chat uncached (336k tokens a call on average, measured 2026-12-18; the tool ends 2027-01-05).
  Skip it for short or reversible work.

### Token use (2026-12-18, measured over the sessions still on disk, a month of work)

- Where it goes (priced at each model's API rates): 61% is re-reading the chat on every call (cache reads), 21% writing
  it into the cache (a cold return, over an hour away, re-writes the whole chat), 16% output; 72% comes from calls made
  with more than 300k tokens in the chat. File reads, screenshots and subagents are each a few percent. So the one big
  lever is the chat's length, not trimming what a tool returns.
- A long chat moving on to work that does not need its details: finish the piece in hand and start that work in a
  fresh session with a complete brief (a "Context guard" note in a prompt says when; CLAUDE.local.md has where it
  comes from). The notes above and `PLANNED.md` are kept current so a new session needs no history (that is
  what "Notes never go stale" is for).
- Fewer calls: every call re-reads the whole chat, so independent tool calls go in one message, and a check that needs
  several commands runs as one script.
- The agents above carry their own model; the built-in ones (`general-purpose`, `Explore`, `Plan`, `web-fetch`) run on
  the main chat's model unless the call names one. Pass `model: "haiku"` for fetching a page or a wide search,
  `"sonnet"` for ordinary multi-step work; leave Opus to `reviewer` and to work where a missed detail costs a wrong
  result. A subagent's summary is not the source for an offset, a hash or a measured value: read those yourself.
- Browser pane: read pages with `get_page_text` / `read_page` / `find`; take screenshots with `scale: 0.5` (a quarter of
  the tokens) to see layout or state, and at full scale only to judge the game's own looks (colours, icons, a frame
  dump's PNG), where the detail is the point.
- Big files (docs/RESEARCH.md, logs, `passes.txt`): Grep for the section, then read only that range.
- Effort: sessions run at medium (Opus 5.5's default; 2026-12-19). Effort mostly moves output and thinking (16% of the
  cost) and how many steps a task takes. At the start of a hard task (finding a field or an offset, a cause not yet
  known, a design with no precedent here), propose high in one line with the reason and let the player switch it; a
  mechanical task (notes, docs, a known edit) stays at medium. Propose it when the task starts, best in a fresh
  session: a change in a long chat can cost re-writing the cached chat. Never lower it on this project's code.
- `reviewer` costs about $1.45 a run (47 runs, $68, 4% of the month, 2026-12-18) and has found real defects every
  time it was used (Lessons, above): keep it once per substantial change. `audit` costs $0.03 a run.

### Workflow execution

For substantial tasks:

1. Understand the requirements and existing implementation.
2. Explore relevant files and dependencies.
3. Develop an implementation plan.
4. For a risky or hard-to-undo approach, have `reviewer` read the written plan first.
5. Implement in the main chat.
6. Run relevant tests and verification.
7. Use Haiku for focused testing or independent audits when beneficial.
8. Run the `reviewer` agent (Opus) once on the finished change.
9. Resolve justified findings.
10. Run final verification.
11. Update relevant documentation and `Features and Test Checklist.html`.
12. Report completed work, test results, and outstanding limitations.

For simple tasks, skip unnecessary delegation and reviews.

### Quality standards

- A feature is not complete merely because its primary functionality works.
- Prioritize correctness, maintainability, consistency, performance, compatibility, and user experience.
- Prefer measured improvements over assumptions, especially for performance-related changes.
- Avoid overengineering and unnecessary abstractions.
- Preserve existing functionality unless the user explicitly approves changing it.
- Report unverified behavior and outstanding limitations honestly.

### Safety and change management

- The project is a git repository (2026-11-24), on GitHub as `stonelantern/totk-notes`, public since the releases (checked 2026-12-07; everything pushed is
  public):
  commit each finished piece of work with a message saying what and why (git config already commits as
  "stonelantern"; never change it to the user's own name or email). Push to `origin main` without asking once a
  feature or fix is fully implemented and working as intended (tests passing, checked on the real thing where it can
  be; the user, 2026-12-07); a change with something left unverified or broken waits for the user's say, and the
  report says what was pushed. Never commit `cache/`, `build/`, `dist/` or `CLAUDE.local.md` (.gitignore). Several chats may work at
  once: commit only the files of your own change (`git add <files>`), never `git add -A` over another chat's work.
- What is made only to try something out (a test slider, a circle drawn to judge a distance, a test button) stays on this PC: never
  committed, never pushed (the player, 2026-12-28). The public repository holds what is meant for the public: the app, finished or in
  progress, and the tools and tests that help others build on it. While such a thing is being tried its code stays uncommitted; look
  through `git diff --cached` for it before every commit. Where it is not clear, ask in one short question, rarely.
- Do not make changes to the game's code without user approval.
- Releases (the user, 2026-11-30): Claude decides when to release and makes the releases it is confident in on its
  own; one that needs the user to test something first says so and waits. The roadmap, the checks before every tag
  and what is gated on the user: `PLANNED.md` "Release roadmap", kept current as the user adds work.
- Report failures honestly; never call something verified if it was not run.
