"""Autobuild: the builds the game keeps, read from the save, and a code to share one.

The save holds them as BinaryArrays of `CmbAct` records ("combined actor"), 6688 bytes each:
  0x00  'CmbAct\\0\\0'
  0x08  u8 version (2), u8 parts, u8 glue links, u8 0
  0x0C  the parts, 280 bytes each, up to 21: 38 floats (the part's placement in the build), then its actor name in a
        128-byte field (what follows the name's 0 is left over from earlier names)
  then  the glue links (the rest of the record)
  0xA56722B6   the Autobuild history: 30 records, in slots the game reuses
  0xD27F8651   (IntArray, 30) each slot's place in the history as the Autobuild menu lists it (0 first)
  0x67F4B46B   (BoolArray, 30) the favourites: a slot whose flag is set is never reused (found with the player's
               seven history favourites, which are these slots at those places in the menu)
  0xC180ADF7, 0xBBF85FD5   10 records each, empty in a save that never used Zelda Notes (its designs, it seems)
  0xC5BF2815   (Vector3Array, 30) each slot's camera for its picture (Draft_NNN.png): where the camera stands, the
               build's own origin at the world's origin; the game draws with a 5 degree tall perspective view (its
               projection's 1 / tan(2.5 degrees) = 22.9038) from there, aimed at that origin, 320 x 180. Found in the
               running game (2026-11-10): the capture's camera block (view, projection, the camera's own matrix,
               then 5 degrees as 0.0873 radians) changed as each picture was drawn, and its positions were all in
               this array, slot by slot (History 2, slot 26: 0, 0.8675, 35.54, seen from almost level; History 3:
               0, 95.21, 78.17, from 50.6 degrees above). Drawn that way the app's outlines match the game's
               pictures at 0.96 to 0.994. (0, 0, 0) for a slot the game has no picture of.
  0xEF74DCA7   (Vector3Array, 30) the same direction a little nearer (0.86 to 0.93 of the distance): the camera
               of the build's small square icon, it seems
In the running game they live in its game data (the manager at main+0x3AD66B0), each kept twice, side by side:
records at [[mgr] + 0x698] + 0x6C5F0 (each slot's two copies, 6688 bytes each), places at [[mgr] + 0x38] + 0x9F5B0
(30 int32, then the second copy), favourites at [mgr] + 0xF9AB0 (one 64-bit word of flags, then the second copy).

A share code is 'TOTKAB1:' then the record and its two cameras (6 floats), zlib-compressed and base64url-encoded,
so another player's build is drawn and put in as its maker's game shows it."""
import base64
import math
import re
import struct
import zlib

RECORD = 6688
PART, PARTS_MAX, NAME_AT = 280, 21, 152
HISTORY = 0xA56722B6
ORDER, FAVOURITE = 0xD27F8651, 0x67F4B46B
MGR = 0x3AD66B0
LIVE_RECORDS, LIVE_ORDER, LIVE_FAVOURITE = (0x698, 0x6C5F0), (0x38, 0x9F5B0), 0xF9AB0
OTHERS = (0xC180ADF7, 0xBBF85FD5)
MAGIC = b'CmbAct\0\0'
CODE_PREFIX = 'TOTKAB1:'
CAMERA, ICON_CAMERA = 0xC5BF2815, 0xEF74DCA7
CAMERA_FOV = 5.0
# What a record holds, measured 2026-11-17 on the 180 records of this PC's saves and the game's 46 schematics: version 2
# in all; after the 21 parts' places, the glue links, 12 bytes each in 252 bytes (so at most 21), bytes 8 and 9 the two
# parts a link joins (both below the part count in all 318 links, every other byte 0); every one of the used parts'
# 38 floats and the box's 6 finite; part names of letters, digits and _ only, each an actor of the game
# (Pack/Actor/<name>.pack.zs). check() holds a share code to all of it before anything is put into the game.
VERSION = 2
LINK, LINKS_AT, LINKS_MAX = 12, 12 + PART * PARTS_MAX, 252 // 12
# A share code's cameras stay within this of the build: the farthest of the 360 cameras the game made in this PC's
# saves was 127.15 units away (2026-11-17), and squared, as a view matrix makes it, 1e5 is still far inside a float.
CAMERA_MAX = 1e5
PART_NAME = re.compile(rb'[A-Za-z0-9_]+')


