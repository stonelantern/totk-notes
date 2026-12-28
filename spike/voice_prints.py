"""Makes app/voice_prints.json: each memory's print (how loud its English recording is, ten times a second) and the code of its
text (app/voicematch.py says what the two are). Neither the sound nor the text goes into it, nor into the repository.

  python spike/voice_prints.py READINGS.json

READINGS.json: {memory: {"levels": [the level (root mean square) of each 0.02 s, read at 8 kHz as the page reads a file
(web/voicemedia.js), from its first word to its last], "text": its text, or [texts], any of which is right}}. What is not in it, a memory
or one of the two, stays as it is in the file.

Anything else that sounds in a recording goes into the print: two of the first 240, Rauru 1 and Kohga 1, began with half a second of an
effect that recording has between two narrators, and a clean sound of them was told to be damaged. A second recording showed it
(2026-12-28): the two were made anew from the first word on, and all others are the same in both."""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'app'))
import numpy as np  # noqa: E402

import voicematch  # noqa: E402
import voicememories  # noqa: E402

ABOUT = ('Each voice memory\'s print (how loud its English recording is, ten times a second, in 16 steps of 3 decibels: it tells '
         'which memory a sound is, and nothing can be heard in it) and one code of its whole text (it tells whether a text is right, '
         'and nothing can be read out of it). Made by spike/voice_prints.py; read by app/voicematch.py.')


def main(path):
    with open(path, encoding='utf-8') as f:
        read = json.load(f)
    with open(voicematch.PRINTS, encoding='utf-8') as f:
        rows, had = [], {voicememories.ident(who, no): (loud, code) for who, no, loud, code in json.load(f)['memories']}
    for m in voicememories.Memories().load().all:
        got, (loud, code) = read.get(m['id'], {}), had.get(m['id'], (None, None))
        if 'levels' in got:
            levels = np.clip(np.round(-40 * np.log10(np.maximum(got['levels'], 1e-7))), 0, 255).astype(np.uint8).tobytes()
            loud = ''.join(f'{int(x):x}' for x in voicematch.printed(levels))
        if 'text' in got:
            texts = got['text'] if isinstance(got['text'], list) else [got['text']]
            code = ' '.join(voicematch.code(m['id'], t) for t in texts)
        if loud is None or code is None:
            sys.exit(f"{m['id']}: neither read nor in the file")
        rows.append(json.dumps([m['who'], m['no'], loud, code]))
    with open(voicematch.PRINTS, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{"about": ' + json.dumps(ABOUT) + ',\n "memories": [\n' + ',\n'.join(rows) + ']}\n')
    print(f'{len(rows)} memories, {os.path.getsize(voicematch.PRINTS):,} bytes')


if __name__ == '__main__':
    main(sys.argv[1])
