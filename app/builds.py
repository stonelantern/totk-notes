"""Game builds whose live layout was measured, so that the app can read a game version other than the one it was made
on (TotK 1.4.3, the layout in livegame.Live's class constants).

The globals of livegame.Live are found again in other builds by their signatures (gamecode.py), and the save's fields by
name (gamedata.py), but the offsets inside Link's object, the camera's, the map name's and so on are one build's: a
game version moves them, and not by one amount (found 2026-11-11 on TotK 1.0.0: one global of ten found by
signature; Link's transform 0x38 earlier in his object, the riding words 0x50 and the warp word 0x58 earlier). A
build is known by its build id, the 20 bytes that sit in the program's image (the same in every port of that version,
whatever else a port patches), and an unknown build gets exactly the 1.4.3 behaviour (signatures, class constants).

Each entry:
  name     what is shown in the status list
  id, at   the build id and where it sits in the program's image (checked by reading it, not by the program's name)
  where    {1.4.3 offset of a global: its offset here}; a global not listed is not found in this build (None)
  profile  the Live class constants this build has otherwise (the names are the constants'); None for a feature
           this build does not have (yet), which the status list then reports as not available
  missing  {status row: why it is not available}, for the features whose profile entry is None
  travel   the places in the program that a fast travel from the app's map goes through (fasttravel.py); a build
           without it is not offered Travel
How each was measured is in PLANNED.md ("Game 1.0.0, tested 2026-11-11 on Weeping of the Empire"): the live game with
the user fast travelling, riding, walking and entering a shrine, the readings recorded ten times a second."""

