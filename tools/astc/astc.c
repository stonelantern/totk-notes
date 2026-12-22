// ASTC LDR decoder and Tegra block-linear unswizzle for the map tiles (BNTX, ASTC 8x8 / 12x12 sRGB), and the closest
// maps without the squares their compression leaves (astc_decode_clean).
// Follows the Khronos ASTC specification (Data Format Specification, chapter 23); bit-exact with ARM's astcenc
// 5.7 (-ds / -dl) on the map tiles. HDR endpoint modes and
// malformed blocks decode to magenta, as the specification's error color.
// Build (from the project folder; the app loads app/astc.dll): clang -O2 -shared -o app/astc.dll tools/astc/astc.c
#include <emmintrin.h>
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define EXPORT __declspec(dllexport)

// n bits (16 at most) of a 16-byte block from bit `start`, the lowest first.
static inline uint32_t bits(const uint8_t *b, int start, int n) {
    uint64_t v[2];
    memcpy(v, b, 16);
    uint64_t at = v[start >> 6] >> (start & 63);
    if ((start & 63) + n > 64) at |= v[1] << (64 - (start & 63));
    return (uint32_t)at & ((1u << n) - 1);
}

// ---- integer sequence encoding

typedef struct { int trits, quints, bits; } Range;

// The 21 quantization ranges in order, with their maximum value: 1 2 3 4 5 7 9 11 15 19 23 31 39 47 63 79 95 127
// 159 191 255.
static const Range RANGES[21] = {
    {0, 0, 1}, {1, 0, 0}, {0, 0, 2}, {0, 1, 0}, {1, 0, 1}, {0, 0, 3}, {0, 1, 1}, {1, 0, 2}, {0, 0, 4}, {0, 1, 2},
    {1, 0, 3}, {0, 0, 5}, {0, 1, 3}, {1, 0, 4}, {0, 0, 6}, {0, 1, 4}, {1, 0, 5}, {0, 0, 7}, {0, 1, 5}, {1, 0, 6},
    {0, 0, 8},
};

static int level_count(int range) {
    return (RANGES[range].trits ? 3 : RANGES[range].quints ? 5 : 1) << RANGES[range].bits;
}

static int ise_bits(int range, int n) {
    const Range *r = &RANGES[range];
    int b = n * r->bits;
    if (r->trits) b += (8 * n + 4) / 5;
    if (r->quints) b += (7 * n + 2) / 3;
    return b;
}

static void decode_trits(uint32_t T, int t[5]) {
    uint32_t C;
    if (((T >> 2) & 7) == 7) {
        C = (((T >> 5) & 7) << 2) | (T & 3);
        t[4] = t[3] = 2;
    } else {
        C = T & 0x1F;
        if (((T >> 5) & 3) == 3) { t[4] = 2; t[3] = (T >> 7) & 1; }
        else { t[4] = (T >> 7) & 1; t[3] = (T >> 5) & 3; }
    }
    if ((C & 3) == 3) {
        t[2] = 2; t[1] = (C >> 4) & 1;
        t[0] = (((C >> 3) & 1) << 1) | (((C >> 2) & 1) & ~((C >> 3) & 1));
    } else if (((C >> 2) & 3) == 3) {
        t[2] = 2; t[1] = 2; t[0] = C & 3;
    } else {
        t[2] = (C >> 4) & 1; t[1] = (C >> 2) & 3;
        t[0] = (((C >> 1) & 1) << 1) | ((C & 1) & ~((C >> 1) & 1));
    }
}

static void decode_quints(uint32_t Q, int q[3]) {
    if (((Q >> 1) & 3) == 3 && ((Q >> 5) & 3) == 0) {       // the third value carries the bits, the others are 4
        q[0] = q[1] = 4;
        int q0b = Q & 1;
        q[2] = (q0b << 2) | ((((Q >> 4) & 1) & ~q0b & 1) << 1) | (((Q >> 3) & 1) & ~q0b & 1);
        return;
    }
    uint32_t C;
    if (((Q >> 1) & 3) == 3) {
        q[2] = 4;
        C = (((Q >> 3) & 3) << 3) | ((~(Q >> 5) & 3) << 1) | (Q & 1);
    } else {
        q[2] = (Q >> 5) & 3;
        C = Q & 0x1F;
    }
    if ((C & 7) == 5) { q[1] = 4; q[0] = (C >> 3) & 3; }
    else { q[1] = (C >> 3) & 3; q[0] = C & 7; }
}

// Bits of a sequence: those past its end read as zero (a last group of trits or quints shorter than 5 or 3 values is
// padded with zeros, not with whatever follows it in the block).
static inline uint32_t bits_to(const uint8_t *b, int start, int n, int end) {
    return start >= end ? 0 : bits(b, start, start + n > end ? end - start : n);
}
#define bits(b, start, n) bits_to(b, start, n, end)

// Decodes n values of a range starting at bit `start` of `b`. out[i] = (trit or quint) << bits | low bits, and
// low[i] the low bits alone, which unquantization needs separately.
static void ise_decode(const uint8_t *b, int start, int range, int n, int *val, int *low, int *tq) {
    const Range *r = &RANGES[range];
    int nb = r->bits, pos = start, end = start + ise_bits(range, n);
    if (r->trits) {
        for (int i = 0; i < n; i += 5) {
            int m[5] = {0}, t[5];
            uint32_t T = 0;
            static const int tbits[5] = {2, 2, 1, 2, 1}, tshift[5] = {0, 2, 4, 5, 7};
            for (int j = 0; j < 5; j++) {
                m[j] = bits(b, pos, nb); pos += nb;
                T |= bits(b, pos, tbits[j]) << tshift[j]; pos += tbits[j];
            }
            decode_trits(T, t);
            for (int j = 0; j < 5 && i + j < n; j++) {
                val[i + j] = (t[j] << nb) | m[j]; low[i + j] = m[j]; tq[i + j] = t[j];
            }
        }
    } else if (r->quints) {
        for (int i = 0; i < n; i += 3) {
            int m[3] = {0}, q[3];
            uint32_t Q = 0;
            static const int qbits[3] = {3, 2, 2}, qshift[3] = {0, 3, 5};
            for (int j = 0; j < 3; j++) {
                m[j] = bits(b, pos, nb); pos += nb;
                Q |= bits(b, pos, qbits[j]) << qshift[j]; pos += qbits[j];
            }
            decode_quints(Q, q);
            for (int j = 0; j < 3 && i + j < n; j++) {
                val[i + j] = (q[j] << nb) | m[j]; low[i + j] = m[j]; tq[i + j] = q[j];
            }
        }
    } else {
        for (int i = 0; i < n; i++) {
            val[i] = low[i] = bits(b, pos, nb); tq[i] = 0; pos += nb;
        }
    }
}
#undef bits

