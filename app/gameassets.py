"""What the page draws that is made from the game's files on demand: the dragons' rails, the map's
opening effect and its textures, and the objects' models for the Autobuild pictures."""
import json
import os
import threading
import totkfmt as t        # noqa: E402
import appstate  # noqa: E402


_RAILS = None


def dragon_rails():
    """The dragons' rails from the game's files, [{'kind', 'name', 'line': [[x, y, z], ...], 'closed'}], sampled
    along their curves."""
    global _RAILS
    if _RAILS is None:
        import dragonscan
        out = []
        for name, (closed, line) in dragonscan.rails(appstate.TILES.r if appstate.TILES else None).items():
            kind = next((k for k in ('Light', 'Fire', 'Electric', 'Ice') if f'Dragon_{k}' in name), None)
            if kind:
                out.append({'kind': kind, 'name': name, 'closed': bool(closed),
                            'line': [[round(float(v), 2) for v in p] for p in line]})
        _RAILS = out
    return _RAILS


def rail_distance(pos, line):
    return min(((p[0] - pos[0]) ** 2 + (p[1] - pos[1]) ** 2 + (p[2] - pos[2]) ** 2) for p in line) ** 0.5


_MAPOPEN = None


_EFFECT_TEX, _EFFECT_LOCK = {}, threading.Lock()
# In groups that are used together: finding one means reading the whole bank (39 MB, 60 ms), so its group is written with it.
#  - the map's: the map-opening effect's fibre pattern's alpha (Sd_CmnTexWallBoxPartsFiberB_00^s) and noise (Abstract04^w),
#    and the dungeon map's background (PaLargeDungeonMap_00 P_BG_00): the fibre pattern itself (CmnTexWallBoxPartsFiberB_00^r,
#    one channel) and the cloud (Cloud512_01^o, sRGB);
#  - the voice memories' sensor: the Shrine Sensor of the HUD (EnvironmentInfo_00), its icon's parts, disc and wave;
#  - their subtitles: the voice heard in the temples (MessageDungeon_00), its backing, its light's cloud, and the 14
#    ancient letters behind it with their glow.
EFFECT_GROUPS = (
    ('Sd_CmnTexWallBoxPartsFiberB_00~s', 'Abstract04~w', 'CmnTexWallBoxPartsFiberB_00~r', 'Cloud512_01~o'),
    ('G_Beam~s', 'Nt_Circle64_00~s', *(f'SeekSensor_{k:02}~s' for k in range(5))),
    ('MessageSh_00~s', 'Kumo64_00~r', *(f'Ancient2_{k:02}{glow}~s' for k in range(14) for glow in ('', '_Sh'))),
)


def effect_texture(name):
    """The PNG of one of the layout textures the app's effects draw with (EFFECT_GROUPS), from the game's layout texture
    bank (timg/__Combined.bntx), or None. Names use ~ for ^."""
    group = next((g for g in EFFECT_GROUPS if name in g), None)
    if group is None:
        return None
    with _EFFECT_LOCK:
        if name not in _EFFECT_TEX:
            r = appstate.TILES.r if appstate.TILES else t.RomFS()
            path = next(p for p in sorted(r.find('UI/LayoutArchive/Common.Product.')) if p.endswith('.blarc.zs'))
            bank = t.sarc_files(r.read(path))['timg/__Combined.bntx']
            import tiles as tl
            for n, fmt, w, h, mip0, bhl, compsel in tl.bntx_textures(bank):
                n = n.replace('^', '~')
                if n not in group:
                    continue
                px = tl.decode_texture(bank, fmt, w, h, mip0, bhl)
                px = px and tl.apply_compsel(px, compsel)
                if px is not None:
                    out = os.path.join(appstate.CACHE, 'vtiles', 'effect_' + n + '.png')
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    tl.write_png(out, w, h, px, alpha=True)
                    _EFFECT_TEX[n] = out
        return _EFFECT_TEX.get(name)