def records(sv, field):
    """The records of a BinaryArray field of a save (save.Save), each bytes (b'' for an empty slot)."""
    v = sv.raw['BinaryArray'].get(field)
    if v is None:
        return []
    d, n, off, out = sv.d, sv.u32(v), v + 4, []
    for _ in range(n):
        size = struct.unpack_from('<I', d, off)[0]
        out.append(d[off + 4:off + 4 + size])
        off = (off + 4 + size + 3) // 4 * 4
    return out


def placements(rec):
    """Each part's placement in the build: the first 12 of its 38 floats, a row-major 3 x 4 matrix (rotation, then
    the position in metres from the build's origin). Found on the schematics' records (Game/BluePrint/
    CombinedActorInfo, the same format) against their pictures: the Fanplane's wing at the middle turned half round,
    its three fans 2.49 m to either side and behind.

    The next two 3 x 4 matrices place the object's other rigid bodies, where it has them (identity otherwise), in the
    order of its physics' Phive/ControllerSetParam AliasEntityList (Sub, Sub2), each the place of the bone its
    Phive/RigidBodyControllerEntityParam unit names as TrackingBoneName: the schematics put the Construct Head's head
    0.400 m above its base, the spring's head 1.348 m, the cooking pot's pan 0.56 m and the wagon's two axles where the
    bones' rest pose has them, within 0.002 m. The last two floats are 1 and 0. They hold the physics state when the
    build was saved (the Small Wheel's wheel 0.015 to 0.163 m out along its axle, the steering wheel's 0 to 0.25 m off,
    both differing from record to record), and the game's own pictures of builds do not show it: drawn at rest the
    player's builds with Small Wheels match their pictures' outlines at 0.995, moved by those matrices at 0.979 to
    0.995, and on the 34 schematics moving them is worse or no different for every kind of part (2026-11-16). So the
    app draws every object in its rest pose by the first matrix alone, as the game's pictures do."""
    out = []
    for k in range(rec[9]):
        out.append([round(v, 5) for v in struct.unpack_from('<12f', rec, 12 + PART * k)])
    return out


def bounds(rec):
    """The box round the build that the record keeps (6 floats at 252 bytes past the 21 parts' places, after the glue
    links: min x, y, z then max x, y, z, in metres, centred on the build's origin), or None. It matches the box of the
    parts' models placed (the Fanplane 8.66 x 2.19 x 6.67 m against 8.64 x 2.26 x 6.68 from its models); the picture
    is framed by it."""
    at = 12 + PART * PARTS_MAX + 252
    if len(rec) < at + 24:
        return None
    b = [round(v, 4) for v in struct.unpack_from('<6f', rec, at)]
    return b if all(b[i] < b[i + 3] for i in range(3)) else None


def parse(rec, size=RECORD):
    """{'version', 'parts': [actor name], 'links'} of a record, or None if it is not one. size: the record's length
    (the schematics' .cai files are 7840 bytes, the save's records 6688)."""
    if len(rec) != size or rec[:8] != MAGIC:
        return None
    version, n, links = rec[8], rec[9], rec[10]
    if not 1 <= n <= PARTS_MAX:
        return None
    parts = []
    for k in range(n):
        o = 12 + PART * k + NAME_AT
        name = rec[o:o + 128].split(b'\0')[0]
        if not name or not name.isascii():
            return None
        parts.append(name.decode())
    return {'version': version, 'parts': parts, 'links': links}


def fallback_camera(rec):
    """Cameras (picture, icon) for a record whose own are not known (a slot the game has no picture of): from the front, 24
    degrees above, at the distance where the record's box (bounds) fills 85% of the picture's height and 80% of its
    width with the game's 5 degree view (the framing that came closest on the player's own pictures), the icon's at
    0.9 of that distance (the player's ranged 0.86 to 0.93)."""
    import math
    b = bounds(rec) or [-1, -1, -1, 1, 1, 1]
    pitch = math.radians(24)
    t = math.tan(math.radians(CAMERA_FOV) / 2)
    half_h = (b[4] - b[1]) / 2 * math.cos(pitch) + (b[5] - b[2]) / 2 * math.sin(pitch)
    half_w = (b[3] - b[0]) / 2
    d = max(half_h / (t * 0.85), half_w / (t * 16 / 9 * 0.8), 1.0)
    eye = [0.0, d * math.sin(pitch), d * math.cos(pitch)]
    return eye, [v * 0.9 for v in eye]


