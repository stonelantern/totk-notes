TotK Notes
==========

A live map and notebook for The Legend of Zelda: Tears of the Kingdom on PC (the TotK PC recomp, game 1.4.3; other
recomps and game versions work as "experimental"). It shows what you have found and what is left, from your saves,
and follows Link while you play.

TotK Notes is a fan-made app. It is not affiliated with, endorsed or sponsored by Nintendo. The Legend of Zelda and
Tears of the Kingdom are trademarks of Nintendo. Everything the map shows (pictures, icons, text) is built on your
PC from your own copy of the game; the app ships none of the game's files. The pictures of the voice memories are
photographs taken in the game for this app, which it downloads once.

Start
-----
1. Unzip the whole folder anywhere (for example your Documents). Keep the files together.
2. Open "TotK Notes.exe".
   - Windows may say "Windows protected your PC": the program is not signed. Click "More info", then "Run anyway".
3. The first time, choose your game's folder when asked: the one with the game's program in it (totk.exe, or
   UltraTears.exe), or the folder that one is in. If the game is running, the app finds it by itself.
4. The first start builds the map from your own game files: a minute or two. After that it opens in a few seconds.

Use it beside the game, or on a second screen. The small "Compact window" (the button on the Link card) can stay on
top of the game. Everything else explains itself in the app; hover over anything for a hint.

What it changes
---------------
- It only reads your game and your saves, except when you ask it to write:
  - travelling to a place with the "Travel" button on its card,
  - placing or removing a stamp or pin from the map's Stamp Box (right click on the map), and
  - putting a build into the game from the Autobuild page.
  Those go into the running game's memory, as if you had done it in the game; your save changes only when the game
  saves.
- It never changes the game's files or your save files.
- It talks to its own window on your PC (address 127.0.0.1), and goes online for two things only, both on GitHub:
  when it starts, it asks whether a newer version is out, and once it downloads the pictures of the voice memories
  (about 13 MB). Those requests carry the app's version and nothing about you beyond what any web request shows
  (your internet address).
  Turn both off in the gear's TotK Notes card ("Check for updates"); the app works the same without internet.
- If your Windows cannot read English text, the page where you add a recording of the voice memories offers to add
  that to Windows. Windows itself then downloads it from Microsoft, and only if you press the button.

Updates
-------
When a new version is out, the app shows what is new in it, with an "Update to ..." button. (After "Later" you find
the button in the gear's TotK Notes card, top right of the panel.) The app then downloads the new version from its
GitHub page, checks it, closes, puts it in place of the program folder and opens again. Your data and settings stay.
With "Auto Update" on (off at first), it does that without asking when it starts. If anything goes wrong, the old
version opens again and says why. The update replaces the whole program folder: it is refused while that folder holds
files of your own, so keep TotK Notes in a folder of its own.

Where its files are
-------------------
- The program: the folder you unzipped.
- Its data (the map built from your game, your settings, copies of the voice memory sound files you added, its log):
  %LOCALAPPDATA%\TotK Notes (paste that into the Explorer address bar).

To remove it, delete both folders. Nothing else is installed.

Something not working?
----------------------
Open the Status tab in the app and press "Copy report", then paste the report where you ask for help. It says what
the app knows of your game and what went wrong. Your Windows user name and your personal folders (Documents,
AppData and the like) are taken out; the game's own folder is in it, as the app needs it to find the cause. The full
log is log.txt in the data folder.

If the map says "The map cannot be drawn", update your graphics driver, or press "Draw without the graphics card".

Licences
--------
TotK Notes is under the MIT licence (LICENSE). What ships with it, and each part's licence, is in
THIRD_PARTY_NOTICES.txt. Tears of the Kingdom is Nintendo's; this app uses your own copy of the game's files and
ships none of them.