// ---- unquantization

static int replicate(int v, int from, int to) {
    int out = 0, have = 0;
    while (have < to) {
        int take = to - have < from ? to - have : from;
        out = (out << take) | (v >> (from - take));
        have += take;
    }
    return out;
}

static int unq_color(int range, int low, int tq) {
    const Range *r = &RANGES[range];
    int nb = r->bits;
    if (!r->trits && !r->quints) return replicate(low, nb, 8);
    int A = (low & 1) ? 0x1FF : 0, B = 0, C = 0;
    int b = (low >> 1) & 1, c = (low >> 2) & 1, d = (low >> 3) & 1, e = (low >> 4) & 1, f = (low >> 5) & 1;
    if (r->trits) {
        switch (nb) {
        case 1: C = 204; break;
        case 2: C = 93; B = (b << 8) | (b << 4) | (b << 2) | (b << 1); break;
        case 3: C = 44; B = (c << 8) | (b << 7) | (c << 3) | (b << 2) | (c << 1) | b; break;
        case 4: C = 22; B = (d << 8) | (c << 7) | (b << 6) | (d << 2) | (c << 1) | b; break;
        case 5: C = 11; B = (e << 8) | (d << 7) | (c << 6) | (b << 5) | (e << 1) | d; break;
        case 6: C = 5; B = (f << 8) | (e << 7) | (d << 6) | (c << 5) | (b << 4) | f; break;
        }
    } else {
        switch (nb) {
        case 1: C = 113; break;
        case 2: C = 54; B = (b << 8) | (b << 3) | (b << 2); break;
        case 3: C = 26; B = (c << 8) | (b << 7) | (c << 2) | (b << 1) | c; break;
        case 4: C = 13; B = (d << 8) | (c << 7) | (b << 6) | (d << 1) | c; break;
        case 5: C = 6; B = (e << 8) | (d << 7) | (c << 6) | (b << 5) | e; break;
        }
    }
    int T = tq * C + B;
    T ^= A;
    return (A & 0x80) | (T >> 2);
}

static int unq_weight(int range, int low, int tq) {
    const Range *r = &RANGES[range];
    int nb = r->bits, w;
    if (!r->trits && !r->quints) {
        w = replicate(low, nb, 6);
    } else if (nb == 0) {
        static const int t0[3] = {0, 32, 63}, q0[5] = {0, 16, 32, 47, 63};
        w = r->trits ? t0[tq] : q0[tq];
    } else {
        int A = (low & 1) ? 0x7F : 0, B = 0, C = 0;
        int b = (low >> 1) & 1, c = (low >> 2) & 1;
        if (r->trits) {
            if (nb == 1) C = 50;
            else if (nb == 2) { C = 23; B = (b << 6) | (b << 2) | b; }
            else { C = 11; B = (c << 6) | (b << 5) | (c << 1) | b; }
        } else {
            if (nb == 1) C = 28;
            else { C = 13; B = (b << 6) | (b << 1); }
        }
        int T = tq * C + B;
        T ^= A;
        w = (A & 0x20) | (T >> 2);
    }
    return w > 32 ? w + 1 : w;
}

// ---- endpoints

static inline int clamp255(int v) { return v < 0 ? 0 : v > 255 ? 255 : v; }

static void bit_transfer_signed(int *a, int *b) {
    *b >>= 1;
    *b |= *a & 0x80;
    *a >>= 1;
    *a &= 0x3F;
    if (*a & 0x20) *a -= 0x40;
}

static void blue_contract(int e[4], int r, int g, int b, int a) {
    e[0] = (r + b) >> 1; e[1] = (g + b) >> 1; e[2] = b; e[3] = a;
}

static void set4(int e[4], int r, int g, int b, int a) {
    e[0] = clamp255(r); e[1] = clamp255(g); e[2] = clamp255(b); e[3] = clamp255(a);
}

// Returns 0 for an HDR mode (the caller writes the error color), 2 where the values say to swap the ends, else 1.
static int decode_endpoints(int cem, const int *v, int e0[4], int e1[4]) {
    int a, b, c, d, f, g, h, i;
    switch (cem) {
    case 0: set4(e0, v[0], v[0], v[0], 255); set4(e1, v[1], v[1], v[1], 255); return 1;
    case 1: {
        int l0 = (v[0] >> 2) | (v[1] & 0xC0), l1 = l0 + (v[1] & 0x3F);
        set4(e0, l0, l0, l0, 255); set4(e1, l1, l1, l1, 255); return 1;
    }
    case 4: set4(e0, v[0], v[0], v[0], v[2]); set4(e1, v[1], v[1], v[1], v[3]); return 1;
    case 5:
        a = v[1]; b = v[0]; bit_transfer_signed(&a, &b);
        c = v[3]; d = v[2]; bit_transfer_signed(&c, &d);
        set4(e0, b, b, b, d); set4(e1, b + a, b + a, b + a, d + c); return 1;
    case 6:
        set4(e0, (v[0] * v[3]) >> 8, (v[1] * v[3]) >> 8, (v[2] * v[3]) >> 8, 255);
        set4(e1, v[0], v[1], v[2], 255); return 1;
    case 8:
    case 12: {
        int a0 = cem == 12 ? v[6] : 255, a1 = cem == 12 ? v[7] : 255;
        if (v[1] + v[3] + v[5] >= v[0] + v[2] + v[4]) {
            set4(e0, v[0], v[2], v[4], a0); set4(e1, v[1], v[3], v[5], a1);
        } else {
            blue_contract(e0, v[1], v[3], v[5], a1); blue_contract(e1, v[0], v[2], v[4], a0);
            return 2;
        }
        return 1;
    }
    case 9:
    case 13: {
        a = v[1]; b = v[0]; bit_transfer_signed(&a, &b);
        c = v[3]; d = v[2]; bit_transfer_signed(&c, &d);
        f = v[5]; g = v[4]; bit_transfer_signed(&f, &g);
        h = 0; i = 255;
        if (cem == 13) { h = v[7]; i = v[6]; bit_transfer_signed(&h, &i); }
        if (a + c + f >= 0) {
            set4(e0, b, d, g, i); set4(e1, b + a, d + c, g + f, i + h);
        } else {
            int t0[4], t1[4];
            blue_contract(t0, b + a, d + c, g + f, i + h);
            blue_contract(t1, b, d, g, i);
            set4(e0, t0[0], t0[1], t0[2], t0[3]); set4(e1, t1[0], t1[1], t1[2], t1[3]);
            return 2;
        }
        return 1;
    }
    case 10:
        set4(e0, (v[0] * v[3]) >> 8, (v[1] * v[3]) >> 8, (v[2] * v[3]) >> 8, v[4]);
        set4(e1, v[0], v[1], v[2], v[5]); return 1;
    }
    return 0;
}