def has_camera(eye):
    return bool(eye) and any(abs(v) > 1e-4 for v in eye)


def code(rec, eye=None, icon=None):
    """The share code of a record with its two cameras (the standard view when the game has none for it)."""
    if not has_camera(eye):
        eye, icon = fallback_camera(rec)
    body = rec + struct.pack('<6f', *eye, *(icon if has_camera(icon) else eye))
    return CODE_PREFIX + base64.urlsafe_b64encode(zlib.compress(body, 9)).decode().rstrip('=')


def check(rec, known=None):
    """Why a record may not go into the game, in words for the player, or None if it may (see VERSION). known: the
    game's actor names (mapmarks.actor_names), when the parts are to be checked against this game too."""
    if len(rec) != RECORD or rec[:8] != MAGIC:
        return 'not a build'
    if rec[8] != VERSION:
        return f'a build of another kind (version {rec[8]})'
    n, links = rec[9], rec[10]
    if not 1 <= n <= PARTS_MAX:
        return f'a build of {n} parts (the game has 1 to {PARTS_MAX})'
    if links > LINKS_MAX:
        return f'a build with {links} glue links (the game keeps {LINKS_MAX} at most)'
    for k in range(n):
        at = 12 + PART * k
        name = rec[at + NAME_AT:at + NAME_AT + 128].split(b'\0')[0]
        if not PART_NAME.fullmatch(name):
            return f'part {k + 1} has no proper name'
        if not all(math.isfinite(v) for v in struct.unpack_from('<38f', rec, at)):
            return f'part {k + 1} ({name.decode()}) has a place that is not a number'
        if known is not None and name.decode() not in known:
            return f'this build uses {name.decode()}, which this game does not have'
    for i in range(links):
        if max(rec[LINKS_AT + LINK * i + 8], rec[LINKS_AT + LINK * i + 9]) >= n:
            return 'a glue link to a part the build does not have'
    if not all(math.isfinite(v) for v in struct.unpack_from('<6f', rec, LINKS_AT + 252)):
        return 'its size is not a number'
    return None


def decode(text, known=None):
    """(record, picture camera, icon camera) of a share code, or ValueError saying what is wrong with it. The code is
    unpacked to one record and its cameras at most (a code that unpacks to more is refused, not unpacked: a few KB
    can hold a zlib stream of many MB), and the record held to check()."""
    if not isinstance(text, str):
        raise ValueError('not a build code')
    text = text.strip()
    if not text.startswith(CODE_PREFIX):
        raise ValueError('not a build code')
    body = text[len(CODE_PREFIX):]
    want = RECORD + 24
    try:
        z = zlib.decompressobj()
        data = z.decompress(base64.urlsafe_b64decode(body + '=' * (-len(body) % 4)), want + 1)
    except (ValueError, zlib.error):
        raise ValueError('not a build code (damaged)')
    if len(data) != want or not z.eof or z.unconsumed_tail or z.unused_data:
        raise ValueError('not a build code (the wrong size)')
    rec, v = data[:RECORD], struct.unpack('<6f', data[RECORD:])
    eye, icon = list(v[:3]), list(v[3:])
    # The cameras: numbers within CAMERA_MAX of the build (the game makes its view matrices from them, in 32-bit
    # floats); one at the build's origin is none, and an icon camera that is none takes the picture's, as code() makes.
    if not all(math.isfinite(c) and abs(c) < CAMERA_MAX for c in v) or not has_camera(eye):
        raise ValueError("not a build code (its camera is not one)")
    if not has_camera(icon):
        icon = list(eye)
    why = check(rec, known)
    if why:
        raise ValueError(why)
    return rec, eye, icon


class Names:
    """Display names of the parts (Zonai devices in ActorMsg/Attachment, items in PouchContent and PictureBook)."""

    def __init__(self, romfs):
        import totkfmt as t
        mals = t.sarc_files(romfs.read('Mals/USen.Product.142.sarc.zs'))
        self.msgs = [t.msbt(mals[k]) for k in ('ActorMsg/Attachment.msbt', 'ActorMsg/PouchContent.msbt',
                                                'ActorMsg/PictureBook.msbt') if k in mals]

    def __call__(self, actor):
        for m in self.msgs:
            if f'{actor}_Name' in m:
                return m[f'{actor}_Name']
        return readable(actor)


