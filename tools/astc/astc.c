// ASTC LDR decoder and Tegra block-linear unswizzle for the map tiles (BNTX, ASTC 8x8 / 12x12 sRGB).
// Follows the Khronos ASTC specification (Data Format Specification, chapter 23); bit-exact with ARM's astcenc
// 5.7 (-ds / -dl) on the map tiles. HDR endpoint modes and
// malformed blocks decode to magenta, as the specification's error color.
// Build (from the project folder; the app loads app/astc.dll): clang -O2 -shared -o app/astc.dll tools/astc/astc.c
#include <stdint.h>
#include <string.h>

#define EXPORT __declspec(dllexport)

typedef struct { const uint8_t *b; } Bits;

static inline int bit(const uint8_t *b, int i) { return (b[i >> 3] >> (i & 7)) & 1; }

static inline uint32_t bits(const uint8_t *b, int start, int n) {
    uint32_t v = 0;
    for (int i = 0; i < n; i++) v |= (uint32_t)bit(b, start + i) << i;
    return v;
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
    uint32_t v = 0;
    for (int i = 0; i < n && start + i < end; i++) v |= (uint32_t)bit(b, start + i) << i;
    return v;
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

// Returns 0 for an HDR mode (the caller writes the error color).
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

static void fill_error(uint8_t *out, int stride, int bw, int bh) {
    for (int y = 0; y < bh; y++)
        for (int x = 0; x < bw; x++) {
            uint8_t *p = out + y * stride + x * 4;
            p[0] = 255; p[1] = 0; p[2] = 255; p[3] = 255;
        }
}

// Decodes one 16-byte block of bw x bh texels into out (RGBA8, row stride in bytes).
static void decode_block(const uint8_t *b, int bw, int bh, int srgb, uint8_t *out, int stride) {
    uint32_t mode = bits(b, 0, 11);
    if ((mode & 0x1FF) == 0x1FC) {           // void extent: one color
        if (mode & 0x200) { g_err = 1; fill_error(out, stride, bw, bh); return; }   // HDR
        uint8_t c[4];
        for (int i = 0; i < 4; i++) c[i] = bits(b, 64 + 16 * i, 16) >> 8;
        for (int y = 0; y < bh; y++)
            for (int x = 0; x < bw; x++) memcpy(out + y * stride + x * 4, c, 4);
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

    // Weights are stored bit-reversed from the top of the block.
    uint8_t rev[16];
    for (int i = 0; i < 16; i++) {
        uint8_t v = b[15 - i], r = 0;
        for (int j = 0; j < 8; j++) r |= ((v >> j) & 1) << (7 - j);
        rev[i] = r;
    }
    int wv[64 + 4], wl[64 + 4], wt[64 + 4], gw[64];
    ise_decode(rev, 0, wrange, nw, wv, wl, wt);
    for (int i = 0; i < nw; i++) gw[i] = unq_weight(wrange, wl[i], wt[i]);

    int Ds = (1024 + bw / 2) / (bw - 1), Dt = (1024 + bh / 2) / (bh - 1);
    int small = bw * bh < 31;
    for (int y = 0; y < bh; y++) {
        for (int x = 0; x < bw; x++) {
            int cs = Ds * x, ct = Dt * y;
            int gs = (cs * (W - 1) + 32) >> 6, gt = (ct * (H - 1) + 32) >> 6;
            int js = gs >> 4, fs = gs & 0xF, jt = gt >> 4, ft = gt & 0xF;
            int w11 = (fs * ft + 8) >> 4, w10 = ft - w11, w01 = fs - w11, w00 = 16 - fs - ft + w11;
            int tw[2];
            for (int p = 0; p < planes; p++) {
                int v0 = js + jt * W;
                int i00 = v0, i01 = js + 1 < W ? v0 + 1 : v0, i10 = jt + 1 < H ? v0 + W : v0;
                int i11 = (js + 1 < W && jt + 1 < H) ? v0 + W + 1 : i00;
                tw[p] = (gw[i00 * planes + p] * w00 + gw[i01 * planes + p] * w01 +
                         gw[i10 * planes + p] * w10 + gw[i11 * planes + p] * w11 + 8) >> 4;
            }
            int part = parts > 1 ? select_partition(part_seed, x, y, 0, parts, small) : 0;
            uint8_t *px = out + y * stride + x * 4;
            for (int c = 0; c < 4; c++) {
                int w = (D && c == ccs) ? tw[1] : tw[0];
                int c0 = ep[part][0][c], c1 = ep[part][1][c];
                int e0 = srgb && c < 3 ? (c0 << 8) | 0x80 : (c0 << 8) | c0;
                int e1 = srgb && c < 3 ? (c1 << 8) | 0x80 : (c1 << 8) | c1;
                px[c] = (uint8_t)(((e0 * (64 - w) + e1 * w + 32) >> 6) >> 8);
            }
        }
    }
}

// Decodes one block and returns why it failed (0 = decoded), for diagnostics.
EXPORT const int *astc_debug(void) { return g_dbg; }

EXPORT int astc_block_error(const uint8_t *b, int bw, int bh) {
    uint8_t tmp[12 * 12 * 4];
    g_err = 0;
    decode_block(b, bw, bh, 1, tmp, bw * 4);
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
            decode_block(data + off, bw, bh, 1, tmp, bw * 4);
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
            decode_block(data + off, bw, bh, srgb, tmp, bw * 4);
            for (int y = 0; y < bh && by * bh + y < height; y++) {
                int w = (bx * bw + bw <= width ? bw : width - bx * bw) * 4;
                memcpy(out + ((size_t)(by * bh + y) * width + bx * bw) * 4, tmp + y * bw * 4, w);
            }
        }
    }
    return 0;
}