// ---- partitions

static uint32_t hash52(uint32_t p) {
    p ^= p >> 15; p -= p << 17; p += p << 7; p += p << 4;
    p ^= p >> 5; p += p << 16; p ^= p >> 7; p ^= p >> 3;
    p ^= p << 6; p ^= p >> 17;
    return p;
}

static int select_partition(int seed, int x, int y, int z, int count, int small) {
    if (small) { x <<= 1; y <<= 1; z <<= 1; }
    seed += (count - 1) * 1024;
    uint32_t r = hash52((uint32_t)seed);
    uint8_t s1 = r & 0xF, s2 = (r >> 4) & 0xF, s3 = (r >> 8) & 0xF, s4 = (r >> 12) & 0xF;
    uint8_t s5 = (r >> 16) & 0xF, s6 = (r >> 20) & 0xF, s7 = (r >> 24) & 0xF, s8 = (r >> 28) & 0xF;
    uint8_t s9 = (r >> 18) & 0xF, s10 = (r >> 22) & 0xF, s11 = (r >> 26) & 0xF, s12 = ((r >> 30) | (r << 2)) & 0xF;
    s1 *= s1; s2 *= s2; s3 *= s3; s4 *= s4; s5 *= s5; s6 *= s6;
    s7 *= s7; s8 *= s8; s9 *= s9; s10 *= s10; s11 *= s11; s12 *= s12;
    int sh1, sh2;
    if (seed & 1) { sh1 = (seed & 2) ? 4 : 5; sh2 = count == 3 ? 6 : 5; }
    else { sh1 = count == 3 ? 6 : 5; sh2 = (seed & 2) ? 4 : 5; }
    int sh3 = (seed & 0x10) ? sh1 : sh2;
    s1 >>= sh1; s2 >>= sh2; s3 >>= sh1; s4 >>= sh2; s5 >>= sh1; s6 >>= sh2;
    s7 >>= sh1; s8 >>= sh2; s9 >>= sh3; s10 >>= sh3; s11 >>= sh3; s12 >>= sh3;
    int a = (s1 * x + s2 * y + s11 * z + (r >> 14)) & 0x3F;
    int b = (s3 * x + s4 * y + s12 * z + (r >> 10)) & 0x3F;
    int c = (s5 * x + s6 * y + s9 * z + (r >> 6)) & 0x3F;
    int d = (s7 * x + s8 * y + s10 * z + (r >> 2)) & 0x3F;
    if (count < 4) d = 0;
    if (count < 3) c = 0;
    if (a >= b && a >= c && a >= d) return 0;
    if (b >= c && b >= d) return 1;
    if (c >= d) return 2;
    return 3;
}

// ---- block

static int g_err, g_dbg[8];

// The next levels of every quantization of colors: [range][level][0 the one below, 1 the one above], -1 past its ends.
typedef int16_t Levels[21][256][2];

// What the cleaning (at the end of this file) keeps of a block. Its texels hold one color, or a mix of two (its ends)
// by a mask; a few blocks have up to four such pairs, each for a part of the texels.
enum { MAX_BLOCK = 12 };                  // texels a side of the largest block cleaned
typedef __m128 Color;                     // red, green, blue and alpha
typedef struct {
    Color half[4][2];                     // how far each end can be from what was meant: half its quantization's step
    Color mask[4];                        // ... and what the mask's own rounding adds to that
    Color fix[4][2];                      // how far each end is moved
    int parts;                            // 0: nothing here (outside the map, or not decodable)
    int coarse, moves;                    // its ends are fitted to the neighbours; any of its texels may change
    uint8_t px[MAX_BLOCK * MAX_BLOCK][4]; // the texels as decoded
    uint8_t w[MAX_BLOCK * MAX_BLOCK][4];  // how much of the second end each holds, by color, of 64
    uint8_t part[MAX_BLOCK * MAX_BLOCK];
} Block;
static void keep_ends(Block *k, int part, int cem, const int *v, const int16_t next[256][2], int weight_levels);

static inline void put_bytes(uint8_t to[4], __m128i v) {
    int four = _mm_cvtsi128_si32(_mm_packus_epi16(_mm_packs_epi32(v, v), v));
    memcpy(to, &four, 4);
}

static void fill_error(uint8_t *out, int stride, int bw, int bh) {
    for (int y = 0; y < bh; y++)
        for (int x = 0; x < bw; x++) {
            uint8_t *p = out + y * stride + x * 4;
            p[0] = 255; p[1] = 0; p[2] = 255; p[3] = 255;
        }
}