def readable(actor):
    """A name for a part the game has no name for (things picked up with Ultrahand: Obj_ZonauContainer_A_02 ->
    'Zonau Container'): its type prefix and variant suffix dropped, its words split."""
    import re
    words = actor.split('_')
    if len(words) > 1 and re.fullmatch(r'[A-Z][a-z]*Obj|Obj|Item|Npc|Enemy', words[0]):
        words = words[1:]
    while len(words) > 1 and re.fullmatch(r'[A-Z]{1,2}|\d+|[A-Z]?\d+', words[-1]):
        words = words[:-1]
    text = ' '.join(re.sub(r'(?<=[a-z])(?=[A-Z])', ' ', w) for w in words)
    return text or actor


# The game's own picture of each build: its Autobuild menu draws one (320 x 180, Draft_NNN.png in the game's cache,
# <cache>/<user>/icon/) when it shows the build, and keeps which picture is which slot's in the game data list's
# IntArray PIC_LIST (direct_file_save_related.sav; entry k is history slot k: the menu's "History: 1", slot 19 of the
# player's save, showed Draft_018, its entry). The numbers are given out again each time the menu draws, and the save's
# copy is only as new as the last save, so the app keeps its own copy of each picture while the game runs, named by
# the build's record (picture_key); those stay right after the game closes, and a pasted code of a known build finds
# its picture. A picture of 303 bytes is a blank one (the menu had not drawn that build).
PIC_LIST = 0x4058267A
PIC_BLANK = 1024


def picture_key(rec):
    import hashlib
    return hashlib.sha1(rec).hexdigest()[:16]


def store_pictures(recs, numbers, icon_dirs, store, since=0.0):
    """Copies the game's pictures of these builds (records by slot, their picture numbers by slot) into store; only
    files written after `since` (Unix seconds: the game's start, so a picture left from an earlier run is not taken
    for another build that has its number now)."""
    import os
    import shutil
    os.makedirs(store, exist_ok=True)
    for rec, n in zip(recs, numbers or ()):
        if n is None or n < 0 or not parse(rec):
            continue
        dst = os.path.join(store, picture_key(rec) + '.png')
        for d in icon_dirs:
            src = os.path.join(d, f'Draft_{n:03}.png')
            try:
                if os.path.getsize(src) <= PIC_BLANK or os.path.getmtime(src) < since:
                    continue
                if not os.path.isfile(dst) or os.path.getmtime(src) > os.path.getmtime(dst):
                    shutil.copy2(src, dst)
            except OSError:
                continue
            break


def describe(sv, names, store=None):
    """The save's builds for the page (describe_records)."""
    recs = records(sv, HISTORY)
    return describe_records(recs, sv.get('IntArray', ORDER), sv.get('BoolArray', FAVOURITE), names, store,
                            other=[records(sv, f) for f in OTHERS], cameras=sv.get('Vector3Array', CAMERA),
                            icons=sv.get('Vector3Array', ICON_CAMERA))


def describe_records(recs, order, fav, names, store=None, other=(), cameras=None, icons=None):
    """The builds for the page: {'history': [...], 'other': [[...], [...]]}, each build {parts: [{actor, name}],
    links, code, slot, place, favourite, pic (its picture's key, when the app has its picture), eye (the picture's
    camera, CAMERA, when known)} in the menu's order; fav: a list of flags by slot, or one word of flags (the running
    game's); cameras, icons: the slots' two cameras (CAMERA, ICON_CAMERA)."""
    import os

    def cam(lst, slot):
        v = list(lst[slot]) if lst and slot is not None and slot < len(lst) else None
        return v if has_camera(v) else None

    def one(rec, slot=None):
        p = parse(rec)
        if not p:
            return None
        key = picture_key(rec)
        eye, icon = cam(cameras, slot), cam(icons, slot)
        # The code carries the cameras exactly as the game keeps them: rounded to 4 decimals, a build put into another
        # game was drawn a shade off (33 of 57,600 pixels; found putting a copy of a build next to its original).
        return {'parts': [{'actor': a, 'name': names(a), 'm': m} for a, m in zip(p['parts'], placements(rec))],
                'links': p['links'], 'box': bounds(rec), 'code': code(rec, eye, icon),
                'eye': [round(c, 4) for c in eye] if eye else None,
                'pic': key if store and os.path.isfile(os.path.join(store, key + '.png')) else None}
    order = order or list(range(len(recs)))
    flag = (lambda s: bool(fav >> s & 1)) if isinstance(fav, int) else (lambda s: bool(fav[s]) if fav and s < len(fav) else False)
    history = []
    for slot, rec in enumerate(recs):
        b = one(rec, slot)
        if b:
            b.update(slot=slot, place=order[slot] if slot < len(order) else slot, favourite=flag(slot))
            history.append(b)
    history.sort(key=lambda b: b['place'])
    return {'history': history, 'other': [[one(r) for r in rs] for rs in other]}


