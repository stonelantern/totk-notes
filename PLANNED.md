# Planned

What is open lives in "Release roadmap" below (the player's own tests: `Features and Test Checklist.html`). Every
other section is a dated record: when one of its items is done, mark it DONE where it is listed, in the same edit as
the roadmap (CLAUDE.md, "Notes never go stale").

The Autobuild import and the daily item bonuses (sections below) both come from Nintendo's Zelda Notes app (Switch 2), which game version 1.4 was made to work with. Both
write into the game, so each will sit behind its own clearly marked option, off by default, and only act while the
game is running and in normal play (not in a menu, a cutscene or a loading screen).

## Before the first release, in order (agreed 2026-11-23; 1.0.0 released 2026-11-30)

The app is feature complete for a first release; the features planned below are for updates after it. Musts, most
important first:
1. **Updates in one click.** At start the app asks the release page for the newest version (sending nothing about
   the player: the request carries the app's version only) and, when there is one, the panel says so with an Update
   button: it downloads the new zip, checks it (size and a checksum published with the release), replaces the
   program folder while the player's data in %LOCALAPPDATA%/TotK Notes stays, and restarts the app. A failed
   update leaves the old version running. The releases are published on GitHub, in the player's organization
   `stonelantern` (repository `totk-notes`; decided 2026-11-23), so the check is GitHub's public releases API (no
   account or key needed).
   DONE 2026-11-24: `app/updates.py` (release 1.0.0, `RELEASE`; docs/RELEASING.md), the gear's TotK Notes
   card, the dot on the gear. Checked: `spike/test_updates.py` (every case on a made-up release), and
   `spike/update_e2e.py` on two real builds (1.0.0 updated to 1.0.1 in a temporary folder: 26 MB downloaded and
   unzipped in 0.6 s, folders swapped, the new program started, leftovers removed; and with a 1.0.1 made to hang at
   start: ended after 90 s, the old version put back and started, the result saying why). The review's findings were
   fixed: the update is refused while the program folder holds anything not the app's (`KNOWN`), the new version is
   copied beside the folder first, and the program ends once its windows close. "Auto Update" (off by default,
   the player, 2026-11-24): the start's check goes straight on to the update, except to a release whose update failed.
   **Gate on release day, before announcing:** publish v1.0.0 (public repository), then start a local build with
   `RELEASE = '0.9.9'` normally (a visible window) and press Update in the gear: it must update itself from the real
   GitHub to 1.0.0. That is the first check of the real API, its `digest` field and the download's redirect, and of
   the packaged program's own half (the click, closing its window, ending) that every installed 1.0.0 will run;
   the packaged program ignores the test address, so nothing else can check it. Then the player's checklist row ui3.
   DONE 2026-11-30: a packaged 0.9.9 updated itself to 1.0.0 from the real GitHub (the app's log in its data folder,
   16:45:05, "update: 0.9.9 -> 1.0.0, the new program started; closing", and 1.0.0 started 5 s later).
   When the build moves into GitHub Actions (4.), the workflow should stop a release whose tag is not `v` + `RELEASE`.
   DONE 2026-11-24: build.yml's "Check the tag against updates.RELEASE".
2. **A first-start tour.** A few short tips on the first start, over the real panel: Follow Link, the Find tab and
   pins, the Legend and Show undiscovered, the Compact window, the Status tab when something does not work. Skippable,
   shown once (kept in prefs), and opened again from the panel's gear.
   DONE 2026-11-24: `app/web/tour.js`, 10 tips with a ring round each target; the gear's "Show the tour";
   `spike/test_tour.py` checks every target is still in the page. To check: the player's checklist row ui4.
   A page of the book can have one of its own since 2026-12-28 (the player: a tour for big new features, opening with their page the first
   time, to skip or take again): the Voice Memories', 5 tips, in the same file (`TOURS`); the ? beside the book's x shows it again;
   `spike/test_pagetour.js`, checklist row voice27. Next that could use one: Autobuild, with its share card (1.6.0).
3. **A "not affiliated with Nintendo" notice** in README.txt and the gear's About, with the note that everything the
   map shows is built from the player's own game files (the zip ships none: checked 2026-11-23, 341 files, no game
   pictures, models or fonts).
   DONE 2026-11-24: README.txt (at the top), README.md, the gear's TotK Notes card (the app's About) and the first-run
   setup page. The zip checked again: 361 files, no game pictures, models, fonts or text (its only pictures are the
   app's own icon, tools/make_icon.py).
4. **The program checked by antivirus scanners** before it goes out (PyInstaller programs are often flagged): the
   player decides whether to upload it to a scanning service (it sends the program, not their data). Signing: SignPath
   Foundation, which signs open-source projects for free (decided 2026-11-23, as the audit chat suggested); it needs
   the public repository and the program built from it by GitHub Actions, so the build moves into a workflow first.
   A signed program still shows the "Windows protected your PC" screen to some players until enough people have run
   it (Windows' reputation), but no longer as an unknown publisher.
   DONE 2026-11-24, the parts that need no one else:
   - Windows Defender (signatures 1.463.443.0, 2026-11-23) finds nothing in the program folder or the zip
     (`MpCmdRun.exe -Scan -ScanType 3 -File <dist folder> -DisableRemediation`, a local scan: nothing is sent).
   - The exe carries version details (name, publisher stonelantern, version from `RELEASE`, build.py
     `write_version_info`) and is never UPX-packed (`--noupx`): both are common causes of false alarms on PyInstaller
     programs.
   - `.github/workflows/build.yml` builds the program on GitHub's Windows machines (by hand, or from a tag `v` +
     `RELEASE`, which also makes a draft release); docs/RELEASING.md. It has built every release since
     1.0.0 (first run 2026-11-30, by hand, then each tag).
   Then (2026-12-17):
   - VirusTotal (about 70 scanners; an upload shares the program with security researchers, not any of the player's
     data; the player left it to Claude, 2026-12-17). Looked up by SHA-256 on 2026-12-17: VirusTotal had never seen
     the 1.2.0 zip (d8c78a92...4b00, equal to GitHub's digest) nor the four files the project builds itself (the
     program, `armwatch.dll`, `astc.dll` and `mc_decode.exe`; the two DLLs equal the committed ones). Windows Defender
     (signatures 1.467.51.0, 2026-12-17) finds nothing in the zip. The player uploaded it on 2026-12-18 (the browser
     pane cannot reach VirusTotal's upload control, its page being all shadow DOM, and takes files of 10 MB at most).
     Results:
     - The zip: 0 of 65. That count does not show the files inside it: VirusTotal scans those apart, and their own
       reports (looked up by SHA-256) say more.
     - The program, `TotK Notes.exe` (73b47fc6...3777): 3 of 69. Microsoft `Trojan:Win32/Wacatac.B!ml` (a
       machine-learning verdict, commonly reported on PyInstaller programs), SecureAge "Malicious", Skyhigh
       `BehavesLike.Win64.Backdoor.wc`. VirusTotal's sandboxes (CAPE, Zenbox, its own Jujubox and Observer) found no
       detection, no network traffic and no dropped file, and tagged it idle: the three verdicts come from the file,
       not from anything it did, so a rebuilt loader can change them (not certain).
     - `armwatch.dll`: 1 of 68 (Cynet, "score 100"). `astc.dll`: 0 of 68. `mc_decode.exe`: 0 of 69.
     - Windows Defender on this PC (1.467.51.0, cloud protection on) passes all four unpacked, and its detection
       history is empty.
     Next, before the app is promoted (the roadmap): PyInstaller's loader built from source in the workflow (a fresh
     loader is not in the scanners' lists of known PyInstaller loaders), then Nuitka if that is not enough.
   - Code signing is parked (the player, 2026-12-17): the SignPath Foundation application asks for things this project
     cannot meet (its form, read in the session of 2026-11-30), and the other ways to sign cost money (a code-signing
     certificate or a paid signing service). The program ships unsigned, and README.txt tells players how to pass
     Windows' "protected your PC" screen. The notes below are kept for the day it is signed.
   - SignPath Foundation: apply at signpath.org/apply (a JavaScript form; the player submits it). They need: a
     public repository, an MIT or similar OSI licence, and a CI-built binary. All three are in place as of 1.0.0.
     Mention plainly in the application that the app reads and writes another process's memory (the game). Once
     approved, they give a SignPath organization and the details for their GitHub action; a signing step goes into
     build.yml between the build and the release, with their key kept as a repository secret.
     When the signing step lands: the exe changes, so the zip's TotK-Notes.zip.sha256 must be recomputed from the
     signed zip in the workflow before the release job runs (not from build.py's output). Give the
     upload-artifact step an `id:` so SignPath's action can reference it.
5. **The player's bulk test** (Features and Test Checklist.html) and the fixes it brings.
6. **Running on another PC** (the last step, the player, 2026-11-16) DONE: the player has tried the app on other PCs, and it works (their word,
   2026-12-28).
Already in place: README.txt for the zip (start, the Windows warning, what the app writes), LICENSE and
THIRD_PARTY_NOTICES.txt, the build's version in the Status report and the log, writes into the game only when the
player asks.

## Release roadmap (kept by Claude; the player, 2026-11-30)

The player's rule (2026-11-30): Claude decides when to release and does the releases it is confident in without
asking; a release that needs the player to test something first says so and waits. This roadmap is adjusted as the
player adds fixes and features.

**The numbers** (agreed with the player, 2026-11-30): MAJOR.MINOR.PATCH.
- PATCH (1.1.1): fixes only, out as soon as one matters.
- MINOR (1.2.0): new features that fit the app as it is (a desktop map beside the game).
- MAJOR (2.0.0): a step change in what the app is or where it is used (the map on a phone or tablet: a second device,
  a new way to play with it), or anything an update cannot carry over (a saved file the new version cannot read, a game
  or recomp no longer supported). The update in one click works across majors too: its contract is frozen (CLAUDE.md).

**Every release, before its tag:**
- `spike/run_tests.py` green; `pyflakes` clean on `app/`; the reviewer or audit agent on its substantial changes.
- The update into it checked on real builds: `spike/update_e2e.py` with the previous release's build (made from its
  tag in a `git worktree`, with `build/mc` and `build/third_party` copied in) as the old folder. updates.py and
  totknotes.py's update half are frozen since 1.0.0 (CLAUDE.md): a change there needs this test both ways.
- `updates.RELEASE` raised, CHANGELOG.md's "Unreleased" turned into the version's section, the tag `v` + RELEASE pushed;
  GitHub Actions builds it and makes a draft; the draft's text written and published, not as a prerelease. The app shows it as the
  update's popup, so it is written for players who have read nothing of ours: docs/RELEASING.md, step 3, has the
  rule and an example (the player's own rewrite of 1.4.2's text, 2026-12-24). A text the player has edited is left as it is.
- A fix that goes out while main holds work that must wait (1.4.2, with the voice memories on main): make the fix a commit of its own
  on main, cherry-pick it onto the last tag in a `git worktree`, release from there (push the tag alone), then raise `RELEASE` and the
  notes on main as well and build `dist/` again: a build of main that still said 1.4.1 would be offered 1.4.2, without main's work.
- The notes, in the release's own commit: the roadmap's item for the version says released and the Released list has
  it, CLAUDE.md "Where things stand" lists it, and nothing the release closed is still called left, untested or next
  anywhere (CLAUDE.md, "Notes never go stale"; `spike/check_notes.py` fails until the first two are done).
- The front page: do README.md's pictures still show the app as it is? Where not, `spike/readme_pictures.js` takes them again, and the player
  sees them before they are pushed.
- VirusTotal: the zip's SHA-256 looked up (only the hash is sent). An upload, which the player makes, before the app
  is promoted and whenever the packaging changes (PyInstaller, its loader, build.py's options). Then the files inside
  looked up by their own SHA-256 (the program, `armwatch.dll`, `astc.dll`, `mc_decode.exe`): the zip's count of
  2026-12-18 was 0 while the program inside it was flagged by 3.
- After: the release's zip downloaded once and its checksum compared with the `.sha256`; the installed copy here
  (`dist` or the player's) offered the update.

**Gated on the player** (Claude asks; it does not release these alone):
- Anything that writes into the game in a new way (fast travel, new kinds of writes): one supervised run in the game.
- A change to the update itself (updates.py, `--finish-update`).
- Features whose only proof is in the game and that could mislead if wrong (a new found flag recorded on a walk).

**The plan (2026-11-30):**
1. **1.1.0, released 2026-11-30:** everything since 1.0.0 (fountains, Legend None / Pinned only, notes on stamps and pins and their
   unpinning, the game's pin animations, dragons on their line, faster updates, first start and tiles, the icon
   cards). Checked by tests and in the page; what only the game can show is cosmetic (a pin's placing, row pin16) and
   stays on the checklist. 1.0.0's data is `firstrun.VERSION` 50 against 51: this update rebuilds everything once
   (about 49 s); partial rebuilds start with the next one.
2. **1.1.x:** fixes from the player's checklist pass on the rows of 1.1.0 (fairy1, pin12, pin13, pin15, pin16, pn3,
   chasm1, dmap3, map9, map20, live44, start12, start13, card1), released as they come.
3. **1.2.0, released 2026-12-07:** fast travel from the map (route A), moved ahead of live-first by the player (2026-12-07). The release build's Travel was pressed by the player the same day (a lightroot, through in 14.5 ms, 13 s after the program attached), and the update from a 1.1.1 build passed `update_e2e.py`. All six gates passed 2026-12-01, the last two watched by the player: the app made the game fast travel. The app's side is built and audited (2026-12-02); the map-close, `assume_focus = 0` and the game brought forward by Travel were run on the game with the player (2026-12-07), as were every icon kind, the medallions and the timing. Nothing is left.
4. **1.3.0, released 2026-12-18:** live first, save fallback (the 2026-11-30 list, 11: every gap closed, "Live first,
   save fallback" below), the Stamp Box's buttons from the game's own part (with its look for a pin colour already
   placed), Link's stamina on the Link card (the game's own wheel, docs/RESEARCH.md "Link's stamina"), and the reader's
   rework first (docs/RESEARCH.md "The live readings' two paces": 12.4% of a core to 7.2% with Link still, 13.2% to 9.0%
   moving). Checked on the game by Claude (the player's leave, 2026-12-18): another save loaded from the game's menu and
   from the title, the app showing it within seconds (after a fix: saves that tie on every flag, three of them here, were
   told apart by the newest file, the wrong one; now by the play time, right at the load; see 1.4.0 f), nothing dropped
   from the page's stamps and pins through a fast travel's loading screen, pins from the save with the game closed, the
   stamina wheel against a frame of the game's own HUD and the HUD's arcs during a refill, the stamina's status row and
   report line, the Stamp Box's placed look against the game's box. On the player's checklist: live63 to live68, sbox1.
5. **1.4.0, released 2026-12-22:** the map's pins and the Link card's stamina as the game's own (the player's notes of 2026-12-19), with
   the save-slot fix first planned as 1.3.1. One release, as each piece adds something the app did not do (Claude,
   2026-12-19). Every rule is found in the game's own files or code, then confirmed on the running game:
   a. Layers: the coloured pins show on every layer (Sky, Surface, Depths), stamps only on their own; a pin's placing
      animation also shows on another layer when the player switches layers while it plays. DONE 2026-12-19 (seen on
      the game's map on each layer; docs/RESEARCH.md "Pins on every layer"). The click flash on a pin seen from another
      layer, which the game plays there too, DONE 2026-12-21 (`input.js decideEffect`, seen on the game). One gap waits
      for a later release (judged 2026-12-21, "Open, in no release yet" below): a pin's own layer between the surface
      and the sky is the nearest ground, exact for every pin the game's map sets, not for a scope's pin or an old app
      pin over open air, and the app's own box takes a pin on 25 of the sky's 24,149 ground cells (0.1%) that the game
      gives to the surface. Exact needs the game's two height grids, made at run time, read live with a signature of
      their own: a piece of its own, not this release's.
   b. Where a pin can go: the game refuses a coloured pin on the Depths' black areas (under the surface's rivers). Its
      rule, and every other place on any layer where it refuses a pin or a stamp, in the app's own placing. DONE for
      pins 2026-12-19 (the game's code: ground under the spot on the shown layer, and the game's layer of it the shown
      one; the app's Stamp Box refuses the rest, but for sky ground the game gives to the surface, which needs the same
      grids as a). Stamps DONE 2026-12-21: the game refuses a stamp nowhere its cursor goes (its own box set one on a
      Depths black area and one over the sky's open air, its pin buttons greyed there), as the app's box already does;
      `spike/test_marks.py` keeps the pins' rule off stamps.
   c. Stamina buffs: the yellow extra stamina wheels of Enduring food and elixirs, drawn as the game's HUD draws them
      (its part, likely `PaExtraStaminaGauge_00`, through the game's own shader, as `web/stamina.js` draws
      `PaStaminaGauge_00`); what `Live.stamina`'s `extra` holds; and every other stamina effect the HUD shows (the red
      sprint stretch and the flash when full were listed open below). Tested with the save's Enduring Elixir, the game
      left without saving. BUILT 2026-12-19 (docs/RESEARCH.md "The rest of the HUD's wheel"): the extra wheels
      (`ExtraStamina` / 10, two at most, at the HUD layout's place 60 left of the main wheel, Pattern 1), the red stretch
      (`GaugeSpeed` = fall x the game's frame length / 10 between 1.4 and 10; the frame length read live, `frametime.py`)
      and the flash (`GaugeFull`); checked offline (`test_staminafx.js`, `test_frametime.py`) and in the page with made-up
      readings; the second extra wheel's side seen on the game the same day (Pattern 1 beside the main wheel, as the card
      draws it). DONE 2026-12-19, checked against the running game by Claude: the red stretch as long as the HUD's
      (the HUD measured g 7.7 and 7.4, which the same measure reads on the card's own drawing at 8.5 and 8.0; the card's
      readings at those moments gave 8.1 and 8.6), at the arc's end and pulsing; the flash when full at the HUD's moment (within a capture, 0.15 s) and
      look; the save's Enduring Elixir's yellow wheel at 0.2 of a turn, and its drain with its own stretch once the green
      was empty; the status row and the report's frame length line. Fixed by that check: the page's map renderer did not
      load (stamina.js declared a name mapgl.js declares: `spike/test_globals.js` now fails on any such clash), and the
      stretch grew over a sprint's first 0.2 s (`livegame.stamina_fall` counted the still readings before the fall).
   d. Pin speed: a pin placed or removed in the game reached the app's map one or two seconds later (the app's own at
      once). As near instant as the reading allows, the delay and the reader's CPU measured before and after, keeping
      1.3.0's 7.2% of a core with Link still. DONE 2026-12-19 (docs/RESEARCH.md "How soon a mark set in the game
      shows"): the live readings carry a number that changes with the marks (their arrays looked at 30 times a second)
      and the page asks for them at once. Measured on the game's own map from the game's write: 55 to 773 ms (418 on
      average) before, 1 to 38 ms (17) after; the reader's CPU with Link still, the sampler's own time, 6.0% of a core
      for 1.3.0, 5.9% before, 6.0 to 6.2% after. A save loaded from the game's menu checked on the game (its marks and
      play time change together). The Stamp Box's preview DONE 2026-12-21 (docs/RESEARCH.md "The Stamp Box's choice and
      its Set"): the game's map fades a preview pin in (In) with no rings and plays the rings (Sp alone) at the box's
      Set; the app read the preview as a pin placed and played both at once. It now reads whether the box is up (its
      cursor's screen over the map's, in the UI manager's table) and plays the game's way; the marks' reply waits two of
      the game's frames when the box or the pins change, as the box's cursor and preview come up to a frame apart, so a
      pin change now comes 20 to 47 ms after the game's write (34 on average). Checked on the game: a preview and its
      Set, a preview and a cancel, through a test server and the page.
   e. Pin icons: the stamps (the sword and the other symbols; the player, 2026-12-20: not the coloured pins) showed a
      one-pixel yellow outline outside the icon's own. Every map icon as the game's, compared against the game's map.
      DONE 2026-12-21 (docs/RESEARCH.md "Icon textures' smaller levels"): every texture of the game's layout bank has
      one level, which the game samples bilinearly; the map, drawing icons smaller than the game does at 4K, used the
      browser's own smaller levels, which average colours alone and brought in the white the stamps' textures keep in
      their transparent texels two texels out. Its levels are now made as the game's picture shrunk (alpha-weighted, in
      linear light; gl.js glIconLevels). Checked: the app's stamp edge at the game's own scale equals the game's 4K
      screen within two levels; no rim pixel left from 2 down to 1 device pixel per layout unit (538 over the ten
      stamps at 1 pixel a unit before); `spike/test_iconlevels.js` (7 planted bugs caught). The reviewer's odd-size
      defect (29 to 14 read past the level) fixed and checked over every size to 130.
   f. The save the game loaded when the app attaches after the load (was 1.3.1): the play time picks the loaded slot
      at the load, but once the game has played past a later save of the same playthrough (an autosave a minute after
      it, all flags alike) an app started then takes that one; the game may keep the loaded slot's name or number in
      its data (look with snapdiff around loading two slots), else the status row says which slot was a guess.
      DONE 2026-12-21 (docs/RESEARCH.md "Which save the game is playing"): the game names the slot of its last load from
      its own list (`CaptionData.SelectedSavePathIndex`, found in its code and seen on the game: set at the list's
      decide, -1 when the list opens or its prompt is cancelled, kept through the load and the game's own saves); a save
      written in this run of the game since that load takes over (exact when its time proves it came after the load);
      the game's Hero's Path rules out other branches; otherwise a guess, shown in the header and the status row "The
      save the game plays", with the evidence in the report. Checked on the game: first sight with slot 1 loaded 678 s
      of play before and a later save of that playthrough nearer in play time (slot 1, "the game loaded it"), after a
      manual save ("saved it last"), a load watched by a test server, and a load through the title's Continue (the same
      list). `spike/test_slotmatch.py` (60 checks; 34 planted bugs caught over two rounds). The reviewer's findings fixed:
      a death's reload (not checked on the game; it leaves the game's word as it was) now makes the slot a guess when
      the game's path goes on further than from the named one; a first sight is matched again when the word changes.
   g. The map without lines between its tiles (the player's notes of 2026-12-21: a line on the road west of the Jojon
      Shrine, then, with the first fix in, borders still showing at every zoom while the map follows Link). Not from
      1.4.0: the first version's drawing had it. The first fix (tiles edge to edge, no longer a quarter pixel over each
      other) was measured at one zoom only and left each tile smoothed on its own. BUILT 2026-12-21 (docs/RESEARCH.md
      "The tiles as one picture"): a zoom level drawn as one picture (`gl.js mapCell`), its smaller levels made evenly
      (`mapTexture`), the Depths' covers the same way (`mapCover`), and what is about to come into view loaded ahead
      (`mapgl.js MAP_AHEAD`). Against the tiles joined in one picture, at 16 zooms and fractions of a pixel, a
      border's pixels were up to 55 levels of 255 off and are now off by no more than the rest of the map's (0 to 2).
      `spike/test_tileseams.js` and, on a real graphics card in a hidden browser, `spike/test_tilesgpu.js` (21 planted
      bugs caught). DONE: seen by the player in the app the same day ("way better").
   h. "The map's data did not load: placeIcon is not defined" at a start (the player, 2026-12-21; Try again brought it).
      A script had not come: the server let 5 connections wait where two windows make 12, and Windows refuses the rest
      after 2 seconds of the server being busy. Likely also why gl.js did not come on 2026-12-07. DONE 2026-12-21: 128 may
      wait (`server.Server.request_queue_size`), and a page that misses a script loads itself again (`web/prefs.js
      lostScripts`), seen in a hidden browser with one script withheld; `spike/test_http.py`, `spike/test_lostscripts.js`.
   i. The places' names gliding with the map (the player, 2026-12-21: "similar behavior to the map tile issue"). BUILT
      2026-12-22 (docs/RESEARCH.md "The names, alike at every fraction of a pixel"): a name's picture holds how much of each
      texel its letters and their dark edge cover, three times finer than the screen and averaged, instead of coloured
      letters as fine as the screen. At 16 zooms and 16 fractions of a pixel a name's light changed by 4 to 6% and its
      sharpness by 7 to 10%, now by 0.1% and 0.5%, at no more cost a frame, with or without a graphics card. Its look is
      kept (the same weight on pale and dark ground within 2%). The reviewer's findings fixed (names missing while the
      window's height was dragged; a font that fails to load). `spike/test_placenames.js` and, on a real graphics card,
      `spike/test_placenamesgpu.js` (63 planted bugs caught). DONE: seen by the player in the app the same day ("They look
      right"). Two faults found on the way: the map a little soft at some window sizes (k), and the Koroks' and Bubbul
      gems' sharpness changing as they move (j).
   j. The icons kept as pictures gliding with the map (found while the names were measured; the player, 2026-12-22: "Put it
      into 1.4.0"). BUILT 2026-12-22 (docs/RESEARCH.md "The icons kept as pictures, alike at every fraction of a pixel"): the
      Koroks, Korok friends, Bubbul gems, cooking pots and shield-surfing goals were pictures as fine as the screen, sharp
      only where they met its pixels. They are now four times finer, each texel what a pixel of the screen shows there. At
      150% a Korok's edges went from 69 to 115% of an exact drawing's and a gem's from 51 to 252%, now from 100 to 104% and
      from 81 to 87%, at no more cost a frame, with or without a graphics card; at rest they are nearer to their own pictures
      too, but for the shield at 100 and 200% (the same). The reviewer's findings fixed (while the window's height was
      dragged one kind of icon took every turn; a done icon's check mark could show before the icon).
      `spike/test_iconpicturesgpu.js`, on a real graphics card (56 planted bugs, all caught but two that change nothing on
      the screen). DONE: seen by the player in the app the same day ("They look right").
   k. The map exactly as large as its place on the screen (found on the way to i; the player, 2026-12-22: "Fix it"). DONE
      2026-12-22 (docs/RESEARCH.md "The canvas, pixel for pixel"): with Windows' scaling at 125% one window width in five
      and at 175% two in seven, heights alike, had a map a pixel larger or smaller than its place, stretched to fit: 62 to
      76% of its pixels shown as drawn, now all of them at every size tried. Never at 100, 150 and 200%, so never in the
      player's own windows (150%). `spike/test_mapsize.js` (26 planted bugs caught).
   l. The closest map without the small squares of its compression (the player, 2026-12-22: "is there a way to properly
      fix that?", "Clean it up" to before-and-after pictures, then "Into 1.4.0"). BUILT 2026-12-22 (docs/RESEARCH.md "The
      small squares of the closest map"): zooms 0 and 1 are cleaned as they are decoded (`tiles.decode_clean`), each block's
      colours moved no further than their own rounding, so visible squares go from 1 to 22% of the even edges down to 0.2 to
      1.4%. The reviewer's findings fixed (a damaged map file took the eight tiles around it with it). The first start
      clears the tiles decoded before, once (`firstrun.TILES_VERSION` 2). `spike/test_tileclean.py` (34 planted bugs
      caught). Zooms 2 and 3 are as they were: not asked for, and their tiles are not whole numbers of blocks. DONE: seen
      by the player in the app the same day ("Looks right").
6. **1.4.1, released 2026-12-22:** a slow start's fix, and the game's program named in the Status tab and the report.
   a. A slow start no longer stops the map (2026-12-22): with a page script slow to come, `main()`, which runs as
      main.js loads, reached names of the 16 scripts after it, and the page stopped on "The map's data did not load:
      COMPACT is not defined" (also errors in frames and in the live stream's handler). It now waits for them
      (`main.js pageReady`; a script that never comes ends on the card after a minute instead of a page that never
      fills), and what a frame reaches in a later script is behind `typeof`. DONE 2026-12-22, checked on the real
      page with every script after main.js held back (`spike/loadorder.py`: the card and every error gone, back
      with the wait removed), `spike/test_loadorder.js` (12 planted bugs caught), reviewed.
   b. The recomp's kit and the program that runs (the player chose it for 1.4.1, 2026-12-22): the recomp folder's
      `VERSION` names the kit that builds the game's program from the player's game, and unpacking a newer recomp
      does not build `totk.exe` again until its setup runs (this PC's was built by 0.2.8+f469c5a on 2026-11-01 and
      ran under the kits 0.4.0, 0.5.2 and 0.5.3: docs/RESEARCH.md "The recomp's VERSION and the program that
      runs"). The Status tab's Game row names the program, its date and the release that built it, and says when the
      recomp was updated without building it again; the report adds the program's size, date and SHA-256, the
      release written in it, the setup's record (`totk-install.json`) and whether the program is that build, the
      version files and the DLLs beside it (`health.program_build`, `game_note`; `gamereport.program_report`).
      DONE 2026-12-22, `spike/test_recompbuild.py`, reviewed (its findings fixed).
   With them, the build's artifact actions on Node.js 24 (upload v7, download v8): the release job's download ran
   first at this tag, and made the draft.
7. **1.4.2, released 2026-12-24:** the recomp 0.5.4, and Travel from inside a shrine. The recomp's launcher keeps the game in a
   folder inside the recomp's, built its program anew and keeps four players' saves apart (the player installed it anew on
   2026-12-23): the moved folder and the chosen player are followed, and such a game is official again with Travel on offer (1.4.1
   and before called every game that a setup since 0.5.0 installed into a folder of its own experimental). Hearts, rupees and what
   is found come with Link when a save is loaded with the app open. DONE, checked on the game (docs/RESEARCH.md "The recomp
   0.5.4"). Travel works from inside a shrine, as on the game's map (the player, 2026-12-24): DONE, checked on the game but for a
   Proving Grounds shrine not done yet, where the game gives Link's own gear back just as when he walks out (the player,
   2026-12-24; docs/RESEARCH.md "Travel from inside a shrine").
8. **1.5.0, released 2026-12-28:** voice memories, as Zelda Notes has them, with sound files the player supplies (the player, 2026-12-22; GitHub
   issue 1). RELEASED at the player's word, before the last of their own test ("Voice memories", "Left"). The sensor's two distances are theirs
   (two pulses within 40 units, one within 100), and so are the two ideas built last: a distance of its own for each memory, and the picture of
   what it is about. With it, all done:
   a. Travel on every recomp of game 1.4.3, tried on UltraTears, and on game 1.2.1, 1.1.0 and 1.0.0, tried on each (the last points of
      "Fast travel from the app's map" below). The player's word for these three (2026-12-24): into the next release once 1.1.0 is tested,
      which it is. With them game 1.1.0 is known at once, by a measured row, where the app worked it out before.
   b. The update's popup (the player, 2026-12-24: that it really works). It did in a real 1.4.1 against the real GitHub: it came by
      itself 6 s after the start, and Update led to 1.4.2, open again 9.4 s after the press. Three things made better: its title was that
      of the version the player has ("What's new in ...") and it had no button to update; it cut a text off at 4,000 characters; and
      nothing came up after an update to say that it worked. Now: "... is out" with Update and Later, 20,000 characters, and once after an
      update "... was updated to ..." with what is new. Checked from popup to popup in two packaged builds, hidden, on a copy of the
      data (their guard against a made-up release's address lifted for the trial): found 4 s after the page, updated and open again in
      10 s, told once and not again at the next start; a new version made to hang: the old one back after 90 s. The version a player has
      draws the popup: 1.4.2 and older announce the next release the old way, without the button (the gear has it) and cut at 4,000
      characters, and the new one then tells that the update worked.
   c. The game's folder, however the recomp was installed (the player, 2026-12-24): by RecompLauncher, in `game/` inside the recomp's
      folder, or by hand with GitHub's setup, straight in the folder the player names, with the setup's own folder deleted or not. Both were
      found from the game's folder and the one above it. New: from the launcher's library too; with several games in the folder the
      player is asked, where the first by name was taken; and the setup's own folder is told from the game's (docs/RESEARCH.md "The
      recomp 0.5.4", "Set up by hand"; `spike/test_saves.py`). Tried on every install on this PC through the app's own chooser.
   d. The map lagging while the game's camera turns (the player, 2026-12-24). Found, and not the app's: a game that does not reach its
      frame limit uses all of the graphics card, and Windows lets the program in front go first (docs/RESEARCH.md "The map waits for
      the graphics card when the game fills it"). Nothing tried in the app gets round it; a limit the game can hold does (90 here), and
      its Low Latency setting helps. The Frame rate's hint says so, and the report now tells how evenly the map is drawn.
   **1.5.1, released 2026-12-28** (the player, the same day: all of this in it, and 1.6.0 after it): the dark scroll bar of the update's popup,
   the fountain's voice memory at its wall from every side, the nine told in a house inside it alone, the tour of the Voice Memories page, and the
   button for a Windows that reads no English. With it went the front page made anew for players, with pictures (README.md, `docs/pictures/`),
   which the player had seen. The houses they took as working; Claude had the game set Link down in all eight, and each was found.
   **1.5.2, released 2026-12-30** (the player's decision of 2026-12-29): each voice memory with a picture of what it is about, without anything from the
   player: "Voice memories" below, the DONE entry on the memories' pictures.
9. **1.6.0 and on, before 2.0.0** (the player, 2026-12-22: any other new feature or need of the app comes before the phone):
   the Autobuild share card; builds imported from another save (both were planned as 2.1.0); a tour for the Autobuild page, as the Voice
   Memories page has one. To look at on the way: the app's put-in marks each build a favorite, also past the eight the game's menu
   allows ("Favorites are full"), and the page then counts "9 / 8" (seen on the player's save, 2026-12-28: nine builds and a schematic).
10. **2.0.0:** the map on a phone or tablet (QR pairing): the app on a second device.
11. **3.0.0, an idea so far** (the player, 2026-12-22): a daily bonus of the app's own, more fun than Zelda Notes' one. Not designed;
   what the game has for it and what stands in the way: "Daily item bonuses" below.
12. **When the player can walk in the game** (held for later at their word, 2026-12-28; each ships in the next release after it is recorded): the collectibles
   without their found flags yet (Sage's Wills, Yiga schematics, schematic stones, paraglider fabrics), the Old Map
   spots, the icon rules to confirm (towers, lightroots), then the icons the game adds at run time (sages, Gibdo hives).
Code signing is parked (the player, 2026-12-17: no free way the project qualifies for). Before the
app is promoted: PyInstaller's loader built from source and the program checked on VirusTotal again (2026-12-18:
Microsoft's machine learning flags the 1.2.0 program, 3 of 69; item 4 of the first release's list); should Microsoft
still flag the build to be promoted, the player sends it to Microsoft as a false positive (Microsoft's file
submission page; it clears only that build, as each build has its own fingerprint). Open, in no
release yet (the stack review of 2026-12-17 below): a native sampler for the readings made at every reading (the
review's rule, met: the reader is 7.2% of a core after its rework of 2026-12-18, 4.3 of it that set; in C, as
`armwatch.dll`, that set about 1%, the reader about 3% with Link standing still and 5% with him moving, as the rest
stays in Python: docs/RESEARCH.md "The live readings' two paces"); the stream sending only what changed in a reading
(about 2% of a core with Link moving: 100 readings a second of 1.3 KB, every value each time); the offline checks run by
GitHub Actions on every push (the checks that need the game's files skip when `cache/` is missing); a profile of the
first full build (55 to 75 s) before any change to it; a pin's own layer between the surface and the sky exact (1.4.0 a's
gap: the game's two height grids at main+0x402180 / main+0x401ad0, made at run time, read live with a signature, their
sampling read from the game's code; docs/RESEARCH.md "Pins on every layer"); the app's windows sharp on a second screen
whose scaling is not the main one's (Windows now resizes the whole window there, its text too; found 2026-12-22,
docs/RESEARCH.md "The canvas, pixel for pixel"); the Legend's and the cards' icon pictures made anew when the screen's
scaling changes, as the map's are
(they are kept by size alone; docs/RESEARCH.md "The icons kept as pictures, alike at every fraction of a pixel"); two small ones seen on
2026-12-28: in a window narrower than about 1,180 pixels the panel's button lies over the layer bar's "Sky", and an app that opens in the
game's very first second writes an error into its log, harmless (`fasttravel.recover`, before the game's memory is there); one more, 2026-12-30: while
somebody talks to Link, Travel refuses with "Link is already travelling.", as `Live.warping` is true then too: it should name the talk; the stamina
wheel's red sprint stretch, flash when full and the
extra stamina's wheel (DONE in 1.4.0 c, checked on the game 2026-12-19, released with 1.4.0); driving the game for Claude's own in-game tests (the player, 2026-12-18: Claude runs
them now) DONE 2026-12-18: this game has Jump on B and Put Away on X, so Left Shift jumps and Space held while moving
sprints; menus by W A S D, E (A) and Left Shift (B), R for the next menu tab (docs/RESEARCH.md "Link's stamina"). Parked: the Korok effects as they
move, the Daily Bonus.

**Released:**
- 1.0.0 (2026-11-30), from commit 6d21d64 (the Compact window hotkey), not from main's newest: the tag was made there.
- 1.1.0 (2026-11-30), commit daa0204: checked by update_e2e.py from a 1.0.0 build, the draft's zip against its
  .sha256 and its version.txt, and the real GitHub API answering an installed 1.0.0 with 1.1.0 as newer.
- 1.1.1 (2026-12-02), commit fba3519 on the branch release-1.1: 1.1.0 with the Room of Awakening fix and the build's
  lz4 exclusion cherry-picked, without fast travel (then planned for 1.3.0; the player moved it to 1.2.0 on
  2026-12-07). Checked by run_tests.py
  and pyflakes on that branch, update_e2e.py from a 1.1.0 build (built with the lz4 change alone, which 1.1.0's
  build.py now needs), and the player comparing the room's icon with the game's map. The update rebuilds actors,
  markers, the temples' maps and the icons: 32 s measured.
- 1.2.0 (2026-12-07), commit 262e305 on main: fast travel from the map. Checked by run_tests.py, pyflakes, the
  reviews of 2026-12-02, update_e2e.py from a 1.1.1 build, the GitHub Actions build of the tag, and the player
  pressing Travel in the release build (a lightroot, through in 14.5 ms).
- 1.3.0 (2026-12-18), from main at the tag v1.3.0: live first, the stamina wheel, the Stamp Box's own buttons, the
  lighter reader. Checked by run_tests.py, pyflakes, the reviewer (its findings fixed), update_e2e.py from a 1.2.0 build
  (built from its tag), the GitHub Actions build of the tag, and Claude's own checks on the running game (the save loaded
  while the app attaches later is 1.4.0 f).
- 1.4.0 (2026-12-22), commit 553ef1c on main (the tag v1.4.0): the pins and the stamina as the game's own (item 5 a to
  f), the map seamless and sharp (g, k, l), a start that mends a missed script (h), the place names and the icons kept
  as pictures gliding with the map (i, j). Checked by run_tests.py (78 of 78), pyflakes, the reviewer on each piece (its
  findings fixed), Claude's own checks on the running game (a to f), the player looking at g and i to l in the app,
  update_e2e.py from a 1.3.0 build (built from its tag; every check) and the GitHub Actions build of the tag. After
  publishing: the release's zip downloaded once, its SHA-256 (9a6ac494...0740) equal to its .sha256 and to GitHub's
  digest, every entry's CRC good, its version.txt 1.4.0, its `armwatch.dll` and `astc.dll` equal to the committed ones;
  the real GitHub API answering an installed 1.3.0 with 1.4.0 as newer (`updates.latest` and `newer` run with RELEASE
  1.3.0; no installed copy's popup was looked at). The first start after the update rebuilds the icons alone (6 s, timed
  on a copy of the data with 1.3.0's stamp) and clears the decoded tiles once. VirusTotal by SHA-256 only (2026-12-22):
  the zip, the program (c7fd4971...0ce6), `astc.dll` (e3719738...968e, new in 1.4.0) and `mc_decode.exe`
  (84e4fa04...4eb8) never seen; `armwatch.dll` (14e9f789...fe62, unchanged since 1.3.0) 1 of 68 (Cynet), as on
  2026-12-18. The packaging is unchanged since 1.3.0 (build.py, requirements.txt), so no upload is due for this release;
  one is still due before the app is promoted.
- 1.4.1 (2026-12-22), commit 3f87070 on main (the tag v1.4.1): a slow start's fix (item 6 a) and the game's program
  named in the Status tab and the report (b). Checked by run_tests.py (80 of 80), pyflakes, the reviewer on each piece
  (its findings fixed), update_e2e.py from a 1.4.0 build (built from its tag; every check) and the GitHub Actions build
  of the tag, whose release job made the draft with its new download step (v8). After publishing: the release's zip
  downloaded once, its SHA-256 (7ea1f28b...2ec6) equal to its .sha256 and to GitHub's digest, every entry's CRC good
  (413 entries), its version.txt 1.4.1, its `armwatch.dll` and `astc.dll` equal to the committed ones; `releases/latest`
  answering 1.4.1, and the real GitHub API answering an installed 1.4.0 with 1.4.1 as newer (`updates.latest` and
  `newer` run with RELEASE 1.4.0; no installed copy's popup was looked at). The first start after the update builds
  nothing again (firstrun's VERSION, STEP_VERSIONS and TILES_VERSION are 1.4.0's). VirusTotal by SHA-256 only
  (2026-12-22): the zip, the program (e924cb47...3bfa), `astc.dll` (e3719738...968e, unchanged since 1.4.0) and
  `mc_decode.exe` (955c6f92...0ed1; 1.4.0's was 84e4fa04...4eb8, as the workflow builds it anew each time) never seen;
  `armwatch.dll` (14e9f789...fe62, unchanged since 1.3.0) 1 of 68 (Cynet), as before. The packaging is unchanged since
  1.3.0 (build.py, requirements.txt), so no upload is due for this release; one is still due before the app is promoted.
- 1.4.2 (2026-12-24), on top of 1.4.1 and not from main, which held the voice memories by then (the player: "Release 1.4.2"):
  the recomp 0.5.4, and Travel from inside a shrine (item 7). Main's `1be7eef` is the same change; the tag's two commits are not in
  main. Checked before the tag by run_tests.py (80 of 80), pyflakes, the reviewer and the audit agent on the change (their findings
  fixed), update_e2e.py from a 1.4.1 build (built from its tag; every check) and its own packaged program beside the running game: on
  data that named the recomp's old folder it found the moved game without asking and built its data again (50 s), was official with
  Travel ready, had hearts and rupees 0.1 s after Link, and travelled by its card's button to a shrine's gate and from inside that
  shrine to another. The installed copy's data here name the recomp's folder of before 2026-12-23, which 1.4.1 asks for in a window:
  update_e2e.py was given a copy of `cache/` in their place (`LOCALAPPDATA`). The GitHub Actions build of the tag made the draft. Its
  zip, downloaded once: its SHA-256 (b386a7b7...fd9f) equal to its .sha256 and to GitHub's digest, every entry's CRC good (413 entries),
  its version.txt 1.4.2, its `armwatch.dll` and `astc.dll` equal to the committed ones, its page files equal to the tag's, and
  update_e2e.py with that very zip, before it was published: every check. After publishing: `releases/latest` answering 1.4.2, and the
  real GitHub API answering an installed 1.4.1 with 1.4.2 as newer; the same day a real 1.4.1 (built from its tag, hidden, on a copy of the
  data) showed its popup by itself and updated itself from the real GitHub (roadmap, item 8 b). The first start after the update builds nothing again unless the game's folder has moved (firstrun's
  VERSION, STEP_VERSIONS and TILES_VERSION are 1.4.1's). VirusTotal by SHA-256 only (2026-12-24): the zip, the program
  (db160ed8...264a), `astc.dll` (e3719738...968e, unchanged since 1.4.0) and `mc_decode.exe` (6a15479f...a99d) never seen; `armwatch.dll`
  (14e9f789...fe62, unchanged since 1.3.0) 1 of 68 (Cynet), as before. The packaging is unchanged since 1.3.0 (build.py,
  requirements.txt), so no upload is due for this release.
- 1.5.0 (2026-12-28), from main at the tag v1.5.0, at the player's word: voice memories, and item 8's others. Checked before the tag by
  run_tests.py (101 of 101), pyflakes, 155 planted faults in what was new in the last days (each found), the reviewer on both halves of
  that (its findings fixed), both recordings of all 240 brought in through the page (240 of 240 sounds each, the words of 239 right to the
  letter, 240 and 238 pictures) and pieces of them with one to three memories, the app's real windows on a desktop of their own,
  update_e2e.py from a 1.4.2 build (built from its tag; every check), and the packaged program on 1.4.2's data (the icons built again in
  38 s, three memories out of a film brought in and shown on a card with their picture). updates.py and totknotes.py had changed since 1.4.2,
  so onwards too, before it was published: 1.5.0 to a made-up 9.9.1 (every check), and to one made to hang (the old one back after 90 s). The GitHub Actions build
  of the tag made the draft. Its zip, downloaded once: its SHA-256 (00c516e8...85c0) equal to its .sha256 and to GitHub's digest, every
  entry's CRC good (430 entries), its version.txt 1.5.0, its `armwatch.dll` and `astc.dll` equal to the committed ones, its page files equal
  to the tag's; update_e2e.py with that very zip (every check) and that very program's first start on 1.4.2's data, as above, before it was
  published. After publishing: `releases/latest` answering 1.5.0, and a real 1.4.2 (built from its tag, on a desktop of its own, on a copy
  of the data) showing its popup by itself 8 s after its window with the whole text, updating itself from the real GitHub, building the icons again and
  then saying "TotK Notes was updated to 1.5.0" with what is new, once.
  The first start after the update builds the icons again (markers 7), under a minute. VirusTotal by SHA-256 only (2026-12-28): the zip, the program
  (c2949586...e69b) and `mc_decode.exe` (4dce25bd...b9a3) never seen; the two DLLs are those of the releases before. Windows Defender
  (signatures 1.469.7.0) finds nothing in the zip or in its files unpacked. What is packed changed for the first time since 1.3.0: PyInstaller and
  its loader are the same, but Windows' text recognition came in with the voice memories (the `winrt` packages), so an upload to VirusTotal,
  the player's to make, is due. Seen in the real update: the popup's scroll bar was white, as ever; dark on main since (`style.css`).
- 1.5.1 (2026-12-28), from main at the tag v1.5.1, at the player's word: item 8's last paragraph. Checked before the tag by run_tests.py (103 of
  103), pyflakes, 126 planted faults in the tour, the button and their corrections (each found), the reviewer on all of it (no blocker; its ten
  small findings fixed), the eight houses in the game, the packaged program as a new player starts it (both tours, one after the other, once
  each) and with a piece of a real film (three memories, their words and pictures), and update_e2e.py from a 1.5.0 build (built from its tag;
  every check, 13 s). updates.py and the update half of totknotes.py are those of 1.5.0. Not tried: the real adding of the text recognition by
  Windows, as this PC has it.
- 1.5.2 (2026-12-30), from main at the tag v1.5.2: checked before the tag by run_tests.py (104 of 104), pyflakes, 43 planted faults in the
  fetching and the page (each found), the reviewer on the code (its findings fixed), each of the 240 photographs looked at, the real fetch
  from GitHub (2 s, all 240 as they were taken), the packaged program three times (on data without them: there as the page opens; started
  again: nothing fetched; with "Check for updates" off: nothing fetched until "Get them"), and update_e2e.py from a 1.5.1 build (every
  check, 15 s). updates.py (but for its docstring) and the update half of totknotes.py are those of 1.5.0.

## Voice memories (1.5.0; the player, 2026-12-22)

Zelda Notes plays 240 voiced memories in TotK (Zelda 150 on the surface, Rauru 35 in the sky, Kohga 55 in the Depths) when Link
reaches their places. None of it is in the game's files (1.4.3 looked through 2026-12-21). The app ships no sound and no
script of them: the player supplies the sound files. The pictures of what they are about are photographs of our own, taken in the
game (3 below). How the official app behaves, and where every number comes from:
docs/RESEARCH.md "Voice memories" (read off players' recordings of it; no Switch 2 here).

**Where it stands** (2026-12-28): RELEASED in 1.5.0; what is left of the player's own test is under "Left" below. The places, the sensor and
the finds are in `app/voicememories.py`, the player's files in `app/voicefiles.py`, what is known of a memory's sound and words in
`app/voicematch.py`, what is wrong with either in `app/voicecheck.py`, the reading of its words in `app/voiceread.py`, the page in
`web/voice.js`, `voiceplay.js`, `voicemedia.js`, `voicepic.js`, `voiceimport.js` and `voicefix.js`. Checked twice with the packaged program beside game 1.4.3: 22 places in the three layers gone to and found, with
the window in view, behind the game and minimised, and with both windows open (docs/RESEARCH.md "Checked on the running game");
Windows' own file window. Since then, asked for by the player on 2026-12-25: 121 places stand on what the memory is about (96 in the
middle of that thing as the game's files have it, 25 where the official app has its icon), each has the area the official app writes under
its title, and of the windows over the map the one opened or pressed last is in front (docs/RESEARCH.md "The places"; `web/card.js toFront`);
and built on 2026-12-28 from two ideas of theirs:
- **A distance for each memory** (5 below): they had seen that Castle Town's fountain is found on touching its round wall, and the
  survey team's memory on walking in at the hall's door, while our own reading of a recording had finds up to 14.6 away.
- **The picture of what it is about**, with the narrator's face on it, as the official app shows both (3 below).

**Decided by the player** (2026-12-22):
- The rule for the whole feature: as close to the official experience as possible, better where the official app is limited, and
  tasteful additions of our own that only this map can give. Each departure from the official app is named as one here.
- The public repository carries the 240 places (narrator, number, title, coordinates; `app/voice_memories.json`); both lists as
  read, without titles, are in `spike/voice_places.tsv`.
- Every memory counts as not found at first, for everyone.
- "Show undiscovered" off: one not found is shown nowhere, and only the sensor's sound leads to it. Once found it is on the map and
  plays whenever the player wants.
- "Show undiscovered" on: all of them are on the map, and each plays from its icon's card, found or not. The card has the
  narrator's picture, the play button and the words.
- The words also show as subtitles over the Compact window's map while the sound plays, in the game's fonts and with an
  animation after the game's own (the voice in the temples).
- Of the additions offered: the nearest one in Find with Pin and Route, a listening journey, the words in the Compact window.
  Not wanted: marking those Hero's Path had already passed.

**Where it departs from the official app**, on purpose:
1. Link's whole way is looked at, so running past a place finds it. The official app looks once every 2.5 s and can miss one.
2. The sounds and the words come from the player's own recording or files. A memory without one is found all the same, and says it
   has no sound.
3. The picture of what a memory is about is not the official app's: it is a photograph of our own, taken in the game from the same spot, and the
   app downloads all 240 once (`app/voicepictures.py`; docs/RESEARCH.md "The memories' pictures, taken in the game"). It is on the icon's card with
   the narrator's face in its corner, on the sheet of one just found, and in the list. Until it is there (no internet, or the player wants no
   checks for updates) the picture cut out of the player's own film takes its place, its title and letters taken off (docs/RESEARCH.md "The picture of
   what a memory is about"), and where there is none either, the narrator's
   portrait on the card and the game's own map of the place on the sheet and in the list. The portraits are the game's Character
   Profiles'. One inside a temple or Hyrule Castle is on that one's own map, on its floor, as every marker here.
4. The sensor's sounds are the game's Shrine Sensor's (Low far, High near, Mid when one is found); the official one is in no
   file here. It is off until turned on, and nothing is found while it is off; then it works whatever page is open, and
   shows as a green ring round Link on the map: the ring of an icon clicked, in the greens of the sensor's icon on the game's
   map (the player, 2026-12-24, in place of a gold wave; docs/RESEARCH.md "The sensor's pulse on the map"). The same ring opens
   round the sensor's icon on the sheet of a found memory and on the page (the player, 2026-12-25). Round the icon of the memory being
   told its voice is seen: the violet line of the game's own noise meter, which rises and falls with it until it is told or paused
   (the player, the same day, in place of a gold ring that was too like a pinned icon's; docs/RESEARCH.md "The noise meter, and
   the ring of a memory being told"). The portraits lie under the map's other icons (the player, the same day).
5. A memory is found on reaching what it is about: within 7 units of a thing, as far as a larger one reaches (the fountain 9), within 15 in a
   wide place (docs/RESEARCH.md "How near"), and the survey team's (Zelda 69) only inside the hall's room, not through its walls (the player,
   2026-12-28). The rule is ours: it fits what the player saw in videos of the
   official app and our own reading of one recording, but no recording shows the official distance of each. For 24 memories, which a guide's
   own coordinates would miss, the spot where the guides stand counts too. The sensor's distances are the player's (2026-12-25): two pulses within 40, as measured, and silent more than
   100 units from any memory, where no recording shows an end.
6. The official map shows each one not found as "???". Here "Show undiscovered" decides, as for everything on this map. Found
   ones stay on it with "Hide completed" on, as they are there to be played again.
7. Pin and Route in Find take the place of the official voice guidance.
8. The listening journey, and the subtitles over the Compact window's map, are ours.
9. Several found at once wait their turn, each with its sheet. (Not seen in any recording.)
10. There is no "mark as found" by hand, and playing one not found from its card does not find it.

**Chosen by Claude on the way**, each easily changed if the player wants it otherwise:
- The sheet "Voice memory located." stands 3.5 s before its memory plays (2.5 until 2026-12-25: a little too short for the player),
  and the player's bar goes away 8 s after a memory's end. A button pressed in either window takes the playing over; closing the player
  or beginning a journey also lets go of the found ones still waiting for their turn.
- In the Compact window the player takes the list's place at its foot; the subtitles stand over the map. While the card of the memory being
  told is open, that is its player and has its words, as in the main window (2026-12-25: they lay on it).
- A journey takes 2.2 s to glide to each place, and ends when the map is moved elsewhere while it plays. Paused, the map is the
  player's; playing on goes back to the place.
- The import page keeps the titles of those not found to itself unless a file names them or its box is ticked. A file of its own goes
  before its part of a long recording. A sound that is replaced takes its words with it; but where the new one is known to be the
  English recording and brings no better ones, English words stay.
- "Show on the map" pins the memory where only pinned icons are shown.

**The first real recording** (2026-12-23: all 240 in one MP3, 84 minutes) was refused by the import, whose rule was the length of
the pauses alone. Now it is cut where it is wholly silent, a memory that is in it twice in a row is taken once, and each of the
240 parts was checked against its number, by what is said in it (docs/RESEARCH.md "The player's sound files"). What an import
came to is in the app's log, in numbers.

**One recording brings it all** (2026-12-23; the player: the words must be exactly what is said, and bringing them in as easy as it can
be). The ways were compared, and Claude was left the choice. Built is the easiest one, whose parts also serve the others:
- The player drops one video of the official app's screen, of all memories or of those they have. The app knows each by its sound,
  cuts it out as it is, reads its words off the picture and checks them letter by letter; what does not match is shown beside the
  picture to be put right, and the check says when it is. On the 84 minute film: all 240 found, the words of 239 exact at once, the
  last one after typing a word that film never shows; 15 to 34 s (docs/RESEARCH.md "The player's own recording").
- Any other sound works the same: one long recording, files with any names in any order, clips of one memory, a file from a memory's own
  card. Texts beside them (.srt, .vtt, .lrc, .txt) are checked too.
- The repository carries a loudness curve and one code for each memory, neither its sound nor its words. The code is for the whole text
  only, and slow to try: nobody can work the words out of it.
- The checks and curves are of the English recordings. In another language the titles in the picture tell the memories, and the
  words stay as they were read, which the page says.
- Not built: playing them from a video site or taking a link to one (nothing of it works offline), texts from a wiki (mistakes of their
  own), subtitles by speech recognition (1 to 2 words wrong in 100).

**What is wrong, shown and put right by hand** (2026-12-24; the player: easy to see what is wrong with a recording, sound or words, and to fix it
by hand). Built: each fault of a sound is told in a sentence, with where it is; a memory of which only a part is there is known all the same; a
text that is not right gets hints (words the game never writes, a sentence that breaks off). The book's list has "N to put right" and a "Fix" at
each, the import's list "Put it right": a page to hear each fault, drag the start and the end (a kept memory's file holds up to 4 s more on both
sides), write and check the words, set by ear when each line is said, use another file, or call it fine as it is. How well it knows them:
docs/RESEARCH.md "What is wrong with a sound, and where". Of the English recordings only, as the prints and codes are. The reviewer's 15 findings
of the same day are fixed, each with a check that a planted fault makes fail.

**Left:**
- By the player: the rest of their test, begun on 2026-12-25. Bringing their recording in is DONE (all 240, the words of
  each right to the letter; once more on 2026-12-28 for the pictures, which 238 of them have now: they asked whether these could be sharper, the
  idea below), and what they asked for on the way is built: the ring's look everywhere, the sheet up a little longer, a
  ring that moves with the voice, the portraits under the other icons, a found icon's check mark that stays with it, places in the middle
  of what they are about, and a player that comes over an icon's card. The sensor's two distances are theirs (5 above), and the houses they take
  as working (2026-12-28). Not heard of yet: the distances of the other memories, putting one right on its page, and how the sound, the
  chimes and the subtitles are in the app's two windows (the checklist's "Voice memories"). Claude's own checks ran without sound, or at 3% volume.
- DONE 2026-12-25, both asked for by the player: every icon's card and the search name the game's own area, where they named the nearest
  large name on the map (a neighbour's for 591 of 4,312; docs/RESEARCH.md "The area on an icon's card"), and that area is the right one now: the
  game's grid had been read at a wrong size since 1.0.0, so that Link's card and the Regions page, too, were wrong away from the middle
  of the map; and the Compact window opens on top, unless its button was turned off (the hotkey shows it on top all the same). On the
  way a freeze of the whole app was found and mended that had been possible since 1.0.0, at a press of that button (docs/RESEARCH.md
  "The Compact window on top"). Checked on the real page and the real windows.
- DONE 2026-12-28: the distances of each memory walked in the game, which played by itself (docs/RESEARCH.md "Each memory's own distance, walked"):
  eleven memories, the fountain from four sides, every one found where the rules say.
- DONE 2026-12-28, at the player's word ("It should only activate when going inside the room"): the hall's room (Zelda 69, up a stair and behind
  a door), walked in the game from a Travel Medallion the player had set before it. At its closed door it was not found, in the doorway it was; but
  also from the ledges outside its north and south walls, through them. It has its room now in place of a distance (`voicememories.beyond`,
  `spike/test_voice.py check_hall`): in the game found in the doorway, and from no ledge any more.
- DONE 2026-12-28, at the player's word: the other memories told in a house count inside it alone too (docs/RESEARCH.md "The houses count inside"): Zelda
  63 (The Hut's Owner), 78 (A Familiar Visage), 80 (Blacksmith on Retainer), 104 (A Maiden's Prayer), 105 (Seabed Inn), 138 (The Rumored
  Fashionista), 143 (Anti-Aging Secrets) and 147 (Zelda's Home). Left as they were: the dye shop (139, Splash of Inspiration), since both guides stood in
  front of it, and Impa's house (130), as one of them stood before its door. Proven on the game's models, and in the game the same day: Link set
  down in each room found its memory, and beside the hut and the smithy, close outside, he did not.
- DONE 2026-12-28, at the player's word: who came to the fountain from the Kyononis Shrine found it 2.4 units before its wall, as the spot where the
  guides stand counted too, though both guides' own coordinates lie within its 9. Such a spot is kept only where it is needed now: 24 in place
  of 31 (Rauru 2 and Zelda 14, 31, 50, 83, 115 and 124 lost theirs). The walk replayed finds the fountain 0.5 before its wall on that side too;
  not walked in the game anew.
- Tried on 2026-12-28 with a second recording of all 240, a phone's: each known, and what was found on the way mended (docs/RESEARCH.md "A stutter is
  no fault", "The picture of what a memory is about"). Not tried, as there is none here: a recording in another language, a phone's in its own tall
  shape (films of that shape were made from the ones here, and read).
- DONE 2026-12-28, at the player's word (the simplest way for who has it): a PC whose Windows cannot read English text says so on the import's first
  page, with a button that has Windows add it (`app/voiceocr.py`; docs/RESEARCH.md "A Windows that reads no English"). Checked on a made-up Windows; the
  real adding was not tried, as this PC has English and trying it would change its Windows.
- DONE 2026-12-30, the player's decision of 2026-12-29: **the memories' pictures without any from the player** (2026-12-28: "as close as possible" to the official
  ones, "but also want the app to do it for the user"). Two ways were tried on one place, the player's own game taking them while it plays by itself, and
  photographs made here once: they chose the second ("Lets take the pictures ourselves in a separate github"). All 240 were taken here in the game, 191 of
  them from the very spot of the official picture (0.44 of its 340 pixels off in the middle), the others by how alike the two are, or, where the official picture shows nothing sharp, by eye. They are in a repository of
  their own, `stonelantern/totk-notes-pictures`: this one and the program hold none of them, and the app works without. A better photograph of one is a new set:
  a release `v<number>` there, and `voicepictures.SET` here.
- Known: words in Japanese, Korean, Russian and Chinese are drawn in Windows' font, as the app keeps the game's fonts for the
  Latin scripts only (docs/RESEARCH.md); Windows Media files (.wma) do not play in the app's window; the six titles of Kohga's
  "Education" differ only in a number, which the text recognition does not read surely (their sound tells them apart).

## The stack, reviewed again (2026-12-17)

The player asked whether a new stack would make the app better (a ChatGPT conversation proposed Rust, Tauri 2,
TypeScript and SQLite). Decided (Claude, 2026-12-17; the player left the choice to Claude the same day, the app not
yet promoted): keep it. Python reads the game and serves; the page is plain
scripts drawing with WebGL in WebView2 through pywebview; small C libraries go in through ctypes where a measurement
asks for native code (`astc.dll`, `armwatch.dll`). The audit of 2026-11-17 answered the same question with measurements
(its 0.1; that file stays on this PC). Checked again on 1.2.0:
- The page costs the same in any shell. Tauri on Windows is the same WebView2, which alone costs 0.2% of a core and
  164 MB (audit 0.1). The app ships no Chromium today either.
- The 2.0.0 phone map is this local HTTP server reached over Wi-Fi ("After the release"). In-window messages cannot
  serve a phone, so the server stays in any stack.
- The update contract is frozen (`updates.py`). Any new program must still be `TotK-Notes.zip` / `TotK Notes/` /
  `TotK Notes.exe` with its `.sha256`, take `--finish-update <pid> <folder>`, write `update/result.json`, and read
  prefs.json, config.json, layouts.json, guide.json and the notes. A rewrite can keep all that, re-proven both ways with
  `update_e2e.py`. Before the app is promoted this weighs little: each release had 1 to 4 downloads (2026-12-17), our
  own checks, so a switch now would strand nobody (the player's point). The other reasons stand on their own.
- VirusTotal (2026-12-18): the native code that writes into the game (`armwatch.dll`) is flagged by 1 of 68, the
  PyInstaller-packed program by 3 of 69. What the scanners react to is the packaging, which the loader fix addresses.
  That is the one place a native program would likely do better.
- The research is Python (`spike/`, 10,283 non-blank lines that import `app/`). With a Rust core, every finding would
  be made in Python and then ported, for as long as new game builds keep coming.
- The evidence would start over. Every in-game check made with the player holds for this code, not for a port: fast
  travel's six gates, the menus, the medallions, the readings on each build.
- Measured 2026-12-17:
  - Code: `app/` is 14,981 non-blank lines of Python, `app/web` 22,442 of JavaScript, and `tools/` 631 of C.
  - Checks: 54 offline checks, all passing.
  - Start: the server serves 0.9 s after launch (three runs, no game).
  - Type checkers (Pyright 1.1.414 and tsc 5.9.3 with checkJs, run from the scratchpad, not added to the project) found no
    real bug. Of 583 and 223 complaints, every one was typing noise or shown false: the three "possibly unbound" in
    dungeonmaps, partmodel and fasttravel are always bound where used, and the `compression` imports have their
    `backports` fallback.
- What a Rust and Tauri rewrite would gain (estimates, none measured):
  - Download: about 8 to 12 MB instead of 27.4 MB.
  - Server memory: about 50 to 100 MB instead of 255 MB at rest (2026-11-17).
  - Server start: about 0.1 to 0.2 s instead of 0.9 s. The window's start is mostly WebView2 and the page.
  - Reader: about 2% of a core instead of 7.7% (2026-11-17; 7.2% after the rework of 2026-12-18). The floor is a
    sample's 31 reads at 2.1 µs each as bare Windows calls: 1.6% of a core at 250 a second.
  - First full build: perhaps a third of its 55 to 75 s (the app's log).
  - Perhaps fewer antivirus flags than PyInstaller's loader. Signing would be the real answer either way (parked: no
    free way, 2026-12-17), and the app writes into another process in any language.
- Not taken, and why:
  - SQLite: the data is a few small JSON files under the frozen format rule.
  - React, Svelte or Three.js: the page draws the game's own shaders and blends, and a framework means a build step
    and a rewrite of 22,000 lines.
  - C# or Qt: the same rewrite, with no gain over Rust.
- Reopen when any of these happens:
  - The reader stays above about 3% of a core after its rework: then a native sampler, as `armwatch.dll` is. It did
    (2026-12-18: 7.2%, docs/RESEARCH.md "The live readings' two paces"): the roadmap's open list.
  - A native part grows past a small leaf function: then Rust for that part, as a DLL.
  - Scanners flag the program: first PyInstaller's loader built from source in the workflow, then Nuitka (the
    audit's note). That changes the packaging, not the language. It happened on 2026-12-18 (3 of 69, Microsoft's
    machine learning among them): the roadmap's open list.
  - The app leaves Windows.
The follow-ups are in the roadmap's open list.

## Fast travel from the app's map (asked 2026-11-30)

The player asked for it if it needs no change to the recomp. Read from the game's code (`spike/xref.py`, 1.4.3) and
the running game (reads only), 2026-11-30:
- The map's Travel (code at main+0x215b2ec) builds `StartPos_<point>` and calls main+0x1fd1700, which looks the point
  up, builds a scene-change request of about 6.9 KB (StartPos, StartRot, StartPosName, NextBanc: main+0x1fd147c) and
  queues it with the sequence manager (main+0xcac4cc, under its lock; a pooled list the game thread works through).
  `MapData.IsWarpRequested` is set only after that and only closes the map (Sequence/Map.module.ainb).
  `TargetPos_ForPlayerWarp` and `SafePos_ForPlayerWarp` are inputs of events' own warp steps.
- So no game data starts a travel: unlike the stamps and pins, it cannot be written. The routes:
  - **The game's own map, driven by keys** (no writes at all): the app brings the game to the front, opens its map,
    moves the cursor onto the point, picks it and confirms Travel. The game makes every check itself. Needs the map
    cursor's place in memory (a snapshot diff while the player moves it on the open map), the map's open state (the
    UI screen table loadingfade.py reads), the layer, default keys; must stop on anything unexpected (the player
    pressing keys, another screen). About 2 to 3 days with tests; experimental at first.
  - **Calling the game's own travel function** (main+0x1fd1700 on the game thread): exact and instant, but it runs
    the game's code from outside through a hook in the recomp's code: a change to the game's code at run time, which
    needs the player's approval (CLAUDE.md), and is specific to each recomp. Several days.
  - Not taken: forging the queued request (crash and softlock risk), writing Link's position (no loading screen,
    terrain not loaded, quest triggers skipped).
The player's answer (2026-11-30): what they want is Link's own warp-out and the loading screen, as when Travel is
chosen on the game's map; a hook is fine if it is temporary code in the running game, nothing to download or install,
plug and play, and it keeps working as the recomp is updated. Read further the same day (code and the recomp's
runtime headers only; nothing written, no key pressed):
- **Where the animation comes from:** the map's Travel (the virtual method main+0x215b0c8, vtable entry main+0x372b2e0)
  calls main+0x1fd1700(helper, &name) (the helper was first taken for the map screen + 0x3e0, which the audit
  disproved: it is UI screen 0x20); `Sequence/*.ainb` has no warp
  action, so the dissolve and the loading screen come from the sequence manager working through the queued request:
  calling main+0x1fd1700 with a valid helper should give both. Not checked: with the game not paused by the map, and
  whether the queue's state checks refuse it in an event or a shrine.
- **A. A game function pointer written as data (the recommended route):** in the recomp every indirect call of the
  game's code (a vtable, a callback) finds its target by guest address in one table (runtime/dispatch.h), and guest
  memory is at the same addresses in the process. So a function pointer the app writes into the game's data, as it
  writes stamps, is called as that game function on the game's own thread: no host code. Tied only to the game
  version's addresses (found by signature as the live readings are), so a new recomp build of the same game keeps
  working. Still to find (then): a call made every frame through a pointer the app can change, whose arguments it can set
  (the helper and the name), some free guest memory, and the pointer put back after one call. Days of reading code.
  All found by 2026-12-01 (gates 1 to 6 below; no free memory was needed).
- **B. A temporary hook in the running program:** the app reroutes one per-frame function of the recomp to code it
  writes into the process, which calls the travel function on the game thread when asked. Works, but depends on the
  recomp runtime's own layout (a runtime update can break it), and writing code into another process is what antivirus
  programs flag. 3 to 5 days. The fallback if A finds no usable call.
- **C. The game's own map driven by keys:** no writes at all; the game window in front, default keys, the player's
  hands off the keyboard meanwhile. 2 to 3 days.
The first in-game test of A or B: Link in the open world, the app asks for one travel to a shrine nearby, the player
watches for the dissolve and the loading screen, having saved first (a crash is possible on a first try).

**Route A works (gate 6 passed 2026-12-01) and the app side is built and audited (2026-12-02; full account in docs/RESEARCH.md "Fast travel from the app (route A)"):**
- Gate 1 passed. The screen manager's per-frame pass sorts every resident screen onto lists each frame, and the job
  main+0xea5ed0 calls each listed screen's own vtable slot 7 with x0 = the screen. Screen 0x20, the travel helper, is
  on that list and its slot 7 is a bare `ret`. `spike/travel_audit.py gate1` / `gate1-live`.
- Gate 2 passed on the second try. `spike/travel_forwarder.py` found `main+0x609848`, seven instructions that read a
  call target and a second argument from two globals and branch, leaving x0 alone. Both globals are zero in the
  running game and nothing in the game writes either. With that at slot 7 of a copy of screen 0x20's vtable, the game
  calls `1fd1700(screen 0x20, its own name holder)` -- so no memory is allocated in the game process and no scratch
  is needed. The first answer here was "nothing can do this", and it was wrong because the scan could not see a
  global; `spike/test_travelscan.py` now keeps its self-test honest.
- Gate 3 read offline: the queue does not refuse a repeat.
- Gate 4 passed, watched live through three travels the player made: the helper, the names per kind of point, and
  the timing. Nothing blocks a repeat, so the one-shot is the target global: arm with one aligned write, disarm with
  one more.
- An independent review then found four blocking holes, all since closed by reading more (the stub's 110 callers all
  guard on the pointer being freed, never on the hook, so with the globals null none of them can run; no store
  anywhere in the image reaches either global; the vtable is exactly 19 entries; the app recovers a left-behind swap
  at start). The sequence in RESEARCH.md is the hardened one.
- Gate 5 passed: 100 of 100 arms fired on the next frame, the disarm landed 0.02 to 0.07 ms later, none of them
  twice, and a control proved the call does repeat when left armed.
- **Gate 6 passed (2026-12-01, watched):** the app made the game fast travel from the Depths to a shrine. The call
  went through 5.6 ms after arming and was disarmed 0.03 ms later; Link read back at the destination on all three
  position chains; everything was put back. Route A works.
- **The app's own side is built (2026-12-01):** `app/fasttravel.py` (the live gate of eight checks, recovery of a
  setup left behind, arm and disarm), `POST /api/travel` with the app's own refusals (no game, a loading screen,
  Link already travelling, Link inside a shrine or temple; the last is no longer refused, a temple since 2026-12-07, a
  shrine since 2026-12-24), a Travel button on an icon's card, the status row
  'Fast travel from the map', and every attempt kept for the report. Destinations come from the game's own StartPos
  tables, and `EnableWarpFlag` turned out to be the temples' alone.
- **Measured again where it actually runs**, which changed the design: inside a real server the disarm slipped to
  31 ms and six of forty arms travelled twice, because of the GIL and the collector. `fasttravel.tight()` holds the
  window (the collector off, a short switch interval). Since the audit the travel, the canary and gate 6 all go
  through one core, `fasttravel._armed`, and measured through it inside a server with live readings going: 200 of
  200 arms fired, none twice, the disarm 0.05 to 5.98 ms after the call was seen (`spike/travel_load.py`). That is
  within one frame at the 88 fps measured, but thin at 144 (6.9 ms); gate 5's first numbers above were the probe's
  own loop, not the shipped code.
- **Menus (the player, 2026-12-01):** Travel is refused while the inventory or any other menu is open, and while
  the menus cannot be read; with the game's map open it closes the map the way the game does (queue, then
  `MapData.IsWarpRequested`), the player's choice, built and watched 2026-12-07.
- **The audit of 2026-12-02** (docs/RESEARCH.md "Audit of 2026-12-02"): only the main recomp's own totk.exe was
  driven from then on (UltraTears matched the build id; since 2026-12-24 the program itself is asked, last point below), the server checks the destination itself (only `DungeonNNN` and
  `CheckPointNNN` the live game data says are done), anything unreadable refuses, recovery holds the lock and the
  mutex, the status check costs 0.07 ms under the live lock instead of 8.8, the thread priority lift was found never
  to have worked and ships off until measured, and 21 planted bugs each fail `spike/test_fasttravel.py`.
- **Before 1.2.0, all done (released 2026-12-07)** (fast travel moved ahead of live-first, the player, 2026-12-07)**:**
  - Done on 0.5.2 with the player, 2026-12-07: `travel_probe.py check`; the canary with the map closed (20 of 20)
    and open (10 of 10); two recordings of the game's own map Travel; the map-close, by hand and through a test
    server's `/api/travel` (closed in 71 ms, Link arrived, controls fine); a travel through the app with the map
    closed (docs/RESEARCH.md "Closing the map the way the game does").
  - Done the same day: `assume_focus = 0`, the waiting travel and the game brought to the front by Travel in the app's
    window (keys fine afterwards), through the card's own Travel button, which until then no card had shown
    (docs/RESEARCH.md "The game brought forward when Travel is pressed").
  - Done with the player, 2026-12-07: the release build's Travel button, from the card (a lightroot, through in
    14.5 ms, 13 s after the program attached).
  - The back-to-back priority comparison, done 2026-12-07: the lift changed nothing (it stays off), and both runs had
    one arm of 300 called twice, in the server's first seconds, where its place and pin searches hold Python's lock.
    Fixed by doing the arm, the watch and the disarm in `app/armwatch.dll`, outside the lock, and the drawing look
    too: 300 of 300 then, none twice, worst disarm 0.06 ms; a medallion canary 20 of 20; a real travel matching
    (docs/RESEARCH.md "The disarm outside Python").
  - Events, cutscenes and dialogue are not detected; the game never offers Travel during them.
  - Towers and temples built 2026-12-07 (docs/RESEARCH.md "Travel on every icon the game's map travels to").
    Travelled to on the game through the player's app the same day (its log): a Skyview Tower (Tower03), the Water
    and Fire Temples, a lightroot (CheckPoint142) and shrines; the Spirit Temple from the surface with the player
    the same day, landing where the game's own Travel does (1402.62, -491.8, 3214.56).
  - The game's own Travel rule per icon kind, the Room of Awakening, the Hateno lab and the Central Mine built
    2026-12-07 (docs/RESEARCH.md "What unlocks each" and "Three by names of their own"): the Room and the lab
    travelled to on the game the same day (the lab with the game's map open, closed by the app).
  - The Central Mine's icon (2026-12-07): travelled to with the player the same day, landing where the game's own
    Travel does (-821.81, -417.62, 1940.61).
  - The Travel Medallions built 2026-12-07 (docs/RESEARCH.md "Travel to a Travel Medallion": the game's own call
    through main+0x283340c, a vtable copy and the pair in a page of the app's own in the game's process): the canary
    20 of 20 and one travel matching the game's own Travel to the unit and the facing; a second, medallion 1 in the
    Depths, the same day: (-822.98, -420.39, 2198.92), yaw -0.6205, its stored Rot -0.62043.
- **On every recomp of game 1.4.3** (2026-12-24, the player: no feature held back for a recomp being experimental): the running program
  is asked for the five functions of the game that Travel needs (`fasttravel._lacks`), not its name. Done on UltraTears 0.4.0, three
  travels (docs/RESEARCH.md "Travel on other recomps, and on other versions"). No Travel, with the reason in the Status tab: a program that
  keeps the game's memory in a window (SkyboundTOTK), and every version of the game but 1.4.3 and the three below.
- **On game 1.2.1, 1.1.0 and 1.0.0: DONE 2026-12-24**, another way than 1.4.3's, as these versions write the two words that one borrows
  themselves: two functions of the game's own in a row, the first of which ends the call itself (docs/RESEARCH.md "Travel on game 1.2.1,
  1.1.0 and 1.0.0"). Tried by Claude first on 1.2.1 and 1.0.0, running: harmless calls first, 160 on each, 40 of them with the whole game stopped at a random
  moment; then a shrine, out of a shrine to a tower, a Travel Medallion, with the game's map open, from the page's own cards, and with the
  game stopped just as the app writes. Reviewed the same day: eight findings, all fixed, the main one that a new frame of the game is now
  counted and no longer taken from the time that has passed. At the player's word Claude then went through it as a player does, the app's own
  window beside each game's: eight travels on each, all of checklist `tvl16` and the games pausing behind other windows too; nothing went
  wrong. Then the player set up a recomp with game 1.1.0 and gave their word for the next release, once it was tested there: the same two
  functions, its places measured, a row of its own, 80 harmless calls, twelve travels by itself and 15 as a player does, in the packaged
  program, from the saddle of a horse and from a ledge among them; nothing went wrong. What held it back from releases is gone from the
  code. The versions between (1.1.1, 1.1.2, 1.2.0) and 1.4.0 to 1.4.2 have no Travel, and that is settled (the player, 2026-12-24: leave
  it as it is and block what is not supported). Each would need its places measured and a row of its own: only when a recomp that people
  play brings one of them.
- Open, a small one (seen on 1.1.0 on 2026-12-24; the code is every version's): a travel asked for while Link talks to someone is refused, as it
  should be, but with "Link is already travelling." for its reason, since the game's word for a travel is set in a talk too.

## The order of the work (the player, 2026-11-24; the Release roadmap of 2026-11-30 replaced it)

Every feature first, then the player's checklist pass, then the release steps:
1. Build, in this order: the Korok features (puzzle lines, the puzzle type, help without screenshots: 1 to 3 below),
   chest contents (4), boss pictures for pinned entries (6), Skyview Tower regions on hover (8), notes on pins (9),
   statues, pots, trees and ores through search (7), the Autobuild share card, import builds from another save, the
   Compact window hotkey, the map on a phone (the two "After the release" items, built before it).
2. With the player in the game, recording flags during walks: the new collectibles (5), the Old Map spots, the
   icon rules still to confirm (towers, lightroots, the Great Fairy's frame).
3. The player's bulk test with the checklist, and the fixes it brings.
4. VirusTotal (the player's go), then the GitHub build (Actions minutes: not before), signing and the release.

## The player's list of 2026-11-30 (15 items, triaged the same day)

Decided with the player: dungeon maps show only what is inside (no chasm); every way of showing a Compendium entry
shows its picture; the Legend gets None (everything off, pins too) and Pinned only; four files leave the repository.
DONE 2026-11-30: the tower hover removed (10); chasms at every zoom once found (1); dungeon maps only inside (1);
refineries and Forge Constructs at full strength once the game shows them (14); Great Fairy Fountains open or closed
from their Great Fairy's own flag, AppearGmaeData of her placement, two of them crossed (6); "Show where it is
placed" pictures and a retry (9); None and Pinned only (5); the repository cleanup (4); the experimental checks
(13, 15): each counted step numbered and naming the status row it confirms, that row tagged "check N", the line under
the live row gone once all are done (Riding and the horse step are the same thing: the step is what to do, the row
what the app saw; it stays optional, not every save has a horse).
Notes on the player's stamps and pins (2) DONE 2026-11-30: keyed by kind, symbol or colour and place
(focus.js noteKey); a note pins nothing; a mark's note goes when one mark goes between two live readings
(pruneMarkNotes: loading another save or a failed reading changes many and removes nothing). To check: row pin15.
Still to do, in this order:
- The dragon off its line (7) DONE 2026-11-30: the body's line drawn at the head's height (the slant had moved it by
  its height difference), the line taken from the rail the reading names; measured in dragon3d.js. (The body already
  followed the rail's curve.)
- The pin animations (3) DONE 2026-11-30: pins drawn with the game's PaAppMapPinBtn_00 (Pattern = colour, Select
  = hover, its LoopRandom at a phase of each pin's own, In then Sp when a pin appears; the darkening blend 'sub';
  docs/RESEARCH.md "The map's pins"). Not seen in the game: whether Sp plays as a pin is placed (row pin16).
- Left-click cards for icons (8) DONE 2026-11-30 (`web/card.js`, the design shown to the player the same day): a
  card beside the icon with its picture, name, kind and region, its state as a tag (each kind's done flag in the
  game's words), what the app knows (contents, puzzle, devices), From Link, the coordinates, the note, and Pin, Note,
  Route and Remove (own stamps and pins). None for R.I.P., Last Location, the horse, place names (medallions got one 2026-12-07); a temple
  still opens its map. `spike/test_card.js`; checked in the page. To check: row card1.
- Live first, save fallback (11) DONE 2026-12-18 for 1.3.0, gap by gap: up to 20 s of the old save's live values
  (re-checked at every refresh for 5 s after a load, `livedata.LOAD_SETTLE`), medallions, R.I.P., the Last Location,
  the dispensers' items, stamps and pins falling back at loading screens (held while the game runs, `web/main.js`
  noteMedallions and the like), pins without a save fallback (`SaveState.pins`), the quest count, weapon level and
  chest contents only from the save (live in `live_done`), stamina not tracked (the Link card's wheel, `web/stamina.js`,
  docs/RESEARCH.md "Link's stamina"). Kept by decision: the Link card's values skip the agreement check (they are the
  game's own fields by name, shown live while it runs).
- Answered, no change: the Blood Moon resets no chest (12: all 1,566 chests' flags are saved permanently).

## To look into (the player, 2026-11-24)

- **The Link card's play time**: once the number grows (hours in the hundreds), where it sits in the card does not
  look good. Review how the Link card's UI is laid out (hearts, stamina, rupees, the play time and its total).
  DONE 2026-11-24: the play time is in the card's top row beside "Link", the hearts and rupees side by side in the
  middle of the line under the coordinates (checked with 1,234 and 9,876 hours and 999,999 rupees).

## After the release (agreed 2026-11-23)

- **The map on a phone or tablet:** the app shows a QR code that opens the map on a phone on the same Wi-Fi (the
  same page, its own window size), to follow Link on a second screen while the game is fullscreen, as Nintendo's
  Zelda Notes is used. Paired by the code: the server's key (`Handler.guard`, 2026-11-17) is in the QR, the server
  listens on the local network only while pairing is on, and the player can end it.
- **A hotkey to show and hide the Compact window** over the game without leaving fullscreen (chosen by the player;
  the window takes no focus, as the test windows must not).
  DONE 2026-11-30: `app/hotkey.py` (Windows' RegisterHotKey in a thread of its own; a key alone only for F13-F24,
  Pause, Scroll Lock), `totknotes.py compact_toggle` (shown with SW_SHOWNOACTIVATE and topmost, hidden, a minimised one
  restored; the page's Keep on top button told; opened with its button the window is on top too since 2026-12-25), the gear's Compact window card (`web/main.js`), kept in config.json
  "compact_hotkey"; only in the app's own window (WebView2). Checked: `spike/test_hotkey.py` (a real registration, a
  taken key, a press, the window on and off without the focus moving) and the launcher's window code against a test
  server (the window opened, hidden and shown by three presses, the focus never moved, three runs). pywebview's own
  `focus=False` did take the focus (WinForms' Show, then its browser focused once shown): a window the hotkey opens is
  made hidden and shown by the app once its page has loaded. Closing the main window closes a hidden Compact window
  (else the app would run on with nothing on the screen). To check: row start11.
- Then the features below, from other interactive maps.

## Next features, from other interactive maps (agreed 2026-11-23)

Compared with Zelda Dungeon's map, Map Genie and the Object Map (objmap-totk.zeldamods.org). Everything here is built
from the game's own files, code and live state, automatically; nothing is copied from those sites (their written hints
and screenshots are their own), and no screenshots are taken by hand (the player, 2026-11-23).

**Agreed, to build:**
1. Korok puzzle lines: a line from where a puzzle starts to where its Korok is, gone once that Korok is found. From
   the map files' actor links (checked 2026-11-23): a carry puzzle's `KorokCarryPassenger_Pair` (the Korok you carry,
   -696, 1574) links to its `KorokCarry_Destination` (the friend, -1025, 1857) and its `KorokCarryProgressKeeper` (the
   app's korok_carry marker); a glide puzzle's `FldObj_KorokGoalBlock_A_02` (beside the Korok) links to its
   `FldObj_KorokStartingBlock_A_01`; races (`FldObj_KorokGoal_A_01`, 34 links), plugs and chains (`FldObj_KorokPlug*`)
   link the same way. The game's Korok table: `Banc/MainField/HiddenKorok/MainField.hiddenkorok.byml` (CarryKorok,
   HiddenKorok). spike/actors.py does not keep the actors' `Links` yet (and actors.pkl is a first-run leftover now).
2. The kind of Korok puzzle in its tooltip: each `Npc_HiddenKorok*` has a `HideType` (11 for the glide one); the
   names are behind the game's `HiddenKorok_HideType` (main+0x2C835E3, read at 0xF7BE14), to be read as the place
   categories were. A short line of our own words per type ("Glide to the target", "Lift the rock", "Bring the Korok
   to its friend").
3. Korok help without screenshots (instead of the other maps' hints and pictures):
   - The puzzle's start point in the tooltip (from the links of 1), with its distance from the Korok; clicking it
     centres the map there.
   - Live distance and height to the Korok from Link ("35 m ahead, 18 m above you"), and "you are at the start" with
     the direction and distance to the target once Link stands at a puzzle's start. The near ping (pin8) as now.
   - Optional, later: a picture of the puzzle's object (glide target, stone circle, balloon, rock) drawn from the
     game's own model with the Autobuild renderer (web/build3d.js).
   DONE 2026-11-24 (1 to 3; docs/RESEARCH.md "Korok puzzles", `importer.py korok_puzzles`, `web/korok.js`):
   - Every hidden Korok's kind by the game's own name for it (its HideType: the enum's names in the game's code,
     `importer.HIDE_TYPES`, checked against what the map files place at each kind), and words for every kind but
     CeilingClipper (34) and StickWall (6): 760 of the 800, and all 100 friends.
   - 221 lines (100 Korok friends, 59 silhouettes from their stone block, 34 races, 28 glides), only from links, under
     the icons, following their Korok's icon (with Show undiscovered on, the legend, the zoom), gone once it is found.
   - The tooltip: the puzzle object's picture drawn from the game's model (the Autobuild renderer; 21 objects, all but
     the rocks, whose textures are not in their model files), the kind, "Its start: 35 m north, 19 m above" (its
     stone block, its friend), "From Link: 6.4 km west". A line at the foot of the map while Link stands within 6 m of
     an unsolved race's or glide's start, or a Korok to carry.
   - Not built: clicking the start in the tooltip (the tooltip cannot be clicked; the line shows it on the map).
   - CeilingClipper and StickWall worded by the player (2026-11-24): Ascend up through the wooden log in the ceiling;
     cling onto the Korok platform on the side of the wall. Every kind has words now.
   - Pictures for 785 of the 900 (2026-11-24): the 100 Korok friends drawn as the Korok to carry itself, each with its
     own skin, mask, backpack colours and hand leaves (its map entry's looks, coloured by the game's own shader formulas
     read from two frame dumps: `partmodel.korok_figure`). Before that,
     685: every Korok with an object, and the 24 dives' rings of lilies or lotus
     pads drawn as they lie (from the map's merged groups). Before that, 659: the rocks drawn in their own stone (the
     ground's texture array, `partmodel.py terrain_albedo`), the broken shelters, the little statues, the Castle's
     bell, and the strays farther from their objects (the distances measured again). No picture for the 241 with no
     object (75 swirling leaves, 38 invisible, 26 diving, 100 to carry, 2 with nothing near): the Korok itself would
     be one, but its bark colour is applied by its own shader at run time (docs/RESEARCH.md "Korok puzzles").
     The 75 swirling leaves and 38 invisible Koroks (particle effects): no picture. Option 1, their effects' own
     textures side by side (the leaf, the sparkle as a loop, the glow), was built and shown to the player on
     2026-11-24, who did not like how it looked: taken off the tooltip. The first run still exports the textures
     (`app/korokfx.py`, effects/<texture>.png), which option 2 needs. **Parked (the player, 2026-11-24): option 2**, the
     effect as it moves in the game: decode each emitter's settings in `Effect/HiddenKorok.esetb` (count, where they
     spawn, speed, spin, size and colour over time, life) and run the particles in a small animated picture. Days of
     work, mostly the VFXB emitter format. The 2 river dives float over
     seaweed (found from the player's screenshot): all 26 dives have their ring.
   - The 8 Autobuild parts with a BC5 normal map (format byte 7: `DungeonWater01_Nrm` and the like) are read as BC5
     since 2026-11-24 (they were noise before); their blue, which build3d.js takes as the gloss, is the file's own
     channel order's one (full gloss). Where their materials take the gloss from was not read: a frame dump of the
     Autobuild menu with one of them would say.
   - For the in-game session (step 2 of "The order of the work"): a look at one of each kind worded from its name
     only, to confirm the words: LeafEffect (1) 821, -330; Diving (2) -284, 609; InvisibleKorok (5) 246, -822;
     RepairAbandonedBuilding (13) 762, 11; KorokCatch (17) 285, 1960. A frame dump with a Korok on screen
     (CLAUDE.md, the recomp's frame dump): how its shader colours the bark (`UMii_Korogu_Body_ColorChange_fcl`), to
     draw the Korok for the kinds with no object.
4. What is in a chest, in its tooltip and in Quick search ("Hylian Shield" finds its chest): each chest's
   `Drop__DropActor` (checked: all 36 chests of three map sections have one), named by the game's item names. The
   game's map never shows it: only with Show undiscovered on, or once the chest is opened.
   DONE 2026-11-24 (`importer.py chest_loot`, `web/markers.js lootShown`, docs/RESEARCH.md "Chest contents"): 1531
   of the 1572 chests named (the other 41 name nothing; 6 of those, props and locked stand-ins, are left out since), "Holds: Falcon Bow" in the tooltip, and Quick search finds
   a chest by what it holds ("hylian shield", "old map"), both only with Show undiscovered on or the chest opened.
   Dishes named as the game names them ("Energizing Elixir": the effect from their ingredients' CureParam), and
   every one of the 1531 shows the game's item icons in the tooltip and in Quick search (2026-11-24,
   `importer.py loot_items`). For the in-game session: the 41 that name nothing (35 in the temples and Hyrule Castle,
   6 surface chests already open or not to be opened): what one of the temple chests gives (the chests' own default
   is a Small Key; docs/RESEARCH.md "Chest contents").
   A chest's weapon follows the player's progress since 2026-11-24 (`app/levelsensor.py`, docs/RESEARCH.md "What a
   chest's weapon becomes"): the game's level sensor turns it into a better one of its series ("Royal Claymore with a
   random bonus" where the files say Knight's Claymore), worked out from the save. For the in-game session: a chest
   with a fused material (is the material turned too?) and one in a shrine, opened and compared.
5. Collectibles not on the map yet: Sage's Wills, Yiga schematics, the Autobuild schematic stones, paraglider fabrics.
   Each needs its found flag, recorded during a walk as for the dispensers (log every flag with Link's position).

**Also agreed (the player's questions, 2026-11-23):**
6. Bosses: no legend kind. Pinning a Compendium entry (a boss, or any other placed one) draws each place with the
   entry's own Compendium picture in a round frame with a soft glow, as the dragons' pictures are drawn
   (`dragonSprite`), instead of today's gold dot (`entrypin`). Quick search already finds the entries.
   DONE 2026-11-24 (`web/compendium.js entrySprite`): 36 px (at a 1080-pixel window), the pins' gold as the glow; the
   gold dot until the picture has come.
7. Goddess Statues (`TwnObj_GoddesStatue_*`), cooking pots (`Item_CookSetOnFire`), cherry trees (`Obj_TreeCherry_*`),
   Zonaite and ore deposits: not legend kinds (the rule: no more legend entries), so nothing new shows by itself. They
   are found through Quick search ("cooking pot": Pin nearest / Pin all), and the ores and Zonaite join the item finder
   and the farming route. The map stays as it is until the player asks for one.
   DONE 2026-11-30 (docs/RESEARCH.md "Goddess Statues, cooking pots and cherry trees"): 18 Goddess Statues (the
   ones the game lets Link pray at), 170 cooking pots (lit or not), 8 cherry-blossom trees, as kinds found only
   through Quick search (`core.js` findOnly: off, no legend switch, shown once pinned, and listed in Nearest). The
   ores and Zonaite were already there through their Compendium entries; they are pinned at every 2nd and 10th place
   (the Compendium's 600 places an entry). `spike/test_findonly.js`; checked in the page. To check: row pin14.
8. REMOVED 2026-11-30 (the player): Skyview Tower regions: while Show undiscovered is off, hovering a part of the map the game has not revealed yet
   outlines that tower's region (the game's own masks, UI/Map/MainFieldOpenMask, already read for the reveal) and names
   its tower, with the distance from Link. No permanent lines on the map.
   DONE 2026-11-24 (`web/towerarea.js`): the region traced through the game's ground mask (marching squares), the
   tower named by the game's own place name (the importer now names all 15 towers from LocationMsg, "Rospro Pass
   Skyview Tower", where they were "Skyview Tower (Tower15)"), "Not on your map yet", and the distance from Link. On
   the sky the ground's region is outlined (a tower opens both). Checked in the page with one tower marked not
   activated (the save here has all 15).
9. A note of your own on a pinned icon (Map Genie's custom notes): a short text kept with the app's pins, shown in the
   icon's tooltip and its Nearest row. Small; worth it for reminders ("come back with a fire weapon").
   DONE 2026-11-24: `web/focus.js` (`pinNote`, `setPinNote`; kept by the icon's key in `totknotes.pinnotes`, which
   the server keeps with the other settings), written from the right-click box (`stamps.js`). Writing a note pins the
   icon; unpinning keeps the note (an Unpin all must not wipe them), emptying it removes it. Only the game's placed
   icons take one: the kinds the app makes from the save or the live game move or go. `spike/test_pinnotes.js`;
   the tooltip and the Nearest row checked in the page. To check: the player's checklist row pin13.

**Not taken:** the lightroot under each shrine (each lightroot lies under a shrine: it would only show what Show
undiscovered already shows, and spoil it with it off), screenshots, accounts and cloud progress, share links,
travelling merchants, a search over every object in the game.

**Shared builds from Reddit (checked 2026-11-23):** the Zelda Notes QR codes hold no build, only a Nintendo Switch App
link, `https://s.nintendo.com/lp1/znca/game/5935781783175168?path=/totk/schema-stones/<id>/add`; the page behind it
only says to open the Nintendo Switch App, which fetches the build from Nintendo's servers with the player's Nintendo
Account. Not importable without signing in to Nintendo's service through an unofficial route, which the app will not
do. Only the app's own codes and QR pictures import.
Agreed instead (2026-11-23):
- **A share card for the app's own codes:** the QR picture made like Zelda Notes' card: the build's drawing (the
  Autobuild renderer, web/build3d.js, lit as the game lights it), its name and the QR, saved as one picture, so recomp
  players have something worth posting and anyone with the app imports it in one step (the reader already takes a
  QR picture).
- **Import builds from another save:** point the Autobuild tab at any progress.sav (a save copied off a Switch with a
  save manager, after the player added a shared build there through the Nintendo Switch App and used it once, or a
  friend's save); it lists that save's Autobuild history with the drawings and gives each build a code or puts it
  into the game, as the app's own history does. The app reads the history from saves already (app/autobuild.py). The
  only exact route to Nintendo's shared builds that needs no Nintendo servers; copying a Switch save needs a modded
  console, so it is for the players who have one.

## Map icons: when the game shows them (2026-11-17)

The rule found so far (docs/RESEARCH.md "Icons without Show undiscovered"): the game marks most things found as Link comes
near by setting their place's `IsVisitLocation` (a shrine at 17 m, a well at 5 m, a cave on stepping into its
entrance, measured by logging every flag during a walk), a dispenser by its own `RecycleBoxData.<id>.IsVisit`.
Applied: shrines, towers (unverified in the game: the save's two open towers are its only visited ones), caves,
wells, places, dispensers. Koroks, chests, Bubbul gems and Addison signs keep the agreed exception (found ones show).
Special cases to check and build later:
- Old Map spots: marked once their Old Map has been read (docs/RESEARCH.md; needs a snapshot while one is read).
- Big and middle place names (SkyArchipelago, SpotBig*/SpotMiddle* but SpotBig and SpotMiddle themselves, and
  SpotBigWithNameIcon) may show once the Skyview Tower over them is open: the function at main+0xED9000 tests
  `IsVisitLocation` under that category mask (0x4_00FD_FA00 at 0xED973C) and `IsOpenCannon` a dozen times. Check
  the next time a tower is opened (log flags, compare the game's map before and after).
- Lightroots: shown once lit (`ArrivalPointState` Open). Whether an unlit one shows once Link has been near
  (`IsVisitLocation.CheckPointNNN`) is not checked: walk past one in the Depths without lighting it.
- The same function tests `IsGet` of `Obj_Warp` (the game's "can travel" flag, not the Travel Medallion, which is
  `Obj_WarpDLC`), `OpenWarpPoint_BlueprintShrine` and
  `IsAppearKorok` / `KorokCarryProgress == Clear`: to read for what each decides.
- The Great Fairy Fountain's icon frame: the fairy (frame 2) is drawn; the game may draw the flower (frame 0).
- Dispensers: after IsVisit the map's test has a radius check where a bit at +0x51 of the map object is set (likely
  the minimap), not identified.

### Map icons the game adds at run time (open, nice to have; the player, 2026-11-17)


The player asked that every icon the game's map shows be shown too (Show undiscovered off: when the game shows it; on:
always). Those not drawn yet are registered by actors' AI while they are loaded, not kept in the save (found by
scanning every pack and event file for MapIcon nodes):
- Gibdo hives, `OneShotRegisterAndUnregisterWithMapIconGerudoNest` (ZombieNest.root.ainb, input IsRegister): the
  `FldObj_Gerudo_ZombieNest_A_02`/`_A_04` placements (two in the desert at B-7, those of the Lightning Temple) and the
  `_ForDungeonBossGerudoBattle` ones (the temple's boss and four in the Depths).
- The golf ball, `...GolfBall` (WoodBall_Golf.root.ainb): only during its minigame (`BallBring_MiniGame`, creator at
  B-4 by `Npc_MiniGame_Golf`).
- The sages, `ExecuteRegisterAndUnregisterWithMapIconSage` / `ShowMapIcon` (NpcSage blackboards, Riju's
  `NpcSageRougeMapIcon`): where they are, following Link.
- Sidon, `ExecuteRegisterAndUnregisterWithMapIcon` (`Npc_ZoraB001_Around`, one placement at I-4).
- The Fire Temple's rolling pillars, `...MovableRail`.
- Gibdos of Riju's defence of Gerudo Town, `OneShotRegisterWithMapIcon` in `_LocalModule_1d39d637f345`
  (`SageOfGerudo_DefenseEnemyNum`; likely the GerudoChara part, unconfirmed).
Plan: read the map's own list of registered icons in the running game (the dispenser's icon class, its test at
main+0x20FCC48 and its `mc_AddMapIcon` at 0x20FCDF8, sits beside five others with `mc_AddMapIcon` at 0x20F677C ...
0x20F8470), so the app shows what the game's map shows, where it shows it. Each needs the game at that moment to
verify (a save at Riju's hive quest, with sages, at the golf minigame). For moving ones "always" can only mean
where the running game has them.

## Autobuild import

Done (`app/autobuild.py`, the Autobuild tab): the history read from the save in the menu's order with its favourites,
a share code per build, and a code put into the running game as the history's first build, a favourite, in the slot of
the build the menu lists last that is not a favourite (records, order and flags, both copies each, written in that
order). Checked in the game by the user (2026-11-16): the menu lists it and it builds. Not done: the two 10-slot arrays
(`0xC180ADF7`, `0xBBF85FD5`, empty unless Zelda Notes was used: probably its designs). A picture of a build: DONE 2026-11-10, the
game's own where it has drawn one, else drawn from its parts (`web/build3d.js`, docs/RESEARCH.md).

## Daily item bonuses

**What Zelda Notes did:** once a day it gave a small bonus in the game (for example better weapon durability, more
stamina, a material). The game has a status UI for it (`Pa_BonusStatus_00`, with its `BonusIn` animation), so the
receiving side is in the game's own code.

**Found**: the game has the whole feature. The Daily Bonus is a key item (`Obj_DailyChallenge_00`, pouch category
`DailyChallenge`: "You can activate the results of a Daily Bonus, which you get from ZELDA NOTES") that the player
uses from the inventory; its 22 effects are named by the messages `LayoutMsg/InstantTips_00` `DailyChallengeEffect*`
(RecoverWeapon, RecoverBow, RecoverShield, RecoverSword, ExHeart, ExStamina, ExBattery, MaxLifeUp, MaxStaminaUp,
AttackUp, DefenceUp, SpeedUp, SilentUp, SwimUp, Light, ResistHot, ResistCold, ResistElectric, ResistBurn, ResistMiasma,
ResistSlip, and Hot, Cold and Thunder attack up). Item sharing is the Item Box key item (`Obj_ItemBox_00`). Neither is
in a save that never used Zelda Notes, and no logic file or code string names the data they use.

**How Zelda Notes ran it** (Zelda Wiki, Nintendo's Zelda Notes page): a Switch 2 Edition feature. Once a day the
app's roulette, 12 slots that repeat (a bonus can take two of them, which makes it likelier; some have a level, as
Equipment Repairs ★★★), gives one bonus. It is not applied at once: it is activated in the game from the Daily Bonus
key item. Some sources say a day's bonus lasts 24 hours and the roulette changes daily (one says at 8 p.m.).

**Found since** (2026-11-03):
- 24 effect messages, not 22 (also SilentUp... and the three attack ups; see the list in `InstantTips_00`).
- The game gives the two key items itself: code at main+0xD61C08 adds `Obj_ItemBox_00` and then
  `Obj_DailyChallenge_00` to the pouch (category 9) where they are missing, from a table at main+0x36ED350. It is one
  of the quest-step helpers there. This player's pouch in memory already holds `Obj_DailyChallenge_00`.
- The effects are not game data: no Enum of GameDataList has their names, and no code or data string spells them
  outside the messages. The pending bonus is most likely held by the code that talks to Nintendo's servers (which the
  recomp does not have), so it has to be found in that code, by the item's use: the Pouch_00 messages "There is no
  Daily Bonus effect to activate." (2007) and "Daily Bonus cannot be activated right now." (2036).
- `direct_file_save_related.sav` is not it either: it holds the Autobuild slots' picture numbers (Draft_NNN.png).

**Parked** (2026-11-03; user, 2026-11-16: perhaps later as the app's own, more useful take on it, not the official one): in this 1.4.3 build the Daily Bonus is the Switch 2 Edition's ("Ounce"). The program
imports no network functions; the pouch's "no Daily Bonus effect" / "cannot be activated" messages (Pouch_00 2007 and
2036, built as `20%02d` by main+0x211390C) are never asked for; the load fix-up's check (main+0xD62B58) never adds
the item. Added to a save by a research script (not published; slot 0, still there, hidden), the game
keeps it through loading and saving, but the Key Items screen does not list it. Going on needs a code patch
(recomp/patches-v143.txt style) to show it, and the activation code may not be in this build at all; else the app
applies effects itself.

**Plan**

1. Find how the game receives a bonus: the game data fields or the system call the bonus UI reads, starting from
   the code that uses `Pa_BonusStatus_00` (main+0x958ABC, main+0xC4FB7C).
2. List the bonuses the game knows (their names and effects, from the game's texts and parameters).
3. Grant one a day from the app, as Zelda Notes did: the app keeps the date of the last one in its own data, picks
   or lets the player pick, and sets it through the same path the game expects.

**Open questions:** whether the bonus arrives as game data (simple to write, like stamps) or through a system
service that the recomp would have to provide.

# Test report of 2026-11-09 (the user's bulk test)

**Fixed the same day** (each is in `Features and Test Checklist.html`):
- Choices not kept between runs: the page kept them in the window's storage, which belongs to the page's address, and
  the port is a new one at every start. Now kept by the server (`prefs.json` in the data folder, `web/prefs.js`).
- Regional Phenomena pointing at the wrong region: a quest step can point to several places, each with a
  `BlackOutFlag` (Bool or BoolExp) that takes it off the map; only the first place was kept. 18 quests have such steps.
  Now every place is kept (`app/adventure.py` `dests`) and the server says which are off (`qoff`, save and live).
  All 253 quests: Step_ enum values match the step names exactly; steps without a text keep the text before.
- Character profiles listing every version: the game's own table (`UI/CharaDirectoryParamTable` in Bootup.pack) picks
  one by flags (`pver`), and gives the list's order.
- "Show undiscovered" is off at first; a shrine counts as found from Open (state 2), not Appear (115 shrines are at
  Appear on a new game); a dispenser once the game's own IsVisit for it is set (found 2026-11-17, docs/RESEARCH.md "Device
  Dispensers": set as Link comes near; the map's test reads only it);
  dragons once in the Compendium (no other record of meeting one is in the save).
- Pinned chip on one line with an Options panel; coordinates in the compact window above the bar; Compass mode removed;
  "Show N skipped again" in the compact window; the row tooltip rewritten; shrines stay while something is pinned; the
  dragons' rail dashes fixed to the map.
- The game is looked for with a Toolhelp snapshot (9 ms) instead of starting `tasklist` every 2 s (130 ms and a new
  process each time). The lag with the game closed could NOT be reproduced in a browser (a frame 2.3 ms, 9 redraws in
  3 s idle), so this is a likely cause removed, not a confirmed fix.

- First click on an icon after opening stuttered: an icon picture is unpacked and sent to the graphics card the
  first time it is drawn, and the effects' pictures (the flash, the hovered look) are first drawn then. Now all 166
  are made ready shortly after start, 3 ms at a time (`main.js` `warmTextures`). In a browser a first hover and click
  took 10 ms a frame against 3 later; now 3 both times. Not measured in the app's own window.
  Still there (the user, 2026-11-10), so measured in a WebView2 window of its own: the first click froze the window
  230 ms while every frame drew in under 2 ms. Cause: the flash's streak layer has a second texture
  (`Ohtasan_Elec~s`) that only the materials' texture lists name, so it was first fetched at the first click, and a
  picture arriving rebuilds the legend (`iconsArrived`). Every material texture is now fetched at start
  (`main.js` main); the first click then has no frame over 7.2 ms. Left as is: any picture that arrives late still
  costs that rebuild.
- Pin rings as the game draws them (2026-11-10): the two beam textures of every ring are combined as the game's own
  UI shader does (`web/gl.js`, docs/RESEARCH.md "Two textures are combined"); the ring stays whole about half a second before
  breaking into arcs, as the game's does. The click flash's recording could not be aligned well enough to confirm it
  separately (its ring is thin and fast); it follows the same code.

   Settled with the user (2026-11-10): the lag with the game closed is fixed (item 4 below, confirmed by hand); a
   Device Dispenser counts as found once the player has used it once, which is when one of its devices is known (the
   app's rule, so nothing to change); the Depths' reveal is done as far as the game can be watched (item 1).

   **Still to do, easiest first (agreed 2026-11-10; worked from the top):**
   a. DONE 2026-11-10. Play time: show both counters (A and B of item 3), the user's choice; nothing found online says the game shows
      one of them (it shows none in its menus; the console's profile keeps its own). The second counter's
      number was written wrong in the notes (0x3F8DCA46); it is 0x3F8D9D86 (1066245510), fixed.
   b. DONE 2026-11-10. "Show undiscovered" on the surface and the sky: the tiles' finished versions (every tower's region surveyed,
      every story change made), as it already shows the whole Depths.
   c. DONE 2026-11-10 (a falling, quieter tone at 90 m). Ping near: a different sound when Link leaves a pinned icon's range.
   d. DONE 2026-11-10 (input.js followToPin). A quick-search or Compendium pin goes into Follow Link (its auto-zoom to the nearest pin).
   e. DONE 2026-11-10 (the capsules' item icons, UI/Tex/Icon/<capsule>; firstrun VERSION 22). Dispenser tooltip
      with the devices' own icons.
   f. DONE 2026-11-10 (heropath.js medalsOf, goalsOf; server.py story_counts): ten Zelda Notes medals with their
      tiers, and completion goals (temples, Dragon's Tears, the Depths revealed, old maps, dispensers, dragons,
      profiles). Misko's treasure left out: the data has only its places' visited flags, not the treasure found.
      The nine Zelda Notes medals whose counters are not in the save (Monsters' Bane: enemies defeated 500/1,000/2,000/4,000;
      Material Collector 1,000/3,000/5,000/10,000; Weapon Collector 100/300/500/1,000; Wealthy: rupees collected
      10,000/30,000/50,000/100,000; Zonai Researcher: Energy Cell slots expended 100/300/500/1,000; Zonai Power User:
      Ancient Powers used 100/300/500/1,000; Sage's Sworn Friend: Sage abilities used, the same; Distance Trekker: 100/300/
      500/1,000 km; Culinary Researcher: meals eaten, 100/300/500/1,000; Zelda Wiki "Medals in Tears of the Kingdom").
      LOOKED INTO 2026-11-11, NOT FOUND, left out: a snapshot of all 28,000 scalar game-data fields (spike/snapdiff.py)
      before and after one enemy defeated, and before and after one of everything (meal, rupees, material, weapon,
      Ultrahand, Zonai energy, a walk, two enemies; no Sage ability yet in the test save), changed only session counters
      (several that fall back to small numbers on a death or a load, a float 0 -> 3651 and an int 0 -> 26 that are 0 in the
      90-hour save too, so not lifetime totals) and story flags. The 90-hour save holds no counter of the size the medals
      need (the only unnamed one, Int 0x2EA7FFD1 = 5,059, did not move when an enemy was defeated). The game has the PlayReport
      system (Nintendo's play reports, strings in main.bin), so the totals are most likely kept by Nintendo's side from the
      reports, not by the game. Counting them in the app from now on would not match Zelda Notes' lifetime totals.
      Sage ability used once on the main save (2026-11-11, snapdiff before and after): only Hero's Path's last index, a UInt and a
      Float moved (a clock and a position); no counter for Sage abilities. So none of the nine medals' counters is in the game's data.
      Was: More achievements (the game's medals and records, Zelda Notes', the app's own): which ones to be agreed.
   g. DONE 2026-11-10 (heropath.js heroPlaybackOn, heroFigIn). Hero's Path: playing (also a seek or back/forward held)
      turns Follow Link off; the figure is its hollow outline (IsCurrentLayer frame 0) on another layer; the figure
      shows at the head whenever the path does, its In played forwards as the path appears (turned on, or its legend
      entry hovered) and backwards as it goes. The game's switch (mc_FootprintDisplaySwitch, main+0x21558e4) only
      changes the map's mode; the look is the part's own In. Also fixed: the path's first draw in a window of no
      size threw and stopped the map's frames (gl.js ensureTargets).
   h. DONE 2026-11-10 (travel.js mapChange, from LoadingFade_00_MapChange: the old map to frame 30, faded out by 70,
      the new one faded in by 110, held to 140, over black; the player icon's Warp before it). Fast travel while
      following, the Follow Link chip with Link out of view (from frame 30: nothing to hold), and a quick-search or
      Compendium pin out of view (the pin shown, then the map eases back to Link and the auto-zoom takes both in).
      Timing measured on two recordings of real fast travel (screen at 29 fps, live readings beside it): the
      loading screen's icon warps out 12 frames after Link's position jumps, the map change starts 21 frames after
      that (both runs agree to a frame), and the icon warps in when the change ends (frame 140), seconds before he
      forms in the world. The app now runs on that clock (travel.js TRAVEL, travelStep), Follow Link on or off.
   i. DONE 2026-11-10 (notes.js session, renderSession; server.py played_check, SaveState.match_slot). The session
      is the running game's: the first live reading of a run of the game is the baseline, the latest is compared
      with it (so loading an older save goes back), and when the game closes the last reading stays as "Last
      session" until it starts again. The slot picker is gone: the save shown is the one the game plays, found by
      matching its Bools and Enums with every slot when a save is loaded (the play time counter jumps), and a slot
      the game writes takes over; the newest save without the game. On this PC the loaded save matched exactly
      (0 differences; others 7 to 17; slots that tie on every flag told apart by the play time since 2026-12-18, the
      newer having been taken: 1.4.0 f for an app that attaches after the load).
   j. DONE 2026-11-10 (totkfmt.GAMES; server.py game_root, save_root; gamecode.main_base). UltraTears 0.3.1 is the
      same TotK 1.4.3 (its main the same size, the same romfs files and index format), so the map's data serves both;
      its folders (data/romfs, userdata/save, userdata/cache) and program (UltraTears.exe) are known by layout, and
      saves and live data follow whichever game runs (else the one that ran last, config last_game). It loads the
      game's main at 0x800000000 in read-write memory (its src/runtime/rt.h; the recomp: 0x7000000000, read-only),
      which the app's search skipped: it now looks at writable memory too. Tested with it running: attached, every
      signature found at the same offsets, Link, camera, map, values, GameData and the live done flags all read,
      its slot 4 matched as the save played.
   k. DONE 2026-11-10 (tabs and the game's pictures; autobuild.js autobuildHtml, autobuild.py store_pictures,
      importer write_schematics, firstrun VERSION 24): the game's three tabs with its icons and words; Favorites = the
      favourite history builds, then the favourite schematics (the menu counted 6 / 8: five builds and the Fanplane);
      Schematics = the owned ones in Game/BluePrint/AutoBuilderDraftOrder's order, each schematic's IsOwned /
      IsFavorite / IsNew from a game data struct named by its members (found by favouriting one with the menu open);
      the builds' pictures are the game's own Draft_NNN.png (the IntArray 0x4058267A gives slot k's number, checked:
      "History: 1", slot 19, showed Draft_018), copied by the app while the game runs so they last. Schematics show the
      game's own pictures (Game/BluePrint/Texture). The "New" mark of a schematic not looked at yet (its IsNew flag) is
      drawn as the game's menu does, at the card's Pa_New_00 place (2026-11-10): only the word (AutoBuilder_00's `New`)
      in yellow (255, 217, 0, from a screenshot of the game) with a soft glow, 12.5% of the card's width, no box (the
      PaAppNewMark_00 layout's navy box is not what the menu shows). Checked against the game: the flag of the
      Hovercraft was set in the running game (a Bool written at its place), the menu showed the mark, the app showed
      the same live; the game clears the flag once the card has been looked at.
      Builds the game has not drawn (2026-11-10, web/build3d.js, app/partmodel.py): drawn from the parts' models
      (exported once each on first use into <data>/parts), each at its record's first matrix (the 38 floats: three
      3 x 4 matrices, one per rigid body of the object, then 1, 0), lit by the game's capture light
      (CaptureLight/Draft). Camera fitted on the outlines of the 46 schematics' pictures: front, 28 degrees down, an
      almost flat lens, the build's box centred filling 80% (overlap 0.79); exposure 8.5 matches their brightness.
      The record also keeps the build's box (autobuild.bounds: 6 floats 252 bytes past the parts, centred on the
      build's origin; it matches the parts' models), which the drawing is framed by; it did not change the fit.
      No stored view direction was found in the record's tail. Measured on the player's 27 builds that have a game
      picture (2026-11-10, outlines only): 22 are seen from the front at 20 to 27.5 degrees; 5 from another height
      (2.5, 10, 45, 52.5 degrees, one fitting badly at any). Camera refitted on those 22 (pitch 24, the box filling
      85% of the height and 80% of the width): full-picture overlap 0.87 (0.82 before), short of the 0.90 aimed at;
      the rest is a 10-20% size difference per build. Repeatable (2026-11-10): three pictures deleted and redrawn
      by the game (another run, Link elsewhere) came out byte for byte the same (one within 5/255), so the view is
      fixed by the record alone. Per build, an orthographic camera with its own pitch and visible height matches
      the game's outline at 0.95 to 0.985 (26 of 27; one fails at any): only those two numbers vary. Not the rule
      for the size: the record's box seen at that pitch, a sphere round it or round the parts' models, or the
      outline's own extent (each 15% to 100% apart between builds). Code read so far: the capture state machine
      (main+0x896fe8: its build case only saves Draft_NNN.png), the readers of the record's box ([manager+0x3c50]
      +0x1800: main+0x1d42474 and +0x1d42b0c are Autobuild's placement in the world, a box cast in front of Link),
      the record's reader (main+0x9a30a0), the capture camera's fields (main+0x1a3b9b0: CameraPos, IsSetCameraAt,
      CameraAt, CameraRotate, CameraFovy); no 16:9 orthographic matrix stays in memory after a capture (scanned).
      RenderDoc (1.47, tried 2026-11-10) cannot run the recomp: it needs VK_EXT_external_memory_host, which
      RenderDoc does not offer. That same extension lets the GPU read the game's own memory, so the capture's
      camera was found there instead (spike: scan for 16:9 view-projections, then watch the block as pictures were
      redrawn): a 5 degree perspective view aimed at the world origin, the build's origin there, from a camera
      position the game keeps per history slot in the save, Vector3Array 0xC5BF2815 (and 0xEF74DCA7, the same
      direction nearer, for the build's small icon). DONE: the app reads them (live and from the save) and draws
      with them (outlines 0.96 to 0.994 on 24 of 27 builds; one failed for a part with no model, the Korok friend's
      backpack: DONE 2026-11-11, drawn from its helper-bone file's model (the shape matches the game's picture; the game tints
      it with a random Korok colour (UMiiParam Korog ... "Dynamic"), so ours is untinted); history slots 12-15 of the user's
      main save are glitched builds that cannot be made as Autobuilds, so the game draws them oddly (user, 2026-11-11), share codes carry them (TOTKAB1), and putting a build into the game writes them into its slot (checked: a
      copy put in is drawn pixel for pixel as its original).
      Still open: materials (Zonai stone colour), animals' poses, objects without a model. CLOSED 2026-11-16: the other rigid bodies (a wheel's spin, a lever's angle): the record keeps their physics state but the game's own pictures show every body at rest (docs/RESEARCH.md, Autobuild, 'The moving parts'),
      Measured 2026-11-11 on the Fanplane (the app's drawing against the game's own schematic picture, different framing): mean
      colour (125, 137, 116) in the game, (113, 136, 107) in the app; the middle brightness is the same (127 and 128), the
      app's shadows deeper (10th percentile 83 against 95). So the difference is small: the colour balance a little greener,
      the fill in the shadows lower, which points to light the capture light does not describe (sky or environment lighting),
      not to the materials. Not pursued: it would mean reading the game's lighting passes.
      the materials' finer look, and animals in their rest pose. 2026-11-11: the glow of an emission-mapped part now takes the
      part's own albedo colour (it was a fixed green; the Zonai glyphs are gold in the game), strength 5 as in the Zonai
      light materials' parameters. Last try, same day: (1) found in each material's render state (FMAT +0x40, a pointer array of
      strings) the blend mode 'opaque' / 'mask' / 'translucent' and 'seal' (a decal): the stone is 'opaque', and the app cut out
      every texture by its alpha, which punched holes in it; now only non-opaque materials cut out and decals are skipped
      (partmodel FORMAT 3 keeps both, and the raw parameter block, FMAT +0x58 / size u16 at +0xA8). (2) The game's pictures
      are flatter and lighter than the three lights give; a fitted pale veil (build3d.js BUILD_VEIL, 0.35 of (0.86, 0.85, 0.75))
      over all 25 builds with pictures brought the mean colour error from 30.4 to 11.7 and the spread's from 18.8 to 3.5. FITTED,
      not read. Not solved: the Key Crystal (white in the app, cyan in the game) and the glass/crystal insides of Zonai
      containers: their colour comes from shader parameters; the parameter names are in the shader archive
      (Shader/material.Product.140...bfsha, 94 MB; its names table is parsed only as far as 16-byte (name, type, index) records)
      and the hash the FMAA animations use for them was not identified (tried on the 545 names of Shader/ExternalBinaryString.bfres.mc,
      whose first table holds exactly their 64-bit hashes: xxh64, xxh3, murmur3 (x64 and x86), murmur64A, CRC64 (6 polynomials), fnv, blake2b, md5, sha1, sha256, cityhash: no hit).
      The Emm textures are BC4 masks, not colour.
      DONE 2026-11-16 (docs/RESEARCH.md 'The lighting'): the fitted veil, exposure and emission are gone; build3d.js draws the game's
      own pipeline (G-buffer packed as the game's material shaders pack it, its lighting shader transcribed, its sky cube,
      its tone map, its resample), constants read from shader-programs.bin and the running game. 25 builds: 39.9 -> 26.2
      levels rms. Open: the metal = 1 material option (option names are hashes), emission colours of materials other than
      the four read (the Hover Stone's and Ancient Ball's green glow above all), the Key Crystal's own shader, glass, decals
      (the Steering Stick's glyph), the shadow map's framing, normal maps capped at 256 px.
      LAST STRETCH 2026-11-17 (docs/RESEARCH.md 'The last stretch'): layered glow materials, decals, the textures' own mips and
      culling of alpha-cut materials; 23.6 -> 18.16 levels. Open: the Zonai container's glass and insert glow (needs a
      capture timed on its drawing: log only a short window, or a trigger on the build renderer's own pass), the Korok
      backpack's model and placement, the Key Crystal's shader, the Steering Stick's pose, culling the opaque materials
      once the glass is in.
   l. Later (agreed 2026-11-10; the user will install every game version and every port to test with): every game
      version (1.0.0 to 1.4.3) and any native port. Found by what they hold, not by names: the game's files (a
      folder with romfs.bin + index.json or Pack/ZsDic.pack.zs, any name, a couple of levels deep), the saves
      (wherever slot_0N/progress.sav sits), and the running game (a process whose program sits in a folder with
      game files, so a new port's program name needs no change). The first-run import finds its versioned files by
      pattern (the highest Product.NNN present; about 10 names are 1.4-only today: Product.140/142/143, and since task
      k Pack/Bootup.Nin_NX_NVN.pack.zs's AutoBuilderDraftOrder and Mals/USen.Product.142's AutoBuilderDraft.msbt
      and AutoBuilder_00.msbt; also the Autobuild menu's schematics exist only from 1.0, Zelda Notes' from 1.4) and reads the
      game version from them, shown on the setup page and in the panel; a clear message for what cannot be read.
      Features that exist only in 1.4 (Zelda Notes' key items: Autobuild import, Daily Bonus) hidden on older ones.
      Ports known (2026-11-10): TotK PC Recomp (valentderah; game 1.1.0, 1.2.1 or 1.4.3), UltraTears (kuraeow;
      1.4.3), SkyboundTOTK (NotRexed; 1.0.0, beta, source only). Not covered even then: a port that does not keep
      the game at its Switch addresses (guest = host), drops the game's own code from memory (the signatures are
      found in it), keeps saves in another format, or runs off Windows (the app reads memory through Windows).
   Fixed between the tasks (2026-11-10): letters a pixel off the line in the panel (i, T, F): the Rodin fonts'
   CFF hints; the fonts are now written without them (importer.unhinted, fontTools, firstrun VERSION 23).
   Depths test DONE 2026-11-11: the shared mask point (radius 9: Rikonasum, Sijnin, Ramobnukas, Eknupup), a save
   loaded after each lightroot was lit: absent with one, two and three of the four lit, present with all four
   (weight 1, rate 1.7318, the rule's), as the app has it. Each new lightroot's entry turned from -1 to +1 at the
   rule's rate (Ramobnukas 5.1234 against 5.1235, Rikonasum and Eknupup 5.2372 against 5.2373), so every capture
   was the new state. Learnt on the way: in this run of the game the table was built only when a save was loaded, not when
   the lightroot was lit or the map opened; it stayed in memory about 15 s, in a buffer (0x15CB..-0x15CE..) that a
   full 5-second pass can miss, so spike/maskfast.py re-reads that window ten times a second.

**Open, as found on 2026-11-09 (kept for their notes):**
1. **Depths reveal, third pass (2026-11-10): done from the game's own values, nothing fitted.** The table the game
   hands its mask shader was caught in the running game's memory (`spike/maskwatch.py`: it scans the memory every 5
   seconds for rows of lightroot places and keeps 4 MiB round each hit; the table is there only while the mask is
   drawn, on loading a save and on lighting a lightroot). Three captures: 2 lit (the save before Nihcayam), 3 lit
   (Claude lit Nihcayam in the game), all 120 lit (the main save). What they show, all of it in `web/mapgl.js`:
   K = 1.09; the mask is drawn as 80 tiles of 1000 units, each with the entries of the 7 x 7 cells round it; a lit
   lightroot has weight 1 and rate 2 ln(2K) / (nearest lightroot's distance x PlusMetaballScale), so that alone it
   reveals half way to its nearest neighbour; an unlit one weight -1 and that rate / 0.6 (and MinusMetaballScale),
   which is why a patch is smaller towards an unlit neighbour; the 11 extra points rate 2 ln(2K) x 10 / Radius; the
   places are the lightroots' LocationAreas (4 are up to 0.9 units from the lightroot itself). The app rebuilds all
   three captures from the game's files entry for entry (10,860 entries, rates within 0.003%), and its patch edge is
   within 0 to 8 units of the game's map with one lit and 5 on average with two (the fitted version: 10).
   Still open, said plainly: (a) an extra point with only one of its four lightroots lit is NOT in the table (seen
   2026-11-10 with spike/maskwatch.py, Sijnin lit alone; its own entry had the rate the rule gives), so "present once
   all are lit" stands; only two or three of four lit were not seen;
   (b) Kato Lightroot's rate is what the distance to the map's north-west corner gives, not to its nearest
   lightroot: reproduced, not understood; (c) K = 1.09 and the 0.6 were read from memory and the parameter file, the
   code that computes the table is still not found, so another build of the game with other constants would need
   the watcher run again.
   The second pass, kept for the method (2026-11-09, later): the mask's FORMULA is now the game's own, read from its shader
   (`web/mapgl.js` has it in full). How: the recomp's `totk_xlate.exe --serve` translated the 177 shaders of
   `Shader/ApplicationPackage` `AglShader.sharcb` to SPIR-V (found as `tools/shader_census.py` finds them), a small
   disassembler (Khronos' grammar files) and an expression reader gave the fragment shader with 100 square roots and
   no textures: output = 3 x (clamp(P + B - 0.5) - N^2), P and N sums of K x exp(-rate x distance) x weight over a
   table of 100 (x, y, rate, weight), lengths in thousands of units, B a fade at the map's border.
   Still NOT from the code: what the game writes into that table. Looked for and not found: the table in the running
   game's memory (the mask is drawn once, when asked for: `OneShotRequestExecuteUpdateMinusFieldMapMask`), and the
   code that fills it (its parameters sit at +0x80, +0x84, +0x88 of the object main+0xbb3fc8 reads them into; no
   function reading all three was the one). So the inputs are fitted on two captures (Nisoij lit; Nisoij and Iayusus
   lit, which merge into one pill shape): K x weight = 1.04, rate = 3.12 (likely 1 and 3 = `RadiusForPearlDark`), the
   rate divided by `PlusMetaballScale`, the 11 extra points lit once all their lightroots are with the rate divided by
   their Radius. Check that holds: with all 120 lit the map shows 100% with the extra points, 82% without. Unlit
   lightroots (N) left out: their fitted part was too small to tell from nothing, though the one patch is 228 units
   towards its nearest unlit neighbour and 255 away from it, which they may explain.
   Next for this: find the table's writer (search the code for the block's name hash or follow
   `OneShotRequestExecuteUpdateMinusFieldMapMask`, main+0x256918c), or catch the table in memory while a lightroot's
   scene plays.
   The first pass, kept for the method: built 2026-11-09 (`web/mapgl.js` `depthsMask`, `depthsCover`), from measurements, NOT yet from
   the game's code, which the user asks for (read the shader `MinusFieldMapMask` and the code that feeds it, then
   replace the fitted formula). What is from the game's files: the grid (`LoadingGrid_00`, 1000 units a picture from
   the map's corner) and each lightroot's two weights (`PlusMetaballScale`, `MinusMetaballScale`, by CheckPoint number:
   the importer's `ball`). What is measured (Claude lit Nisoij Lightroot in the game on the save "Depths Backup" with
   `gamectl.py` and took the map before and after, at the 0.30 and 0.135 zooms): the patch's edge in 9 directions (228
   to 255 units, nearer where an unlit lightroot is near) and its fade against the app's own tile. Fitted:
   opacity = 0.518 x ln(1.806 x L / U), L and U the sums of (weight / distance)^2 over the lit and the unlit ones
   (edge within 9 units, fade within 0.06). A plain "lit minus unlit" form fitted the edge too but left the main save
   (120 of 120 lit) half faded, so it was dropped. Not checked: several lit side by side; the 11
   `ExtendArrivalPointList` points (not used). Not found in the code: the parameters are read through a generic
   visitor (main+0x1eb8964, +0x1eacccc), so their users are not found by the strings; the shader is compiled Maxwell
   code in a .bfsha (the recomp's `tools/shader_census.py` can translate shaders to SPIR-V).
   Also seen: the game's map could not zoom in past 0.30 pixels a unit at 1080p there (the grid's 500-unit cells were
   150 pixels), where `app.js` gives the game's levels as 2.7, 0.84, 0.36, 0.135: to check.
2. **UltraTears** (fixed 2026-11-10, task j): not recognised at all. It is another program (`UltraTears.exe`, game files in
   `data/romfs`, saves in `userdata/save`), translated ahead of time; the app looks for `totk.exe`, `romfs/` and
   `profile/save`. Needs: the folder layout, the process name, and a probe with it running to see whether the game's
   memory is laid out as the signatures expect.
3. **Play time** (decided 2026-11-10: both shown, task a): the save has two counters. A (`0xE573F564`, shown now) and B (`0x3F8D9D86`). In the
   recomp both tick alike (and both stop at times: 80 s counted in 127 s between two saves); on the user's main save
   B is 16 h 10 min ahead of A (107 h 33 min against 91 h 23 min), a gap made before the recomp and constant in it. So
   A is the active time and B the total. To settle which the game shows: compare with the load screen's time.
4. **Lag with the game closed**: measured in the app's own WebView2 window with the game closed (2026-11-09, after
   the change above; through WebView2's remote debugging port, `WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS`): 144 frames a
   second idle, panning and zooming, a frame 1 ms (1.1 ms with all 1,555 icons of the view shown), no long tasks. Not
   compared with the old code in that window, so the cause is still only likely; confirmed fixed by the user (2026-11-10).
   **Found** (the user: "especially the shrine animations"): with the game closed the frame loop drew only when asked
   to (`animate`: `if (state.live || pending)`), which the dragons' poll and the live reading did about 3 times a
   second, so every icon animation stepped 3 times a second instead of 30. The gate is gone; measured in the app's
   window with the game closed: 32 redraws a second with 120 shrines on the layer, 1 ms each (3 a second before).
5. Animations asked for: Follow Link easing as the loading screen does (hold the old spot, fade, new spot, Link warps
   in), also after a quick-search or Compendium pin; Hero's Path (play turns Follow Link off, the hollow figure on other
   layers, the toggle animation on hover).
6. Session summary by the running game rather than the save (and a summary when the game closes; loading an older
   save goes back to what was reached then); the save-slot picker to go once testing is done (always the save played).
7. Dispenser tooltip with the devices' icons; ping with a different sound when leaving; quick-search pin goes into
   Follow Link; more achievements (the game's, Zelda Notes', own); Autobuild tabs (Favorites, Schematics, History) and
   the builds drawn (still needs the 38 floats per part decoded).
8. The user's save "Gerudo and goron mixed" is an empty folder (the copy did not take): the fix was checked on the
   current slots instead (Regional Phenomena at 4thSageClear: only Gerudo left).

# Later (agreed 2026-11-03)

Left for later, in no particular order. The app should stay uncluttered: each feature lives where the player
already looks (a tab, a card) instead of adding to the map or its legend.

## Autobuild
- **Draw the builds** DONE 2026-11-10 (`web/build3d.js`, `app/partmodel.py`): a picture of each build from its parts' placements, so a shared
  code shows what it holds before it is imported.
- **Codes as pictures** DONE 2026-11-11 (autobuild.js abShowQr / abReadQr; web/qrcode.js, web/jsQR.js, loaded on first use):
  a build's code as a QR picture (each card's QR button: 81 x 81 modules for a 416-character code, error correction M,
  Save picture), and a build is read back from a QR picture opened (QR picture...), pasted or dropped on the Autobuild
  page. Tested: read back from the picture at 6, 3 and 2 pixels a module, through JPEG and blur; 1.5 pixels fails.

## Where to find things (Compendium, items, materials)
- From a Compendium/item/material card: **Pin nearest** (the nearest one to Link, as the legend's focus pins it) and
  **Pin all** (as the legend's Pin all), with no new legend entries.
  **Built** (2026-11-06): on a Compendium entry's card (placed ones), Pin nearest (nearest Link on his layer; else
  nearest the map's centre, else any layer), Pin all and Unpin (N). Kept with the other pins (focus.js
  `focus.entries`, actor -> 'all' or place numbers), shared by both windows and kept between runs; made into markers
  of type `entrypin` (not in the legend), drawn with the gold dot the app already uses for an entry's places plus the
  pins' ring, listed in the nearest list's pin tier with the entry's picture. No "not collected" mode: places have no
  done state.
- **Quick search** (built 2026-11-06): the field at the top of the panel; every word must be in an icon's name, kind
  or region (a word naming a kind, "shrine", "cave", asks for that kind, so the chests in shrines do not come); Pin
  all / Pin N not done, a row pins that one, Enter pins all, Escape clears; Compendium entries are found too (pinned
  by their row, or by Enter when nothing else is found). The region was the nearest of the 16 region names on the
  icon's layer; since 2026-12-25 it is the game's own area, and that name is still found too. 0.5 ms a search.
- The pins' rings were made again for every pinned icon each frame and drawn off the screen too: 580 pinned icons took
  a frame from about 3 ms to 16, all Koroks pinned 19 ms; now made once per frame and size and skipped off the screen,
  about 6 and 5 ms. Still more than a frame without pins (about 1 ms) when hundreds are on the screen at once.
- Fixed (2026-11-06): `heroPathCount is not defined` from renderFilters at start-up (heropath.js drew the legend before
  extras.js had run); the call is now guarded, the legend is drawn again later as before.
- **Built** (2026-11-06): "Still rings" in the pinned chip holds the pins' rings at frame 10 of the loop (no turning or
  pulsing, and no 30-a-second redraws); kept and shared like the other pin settings. A hovered row's ring still turns.
- **Built** (2026-11-06): the pinned chip's **Route** (straight line, nearest-first then 2-opt, `focus.js`) and **On foot**
  (`route.js`): a Dijkstra over (20-unit cell, stamina eighths) on the game's height maps (`/api/heights`, 100 x 100
  floats a tile, NaN = no ground), cost in seconds: run 5.5 m/s (slower uphill); a face steeper than 0.84 is climbed
  at 1.2 m/s costing 8/9 unit a metre (a wall taller than the stamina is not climbable: only level ground allows a
  rest); a drop is free but a fall over 6 m needs one unit left (the paraglider, confirmed by the user); stamina refills
  2 units a second; water (connected cells at exactly one height, 60 cells or more: the maps hold the surface, so lakes
  show and sloping rivers do not; checked against the map's blue) is swum at 2.5 m/s with no drain. The player's climb
  speed and stamina drain are not in the game's data files (only multipliers: `ClimbSpeedUp`, `SwimAccelStaminaRate`,
  in Player.pack `Component/ConditionParam`; `PlayerGameParam` has none), so those constants were estimates until 2026-11-14, when they were measured on the running game (docs/RESEARCH.md 'The on-foot route's numbers').
  The nearest 15 stops (straight order) are searched: one search per stop gives a time table, nearest-next then 2-opt on
  it (each leg from full stamina), then each leg searched again for its line; the others follow straight. Legs with no
  walking way are red and straight, not counted in the total. Cancelled when the pins, layer or ticks change. Tests: time
  never rises with more wheels (90 legs, 0 breaks); 15 stops 360 ms; all 743 surface Koroks pinned a 15-stop route in
  under 6 s with a 1.2 ms draw; Depths at 3 wheels mostly red (no gaps at 10 wheels). Ignored: Ascend, Recall, devices,
  the horse, updrafts, Link's live stamina (starts full), the Sky (no walking route).
  **Keeping it current** (2026-11-06, `focus.js` `routePlan`, `footState`): the order is a plan that stays put while Link
  walks; it is made again only when a stop is added, the layer or the stamina changes, or Link is more than 300 units
  from every leg (a warp). A stop taken away just leaves the plan. Each frame only the first leg is drawn from Link; on
  foot it is searched again every 2 s after he moves 50 units. Collected stops are known only from the game's saves
  (`state.done`), so a stop Link has stood within 15 units of this session is dropped at once too (session only). A voice memory
  is not (2026-12-28): it leaves the route when it is found, and 83 of them are found only nearer than that; with the sensor off it is a stop like any other.
  Off the layer shown, the start is where Link last was on it. Tested with a faked live position: a 400-unit walk made 1
  full search and 4 first-leg ones with the order unchanged; a 3 km warp re-planned and re-searched. Wanted next: live
  Korok / chest done flags from the game's memory (as `live_seen` reads dispensers), which would also drive the
  "Since last save" idea.
- **Built** (2026-11-06): live done flags and states for every marker whose test is a Bool or Enum (about 2,800 of 4,190:
  Koroks, caves, wells, towers, places, Bubbul, shrines, lightroots, carried Koroks, some chests), the Adventure Log's steps
  and the Compendium's states, read from the game's memory once a second (see docs/RESEARCH.md, Live memory), and the amber "not saved
  yet" tick. Not done: the Bool64bitKey flag table (about 1,500 chests, Addison signs, Old map spots; one attempt at finding
  it in memory, else snapshot and diff while the player opens a chest); Done 2026-11-09: the stats list and cards (counts, Korok
  seeds, places, Compendium, hearts, stamina vessels, rupees, play time) and the route's stamina follow the game. Measured with the game running (2026-11-09): live Bool/Enum agree with the
  save on 20,477 of 20,478 and 1,645 of 1,645, a reading costs about 7 ms a second, a Korok pickup showed within a second.
  Chest flags: opening a chest changed two unnamed Bools (no marker uses them) and nothing else; the u64 keys of the save's
  flags are found in memory (one 8-byte-stride list of 721, plus many copies in actor data) but that list did not change when
  a second chest was opened, so it is the loaded save, not the live set. The game also autosaves on a pickup or chest, so the
  gain is small; left as the save's.

## Tower reveal (asked 2026-11-11) DONE, confirmed by the user
Map tile variants follow the live flags (a Skyview Tower's region appears at once) and play the game's own map-opening effect
(Pa_AppMapOpenEf_00, the tower's G_/S_OpenMask textures; since 2026-11-16 drawn as the game's own frames show it, and
confirmed by the user against the game that day): docs/RESEARCH.md "Map tiles", checklist live20, live21. Only a
first activation plays it. The purple pulses before the cyan: dropped 2026-11-16 (not in the game's drawing, not seen by the player); the app plays it when the flag flips, about 20 s before
the game's map screen (kept: the user likes it).

## Nearest to find: by priority, not distance alone (asked 2026-11-03)
Now (`nearby.js` `nearest()`): the n nearest markers not done, on Link's layer, whatever their kind. Wanted: what
matters most first, nearly never anything already discovered or collected.
1. Pins (focus.js): always first, nearest pin first, then the other pins, at any distance.
2. The tracked quest's destination.
3. Skyview Towers not yet found.
4. Shrines and Lightroots not yet found.
5. Shrines found but not cleared (suggested addition: still something to do).
6. Device Dispensers not yet found.
7. Other quests under way.
8. Bubbul gems not collected (their caves).
9. Koroks, caves, wells, Old map spots, Addison signs, chests not done; then places not yet visited.
10. Anything already discovered or collected: only to fill the list when nothing else is in reach.
Distance still counts inside each tier (nearest first), and each tier from 3 on has a reach (for example towers
1500 m, shrines 1000 m, dispensers 600 m, Bubbul gems and caves 400 m, Koroks 150 m): beyond it, an item drops
below the tiers in reach, so a Korok 20 m away is not hidden behind a dispenser 4 km away. The user agreed to the
reaches, tier 5 and merging the two quest entries into tier 7 (2026-11-04).
**Built** (2026-11-06, `nearby.js` `nearest()`, `TIERS`, `NEAR_REACH`): the tiers above with a small tag on the first
row of each, the far ones fainter; tier 1 also takes the game's Stamp Box pins; the horse, medallions, R.I.P., Last
Location and stamps are no longer listed. Towers count until activated. Reaches not given above: quests 1500 m, wells
and Old map spots 400 m, Korok friends and Addison signs 300 m, chests 150 m, places 500 m. The main window shows at
most 3 pins; the compact window gives its rows to pins but keeps one for the tracked quest. Right click a row to skip
it ("Show N skipped again" under the list), shared by both windows. Dispensers: every one within 600 m (the save
does not say which were visited, see below). A list takes 0.45 ms (0.37 before), 0.63 ms with
something pinned and skipped. Priority order (a link under the list) moves each tier up or down, shared by both
windows; "Already done" stays last, out of reach stays below in reach, and the tracked quest keeps a row wherever
it is put.
Also wanted (2026-11-04): each row shows its tier (a small tag or colour); the compact window weighs pins and the
tracked quest more (it shows 4 rows); the player can reorder the tiers (kept and shared between both windows like
the other settings); right-click a row to skip that item until shown again.
More for the list (agreed 2026-11-06): favour things in the direction Link or the camera faces; count big climbs
or drops as extra distance; favour things near the straight way to the tracked quest or nearest pin; a cluster
("4 Koroks within 100 m") as one row that pins them all; hovering a row makes its icon pulse on the map.
**Built** (2026-11-06, `nearby.js` `NEAR_WEIGHT`): inside a tier, a climb of 15 m or more counts twice its height
as extra distance and a drop a quarter of it (also for the reaches); straight behind the camera (else Link's facing)
counts 1.3 times as far; things before the nearest pin (else the tracked quest) and within 120 m of the straight way
to it (nearer Link, a third of how far along) count 3/4 as far. The distance shown stays the straight one; the row's
tooltip says "ahead" or "on the way to ...". Turning the camera a full circle changed the order 9 times in 36 steps.
Three or more Koroks, caves, wells, Bubbul gems, Old map spots, Addison signs or chests within 100 m of a row make one
row ("3 Koroks"); a click pins them all (the map then shows the pinned view and the list their pin rows), a right
click skips them all. Hovering a row draws the quest's beam ring round its icons (the game's way of pointing an icon
out; the DecideEffect is for a chosen icon) and holds the list still. A list takes about 0.33 ms.

## Device Dispensers' contents (asked 2026-11-06) DONE (the record is `seen`; 2026-11-16 the map's rule: shown with its tower's region, ? until used, all items with Show undiscovered on: docs/RESEARCH.md 'Device Dispensers'). Also 2026-11-16: the places shown by a flag (OverrideIconFlagHash). Open: the Old Map spots (the game marks one once its map is read: find the record by snapshot and diff while the player reads one). The purple pulses before the reveal's cyan: dropped (none drawn from the map screen's opening on, docs/RESEARCH.md 'Tower reveal'; the player does not see them in the game, 2026-11-16)
The game's map shows a ? for a dispenser's items until Link has been to it, so the game keeps which ones were seen.
The plan, done 2026-11-16 as the heading says: find that record (snapshot and diff while the player visits one), show each dispenser's contents (the importer
already has them, `contents`) once seen, have "Show undiscovered" hide the unseen ones, and let tier 6 of the
nearest list mean "not yet seen".

## Built 2026-11-06 (second round, to be tested by the user: see `Features and Test Checklist.html`)
- Compact window **Compass** button: only a big arrow, the top item's name and distance (map covered), kept between runs.
- **Live values**: hearts, rupees and play time read live by name (`server.py live_values`, once a second, sent in the
  live stream as `vals`), a line under Link's coordinates. Korok seeds were not added (no single save field holds the
  count; the app derives it from the markers).
- **Session summary** (`notes.js` renderSession, a card above the Adventure log): what the saves show done since the
  first one read after the app started (or Restart): markers by kind, quests, Compendium, places, rupees, time played.
  Only as new as the game's last save. Not built: showing it when the game closes.
- Audit fixes (2026-11-06): the "This session" baseline is keyed on the save's marker count (it was retaken whenever the
  marker array was rebuilt, which is nearly every poll); Ping near notes pins already near on its first check and the
  two windows hold each other off for 2 s; dispensers with no `seen` record show their names, not ?s; a failed live
  read of one item keeps its last value; firstrun VERSION 17 so installed data folders get the `seen` fields.
  Measured: live_seen 0.8 ms and live_values 0.05 ms a second.
- **Ping near** (pinned chip, off by default): a soft ping once when Link comes within 40 m of a pinned icon on his
  layer, again only after he has gone 90 m away.

**SOLVED 2026-11-06 (read from the game's code, then confirmed live):** the record is in the save and in the game's
memory. The map's dispenser content screen (main+0x2103218) reads GameDataList struct `RecycleBoxData` (hash
0xE1131D95): one member per dispenser (named by its byml key's decimal), a struct whose member 0x9A3958E7 is a struct
with one Int per item (named by the hash of the item's actor name); the item shows when its Int is >= 1 (`cmp w8, #1;
cset w2, lt` is the unknown flag), else a ?. Built: importer `dispenser_seen_fields` (markers `seen`), server `seen`
(save) and `live_seen` (memory, once a second), tooltip ?s, tier 6 = a dispenser with a ? left. Confirmed: Put in at a
dispenser flipped its five items 0 -> 1 in the live feed 13 s later, no save. Not done: "Show undiscovered" hiding
dispensers (the game shows them all).
The notes below are the earlier, mistaken search (kept for the method):
**Looked into 2026-11-06 (two saves diffed, one dispenser used in the game between them):** no per-dispenser record
is in the save. No Bool, Enum or array changed; the Bool64bitKey flag table (where chests' open flags live) gained
nothing and none of the 30 dispensers' 64-bit keys (`Banc/*/RecycleBox`) is in the save at all. What changed was a
UInt `0x44819426` 3 -> 4 (maybe a count of dispenser uses), a UInt64 `0xe8d2aecd` 0 -> `0xf5ad1740ec366237` (not a
dispenser key; maybe the last thing interacted with), and a few unnamed Int counters, all with other things going on.
So the game most likely keeps "seen" in memory only (or on the actor). Ideas: (1) the app notes a use itself: when
UInt `0x44819426` rises (read live by name) while Link is within a few metres of a dispenser, mark that dispenser seen,
kept in the app's own data; needs one more test to confirm the counter is dispenser uses; (2) a live memory snapshot
and diff (needs Bool support in `gamedata.py`) around a use; (3) a manual "mark seen" right-click.

## More ideas (agreed 2026-11-06) ALL DONE (checked 2026-11-16: session summary, quick search, the ping, live values; the compass mode removed by the user 2026-11-09)
- Session summary: what was found this session (Koroks, shrines, chests), on request or when the game closes.
- "Since last save": a light mark on things done since the last save (what a reload would lose). DONE (extras.js
  updateUnsaved / drawUnsaved: an amber tick on the icon, checklist live12). REMOVED 2026-11-11 (user: the game
  autosaves too often for it to matter); chests, Addison signs and old map spots are live now (docs/RESEARCH.md, Live memory).
- Quick search: type a name or kind ("bubbul", "hebra shrine") and the map pins the matches.
- Optional sound (off by default): a soft ping when a pinned item comes within range.
- Compact window: an even smaller compass mode, the arrow and distance to the top item only.

## Live values
- More of the save's values live (read by name, as the horse and the medallions are): rupees, Korok seeds, play
  time and the like, next to Link's coordinates, compactly; to be weighed against clutter once seen.

## Before release (a list of 2026-11-11; what is still open of it is in the Release roadmap)
- Run on another PC (DONE by the player, 2026-12-28) and another recomp build; the offsets still taken from this build (Link's riding and warp/talk
  flags, his facing) found by the app itself. Tried 2026-11-11 on UltraTears 0.3.1 (same game version 1.4.3, globals at the
  same addresses, so nothing had to be relocated): position, facing and map worked; the riding word (+0x28CC) and the warp
  word (+0x2EE4) held 16 instead of 1 when set, so the app saw neither. Fixed by accepting 1 or 16 (server.py WORD_ON); then
  riding and warping read right on UltraTears (riding 19 s, a travel's two 5 to 7 s warp phases). Still fixed offsets: they
  could only change with another game version (the code stores to +0x2EE4 only once, a zero, so the writer was not found
  by a quick search); needs the 1.0.0 to 1.4.2 builds.
- DONE 2026-11-12: **any game version** (asked: every recomp and version, every scenario handled gracefully).
  - Game 1.2.1 (the recomp 0.4.0 installed in a folder of its own, built from the 1.2.1 update) has a
    measured row (builds.py; docs/RESEARCH.md "Game versions"). Every status row reads on the live game, 0 problems. Its
    first-run data builds from its own files with no error (70 s, into a scratch folder: 570,596 actors, 300 icons,
    509 Compendium entries, 253 quests, 120 tiles).
  - A version with no row has its layout worked out from the running game (app/autolayout.py), confirmed by Link
    moving, kept per build id (layouts.json). Tested on the live 1.2.1 game with the rows switched off: the same
    addresses as the row, every status row lit, kept and reused after a restart. The status list's Game build row
    says which of the four it is (measured / worked out and confirmed / worked out, walk a few steps / working it
    out), and the live line says "working out this game version (load a save)" until Link is found.
  - Pins, stamps and Autobuild are refused on any build that is not 1.4.3 or a row that allows them (`writes_ok`):
    until now a build without a row passed, 1.2.1 among them.
  - 1.4.3 is known by its build id, so the main recomp and UltraTears do not depend on the signatures.
  - Not verified, for the user to test (see the checklist: live28 to live30): the search on a version that really
    has no row (DONE on 1.1.0 on 2026-11-13, below; that has a row too since 2026-12-24, so the search is tried with
    `TOTKNOTES_NO_ROWS=1` now, and `python app/autolayout.py` prints it beside a known layout); the riding and fast-travel cues on a worked-out layout (the second
    play test of 2026-11-12 was not sampled: nothing was asking the test server for samples while the user played;
    the words are at the row's own addresses, which the first recording confirmed); the other-distance switch
    (`auto_other`) on a real game (only on the made-up one); a kept layout across a restart of the game itself (only
    across a restart of the server); that 1.4.3's build id sits at main + 0x3568440 in the running main recomp and
    UltraTears (taken from the decompressed main; if it does not, they are recognised by signature as before).
  - Still open: the horse's own position every frame on 1.0.0, 1.1.0 and 1.2.1 (`HORSE_CALC` None: the horse follows its
    record, a second behind); the camera's own direction there (its vector stands 0x5c before the camera's position on all three, 0x60 on
    1.4.3, `CAMERA_FORWARD_BEFORE`; measured on each on 2026-12-24, 454 to 731 readings with Link standing and the camera turning; till then the line from the
    camera to Link is used, which has no direction while the camera is right on him: docs/RESEARCH.md "The camera's direction"); pins, stamps and Autobuild on versions other than 1.4.3 (their memory places must be
    measured per version); Zonaite (guest memory in a 39-bit window at an offset, per its source: not run; SkyboundTOTK's
    4 GiB window is read since 2026-11-12, see below); the recomp's moved folders
    (its `totk.ini` or command line can put romfs, exefs and the profile elsewhere, per its source: not read by the
    app, the gear's Choose game folder covers it by hand); the Weeping of the Empire 1.4.3 beta (saves in
    `userdata-v143`).
  - Ports and versions known (surveyed 2026-11-12 from the projects' READMEs and source; not run unless said):
    valentderah/totk-pc-recomp (`totk.exe`; 1.1.0, 1.2.1, 1.4.3; main fixed at 0x7000000000; tested here on 1.2.1
    and 1.4.3), kuraeow/ultratears (1.4.3; tested), daniel-madrid-07/weeping-of-the-empire (1.0.0 tested; 1.4.3
    beta), NotRexed/SkyboundTotk (1.0.0 tested, live too since 2026-11-12; 1.2.1 builds not run),
    odinong/Zonaite (`Zonaite.exe` starting `zonaite-<version>.exe`; 1.0.0, 1.2.1; saves in `%APPDATA%\Zonaite`;
    memory window), Its-Retro/totk-test (1.0.0; saves in `output\startup\save-data\0100F2C0115B6000`),
    SuperSenad/Ultra-Instinct-Tears (`UltraInstinctTears.exe`; an UltraTears variant, 1.4.3), qwertvgty/TearLift
    (keeps the name `UltraTears.exe`), and forks of the recomp with their own releases that keep `totk.exe` and its
    layout (deadlynch k10, STS78721 SteelTempleBuild with `TotKLauncher.exe`, Rydeon95 TOTKEnhanced; zaidhawk's
    branch adds game 1.1.1). Linux-only ports are out of reach (the app reads memory through Windows). Game
    versions: 1.0.0, 1.1.0, 1.1.1, 1.1.2, 1.2.0, 1.2.1, 1.4.0 to 1.4.3; rows exist for 1.0.0, 1.1.0 and 1.2.1, the class
    for 1.4.3, the search for the rest.
- DONE 2026-11-12: **SkyboundTOTK reads live** (gamecode.attach, memprobe.GuestProc; docs/RESEARCH.md "Game versions"). Its
  game is 1.0.0 with the build id the 1.0.0 row has, so the row applies: on the running game every status row read
  (position, facing, camera confirmed, map with the shrine's name Dungeon136, save data, 4 dragons), 0 problems.
  Riding and fast travel did not register in that first play test: the second riding word and the fast-travel word
  are the upper halves of pointers (1 or 16 on the ports whose heap is above 4 GiB, 0 on SkyboundTOTK's 32-bit ones),
  now read as pointers on every port. Checked by replaying the user's SkyboundTOTK recording (98 s, a travel of 1,515
  units and an 11 s ride) through `Live`: both read and both confirmed. The search takes its riding and fast-travel
  words only at rest (flag 0, both pointers null) since the same day. Checked that evening on the live 1.2.1 game
  with the rows switched off and the test server sampling while the user played (walk, a 16 s ride, a travel of
  1,270 units, a shrine): `python app/autolayout.py` printed the row's own RIDING, WARP and everything else; Link
  found 1.3 s after the server started; the layout confirmed and kept; the travel's two phases read (6.4 s and
  5.1 s); the shrine's name found 1.2 s after its map name went empty (Dungeon031); every status row ok, with
  Riding, Fast travel, the camera and the map Confirmed, 0 problems. Riding went off for 1.7 s right after
  it first came on: the user had jumped off the horse and got back on (his word), so the reading was right.
  The main recomp (1.4.3) the same evening, sampled while the user played: known by its build id ("The build the
  live readings were made with"), every status row ok, Riding (27 s), Fast travel, the camera and the map
  (Dungeon031) Confirmed, 0 problems, pins and stamps read live (9 stamps); and `python app/autolayout.py` on it
  printed 1.4.3's own layout for everything the search finds, so the search is checked on three versions (1.0.0
  on SkyboundTOTK, 1.2.1, 1.4.3). Not checked: the fixed reader on the running SkyboundTOTK (the game was closed
  by then), riding and fast travel on UltraTears and Weeping of the Empire after this change (checklist live24,
  live26), and placing a pin or stamp or putting in an Autobuild on 1.4.3 after `writes_ok` changed (it reads).
- DONE 2026-11-12: **pins, stamps and Autobuild on every version** (docs/RESEARCH.md "What is written into the game").
  Found by the fields' names through the game data manager (gamedata.field_places), read on any build, written
  only after what the names lead to has equalled one of the player's saves in this run of the game
  (mapmarks.write_proof). Nothing is measured per version. With the user on the running 1.2.1 game: a stamp and a
  pin placed, seen on the game's map, kept through a save and a load, removed; a build put in, first in the
  menu, a favourite, built (the user unfavourited it afterwards; the app read it back so, with its picture).
  1.4.3 keeps its measured places. Open: (1) run `spike/markscheck.py` with the main recomp open: if the names
  lead to the measured places there too, 1.4.3 can go by the names and the shape search (2 s) and the three
  offsets can go; (2) not run on 1.0.0 (Weeping of the Empire; SkyboundTOTK, whose writes are offset by its
  window's start: livestamps.write) nor on a worked-out layout: the first write on each should be watched as on
  1.2.1 (checklist live32); (3) a build is not put into an empty history slot on these builds (its record size is
  0 and what the game needs set for it was not measured): it takes the place of the last listed build that is no
  favourite, also in a history that is not full (1.4.3 uses the empty slot, as before); with every build a
  favourite the put-in says so. To measure with a save whose history is short: what an empty slot needs set.
  (4) every write on 1.2.1 was sent by the test server's API; the Stamp Box and the Autobuild tab's Put in were
  not clicked on that version (checklist live32). (5) done 2026-11-13, next entry.
- DONE 2026-11-13: **1.4.3 written to after the change, and the game's own pin rule.** With the user on the
  running main recomp: `spike/markscheck.py` printed by name == measured for every mark array and for the
  history's records, order and favourites (open item (1) above can be done: 1.4.3 by the names, the shape search
  and the three offsets dropped; not done, its measured path is the one checked); a stamp placed, seen, kept
  through a save and a load, removed; a build put in, first, a favourite, built, kept through the save and load (it
  took the place of "Zonau Container + Fan + Fan" in the user's 1.4.3 save). The pin placed 12 m from Link was
  never seen: the game takes a pin away once Link is within 20 m of it across and about 25 m below to 28 m above
  (docs/RESEARCH.md "The map's stamps and pins"; found by reading the slot while writing it: gone 6 ms later, then by pins
  at set distances). A pin 60 m away showed. The app now does not write a pin inside that and says why
  (mapmarks.PIN_REACHED; checklist live33); the 1.2.1 test's pin was 68 m from Link (he stood at 1061.65, -1277.71, the pin at 1000, -1250), so it says
  nothing about the rule there. On 1.4.3 the pin was seen but not taken through a save and a load, and the refusal
  was sent through the test server, not clicked in the Stamp Box; refusing is the app's choice (before, the pin was
  written and the game dropped it; what the game's own map does with a pin set that near was not tried). Not measured:
  whether the height range is the same on other versions (the rule is the game's, the numbers were read on 1.4.3).
- DONE 2026-11-13: **the user's test of every recomp, and what it turned up.** Tested by the user on Weeping of the
  Empire, SkyboundTOTK, the 1.2.1 game (through the app's own Stamp Box and Autobuild tab) and UltraTears: every live
  feature, stamps and a build put in, all working. On the main recomp a pin under 20 m gave the app's message, and
  stamps and pins farther off showed in the game. Game 1.1.0 (no table; the recomp installer's build): with the app
  open while the game was started, Link showed at once but no camera, and fast travel and the shrine never got their
  confirmation; after the app was started again everything worked. Found with a test server that logs every search
  (three rounds of the user starting the game):
  (1) at the title screen the camera's own transform is what the most places hold, and it was taken for Link, his
  jump to the save's place counted as walking, and the layout was kept; in play that object follows Link a few units
  off. Now Link is looked for only in a loaded world (the map's name) and taken only with his camera beside him, a
  jump of 30 units no longer counts as walking, and layouts kept before are worked out again (autolayout.VERSION 2).
  (2) the moment a save loads the map's name is there and Link is not: the camera rule covers it (seen in the log:
  the name found, nothing taken, then the kept layout read Link 3 s later).
  (3) a search made while Link walked took his transform's second copy (0x60 on), and with it no words and a copy of
  his own position for the camera: the first copy is taken now, and the camera's place must hold the camera's position.
  (4) two searches 45 s apart both fell into a fast travel, so the riding and fast-travel words stayed unknown: asked
  for again once a second now (a few reads).
  docs/RESEARCH.md "Game versions" has the measurements. Open: a version whose camera or map name the search cannot find is
  looked for with only one of the two after a minute with a save loaded (never with neither: the title screen has
  neither), which no game has exercised. From the review of the same day: the camera's partner must not be a
  transform in Link's own object (his transform a frame behind, when he moves fast); the copy beside the map's
  name is used on a worked-out layout only once confirmed, and dropped if it did not go with Link; a pin is not
  refused while Link is in a shrine (his position there is the shrine's own); folders behind a junction are not
  listed. Not taken up: on a measured row that one copy now decides during a travel where two sources had to agree
  (as the vote does on 1.4.3); not seen through a death, a void-out or a save loaded from the menu on those rows.
- DONE 2026-11-13: **fast travel in step on every version** (livegame.Live.AHEAD; docs/RESEARCH.md "When a fast travel shows").
  The app's position jumped 3.4 to 4 s late on every build but 1.4.3, because there Link's own transform had the say
  and the game moves it only as he forms; the copy beside the map's name takes the destination as the loading screen
  begins. Measured on the main recomp (each source read every 2 ms), fixed for rows and worked-out layouts, and
  checked with the main recomp treated as an unknown version (two travels). Open: seen by the user on Weeping of the
  Empire, SkyboundTOTK, 1.1.0 and 1.2.1 (checklist live35).
- DONE 2026-11-13: **slow start** (24 s before the window): the game folder chosen was SkyboundTOTK's, whose 304,207
  game files are loose, and listing them went through os.walk, os.path.getsize and os.path.relpath (24.0 of the
  24.2 s, profiled). Through os.scandir it takes 0.7 s (totkfmt._files_under; the same listing, checked file by file
  on its UI folder). The main recomp's packed files took 0.4 s before and after. Not a cost of the new live code.
  Note: the app's map data (cache/built.json) has been built from SkyboundTOTK's 1.0.0 files since 2026-11-12, when
  that folder was chosen in a test; the gear's "choose game folder" points it back to the main recomp.
- DONE 2026-11-13: **Autobuild page** (web/extras.js). It follows the game while open (asked every 2 s, 17 ms a
  time, the list written again only when it differs); a pasted code and the build it shows stay (every change of
  the save's progress wrote the whole page again and emptied them: the "deleted after a few seconds"); Put it in the
  game says what happened in a line under the button, the button goes once the build is in and stays for another
  try when it could not be put in; the link "Show the app's drawing of it" under a game picture is gone (it was there
  to compare the app's 3D drawing with the game's picture while the drawing was being made; the drawing itself stays
  for codes the game has no picture of). Checked on the running 1.1.0 game in the test page: code kept through a
  progress change and a tab change, a build put in from the page and one through the API both showed in the list
  within the poll.
- DONE 2026-11-13: **1.1.0: camera cone and fast-travel timing after the user's second test.** The user's checks: live36,
  drag9, ab14 to ab16 and perf9 pass on every recomp. On 1.1.0 (the only version on the worked-out path) the camera
  cone was missing and fast travel late, sometimes Link gone. Found on the running game: the layout kept from the first
  run (version 2) had a camera place that read Link's own position and no copy beside the map's name, and the kept
  check let the old layout win and never saved. A search made while Link walks found no camera (the camera object's
  copy of his position lags by more than 1 unit) and no AHEAD (compared against the game as it is now, not against
  the snapshot the position came from). Fixed: the camera is looked for from the camera's own copies with a lag of 3
  units; the kept check takes the fresh camera, drops one that reads Link, adds AHEAD only after Link walked with it,
  and saves; `autolayout.VERSION` 3 discards old kept layouts; `keep` locks (two writers of one temporary file left
  layouts.json unreadable). Run on the real game from the old layout: the camera read on every sample after the
  save loaded, and each fast travel moved Link 3.5 to 6 s before the game's own transform. Not seen: the Link that
  vanishes (the log shows only 0.02 s with no position when the transform jumps before the copies follow); a row
  build has no such wait. Since 2026-12-24 1.1.0 is a row build too: the camera and the loading screen's counters read there from the first start on.
- RESEARCH 2026-11-13 (done the same evening, next entry): **an exact signal for the loading screen** (user: the game's own code and state are the
  truth, approximation a last resort). Tried on the main recomp with the user pressing F8 as the loading screen's map
  appears and F9 as the icon's teleport animation begins, a recorder logging beside them:
  - every scalar field of the game's data (20 Hz, 16,000 fields): no loading or transition flag changes on a fast
    travel (`Sequence_IsSceneTransitionPause`, `System_IsSaveLoading` stay put); only arrival values change (a Vector3
    and a Float, 5 to 6.5 s after the fast-travel word drops).
  - the game's code: `UILoadingFadeScreen` is a class with 4 virtuals (vtable at main + 0x372ad10 on 1.4.3; its name
    method is at 0x21531d4, found from the string 'UILoadingFadeScreen' in rodata); its one instance is static, at
    main + 0x3a82308, found by scanning memory for the vtable pointer (10.7 GB in 38 s, one hit), and it does not
    change during a travel, nor do the 22 objects it points to. The UI's animation controllers keep their current frame
    as a float at +0x20 (seen in the map screen's code, 0x2155358). The loading screen's own controllers were not in
    the 1,909 objects within three pointers of that instance (45 Hz, only changed words kept: 96,000 words changed,
    none a steady ramp during a travel). Not tried: the pool of every object within three pointers of all the program's
    globals (229,000 objects, 0.9 s to list, ~900 MB a snapshot); the code of `SeqExecuteOpenLoadingFade` (0x1fdbdb0) and
    `SeqOneShotRequestCloseLoadingFade` (0x1ff3d84), which start and end the screen.
  - the human ground truth is too noisy: F8 (the map appears) came 0.16 to 0.46 s after the word dropped on every
    travel, so the screen opens about 0.35 s after it; F9 (the icon) came 1.3 to 3.4 s after it on the same build, so
    the 3.05 s of `builds.TRAVEL_AT` for 1.1.0 (3.35 s on three of four presses) rests on presses that scatter by a
    second elsewhere. It is an approximation and is to be replaced.
  - what the recording showed: a burst of state changes within 0.3 s of the word dropping (the scene change), and a
    second wave 4.3 / 3.9 / 0.4 s later (the last shorter, the destination near), so the loading screen's length follows
    the load. The icon's warp is probably tied to the screen's own clock and the UI's files (frame counts of
    LoadingFade_00), which the app already reads.
  Then (same day, the user having agreed to a screen-capture library, `mss`, kept in a scratch folder and not shipped):
  the game window captured at 42 fps on the recorder's clock, two recordings of four travels (docs/RESEARCH.md "When a fast
  travel shows"). Result: the screen opens 0.35 s after the word drops (exact); its map fade starts 3.1 to 3.6 s
  after it on a long travel, 2.6 to 2.8 s on a short one; the current timing on the main recomp is early by 0.0 to 0.42 s
  (mean 0.22) against that. A first reading (1,334 words at a fixed 2.60 s before the fade, a static pulsing Bool) did not
  repeat in the second recording and is withdrawn. What would make it exact is the UI's frame counter (the game's
  animation controllers keep their frame as a float at +0.20), not found yet: a snapshot of the guest heap (about 3 GB,
  3 s a read) at three moments of one travel, keeping the words that rise by 30 a second, is the next experiment; the
  other is the same recording on 1.1.0 (with `AHEAD` among the sources) to measure the page's error there as it was
  measured on the main recomp, instead of assuming it.
- DONE 2026-11-13 (main recomp only): **the loading screen's own frame counters** (`app/loadingfade.py`, user: the game's
  code and state are the source of truth; a dynamic way that needs no test of every recomp). The UI animation counter was
  not in the heap around the screen's static object because the loading screen is made for each travel and kept in the UI
  manager's table (91 entries): the game's own sequence that waits for it (`SeqExecuteOpenLoadingFade`, 0x1fdbcdc) asks the
  manager by the id 0x012EA343 through a global. Found from the code (the movz/movk of the id, the global loaded before it),
  the entry through the game's own lookup, the screen's animation controllers by the bytes of the running game's own
  animation files; each controller's float at +0x20 is its frame, 30 a second (docs/RESEARCH.md "When a fast travel shows"). Read at
  the live loop's rate, sent as `load`; the page follows it (the icon's warp-out when the game's Warp begins, the map change
  with the game's MapChange, the map in full as the Out ends, the travel over when the screen closes). Measured in eight
  travels (the Warp began 1.0 to 2.2 s after the screen opened: no delay after the app's jump can be right) and checked
  against pictures of the game window (the darkest picture within 0.03 s of MapChange frame 70). It replaces
  `TRAVEL.out/change` as the timing wherever it can be read; they stay as the fallback (change now 23.4 frames, the game's).
  Status row "Fast travel timing"; the report carries the route and each travel's timeline. Checklist `live38`. Open:
  - DONE (2026-11-13 and 2026-12-24, on all five; docs/RESEARCH.md "When a fast travel shows"): run on the other builds (1.1.0, 1.2.1,
    Weeping of the Empire, SkyboundTOTK, UltraTears). Written before it: the class layouts are 1.4.3's
    (constants at the top of `loadingfade.py`) and the archive's name is looked up through `RomFS`'s revision mapping;
    SkyboundTOTK's 32-bit pointers will fail the layout check. A report from each says which. If a layout differs, find its
    offsets from that build's own code (the instructions after the id's movz/movk give the manager's offsets) rather than a
    table, and add the controller's offsets by the same search (the pointer to the data and the float that rises 30 a
    second, found while a travel plays).
  - checked offline: the three installed TotK games (main recomp, UltraTears, SkyboundTOTK) all resolve the archive and the
    three animations (sizes 1300, 196 and 108 bytes) through `RomFS`; the 1.0.0, 1.1.0 and 1.2.1 folders were not on this PC
    to check. The review's fixes were run on the live game with one travel (frames rise, no resets).
  - known cost: a screen counts as a travel's only if it opened within 20 s before the page's jump and was not closed more than
    2 s before it (builds whose position jump comes after the screen closed need that); a second teleport within 2 s of a
    close could end at once. A build whose layout differs shows "Fast travel timing" as off; it is not counted in the panel's
    problem number (user, 2026-11-13: `live_health`'s count leaves the 'load' row out).
  - done after the user's 4-recomp test (2026-11-13): the beginning warp that hid Link with no animation on Weeping and 1.1.0
    (an animation counted as begun by a state word that reads 1 from the screen's making); no warps for a shrine (a loading
    screen with no map); the loading screen's map pan (docs/RESEARCH.md "The loading screen's map pans"; the easing is a fit, the game's
    formula is not found: find the code that sets the panes' translation, `P_CaptureMap_0x` pane +0x30, to replace it);
    Follow Link on by default, kept once the player clicks the chip; the checklist's apostrophe breakage (below).
  - done 2026-11-13 (later): 1.1.0 found (a recomp 0.4.0 built from 1.1.0, in a folder of its own, build d5ad6ac7, screen
    entry 83, a worked-out layout) and read on five travels: all six objects found, counters move, panes read. The pan's unit
    is the layout's 1920 (root pane), not 1280; the page plays the pan's amount on the fitted easing (the game's panes stop
    partway on 1.1.0) with the way from the game's panes; the map change starts 23.4 frames after the Warp where its counter
    does not move (Weeping) and is fitted into the screen's Out when the load ends early; the search is kept as paths and
    skipped on the next screen (docs/RESEARCH.md "Finding the screen's objects fast"). Checklist live39 updated.
  - done 2026-11-13 (after the user's Skybound test): Link's arrow popped up early on long loads (the loading screen's icon
    replays its Warp once the map change is over; the page took it for a new start: fixed, docs/RESEARCH.md "The loading screen's icon
    warps in again"); the travel on its timers waits for the game's "formed" word; a vertical teleport (shrine to the light
    root below it) now starts a travel (3D jump). Checklist live42, live43. Skybound reads the counters (not timers).
  - done 2026-11-13 (night): official (the main recomp's 1.4.3) and experimental versions, with the steps in the status panel and a kept record per build (docs/RESEARCH.md "Official and experimental versions", checklist live44). Not built: a step for the other recomps' own differences (a shrine map name where the layout has no SHRINE places: the map step was confirmed on the main recomp even so), a prompt that opens the list by itself on the first run of a new version.
  - done 2026-11-14: the tabbed panel (Find / Notes / Legend / Status, the Link card, the game setup in the panel's place with Saves > Change..., legend presets, Hide completed for collectibles only, Nearest chips, Copy report only in Status; docs/RESEARCH.md 'The tabbed side panel', checklist pn1-pn8). The place line is the game's own area since 2026-11-14 (live46). Open: the checks the player has not made yet (every pn row, the Korok legend, the icons).
  - done 2026-11-14: **the place Link is inside, from the game** (`app/places.py`, docs/RESEARCH.md 'The current place', checklist live45): the Link card shows the first place of the game's own list (town, cave, shrine door, tower, sky island, lightroot) and falls back to the region estimate below. Open: the player's check against the game's banner, other builds, and the region itself while walking (below).
  - DONE 2026-11-14 (by the game's own area grid: the end of this entry): **the current region** for the Link card. No stored value found in memory, and the game's own LocationArea shapes are for places only (docs/RESEARCH.md 'The current region'). Next: the place Link stands in when he is inside one of those shapes (towns, caves, wells, dungeons, castle rooms: exact, from the game's grid files), else the region by the game's own tower masks (`MainFieldOpenMask`), checked against the nearest region label (`search.js regionOf`). MEASURED 2026-11-14 (live on 1.4.3, three logged sessions with the player visiting towns, caves, shrines, the sky, the Depths and fast travelling to ten places; nothing is built into the app yet). The game's `LocationMgr` (name method 0x1fb7d44; its vtable is at main + 0x36d7cf8, taken from the destructor 0x1fb70f4; one instance, here at 0x17d0b47b0, held by a manager object; a scan for the vtable pointer finds it in 3.7 s) has two readings. (1) The places Link is inside now: a list whose head is at root + 0x18 (next, prev, count at + 0x28); a pool of 32 entries of 0x68 bytes from root + 0x44, the entry's string object (pointer to its characters) first and the list node at entry + 0x58 (so the entry is node - 0x58); the byte at node - 4 (entry + 0x54) and the flag at root + 0x2929 are what the game's own getter (0x1fb7758, used by `SeqQueryGetCurrentLocation`) tests. It lists the game's LocationArea shapes Link stands in (Kakariko, Goron, Gerudo, Hateno, Tower06, Cave_HateruWest_0008, Dungeon0nn at a shrine's door, SkyIsland00nn, SkyIslands_*, CheckPoint0nn in the Depths) up to three at once, empty on open ground; the getter returns the head, or the default string below when the list is empty. This is exact and live. (2) The base location: a string at root + 0xd48 (pointer; 0x40-byte buffer): `MapArea_*` or `MapRegion_*` (Depths and sky ones too), set when a load puts Link somewhere and UPDATED WHILE HE MOVES (a flight of 8,300 units, 2026-11-14: EastHateru, WestHateru, LanayruWetlands, WestHateru, CentralHyrule, HyruleHill, TabantaFrontier, HeburaMountains, docs/RESEARCH.md 'The current place'; an earlier 280-unit walk inside one area had wrongly suggested it does not follow). Its rule is not the grid (76% of the flight's samples) nor the nearest `MapArea_` label (69%): it leads one and lags the other by up to about 70 s. A live area of the game's own at the level of the 23 `MapArea_*` names, not the 16 regions; the rule that sets it is not found. The place line is exact for places (reading 1, built: checklist live45); the app's nearest region label is not the game's rule. The base location is the game's own live area at the MapArea level but it changes 40 to 295 s (500 to 900 units) after the area grid's borders at most changes, and the game shows it nowhere (second flight, docs/RESEARCH.md 'The current place'). DECIDED 2026-11-14 (the player): the Link card's region line uses the game's area grid (`app/areagrid.py`, checklist live46), exact with no delay; the nearest label stays only as the fallback.
  - done 2026-11-14: `is_official` also asks for the recomp's installer beside totk.exe (not its release number; `test_guide.py`). The Korok friend's legend icon is the plain Korok with an x2 badge (the map is as before).
  - CONFIRMED by the user 2026-11-13 (night): every checklist item of the day passed (live17/18, live35, live38 to live43,
    map44, map45) on the builds he has.
  - done 2026-11-13: the 3D dragons stand still while the game is paused (docs/RESEARCH.md "Dragons while the game is paused"; checklist map45).
  - done 2026-11-13: the Follow Link chip's map change plays no warp at its end (user).
  - done 2026-11-13 (user: shrines and towers draw under other icons in the game): the map draws icons in the game's
    own layer order, read from blyt/PaMapIcon_00.bflyt (`ICON_LAYERS`, `layerRank`, `drawingOrder` in web/view.js): before,
    the order was the marker lists' with batches by look, so no real order. Not compared by pictures with the game yet.
    The game's own pan stopping partway: the user's guess is that the loading screen finishes once the world can be
    drawn at the new place, so the panes' code stops with it (not checked in the code).
  - Weeping's MapChange counter moves too, as on 1.2.1 and 1.4.3 (read again on all three on 2026-12-24, six loading screens each, and on four
    of UltraTears', all six objects found each time: it stands still only as a save loads, as Link walks into a shrine, and in a travel to
    where he already is). Open: not re-read on SkyboundTOTK since the paths and the root pane were added; the game's panes stopping partway on
    1.1.0 is not explained (a load that holds the UI thread? the pane code is not found); a letterboxed window was tried (window 1920x1200 over a 2560x1440 picture: the layout read 1920x1080, all
    counters fine); a different output_res (2560x1080: another layout shape) was not.
  - the guided test for a build the app cannot read (the player travels once while the app watches words near the pointer
    to the animation data for a float that rises 30 a second), and its label as experimental.
  - other approximations to replace by the game's own values: `PIN_REACHED` done 2026-11-14 (measured by bisection to 0.01 m: a cylinder of radius 20 from 25 m below to 30 m above Link, the earlier 28 was wrong; the game's own code for it was not found); the `AUTO_*` constants and the horse record's matching tolerances (`RIDE_NEAR`, the 40 and 20 units of `horse_now`) are the app's own timers and gates, not game values; the camera's direction is now the game's own camera forward vector (2026-11-14, docs/RESEARCH.md 'The camera's direction'), trusted once it has agreed with the old line. Done 2026-11-14: the on-foot route's constants (docs/RESEARCH.md 'The on-foot route's numbers'; `walkSlope` stays the route's own choice). Left: the 1.1.0 fast-travel timing, the visual fits made from recordings (map halo, view cone, Autobuild lighting). LOOKED AT 2026-11-14, THE CONE DONE 2026-11-15 (docs/RESEARCH.md 'The map's view cone': white over the ground in sRGB with opacity 0.18 x the texture's alpha, measured with burst-averaged screenshots of the game's map, replacing 0.54 x alpha^2.5; the text that follows is what was known before): (1) the view cone's layout data is the game's own and is in `cache/icon_parts.json` (`PaMapIconPlayer_00` layer `P_Light_00`: texture `Nt_MapFovy_00`, 192 x 192 layout px, pane alpha 0.7843 = 200/255, white, material blend Add / DestColor / SrcAlpha, no TEV stage); the app ignores that alpha and draws white light of 0.54 x shape^2.5, fitted to one screenshot with one ground colour (ground (68, 52, 4) to (88, 74, 37) next to Link: the blue channel rises 15 times in linear light, which no multiplicative lift by at most 1.78 can do, so the cone is not the dest x (1 + alpha) of its material on that ground, or the ground under it is not what the picture shows). A re-measurement with four full-size screenshots of the game's map at four camera headings (Link standing still, same map view, GDI screen copy as in `flylog2`-style tools) did not isolate it: the map's idle animation (a large glow ring that pulses round the screen's centre and the icons' pulses) changes every shot by far more than the cone does, and the deviation from the per-pixel median of the four was that ring, not the cone. A usable measurement needs bursts of frames per heading averaged over a whole animation cycle (so the ring's phase averages out), then the four averages' median as the ground and each heading's deviation as the cone's effect, registered on Link's icon (the layout's 1920 x 1080 over the 2560 x 1440 window: 1.333 px per layout px), against the known shape texture; not done. (2) The halo's blur (`FX_BLUR`) is the width the game's capture picture shows, fitted to a recording; the capture buffer's size in the layout files is a placeholder (12 x 12): the real one would be read from the running game's capture texture object (a crawl as in `loadingfade.py`); not done. (3) Autobuild lighting (`BUILD_VEIL`, `BUILD_EXPOSURE`, `BUILD_CAM`) stands in for shader shading (normal, specular and height maps) and the game's picture framing, whose rules are in the game's shader parameters and code: the hardest of the three; not done. STARTED 2026-11-16 (docs/RESEARCH.md 'Autobuild', the build picture's renderer): the game's picture is its world renderer's view at a fifth of the resolution, sRGB-encoded (Draft = encode(last pass), 1.34 levels), and its tone map is read and reproduced (0.73 levels). Next, stage by stage on the data in `cache/work/build_capture/` (pictures, constants and the 60 shaders of the 720p dump's frame 2582, the 4K frame's constants; `spike/dumpwatch.py files` makes another): (a) the baseline: the app's drawing of that build (Draft_008 of the player's main save) against the game's, (b) the tone map in build3d.js in place of `BUILD_EXPOSURE` / `BUILD_VEIL` once the lighting feeds it the game's HDR scale, (c) the lighting from the G-buffer and the constants (the lighting passes at half size, the composite pass `034c7b7575ab8d66`), (d) the bloom pyramid, (e) the albedo against the G-buffer's t1 (the Zonai stone, the Key Crystal).
  - DONE 2026-11-16: **the view cone from the game's own frame** (docs/RESEARCH.md 'The map's view cone', first paragraph): the recomp's frame dump showed it is exactly its layout material, map x (1 + 0.7843 x alpha) in linear light; the screenshot fit of 2026-11-15 (sRGB white-over 0.18) was wrong and is replaced in both renderers; `P_Light_01` takes its own 8/255. The map halo: its capture is made at 0.25 scale and filtered by `UI/MultiFilter/GuideKey_00.baglmf` (reduce 2, Gaussian blur x 7 with kernel 11, expand 2: docs/RESEARCH.md 'Tower reveal'); the blur shader's offsets and weights were not read, so DONE 2026-11-16: the blur shaders decoded and the outer pair solved from a second dump; the app runs the game's filter (docs/RESEARCH.md 'Tower reveal'), `FX_BLUR` removed. Not re-checked: the cone on the surface map. DONE 2026-11-16 (later): the reveal from the game's own reveal (the user activated the Hyrule Field tower twice with a watcher, `spike/dumpwatch.py`, arming the recomp's dump at the effect's own animation frames): capture at one pixel a layout unit at any resolution, a one-sample shrink, drawn in map space inside the map's pass and added in linear light with raw colours; the earlier screen-resolution blur, the screen-centred growth and the sRGB sum were wrong (docs/RESEARCH.md 'Tower reveal'). The game's sequencing (surface, then the map turned to the sky 2.5 s later) is not copied: the app plays each layer when on view (user's choice, 2026-11-16).
- DONE 2026-11-13: **1.1.0: shrine names and the icon's timing, after the user's third test.** Entering Jojon's shrine
  showed Ekochiu's: two copies of a shrine's name picked at the first visit (only two existed as he went in) stayed
  as the layout's places, never updated, and the 'two agree' rule took them while 32 other places held Jojon's.
  Now a name is taken only from 8 or more places (4 objects at least), the places are checked against a search once
  per visit (4 s in) and replaced when the layout's say otherwise (never outside a shrine), and `VERSION` is 4. The
  user then saw Link warp a few seconds before the loading screen's icon on 1.1.0. A table of seconds after the
  fast-travel word (`builds.TRAVEL_AT`, 3.05 s) was added from key presses, and removed again the same day: the
  pictures (next entry) show the presses marked the map's fade, not the icon. 1.1.0 is timed from the jump, as the
  other builds are, until an exact signal replaces it.
- DONE 2026-11-13: **dragon routes steady, no fade at a shrine's door** (web/app.js). The routes' picture was placed
  on whole device pixels while the map under it moves by fractions as it follows Link (up to half a pixel of
  stepping: the jitter; it came with the picture, the performance pass). The map's fade plays on a fast travel only
  when the map has somewhere to go: going into a shrine or out of its door (Link stays where he was on the map)
  does not fade; a fast travel out of a shrine does. The map's name and Link's position change up to 5 s apart
  (1.1.0: the name 0.9 s before the position going in, 4.7 s before coming out), and in between the page had him at
  the shrine's own coordinates near the world's origin: he now stays at the shrine until both have changed
  (placeLive), and the fade is decided by where he is when it is due, and until the travel ends. Eight made-up
  sequences run in the page (in and out, name first and position first; a fast travel out either way; an ordinary
  travel; no map name read). Not seen by the user yet (checklist live36, drag9). The routes' fix is the likely cause,
  not a proven one: if they still jitter, look next at whether the overlay and the WebGL map draw in the same frame.
- DONE 2026-11-11 (app/builds.py, totkfmt.py): **game 1.0.0 on Weeping of the Empire** works: recognised as a game (its
  player.txt names the packed game files and the overlay; saves under %APPDATA%\\nxrecomp\\TotK-engine\\userdata\\save with
  no user folder), the first-run data builds from its files (49 s; game files named by a revision number are found
  under the game's own, Product.140 -> 100), and the live readings work from a table of the build's layout
  (builds.py, known by the build id in the program's image, 0x40DF790): position (three copies of it in other
  objects at the same places as in 1.4.3 but one offset, and the transform), facing, camera, the map's name and the
  shrine's (Dungeon031 read inside one), riding, fast travel, the dragons (four found on their rails), and what is
  read by name from the game's data (rupees, hearts, what is found, chests and signs). With the user playing, every
  row of the status list reached ok and Riding and Fast travel said Confirmed; riding stayed off while he glided and
  climbed. Left off there: the pins and stamps written into the game and Autobuild's put in (their memory places were
  measured on 1.4.3 only; builds.py `marks`, `autobuild`). Not looked at: 1.4.3's own addresses were not checked after
  the change on the running game before the review (see the next entry), other versions (1.1.x to 1.4.2: each needs
  its row, measured as above), and the 1.4.3 beta build of this port (its saves are in userdata-v143).
  How the layout was found, for the next version: the manager by its descriptors against the save (it sits where
  1.4.3 has every type's descriptor), Link's object by his transform and the words that follow a ride and a warp, the
  other globals by copies of Link's position that match his transform to the float and are in other objects (a
  recording of candidate triples at 5 Hz while the user walked, rode, glided and travelled), the shrine names by a
  scan while he was in a shrine, the dragons by four records 0x68 apart on their rails.
- **Game 1.0.0, first measured 2026-11-11 on Weeping of the Empire** (daniel-madrid-07, commit 8c61da913; measured with
  probe scripts on the running game before any of the above was written). What each part needed, in the order the app
  meets it:
  - Folders: the program is `totk.exe` again (`D:\WeepingOfTheEmpire\game\TotK-PC-<date>-<commit>\`), but that folder
    holds no game files, so `totkfmt.game_of` does not know it. `player.txt` beside the program names them (`romfs=`,
    `img=`, `env.TOTK_ROMFS_PACK=...\work\extracted\v100\romfs.bin`, its index `romfs-index.json`: `{"image", "files":
    [{path, offset, size}]}`). Saves: `%APPDATA%\nxrecomp\TotK-engine\userdata\save\slot_0N` (no user folder; the running
    game works in `save.work.<pid>` beside it; a 1.4.3 beta build would use `userdata-v143`). `work\extracted\v100\
    READY.json` gives the game version; `work\engine\img\<id>\main.bin` + `main.json` are the decompressed main (for xref.py).
  - Main program: at 0x7100000000 (guest = host, found by `gamecode.main_base` as is). Its MOD0 header sits at + 8, so
    `gamecode.text_of` (code = everything before the header) reads 0 bytes. The code is 44,722,704 bytes (main.json
    `segments[0]`); in memory 74 words of it differ from main.bin (the port's patches).
  - Signatures (`live_sigs.json`, made from 1.4.3): 1 of 10 globals found (0x3ADA4E0 -> 0x464A910, its one site;
    right, it holds Link's transform). The 14 sites of five other globals do not occur in 1.0.0's code, and four
    globals have no signature at all. `locate`'s "moved as much as its neighbour" guess placed five of them: wrong for
    the two checked (8 bytes off for Link's object, 0x180 off for the manager), the other three (0x3AD9308, 0x3AD99B8,
    0x3ADA120) not checked; the four far from any found global got no guess.
  - Found by scanning the main's data and bss instead: the game data manager is the global at 0x4646C60 (1.4.3:
    0x3AD66B0), Link's object at 0x46496F0 (1.4.3: 0x3AD92B8). Inside the manager nothing moved: every type's
    descriptor is where 1.4.3 has it (Int + 0xD0, Float + 0x190, Enum + 0x250, Vector3 + 0x3D0, Vector3Array + 0x430,
    UInt + 0x790 ...), so `gamedata.py` reads the save's fields by name as it is (the horse's record followed the ride).
    Bool failed with a KeyError (0xD7191BBA) on all three tries of one run and worked in a run a few minutes later
    (not looked into; it may depend on what the game is doing). `Live.field` catches only OSError and struct.error, so
    that KeyError would escape in the app. Int64 and UInt64 were not found.
  - Inside Link's object the offsets moved, and not by one amount. His transform: + 0xB40 -> + 0xB08 (the other
    object's + 0xB78 -> + 0xB40), checked: the rotation is orthonormal in every sample and its forward (r[2], r[10])
    is within 1.5 degrees (median) of the way he moved, riding and on foot. From a 148 s recording at 10 Hz with the
    user fast travelling, talking and riding, the words that were set and nothing else:
    riding (on 19.4 s, Link within 36 units of the horse's record, which moved with him): + 0xEC0 and + 0xECC (hold
    1), + 0x287C, + 0x2884, + 0x288C and + 0x2FCC (16), + 0x804 (4), + 0x1024 (32). Which two answer to 1.4.3's
    + 0xF10 and + 0x28CC is a guess (+ 0xEC0 and + 0x287C, both 0x50 lower); a recording of the same object on 1.4.3
    would tell which neighbours fire with them there.
    warp (on 6.8 s with Link still, off for the 4.1 s loading, when + 0x2E18 is 1 and the position jumps 2,900 units,
    on 5.2 s; then on 18.4 s with Link still while the horse's record jumped to his side, taken to be the talk with the
    stable hand; the order was not asked): + 0x2E8C and + 0x2EEC (16), + 0x2E90 (1). 1.4.3's is + 0x2EE4.
  - Not looked at: the three position chains (many copies of the position hang off globals, not matched to them), the
    camera, the map name (candidates: globals 0x45E76F8 + 0x34C and 0x4649DE8 + 0x404 held 'MainField'), dragons, the
    horse calculators' vtable, the object flags table, and the map data itself (1.0.0's romfs was not imported).
  What this changes: last session's forecast (signatures carry the globals over, only three offsets are tied to the
  version) did not hold on 1.0.0. Ways on, for the user to choose: (a) a table per game version (globals and offsets,
  filled by a test like this one for each version), (b) signatures made per version, (c) finding things when the app
  attaches: the manager by its descriptors against the save worked with no table; Link's object was only told apart
  here because the user rode and travelled on request, so that part is not table-free yet.
- DONE 2026-11-11, before any support for 1.0.0: the live status list (server.py live_health, /api/live/health; the
  panel's live row opens it, main.js noteHealth). Each live feature is ok, read (no cue yet), wait, off or bad, judged
  against something independent of the reading (riding: Link 20 units on with the horse within 12; fast travel: a
  300-unit jump within 20 s of the warp word); a line under the live row counts the off and bad ones. With it: every
  reading in live_sample is taken by itself (one that raised used to drop the whole sample, Link's position included,
  with nothing shown), gamedata._find no longer stops on a save field the game does not have, Live.position drops
  all-zero and out-of-world triples (two chains reading zeroed memory agreed), and gamecode.locate tells which globals
  it only estimated. A reading counts as missing only if it never came in this run of the game and Link has been
  there 10 s (the camera, the map's name and the warp word are empty at times by design), and a missed ride only at
  a pace above Link's own (9.5 units a second), so a whistled horse running after him is not one.
  Checked with the games running: Weeping of the Empire 1.0.0 with the first version (every row off, with the
  reasons), the main recomp with the final one (12 rows working; riding and fast travel confirmed with the user
  playing, on the version before the last fixes). Checked on made-up states only (no game): a build whose code cannot
  be read, a moved build (6 of 6 signed globals found: no alarm; 2 of 6: off), the title screen for 30 s (no alarm), a
  horse following Link on foot (no alarm), a ride with the word off (bad). A sample on the main recomp: 0.33 ms
  without the status parts, 0.34 ms with them. Not checked: UltraTears, a real title screen, the final version on
  1.0.0, and the KeyError fix on the game that showed it.
  Setup, as it is: the folder chosen before, else a running game's folder, else a folder dialog; a folder counts only
  with romfs.bin + index.json (or Pack/ZsDic.pack.zs) under romfs/ or data/romfs/. With only Weeping of the Empire
  installed nothing passes (its files are in work\extracted\v100, the index is romfs-index.json), so the dialog
  refuses every folder: to fix with the 1.0.0 support (read player.txt beside the program).
- The Depths reveal, map tiles after story events and the Daily Bonus (above). Pin beams: dropped by the user (2026-11-16).

## Performance (measured 2026-11-03, 1400 x 900 at 150%, game running)
Done: the map draws a frame only when it would differ (Link or the view moved, or an animation stepped at the
game's 30 frames a second) instead of every display frame (about 7.5 ms of the page's time per frame: at 144 Hz a
whole processor core); the 3D dragons are posed only while on screen; the dragons' rails are a picture made once per
zoom (1.7 ms a frame to 0.3); the horse is no longer looked for non-stop while it is out far from Link (each look
reads the game's memory for some seconds).
Then: toScreen no longer reads the canvas's size (a layout read, 15 times slower: 0.8 ms a frame zoomed in); each
marker's look is kept between frames; the dragons' bones are posed without making arrays (3.4 ms to 0.15 with all
four on screen); one reader of the game for every open page; the large tiles kept are three screens' worth (at least
40) instead of 140. A frame of the map: 4-6 ms before, about 1 ms after (zoomed out with the four dragons, 1.3 ms).
Then (2026-12-18, docs/RESEARCH.md "The live readings' two paces"): the server read every value 250 times a second
while a page was open (about 3% of a core then; 7.7% on 2026-11-17; 12.4% on 2026-12-18 with the readings added
since). Now only what the timed features need is read that often, the rest at moments or once a second: 7.2%, Link
standing still. The native sampler for the rest is in the roadmap.