// Decodes one 16-byte block of bw x bh texels into out (RGBA8, row stride in bytes). keep: what the cleaning needs of
// it (all zeros on entry; levels: next_levels), else NULL.
static void decode_block(const uint8_t *b, int bw, int bh, int srgb, uint8_t *out, int stride, Block *keep,
                         const Levels levels) {
    uint32_t mode = bits(b, 0, 11);
    if ((mode & 0x1FF) == 0x1FC) {           // void extent: one color
        if (mode & 0x200) { g_err = 1; fill_error(out, stride, bw, bh); return; }   // HDR
        uint8_t c[4];
        for (int i = 0; i < 4; i++) c[i] = bits(b, 64 + 16 * i, 16) >> 8;
        for (int y = 0; y < bh; y++)
            for (int x = 0; x < bw; x++) memcpy(out + y * stride + x * 4, c, 4);
        if (keep) keep->parts = 1;
        return;
    }
    int W, H, R, D = 0, HP = 0;
    if (mode & 3) {
        R = ((mode >> 4) & 1) | ((mode & 3) << 1);
        int A = (mode >> 5) & 3, B = (mode >> 7) & 3;
        switch ((mode >> 2) & 3) {
        case 0: W = B + 4; H = A + 2; break;
        case 1: W = B + 8; H = A + 2; break;
        case 2: W = A + 2; H = B + 8; break;
        default:
            if (mode & 0x100) { W = ((mode >> 7) & 1) + 2; H = A + 2; }
            else { W = A + 2; H = ((mode >> 7) & 1) + 6; }
        }
        D = (mode >> 10) & 1; HP = (mode >> 9) & 1;
    } else {
        if ((mode & 0xF) == 0) { g_err = 2; fill_error(out, stride, bw, bh); return; }
        R = ((mode >> 4) & 1) | (((mode >> 2) & 3) << 1);
        int A = (mode >> 5) & 3;
        switch ((mode >> 7) & 3) {
        case 0: W = 12; H = A + 2; D = (mode >> 10) & 1; HP = (mode >> 9) & 1; break;
        case 1: W = A + 2; H = 12; D = (mode >> 10) & 1; HP = (mode >> 9) & 1; break;
        case 2: W = A + 6; H = ((mode >> 9) & 3) + 6; break;
        default:
            if (A == 0) { W = 6; H = 10; }
            else if (A == 1) { W = 10; H = 6; }
            else { g_err = 3; fill_error(out, stride, bw, bh); return; }
            D = (mode >> 10) & 1; HP = (mode >> 9) & 1;
        }
    }
    if (R < 2 || W > bw || H > bh) { g_err = 4; fill_error(out, stride, bw, bh); return; }
    int wrange = (HP ? 6 : 0) + (R - 2);
    int planes = D + 1, nw = W * H * planes;
    int wbits = ise_bits(wrange, nw);
    int parts = bits(b, 11, 2) + 1;
    if (nw > 64 || wbits < 24 || wbits > 96 || (D && parts == 4)) { g_err = 5; fill_error(out, stride, bw, bh); return; }

    int cems[4], color_start, extra_cem = 0, part_seed = 0;
    int below = 128 - wbits;
    if (parts == 1) {
        cems[0] = bits(b, 13, 4);
        color_start = 17;
    } else {
        part_seed = bits(b, 13, 10);
        uint32_t cem = bits(b, 23, 6);
        if ((cem & 3) == 0) {
            for (int i = 0; i < parts; i++) cems[i] = (cem >> 2) & 0xF;
        } else {
            extra_cem = 3 * parts - 4;
            cem |= bits(b, below - extra_cem, extra_cem) << 6;
            int base = (cem & 3) - 1;
            for (int i = 0; i < parts; i++) {
                int ci = (cem >> (2 + i)) & 1, mi = (cem >> (2 + parts + 2 * i)) & 3;
                cems[i] = ((base + ci) << 2) | mi;
            }
        }
        color_start = 29;
    }
    int ccs = D ? bits(b, below - extra_cem - 2, 2) : -1;
    g_dbg[0] = W; g_dbg[1] = H; g_dbg[2] = wbits; g_dbg[3] = parts;
    for (int i = 0; i < 4; i++) g_dbg[4 + i] = i < parts ? cems[i] : -1;
    int nvals = 0;
    for (int i = 0; i < parts; i++) nvals += 2 * ((cems[i] >> 2) + 1);
    int avail = below - extra_cem - (D ? 2 : 0) - color_start;
    if (nvals > 18 || avail < (13 * nvals + 4) / 5) { g_err = 6; fill_error(out, stride, bw, bh); return; }
    int crange = -1;
    for (int r = 20; r >= 0; r--)
        if (ise_bits(r, nvals) <= avail) { crange = r; break; }
    if (crange < 4) { g_err = 7; fill_error(out, stride, bw, bh); return; }

    int val[18 + 4], low[18 + 4], tq[18 + 4], cv[18];
    ise_decode(b, color_start, crange, nvals, val, low, tq);
    for (int i = 0; i < nvals; i++) cv[i] = unq_color(crange, low[i], tq[i]);
    int ep[4][2][4], k = 0;
    for (int i = 0; i < parts; i++) {
        if (!decode_endpoints(cems[i], cv + k, ep[i][0], ep[i][1])) { g_err = 8; fill_error(out, stride, bw, bh); return; }
        k += 2 * ((cems[i] >> 2) + 1);
    }
    if (keep) {
        keep->parts = parts;
        for (int i = 0, k = 0; i < parts; k += 2 * ((cems[i++] >> 2) + 1))
            keep_ends(keep, i, cems[i], cv + k, levels[crange], level_count(wrange));
    }

    // Weights are stored bit-reversed from the top of the block.
    uint64_t stored[2], turned[2];
    memcpy(stored, b, 16);
    turned[0] = __builtin_bitreverse64(stored[1]);
    turned[1] = __builtin_bitreverse64(stored[0]);
    // (gw: with a row and a column more than the grid has, zeros: its last ones' texels read them, at weight 0)
    int wv[64 + 4], wl[64 + 4], wt[64 + 4], gw[64 + 2 * (12 + 2)] = {0};
    ise_decode((const uint8_t *)turned, 0, wrange, nw, wv, wl, wt);
    for (int i = 0; i < nw; i++) gw[i] = unq_weight(wrange, wl[i], wt[i]);

    // The column of the mask's grid each column of texels lies at or after, and how far past it, in 16ths; rows below.
    int Ds = (1024 + bw / 2) / (bw - 1), Dt = (1024 + bh / 2) / (bh - 1), column[12], past[12];
    for (int x = 0; x < bw; x++) {
        int gs = (Ds * x * (W - 1) + 32) >> 6;
        column[x] = (gs >> 4) * planes;
        past[x] = gs & 0xF;
    }
    // A texel's four values at once. Each is e0 * (64 - w) + e1 * w + 32, of whose 22 bits the top 8 are kept, with an
    // end of c * 256 + 128 for a color of an sRGB picture, else c * 257: with s = c0 * (64 - w) + c1 * w that is
    // s * 256 + 128 * 64 + 32, or s * 257 + 32.
    __m128i ends[4];
    for (int i = 0; i < parts; i++) {
        const int *a = ep[i][0], *z = ep[i][1];
        ends[i] = _mm_setr_epi16(a[0], z[0], a[1], z[1], a[2], z[2], a[3], z[3]);
    }
    const __m128i linear = srgb ? _mm_setr_epi32(0, 0, 0, -1) : _mm_set1_epi32(-1);
    const __m128i more = _mm_add_epi32(_mm_set1_epi32(32), _mm_andnot_si128(linear, _mm_set1_epi32(128 * 64)));
    const __m128i second = _mm_cmpeq_epi32(_mm_setr_epi32(0, 1, 2, 3), _mm_set1_epi32(ccs));
    int small = bw * bh < 31;
    for (int y = 0; y < bh; y++) {
        int gt = (Dt * y * (H - 1) + 32) >> 6, ft = gt & 0xF;
        const int *upper = gw + (gt >> 4) * W * planes, *lower = upper + W * planes;
        for (int x = 0; x < bw; x++) {
            int fs = past[x], w11 = (fs * ft + 8) >> 4, w10 = ft - w11, w01 = fs - w11, w00 = 16 - fs - ft + w11;
            const int *u = upper + column[x], *l = lower + column[x];
            __m128i w = _mm_set1_epi32((u[0] * w00 + u[planes] * w01 + l[0] * w10 + l[planes] * w11 + 8) >> 4);
            if (D) {
                int w2 = (u[1] * w00 + u[3] * w01 + l[1] * w10 + l[3] * w11 + 8) >> 4;
                w = _mm_or_si128(_mm_andnot_si128(second, w), _mm_and_si128(second, _mm_set1_epi32(w2)));
            }
            int part = parts > 1 ? select_partition(part_seed, x, y, 0, parts, small) : 0;
            // (64 - w and w side by side, as the ends' pairs are)
            __m128i both = _mm_or_si128(_mm_sub_epi32(_mm_set1_epi32(64), w), _mm_slli_epi32(w, 16));
            __m128i s = _mm_madd_epi16(ends[part], both);
            s = _mm_add_epi32(_mm_add_epi32(_mm_slli_epi32(s, 8), _mm_and_si128(s, linear)), more);
            put_bytes(out + y * stride + x * 4, _mm_srli_epi32(s, 14));
            if (keep) {
                put_bytes(keep->w[y * bw + x], w);
                keep->part[y * bw + x] = part;
            }
        }
    }
}

