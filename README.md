# TotK Notes

A live map and notebook for **The Legend of Zelda: Tears of the Kingdom** on PC, in the spirit of Nintendo's Zelda
Notes. It shows what you have found and what is left, from your own saves, and follows Link while you play.

It has been heavily tested on [valentderah's TotK PC recomp](https://github.com/valentderah/totk-pc-recomp) with game
version 1.4.3. Other recomps and game versions work as "experimental": the app finds what it needs on them by itself
and walks you through a short check, but they have been tested much less.

Everything it shows is built from **your own copy of the game's files** on its first run, and drawn the way the game
draws it (icons, fonts, animations, colours, from the game's own layouts and code). The app ships none of the game's
files. A fan-made app, not affiliated with, endorsed or sponsored by Nintendo; The Legend of Zelda and Tears of the
Kingdom are trademarks of Nintendo.

## What it does

- **The map:** every place, collectible and memory from your save, with "Show undiscovered" and the game's own map
  tiles as your save has them (towers opened, regions changed).
- **Live while you play:** Link's position and heading, his horse, fast travel (on the game's own loading-screen
  clock), what you find as you find it, Hero's Path growing as you walk, the dragons, the Travel Medallions.
- **Find tab:** what is worth going to next, and a walking route through your pins over the real ground (measured
  run, climb, swim, glide and fall).
- **Notes, Legend and Status tabs;** the Hyrule Compendium, the Adventure Log and the Character Profiles.
- **Voice memories:** the 240 places of Zelda Notes' voice memories, a sensor that leads you to them, and a player with
  subtitles, for your own recording of them (the app has none): it finds each memory in it and reads its words off the picture.
- **A compact window** that stays on top of the game.
- **Updates in one click** from this repository's GitHub releases (the gear's TotK Notes card; the check sends the
  app's version only, and can be turned off).
- **It writes into the game only what you ask:** stamps and pins from the map's Stamp Box, and Autobuild builds from
  a share code or QR picture, both only once the app has proved it reads the game correctly (`mapmarks.write_proof`).

## For players

Download the zip, unzip it anywhere and open `TotK Notes.exe`. The zip's one-page `README.txt` says the rest: the
Windows warning, where the app keeps its data, how to remove it, and how to report a problem (Status tab, Copy report).

## Running from source

Windows 10 or 11, Python 3.13:

```
py -3.13 -m venv build/venv
build/venv/Scripts/python -m pip install -r requirements.txt
"TotK Notes.bat"                      (or: build/venv/Scripts/python app/totknotes.py [--choose] [--browser])
```

The first start asks for the game's folder (the one with the game program and a `romfs` folder, or a folder it is in,
such as RecompLauncher's; a running game is found by itself) and builds the app's data from it into
`%LOCALAPPDATA%\TotK Notes` (a minute or so). The dragons' 3D models need `mc_decode` (`tools/mc_decode/build.sh`);
without it they are drawn as pictures.

The shared program: `build/venv/Scripts/python build.py` makes `dist/TotK Notes/` and `dist/TotK-Notes.zip`, with
the third-party notices generated from what actually ships (`tools/notices.py`). See `build.py`'s docstring.

### Making a release

1. Raise `RELEASE` in `app/updates.py` (three numbers; the only place the version's number is kept), commit, push.
2. Push the tag `v` + that number (`git tag v1.0.1`, `git push origin v1.0.1`). The workflow
   `.github/workflows/build.yml` builds the program on GitHub's Windows machines (`build.py`: the number goes into
   `version.txt` and the exe's version details, and `TotK-Notes.zip.sha256` is written beside the zip), stops if the
   tag is not `v` + `RELEASE`, and makes a **draft** release with both files.
3. On GitHub, write the draft's text and publish it: not as a prerelease, and with the files' names unchanged. Every player reads
   this text: the app shows it in a popup when it finds the new version. So write it for someone who plays the game with the app
   and has read nothing else of ours (not this repository, not the changelog):
   - A headline in bold that names what they get, then one bullet for each change, its name in bold.
   - Say what they can do now, or what went wrong for them before and that it works now. Name what they see by the words on it in
     the app, and a recomp by its full name and version ("valentderah's totk-pc-recomp 0.5.4", not "the recomp").
   - Nothing about how it was done: no measurements, file names, tests or words of these notes (a "reading", a "row", "on offer").
   - Last, what they have to do after the update (mostly nothing).
   - Under 4,000 characters in all: the version a player has draws the popup, and up to 1.4.2 it cuts a longer text off there.

   Not: "**The recomp 0.5.4 followed:** `made_by_setup` takes any of the four marks a setup leaves, so Travel is on offer again."
   But: "**Works with valentderah's totk-pc-recomp 0.5.4:** its new launcher keeps the game in another folder, and the app no longer
   recognised it, so the Travel button was gone. The app now finds the game there by itself, and Travel is back."
   The popup shows headings (`##`, `###`), `**bold**`, `- ` lists, `---` and `[text](https://...)` links, and nothing else of Markdown.

A build to try without releasing: Actions, "Build", Run workflow (its zip is kept with the run). Locally,
`build/venv/Scripts/python build.py` makes the same files in `dist/`.

Every installed copy checks `releases/latest` and updates itself from it (`app/updates.py`). Its docstring holds the
contract between versions (the asset's name and layout, the `--finish-update` arguments, `result.json`), which every
later version must keep, since the version already installed does the first half of each update.

## How it fits together

- **`app/`** is everything the app ships (and nothing else ships):
  - `totknotes.py` starts it: the window (pywebview on WebView2), and the local server.
  - `server.py` serves the page on 127.0.0.1, behind a per-run key, from route tables (`Handler.GET_ROUTES` ...).
    What it serves comes from `savestate.py` (a save's progress), `livegame.py` (reading the running game) and
    `livedata.py` (what the page is sent live), `mapmarks.py` (stamps, pins, the Autobuild put-in), `health.py`
    (the Status tab), `gamereport.py` (Game setup, the report), `gameassets.py`, sharing `appstate.py`.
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

## Tests

```
build/venv/Scripts/python spike/run_tests.py
```

runs every check: the save reader, the progress, the live readers on made-up games, the HTTP guard, the data
safety rules, and the page's route and fast-travel code under node (a portable node in `build/tools/node`, or node on
PATH; without it those are listed as skipped).

## Contributing

Issues and pull requests are welcome. The project's working rules are in **`CLAUDE.md`**, written for people and for
coding assistants alike (point yours at it):

- The game's files and code are the source of truth: nothing is made up to look like the game.
- Find things by signature or by matching the save, never by a fixed address, so other builds keep working.
- A number that was tuned says how it was measured; performance changes are measured before and after.
- Comments explain how a thing was found or why, in full sentences.
- `spike/run_tests.py` passes before and after a change; a new feature gets its row in the checklist.

What changed when: [CHANGELOG.md](CHANGELOG.md). What is planned: [PLANNED.md](PLANNED.md).

## Licence

MIT (`LICENSE`). The third-party parts that ship with the program, each with its licence, are listed in the build's
`THIRD_PARTY_NOTICES.txt`. The Legend of Zelda: Tears of the Kingdom is Nintendo's.