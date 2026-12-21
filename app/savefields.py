"""The save fields the app reads by hash, and the small pure helpers for them (no state): play time, the
stamps' and pins' arrays, Hero's Path, the medallions, the horse, the temples and tears."""
import totkfmt as t        # noqa: E402


PLAYTIME = 0xE573F564      # UInt seconds; the field the TotK save editors show as play time


# A second play time counter (UInt seconds, name not known). Both tick alike in the recomp; on the user's main save
# this one is 16 h 10 min ahead (a gap made before the recomp, constant in it), so it is taken as the total and the
# first as the active time. The game shows neither in its menus; the app shows both (the user's choice, 2026-11-10).
PLAYTIME_TOTAL = 0x3F8D9D86


# The player's stamps on the map (300 slots; identified by their values: positions, and the Enums whose values are the
# map's layers, the stamps' symbols and their colours): Vector2Array (x, z), and EnumArrays layer and symbol.
# The quest the player tracks (picked in the Adventure Log): the murmur3 hash of its name, 0 for none.
TRACKED_QUEST = 539612120


STAMP_POS, STAMP_LAYER, STAMP_SYMBOL = 4065313511, 3523368596, 349697220


STAMP_LAYERS = {'Sky': 'sky', 'Ground': 'surface', 'Underground': 'depths'}


FOOTPRINT, FOOTPRINT_LAST = 636271612, 149471811     # footprint.sav: Hero's Path's points, the index of the last


# The map's R.I.P. (where Link last died: a Vector3 of footprint.sav) and Last Location (a Vector3 of progress.sav),
# told apart from the save's other positions by where the game's map draws them.
DEAD_POS, FRONTIER_POS = 1213696467, 821933416


# Where the Travel Medallions are placed: a Vector3Array of progress.sav, one place per medallion (three), the next
# array (0x91DF205D) their turns. Found as the array that held the one placed, live, as placed (gamedata.get_array).
# A place keeps its position after its medallion is taken back; whether one is there is MEDALLION_SET, an IntArray of
# the same three: -1 where none is (0 for one placed in Hyrule). Found by placing one and taking it back, live.
MEDALLIONS, MEDALLION_SET = 0x636B4637, 0xC6DC3B56
# The three are MapData.IconData's medallion member (0x79C4DE59): its Pos (MEDALLIONS), its Rot (MEDALLION_ROT: each
# medallion's turn as placed, a yaw in radians) and its 0x01A2D418 (MEDALLION_SET), from the GameDataList's structs
# (2026-12-07). The game's map travels to a medallion by its Pos and Rot (fasttravel.go_medallion).
MEDALLION_ROT = 0x91DF205D


# Link's horse: which of his horses is out (-1 while none is, as when it is in a stable), and where the game had it
# (the save's copy of Live.HORSE). Found by saving with the horse stabled, out, and stabled again.
HORSE_OUT, HORSE_POS = 0x8843D8D7, 0x3E8BF898


# Link's stamina, members of the GameDataList's PlayerStatus struct (its Stamina, MaxStamina, ExtraStamina and
# IsTired members' values are these fields' hashes, 2026-12-18): Floats, 1,000 to a wheel (the HUD's wheel shows
# a hundredth of one per frame of its Gauge animation, PaStaminaGauge_00), and the Bool that is on while Link is out
# of breath. Stamina and IsTired are not saved (the GameDataList gives them SaveFileIndex -1), and the game keeps one
# copy of them: read with gamedata.GameData.get_unsaved. The word the narrowing recorded in no known object while the
# player sprinted and rested (2026-12-18) was Stamina's value; Link's own object holds the four hashes in this order
# (+ 0xAAC from the global of livegame.Live.MATRIX, 1.4.3), beside his own copy of the stamina (+ 0xAA4).
STAMINA, MAX_STAMINA, EXTRA_STAMINA, TIRED = 0x6EECEA3A, 0xF9212C74, 0x21044752, 0x19176D73


# The slot the game last loaded from its own save list: CaptionData.SelectedSavePathIndex, an Int the game does not save
# (SaveFileIndex -1, default -1). The list's decide (main+0xb49178 on 1.4.3) sets it to the chosen entry's slot (the
# entry's word +4: slot_0N), and main+0xcdaa3c sets it back to -1 when the list opens and when its "Load save data?" is
# cancelled; a load keeps it, and so do the game's own saves after it (on the game, 2026-12-21: slot 4 loaded, then a
# manual save into slot 0, and it still said 4). So it names the slot of the last load from the list, or -1 once the
# list was opened since without loading. Only the list's code writes it, so a load made otherwise (a death's reload: not
# checked on the game) leaves it as it was (docs/RESEARCH.md "Which save the game is playing").
SAVE_SLOT = 0x2834256B
UNSAVED = frozenset({STAMINA, TIRED, SAVE_SLOT})


def story_counts(get):
    """The temples cleared and the Dragon's Tears found, for the Achievements page; get(type, hash) reads a field
    (the save's or the running game's). Temples: NumOfSageClear counts the four regional sages' temples, and the
    Spirit Temple's boss has its own Bool (on the user's main save: 3 and true, Gerudo's still to do, as its Adventure
    Log says). Dragon's Tears: Complete_DragonTears01..12, one Bool per memory."""
    sages = get('Int', h('NumOfSageClear'))
    soul = get('Bool', h('SageOfSoul_DungeonBoss_Defeated'))
    tears = [get('Bool', h(f'Complete_DragonTears{i:02}')) for i in range(1, 13)]
    if sages is None and soul is None and all(t is None for t in tears):
        return {}           # not readable (the running game's data not found): the save's numbers stay
    return {'temples': [min(4, sages or 0) + (1 if soul else 0), 5], 'tears': [sum(1 for t in tears if t), 12]}


def h(name):
    return t.murmur3_32(name)


def footprint_points(arr, last):
    """Hero's Path's points, [x, z, layer | flags << 2, ...] oldest first, from the UIntArray FOOTPRINT and the index of
    its last point (SaveState.hero_path says how each is packed). A ring buffer: once the array is full the game starts
    again from its start, so the oldest point follows the last."""
    wrapped = any(arr[last + 1:])
    out = []
    for v in (arr[last + 1:] if wrapped else []) + arr[:last + 1]:
        if not v:
            continue
        x = (v >> 6) & 0x1FFF
        z = v >> 20
        out += [-x if v >> 5 & 1 else x, -z if v >> 19 & 1 else z, (v >> 3) & 3 | ((v >> 1) & 3) << 2]
    return out


# The map's stamps and pins (mapmarks.py reads and writes them in the running game):

PIN_ENUM = 459450946                 # EnumArray: Invalid, Red, Blue, Yellow, Green, Purple, LightBlue


LAYER_ENUM_NAMES = ['sky', 'surface', 'depths']       # the stamp layer enum's order: Sky, Ground, Underground


PIN_POS = 1603528463                 # Vector3Array: the pins' places


# The map's stamps and pins as game data fields: (type, name, how many).
MARK_FIELDS = {'layer': ('EnumArray', STAMP_LAYER, 300), 'symbol': ('EnumArray', STAMP_SYMBOL, 300),
               'pos': ('Vector2Array', STAMP_POS, 300), 'pin': ('EnumArray', PIN_ENUM, 6), 'pin_pos': ('Vector3Array', PIN_POS, 6)}