// Decodes one block and returns why it failed (0 = decoded), for diagnostics.
EXPORT const int *astc_debug(void) { return g_dbg; }

EXPORT int astc_block_error(const uint8_t *b, int bw, int bh) {
    uint8_t tmp[12 * 12 * 4];
    g_err = 0;
    decode_block(b, bw, bh, 1, tmp, bw * 4, NULL, NULL);
    return g_err;
}

// ---- Tegra block-linear layout (in units of 16-byte compressed blocks)

static size_t gob_offset(int xb, int y, int width_bytes, int block_height) {
    int gobs_wide = (width_bytes + 63) / 64;
    size_t off = (size_t)(y / (8 * block_height)) * 512 * block_height * gobs_wide
               + (size_t)(xb / 64) * 512 * block_height
               + (size_t)((y % (8 * block_height)) / 8) * 512;
    int x = xb % 64, yy = y % 8;
    off += ((x % 64) / 32) * 256 + ((yy % 8) / 2) * 64 + ((x % 32) / 16) * 32 + (yy % 2) * 16 + (x % 16);
    return off;
}

// Counts the blocks of a swizzled ASTC surface that fail to decode, per reason (counts[0..15] by g_err), for checking
// a texture without writing it out. Returns the number of blocks looked at, or -1 if the data is too short.
EXPORT int astc_count_errors(const uint8_t *data, size_t len, int width, int height, int bw, int bh, int bh_log2,
                             int *counts) {
    int nx = (width + bw - 1) / bw, ny = (height + bh - 1) / bh, block_height = 1 << bh_log2, n = 0;
    uint8_t tmp[12 * 12 * 4];
    for (int by = 0; by < ny; by++) {
        for (int bx = 0; bx < nx; bx++) {
            size_t off = gob_offset(bx * 16, by, nx * 16, block_height);
            if (off + 16 > len) return -1;
            g_err = 0;
            decode_block(data + off, bw, bh, 1, tmp, bw * 4, NULL, NULL);
            counts[g_err & 15]++;
            n++;
        }
    }
    return n;
}

// Copies a block-linear surface of nx x ny elements (texels, or compressed blocks) of `bpe` bytes each into linear
// order. Returns 0, or -1 if the data is too short.
EXPORT int unswizzle(const uint8_t *data, size_t len, int nx, int ny, int bpe, int bh_log2, uint8_t *out) {
    int block_height = 1 << bh_log2;
    for (int y = 0; y < ny; y++) {
        for (int x = 0; x < nx; x++) {
            size_t off = gob_offset(x * bpe, y, nx * bpe, block_height);
            if (off + bpe > len) return -1;
            memcpy(out + ((size_t)y * nx + x) * bpe, data + off, bpe);
        }
    }
    return 0;
}

// ---- BC1 / BC4 / BC5 (UI textures)

static void bc4_block(const uint8_t *b, uint8_t v[16]) {
    int a0 = b[0], a1 = b[1], pal[8];
    pal[0] = a0; pal[1] = a1;
    if (a0 > a1) for (int i = 1; i < 7; i++) pal[i + 1] = ((7 - i) * a0 + i * a1) / 7;
    else {
        for (int i = 1; i < 5; i++) pal[i + 1] = ((5 - i) * a0 + i * a1) / 5;
        pal[6] = 0; pal[7] = 255;
    }
    uint64_t idx = 0;
    for (int i = 0; i < 6; i++) idx |= (uint64_t)b[2 + i] << (8 * i);
    for (int i = 0; i < 16; i++) v[i] = (uint8_t)pal[(idx >> (3 * i)) & 7];
}

