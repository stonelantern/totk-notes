// The map drawn with WebGL2, as the game draws its own: everything is blended in linear light (a floating-point render
// target as the game's, see resize), each icon layer through its material the way the game's layout shader does it (its textures, the
// pane's UVs or a projection from the pane, the texture SRTs and wrap modes, the combiner stages, then
// lerp(black, white, result) times the pane's alpha), and the result written out to the page in sRGB once a frame.
// Quads are batched by textures, wrap modes and blend, so a frame of a few thousand icons is a few dozen draws.
'use strict';

// Compiles and links a WebGL2 program for any of the page's contexts (the map's, the map-open effect's filter, the
// dragons', Autobuild's): the one helper, there were four copies (audit C75). Throws with the driver's log.
function glProgram(gl, vs, fs) {
  const p = gl.createProgram();
  for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
    const s = gl.createShader(type);
    gl.shaderSource(s, src);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    gl.attachShader(p, s);
  }
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  return p;
}

// What several of those programs share (there were three copies of the first and two of the second, audit C75): a
// vertex shader drawing one triangle over the whole target (vertices 0, 1, 2 at (-1, -1), (3, -1), (-1, 3)), with vUv
// the target's 0..1 coordinates, and the sRGB encoding of a linear colour (the standard curve, as the game's own
// output pass applies it).
const GL_FULLSCREEN_VS = `#version 300 es
  out vec2 vUv;
  void main() { vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)); vUv = p;
                gl_Position = vec4(p * 2.0 - 1.0, 0.0, 1.0); }`;
const GL_SRGB_ENCODE = `
  vec3 srgbEncode(vec3 c) { return mix(c * 12.92, 1.055 * pow(c, vec3(1.0 / 2.4)) - 0.055, step(0.0031308, c)); }`;

// The smaller levels of an icon texture (w x h, rgba: its bytes, unpremultiplied; srgb: a colour '~w' texture, whose
// bytes are sRGB), down to 1 x 1: [{w, h, data}] for levels 1, 2 ... Every texture of the game's layout bank has one
// level (all 1,236 of them, read from its BNTX headers 2026-12-20) and the game's sampler reads it bilinearly; at 4K it
// draws the stamps larger than that level (76 pixels from 72). The map here draws them smaller (a window lower), so it needs
// the levels below, and they must be what the game shows, shrunk: each texel the area average of the ones it covers,
// colour weighted by alpha (a texel counts as much as it shows; every icon material that varies in colour has a black
// alpha of 0, so its texture's alpha is the weight of each texel in what is drawn), in linear light for an sRGB texture,
// as the GPU averages them. The browser's own generateMipmap averages the colours alone: the stamps' textures hold
// white in their transparent texels from two texels out (black next to the symbol; the game's bilinear reach is one
// texel, so it never shows them), and that white came through the stamp's material as a yellow rim outside its dark
// outline (the player's note of 2026-12-19, 1.4.0 e; docs/RESEARCH.md "Icon textures' smaller levels"). A texel left
// fully transparent takes its visible neighbours' colour, so that bilinear sampling within a level mixes in no colour
// that is not there.
function glIconLevels(w, h, rgba, srgb) {
  const toLin = new Float32Array(256);
  for (let i = 0; i < 256; i++) {
    const s = i / 255;
    toLin[i] = !srgb ? s : s <= 0.04045 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
  }
  // (linear light to an sRGB byte through a table of 65,536 steps, built once: within a fifth of a level at the darkest
  // end, where the curve is steepest)
  if (srgb && !glIconLevels.srgb) {
    const t = glIconLevels.srgb = new Uint8Array(65536);
    for (let i = 0; i < 65536; i++) {
      const v = i / 65535;
      t[i] = Math.round(255 * (v <= 0.0031308 ? 12.92 * v : 1.055 * v ** (1 / 2.4) - 0.055));
    }
  }
  const table = glIconLevels.srgb;
  const enc = srgb ? (l) => table[Math.round(Math.min(1, Math.max(0, l)) * 65535)]
                   : (l) => Math.round(255 * Math.min(1, Math.max(0, l)));
  // alpha, and colour x alpha (linear), per texel
  let a = new Float32Array(w * h), p = new Float32Array(w * h * 3);
  for (let i = 0; i < w * h; i++) {
    const al = rgba[4 * i + 3] / 255;
    a[i] = al;
    for (let k = 0; k < 3; k++) p[3 * i + k] = toLin[rgba[4 * i + k]] * al;
  }
  const out = [];
  while (w > 1 || h > 1) {
    const w2 = Math.max(1, w >> 1), h2 = Math.max(1, h >> 1), fx = w / w2, fy = h / h2;
    const a2 = new Float32Array(w2 * h2), p2 = new Float32Array(w2 * h2 * 3);
    // (an even size, the usual case, halves exactly: four texels each; the general sum below alone made all 232 textures'
    // levels in 143 ms, this in 93)
    for (let y = 0; fx === 2 && fy === 2 && y < h2; y++) {
      for (let x = 0; x < w2; x++) {
        const j = 2 * y * w + 2 * x, k = j + w, i = y * w2 + x;
        a2[i] = (a[j] + a[j + 1] + a[k] + a[k + 1]) / 4;
        for (let c = 0; c < 3; c++) p2[3 * i + c] = (p[3 * j + c] + p[3 * j + 3 + c] + p[3 * k + c] + p[3 * k + 3 + c]) / 4;
      }
    }
    for (let y = 0; !(fx === 2 && fy === 2) && y < h2; y++) {
      // (the last texel ends at the edge exactly: y0 + fy came out a hair past it for some sizes, 29 to 14 among them,
      // and the sum read beyond the level, which left its last row empty)
      const y0 = y * fy, y1 = y + 1 === h2 ? h : y0 + fy;
      for (let x = 0; x < w2; x++) {
        const x0 = x * fx, x1 = x + 1 === w2 ? w : x0 + fx;
        let sw = 0, sa = 0, s0 = 0, s1 = 0, s2 = 0;
        // (an odd size: a texel covers part of the ones at its edges, each weighted by how much of it is covered)
        for (let yy = Math.floor(y0); yy < Math.min(h, Math.ceil(y1)); yy++) {
          const wy = Math.min(y1, yy + 1) - Math.max(y0, yy);
          for (let xx = Math.floor(x0); xx < Math.min(w, Math.ceil(x1)); xx++) {
            const wt = wy * (Math.min(x1, xx + 1) - Math.max(x0, xx)), j = yy * w + xx;
            sw += wt; sa += wt * a[j]; s0 += wt * p[3 * j]; s1 += wt * p[3 * j + 1]; s2 += wt * p[3 * j + 2];
          }
        }
        const i = y * w2 + x;
        a2[i] = sa / sw; p2[3 * i] = s0 / sw; p2[3 * i + 1] = s1 / sw; p2[3 * i + 2] = s2 / sw;
      }
    }
    const data = new Uint8Array(w2 * h2 * 4);
    for (let y = 0; y < h2; y++) {
      for (let x = 0; x < w2; x++) {
        const i = y * w2 + x;
        let al = a2[i], c0 = p2[3 * i], c1 = p2[3 * i + 1], c2 = p2[3 * i + 2];
        if (!(al > 0)) {
          // the visible neighbours' colour (alpha-weighted), else black
          al = 0; c0 = c1 = c2 = 0;
          for (let dy = -1; dy <= 1; dy++) {
            for (let dx = -1; dx <= 1; dx++) {
              const xx = x + dx, yy = y + dy;
              if (xx < 0 || yy < 0 || xx >= w2 || yy >= h2) continue;
              const j = yy * w2 + xx;
              al += a2[j]; c0 += p2[3 * j]; c1 += p2[3 * j + 1]; c2 += p2[3 * j + 2];
            }
          }
          data[4 * i] = al > 0 ? enc(c0 / al) : 0;
          data[4 * i + 1] = al > 0 ? enc(c1 / al) : 0;
          data[4 * i + 2] = al > 0 ? enc(c2 / al) : 0;
          data[4 * i + 3] = 0;
          continue;
        }
        data[4 * i] = enc(c0 / al);
        data[4 * i + 1] = enc(c1 / al);
        data[4 * i + 2] = enc(c2 / al);
        data[4 * i + 3] = Math.round(255 * Math.min(1, al));
      }
    }
    out.push({ w: w2, h: h2, data });
    a = a2; p = p2; w = w2; h = h2;
  }
  return out;
}

