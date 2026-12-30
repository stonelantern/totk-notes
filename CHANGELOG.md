# Changelog

What changed, newest first. The research behind each feature is in [docs/RESEARCH.md](docs/RESEARCH.md); these
releases follow the pre-release audit of 2026-11-17 (its findings are not published).

## 1.5.2 (2026-12-30)

- **New:** every voice memory has its picture, with nothing to add from you: 240 photographs of what Zelda, Rauru and Master Kohga talk about,
  taken in the game for this app. You see them on a memory's card on the map, on the sheet that opens when you find one, and in the list of the
  Voice Memories page. The app downloads them once, by itself, the next time it starts (13 MB). If you have turned "Check for updates" off it
  does not, and the Voice Memories page has a link to get them.

## 1.5.1 (2026-12-28)

- **New:** the Voice Memories page has a short tour of its own. It opens by itself the first time you open the page: what the memories are,
  how the sensor leads you to them, and how you add your recording. Skip it whenever you like; the ? at the top of the page shows it again.
- **New:** on a PC whose Windows cannot read English text, the page where you add your recording of the voice memories says so, and has a button that
  adds it to Windows. Until now the words and pictures were missing there, and the page did not always say why.
- **Fixed:** the voice memory of Castle Town's fountain is found when you reach its wall, from whichever side you come. If you came from
  the Kyononis Shrine, it was found a few steps too early. The same goes for six others: Fading Legacy, Revali's Landing, Memories of
  the Sand Seals, Yunobo Is Making the World Better, A Wish Realized and Dueling Peaks Memorial.
- **Fixed:** voice memories that are told inside a house are found when you go in. They were also found through the wall, by anyone who walked
  or climbed around the house: Assembling the Survey Team, The Hut's Owner, A Familiar Visage, Blacksmith on Retainer, A Maiden's Prayer,
  Seabed Inn, The Rumored Fashionista, Anti-Aging Secrets and Zelda's Home.
- **Fixed:** the scroll bar of the update's popup, and of the boxes where a voice memory's words are typed, was bright white. It is
  now the thin dark one of the rest of the app.

## 1.5.0 (2026-12-28)

- **Voice memories, with your own recording:** the 240 places of Nintendo's Zelda Notes where Zelda (the surface), Rauru
  (the sky) or Master Kohga (the Depths) has something to tell, in the book's new Voice Memories page. Turn the sensor on
  there: with the game running it chimes once every 2.5 seconds within 100 meters of a memory and twice within 40, each
  time with a green ring round Link on the map. A memory is found when you reach what it is about: within 7 meters of a
  statue, at the door of a house, within 15 meters in a wide place such as a wood; running past one counts too. A found memory
  is told at once, and round its icon on the map a violet line moves with
  the voice, like the game's own sound meter. It stays on the map and plays again whenever you like, for all your saves.
  Finding them works without any sound.
  - The sounds and the words are Nintendo's and are not in the app: add your own recording. One video of the official app's
    screen is enough, with all of the memories or with those you have. The app knows each memory by its sound, cuts it out as
    it is, reads its words off the picture and checks them letter by letter; where something is not right, it shows the
    picture beside the words for you to put right. It also takes the picture of what each memory is about, without the letters on it:
    that is on the memory's card with the narrator's face, and in the list. Nothing leaves your computer.
  - Sound files work too, in any order and under any name: one long recording, or one for each memory; a folder or a zip. A text
    file beside a sound (.srt, .vtt, .lrc, .txt) gives its words, and they are checked as well.
  - When something is wrong with a recording, the app says what and where: a missing start or end, a stop, a silence, a skipped
    piece, another sound over the voice, or words that are not exactly right. A memory that is only partly in your recording is
    still recognized. "Fix" opens a page where you hear the problem, drag the start and the end on a picture of the sound, correct
    the words (possible misreadings are pointed out) and set when each line appears, or say that it is fine as it is.
  - Recordings in the game's other languages are told by the titles in their pictures, or by the files' names. There the
    words stay as they were read, as the app can check the English ones only.
  - With "Show undiscovered" on, every memory is on the map and plays from its icon's card. One inside a temple or Hyrule
    Castle is on that one's own map, on its floor.
  - The words show as subtitles over the Compact window's map while a memory plays, in the look of the voice the game
    writes in its temples.
  - "Listen in order" plays a narrator's memories one after another while the map goes to each place, and Find's new
    "Voices" filter lists the nearest ones, to pin or route to.