static void bc1_block(const uint8_t *b, uint8_t px[16][4]) {
    uint16_t c0 = b[0] | b[1] << 8, c1 = b[2] | b[3] << 8;
    int p[4][4] = {
        {(c0 >> 11) * 255 / 31, ((c0 >> 5) & 63) * 255 / 63, (c0 & 31) * 255 / 31, 255},
        {(c1 >> 11) * 255 / 31, ((c1 >> 5) & 63) * 255 / 63, (c1 & 31) * 255 / 31, 255},
    };
    for (int c = 0; c < 3; c++) {
        if (c0 > c1) {
            p[2][c] = (2 * p[0][c] + p[1][c]) / 3;
            p[3][c] = (p[0][c] + 2 * p[1][c]) / 3;
        } else {
            p[2][c] = (p[0][c] + p[1][c]) / 2;
            p[3][c] = 0;
        }
    }
    p[2][3] = 255;
    p[3][3] = c0 > c1 ? 255 : 0;
    uint32_t idx = b[4] | b[5] << 8 | b[6] << 16 | (uint32_t)b[7] << 24;
    for (int i = 0; i < 16; i++)
        for (int c = 0; c < 4; c++) px[i][c] = (uint8_t)p[(idx >> (2 * i)) & 3][c];
}

// Decodes linear BC1 (kind 1), BC4 (4: the value in R, G, B and A) or BC5 (5: R, G) blocks into RGBA8.
EXPORT void bc_decode(const uint8_t *blocks, int width, int height, int kind, uint8_t *out) {
    int nx = (width + 3) / 4, ny = (height + 3) / 4, bpb = kind == 5 ? 16 : 8;
    for (int by = 0; by < ny; by++) {
        for (int bx = 0; bx < nx; bx++) {
            const uint8_t *b = blocks + ((size_t)by * nx + bx) * bpb;
            uint8_t px[16][4];
            if (kind == 1) {
                bc1_block(b, px);
            } else {
                uint8_t r[16], g[16];
                bc4_block(b, r);
                if (kind == 5) bc4_block(b + 8, g);
                for (int i = 0; i < 16; i++) {
                    px[i][0] = r[i];
                    px[i][1] = kind == 5 ? g[i] : r[i];
                    px[i][2] = kind == 5 ? 0 : r[i];
                    px[i][3] = kind == 5 ? 255 : r[i];
                }
            }
            for (int i = 0; i < 16; i++) {
                int x = bx * 4 + (i & 3), y = by * 4 + (i >> 2);
                if (x < width && y < height) memcpy(out + ((size_t)y * width + x) * 4, px[i], 4);
            }
        }
    }
}

// Decodes a swizzled ASTC surface of width x height texels (block bw x bh, block height 2^bh_log2 GOBs) into
// out (width * height * 4 bytes, RGBA8). Returns 0, or -1 if the data is too short.
EXPORT int astc_decode_swizzled(const uint8_t *data, size_t len, int width, int height, int bw, int bh,
                                int bh_log2, int srgb, uint8_t *out) {
    int nx = (width + bw - 1) / bw, ny = (height + bh - 1) / bh;
    int block_height = 1 << bh_log2;
    uint8_t tmp[12 * 12 * 4];
    for (int by = 0; by < ny; by++) {
        for (int bx = 0; bx < nx; bx++) {
            size_t off = gob_offset(bx * 16, by, nx * 16, block_height);
            if (off + 16 > len) return -1;
            decode_block(data + off, bw, bh, srgb, tmp, bw * 4, NULL, NULL);
            for (int y = 0; y < bh && by * bh + y < height; y++) {
                int w = (bx * bw + bw <= width ? bw : width - bx * bw) * 4;
                memcpy(out + ((size_t)(by * bh + y) * width + bx * bw) * 4, tmp + y * bw * 4, w);
            }
        }
    }
    return 0;
}

// ---- the closest maps without their squares (docs/RESEARCH.md "The small squares of the closest map")
//
// Where a block's mask takes most of its 128 bits, its two ends are rounded hard, and the block shows as a square of a
// slightly other color. The file says how hard: an end can be half a step of its quantization away from what was meant.
// So each end is moved, no further than that, to where the block's edges meet its neighbours' (fit_ends), and what is
// left of a step at an edge is spread over a few texels, no further than both sides' rounding (show_block). What is
// stored exactly stays as it is.
//
// The numbers below were measured on nine pictures whose original is known, compressed as the game's are (2026-12-22):
// the cleaning takes the mean error from 5.30 levels of 255 to 5.18 (on even ground from 1.92 to 1.42) and the squares
// one can see from 25.9% of the blocks' edges to 2.4%. Each number halved or doubled gave 5.18 to 5.19: the result does
// not hang on them.
enum {
    SWEEPS = 2,                           // times each block is fitted to its neighbours
    CLEAN_RIM = 2 * SWEEPS + 1,           // blocks around a tile that its own depend on (astc_decode_clean)
    REACH = 4,                            // texels that take up what is left of a step at an edge
};
static const float SEEN = 0.5f;           // levels of 255 a texel must be able to move by to show (they are whole)
static const float MASK_SHARE = 0.5f;     // the share of the mask's own half step that a texel may move by
static const float LINE = 2;              // levels past both sides' rounding from which a step is the picture's own
static const float EVEN = 3;              // levels between two texels that still count as the same ground
static const float SLOPE = 8;             // how much less an edge says where the picture changes on the way to it