class Live:
    """The running game's Autobuild history (see the module's docstring), to put a build into it."""

    def __init__(self, proc, base, mgr=MGR):
        """mgr: the manager's offset in this game build (livegame.Live finds it again in another build's code)."""
        self.p, self.base, self.mgr = proc, base, mgr

    def _addr(self):
        mgr = self.p.u64(self.base + self.mgr)
        if not mgr:
            return None
        rec = self.p.u64(mgr + LIVE_RECORDS[0])
        order = self.p.u64(mgr + LIVE_ORDER[0])
        if not rec or not order:
            return None
        return rec + LIVE_RECORDS[1], order + LIVE_ORDER[1], mgr + LIVE_FAVOURITE

    def _places(self):
        """Where the history is: {'records': [(address, address of the copy)] for the 30 slots, 'order': (address,
        copy), 'favourite': (address, copy), 'sizes': (address, copy) of the slots' record sizes or None where they
        are not known (the measured build's)}; None if the game's data is not there."""
        a = self._addr()
        if not a:
            return None
        rec_at, order_at, fav_at = a
        return {'records': [(rec_at + 2 * RECORD * k, rec_at + 2 * RECORD * k + RECORD) for k in range(30)],
                'order': (order_at, order_at + 120), 'favourite': (fav_at, fav_at + 8), 'sizes': None}

    def read(self):
        """(records [30], places [30], favourite flags int), or None if the game's data is not where it should be."""
        pl = self._places()
        if not pl:
            return None
        recs = [self.p.read(a, RECORD) for a, _ in pl['records']]
        order = list(struct.unpack('<30i', self.p.read(pl['order'][0], 120) or b'\0' * 120))
        fav = struct.unpack('<Q', self.p.read(pl['favourite'][0], 8) or b'\0' * 8)[0]
        # The same checks as for a save: real records or empty slots, the places 0..29 once each.
        if sorted(order) != list(range(30)) or any(r is None or (r[:8] != MAGIC and any(r[:16])) for r in recs):
            return None
        return recs, order, fav

    def put(self, rec, write, cameras=()):
        """Puts a record into the history as its first build, a favourite (so newer builds never push it out), in
        the slot the menu lists last among those that are not favourites. write(addr, bytes) writes the game's
        memory. cameras: [((length, address, address of the copy), [x, y, z])] for the slot's cameras (CAMERA,
        ICON_CAMERA; gamedata.array_places), written with the record so its picture is drawn from the right place.
        Returns the slot, or None (no free slot, or the game's data not found)."""
        now = self.read()
        if not now or check(rec) is not None:
            return None
        recs, order, fav = now
        pl = self._places()
        if not pl:
            return None
        free = [s for s in range(30) if not fav >> s & 1]
        if pl['sizes']:
            # Where the slots' record sizes are known (a build read by name), only a slot that holds a full record is
            # taken, in both copies: an empty slot has its size as 0, and what the game needs set to list a record
            # there was not measured. So with a history that is not full the build takes the place of the last
            # listed build that is not a favourite, as it does in a full one.
            sizes = [self.p.read(at, 120) for at in pl['sizes']]
            if not all(sizes):
                return None
            free = [s for s in free if all(struct.unpack_from('<I', x, 4 * s)[0] == RECORD for x in sizes)]
        if not free:
            return None
        slot = max(free, key=lambda s: order[s])
        undo = []

        def write_kept(at, data):
            # What is there now, kept before it is written over (also when the write then fails half done).
            old = self.p.read(at, len(data))
            if old is None or len(old) != len(data):
                raise OSError(f'could not read the game at {at:#x} before writing it')
            undo.append((at, old, bytes(data)))
            write(at, data)
        try:
            return self._put(pl, slot, rec, order, fav, cameras, write_kept)
        except Exception as ex:
            # A write that failed part way (the game closed, a page it could not write): what was already written is
            # put back, last first, so the history is not left with a record whose places and flag are another's.
            # Every place is tried, also after one that cannot be put back (the failed write's own place usually
            # cannot), and a place is only written back while it still holds what this put-in left there, each byte
            # the old or the new one: one the game has changed since is the game's, and is left alone.
            missed = 0
            for at, old, new in reversed(undo):
                now = self.p.read(at, len(old))
                if now is None or len(now) != len(old) or any(n not in (o, w) for n, o, w in zip(now, old, new)):
                    missed += now != old
                    continue
                if now == old:
                    continue
                try:
                    write(at, old)
                except Exception:
                    missed += 1
            if missed:
                raise OSError(f'{ex}; {missed} of the {len(undo)} places written could not be put back') from ex
            if isinstance(ex, OSError) and undo:
                raise OSError(f'{ex}; what had been written was put back') from ex
            raise

    def _put(self, pl, slot, rec, order, fav, cameras, write):
        # The record first (both copies), then the menu's places, then the flag: the game never lists half a build.
        for copy in range(2):
            write(pl['records'][slot][copy], rec)
        for (n, a, a2), v in cameras:
            if slot < n:
                write(a + 12 * slot, struct.pack('<3f', *v))
                write(a2 + 12 * slot, struct.pack('<3f', *v))
        new_order = [0 if s == slot else o + 1 if o < order[slot] else o for s, o in enumerate(order)]
        data = struct.pack('<30i', *new_order)
        write(pl['order'][0], data)
        write(pl['order'][1], data)
        flags = struct.pack('<Q', fav | 1 << slot)
        write(pl['favourite'][0], flags)
        write(pl['favourite'][1], flags)
        return slot