BUILDS = [
    {
        'name': 'TotK 1.0.0',
        'id': bytes.fromhex('082ce09b06e33a123cb1e2770f5f9147709033db'),
        'at': 0x40DF790,
        'where': {
            0x3AD66B0: 0x4646C60,       # the game data manager (every type's descriptor where 1.4.3 has it)
            0x3AD92B8: 0x46496F0,       # Link's object
            0x3A75A40: 0x45E76F8,       # the object holding the map's name, and a copy of Link's position
            0x3AD9308: 0x4649740,       # a copy of Link's position (+ 0x58, as in 1.4.3)
            0x3A757F0: 0x45E74B8,       # the camera's object: a copy of Link's position at + 0x27C, the camera 12 bytes on
            # The three places that keep the name of the shrine Link last entered ('Dungeon031' while he was in it and
            # after), each at the offset it has in 1.4.3 (SHRINE in livegame.Live): found by scanning the objects the
            # globals point at for the name while he was inside a shrine (33 copies; these three at those offsets).
            0x3A4FC48: 0x45C1D40,
            0x3A80678: 0x45F18A8,
            0x3ADA120: 0x464A550,
        },
        'profile': {
            # Copies of Link's position (float triples) in objects other than his, at the same places relative to the
            # globals as in 1.4.3 but for + 0x414 (1.4.3: + 0x42C): each equal to the transform's translation to the
            # float in a 270 s recording with riding and a fast travel, and none of them in Link's own object.
            'CHAINS': [(0x3AD9308, [0x58]), (0x3A75A40, [0x414]), (0x3A757F0, [0x27C])],
            # The copy beside the map's name (0xC8 after it, as in every version): livegame.Live.AHEAD.
            'AHEAD': (0x3A75A40, 0x414),
            'POS_MATRIX': [(0x3AD92B8, 0xB08)],
            'MATRIX': [(0x3AD92B8, 0xB08)],
            'WARP': (0x3AD92B8, 0x2E8C),
            'RIDING': (0x3AD92B8, (0xEC0, 0x287C)),
            'FIELD': (0x3A75A40, 0x34C),
            # The camera: the triple after that copy, 5.5 units behind Link and 2 above in the recording, at every
            # sample and through the warps (9 other copies of it elsewhere agreed).
            'CAMERA': (0x3A757F0, 0x27C + 0xC),
            'TRACKED': None,
            'HORSE': None,
            'HORSE_OUT': None,
            'HORSE_CALC': None,
            # The dragons' table (four records 0x68 apart, each with the dragon's position, which lies on its rail):
            # found by scanning the objects the globals point at, and their pointers, for four such records on the rails
            # in the game's files: the camera's object, its pointer at + 0x10, the position at + 0x5C4 (1.4.3: + 0x5CC).
            'DRAGONS': [(0x3A757F0, [0x10, 0x5C4])],
            # Not at the places measured on 1.4.3 (pins and stamps: livestamps.py; Autobuild's history: autobuild.py).
            # These two no longer decide anything since 2026-11-12: every build but 1.4.3 itself finds them by the
            # fields' names and writes only after mapmarks.write_proof.
            'marks': False,
            'autobuild': False,
        },
        'missing': {
        },
        # Each found by matching the code of 1.4.3's own (2026-12-24, docs/RESEARCH.md "Travel on game 1.2.1, 1.1.0 and
        # 1.0.0", which says what each one is), then read, called and travelled through on the running game.
        'travel': {
            'uimgr': 0x4557A20, 'lists': 0x4563018, 'listed': 0x66, 'starts': 0x455ADF0, 'seq': 0x4557B30,
            'vtable': 0x42C5EF8, 'empty': 0x27A3E74, 'by_name': 0x19437FC, 'by_pose': 0x1943438,
            'first': 0x2A1C68C, 'second': 0x21598D4, 'thunk': 0x29CCACC,
        },
    },
    {
        # Measured 2026-12-24 on the recomp 0.5.4 built from the game's 1.1.0 update. Until then this version's layout was
        # worked out from the running game (autolayout.py, 2026-11-13, with the player walking, travelling and going into
        # shrines); what the search kept is what stands here. Each global was found again in the program's code, by what
        # uses it in 1.0.0, 1.2.1 and 1.4.3, and Link's object by its place 0x50 before the copy of his position, as in all
        # three. Inside the objects 1.1.0 is as 1.2.1, but for the dragons' table, which is where 1.0.0 has it.
        'name': 'TotK 1.1.0',
        'id': bytes.fromhex('d5ad6ac71ef53e3e52417c1b81dbc9b4142aa3b3'),
        'at': 0x41ACA60,
        'where': {
            0x3AD66B0: 0x47242B8,       # the game data manager
            0x3AD92B8: 0x4726D50,       # Link's object
            0x3ADA4E0: 0x4727F70,       # the same object 0x38 earlier
            0x3AD9308: 0x4726DA0,       # a copy of Link's position (+ 0x58)
            0x3A75A40: 0x46C2E70,       # the map's name (+ 0x364) and a copy of Link's position (+ 0x42C)
            0x3A757F0: 0x46C2C30,       # the camera's object: a copy of Link's position at + 0x27C, the camera 12 bytes on
            # The shrine's name, at 1.4.3's offsets (three of the six places the search kept).
            0x3A4FC48: 0x469D0C0,
            0x3A80678: 0x46CD428,
            0x3ADA120: 0x4727BB0,
        },
        'profile': {
            'CHAINS': [(0x3AD9308, [0x58]), (0x3A75A40, [0x42C]), (0x3A757F0, [0x27C])],
            'AHEAD': (0x3A75A40, 0x42C),            # (livegame.Live.AHEAD)
            'POS_MATRIX': [(0x3AD92B8, 0xB38)],
            'MATRIX': [(0x3AD92B8, 0xB38), (0x3ADA4E0, 0xB70)],
            'WARP': (0x3AD92B8, 0x2EDC),
            'RIDING': (0x3AD92B8, (0xF08, 0x28C4)),
            'CAMERA': (0x3A757F0, 0x27C + 0xC),
            'TRACKED': None,
            'HORSE': None,
            'HORSE_OUT': None,
            'HORSE_CALC': None,
            'DRAGONS': [(0x3A757F0, [0x10, 0x5C4])],
            'marks': False,
            'autobuild': False,
        },
        'missing': {
        },
        # (as for 1.0.0, above)
        'travel': {
            'uimgr': 0x4630A68, 'lists': 0x463C168, 'listed': 0x66, 'starts': 0x4633F50, 'seq': 0x4630CD8,
            'vtable': 0x43944C8, 'empty': 0x280DDE8, 'by_name': 0x199C644, 'by_pose': 0x199C23C,
            'first': 0x2A951B8, 'second': 0x21D8974, 'thunk': 0x2A44E00,
        },
    },
    {
        # Measured 2026-11-12 on the recomp 0.4.0 built from the game's 1.2.1 update (totk-install.json "version"), with
        # the user walking, riding, fast travelling and going in and out of a shrine while Link's object and the two
        # objects with copies of his position were recorded ten times a second (3 minutes). The globals moved (the
        # 1.4.3 signatures found one of ten); inside the objects nearly everything is where 1.4.3 has it: Link's
        # transform 8 bytes earlier in his object (and with it the riding and fast-travel words, which sit where 1.4.3
        # has them counted from the transform: + 0x3D0 and + 0x1D8C, + 0x23A4), the camera's copy where 1.0.0 has it.
        'name': 'TotK 1.2.1',
        'id': bytes.fromhex('9b4e43650501a4d4489b4bbfdb740f26af3cf850'),
        'at': 0x41A9F88,
        'where': {
            0x3AD66B0: 0x4721B98,       # the game data manager: found by matching the save, the Int descriptor at + 0xD0
            0x3AD92B8: 0x4724630,       # Link's object
            0x3ADA4E0: 0x4725850,       # the same object 0x38 earlier (the one global the 1.4.3 signatures found)
            0x3AD9308: 0x4724680,       # a copy of Link's position (+ 0x58, as in 1.4.3)
            0x3A75A40: 0x46C0630,       # the map's name (+ 0x364) and a copy of Link's position (+ 0x42C), both as in 1.4.3
            0x3A757F0: 0x46C03E0,       # the camera's object: a copy of Link's position at + 0x27C (as in 1.0.0), the camera 12 bytes on
            # The shrine's name ('Dungeon031' while Link was in it and after he left), at 1.4.3's offsets: three of the
            # 32 copies a scan of every object the globals point at found.
            0x3A4FC48: 0x469A820,
            0x3A80678: 0x46CACA8,
            0x3ADA120: 0x4725490,
        },
        'profile': {
            # Three copies in three objects, none of them Link's own: equal to his transform's translation at rest
            # and through the walk, the ride and the two warps of the recording.
            'CHAINS': [(0x3AD9308, [0x58]), (0x3A75A40, [0x42C]), (0x3A757F0, [0x27C])],
            'AHEAD': (0x3A75A40, 0x42C),            # (livegame.Live.AHEAD)
            'POS_MATRIX': [(0x3AD92B8, 0xB38)],
            'MATRIX': [(0x3AD92B8, 0xB38), (0x3ADA4E0, 0xB70)],
            # On for the 6.8 s Link dissolved, off for the 5 s of loading, on for the 5.1 s he formed 165 units away;
            # the same going into the shrine and out of it. Also on for 17 s as he stood by his horse before mounting
            # (as on 1.0.0: it is set whenever the game takes Link out of the player's hands).
            'WARP': (0x3AD92B8, 0x2EDC),
            # Both 1 from 108.7 s to 121.7 s of the recording, the 13 s Link went at 14 units a second with his horse's
            # record within 13 units, and 0 before and after.
            'RIDING': (0x3AD92B8, (0xF08, 0x28C4)),
            'CAMERA': (0x3A757F0, 0x27C + 0xC),
            # By name from the game's data only (the chains to them through the manager were not measured here).
            'TRACKED': None,
            'HORSE': None,
            'HORSE_OUT': None,
            'HORSE_CALC': None,
            # The dragons are where 1.4.3 has them (the class's DRAGONS: all four read on their rails, 2026-11-12).
            'marks': False,
            'autobuild': False,
        },
        'missing': {
        },
        # (as for 1.0.0, above)
        'travel': {
            'uimgr': 0x462E180, 'lists': 0x46398A8, 'listed': 0x67, 'starts': 0x4631658, 'seq': 0x462E3E8,
            'vtable': 0x4391788, 'empty': 0x2807760, 'by_name': 0x198CE64, 'by_pose': 0x198CA5C,
            'first': 0x2A8EE64, 'second': 0x21CE614, 'thunk': 0x2A3F120,
        },
    },
]


# TotK 1.4.3, the build livegame.Live's class constants were measured on, has no row (its layout is the class's): its
# build id, and where it sits in the image (cache/work/main.bin, the decompressed main, and its main.json).
BASE_ID, BASE_AT = bytes.fromhex('277178b7dba1b6d4949a84778d4abc58b31b34f5'), 0x3568440


def is_base(proc, base):
    """Whether the running game is the build the class constants were measured on (1.4.3), by its build id."""
    return proc.read(base + BASE_AT, len(BASE_ID)) == BASE_ID


def identify(proc, base):
    """The BUILDS entry of the running game (its build id read from the image at base), or None for a build not
    listed. With TOTKNOTES_NO_ROWS set in the environment no build is listed: a test of what the app does on a
    version it has no row for (autolayout.py), run on one whose row then tells whether it found the same."""
    import os
    if os.environ.get('TOTKNOTES_NO_ROWS'):
        return None
    for b in BUILDS:
        if proc.read(base + b['at'], len(b['id'])) == b['id']:
            return b
    return None