// The four values of a color are worked on at once. The alpha goes along and never moves: these maps have none, and
// nothing is kept of its rounding.
static inline Color size_of(Color v) { return _mm_andnot_ps(_mm_set1_ps(-0.f), v); }
static inline Color within(Color v, Color m) { return _mm_max_ps(_mm_min_ps(v, m), -m); }
static inline int any_over(Color v, Color m) { return _mm_movemask_ps(_mm_cmpgt_ps(v, m)) != 0; }
static inline float largest(Color v) {
    v = _mm_max_ps(v, _mm_movehl_ps(v, v));
    return _mm_cvtss_f32(_mm_max_ss(v, _mm_shuffle_ps(v, v, 1)));
}
static inline Color load(const uint8_t from[4]) {
    int four;
    memcpy(&four, from, 4);
    const __m128i zero = _mm_setzero_si128();
    return _mm_cvtepi32_ps(_mm_unpacklo_epi16(_mm_unpacklo_epi8(_mm_cvtsi32_si128(four), zero), zero));
}

static void next_levels(Levels next) {
    for (int r = 0; r < 21; r++) {
        uint8_t is[256] = {0};
        int bits = RANGES[r].bits;
        for (int i = 0; bits && i < level_count(r); i++) is[unq_color(r, i & ((1 << bits) - 1), i >> bits)] = 1;
        for (int v = 0, last = -1; v < 256; v++) { next[r][v][0] = last; if (is[v]) last = v; }
        for (int v = 255, last = -1; v >= 0; v--) { next[r][v][1] = last; if (is[v]) last = v; }
    }
}

// How far a part's two ends can be from what was meant, by color: half the way to the next level of each stored value
// (v, of endpoint mode cem), summed over the values.
static void keep_ends(Block *k, int part, int cem, const int *v, const int16_t next[256][2], int weight_levels) {
    int n = 2 * ((cem >> 2) + 1), u[8], a[2][4], b[2][4];
    const int order = decode_endpoints(cem, v, a[0], a[1]);
    memcpy(u, v, n * sizeof *u);
    for (int i = 0; i < n; i++) {
        float moved[2][3] = {{0}};
        int ways = 0;
        for (int way = 0; way < 2; way++) {
            if (next[v[i]][way] < 0) continue;
            u[i] = next[v[i]][way];
            // (No rounding: a step that makes the ends swap, or one that turns a bit which the mode keeps there for
            // another value: it changes a color by more than itself.)
            int other = decode_endpoints(cem, u, b[0], b[1]) != order;
            for (int e = 0; e < 2; e++) for (int c = 0; c < 3; c++) other |= abs(b[e][c] - a[e][c]) > abs(u[i] - v[i]);
            if (other) continue;
            for (int e = 0; e < 2; e++) for (int c = 0; c < 3; c++) moved[e][c] += abs(b[e][c] - a[e][c]);
            ways++;
        }
        u[i] = v[i];
        for (int e = 0; e < 2 && ways; e++) for (int c = 0; c < 3; c++) k->half[part][e][c] += moved[e][c] / ways / 2;
    }
    for (int c = 0; c < 3; c++) k->mask[part][c] = abs(a[1][c] - a[0][c]) * (MASK_SHARE * 0.5f / (weight_levels - 1));
    const Color ends = _mm_max_ps(k->half[part][0], k->half[part][1]);
    k->coarse |= largest(ends) > SEEN;
    k->moves |= largest(ends + k->mask[part]) > SEEN;
}

// Sides are numbered 0 left, 1 right, 2 upper, 3 lower: side ^ 1 is the one across. Texel i along a side of a block of
// bs x bs, and the way from there into the block.
static inline int along(int side, int i, int bs) {
    return side == 0 ? i * bs : side == 1 ? i * bs + bs - 1 : side == 2 ? i : (bs - 1) * bs + i;
}
static inline int inward(int side, int bs) { return side == 0 ? 1 : side == 1 ? -1 : side == 2 ? bs : -bs; }

// What a texel gets of its part's two ends (a pair for the first end, a pair for the second).
static inline Color mixed(const Block *b, int i, const Color ends[2]) {
    const Color u = load(b->w[i]) / 64;
    return ends[0] * (1 - u) + ends[1] * u;
}

// Moves a block's ends to where its edges meet its neighbours' as they are now: least squares over the texels along its
// four sides, each end held to the color stored for it as strongly as its rounding says (an error spread evenly over
// half a step h either way varies by h * h / 3).
static void fit_ends(Block *b, const Block *const beside[4], int bs) {
    Color A[4][3], B[4][2];
    memset(A, 0, sizeof A);
    memset(B, 0, sizeof B);
    for (int side = 0; side < 4; side++) {
        const Block *n = beside[side];
        const int in = inward(side, bs);
        for (int i = 0; i < bs && n->parts; i++) {
            const int p = along(side, i, bs), q = along(side ^ 1, i, bs), kp = b->part[p], kq = n->part[q];
            const Color ours = load(b->px[p]), theirs = load(n->px[q]);
            const Color want = theirs + mixed(n, q, n->fix[kq]) - ours;
            const Color room = mixed(b, p, b->half[kp]) + mixed(n, q, n->half[kq]) + LINE;
            const float off = largest(size_of(want - mixed(b, p, b->fix[kp])) / room);
            // A step that neither side's rounding explains is a line of the picture's own, and says nothing about them.
            if (off >= 1) continue;
            const Color before = ours - load(b->px[p + in]), after = theirs - load(n->px[q - in]);
            const float slope = largest(_mm_max_ps(size_of(before), size_of(after))), near = 1 - off * off;
            const Color says = _mm_set1_ps(near * near / (1 + SLOPE * slope * slope)), u = load(b->w[p]) / 64;
            A[kp][0] += says * (1 - u) * (1 - u);
            A[kp][1] += says * (1 - u) * u;
            A[kp][2] += says * u * u;
            B[kp][0] += says * (1 - u) * want;
            B[kp][1] += says * u * want;
        }
    }
    for (int k = 0; k < b->parts; k++) {
        for (int c = 0; c < 3; c++) {
            const float h0 = b->half[k][0][c], h1 = b->half[k][1][c], b0 = B[k][0][c], b1 = B[k][1][c];
            const float a00 = A[k][0][c] + 3 / (h0 * h0 + 1e-6f), a11 = A[k][2][c] + 3 / (h1 * h1 + 1e-6f);
            const float a01 = A[k][1][c], det = a00 * a11 - a01 * a01;
            float x = (b0 * a11 - b1 * a01) / det, y = (b1 * a00 - b0 * a01) / det;
            // (an end at its limit: the other one's best place then)
            if (fabsf(x) > h0) { x = copysignf(h0, x); y = (b1 - a01 * x) / a11; }
            if (fabsf(y) > h1) { y = copysignf(h1, y); x = (b0 - a01 * y) / a00; }
            if (fabsf(x) > h0) x = copysignf(h0, x);
            b->fix[k][0][c] = x;
            b->fix[k][1][c] = y;
        }
    }
}