def map_open_effect():
    """The game's map-opening effect (the blue reveal), as its own layout and animation files give it: layout
    Pa_AppMapOpenEf_00 (UI/LayoutArchive Common.Product ... .blarc) and its SkyOpen animation, whose 74 frames (30 a
    second) are the same as Download (8 frames) followed by Finish (66) that the surface map plays, key for key. Per
    pane: the colour of its material, its alpha and scale, its parent, and its animated curves (alpha, scale x and y) as
    [frame, value, slope] hermite keys. Read once."""
    global _MAPOPEN
    if _MAPOPEN is None:
        import layout as L
        r = appstate.TILES.r if appstate.TILES else t.RomFS()
        path = next(p for p in sorted(r.find('UI/LayoutArchive/Common.Product.')) if p.endswith('.blarc.zs'))
        files = t.sarc_files(r.read(path))
        ly = L.Layout(files['blyt/Pa_AppMapOpenEf_00.bflyt'])
        an = L.Animation(files['anim/Pa_AppMapOpenEf_00_SkyOpen.bflan'])
        panes = {}
        for p in ly.panes:
            d = {'alpha': p['alpha'], 'scale': list(p['scale']), 'parent': p['parent']}
            if p['kind'] == 'pic1':
                d['color'] = list(ly.materials[p['material']]['white'][:3])
            panes[p['name']] = d
        curves = {}
        for e in an.entries:
            for c in e['curves']:
                key = {('FLVC', 16): 'alpha', ('FLPA', 6): 'sx', ('FLPA', 7): 'sy'}.get((c['tag'], c['target']))
                if e['kind'] == 'pane' and key:
                    curves.setdefault(e['name'], {})[key] = [list(k) for k in c['keys']]
                # P_DummyBorn's third texture (the noise) scrolls: its texture transform's translate Y.
                elif e['kind'] == 'material' and c['tag'] == 'FLTS' and c['index'] == 2 and c['target'] == 1:
                    curves.setdefault(e['name'], {})['noiseY'] = [list(k) for k in c['keys']]
        _MAPOPEN = {'frames': an.frames, 'fps': 30, 'panes': panes, 'curves': curves}
    return _MAPOPEN


# ---- the objects' models for drawing builds (app/partmodel.py), exported once each on first use
_PARTS_LOCK = threading.Lock()


def build_picture_size():
    """[w, h] the game draws a build's picture at before it is resampled to 320 x 180: a fifth of its output size
    (256 x 144 at 1280 x 720 and 768 x 432 at 3840 x 2160 in the frame dumps of 2026-11-16, docs/RESEARCH.md 'How the game draws
    a build's picture'), the output size from the recomp's totk.ini (output_res; its documented default 1920 x 1080
    when it is not set, or for a game with no such file)."""
    w, h = 1920, 1080
    try:
        with open(os.path.join(appstate.game_root(), 'totk.ini'), encoding='utf-8', errors='replace') as f:
            for line in f:
                k, _, v = line.partition('=')
                if k.strip() == 'output_res' and 'x' in v:
                    a, b = v.strip().lower().split('x', 1)
                    w, h = int(a), int(b)
    except (OSError, ValueError):
        pass
    return [max(1, round(w / 5)), max(1, round(h / 5))]


def part_model(actor):
    """The actor's exported model's description (exporting it the first time, or again when the exporter's format
    changed), or None if it has none. Only an object the game gives no model is remembered as having none; an export
    that fails (no mc_decode, a model the reader cannot take) is tried again next time."""
    import partmodel
    path = os.path.join(appstate.CACHE, 'parts', actor + '.json')
    with _PARTS_LOCK:
        if os.path.isfile(path):
            try:
                with open(path, encoding='utf-8') as f:
                    info = json.load(f)
                if info.get('format') == partmodel.FORMAT:
                    return info
            except (OSError, ValueError):
                pass
        none = os.path.join(appstate.CACHE, 'parts', actor + '.none')
        if os.path.isfile(none):
            return None
        romfs = appstate.TILES.r if appstate.TILES else t.RomFS()
        # (a Korok friend's part, partmodel.KOROK_PART, is put together from several models: no actor of its own)
        if not partmodel.KOROK_PART.match(actor) and partmodel.model_path(romfs, actor) is None:
            os.makedirs(os.path.dirname(none), exist_ok=True)
            open(none, 'w').close()
            return None
        try:
            return partmodel.export(romfs, actor, os.path.join(appstate.CACHE, 'parts'))
        except Exception as e:          # drawn without it this time
            print(f'part {actor}: {e!r}', flush=True)
            return None