const GLR = (() => {
  let gl = null, canvas = null, prog = null, present = null;
  let fbo = null, fboTex = null, fboW = 0, fboH = 0, fboFormat = 0;
  let vbo = null, ibo = null, vao = null, quadVao = null;
  const FLOATS = 24;                          // per vertex: pos 2, uv0 2, uv1 2, uv2 2, white 4, black 4, params 4, pad 4
  const MAX_QUADS = 16384;
  const data = new Float32Array(MAX_QUADS * 4 * FLOATS);
  let quads = 0;
  let batch = null;                           // {tex: [3], wrap: [3], blend}
  let dpr = 1, viewW = 1, viewH = 1;
  const samplers = {};
  const textures = new Map();                 // url -> {tex, ok, w, h}
  const canvasTex = new WeakMap();            // canvas / image element -> {tex, version}
  let white1 = null;
  // Blend modes: normal (source alpha over), add (source x alpha added), light (the view cone's material, Add /
  // DestColor / SrcAlpha: with its white texture the destination times (1 + alpha), as the game's map draws it into
  // its linear target; images.js coneLight).
  // (each sets its equation too: 'sub', the game's ReverseSubtract / SrcAlpha / One of the map pin's darkening pulse,
  // takes the picture times its alpha away from what is under it, iconparts.py blend_of; the alpha stays the map's)
  const BLENDS = {
    normal: (g) => { g.blendEquation(g.FUNC_ADD); g.blendFuncSeparate(g.SRC_ALPHA, g.ONE_MINUS_SRC_ALPHA, g.ONE, g.ONE_MINUS_SRC_ALPHA); },
    add: (g) => { g.blendEquation(g.FUNC_ADD); g.blendFuncSeparate(g.SRC_ALPHA, g.ONE, g.ZERO, g.ONE); },
    light: (g) => { g.blendEquation(g.FUNC_ADD); g.blendFuncSeparate(g.DST_COLOR, g.SRC_ALPHA, g.ZERO, g.ONE); },
    sub: (g) => { g.blendEquationSeparate(g.FUNC_REVERSE_SUBTRACT, g.FUNC_ADD); g.blendFuncSeparate(g.SRC_ALPHA, g.ONE, g.ZERO, g.ONE); },
  };

  const VS = `#version 300 es
  layout(location=0) in vec2 aPos; layout(location=1) in vec2 aUv0; layout(location=2) in vec2 aUv1;
  layout(location=3) in vec2 aUv2; layout(location=4) in vec4 aWhite; layout(location=5) in vec4 aBlack;
  layout(location=6) in vec4 aP;
  uniform vec2 uView;
  out vec2 vUv0, vUv1, vUv2; out vec4 vWhite, vBlack, vP;
  void main() {
    vUv0 = aUv0; vUv1 = aUv1; vUv2 = aUv2; vWhite = aWhite; vBlack = aBlack; vP = aP;
    gl_Position = vec4(aPos.x / uView.x * 2.0 - 1.0, 1.0 - aPos.y / uView.y * 2.0, 0.0, 1.0);
  }`;
  // vP: x the picture's alpha (pane alpha x the map's own fading), y the combiner mode: 0 one texture, 1 Replace /
  // Modulate (the cloud noise layers), 2 Add / Replace (the beam rings), 5 Add / Modulate, 6 Modulate / Modulate (the
  // dungeon map's background, dungeon.js), 3 Add / Modulate twice
  // (three textures), 4 a plain picture (colour x white, used for tiles, labels and sprites); z 1 for a material with
  // thresholding alpha interpolation (flag bit 18: the beam rings of the warp, the quest marker, an icon chosen and
  // the other icons' rings): its alpha is how far the combined alpha lies from black's alpha to white's, clamped, so
  // as black's alpha rises in their animations the fainter stretches of the ring drop out first and it breaks into
  // dashes instead of fading evenly.
  // Two textures are combined as the game's own UI shader does it: the game program carries the UI library's built-in
  // shader (ui2d_BuildinShader, 42 programs: for none, one, and two textures in each of the 12 combiner modes, in three
  // groups), translated with the recomp's totk_xlate.exe and read (2026-11-10). With t0 the material's first texture
  // and t1 its second, the colour is Replace mix(t0, t1, t1.a), Modulate t0 x t1, Add t1 x t1.a + t0 (not clamped
  // before the black-to-white step, so where a ring's two beams overlap its colours go past white, as the game's warp
  // ring shows: (254, 254, 232)); the alpha is never the mode's: every two-texture program takes the larger of the
  // two alphas, or the smaller when a flag bit (bit 7 of the material's shader word) is set. Which materials set it is
  // the game's code, not found; taken from what it must be: the cloud layers (alpha Modulate, the cloud opaque) would
  // be solid squares with the larger, so Modulate takes the smaller; the quest marker's beam ring (alpha Replace)
  // matched the game's own ring, recorded in the Adventure Log at 140 frames a second, with the larger and the
  // texture drawn pixel by pixel (7% of its light left over, against 17% for the sum and 20% for the first texture's
  // alpha alone, which the app used before and which broke the ring into dashes by frame 6 where the game's stays
  // whole to about frame 15). The white and black step is then colour x (white - black) + black, and the alpha's
  // likewise, or (alpha - black) / (white - black) when thresholding, clamped, times the vertex alpha.
  // Three textures (mode 3: the warp's electric line, P_EfLine_13, its only user) are not among the 42: the game's own
  // program for it was read from a frame dump of a fast travel's loading screen (2026-11-24, warp frame 10; fs
  // 83939914d77ac161): colour t0 + t1 x t1.a + t2 x t2.a (each stage Add), alpha t0.a with t1.a, then with t2.a, each by
  // the larger or, where the material's flag bit says (bit 7 for the second texture, bit 15 for the third; 0x8080 for
  // this line), the smaller, as the two-texture rule above (vP.w: 1 the second stage's smaller, 2 the third's). Before,
  // the colours were summed unweighted and the alphas multiplied: the line, a 430 x 257 soft oval at frame 10 in the
  // game, came out about three times fainter, and the player missed the game's "oval haze" around the warp.
  const FS = `#version 300 es
  precision highp float;
  in vec2 vUv0, vUv1, vUv2; in vec4 vWhite, vBlack, vP;
  uniform sampler2D uT0, uT1, uT2;
  out vec4 o;
  void main() {
    int mode = int(vP.y + 0.5);
    vec4 a = texture(uT0, vUv0);
    if (mode == 4) { o = vec4(a.rgb * vWhite.rgb, a.a * vWhite.a * vP.x); return; }
    vec4 c = a;
    if (mode == 1) { vec4 b = texture(uT1, vUv1); c = vec4(mix(a.rgb, b.rgb, b.a), min(a.a, b.a)); }
    else if (mode == 2) { vec4 b = texture(uT1, vUv1); c = vec4(b.rgb * b.a + a.rgb, max(a.a, b.a)); }
    else if (mode == 5) { vec4 b = texture(uT1, vUv1); c = vec4(b.rgb * b.a + a.rgb, min(a.a, b.a)); }
    else if (mode == 6) { vec4 b = texture(uT1, vUv1); c = vec4(a.rgb * b.rgb, min(a.a, b.a)); }
    else if (mode == 3) { vec4 b = texture(uT1, vUv1), d = texture(uT2, vUv2);
                          int f = int(vP.w + 0.5);
                          float ab = (f & 1) != 0 ? min(a.a, b.a) : max(a.a, b.a);
                          c = vec4(d.rgb * d.a + (b.rgb * b.a + a.rgb), (f & 2) != 0 ? min(d.a, ab) : max(d.a, ab)); }
    vec3 rgb = mix(vBlack.rgb, vWhite.rgb, c.rgb);
    float al = vP.z > 0.5 ? clamp((c.a - vBlack.a) / max(vWhite.a - vBlack.a, 0.001), 0.0, 1.0)
                          : mix(vBlack.a, vWhite.a, c.a);
    o = vec4(rgb, al * vP.x);
  }`;
  // Out to the page: the linear picture encoded as sRGB.
  const PVS = GL_FULLSCREEN_VS;
  const PFS = `#version 300 es
  precision highp float;
  in vec2 vUv; uniform sampler2D uT; out vec4 o;${GL_SRGB_ENCODE}
  void main() { vec4 c = texture(uT, vUv); o = vec4(srgbEncode(c.rgb), 1.0); }`;

  const program = (vs, fs) => glProgram(gl, vs, fs);

  // Whether the map can be drawn: false where the browser gives no WebGL2 (a blocked or very old graphics driver), or
  // where a shader does not compile on it (before, that threw out of core.js's first lines and the page stopped).
  // `failure` says why, in the browser's words where it gives any (its webglcontextcreationerror's statusMessage, a
  // shader's log): core.js writes it in the app's log, the only trace a player's report can carry of it.
  let failure = '';
  function init(el) {
    canvas = el;
    let said = '';
    const heard = (e) => { said = e.statusMessage || ''; };
    canvas.addEventListener('webglcontextcreationerror', heard);
    try {
      gl = canvas.getContext('webgl2', { alpha: false, antialias: false, premultipliedAlpha: false });
      if (!gl) {
        failure = `no WebGL2 context${said ? `: ${said}` : ' (the browser gave no reason)'}`;
        return false;
      }
      return setup();
    } catch (e) {
      console.error(e);
      failure = `the map's drawing did not start: ${e && e.message ? e.message : e}`;
      gl = null;
      return false;
    } finally {
      canvas.removeEventListener('webglcontextcreationerror', heard);
    }
  }

  function setup() {
    prog = program(VS, FS);
    present = program(PVS, PFS);
    vbo = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    gl.bufferData(gl.ARRAY_BUFFER, data.byteLength, gl.DYNAMIC_DRAW);
    const idx = new Uint32Array(MAX_QUADS * 6);
    for (let i = 0; i < MAX_QUADS; i++) idx.set([4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 2, 4 * i + 1, 4 * i + 3], 6 * i);
    vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    ibo = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ibo);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, idx, gl.STATIC_DRAW);
    const layout = [[0, 2, 0], [1, 2, 2], [2, 2, 4], [3, 2, 6], [4, 4, 8], [5, 4, 12], [6, 4, 16]];
    for (const [loc, n, off] of layout) {
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, n, gl.FLOAT, false, FLOATS * 4, off * 4);
    }
    gl.bindVertexArray(null);
    quadVao = gl.createVertexArray();
    gl.useProgram(prog);
    gl.uniform1i(gl.getUniformLocation(prog, 'uT0'), 0);
    gl.uniform1i(gl.getUniformLocation(prog, 'uT1'), 1);
    gl.uniform1i(gl.getUniformLocation(prog, 'uT2'), 2);
    // Wrap modes as the layout numbers them: 4 clamp, 5 repeat, 6 mirror (0-2 the same, older numbering).
    for (const [k, m] of [[0, gl.CLAMP_TO_EDGE], [1, gl.REPEAT], [2, gl.MIRRORED_REPEAT]]) {
      const s = gl.createSampler();
      gl.samplerParameteri(s, gl.TEXTURE_WRAP_S, m);
      gl.samplerParameteri(s, gl.TEXTURE_WRAP_T, m);
      gl.samplerParameteri(s, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.samplerParameteri(s, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      samplers[k] = s;
    }
    white1 = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, white1);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255, 255]));
    return true;
  }

  // own: a texture of the game's layout bank, whose smaller levels are made as the game's picture shrunk
  // (glIconLevels) instead of by the browser.
  let levelScratch = null;
  function upload(src, srgb, own = false) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    const fmt = srgb ? gl.SRGB8_ALPHA8 : gl.RGBA8;
    gl.texImage2D(gl.TEXTURE_2D, 0, fmt, gl.RGBA, gl.UNSIGNED_BYTE, src);
    if (!own) { gl.generateMipmap(gl.TEXTURE_2D); return t; }
    // (its bytes read back through a 2D canvas, which keeps them premultiplied: the colour of a texel with no alpha is
    // lost there, and none is needed, as the levels weight each colour by its alpha)
    if (!levelScratch) levelScratch = document.createElement('canvas');
    const c = levelScratch;
    c.width = src.width;
    c.height = src.height;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.clearRect(0, 0, c.width, c.height);
    g.drawImage(src, 0, 0);
    const levels = glIconLevels(c.width, c.height, g.getImageData(0, 0, c.width, c.height).data, srgb);
    levels.forEach((l, i) => gl.texImage2D(gl.TEXTURE_2D, i + 1, fmt, l.w, l.h, 0, gl.RGBA, gl.UNSIGNED_BYTE, l.data));
    return t;
  }

  // A texture for an icon by name ('~w' textures are sRGB, '~s' plain data), from the image cache images.js keeps.
  // Its smaller levels are made here (glIconLevels) unless the browser's are the same: a '~s' or '~d' texture is white in
  // every texel and a '~r' one opaque, by the channel selector the game gives them (every one of the layout bank's
  // 896, 33 and 15, read 2026-12-20), so averaging the colours alone gives what weighting them by alpha would. Leaving
  // them to the browser is also needed: glIconLevels makes the transparent texels far from any colour black, and the
  // view cone (Nt_MapFovy_00~s, blend 'light') multiplies the map by its texture's colour even where the alpha is 0.
  // (Measured on the map's first view, 232 textures: making the levels of all of them took 90 to 120 ms; of the 97 left
  // to it, 950,000 texels, 25 to 34 ms and 4 to 5 ms of reading back, five runs, once per texture as it is first drawn.)
  function iconTexture(name) {
    const img = icon(name);
    if (!img) return null;
    let e = canvasTex.get(img);
    if (!e) {
      e = { tex: upload(img, name.endsWith('~w'), !/~[sdr]$/.test(name)), w: img.width, h: img.height };
      canvasTex.set(img, e);
    }
    return e;
  }
  // A texture for a picture (an <img> or a canvas, sRGB unless srgb is false: a texture of plain data, as a '~s' one);
  // version: a canvas redrawn since is uploaded again.
  function pictureTexture(src, version = 0, srgb = true) {
    let e = canvasTex.get(src);
    if (e && e.version === version) return e;
    if (e) gl.deleteTexture(e.tex);
    e = { tex: upload(src, srgb), w: src.width, h: src.height, version };
    canvasTex.set(src, e);
    return e;
  }
  // Whether a picture is on the GPU already (as pictureTexture would give it, with no upload).
  function hasTexture(src, version = 0) {
    const e = canvasTex.get(src);
    return !!e && e.version === version;
  }
  function release(src) {
    const e = canvasTex.get(src);
    if (e) { gl.deleteTexture(e.tex); canvasTex.delete(src); }
  }

  function resize(w, h, ratio) {
    dpr = ratio;
    viewW = w;
    viewH = h;
    const cw = Math.round(w * dpr), ch = Math.round(h * dpr);
    if (canvas.width !== cw || canvas.height !== ch) { canvas.width = cw; canvas.height = ch; }
    if (fboW !== cw || fboH !== ch) {
      // The game draws its map into a floating-point target (r11g11b10f, in the recomp's frame dump of 2026-11-15) and
      // writes the screen in 8-bit sRGB only at the end, so faint light over dark ground (the view cone's second fan
      // over the Depths' black: 1, 2, 3 ... 39 levels) rises one level at a time. An 8-bit target loses that: on this
      // PC's browser (ANGLE on Direct3D 11) even SRGB8_ALPHA8 kept 8 bits of LINEAR light, so the same fan came out as
      // 0, 13, 22, 28, 34 (2026-11-16, measured: white at 0.005 over black gave 13 where sRGB is 16). The same format
      // as the game's where the browser can draw into it, else half floats, else the sRGB target.
      const formats = gl.getExtension('EXT_color_buffer_float') ? [gl.R11F_G11F_B10F, gl.RGBA16F, gl.SRGB8_ALPHA8] : [gl.SRGB8_ALPHA8];
      for (const fmt of formats) {
        if (fbo) { gl.deleteFramebuffer(fbo); gl.deleteTexture(fboTex); }
        fboTex = gl.createTexture();
        gl.bindTexture(gl.TEXTURE_2D, fboTex);
        gl.texStorage2D(gl.TEXTURE_2D, 1, fmt, cw, ch);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        fbo = gl.createFramebuffer();
        gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
        gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, fboTex, 0);
        if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) === gl.FRAMEBUFFER_COMPLETE) { fboFormat = fmt; break; }
      }
      fboW = cw;
      fboH = ch;
    }
  }

  // ---- a frame

  function begin(w, h, ratio, clear) {
    resize(w, h, ratio);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.viewport(0, 0, fboW, fboH);
    gl.clearColor(clear[0], clear[1], clear[2], 1);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND);
    gl.useProgram(prog);
    gl.uniform2f(gl.getUniformLocation(prog, 'uView'), viewW, viewH);
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    quads = 0;
    batch = null;
  }

  function flush() {
    if (!quads || !batch) { quads = 0; return; }
    BLENDS[batch.blend](gl);
    for (let i = 0; i < 3; i++) {
      gl.activeTexture(gl.TEXTURE0 + i);
      gl.bindTexture(gl.TEXTURE_2D, batch.tex[i] || white1);
      gl.bindSampler(i, samplers[batch.wrap[i] || 0]);
    }
    gl.bufferSubData(gl.ARRAY_BUFFER, 0, data, 0, quads * 4 * FLOATS);
    gl.drawElements(gl.TRIANGLES, quads * 6, gl.UNSIGNED_INT, 0);
    quads = 0;
  }

  function use(tex, wrap, blend) {
    if (batch && quads < MAX_QUADS && batch.blend === blend && batch.tex[0] === tex[0] && batch.tex[1] === tex[1] &&
        batch.tex[2] === tex[2] && batch.wrap[0] === wrap[0] && batch.wrap[1] === wrap[1] && batch.wrap[2] === wrap[2]) return;
    flush();
    batch = { tex, wrap, blend };
  }

  // One quad: corners [x, y] in CSS pixels (top-left, top-right, bottom-left, bottom-right), uvs [3][8], colours.
  function put(corners, uvs, white, black, alpha, mode, tevAlpha, smaller = 0) {
    let o = quads * 4 * FLOATS;
    for (let v = 0; v < 4; v++) {
      data[o] = corners[2 * v]; data[o + 1] = corners[2 * v + 1];
      for (let t = 0; t < 3; t++) {
        const uv = uvs[t] || uvs[0];
        data[o + 2 + 2 * t] = uv[2 * v]; data[o + 3 + 2 * t] = uv[2 * v + 1];
      }
      data[o + 8] = white[0]; data[o + 9] = white[1]; data[o + 10] = white[2]; data[o + 11] = white[3];
      data[o + 12] = black[0]; data[o + 13] = black[1]; data[o + 14] = black[2]; data[o + 15] = black[3];
      data[o + 16] = alpha; data[o + 17] = mode; data[o + 18] = tevAlpha ? 1 : 0; data[o + 19] = smaller;
      o += FLOATS;
    }
    quads++;
  }

  const FULL_UV = [0, 0, 1, 0, 0, 1, 1, 1];
  const ONE = [1, 1, 1, 1], ZERO = [0, 0, 0, 0];

  // A plain picture (sRGB): x, y, w, h in CSS pixels; opts: alpha, blend, angle (radians about cx, cy), tint (linear).
  function picture(entry, x, y, w, h, opts = {}) {
    if (!entry) return;
    use([entry.tex, null, null], [0, 0, 0], opts.blend || 'normal');
    let c;
    if (opts.angle) {
      const cx = opts.cx, cy = opts.cy, cs = Math.cos(opts.angle), sn = Math.sin(opts.angle);
      const pt = (px, py) => [cx + (px - cx) * cs - (py - cy) * sn, cy + (px - cx) * sn + (py - cy) * cs];
      c = [...pt(x, y), ...pt(x + w, y), ...pt(x, y + h), ...pt(x + w, y + h)];
    } else {
      c = [x, y, x + w, y, x, y + h, x + w, y + h];
    }
    put(c, [opts.uv || FULL_UV], opts.tint || ONE, ZERO, opts.alpha == null ? 1 : opts.alpha, 4, false);
    if (quads >= MAX_QUADS) flush();
  }

  // A plain picture from corner (x0, y0) to corner (x1, y1), in CSS pixels, given as they are: two pictures given the
  // same edge meet on it exactly, with no pixel left between them or drawn by both (the map's tiles, mapgl.js
  // drawTilesGL). picture's x + w can land a hair off the next one's x.
  function rect(entry, x0, y0, x1, y1) {
    if (!entry) return;
    use([entry.tex, null, null], [0, 0, 0], 'normal');
    put([x0, y0, x1, y0, x0, y1, x1, y1], [FULL_UV], ONE, ZERO, 1, 4, false);
    if (quads >= MAX_QUADS) flush();
  }

  // A quad through a material of up to three textures (entries), as the icon layers are drawn: wraps 0 clamp, 1 repeat,
  // 2 mirror; uvs [3][8] by corner (top-left, top-right, bottom-left, bottom-right); mode as the fragment shader's.
  function material(entries, wraps, corners, uvs, white, black, alpha, mode, blend) {
    if (entries.some((e) => !e)) return;
    use(entries.map((e) => e.tex).concat([null, null, null]).slice(0, 3), wraps, blend);
    put(corners, uvs, white, black, alpha, mode, false);
    if (quads >= MAX_QUADS) flush();
  }

  // A texture SRT as the layout applies it: about the texture's centre, uv' = R S (uv - 0.5) + 0.5 + t.
  function srtUv(uv, srt) {
    if (!srt || (srt[0] === 0 && srt[1] === 0 && srt[2] === 0 && srt[3] === 1 && srt[4] === 1)) return uv;
    const r = srt[2] * Math.PI / 180, c = Math.cos(r), s = Math.sin(r);
    const out = new Array(8);
    for (let v = 0; v < 4; v++) {
      const u0 = (uv[2 * v] - 0.5) * srt[3], v0 = (uv[2 * v + 1] - 0.5) * srt[4];
      out[2 * v] = c * u0 - s * v0 + 0.5 + srt[0];
      out[2 * v + 1] = s * u0 + c * v0 + 0.5 + srt[1];
    }
    return out;
  }

  // A part's picture through its material, prepared once per look and frame (images.js layerLook gives L: color, black,
  // alpha, fade, tex, srts): its textures, wrap modes, UVs (the pane's, or projected from the pane's base at the
  // texture's own size), combiner mode and colours, for a w x h rectangle at px CSS pixels per layout pixel. Null
  // while a texture loads.
  function prepare(L, layer, w, h, px, blend) {
    const m = layer.mat;
    const names = m ? m.tex.slice() : [L.tex];
    names[0] = L.tex;
    const tex = [], wrap = [], uvs = [];
    for (let i = 0; i < Math.min(3, names.length); i++) {
      const e = iconTexture(names[i]);
      if (!e) return null;
      tex.push(e.tex);
      const wr = m && m.wrap[i] ? m.wrap[i][0] : 4;
      wrap.push(wr >= 4 ? wr - 4 : wr);
      const gen = m && m.gen[i] ? m.gen[i][1] : 0;
      let uv;
      if (gen === 4) {
        const tw = e.w * px, th = e.h * px;
        uv = [0.5 - w / 2 / tw, 0.5 - h / 2 / th, 0.5 + w / 2 / tw, 0.5 - h / 2 / th,
              0.5 - w / 2 / tw, 0.5 + h / 2 / th, 0.5 + w / 2 / tw, 0.5 + h / 2 / th];
      } else {
        uv = m && m.uv[gen] ? m.uv[gen] : FULL_UV;
      }
      uvs.push(srtUv(uv, (L.srts && L.srts[i]) || (m && m.srt[i])));
    }
    for (let i = tex.length; i < 3; i++) { tex.push(null); wrap.push(0); }
    const tev = m ? m.tev : [];
    const col = L.color, blk = L.black;
    return { tex, wrap, uvs, blend, w, h, mode: !tev.length ? 0 : tev.length === 2 ? 3 : tev[0][0] === 'Modulate' ? 6 : tev[0][0] !== 'Add' ? 1 : tev[0][1] === 'Modulate' ? 5 : 2,
             tevAlpha: !!(m && m.thr), alpha: L.alpha * L.fade,
             // (three textures: which stages take the smaller alpha, as the FS's mode 3 says; Modulate's alpha does)
             smaller: tev.length === 2 ? (tev[0][1] === 'Modulate' ? 1 : 0) | (tev[1][1] === 'Modulate' ? 2 : 0) : 0,
             white: [col[0] / 255, col[1] / 255, col[2] / 255, col[3] / 255],
             black: [blk[0] / 255, blk[1] / 255, blk[2] / 255, blk[3] / 255] };
  }

  // Draws a prepared picture with its top-left at (x0, y0), turned by angle about (cx, cy) if given, its alpha times
  // fade.
  function emit(q, x0, y0, angle, cx, cy, fade = 1) {
    use(q.tex, q.wrap, q.blend);
    const c = [x0, y0, x0 + q.w, y0, x0, y0 + q.h, x0 + q.w, y0 + q.h];
    if (angle) {
      const cs = Math.cos(angle), sn = Math.sin(angle);
      for (let i = 0; i < 8; i += 2) {
        const dx = c[i] - cx, dy = c[i + 1] - cy;
        c[i] = cx + dx * cs - dy * sn;
        c[i + 1] = cy + dx * sn + dy * cs;
      }
    }
    put(c, q.uvs, q.white, q.black, q.alpha * fade, q.mode, q.tevAlpha, q.smaller);
    if (quads >= MAX_QUADS) flush();
  }

  // ---- Hero's Path, as the game's map draws it (FootprintMgr and the map layout's VisitMark panes): the path's
  // segments are kept on the GPU (each a quad of two world points, widened on screen in the vertex shader, with its
  // point index so a playback can stop anywhere, the last segment cut at the playback's fraction), drawn as coverage
  // into an offscreen mask with a MAX blend so the lines make one shape (the game draws them into render targets,
  // where crossings are no brighter): red the pass of every layer, green the layer shown. The green is then blurred
  // for the glow, and one pass adds the three onto the map in the panes' colours.
  const LVS = `#version 300 es
  layout(location=0) in vec2 aA; layout(location=1) in vec2 aB; layout(location=2) in vec2 aSide;
  layout(location=3) in float aIdx;
  uniform vec2 uView; uniform vec4 uMap; uniform float uHalf, uMax, uPx;
  out float vKeep, vD;
  void main() {
    vec2 a = (aA - uMap.xy) * uMap.z + uView * 0.5, b = (aB - uMap.xy) * uMap.z + uView * 0.5;
    float k = clamp(uMax - (aIdx - 1.0), 0.0, 1.0);
    vKeep = k;
    b = mix(a, b, k);
    vec2 d = b - a; float l = length(d); d = l > 0.0001 ? d / l : vec2(1.0, 0.0);
    vec2 n = vec2(-d.y, d.x);
    vD = aSide.y * (uHalf + uPx);
    vec2 p = mix(a, b, aSide.x) + n * vD + d * (aSide.x * 2.0 - 1.0) * uHalf;
    gl_Position = vec4(p.x / uView.x * 2.0 - 1.0, 1.0 - p.y / uView.y * 2.0, 0.0, 1.0);
  }`;
  const LFS = `#version 300 es
  precision highp float;
  in float vKeep, vD; uniform vec4 uChan; uniform float uHalf, uPx; out vec4 o;
  void main() { if (vKeep <= 0.0) discard; o = uChan * clamp((uHalf - abs(vD)) / uPx + 0.5, 0.0, 1.0); }`;
  // A separable Gaussian blur of the mask's green, then the composite.
  const BFS = `#version 300 es
  precision highp float;
  in vec2 vUv; uniform sampler2D uT; uniform vec2 uStep; uniform float uSigma; out vec4 o;
  void main() {
    float s = 0.0, w = 0.0; int r = int(min(ceil(uSigma * 3.0), 40.0));
    for (int i = -40; i <= 40; i++) {
      if (i < -r || i > r) continue;
      float g = exp(-float(i * i) / (2.0 * uSigma * uSigma));
      s += texture(uT, vUv + uStep * float(i)).g * g; w += g;
    }
    o = vec4(0.0, s / w, 0.0, 1.0);
  }`;
  const CFS = `#version 300 es
  precision highp float;
  in vec2 vUv; uniform sampler2D uM, uG; uniform vec3 uBg, uFg, uGlow; out vec4 o;
  void main() {
    vec4 m = texture(uM, vUv); float g = texture(uG, vUv).g;
    o = vec4(uBg * m.r + uFg * m.g + uGlow * g, 1.0);
  }`;
  let lprog = null, bprog = null, cprog = null;
  const strips = new Map();          // key -> {vao, buf, count}
  const targets = [];                // the mask and two blur targets: {tex, fbo}
  let targetW = 0, targetH = 0;

  // segs: Float32Array of [ax, az, bx, bz, index] per segment (world units).
  function setLines(key, segs) {
    if (!lprog) lprog = program(LVS, LFS);
    const old = strips.get(key);
    if (old) { gl.deleteBuffer(old.buf); gl.deleteVertexArray(old.vao); }
    const n = segs.length / 5;
    const v = new Float32Array(n * 6 * 7);
    const corners = [[0, -1], [1, -1], [0, 1], [0, 1], [1, -1], [1, 1]];
    for (let i = 0, o = 0; i < n; i++) {
      for (const [sx, sy] of corners) {
        v[o++] = segs[5 * i]; v[o++] = segs[5 * i + 1]; v[o++] = segs[5 * i + 2]; v[o++] = segs[5 * i + 3];
        v[o++] = sx; v[o++] = sy; v[o++] = segs[5 * i + 4];
      }
    }
    const vaoL = gl.createVertexArray();
    gl.bindVertexArray(vaoL);
    const buf = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, buf);
    gl.bufferData(gl.ARRAY_BUFFER, v, gl.STATIC_DRAW);
    for (const [loc, k, off] of [[0, 2, 0], [1, 2, 2], [2, 2, 4], [3, 1, 6]]) {
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, k, gl.FLOAT, false, 28, off * 4);
    }
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    strips.set(key, { vao: vaoL, buf, count: n * 6 });
  }

  function ensureTargets() {
    // Also made when there are none yet: a window of no size (minimized) has fboW = targetW = 0 at the start, and
    // without targets the path's first draw threw and stopped the map's frame loop.
    if (targets.length && targetW === fboW && targetH === fboH) return;
    for (const t of targets) { gl.deleteFramebuffer(t.fbo); gl.deleteTexture(t.tex); }
    targets.length = 0;
    for (let i = 0; i < 3; i++) {
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RGBA8, fboW, fboH);
      for (const [k, v] of [[gl.TEXTURE_MIN_FILTER, gl.LINEAR], [gl.TEXTURE_MAG_FILTER, gl.LINEAR],
                            [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) {
        gl.texParameteri(gl.TEXTURE_2D, k, v);
      }
      const f = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, f);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      targets.push({ tex, fbo: f });
    }
    targetW = fboW;
    targetH = fboH;
  }

  // Starts the path's mask (cleared).
  function pathBegin() {
    flush();
    if (!bprog) { bprog = program(PVS, BFS); cprog = program(PVS, CFS); }
    ensureTargets();
    gl.bindFramebuffer(gl.FRAMEBUFFER, targets[0].fbo);
    gl.viewport(0, 0, fboW, fboH);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.enable(gl.BLEND);
  }

  // Draws a kept strip into the mask: the map centred on (cx, cz) at scale CSS pixels per unit, width in CSS
  // pixels, into the channels chan ([r, g, b, a], 0 or 1), up to point index max (fractional: the last segment cut).
  function pathLines(key, cx, cz, scale, width, chan, max = 1e9) {
    const st = strips.get(key);
    if (!st || !st.count) return;
    gl.useProgram(lprog);
    gl.uniform2f(gl.getUniformLocation(lprog, 'uView'), viewW, viewH);
    gl.uniform4f(gl.getUniformLocation(lprog, 'uMap'), cx, cz, scale, 0);
    gl.uniform1f(gl.getUniformLocation(lprog, 'uHalf'), width / 2);
    gl.uniform1f(gl.getUniformLocation(lprog, 'uPx'), 1 / dpr);
    gl.uniform1f(gl.getUniformLocation(lprog, 'uMax'), max);
    gl.uniform4f(gl.getUniformLocation(lprog, 'uChan'), chan[0], chan[1], chan[2], chan[3]);
    gl.blendEquation(gl.MAX);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.bindVertexArray(st.vao);
    gl.drawArrays(gl.TRIANGLES, 0, st.count);
    gl.blendEquation(gl.FUNC_ADD);
  }

  function fullscreen(p, out, tex) {
    gl.bindFramebuffer(gl.FRAMEBUFFER, out);
    gl.viewport(0, 0, fboW, fboH);
    gl.useProgram(p);
    tex.forEach((t, i) => { gl.activeTexture(gl.TEXTURE0 + i); gl.bindTexture(gl.TEXTURE_2D, t); gl.bindSampler(i, null); });
    gl.bindVertexArray(quadVao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  // Ends the mask and adds it onto the map: bg x red + fg x green + glow x green blurred by sigma CSS pixels
  // (colours linear, already times their panes' alphas).
  function pathEnd(bg, fg, glow, sigma) {
    gl.disable(gl.BLEND);
    gl.useProgram(bprog);
    gl.uniform1i(gl.getUniformLocation(bprog, 'uT'), 0);
    gl.uniform1f(gl.getUniformLocation(bprog, 'uSigma'), Math.max(0.5, sigma * dpr));
    gl.uniform2f(gl.getUniformLocation(bprog, 'uStep'), 1 / fboW, 0);
    fullscreen(bprog, targets[1].fbo, [targets[0].tex]);
    gl.uniform2f(gl.getUniformLocation(bprog, 'uStep'), 0, 1 / fboH);
    fullscreen(bprog, targets[2].fbo, [targets[1].tex]);
    gl.enable(gl.BLEND);
    gl.blendFunc(gl.ONE, gl.ONE);
    gl.useProgram(cprog);
    gl.uniform1i(gl.getUniformLocation(cprog, 'uM'), 0);
    gl.uniform1i(gl.getUniformLocation(cprog, 'uG'), 1);
    gl.uniform3f(gl.getUniformLocation(cprog, 'uBg'), bg[0], bg[1], bg[2]);
    gl.uniform3f(gl.getUniformLocation(cprog, 'uFg'), fg[0], fg[1], fg[2]);
    gl.uniform3f(gl.getUniformLocation(cprog, 'uGlow'), glow[0], glow[1], glow[2]);
    fullscreen(cprog, fbo, [targets[0].tex, targets[2].tex]);
    gl.useProgram(prog);
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
    batch = null;
  }

  function end() {
    flush();
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    gl.viewport(0, 0, fboW, fboH);
    gl.disable(gl.BLEND);
    gl.useProgram(present);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, fboTex);
    gl.bindSampler(0, null);
    gl.bindVertexArray(quadVao);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    gl.bindVertexArray(null);
  }

  return { init, begin, end, picture, rect, material, pictureTexture, hasTexture, iconTexture, release, prepare, emit, flush, setLines,
           pathBegin, pathLines, pathEnd,
           get ok() { return !!gl; }, get format() { return fboFormat; }, get failure() { return failure; } };
})();
