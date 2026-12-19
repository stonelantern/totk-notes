"""Exports the map icons as the game builds them: each icon is a UI layout part (PaMapIcon*.bflyt) made of stacked
pictures, and the game switches between states by setting a frame of an animation (PaMapIconDungeon_00_Color:
frame 0 orange, 1 half blue, 2 blue). Everything here comes from the layout and animation files; nothing is guessed
from names. Writes cache/icon_parts.json:

  {part: {"layers": [layer, ...], "states": {anim: [{layer name: changes} for each frame]},
          "loop": {"length": frames, "curves": {layer name: {channel: keys}}}}}

  layer: name, tex, x, y, w, h (layout pixels from the part's centre, y up; pane scales and the origin setting
         applied), alpha (the pane's and its parents'), black (the material's black colour), shown,
         color [r, g, b, a] (the material's white colour; black is (0, 0, 0, 0) on every map icon), visible,
         panes (the pane and its parents, innermost first),
         blend: "normal" (no blend block: source alpha over), "add" (Add, SrcAlpha, One) or "light"
                (Add, DestColor, SrcAlpha: brightens what is under it, the player's view cone),
         noise: {tex, srt [tx, ty, rot, sx, sy], color, alpha} for a second texture combined by one TEV stage
                (on the map icons: the scrolling cloud Kumo64, colour Replace and alpha Modulate)
  changes: color (channels, null = unchanged), alpha_mul, vis {pane: shown}, tex, x, y, w, h
  loop channels: alpha (pane alpha, 0-1), color0..color3 (white colour channel, 0-255), srt0..srt4 (the noise
         texture's transform), tsrtT_I (texture T's transform), black0..black3, sx / sy (a pane's scale as a factor
         of the layout's, applied about the part's centre). Layout animations are authored at 30 frames a second, TotK's frame rate.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import totkfmt as t
import layout as L

PARTS = {
    'PaMapIconDungeon_00': ['Color', 'IconType', 'Select'],
    'PaMapIconTower_00': ['Color', 'Select'],
    'PaMapIconDungeonCheckPoint_00': ['IsCurrentLayer'],
    'PaMapIconDungeonCheckPointLight_00': ['IsCurrentLayer'],
    'PaMapIconKorok_00': ['Type', 'Select'],
    'PaMapIconCave_00': ['Pattern'],
    'PaMapIconPlayer_00': ['Type', 'IsCurrentLayer'],
    # Places the game marks with an icon instead of a name (the location table's category or OverrideIconType).
    'PaMapIconShop_00': ['In', 'Pattern', 'Select'],
    'PaMapIconBuilding_00': ['In', 'Pattern', 'Select'],
    'PaMapIconImportantShop_00': ['In', 'Pattern', 'Select'],
    'PaMapIconFairyFountain_00': ['In', 'Pattern', 'Select'],
    'PaMapIconDragonTears_00': ['In', 'Pattern', 'Zoom', 'Select'],
    'PaMapIconZonauRelief_00': ['In', 'Select'],
    'PaMapIconMiniGameGoalPoint_00': ['In', 'Select'],
    # Temple entrances (Type: the temple), the tech labs, Device Dispensers, the Room of Awakening, the spots marked
    # on old maps, and the save's own: where Link last fell (R.I.P.) and his Last Location.
    'PaMapIconDungeonLarge_00': ['In', 'Color', 'Type', 'Select'],
    'PaMapIconLabo_00': ['In', 'Color', 'Select'],
    'PaMapIconRecycleBox_00': ['In', 'Select'],
    'PaMapIconStartPoint_00': ['In', 'Color', 'Select'],
    'PaMapIconTargetTreasure_00': ['In', 'Select'],
    'PaMapIconDead_00': ['In', 'IsCurrentLayer', 'Select'],
    'PaMapIconFrontierPoint_00': ['In', 'Select'],
    # A quest's destination; Misko's Treasure (the location table's ArmorOfLambda places); the player's stamps.
    'PaMapIconChallenge_00': ['In', 'IsCurrentLayer', 'Select'],
    'PaMapIconTargetArmor_00': ['In', 'Select'],
    'PaMapIconStamp_00': ['In', 'Pattern', 'Select'],
    # Hero's Path: the figure that walks the path in playback (its Warp: the streak and ring where the path jumps).
    'PaMapIconPlayerDLC_00': ['In', 'IsCurrentLayer', 'Warp', 'WarpInOut'],
    # Fast travel: the player icon of the loading screen's map, whose Warp is the game's warp effect for Link (a white
    # streak and a turning ring) and whose In is how the icon appears (played backwards, how it goes).
    'PaLoadingFadeMapIconPlayer_00': ['In', 'Warp'],
    # The template every map icon carries (PaMapIcon_00's Pa_MapIconBtnTemplate_00, at the icon's centre): its
    # DecideEffect is the flash of light when an icon is chosen (a shrine to travel to), Select its size then.
    'PaMapIconBtnTemplate_00': ['Select', 'DecideEffect'],
    # The Travel Medallion where it is placed (the game's warp marker), and Link's horse where he left it.
    'PaMapIconWarpMarker_00': ['In', 'Select'],
    'PaMapIconHorse_00': ['In', 'HorseState', 'Select'],
    # The player's pins (the game's map's Pin icon group): Pattern is the colour (0 red to 5 light blue: each colour's
    # own textures and colours), Select the large pin under the cursor, In its fade-in, Sp the beam rings it shows for
    # 3 s once placed (web/markers.js pinFrames).
    'PaAppMapPinBtn_00': ['In', 'Pattern', 'Select', 'IsCurrentLayer', 'Sp'],
    # The game's Stamp Box's buttons (PaAppMapStampBox_00 holds ten of it for the stamps and six for the pins): its
    # TexPattern gives each its picture and material colours (frames 0 to 9 the stamps in their symbols' order, 10 to 15
    # the pins red to light blue; the stamps' yellow is the material's), Invalid its other look (the glyph alone at
    # 16/255, without its glow and shadow: a pin colour already on the map, as the game's own box shows it, seen on the
    # game 2026-12-18). Only its pictures are exported (pic1 panes): the page's own button is its frame.
    'PaAppMapStampListBtn_00': ['TexPattern', 'Invalid'],
    # The HUD's stamina wheel (web/stamina.js, the Link card): IsRecovering (1 while Link is out of breath) as a state;
    # Gauge, GaugeMax, GaugeCharge, GaugeSpeed and GaugeFull as curves (CURVES); its Loop is the out-of-breath rings'
    # pulse and the sprint stretch's.
    'PaStaminaGauge_00': ['IsRecovering'],
    # The extra stamina's wheels beside it (Enduring food and elixirs): Pattern (0 or 1) is the side the second wheel
    # takes; Gauge, GaugeCharge and GaugeSpeed as curves.
    'PaExtraStaminaGauge_00': ['Pattern'],
}
# States kept only up to a frame: after it nothing of what they show is drawn. The pin's Sp runs 300 frames, but its
# group N_Sp_00 is at alpha 0 from frame 90 on (its curve), so the frames after are the same nothing (346 kB of the
# part's 400 kB); the page stays on the last frame kept.
STATE_ENDS = {('PaAppMapPinBtn_00', 'Sp'): 90}
# Shaders of the game's own (layout.py: a material's 'shader') that the page draws: the HUD's ring gauges
# (web/stamina.js circleGauge, from the game's bgsh/CircleGaugeThreshold_00.glsl). A part with another is refused, as
# an unknown blend is.
SHADERS = {'CircleGaugeThreshold_00'}
# Animations exported as curves that the page evaluates at any frame, where states (one per whole frame) would not do:
# the stamina wheel's Gauge is set to the stamina / 10 and GaugeMax to the most / 10, a fraction of a frame at a time,
# and GaugeCharge at its last frame is the wheel at rest; GaugeSpeed's frame is the red stretch a falling stamina shows
# and GaugeFull plays the flash when the wheel fills (docs/RESEARCH.md "Link's stamina"). The extra stamina's wheels
# take Gauge at the extra / 10 the same way.
#   curves: {anim: {length, layers: {layer: {channel: keys}}, panes: {pane: {vis: steps, alpha: keys}}}}
#   channels: user:<user data>:<value> (the shader's parameters: __CUS_Vec2_0's x is user:__CUS_Vec2_0:0), color0..3,
#   black0..3, dx / dy (the picture moved from its layout place: the extra's first wheel steps aside when a second one
#   comes); steps are [frame, value] (FLVI), hermite keys [frame, value, slope].
# Each picture of such a part also carries `reach`, its pane and the parents whose alpha reaches it, each with its
# layout alpha (0-1): an animation's pane alpha (GaugeFull's flash, N_Glow_00 from 1 to 0) replaces that pane's.
CURVES = {'PaStaminaGauge_00': ['Gauge', 'GaugeMax', 'GaugeCharge', 'GaugeSpeed', 'GaugeFull'],
          'PaExtraStaminaGauge_00': ['Gauge', 'GaugeCharge', 'GaugeSpeed']}
# A part of which only the pictures under these panes are exported: the stamina wheels' rings (their base, their gauge,
# their charge and the sprint's stretch), not the effects the main wheel's Born and Dead animations play over it (their
# pictures start transparent).
PANES = {'PaStaminaGauge_00': ('N_Base_00', 'N_Gauge_00', 'N_GaugeCharge_00'),
         'PaExtraStaminaGauge_00': ('N_Base_00', 'N_Gauge_00', 'N_GaugeCharge_00', 'N_GaugeSpeed_00')}
# A part the HUD places beside another, by a pane of the HUD's own layout (the part's `at`: where its centre sits from
# the other part's, in layout pixels, y up): the extra stamina's wheels at N_ExtraStaminaTarget_00 of
# PlayerStatus3D_00, 60 to the left of the main wheel's centre while that wheel shows (the game's code keeps the
# target's place for the part, 0xba781c in 1.4.3; while the main wheel hides, full, the part goes to
# N_ExtraStaminaTarget_01 at the top left, which the Link card, whose wheel always shows, does not use).
PLACED = {'PaExtraStaminaGauge_00': ('PlayerStatus3D_00', 'Pa_StaminaGauge_00', 'N_ExtraStaminaTarget_00')}
# Animations of which only the length is exported (the part's `lengths`, in frames): the main wheel's Born, which plays
# when the most stamina grows and keeps GaugeFull's flash from playing meanwhile (the game's code, 0x2129bc0 in 1.4.3).
LENGTHS = {'PaStaminaGauge_00': ['Born']}
LOOPS = {'PaMapIconDungeon_00': 'Loop', 'PaMapIconTower_00': 'Loop', 'PaMapIconDungeonCheckPoint_00': 'Loop',
         'PaMapIconDungeonCheckPointLight_00': 'Loop', 'PaMapIconPlayer_00': 'Loop',
         'PaMapIconImportantShop_00': 'Loop', 'PaMapIconFairyFountain_00': 'Loop', 'PaMapIconDragonTears_00': 'Loop',
         'PaMapIconDungeonLarge_00': 'Loop', 'PaMapIconLabo_00': 'Loop', 'PaMapIconRecycleBox_00': 'Loop',
         'PaMapIconStartPoint_00': 'Loop', 'PaMapIconTargetTreasure_00': 'Loop', 'PaMapIconChallenge_00': 'Loop', 'PaMapIconTargetArmor_00': 'Loop',
         'PaMapIconPlayerDLC_00': 'Loop', 'PaMapIconWarpMarker_00': 'Loop', 'PaMapIconHorse_00': 'HorseLoop',
         # (40 s, started at a frame of its own for each pin so that they do not pulse together: markers.js pinPhase)
         'PaAppMapPinBtn_00': 'LoopRandom', 'PaStaminaGauge_00': 'Loop', 'PaExtraStaminaGauge_00': 'Loop'}


def value_at(keys, frame):
    """Curve value at a frame: steps hold, hermite keys interpolate (a jump is two keys on one frame)."""
    if not keys:
        return None
    if frame <= keys[0][0]:
        return keys[0][1]
    for a, b in zip(keys, keys[1:]):
        if a[0] <= frame < b[0]:
            if len(a) == 2:                      # step curve
                return a[1]
            span = b[0] - a[0]
            s = (frame - a[0]) / span
            h00, h10 = 2 * s ** 3 - 3 * s ** 2 + 1, s ** 3 - 2 * s ** 2 + s
            h01, h11 = -2 * s ** 3 + 3 * s ** 2, s ** 3 - s ** 2
            return h00 * a[1] + h10 * span * a[2] + h01 * b[1] + h11 * span * b[2]
    return keys[-1][1]


def blend_of(m):
    b = m['blend']
    if not b:
        return 'normal'
    if b == ('Add', 'SrcAlpha', 'One'):
        return 'add'
    if b == ('Add', 'DestColor', 'SrcAlpha'):
        return 'light'
    if b == ('Add', 'SrcAlpha', 'SrcInvAlpha'):
        return 'normal'
    # The map pin's darkening pulse (PaAppMapPinBtn_00 P_IconLoop_00): the picture times its alpha taken away from
    # what is under it (web/gl.js 'sub').
    if b == ('ReverseSubtract', 'SrcAlpha', 'One'):
        return 'sub'
    raise ValueError(f'blend {b} of {m["name"]} has no drawing yet')


def export_part(files, part, anims):
    ly = L.Layout(files[f'blyt/{part}.bflyt'])
    by_name = {p['name']: p for p in ly.panes}

    def chain(p):
        while p:
            yield p
            p = by_name.get(p['parent'])

    def reaching(panes):
        """The panes of a chain (innermost first) whose alpha reaches the picture: the picture itself and the parents
        whose alpha reaches their children."""
        return [q for i, q in enumerate(panes) if i == 0 or q['influenced']]

    def placement(panes, ov=None):
        """Centre and size of a picture in the part. Each pane is placed in its parent's space: its translation is
        scaled by its parents' scales, its size by its own and its parents'. The picture's origin setting says which
        point of it sits at its translation (the view cone: its bottom edge). No map icon pane is rotated. ov: pane
        name -> {tx, ty, sx, sy, w, h} from an animation frame."""
        ov = ov or {}
        x = y = 0.0
        sx = sy = 1.0
        for q in reversed(panes):                # root first
            o = ov.get(q['name'], {})
            x += o.get('tx', q['translate'][0]) * sx
            y += o.get('ty', q['translate'][1]) * sy
            sx *= o.get('sx', q['scale'][0])
            sy *= o.get('sy', q['scale'][1])
        pic = panes[0]
        o = ov.get(pic['name'], {})
        w, h = o.get('w', pic['size'][0]) * sx, o.get('h', pic['size'][1]) * sy
        ox, oy = pic['origin'] & 3, (pic['origin'] >> 2) & 3      # 0 centre, 1 left / top, 2 right / bottom
        x += {0: 0, 1: w / 2, 2: -w / 2}[ox]
        y += {0: 0, 1: -h / 2, 2: h / 2}[oy]
        return x, y, w, h

    layers = []
    for p in ly.panes:
        if p['kind'] != 'pic1':
            continue
        panes = list(chain(p))
        if part in PANES and not any(q['name'] in PANES[part] for q in panes):
            continue
        m = ly.materials[p['material']]
        # The picture's own alpha times that of each parent whose alpha reaches its children (layout.py 'influenced');
        # the cone's faint second picture P_Light_01 hangs under P_Light_00, which has it clear: 8/255, not x 0.7843.
        alpha = 1.0
        for q in reaching(panes):
            alpha *= q['alpha'] / 255
        x, y, w, h = placement(panes)
        layer = {
            'name': p['name'], 'tex': m['textures'][0].replace('^', '~'),
            'x': round(x, 2), 'y': round(y, 2), 'w': round(w, 2), 'h': round(h, 2),
            'alpha': round(alpha, 4), 'color': list(m['white']), 'black': list(m['black']), 'blend': blend_of(m),
            # The pane and its parents, innermost first, each with whether the layout shows it: the picture shows
            # when all of them do (animations switch single panes on and off).
            'panes': [q['name'] for q in panes], 'shown': [q['visible'] for q in panes],
        }
        # The whole material, for drawing it as the game's shader does (app/web/gl.js): its textures, how each is
        # wrapped (0 clamp, 1 repeat, 2 mirror, ...), its texture SRTs (translate x, y, rotate, scale x, y), texture
        # coordinate generators ([matrix, source]: 0-2 the pane's UV sets, 4 the pane's base projected at the
        # texture's size), the combiner stages ([colour, alpha] modes), projections, and the pane's UV sets
        # (top-left, top-right, bottom-left, bottom-right).
        layer['mat'] = {'tex': [x.replace('^', '~') for x in m['textures']], 'wrap': [list(w) for w in m['wraps']],
                        'srt': [[round(v, 4) for v in x] for x in m['srts']],
                        'gen': [[x[0], x[1]] for x in m['texgens']], 'tev': [list(x) for x in m['tev']],
                        'proj': [[round(v, 4) for v in x] for x in m.get('projection', [])],
                        'uv': [[round(v, 4) for uv in tc for v in uv] for tc in p.get('texcoords', [])]}
        if m.get('threshold'):
            layer['mat']['thr'] = 1
        if part in CURVES:
            layer['reach'] = [[q['name'], round(q['alpha'] / 255, 4)] for q in reaching(panes)]
        if m.get('shader'):
            # Drawn by the game's own shader, with the parameters the picture's user data gives it (its __CUS_ values,
            # which animations change: CURVES' user channels).
            if m['shader'] not in SHADERS:
                raise ValueError(f'shader {m["shader"]} of {m["name"]} has no drawing yet')
            layer['mat']['shader'] = m['shader']
            layer['user'] = {k: [round(v, 4) for v in vals] for k, vals in p.get('user', {}).items()
                             if k.startswith('__CUS_') and isinstance(vals, list)}
        if len(m['textures']) > 1 and m['tev']:
            color_mode, alpha_mode = m['tev'][0]
            layer['noise'] = {'tex': m['textures'][1].replace('^', '~'),
                              'srt': [round(v, 4) for v in (m['srts'][1] if len(m['srts']) > 1 else (0, 0, 0, 1, 1))],
                              'color': color_mode, 'alpha': alpha_mode}
        layers.append(layer)
    pane_chain = {l['name']: [by_name[n] for n in l['panes']] for l in layers}

    states = {}
    for an in anims:
        a = L.Animation(files[f'anim/{part}_{an}.bflan'])
        frames = []
        for f in range(min(a.frames, STATE_ENDS.get((part, an), a.frames)) + 1):
            # Per pane what this frame sets, then per picture what that changes.
            ov, vis, amul, color, tex, black, tsrt = {}, {}, {}, {}, {}, {}, {}
            for e in a.entries:
                for c in e['curves']:
                    v = value_at(c['keys'], f)
                    n = e['name']
                    if c['tag'] == 'FLPA':
                        key = {0: 'tx', 1: 'ty', 6: 'sx', 7: 'sy', 8: 'w', 9: 'h'}.get(c['target'])
                        if key:
                            ov.setdefault(n, {})[key] = v
                    elif c['tag'] == 'FLVI':
                        vis[n] = bool(v)
                    elif c['tag'] == 'FLVC' and c['target'] == 16:
                        amul[n] = v / 255
                    elif c['tag'] == 'FLMC' and 4 <= c['target'] <= 7:
                        color.setdefault(n, [None] * 4)[c['target'] - 4] = round(v)
                    elif c['tag'] == 'FLMC' and c['target'] <= 3:
                        black.setdefault(n, [None] * 4)[c['target']] = round(v)
                    elif c['tag'] == 'FLTS' and e['kind'] == 'material':
                        tsrt.setdefault(n, {}).setdefault(str(c['index']), [None] * 5)[c['target']] = round(v, 4)
                    elif c['tag'] == 'FLTP':
                        tex[n] = a.textures[int(v)].replace('^', '~')
            changes = {}
            for l in layers:
                chain_ = pane_chain[l['name']]
                ch = {}
                v = {q['name']: vis[q['name']] for q in chain_ if q['name'] in vis}
                if v:
                    ch['vis'] = v
                # A pane-alpha curve replaces that pane's alpha: the layer's alpha changes by new / old.
                m_ = 1.0
                reach = reaching(chain_)
                for q in reach:
                    if q['name'] in amul:
                        m_ *= amul[q['name']] / (q['alpha'] / 255) if q['alpha'] else amul[q['name']]
                if any(q['name'] in amul for q in reach):
                    # A factor where the state leaves the panes that make the picture transparent alone (they keep it
                    # 0 or another state lights them): the pin's In, which fades its whole part, must not set its Sp
                    # beam back to 0 after Sp has lit it (2026-11-30: the beam never showed).
                    if l['alpha'] or not any(q['name'] in amul for q in reach if not q['alpha']):
                        ch['alpha_mul'] = round(m_, 4)
                    else:
                        # The layout starts the picture transparent (a pane at alpha 0 that the In animation fades
                        # up): no factor reaches that, so the frame gives the alpha itself.
                        a_ = 1.0
                        for q in reach:
                            a_ *= amul[q['name']] if q['name'] in amul else q['alpha'] / 255
                        ch['alpha'] = round(a_, 4)
                if l['name'] in color:
                    ch['color'] = color[l['name']]
                if l['name'] in tex:
                    ch['tex'] = tex[l['name']]
                if l['name'] in black:
                    ch['black'] = black[l['name']]
                if l['name'] in tsrt:
                    ch['tsrt'] = tsrt[l['name']]
                if any(q['name'] in ov for q in chain_):
                    x, y, w, h = placement(chain_, ov)
                    for k, val in (('x', x), ('y', y), ('w', w), ('h', h)):
                        if abs(val - l[k]) > 0.005:
                            ch[k] = round(val, 2)
                if ch:
                    changes[l['name']] = ch
            frames.append(changes)
        states[an] = frames

    loop = {'length': 0, 'curves': {}}
    if part in LOOPS:
        a = L.Animation(files[f'anim/{part}_{LOOPS[part]}.bflan'])
        loop['length'] = a.frames
        for e in a.entries:
            for c in e['curves']:
                if c['type'] != 2:
                    continue
                keys = [[round(k[0], 3), round(k[1], 4), round(k[2], 5)] for k in c['keys']]
                if c['tag'] == 'FLVC' and c['target'] == 16:
                    channel, keys = 'alpha', [[k[0], round(k[1] / 255, 5), round(k[2] / 255, 6)] for k in keys]
                elif c['tag'] == 'FLMC' and 4 <= c['target'] <= 7:
                    channel = f'color{c["target"] - 4}'
                elif c['tag'] == 'FLTS' and c['index'] == 1 and e['kind'] == 'material':
                    channel = f'srt{c["target"]}'
                    names = {l['name'] for l in layers}
                    if e['name'] in names:
                        loop['curves'].setdefault(e['name'], {})[f'tsrt1_{c["target"]}'] = keys
                elif c['tag'] == 'FLTS' and e['kind'] == 'material':
                    channel = f'tsrt{c["index"]}_{c["target"]}'
                elif c['tag'] == 'FLMC' and c['target'] <= 3:
                    channel = f'black{c["target"]}'
                elif c['tag'] == 'FLPA' and c['target'] in (6, 7) and e['name'] in by_name:
                    # A pane's scale (the quest icon's beam ring growing each pulse): as a factor of the layout's.
                    channel = 'sx' if c['target'] == 6 else 'sy'
                    base = by_name[e['name']]['scale'][c['target'] - 6] or 1
                    keys = [[k[0], round(k[1] / base, 5), round(k[2] / base, 6)] for k in keys]
                else:
                    continue
                names = {l['name'] for l in layers}
                targets = [e['name']] if e['name'] in names else [l['name'] for l in layers if e['name'] in l['panes']]
                for tname in targets:
                    loop['curves'].setdefault(tname, {})[channel] = keys
    out = {'layers': layers, 'states': states, 'loop': loop}
    if part in CURVES:
        out['curves'] = {an: anim_curves(files, part, an, {l['name']: by_name[l['name']] for l in layers})
                         for an in CURVES[part]}
    if part in PLACED:
        out['at'] = placed_at(files, *PLACED[part])
    if part in LENGTHS:
        out['lengths'] = {an: L.Animation(files[f'anim/{part}_{an}.bflan']).frames for an in LENGTHS[part]}
    return out


def placed_at(files, hud, beside, target):
    """Where a pane of the layout `hud` sits from another pane of it (layout pixels, y up): each one's place from the
    root, its translation scaled by its parents' scales."""
    ly = L.Layout(files[f'blyt/{hud}.bflyt'])
    by_name = {p['name']: p for p in ly.panes}

    def root_xy(name):
        chain = []
        p = by_name[name]
        while p:
            chain.append(p)
            p = by_name.get(p['parent'])
        x = y = 0.0
        sx = sy = 1.0
        for q in reversed(chain):
            x += q['translate'][0] * sx
            y += q['translate'][1] * sy
            sx *= q['scale'][0]
            sy *= q['scale'][1]
        return x, y
    (bx, by), (tx, ty) = root_xy(beside), root_xy(target)
    return [round(tx - bx, 2), round(ty - by, 2)]


