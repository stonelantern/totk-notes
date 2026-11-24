"""The numbers behind the on-foot route's constants (web/route.js FOOT), computed from two logs of onfoot_log.py (docs/RESEARCH.md
"The on-foot route's numbers"). Link's position and the game's live stamina were logged at about 54 readings a second
while the player ran, dashed, climbed, swam, glided and fell; each figure is the median of half-second windows picked by
what Link was doing (level, stamina falling or rising at a rate, position changing so fast), not by the player's markers.

  onfoot_stats.py LOG_A.jsonl LOG_B.jsonl [LOG_SWIM.jsonl]
      LOG_A: run, dash, rest and glide; LOG_B: climb, uphill and fall; LOG_SWIM: a plain swim in still water with no armor
      that speeds swimming. (The Zora helm was on in A and B: their swims were faster, and are shown only for that.)
"""
import json
import math
import statistics as st
import sys


def load(path, offset=0.0):
    rows = []
    for line in open(path):
        r = json.loads(line)
        r['t'] += offset
        rows.append(r)
    return [r for r in rows if r['ev'] == 's' and r['p'] and r['st'][1] is not None and abs(r['p'][1]) < 5000]


def windows(s, width=0.5):
    out, i = [], 0
    while i < len(s):
        j = i
        while j < len(s) and s[j]['t'] - s[i]['t'] < width:
            j += 1
        if j >= len(s):
            break
        a, b = s[i], s[j]
        dt = b['t'] - a['t']
        dx, dy, dz = (b['p'][k] - a['p'][k] for k in range(3))
        out.append({'t': a['t'], 'h': math.hypot(dx, dz) / dt, 'v': dy / dt, 'ds': (b['st'][1] - a['st'][1]) / dt,
                    's0': a['st'][1], 's1': b['st'][1], 'dy': dy})
        i = j
    return out


def show(name, xs, unit=''):
    xs = sorted(xs)
    if len(xs) < 3:
        print(f'{name}: only {len(xs)} windows')
        return
    print(f'{name}: n={len(xs)} median {st.median(xs):.2f} mean {st.mean(xs):.2f} '
          f'p10 {xs[len(xs) // 10]:.2f} p90 {xs[(len(xs) * 9) // 10]:.2f} {unit}')


def still_swim(label, w_list):
    """Swimming in still water: the height does not change at all (the surface), stamina falls about 30 a second."""
    sw = [w for w in w_list if abs(w['dy']) < 0.001 and -35 < w['ds'] < -25 and w['h'] > 1.0]
    print(f'swim in still water, {label}:')
    show('  speed', [w['h'] for w in sw], 'm/s')
    show('  drain', [w['ds'] for w in sw], '/s')


def main(path_a, path_b, path_swim=None):
    a = windows(load(path_a))
    level = lambda w: abs(w['v']) < 0.4
    print('== log A')
    dash = [w for w in a if level(w) and -350 < w['ds'] < -250 and w['h'] > 6.5]
    show('dash speed', [w['h'] for w in dash], 'm/s')
    show('dash drain', [w['ds'] for w in dash], '/s')
    show('run speed (level, stamina full)', [w['h'] for w in a if level(w) and w['s0'] == 3000 and w['s1'] == 3000 and w['h'] > 4.5], 'm/s')
    rising = [w for w in a if 300 < w['s0'] < 2800 and 300 < w['s1'] < 2800 and w['ds'] > 100]
    show('regeneration standing', [w['ds'] for w in rising if w['h'] < 0.3], '/s')
    show('regeneration running', [w['ds'] for w in rising if 4.5 < w['h'] < 6.5 and level(w)], '/s')
    slow = [w for w in a if -60 < w['ds'] < -15]
    glide = [w for w in slow if -4 < w['v'] < -2.5]
    show('glide drain', [w['ds'] for w in glide], '/s')
    show('glide forward', [w['h'] for w in glide], 'm/s')
    show('glide descent', [w['v'] for w in glide], 'm/s')

    b_rows = load(path_b)
    b = windows(b_rows)
    print('== log B')
    # The climb: no sideways movement, rising 0.3 to 1 m/s, stamina falling steadily (15 to 35 a second: a dash up a
    # wall or a jump is far faster, and a refill is rising).
    climb = [w for w in b if w['h'] < 0.4 and 0.3 < w['v'] < 1.0 and -35 < w['ds'] < -15]
    show('climb speed', [w['v'] for w in climb], 'm/s')
    show('climb drain', [w['ds'] for w in climb], '/s')
    metres, spent = sum(w['dy'] for w in climb), -sum(w['ds'] * 0.5 for w in climb)
    if metres > 0 and spent > 0:
        print(f'climb: {metres:.1f} m for {spent:.0f} stamina = {spent / metres:.1f} per metre, {1000 / (spent / metres):.1f} m a wheel')
    still_swim('log B, Zora helm on (the speed is not the plain one)', b)
    still_swim('log A, Zora helm on', a)
    bins = {}
    for w in b:
        if w['ds'] >= -5 and w['h'] > 1.0 and w['s0'] >= 2990:
            bins.setdefault(round(w['v'] / w['h'] * 5) / 5, []).append(math.hypot(w['h'], w['v']))
    print('running uphill, 3D speed by rise over run (stamina not spent):')
    flat = 5.54
    num = den = 0.0
    for k in sorted(bins):
        xs = bins[k]
        print(f'  slope {k:+.1f}: n={len(xs)} median {st.median(xs):.2f} m/s')
        if k > 0:
            n, y = len(xs), flat / st.median(xs) - 1
            num += n * k * y
            den += n * k * k
    print(f'uphillSlow, weighted least squares of (flat speed / speed - 1) = k * slope: {num / den:.3f}')
    ff = [w for w in b if w['v'] < -8 and w['ds'] > -10]
    print('windows in free fall (v below -8 m/s):', len(ff))
    if path_swim:
        print('== plain swim log (no armor that speeds swimming): the numbers the route uses')
        still_swim('plain', windows(load(path_swim), 1.0))


if __name__ == '__main__':
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    main(*sys.argv[1:])
