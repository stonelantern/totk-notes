"""Checks app/bwav.py, the reader of the game's sounds (the voice memories' sensor plays the game's own chimes): made-up
files whose samples follow from the format's rule by hand (docs/RESEARCH.md "Voice memories"), what it refuses, and, where
the game's files are on this PC, the three chimes themselves against what was measured of them.

  test_bwav.py     runs every check; exit code 1 if one fails
"""
import array
import io
import struct
import wave

import numpy as np

from testkit import check, done
import bwav


def bwav_file(channels, rate=48000, codec=1, bom=b'\xff\xfe'):
    """A BWAV file: channels, each {'data': bytes, 'count': samples, 'coefs': 16 numbers, 'start': (previous, before)}."""
    head, body = b'BWAV' + bom + struct.pack('<HIHH', 1, 0, 0, len(channels)), b''
    at = 0x10 + 0x4C * len(channels)
    for c in channels:
        prev, before = c.get('start', (0, 0))
        ch = struct.pack('<HHIII', codec, 0, rate, c['count'], c['count'])
        ch += struct.pack('<16h', *(c.get('coefs') or [0] * 16))
        ch += struct.pack('<II', at + len(body), at + len(body))
        ch = ch.ljust(0x44, b'\0') + struct.pack('<Hhh', c['data'][0] if c['data'] else 0, prev, before)
        head += ch.ljust(0x4C, b'\0')
        body += c['data']
    return head + body


def frame(pair, power, steps):
    """One frame of 14 steps (-8 to 7), as its 8 bytes."""
    steps = list(steps) + [0] * (14 - len(steps))
    return bytes([pair << 4 | power] + [(a & 15) << 4 | b & 15 for a, b in zip(steps[::2], steps[1::2])])


# The coefficients are in 1/2048ths. Pair 0 predicts nothing, pair 1 the sample before (c1 = 1), pair 2 the straight line
# through the two before (c1 = 2, c2 = -1), pair 7 half the one before: what comes out is then plain to work out by hand.
COEFS = [0, 0, 2048, 0, 4096, -2048] + [0] * 8 + [1024, 0]


def one(data, count, **more):
    return bwav.read(bwav_file([{'data': data, 'count': count, 'coefs': COEFS, **more}]))[1][0].tolist()


steps = [1, 2, 3, 4, 5, 6, 7, -8, -7, -6, -5, -4, -3, -2]
check('no prediction: each step times the scale', one(frame(0, 3, steps), 14) == [8 * s for s in steps], one(frame(0, 3, steps), 14))
check('the scale is a power of two', one(frame(0, 0, [7]), 1) == [7] and one(frame(0, 12, [7]), 1) == [28672])
got = one(frame(1, 2, [1] * 14) + frame(1, 2, [-1] * 14), 28)
check('from the sample before: up by 4 each, on over the frame, then down', got == [4 * k for k in range(1, 15)] + [56 - 4 * k for k in range(1, 15)], got)
got = one(frame(2, 0, [1] + [0] * 13), 14)
check('a straight line goes on by itself', got == list(range(1, 15)), got)
got = one(frame(2, 0, [0] * 14), 14, start=(30, 20))
check('it starts from the two samples the file gives', got == [40 + 10 * k for k in range(14)], got)
got = one(frame(7, 0, [0] * 14), 4, start=(-7, 0))
# (half of -7 is -3.5, and the reader rounds to the nearest, halves up: (-7168 + 1024) >> 11 = -3; then -1, 0, 0)
check('it rounds as the format does', got == [-3, -1, 0, 0], got)
got = one(frame(1, 12, [7] * 14), 14)
check('it holds at the 16-bit ends: up', got == [28672] + [32767] * 13, got)
got = one(frame(1, 12, [-8] * 14), 14)
check('and down', got == [-32768] * 14, got)
got = one(frame(0, 0, steps) + frame(0, 0, [1, 2, 3])[:3], 17)
check('it stops at the count the file gives, within a frame', got == steps + [1, 2, 3], got)

rate, chans = bwav.read(bwav_file([{'data': struct.pack('<4h', 1, -2, 3, -32768), 'count': 4},
                                   {'data': struct.pack('<4h', 9, 8, 7, 32767), 'count': 4}], rate=32000, codec=0))
check('plain samples, two channels', rate == 32000 and [c.tolist() for c in chans] == [[1, -2, 3, -32768], [9, 8, 7, 32767]], chans)

w = wave.open(io.BytesIO(bwav.wav(bwav_file([{'data': struct.pack('<3h', 1, 2, 3), 'count': 3},
                                             {'data': struct.pack('<3h', -1, -2, -3), 'count': 3}], rate=44100, codec=0))))
check('as WAV: rate, channels, length', (w.getframerate(), w.getnchannels(), w.getsampwidth(), w.getnframes()) == (44100, 2, 2, 3))
check('as WAV: the channels side by side', array.array('h', w.readframes(3)).tolist() == [1, -1, 2, -2, 3, -3])


def refused(b):
    try:
        bwav.read(b)
    except bwav.BadSound:
        return True
    except Exception as e:                      # noqa: BLE001 (any other error would reach the page as a broken request)
        return repr(e)
    return False


good = bwav_file([{'data': frame(0, 0, steps), 'count': 14, 'coefs': COEFS}])
bad = {'something else': b'RIFF' + good[4:], 'nothing': b'', 'cut in its header': good[:0x30],
       'only the start of its sound': good[:-1], 'only the start, plain samples': bwav_file([{'data': b'\0' * 6, 'count': 4}], codec=0), 'big-endian': good[:4] + b'\xfe\xff' + good[6:],
       'no channel': good[:0x0E] + b'\0\0' + good[0x10:], 'a codec not known': bwav_file([{'data': b'\0' * 8, 'count': 1}], codec=2),
       'a pair there is none of': bwav_file([{'data': frame(8, 0, steps), 'count': 14}]),
       'a rate out of all reason': bwav_file([{'data': b'\0' * 8, 'count': 1}], rate=7)}
for name, b in bad.items():
    check(f'refused: {name}', refused(b) is True, refused(b))
check('and the good one is not', refused(good) is False)

# The game's own chimes, where its files are here: their length, their channels and their tones, as measured on 2026-12-22 on
# another decoder's output (Low one tone, Mid and High rising after 0.04 s), told from the samples by the strongest tone of a
# short stretch before the change and of one after it.
try:
    import totkfmt
    romfs = totkfmt.RomFS()
except (OSError, KeyError, ValueError, SystemExit, TypeError) as e:
    romfs = None
    print(f'skip  the game\'s own chimes (no game files here: {type(e).__name__})')
if romfs:
    import voicememories

    def tone(x, rate, at):
        part = x[round(at * rate):round((at + 0.02) * rate)] * np.hanning(round(0.02 * rate))
        return int(np.argmax(np.abs(np.fft.rfft(part, 1 << 16))) * rate / (1 << 16))

    for which, (channels, before, after) in {'low': (2, None, 1025), 'mid': (1, 875, 1160), 'high': (2, 965, 1295)}.items():
        rate, chans = bwav.read(romfs.raw(voicememories.CHIMES[which]))
        x = np.array(chans[0], float)
        got = tone(x, rate, 0.01), tone(x, rate, 0.045)
        # (Low's first 0.03 s is its click, of no one tone)
        check(f'the game\'s chime {which}: a second of it, and its tones', (rate, len(chans)) == (48000, channels) and abs(len(x) / rate - 1) < 0.001
              and (before is None or abs(got[0] - before) <= 15) and abs(got[1] - after) <= 15, (rate, len(chans), len(x), got))

done()