def anim_curves(files, part, an, pictures):
    """One animation as curves (CURVES): the user data, colour, visibility, pane alpha and picture place curves of the
    exported pictures (pictures: name -> its pane) and of the panes above them, with their keys as the file has them.
    A picture's place is given as dx / dy, its move from the layout's place (no pane above these pictures moves, nor is
    scaled)."""
    names = set(pictures)
    a = L.Animation(files[f'anim/{part}_{an}.bflan'])
    out = {'length': a.frames, 'layers': {}, 'panes': {}}
    for e in a.entries:
        for c in e['curves']:
            if c['type'] == 1:
                keys = [[round(k[0], 3), k[1]] for k in c['keys']]          # steps: [frame, value]
            else:
                keys = [[round(k[0], 3), round(k[1], 4), round(k[2], 5)] for k in c['keys']]
            if e['kind'] == 'pane' and c['tag'] == 'FLPA' and c['target'] in (0, 1) and e['name'] in names:
                base = pictures[e['name']]['translate'][c['target']]
                out['layers'].setdefault(e['name'], {})['dx' if c['target'] == 0 else 'dy'] = \
                    [[k[0], round(k[1] - base, 4)] + k[2:] for k in keys]
            elif e['kind'] == 'user' and e['name'] in names:
                out['layers'].setdefault(e['name'], {})[f"user:{c['user']}:{c['index']}"] = keys
            elif e['kind'] == 'material' and c['tag'] == 'FLMC' and e['name'] in names:
                channel = f"color{c['target'] - 4}" if c['target'] >= 4 else f"black{c['target']}"
                out['layers'].setdefault(e['name'], {})[channel] = keys
            elif e['kind'] == 'pane' and c['tag'] == 'FLVI':
                out['panes'].setdefault(e['name'], {})['vis'] = keys
            elif e['kind'] == 'pane' and c['tag'] == 'FLVC' and c['target'] == 16:
                out['panes'].setdefault(e['name'], {})['alpha'] = [[k[0], round(k[1] / 255, 5), round(k[2] / 255, 6)]
                                                                   for k in keys]
    return out


def main(out_dir):
    r = t.RomFS()
    files = t.sarc_files(r.read('UI/LayoutArchive/Common.Product.140.Nin_NX_NVN.blarc.zs'))
    parts = {part: export_part(files, part, anims) for part, anims in PARTS.items()}
    with open(os.path.join(out_dir, 'icon_parts.json'), 'w', encoding='utf-8') as f:
        json.dump(parts, f, separators=(',', ':'))
    print(f'{len(parts)} icon parts, {sum(len(p["layers"]) for p in parts.values())} layers')


if __name__ == '__main__':
    main(t.DATA)
