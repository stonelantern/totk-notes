"""The Adventure Log and the Character Profiles, from the game's files, into cache/adventure.json (and the profiles'
pictures into cache/profiles/):

  quests     the Challenge table (RSDB/Challenge): each quest's name and steps (ChallengeMsg/Info_<quest>), its
             category (Main: Main Quests, ImportantMini: Side Adventures, Sub: Shrine Quests, none: Side Quests,
             named by LayoutMsg/Challenge_00 Category_0000..0003), the log's order (SortIndex) and where each step
             points on the map (its DestinationPoint: a position, or an actor with its AlternativePos). Its progress
             in the save is the Enum Step_<quest>: NotReady, Ready, the steps, Complete. Quests without a description
             (the minigames) are not in the log and are left out.
  profiles   ActorMsg/CharaDirectory: each character's name and the versions of its profile (Normal, Sage, ...:
             each an alias, a caption, a picture, UI/Tex/CharaDirectory/<actor>[_<version>]_Picture, and the list's
             banner of it, ..._Icon). Whether a
             profile is registered is a Bool member of the struct whose members are the characters (REGISTERED; its
             twin NEW marks the ones not looked at yet), in the order the game lists them.

  adventure.py     writes cache/adventure.json and cache/profiles/
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import totkfmt as t   # noqa: E402

OUT = t.DATA
CATEGORY = {'Main': 0, 'ImportantMini': 1, 'Sub': 2, None: 3}
# The structs (by hash; the game's names for them are not in its files) whose Bool members, keyed by the
# characters' actor names, are the profiles registered and the ones still marked new.
REGISTERED = 3615423166
NEW = 2079177473


def _name(row_id):
    return row_id.split('/')[-1].split('.')[0]


def _dests(step):
    """Every place a step points to: [{'pos', 'off'}]. A step can point to several at once (Regional Phenomena: the
    four regions), each with a BlackOutFlag, the Bool or BoolExp that takes it off the map once it holds (that region's
    sage is done). Only the first was kept before, so that quest always pointed at Eldin, whatever was done (found
    2026-11-09 on the user's save "Gerudo and goron mixed")."""
    out = []
    for d in step['DestinationPoint']:
        p = d.get('Pos') or d.get('AlternativePos')
        if p:
            out.append({'pos': [round(p['X'], 1), round(p['Y'], 1), round(p['Z'], 1)], 'off': d.get('BlackOutFlag') or ''})
    return out


def quests(r, mals, gdl):
    cat_names = t.msbt(mals['LayoutMsg/Challenge_00.msbt'])
    enums = {e['Hash']: e.get('RawValues') for e in gdl['Enum']}
    out = []
    for row in t.byml(r.read('RSDB/Challenge.Product.143.rstbl.byml.zs')):
        name = _name(row['__RowId'])
        info = mals.get(f'ChallengeMsg/Info_{name}.msbt')
        if not info:
            continue
        msg = t.msbt(info)
        cat = CATEGORY.get(row.get('Category'), 3)
        steps, shown = [], ''
        for s in row['Steps']:
            # A step without a text of its own (most are marked IsNotChangeAdventureLog) leaves the log as it was: it
            # keeps the text of the step before it.
            shown = msg.get(s['Name'], '') or shown
            dests = _dests(s)
            steps.append({'name': s['Name'], 'text': shown, 'dest': dests[0]['pos'] if dests else None, 'dests': dests})
        # A quest's opening steps without a text (the scene that shows where to go: EventLightSpot, 8 steps in 4 quests)
        # take the first text that follows; "Ready" (not taken on yet) stays empty.
        for k in range(len(steps) - 2, 0, -1):
            if not steps[k]['text']:
                steps[k]['text'] = steps[k + 1]['text']
        out.append({'id': name, 'name': msg.get('Name', name).strip(), 'cat': cat,
                    'cat_name': cat_names.get(f'Category_{cat:04}', ''), 'sort': row.get('SortIndex', 99999),
                    'steps': steps, 'complete': msg.get('Complete', ''),
                    'values': enums.get(t.murmur3_32(f'Step_{name}')) or []})
    out.sort(key=lambda q: (q['cat'], q['sort']))
    return out


def blackout_programs(quest_list, profile_list, gdl):
    """The BoolExp programs behind the destinations' BlackOutFlags and the profiles' version flags (those that are not
    plain Bools), for the server."""
    import tilerules
    flags = {d['off'] for q in quest_list for s in q['steps'] for d in s['dests'] if d['off']}
    flags |= {s['flag'] for p in profile_list for s in p['switch'] if s['flag']}
    return tilerules.boolexp_programs(gdl, sorted(flags))


def _struct(gdl, h, what):
    """The game data list's Struct of hash h; a KeyError that says which one is missing (a bare next() raised an
    error with no message, which the setup page showed as nothing: audit 2026-11-17)."""
    for s in gdl['Struct']:
        if s['Hash'] == h:
            return s
    raise KeyError(f'the game data list has no Struct {h:#010x} ({what})')


def profiles(r, mals, gdl):
    import tiles
    msg = t.msbt(mals['ActorMsg/CharaDirectory.msbt'])
    bases = [k[:-5] for k in msg if k.endswith('_Name')]
    by_hash = {t.murmur3_32(b): b for b in bases}
    struct = _struct(gdl, REGISTERED, 'the profiles registered')
    new = {m['Hash']: m['Value'] for m in _struct(gdl, NEW, 'the profiles marked new')['DefaultValue']}
    pictures = {p.split('/')[-1].split('.')[0] for p in r.find('UI/Tex/CharaDirectory/')}
    os.makedirs(os.path.join(OUT, 'profiles'), exist_ok=True)
    out = []
    for m in struct['DefaultValue']:
        base = by_hash.get(m['Hash'])
        if not base:
            continue
        versions = []
        # Its versions' keys (<actor>_<version>_Alias), not another character's whose actor name begins with this
        # one (Robbie, Npc_AncientDoctor_Hateno, after Purah, Npc_AncientDoctor).
        others = [b for b in bases if b != base and b.startswith(base + '_')]
        keys = sorted({k[len(base) + 1:-6] for k in msg if k.startswith(base + '_') and k.endswith('_Alias')
                       and not any(k.startswith(o + '_') for o in others)})
        for v in keys or ['']:
            key = f'{base}_{v}' if v else base

            def texture(kind):
                name = next((f'{k}_{kind}' for k in (key, base) if f'{k}_{kind}' in pictures), None)
                if name and not os.path.exists(os.path.join(OUT, 'profiles', name + '.png')):
                    data = r.read(f'UI/Tex/CharaDirectory/{name}.bntx.zs')
                    for _, fmt, w, h, mip0, bhl, compsel in tiles.bntx_textures(data)[:1]:
                        px = tiles.decode_texture(data, fmt, w, h, mip0, bhl)
                        px = px and tiles.apply_compsel(px, compsel)
                        if px is not None:
                            tiles.write_png(os.path.join(OUT, 'profiles', name + '.png'), w, h, px, alpha=True)
                return name
            versions.append({'key': v, 'alias': msg.get(f'{key}_Alias', ''), 'caption': msg.get(f'{key}_Caption', ''),
                             'picture': texture('Picture'), 'icon': texture('Icon')})
        # A character without a name of its own (one shown by its alias only) goes by its first alias.
        name = msg.get(f'{base}_Name', '').strip() or next((v['alias'] for v in versions if v['alias']), base)
        out.append({'actor': base, 'name': name, 'versions': versions,
                    'registered': m['Value'], 'new': new.get(m['Hash'])})
    # Which version the game shows, and the list's order: the game's own table (Bootup.pack,
    # UI/CharaDirectoryParamTable): a character's SwitchParam is tried in order, and the first entry whose Flag holds (a
    # Bool or BoolExp; none = always) names the version (Tulin: Sage once SageOfWind_IsCompleted_Exp, else Normal).
    # Every version was listed before, one under the other, some with the same name and picture (found 2026-11-09).
    files = t.sarc_files(r.read('Pack/Bootup.Nin_NX_NVN.pack.zs'))
    table = t.byml(files['UI/CharaDirectoryParamTable/Default.game__ui__CharaDirectoryParamTable.bgyml'])['ParamTable']
    order = {_name(row['Name']): i for i, row in enumerate(table)}
    for p in out:
        row = table[order[p['actor']]] if p['actor'] in order else {}
        p['switch'] = [{'flag': s.get('Flag') or '', 'key': s['Key']} for s in row.get('SwitchParam', [])]
    out.sort(key=lambda p: order.get(p['actor'], len(order)))
    return out


def main():
    import pickle
    r = t.RomFS()
    mals = t.sarc_files(r.read('Mals/USen.Product.142.sarc.zs'))
    with open(os.path.join(t.WORK, 'gdl.pkl'), 'rb') as f:
        gdl = pickle.load(f)
    data = {'quests': quests(r, mals, gdl), 'profiles': profiles(r, mals, gdl)}
    data['exp'] = blackout_programs(data['quests'], data['profiles'], gdl)
    with open(os.path.join(OUT, 'adventure.json'), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
    print(len(data['quests']), 'quests,', len(data['profiles']), 'profiles')


if __name__ == '__main__':
    main()