- **Travel in UltraTears:** the Travel button now works there as in the main recomp: on shrines, lightroots, towers and Travel Medallions, from
  inside a shrine and with the game's map open. It should work in any other recomp of game version 1.4.3 too, and where it cannot, the
  Status tab says why.
- **Travel with game versions 1.2.1, 1.1.0 and 1.0.0:** the Travel button now works there too, in the main recomp built from game version
  1.2.1 or 1.1.0 and in Weeping of the Empire (1.0.0). Other older versions of the game, and SkyboundTOTK, still have no Travel button.
- **Game version 1.1.0 is known to the app:** Link is on the map as soon as your save is loaded. Before, the app had to work out where to
  find him the first time you played that version.
- **Updates are announced more clearly:** the window that opens when a new version is out now says so in its title and has an "Update"
  button. Before, it looked like the notes of the version you already have. After an update it opens once more by itself, to show what
  changed.
- **Your game is found however you installed it:** with RecompLauncher, or with the setup from GitHub in a folder of your own. When the app
  asks for the game folder, you can also choose the folder it is in, such as the launcher's library. If there are several games in there, the
  app lists them and lets you choose; before, it took the first one without asking. If you choose the setup's folder by mistake, it says so.
- **No more squares that stay blurry:** with the Compact window open beside the main one, a square of the map could now and then stay
  blurry until you started the app again. Every square turns sharp by itself now.
- **Windows on the map can be brought to the front:** when an icon's card lies over another one, such as the bar of Hero's Path, click the
  one underneath and it comes to the front, so you can always reach its buttons and its x. A new card also opens beside that bar
  instead of over it where there is room.
- **Every icon tells you the area it is really in:** an icon's card and the search now name the game's own area. Before, they took the
  nearest large name on the map: the well at South Akkala Stable said Eldin, and now says Akkala Highlands. You can search by these
  names too ("gerudo highlands cave", "hyrule ridge shrine"); the large ones still work.
- **The area under Link is right everywhere:** away from the middle of the map his card often named the area next to the one he was in,
  and the Regions page counted icons for the wrong one.
- **The Compact window is on top of your game from the start:** you no longer have to press "Keep on top" each time you open it. If you
  turn that off, the button opens the window without it from then on. The hotkey always shows it on top.
- **A freeze is gone:** pressing "Keep on top" while the Compact window was still busy could freeze the whole app.
- **Check marks stay with their icon:** where icons of different kinds overlap, the check mark of the one underneath no longer
  shows on top of the other.
- **A map that stutters while you play:** when the game uses all of the graphics card, the map has to wait for it. A lower frame limit in
  the game, one it can hold, makes the map smooth again; the main recomp's Low Latency setting helps too. The Legend tab's Frame rate now
  says so when you point at it, and Copy report tells how evenly the map is drawn.

## 1.4.2 (2026-12-24)

- **The recomp 0.5.4 and its launcher:** the launcher keeps the game in a folder of its own inside the recomp's. The app finds it
  there by itself (its data are built once more, about a minute), and knows such a game as the official one again: it was called
  experimental and had no Travel. Travel is offered on a new release of the recomp once the app has seen that the game's program has
  what it needs.
- **Travel from inside a shrine:** Link travels from there as from anywhere, as with the game's own map; the app refused it.
- **The recomp's other players:** with another Save profile chosen in the recomp's menu, the app shows that player's saves.
- **Hearts, rupees and what is found at once after loading a save:** with the app open before the game they came up to 18 seconds after
  Link. The stamina wheel no longer shows one wheel, then flashes, while a save loads.

## 1.4.1 (2026-12-22)

- **A slow start no longer stops the map:** when the map's own files came slowly (both windows opening while the
  computer was busy), the map could stop with "The map's data did not load: COMPACT is not defined" (or another name).
  It now starts its work once all of its files are there; what it asks the app for still goes out at once, and on a
  normal start the files are there already, or a hundredth of a second later.
- **The Status tab and the report say which build of the game runs:** the recomp's version file names the recomp's own
  files, the kit that builds the game from yours, and unpacking a newer recomp does not build the game again until its
  setup runs. The Status tab's Game row now names the game's program, its date and the recomp release that built it,
  and says when the recomp was updated without building it again. The report adds the program's size, date and
  SHA-256, the release written in it, what the recomp's setup recorded building (and whether the program is that
  build), the recomp's version files and the DLLs beside the program; with the game closed, the same of the program in
  the game's folder.

