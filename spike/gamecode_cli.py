"""Makes and checks the signatures of the game's globals (live_sigs.json, which app/gamecode.py ships and reads):

  gamecode_cli.py make      signatures for livegame.Live's globals, from the running game (the build they were found in)
  gamecode_cli.py locate    the globals in the running game's code, from live_sigs.json
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'app'))
from gamecode import SIGS, MAX_WORDS, _imm_reg_masks, _search, sites, text_of, locate     # noqa: E402


def make_sig(ins, i, k):
    """The shortest masked stretch of code around an ADRP (i) + ADD (k) that occurs once in ins, or None."""
    lo, hi = i - 2, k + 3
    while hi - lo <= MAX_WORDS:
        masks = _imm_reg_masks(ins, lo, hi)
        words = ins[lo:hi] & masks
        if len(_search(ins, words, masks)) == 1:
            return {'words': [int(x) for x in words], 'masks': [int(x) for x in masks], 'adrp': i - lo, 'add': k - lo}
        lo, hi = lo - 2, hi + 2
    return None


def make(ins, globals_, per=4):
    """{global offset (hex): [signature]} for each global, up to `per` sites each."""
    out = {}
    for g in globals_:
        sigs = []
        for i, k in sites(ins, g):
            s = make_sig(ins, i, k)
            if s:
                sigs.append(s)
            if len(sigs) >= per:
                break
        out[f'{g:#x}'] = sigs
    return out

if __name__ == '__main__':
    import memprobe as mp
    proc = mp.Proc(mp.find_pid())
    ins = text_of(proc, mp.MAIN_BASE)
    if sys.argv[1:] == ['make']:
        import server
        import livegame  # noqa: E402
        gl = sorted({off for off, _ in livegame.Live.CHAINS} | {off for off, _ in livegame.Live.MATRIX}
                    | {livegame.Live.CAMERA[0]} | {off for off, _ in livegame.Live.SHRINE}
                    | {livegame.Live.TRACKED[0]})
        sigs = make(ins, gl)
        for g, s in sigs.items():
            print(g, len(s), 'signatures', [len(x['words']) for x in s])
        with open(SIGS, 'w') as f:
            json.dump(sigs, f)
    elif sys.argv[1:] == ['locate']:
        with open(SIGS) as f:
            sigs = json.load(f)
        for g, at in locate(ins, sigs).items():
            print(hex(g), '->', hex(at), 'same' if g == at else 'MOVED')
    else:
        sys.exit(__doc__)
