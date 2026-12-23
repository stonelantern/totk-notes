"""The game's sounds as WAV: its BWAV files (Sound/Resource/*.bwav), read from the player's own game when they are asked
for and never kept or shipped. Only what the app plays: short interface sounds in Nintendo's DSP-ADPCM or plain PCM.

A BWAV file (read off the game's own files, 1.4.3): 'BWAV', a byte-order mark, a version, a CRC, u16 at 0x0C (1: only the
start of the sound, the rest being in Resource/Stream), u16 at 0x0E the channels; then 0x4C bytes a channel from 0x10:
  +0x00 u16 codec (0 PCM16, 1 DSP-ADPCM), +0x04 u32 sample rate, +0x0C u32 samples,
  +0x10 16 x s16 the ADPCM coefficients, +0x34 u32 where its data starts, +0x44 u16 predictor and scale at the start,
  +0x46 and +0x48 s16 the two samples before the start.
DSP-ADPCM: frames of 8 bytes for 14 samples. The first byte holds the scale's power (low half) and which pair of
coefficients predicts (high half); each half byte after it is a signed step:
  sample = (step x 2^scale x 2048 + 1024 + c1 x previous + c2 x the one before) >> 11, held within 16 bits.
"""
import array
import struct
import sys

HEADER, CHANNEL = 0x10, 0x4C
PCM16, DSP = 0, 1
FRAME_BYTES, FRAME_SAMPLES = 8, 14


class BadSound(ValueError):
    """Not a BWAV file this reader takes (what is wrong with it)."""


def _dsp(data, count, coefs, prev, before):
    """count samples from the DSP-ADPCM data."""
    out = array.array('h')
    for at in range(0, len(data), FRAME_BYTES):
        head = data[at]
        scale, pair = 1 << (head & 15), head >> 4
        if pair > 7:
            raise BadSound(f'a frame names coefficient pair {pair}')
        c1, c2 = coefs[2 * pair], coefs[2 * pair + 1]
        for i in range(FRAME_SAMPLES):
            if len(out) == count:
                return out
            k = at + 1 + i // 2
            if k >= len(data):
                break
            step = data[k] & 15 if i & 1 else data[k] >> 4
            if step > 7:
                step -= 16
            s = (step * scale * 2048 + 1024 + c1 * prev + c2 * before) >> 11
            s = max(-32768, min(32767, s))
            prev, before = s, prev
            out.append(s)
    if len(out) < count:
        raise BadSound(f'{len(out)} samples of {count}')
    return out


def read(b):
    """(sample rate, [a channel's samples (array 'h'), ...]) of a BWAV file's bytes."""
    if len(b) < HEADER + CHANNEL or b[:4] != b'BWAV':
        raise BadSound('not a BWAV file')
    if b[4:6] != b'\xff\xfe':
        raise BadSound('not little-endian')
    n = struct.unpack_from('<H', b, 0x0E)[0]
    if not 1 <= n <= 8 or len(b) < HEADER + n * CHANNEL:
        raise BadSound(f'{n} channels')
    rate, out = None, []
    for i in range(n):
        at = HEADER + i * CHANNEL
        codec = struct.unpack_from('<H', b, at)[0]
        r, count = struct.unpack_from('<I', b, at + 4)[0], struct.unpack_from('<I', b, at + 0x0C)[0]
        start = struct.unpack_from('<I', b, at + 0x34)[0]
        if rate not in (None, r) or not 1000 <= r <= 192000:
            raise BadSound(f'sample rate {r}')
        rate = r
        size = 2 * count if codec == PCM16 else (count // FRAME_SAMPLES) * FRAME_BYTES + \
            ((count % FRAME_SAMPLES + 1) // 2 + 1 if count % FRAME_SAMPLES else 0)
        if start + size > len(b):
            raise BadSound('the file ends before its sound does (only its start is in it?)')
        data = b[start:start + size]
        if codec == PCM16:
            ch = array.array('h', data)
            if sys.byteorder == 'big':
                ch.byteswap()
        elif codec == DSP:
            coefs = struct.unpack_from('<16h', b, at + 0x10)
            _, prev, before = struct.unpack_from('<H2h', b, at + 0x44)
            ch = _dsp(data, count, coefs, prev, before)
        else:
            raise BadSound(f'codec {codec}')
        if out and len(ch) != len(out[0]):
            raise BadSound('channels of different lengths')
        out.append(ch)
    return rate, out


def wav(b):
    """A BWAV file's bytes as a WAV file's (16-bit PCM), which the page can play."""
    rate, chans = read(b)
    n = len(chans)
    pcm = array.array('h', bytes(2 * n * len(chans[0])))
    for i, ch in enumerate(chans):
        pcm[i::n] = ch
    if sys.byteorder == 'big':
        pcm.byteswap()
    data = pcm.tobytes()
    return (b'RIFF' + struct.pack('<I', 36 + len(data)) + b'WAVEfmt ' +
            struct.pack('<IHHIIHH', 16, 1, n, rate, 2 * n * rate, 2 * n, 16) + b'data' + struct.pack('<I', len(data)) + data)