## 1.4.0 (2026-12-22)

- **Your pins on every layer, as on the game's map:** a pin now shows on the Sky, Surface and Depths maps alike, at
  full size with its beam on its own layer and as the game's smaller pin on the others (it showed only on one). Stamps
  stay on their own layer, as in the game. A pin in the Depths below the surface's level is the Depths' (an old pin of
  the app's over a Depths black area was taken for a surface pin). Clicking a pin shown small from another layer now
  plays its flash there, as the game's map does.
- **Pins only where the game takes them:** the app's Stamp Box no longer places a pin where the game's own map would
  refuse one, on the Depths' black areas or over the sky's open air, and says why (it placed them at a made-up height).
  Stamps still go anywhere, as the game's own Stamp Box takes them there too.
- **The stamina wheel's yellow extra wheels, red stretch and flash, as in the game:** the Link card's wheel now shows the
  extra stamina Enduring food and elixirs give as the game's own yellow wheels beside it (two at most), the red stretch
  at the end of the arc while Link sprints, climbs or swims (as long as the game's own, which follows the frame rate),
  and the white flash when the wheel fills. All from the game's own HUD parts and code (the stretch from the game's frame
  time, read live).
- **Pins and stamps from the game at once:** a stamp or pin set or removed on the game's map shows on the app's map a
  frame or two after the game has it, about 20 ms for a stamp and 35 ms for a pin (it came up to a second later, 0.4 s
  on average). The app now looks at them 30 times a second, which costs about 0.2% of a core.
- **A pin's rings at the Stamp Box's Set, as in the game:** while you choose in the game's own Stamp Box, the pin it
  shows fades in on the app's map with no rings, as on the game's map, and the rings play when you press Set (they
  played as soon as the box showed the pin, again for each colour you moved through, and even when you cancelled).
- **Stamps without the yellow rim:** the sword, heart and the other stamps showed a thin yellow line outside their dark
  outline when the map draws them smaller than the game does (any window lower than the game's at 4K). The icons'
  smaller sizes are now made from the game's picture the way the game's own would shrink, so a stamp's edge is its
  dark outline, as on the game's map; at the game's own size it matches the game's screen within a level or two.
- **The save you loaded, even when the app starts later:** the app now asks the game which slot it loaded from its own
  save list, and takes a save the game wrote since then. Before, an app started after you had played past a later save
  of the same playthrough (an autosave a minute after the one you loaded) showed that later save. When the game cannot
  say for sure (for example, you opened its Load menu since without loading), the header says "(a guess)" and the
  Status tab's new row "The save the game plays" says why; the next save or load in the game settles it.
- **A seamless map at every zoom:** faint lines stood along the borders between the map's tiles, easiest to see while the
  map followed Link (on the road west of the Jojon Shrine, which runs along one, it looked cut by a line and broke up).
  The tiles are now drawn as the one picture they are, so nothing shows where two of them meet, at any zoom, still or
  moving. Thin lines are as even in the middle of a tile as at its edges, the Depths' cover no longer shakes against
  the map while it moves, and the next tiles are there before they come into view.
- **A start that misses a piece mends itself:** at a busy start (both windows opening beside the running game) a window
  could be refused one of its files, and the map stopped with "The map's data did not load: placeIcon is not defined", or
  "The map did not load". The app now keeps such requests waiting instead, and a window that still misses a piece loads
  itself again.
- **Place names that glide with the map:** while the map followed Link, the places' names shimmered: between two pixels
  of the screen each lost some of its light and sharpness, and had them back at the next. They now keep both wherever they
  stand, at every zoom, moving or still, in the same letters, sizes and colours. A zoom that brings many names into view no
  longer stops the map for a moment.
- **Icons that glide with the map too:** the Koroks, Korok friends, Bubbul gems, cooking pots and shield-surfing goals lost
  their sharpness and had it back, over and over, as the map followed Link. They now keep it wherever they stand, at every
  zoom, moving or still, in the same sizes and colours; the Bubbul gems lose their specks, and where Windows shows everything
  at 125 or 175%, the Koroks are crisper at rest too. The Legend's Korok friend has its x2 again.
- **A sharp map at every window size:** with Windows' scaling at 125 or 175% the map was drawn a pixel larger or smaller
  than its place at some window sizes (a maximised window at 125% was one), and was stretched to fit, which left it a
  little soft. It is now drawn exactly as large as its place, so every pixel of it shows as drawn. At 100, 150 and 200% it
  already was.
- **The closest map without its small squares:** zoomed in, the ground, water and trees showed small squares of slightly
  different colours, left by the way the game's map pictures are compressed. The app now evens them out as it reads the
  pictures, and about nine in ten of those one could see are gone: a square's colours move only as far as the compression
  had rounded them, to where they meet the squares beside it, so lines, roads and shores stay as they are and nothing is
  made up. The two closest zooms have it. A place you look at for the first time takes 0.1 to 0.2 seconds longer to come
  up sharp; after that nothing is slower.

## 1.3.0 (2026-12-18)

- **Link's stamina on the Link card:** the game's own stamina wheel beside the hearts, read live from the game 30
  times a second and drawn the way the game draws its own (the wheel's rings, colours and animations from the game's
  files, through the game's own shader for them): as many rings as Link has, green, red when it is nearly empty, and
  dark red and pulsing while he is out of breath, with the wheels as a number (1.8/3). Not drawn yet: the red stretch
  the game adds at the end of the wheel while Link sprints, the flash when it fills, and the extra stamina some food
  gives (a wheel of its own in the game).
- **The game's data first, the save when the game is closed:** after you load another save, what the map shows as
  found and the card's values follow it within seconds (the first save's could stay for up to 20 seconds); the Travel
  Medallions, R.I.P., the Last Location, the Device Dispensers' items, stamps and pins stay as the game had them
  through loading screens (they went back to the save's at each one); your pins show from the save while the game
  is closed (none did); and the number of quests done, the weapon level (which decides what upgraded chests hold)
  and so what those chests hold follow the game as you play (they were the save's).
- **The Stamp Box's buttons are the game's own:** each button's picture and colours come from the game's button
  part (the pins' colours had been measured off the game's screen), and a pin colour you have already placed shows
  the game's own look for it, its glyph dull and without its glow, as the game's box does (it was a dimmed copy).
- **Lighter on the computer while you play:** the app reads only what changes with every frame (Link's position
  and facing, the camera, the map's name and a fast travel's warp and loading screen) 250 times a second, what changes
  at moments (the place he is in, his layer and map area, the horse, riding) 30 times a second, and works out what you
  have found only when something changed. With the game running, the app's reading of the game went from 12.4% to
  7.2% of one processor core with Link standing still and from 13.2% to 9.0% with him moving, and the short pause it
  made once a second went from about 50 ms to about 22. Everything on the map follows the game as before.

## 1.2.0 (2026-12-07)

- **Fast travel from the map:** a Travel button on the card of every place the game's own map offers Travel on, by
  the game's own rules: a shrine once opened (or its crystal's warp woken), a lightroot once lit, a Skyview Tower once
  activated, a temple whose travel point is open (its map opens with its card), the Room of Awakening, the Hateno
  Ancient Tech Lab and the Great Abandoned Central Mine. It asks the running game to fast travel there itself, the same request the game's own map makes;
  no code is written into the game. Only on the main recomp with game 1.4.3. With the game's map open, the map closes the way the game's own
  Travel closes it. It refuses, and says why, while the inventory or another menu is open, while a dialog is up on
  the map, during a loading screen or a travel, inside a shrine, and whenever the app cannot read one of
  these. Every attempt goes into the report and the log. With the recomp set to pause whenever its window
  is not in front (`assume_focus = 0` in totk.ini; 1 is its default), a click on the app pauses the game: Travel
  pressed in the app's window brings the game to the front itself and travels as soon as it runs again, every check
  made again. In a browser the card says to click the game instead, with a Cancel button and a minute to do it.
  Travel Medallions have a card and Travel too, once placed: Link lands on the medallion facing the way it was
  placed, as with the game's own Travel. Hyrule Castle offers no Travel, as in the
  game (its shrines do). The first start after the update rebuilds the map's icons (about half a minute).
- **The Great Abandoned Central Mine's icon:** the Room of Awakening's icon on the mine's travel point in the Depths,
  as the game's map shows it once that point is open. The two share the Legend entry "Special travel points" (it
  was "Room of Awakening"), and the card calls either a travel point.
- **A map that did not load at a start:** when the app's window does not get the part that draws the map (seen once
  beside the running game), it now tries three times over about ten seconds before it shows a card, and that card
  says what happened instead of blaming the graphics driver. The log records what the window received, for the report.
- **No icon at the Akkala Ancient Tech Lab:** the game's map has none there (the app drew a lab icon); its name stays.

## 1.1.1 (2026-12-02)

- **The Room of Awakening where the game has it:** its icon sat in the middle of the Great Sky Island; it is now on
  the room itself, at its travel point, as on the game's map. The first start after the update rebuilds the map's
  icons (about half a minute).

## 1.1.0 (2026-11-30)

- **Click an icon for its card:** a left click on a map icon opens a small card beside it: its name, kind and region,
  its state from your save (completed, opened, visited, open or closed), what the app knows of it (a chest's contents,
  a Korok's puzzle, a dispenser's devices), where it is from Link, your note, and Pin, Note, Route and, for your own
  stamps and pins, Remove. The card follows its icon as the map moves; Esc or a click elsewhere closes it. The right
  click still opens the Stamp Box, and a temple's icon still opens its map.
- **A removed stamp or pin is unpinned with it:** pinning one of your stamps (Route pins it) and then removing it, from
  the app or the game's map, left the map in its pinned view with nothing to show.
- **Chest contents:** an item icon that could not be shown is left out again (the page's script policy had blocked
  that, so a broken picture could show).
- **Notes on your stamps and pins:** a note on one of your stamps or pins stays with that mark and goes when the mark
  is removed. Adding a note to an icon no longer pins it.
- **Great Fairy Fountains open and closed:** each fountain shows the game's closed bud until its Great Fairy is back,
  then the open flower, read from that fountain's own flag. Before, all four used one picture, solid once Link had
  been near.
- **Crystal Refineries and Forge Constructs look found once the game shows them** (after the Steward Construct is
  talked to), not faint until visited, which the game never records for them; the Legend counts them.
- **Legend: None and Pinned only.** None empties the map, your pins included; Pinned only keeps just what you pinned.
- **"Show where it is placed"** shows the entry's picture at each place, as pinning does; a picture that failed to
  load is asked for again.
- **Faster updates:** after an update the app rebuilds only the data that changed (from a few seconds to most of the
  minute, by what changed) and keeps the map's decoded tiles.
- **Dragons stay on their flight path:** where a dragon climbs or dives, its 3D body no longer slides off its line
  (it drifted up to 46 pixels from it), and the line drawn is always the path the dragon is really on.
- **Your pins are the game's own:** each colour's glyph, glow and beam from the game's pin icon, slowly shimmering as
  in the game, each pin at its own moment; a newly placed pin fades in with its ring of light.
- **Faster first start and map:** the first-time setup takes about a quarter less (the temples' maps and the fonts),
  the page loads 0.2 MB of fonts instead of 4.7 MB, and map tiles not seen before appear about twice as fast.
- **Chasms you have found show at every zoom.**
- **Temple and Castle maps show only what is inside** the place, not the icons round it.
- **Removed: the Skyview Tower region outline on hover.**
- **Experimental versions: each check names the status row it confirms**, and that row is tagged with the check's
  number; the line under the live row goes once every check is done (the Status tab still says experimental).

## 1.0.0 (2026-11-30, the first release): after the audit (2026-11-24 on)

- **A hotkey for the Compact window:** choose one in the gear's Compact window card; pressed in the game, it shows or
  hides the Compact window over it, and the game keeps the keyboard.

- **Goddess Statues, cooking pots and cherry trees in Quick search:** search "goddess statue", "cooking pot" or
  "cherry" and pin them; they stay off the map and the Legend until pinned. Ore and Zonaite deposits are found through
  their Compendium entries, as before.
- **Nearest to find lists what you pinned** even when its kind is off in the Legend (pinned chests were left out).

- **Notes on icons:** right-click an icon, Add a note: a short reminder of your own ("come back with a fire weapon"),
  shown in the icon's tooltip and its Nearest row. Writing one does not pin the icon. Your own stamps and pins on the
  game's map take notes too; a note goes a few seconds after you take its stamp or pin off the map in the game
  (loading another save removes none).

- **Temple and Castle maps:** Hyrule Castle and the Wind, Fire, Water and Lightning Temples show the game's own map of
  the place, a floor at a time, with each chest and Korok inside on its floor. The map turns to it when Link goes in
  (with Follow Link on) and back when he leaves; a temple's icon on the world map opens it too.
- **No more doubled temple chests:** the 59 chests drawn in a pile at each temple's middle (35 of them "Holds:
  unknown") were copies from versions of the temples the game does not play. They are gone; the temples' real chests
  were already on the map where they stand.
- **Temple maps as the game draws them** (checked against a frame of the game's own): north up with the picture
  turned into place, the world's map faint under the game's own swirl pattern, the floor tabs at the left. A fast
  travel into or out of a temple now changes the map in the loading screen's black, as the game does; before, the map
  went dark with no picture and no Link until it caught up.

## 1.0.0, continued: getting ready for the first release (2026-11-17 to 2026-11-23)

The audit's plan, step by step:

- **Security:**
  - The local server answers only its own window: a per-run key with a cookie, Host, Origin and Sec-Fetch-Site
    checks, and a CSP. Every file path is checked to stay inside its folder, and every POST takes a bounded JSON
    object.
- **Writing into the game:**
  - Nothing unchecked reaches the game's memory: positions, enums, pin heights and Autobuild codes are all checked
    first.
  - Writes happen only after the app has proved it reads the game correctly.
  - A put-in that fails part way puts back what it wrote.
- **Your data and setup:**
  - Settings and config files are written atomically.
  - A build that stops part way is redone at the next start.
  - The dragons' optional step can fail without stopping the build.
- **Visible bugs and smoothness:**
  - Fast travel no longer hides Link's arrow when a reading is lost.
  - The map's frame loop survives a drawing error.
  - The graphics card being reset reloads the map.
  - There is a no-WebGL screen with a software-drawing option.
  - A frame rate setting (30 fps by default, or Unlocked).
- **Diagnosis:**
  - A rotating log in the data folder.
  - Copy report carries the app's version, failed readings and the log's tail, with personal folders and the user
    name taken out.
- **Memory and CPU:**
  - The server at rest went from 1,016 to 255 MB, and its steady CPU from 31% to 8% of a core.
  - Answers are gzipped and cached by ETag, and map tiles are evicted by bytes.
  - Map tiles go to the GPU a few per frame: zooming no longer freezes, the longest frame 19.8 ms instead of 92.
  - Hero's Path is sent as the new points only: 84 B instead of 883 KB per point.
  - The first readings start as the app does: pins at 0.2 s instead of 4 s, Link at 1 s instead of 2.
- **Ready to share:**
  - Pinned requirements, and only what the app uses in the build.
  - Generated third-party notices.
  - The MeshCodec source checked and pinned to its commit.
  - A one-page README.txt for players.
- **Tests:**
  - One command runs them all (`spike/run_tests.py`): the save reader, BoolExp and the progress on hand-built saves,
    the live readers on made-up games, tilestore, firstrun, HTTP, data safety, and the page's route and fast-travel
    code under node.
  - Every new test was shown to fail on a planted bug.
- **Structure:**
  - The modules the app ships moved from `spike/` to `app/`.
  - `server.py` (4,100 lines) was split into modules with one shared state (`appstate`), and its routes put in tables
    with one error handler.
  - `app.js` and `extras.js` were split by feature.
  - One shader helper replaced four copies, with one full-screen vertex shader and one sRGB encoder (`gl.js`); one
    rotation test in the layout search; dead code, unused imports and CSS removed (`app/` is clean under pyflakes).
  - This README, the research record in `docs/`, and this changelog.

## Before the audit (2026-11-01 to 2026-11-16)

The features, each built from the game's own files and code and checked on the running game:
- **The map:** every marker from the save, the game's map tiles by save, its icons and their animations, the Depths'
  reveal round the lightroots, and the tower reveals.
- **Live:** Link, his horse, warps and fast travel on the loading screen's clock, quests, medallions, what is found as
  it happens, Hero's Path, the dragons in 3D, and the place and area Link is in.
- **The panel:** Find (nearest, priority order, the on-foot route), Notes, Legend and Status, with Game setup.
- **Other features:** the compact window, stamps and pins in both directions, Autobuild (its builds, pictures, codes,
  QR pictures, and the put-in), the Compendium and the Adventure Log.
- **Other games:** UltraTears, SkyboundTOTK and other game versions, as experimental, with a guide that maps what a
  version needs.
