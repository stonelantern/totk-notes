# Making a release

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

## A new set of the voice memories' pictures

They have a repository of their own, `stonelantern/totk-notes-pictures`, and releases of their own; the app fetches the one set that it names.

1. There: put the new pictures into `pictures/` (960 x 540, WebP, all 240), run `python make_set.py <number>` (it says what the app has to be told), commit, and
   push the tag `v<number>`. Its workflow makes the release with `voice-memory-pictures.zip`.
2. Here: that line into `app/voicepictures.py` (`SET`), and a release of the app as above. Each copy then fetches the new set once and drops the older one.
   A set that is out is never changed: the app checks its size and its SHA-256, and an older copy of the app may still ask for it.