// A texel with its block's ends moved, and how far it may be from what was decoded.
static inline Color fitted(const Block *b, int i) { return load(b->px[i]) + mixed(b, i, b->fix[b->part[i]]); }
static inline Color rounding(const Block *b, int i) {
    return mixed(b, i, b->half[b->part[i]]) + b->mask[b->part[i]];
}
static inline int same_ground(Color a, Color b) { return !any_over(size_of(a - b), _mm_set1_ps(EVEN)); }

// Writes a block: its texels with the ends moved, and where even ground runs on across an edge, what is left of the
// step there taken up by both sides, each by its share of the rounding, less and less over REACH texels.
static void show_block(const Block *b, const Block *const beside[4], int bs, uint8_t *out, int stride) {
    if (!b->moves) {
        for (int y = 0; y < bs; y++) memcpy(out + (size_t)y * stride, b->px[y * bs], bs * 4);
        return;
    }
    Color v[MAX_BLOCK * MAX_BLOCK], room[MAX_BLOCK * MAX_BLOCK], add[MAX_BLOCK * MAX_BLOCK];
    memset(add, 0, sizeof add);
    for (int i = 0; i < bs * bs; i++) { v[i] = fitted(b, i); room[i] = rounding(b, i); }
    for (int side = 0; side < 4; side++) {
        const Block *n = beside[side];
        const int in = inward(side, bs);
        for (int i = 0; i < bs && n->parts; i++) {
            const int p = along(side, i, bs), q = along(side ^ 1, i, bs);
            const Color theirs = fitted(n, q);
            if (!same_ground(v[p], v[p + in]) || !same_ground(theirs, fitted(n, q - in))) continue;
            const Color step = theirs - v[p], both = room[p] + rounding(n, q);
            if (any_over(size_of(step), both + LINE)) continue;
            // (a color that neither side rounded has nothing to give: 0 of both)
            const Color ours = step * room[p] / _mm_max_ps(both, _mm_set1_ps(1e-6f));
            for (int r = 0; r < REACH && same_ground(v[p + r * in], v[p]); r++)
                add[p + r * in] += ours * (1 - (r + 0.5f) / REACH);
        }
    }
    const Color none = _mm_setzero_ps(), most = _mm_set1_ps(255);
    for (int i = 0; i < bs * bs; i++) {
        const Color px = load(b->px[i]), to = px + within(v[i] + add[i] - px, room[i]);
        put_bytes(out + (size_t)(i / bs) * stride + i % bs * 4,
                  _mm_cvttps_epi32(_mm_max_ps(_mm_min_ps(to, most), none) + 0.5f));
    }
}

EXPORT int astc_clean_rim(void) { return CLEAN_RIM; }

// Decodes a tile of nx x ny blocks of bs x bs texels, cleaned, into out (RGBA8, nx * bs texels a row). blocks: the
// tile's own and CLEAN_RIM more on every side from the tiles around it, row by row, 16 bytes each, all zeros where
// there is no tile. odd: whether the tile's first block is an odd one in the whole map (its column + its row).
// Every block is fitted to its neighbours SWEEPS times, the even ones and the odd ones in turn, so what a block becomes
// depends on the blocks up to CLEAN_RIM away and on nothing else: tiles cleaned one by one are the whole map cleaned at
// once, cut up, and nothing shows where two of them meet. The turns follow each other down the tile a row apart, so
// only the last few rows of blocks are kept (3.4 MB for a 3000 px tile). Returns 0, or -1 (no memory, or a block too
// large).
EXPORT int astc_decode_clean(const uint8_t *blocks, int nx, int ny, int bs, int srgb, int odd, uint8_t *out) {
    enum { KEPT = 8 };                    // rows of blocks: CLEAN_RIM + 2 at least, and a power of two
    const int across = nx + 2 * CLEAN_RIM, down = ny + 2 * CLEAN_RIM, stride = nx * bs * 4;
    if (bs > MAX_BLOCK) return -1;
    Block *rows = _mm_malloc((size_t)KEPT * across * sizeof(Block), 16);
    Levels *levels = malloc(sizeof(Levels));
    if (!rows || !levels) { _mm_free(rows); free(levels); return -1; }
    next_levels(*levels);
    #define AT(x, y) (rows + (size_t)((y) & (KEPT - 1)) * across + (x))
    #define BESIDE(x, y) {AT((x) - 1, y), AT((x) + 1, y), AT(x, (y) - 1), AT(x, (y) + 1)}
    for (int y = 0; y < down; y++) {
        memset(AT(0, y), 0, across * sizeof(Block));
        for (int x = 0; x < across; x++) {
            Block *b = AT(x, y);
            decode_block(blocks + ((size_t)y * across + x) * 16, bs, bs, srgb, b->px[0], bs * 4, b, *levels);
        }
        for (int turn = 1; turn <= 2 * SWEEPS && turn < y; turn++) {
            const int r = y - turn;
            for (int x = 1 + ((r + odd + turn) & 1); x < across - 1; x += 2) {
                const Block *const beside[4] = BESIDE(x, r);
                if (AT(x, r)->coarse) fit_ends(AT(x, r), beside, bs);
            }
        }
        const int r = y - CLEAN_RIM;
        for (int x = CLEAN_RIM; x < CLEAN_RIM + nx && r >= CLEAN_RIM; x++) {
            const Block *const beside[4] = BESIDE(x, r);
            uint8_t *to = out + (size_t)(r - CLEAN_RIM) * bs * stride + (size_t)(x - CLEAN_RIM) * bs * 4;
            show_block(AT(x, r), beside, bs, to, stride);
        }
    }
    #undef AT
    #undef BESIDE
    _mm_free(rows);
    free(levels);
    return 0;
}