class NamedLive(Live):
    """The same on a build whose layout was not measured: the history, its order and its favourites where the game
    data manager has the fields of those names (2026-11-12, game 1.2.1: 1.4.3's three offsets do not hold there, the
    order is 0x150 off; by name everything equalled the save). gd: the running game's gamedata.GameData."""

    def __init__(self, proc, gd):
        self.p, self.gd = proc, gd

    def _places(self):
        # Asked of the game each time, not kept (an address from before the game made its data again must not be
        # written to). A BinaryArray's entry has, per copy, a list of (capacity, pointer) for each record and then
        # the records' sizes; the two other fields are plain arrays with a second copy.
        hist = self.gd.field_places('BinaryArray', HISTORY, 30)
        order = self.gd.field_places('IntArray', ORDER, 30)
        fav = self.gd.field_places('BoolArray', FAVOURITE, 30)
        if len(hist) != 4 or len(order) != 2 or len(fav) != 2:
            return None
        lists = [self.p.read(hist[0], 16 * 30), self.p.read(hist[2], 16 * 30)]
        if not all(lists):
            return None
        recs = []
        for k in range(30):
            (cap, a), (cap2, b) = (struct.unpack_from('<QQ', x, 16 * k) for x in lists)
            if cap != RECORD or cap2 != RECORD or not a or not b:
                return None
            recs.append((a, b))
        return {'records': recs, 'order': tuple(order), 'favourite': tuple(fav), 'sizes': (hist[1], hist[3])}


def equals_save(live, sv):
    """Whether the history the game holds (Live.read) is a save's (save.Save): the proof that the names lead to the
    Autobuild history on this build, before a build is put in through them."""
    recs, order, fav = live
    saved = records(sv, HISTORY)
    flags = sv.get('BoolArray', FAVOURITE)
    return (len(saved) == 30 and isinstance(flags, list)
            and all(r[:len(s)] == s if s else not any(r[:16]) for s, r in zip(saved, recs))
            and list(sv.get('IntArray', ORDER) or ()) == order
            and sum(1 << i for i, v in enumerate(flags) if v) == fav)
