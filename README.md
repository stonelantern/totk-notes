# TotK Notes

A live map and notebook for **The Legend of Zelda: Tears of the Kingdom** on PC, in the spirit of Nintendo's Zelda
Notes. It follows Link while you play, and shows what you have found and what is left, from your own save.

### [Download the latest version](https://github.com/stonelantern/totk-notes/releases/latest)

Free, for Windows 10 and 11. [How to start](#how-to-start) · [What it works with](#what-it-works-with) ·
[What's new](CHANGELOG.md)

<p>
<img src="docs/pictures/map.jpg" width="69%" alt="The main window: the map follows Link through Hyrule Castle Town, and a shrine's card is open with its Travel button.">
<img src="docs/pictures/compact.jpg" width="29%" alt="The Compact window: the same map, smaller, with the nearest things to find under it.">
</p>

The main window following Link through Castle Town, and the Compact window, which stays on top of your game.

## What it does

- **It follows you.** Link, his horse and the dragons move on the map as you play, and what you find is marked as
  found the moment you find it.
- **It shows what is left.** Shrines, lightroots, Korok seeds, caves, wells, treasure chests, Bubbul Gems, quests and
  more. You see only what you have discovered, until you turn on "Show undiscovered".
- **It takes you there.** Click a shrine, a lightroot, a tower or one of your Travel Medallions and press "Travel":
  the game takes Link there.

<table>
<tr>
<td width="50%" valign="top"><img src="docs/pictures/route.jpg" alt="Four pinned places on the map, numbered, with a dashed line from Link to each of them in turn."><br>
<b>Pins and routes.</b> Pin what you want to visit: the app finds the shortest order and draws the way on foot, over the
real ground. "Find" lists what is nearest, with an arrow to each.</td>
<td width="50%" valign="top"><img src="docs/pictures/voice-memories.jpg" alt="The Voice Memories page: Zelda's memories in a list, the ones not found yet as question marks, and the sensor, which has noticed one nearby."><br>
<b>Voice Memories.</b> The 240 places where Zelda, Rauru and Master Kohga have something to tell in Nintendo's Zelda
Notes, and a sensor that leads you to them. The voices are not in the app: you add your own recording, and it finds
each memory in it and shows its words as subtitles.</td>
</tr>
<tr>
<td valign="top"><img src="docs/pictures/autobuild.jpg" alt="The Autobuild page with ten schematics, each with its picture."><br>
<b>Autobuild.</b> Your favorites, schematics and history. Share a build as a code or a QR picture, and put one from
somebody else into your game.</td>
<td valign="top"><img src="docs/pictures/regions.jpg" alt="The Regions page: a table with a row for each region and a column for each kind of thing to find."><br>
<b>Regions.</b> What you have found in each region and how much there is. Click a region to go there on the map.</td>
</tr>
<tr>
<td valign="top"><img src="docs/pictures/depths.jpg" alt="The map of the Depths with its lightroots."><br>
<b>The Depths</b> have a map of their own, as in the game.</td>
<td valign="top"><img src="docs/pictures/sky.jpg" alt="The map of the sky with its islands and shrines."><br>
<b>The sky</b> has one too, and so do the temples and Hyrule Castle, floor by floor.</td>
</tr>
</table>

There is more in it: your own notes on the map, the game's stamps and pins, Hero's Path, the Hyrule Compendium, the
Adventure Log, the Character Profiles, your album and your achievements.

## How to start

1. You need Tears of the Kingdom running on your PC through a recomp, made from your own copy of the game
   ([what it works with](#what-it-works-with)).
2. [Download](https://github.com/stonelantern/totk-notes/releases/latest) `TotK-Notes.zip`, unzip it into a folder of
   its own and open `TotK Notes.exe`. Windows may say "Windows protected your PC", because the program is not signed:
   click "More info", then "Run anyway".
3. While your game is running, the app finds it by itself. If it is not, the app asks you for the game's folder. It
   then builds the map from your own game files, which takes a minute or two the first time.

When a new version is out, the app tells you and updates itself with one click. If something does not work, open the
Status tab, press "Copy report" and paste it into [an issue](https://github.com/stonelantern/totk-notes/issues).

## What it works with

| Your game | How well it works |
|---|---|
| [valentderah's TotK PC recomp](https://github.com/valentderah/totk-pc-recomp) with game version 1.4.3 | Everything works. This is what it is tested on the most. |
| UltraTears, Weeping of the Empire, and valentderah's recomp with game version 1.2.1 or 1.1.0 | Everything works there too, Travel included, but it has been tested much less. The app calls them "experimental" and walks you through a short check. |
| Other recomps and game versions | The app works out what it needs by itself. If something cannot work there, the Status tab says what and why. |

## Your game and your data

- The app reads your running game and your save. It never changes the game's files or your save files.
- It writes into the running game only what you ask for: Travel, the stamps and pins you place, and an Autobuild build
  you put in. Before each it checks that it reads your game correctly.
- What you do stays on your PC. The app goes online to ask GitHub whether a new version is out, to download it when you
  update, and once for the pictures of the voice memories
  ([photographs taken in the game](https://github.com/stonelantern/totk-notes-pictures)). Those requests carry the app's
  version, and nothing about you beyond what any web request shows (your internet address). You can turn this off.
- The app contains none of the game's files. Everything else it shows is built on your PC from your own copy of the game
  and drawn the way the game draws it.

TotK Notes is a fan-made app. It is not affiliated with, endorsed or sponsored by Nintendo. The Legend of Zelda and
Tears of the Kingdom are trademarks of Nintendo, and the maps, icons and portraits in the pictures on this page are from
the game.

## For developers

The rest of this page is for anyone who wants to run the app from its source, change it or help with it.

### Running from source

Windows 10 or 11 and Python 3.13, in PowerShell or Git Bash:

```
py -3.13 -m venv build/venv
build/venv/Scripts/python -m pip install -r requirements.txt
build/venv/Scripts/python app/totknotes.py
```

`TotK Notes.bat` does the last line at a double click. With `--choose` the app asks for the game's folder again, and with
`--browser` it opens in your browser instead of a window of its own.

The first start asks for the game's folder (the one with the game program and a `romfs` folder, or a folder it is in,
such as RecompLauncher's; a running game is found by itself) and builds the app's data from it into `cache/` (a minute or
so; the packaged program keeps its data in `%LOCALAPPDATA%\TotK Notes`). The dragons' 3D models need `mc_decode`
(`tools/mc_decode/build.sh`, in Git Bash with clang); without it they are drawn as pictures.

The shared program: `build/venv/Scripts/python build.py` makes `dist/TotK Notes/` and `dist/TotK-Notes.zip`, with
the third-party notices generated from what actually ships (`tools/notices.py`). See `build.py`'s docstring. How a
release is made: [docs/RELEASING.md](docs/RELEASING.md).

### How it fits together

- **`app/`** is everything the app ships (and nothing else ships):
  - `totknotes.py` starts it: the window (pywebview on WebView2), and the local server.
  - `server.py` serves the page on 127.0.0.1, behind a per-run key, from route tables (`Handler.GET_ROUTES` ...).
    What it serves comes from `savestate.py` (a save's progress), `livegame.py` (reading the running game) and
    `livedata.py` (what the page is sent live), `mapmarks.py` (stamps, pins, the Autobuild put-in, written only once
    `write_proof` has shown that the app reads the game correctly), `health.py` (the Status tab), `gamereport.py` (Game
    setup, the report), `gameassets.py`, sharing `appstate.py`.
  - `fasttravel.py`: Travel from the map. `voicememories.py` and the other `voice*.py`: the voice memories.
  - `updates.py`: the update check and the update in one click (and the version's number, `RELEASE`).
  - The game's formats and the first run's build: `totkfmt.py` (romfs, zstd, SARC), `save.py`, `importer.py`,
    `iconparts.py`, `layout.py`, `tiles.py`, `dragonmodel.py`, `firstrun.py` ...
  - Reading a running game on any build, by matching your save and by code signatures rather than fixed addresses:
    `memprobe.py`, `gamecode.py`, `gamedata.py`, `autolayout.py`, `builds.py`.
  - `web/`: the page, plain scripts in `index.html`'s order (`core.js` ... `main.js` the map, `mapgl.js` + `gl.js`
    the WebGL renderer, then the panel's features). Each file opens with what it holds.
- **`spike/`**: research scripts (how things were found, and redoing it for another game version) and the tests.
- **`tools/`**: the build's helpers (licence notices, the icon, `mc_decode`, the ASTC decoder's source).
- **`docs/RESEARCH.md`**: the research record: how each format, save field, memory structure and measured number
  was found. Code comments cite its sections.

### Tests

```
build/venv/Scripts/python spike/run_tests.py
```

runs every check: the save reader, the progress, the live readers on made-up games, the HTTP guard, the data
safety rules, and the page's route and fast-travel code under node (a portable node in `build/tools/node`, or node on
PATH; without it those are listed as skipped).

### Contributing

Issues and pull requests are welcome. The project's working rules are in **`CLAUDE.md`**, written for people and for
coding assistants alike (point yours at it):

- The game's files and code are the source of truth: nothing is made up to look like the game.
- Find things by signature or by matching the save, never by a fixed address, so other builds keep working.
- A number that was tuned says how it was measured; performance changes are measured before and after.
- Comments explain how a thing was found or why, in full sentences.
- `spike/run_tests.py` passes before and after a change, and a new feature brings its own check.

What changed when: [CHANGELOG.md](CHANGELOG.md). What is planned: [PLANNED.md](PLANNED.md).

## Licence

MIT (`LICENSE`). The third-party parts that ship with the program, each with its licence, are listed in the build's
`THIRD_PARTY_NOTICES.txt`. The Legend of Zelda: Tears of the Kingdom is Nintendo's.
