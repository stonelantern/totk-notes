// The map drawn with WebGL2, as the game draws its own: everything is blended in linear light (a floating-point render
// target as the game's, see resize), each icon layer through its material the way the game's layout shader does it (its textures, the
// pane's UVs or a projection from the pane, the texture SRTs and wrap modes, the combiner stages, then
// lerp(black, white, result) times the pane's alpha), and the result written out to the page in sRGB once a frame.
// Quads are batched by textures, wrap modes and blend, so a frame of a few thousand icons is a few dozen draws.
'use strict';

// Compiles and links WebGL2 programs for any of the page's contexts (the map's, the map-open effect's filter, the dragons',
// Autobuild's): the one helper, there were four copies (audit C75). pairs: [[vertex shader, fragment shader], ...]. All are begun
// before any is asked after, so the driver works on them side by side: the map's six are ready in 364 ms, where five took 434 one
// after another (a browser with nothing kept from before, 2026-12-25). Throws with the driver's log.
function glPrograms(gl, pairs) {
  const made = pairs.map(([vs, fs]) => {
    const p = gl.createProgram();
    const parts = [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]].map(([type, src]) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      gl.attachShader(p, s);
      return s;
    });
    gl.linkProgram(p);
    return { p, parts };
  });
  for (const { p, parts } of made) {
    if (gl.getProgramParameter(p, gl.LINK_STATUS)) continue;
    const bad = parts.find((s) => !gl.getShaderParameter(s, gl.COMPILE_STATUS));
    throw new Error(bad ? gl.getShaderInfoLog(bad) : gl.getProgramInfoLog(p));
  }
  return made.map((m) => m.p);
}
const glProgram = (gl, vs, fs) => glPrograms(gl, [[vs, fs]])[0];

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
  const canvasTex = new WeakMap();            // canvas / image element -> {tex, version} (a name's or an icon's picture: itself, nameTexture)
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
    // (sum: added as it is, each part already times its share: the map's cells, mapCell)
    sum: (g) => { g.blendEquation(g.FUNC_ADD); g.blendFunc(g.ONE, g.ONE); },
    // (over: a picture whose colours are already times its alpha: an icon's, iconPicture)
    over: (g) => { g.blendEquation(g.FUNC_ADD); g.blendFunc(g.ONE, g.ONE_MINUS_SRC_ALPHA); },
    // (wipe: nothing, whatever was there)
    wipe: (g) => { g.blendEquation(g.FUNC_ADD); g.blendFunc(g.ZERO, g.ZERO); },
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
  // (three textures), 4 a plain picture (colour x white, used for sprites), 7 the inside of a cell of the
  // map (mapCell: vBlack.z the level, 1.4 being 0.6 of level 1 and 0.4 of level 2), 8 its edge (vUv1 the place in the
  // cell, 0 to 1 and past it; vBlack the two levels' texels a side and which they are, vP.x the second one's part; vWhite 1
  // on the sides where the map ends), 9 the edges' sum put on the map (vBlack the map's ground), divided by the shares'
  // own sum, which rounding leaves a hair off one, 10 a line of a place's name (nameLine: its picture's green is how much
  // of a pixel the letters cover, its red how much their dark edge does; vWhite and vBlack those two's colours); z 1 for a
  // material with thresholding alpha interpolation (flag bit 18: the beam rings of the warp, the quest marker, an icon chosen and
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
    if (mode == 7) { o = vec4(textureLod(uT0, vUv0, vBlack.z).rgb, 1.0); return; }
    if (mode == 8) {
      vec4 side = vec4(vUv1, 1.0 - vUv1);
      vec4 s = max(clamp(side * vBlack.x + 0.5, 0.0, 1.0), vWhite), t = max(clamp(side * vBlack.y + 0.5, 0.0, 1.0), vWhite);
      float p = s.x * s.y * s.z * s.w * (1.0 - vP.x), q = t.x * t.y * t.z * t.w * vP.x;
      o = vec4(textureLod(uT0, vUv0, vBlack.z).rgb * p + textureLod(uT0, vUv0, vBlack.w).rgb * q, p + q);
      return;
    }
    if (mode == 9) {
      vec4 c = texelFetch(uT0, ivec2(gl_FragCoord.xy), 0);
      o = vec4(c.a > 0.98 ? c.rgb / c.a : c.rgb + vBlack.rgb * (1.0 - c.a), 1.0);
      return;
    }
    if (mode == 10) {
      vec2 part = textureLod(uT0, vUv0, 0.0).rg;
      float all = part.r + part.g;
      o = vec4((vBlack.rgb * part.r + vWhite.rgb * part.g) / max(all, 0.0001), all * vP.x);
      return;
    }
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
  // shader's log), or what the map has to do without: core.js writes it in the app's log, the only trace a player's report
  // can carry of it.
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
    // (with mapTexture's, nameTexture's and iconPicture's: one that does not compile stops the start, which says so, and not the
    // first tile. But not soundRing's: a driver that refuses that one has the map without the ornament, and the log says so)
    const map = [[VS, FS], [PVS, PFS], [PVS, HALF_FS], [PVS, NAME_FS], [PVS, ICON_FS]];
    try {
      [prog, present, halfProg, nameProg, iconProg, ringProg] = glPrograms(gl, [...map, [PVS, RING_FS]]);
    } catch (e) {
      [prog, present, halfProg, nameProg, iconProg] = glPrograms(gl, map);
      ringProg = null;
      failure = `no ring round a voice memory being told: ${e.message}`;
    }
    halfFbo = gl.createFramebuffer();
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

  // (w, h: the canvas's exact place in CSS pixels, view.js measureView: times the ratio they are whole screen pixels, so
  // the browser shows the canvas pixel for pixel, and a CSS pixel of the drawing is exactly `ratio` of its pixels)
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

  // ---- the map's tiles. The game's pictures run on across their borders (measured over all of them, docs/RESEARCH.md
  // "The tiles as one picture"): a zoom level is one picture, cut into cells (tiles, or a zoom-0 tile's pieces). Read cell by cell,
  // each was smoothed as if nothing lay past its edge, and a hard line stood along every border, which moved in whole
  // pixels while the map moved in fractions of one (the player, 2026-12-21). So that the cells give what the whole
  // picture would:
  //  - each is drawn half a texel past its borders and counts there by its share: smoothing between two texels is so much
  //    of the one and the rest of the other, and past a cell's edge its last texel goes on (clamped), so a cell fading
  //    out over the texel's width that joins it to the next, while the next fades in, gives that mix exactly. The
  //    shares of the cells at any place add up to one, so they are summed ('sum').
  //  - drawn smaller, a picture is read between two of its smaller levels, each with texels twice the size of the one
  //    before: each level fades over the width of its own texels (the shader's mode 8).
  //  - only that strip along a cell's borders is summed; its inside, all its own, is drawn at once. (Everything summed, a
  //    frame drawn without a graphics card took 120 ms, against 50 with the tiles side by side: 2026-12-21.)
  //  - those levels are made here (mapTexture): halving an odd size (375 to 187, 135 to 67), the browser reads one point
  //    for each new texel, which is a single texel in the middle of a picture and an even mix of two at its ends. A thin
  //    line in the middle counted twice or not at all (a bright column's light came out 2.0 times there, 1.0 at the
  //    ends, measured 2026-12-21), so each tile was broken lines in its middle and soft towards its borders.
  // levels: how many are kept. The map reads a level at 3.6 texels a pixel at most (3.0 to 0.84 pixels a unit, levelFor),
  // between its half and its quarter.
  const MAP_LEVELS = 3;
  let halfProg = null, halfFbo = null;
  // The target the edges are summed in, of 16-bit floats, copied onto the map once. The map's own (r11g11b10f, resize) has
  // 5 bits of precision for blue and 6 for red and green, and cuts off what does not fit: a border's pixels, written there
  // once for each part, came out up to 5 levels of 255 less blue than their neighbours on bright ground (2026-12-21).
  // It is kept empty between frames by wiping the strips that were used: clearing all of it each frame took 30 ms of 96
  // without a graphics card. sumUsed: a frame that stopped halfway left something in it.
  let sumFbo = null, sumTex = null, sumW = 0, sumH = 0, sumUsed = false;
  let edges = [];                             // the cells' edges, till mapEnd
  // Each texel the average of the ones it covers, a texel covered in part counting by that part, in linear light.
  const HALF_FS = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D uT; uniform vec4 uSize; out vec4 o;
  void main() {
    vec2 r = uSize.xy / uSize.zw, a = floor(gl_FragCoord.xy) * r, b = a + r;
    ivec2 p = ivec2(floor(a)), last = ivec2(uSize.xy) - 1;
    vec4 s = vec4(0.0);
    for (int j = 0; j < 4; j++) for (int i = 0; i < 4; i++) {
      ivec2 q = p + ivec2(i, j);
      vec2 c = max(min(vec2(q) + 1.0, b) - max(vec2(q), a), 0.0);
      if (c.x * c.y > 0.0) s += texelFetch(uT, min(q, last), 0) * (c.x * c.y);
    }
    o = s / (r.x * r.y);
  }`;
  function mapTexture(src) {
    const kept = canvasTex.get(src);
    if (kept) return kept;
    const tex = gl.createTexture(), w = src.width, h = src.height;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindSampler(0, null);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.texStorage2D(gl.TEXTURE_2D, MAP_LEVELS, gl.SRGB8_ALPHA8, w, h);
    gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, gl.RGBA, gl.UNSIGNED_BYTE, src);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.useProgram(halfProg);
    gl.uniform1i(gl.getUniformLocation(halfProg, 'uT'), 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, halfFbo);
    gl.bindVertexArray(quadVao);
    gl.disable(gl.BLEND);
    for (let k = 1; k < MAP_LEVELS; k++) {
      // (read from the level above alone, so that the one drawn into is not one that is read)
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_BASE_LEVEL, k - 1);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, k - 1);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, k);
      gl.viewport(0, 0, w >> k, h >> k);
      gl.uniform4f(gl.getUniformLocation(halfProg, 'uSize'), w >> (k - 1), h >> (k - 1), w >> k, h >> k);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_BASE_LEVEL, 0);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, MAP_LEVELS - 1);
    backToFrame();
    const e = { tex, w, h, version: 0 };
    canvasTex.set(src, e);
    return e;
  }

  // Back to the frame being drawn, from a texture made in the middle of it (its quads wait in `data`; flush sets their
  // textures and blend).
  function backToFrame() {
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.viewport(0, 0, fboW, fboH);
    gl.enable(gl.BLEND);
    gl.useProgram(prog);
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
  }

  // How a level of `texels` a cell's side is read at `per` texels a device pixel: between its smaller levels m and m + 1,
  // f of the second; n0 and n1 their texels a side; reach, how far past its borders a cell is drawn (of its side).
  function mapReading(texels, per) {
    const lod = Math.min(MAP_LEVELS - 1, Math.max(0, Math.log2(per))), m = Math.min(MAP_LEVELS - 2, Math.floor(lod));
    const f = Math.round((lod - m) * 256) / 256;      // (as finely as a graphics card mixes them itself, in a cell's inside)
    const n0 = texels >> m, n1 = texels >> (m + 1);
    return { m, f, n0, n1, reach: 0.5 / (f > 0 ? n1 : n0) };
  }

  // A cell from corner to corner (CSS pixels), read as `read` says (mapReading), between mapBegin and mapEnd. part: [u, v,
  // side] of the picture where the cell is only a part of it, a coarser level's standing in for one not loaded yet
  // (magnified, so read at its full size; its share is the cell's all the same). rim: [left, top, right, bottom], 1 where
  // the map ends: no neighbour.
  function mapBegin() { edges = []; }
  function mapCell(entry, x0, y0, x1, y1, read, rim, part) {
    // The places that matter across it and down it, 0 to 1 its own: where it starts to be drawn, its border, where the
    // inside begins and ends, the far border, where it stops.
    const g = read.reach, at = (lo, hi) => [lo ? 0 : -g, 0, lo ? 0 : g, hi ? 1 : 1 - g, 1, hi ? 1 : 1 + g];
    const u = at(rim[0], rim[2]), v = at(rim[1], rim[3]);
    // (its borders are the corners given, to the last bit: the next cell's are the same numbers)
    const X = u.map((k) => (k === 0 ? x0 : k === 1 ? x1 : x0 + (x1 - x0) * k)), Y = v.map((k) => (k === 0 ? y0 : k === 1 ? y1 : y0 + (y1 - y0) * k));
    const lods = [read.n0, read.n1, part ? 0 : read.m, part ? 0 : read.m + 1];
    const quad = (a, b, c, d, mode) => {      // from the a-th place across and b-th down to the c-th and d-th
      const cell = [u[a], v[b], u[c], v[b], u[a], v[d], u[c], v[d]];
      put([X[a], Y[b], X[c], Y[b], X[a], Y[d], X[c], Y[d]], [part ? cell.map((k, i) => part[i & 1] + part[2] * k) : cell, cell], rim,
          mode === 7 ? [0, 0, part ? 0 : read.m + read.f, 0] : lods, read.f, mode, false);
    };
    use([entry.tex, null, null], [0, 0, 0], 'normal');
    quad(2, 2, 3, 3, 7);
    if (quads >= MAX_QUADS) flush();
    edges.push({ tex: entry.tex, quad, X, Y });
  }
  // The four strips round the inside, as [a, b, c, d] of quad: as far as the cell is drawn, or up to its borders.
  const strips4 = (lo, hi) => [[lo, lo, 2, hi], [3, lo, hi, hi], [2, lo, 3, 2], [2, 3, 3, hi]];
  // bg (linear): the map's ground, for the share of a neighbour that has no picture at all yet.
  function mapEnd(bg) {
    flush();
    if (!edges.length) return;
    if (!sumFbo || sumW !== fboW || sumH !== fboH) {
      if (sumFbo) { gl.deleteFramebuffer(sumFbo); gl.deleteTexture(sumTex); }
      sumTex = gl.createTexture();
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, sumTex);
      gl.texStorage2D(gl.TEXTURE_2D, 1, fboFormat === gl.SRGB8_ALPHA8 ? gl.SRGB8_ALPHA8 : gl.RGBA16F, fboW, fboH);
      sumFbo = gl.createFramebuffer();
      gl.bindFramebuffer(gl.FRAMEBUFFER, sumFbo);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, sumTex, 0);
      sumW = fboW;
      sumH = fboH;
      sumUsed = true;
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, sumFbo);
    if (sumUsed) { gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT); }
    sumUsed = true;
    for (const e of edges) {
      use([e.tex, null, null], [0, 0, 0], 'sum');
      for (const s of strips4(0, 5)) e.quad(...s, 8);
      if (quads >= MAX_QUADS - 4) flush();
    }
    flush();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    use([sumTex, null, null], [0, 0, 0], 'normal');
    for (const { X, Y } of edges) {
      for (const [a, b, c, d] of strips4(1, 4)) put([X[a], Y[b], X[c], Y[b], X[a], Y[d], X[c], Y[d]], [FULL_UV], ONE, [bg[0], bg[1], bg[2], 0], 1, 9, false);
      if (quads >= MAX_QUADS - 4) flush();
    }
    flush();
    gl.bindFramebuffer(gl.FRAMEBUFFER, sumFbo);
    use([white1, null, null], [0, 0, 0], 'wipe');
    for (const { X, Y } of edges) {
      for (const [a, b, c, d] of strips4(0, 5)) put([X[a], Y[b], X[c], Y[b], X[a], Y[d], X[c], Y[d]], [FULL_UV], ONE, ZERO, 1, 4, false);
      if (quads >= MAX_QUADS - 4) flush();
    }
    flush();
    sumUsed = false;
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    edges = [];
  }

  // A picture laid over the map from corner to corner (CSS pixels), its outer `margin` (of its side) left out: what lies
  // past its edges, there for the smoothing alone (the Depths' covers, mapgl.js).
  function mapCover(entry, x0, y0, x1, y1, margin) {
    const a = margin, b = 1 - margin;
    use([entry.tex, null, null], [0, 0, 0], 'normal');
    put([x0, y0, x1, y0, x0, y1, x1, y1], [[a, a, b, a, a, b, b, b]], ONE, ZERO, 1, 4, false);
    if (quads >= MAX_QUADS) flush();
  }

  // ---- the places' names (markers.js labelPicture draws their text, mapgl.js drawLabelsGL puts them on the map). Each was a
  // picture of its text as fine as the screen, drawn where its place came, mostly at a fraction of a pixel, and it pulsed
  // as the map moved with Link (the player, 2026-12-21; docs/RESEARCH.md "The names, alike at every fraction of a pixel"):
  //  - a picture's colour and its alpha are smoothed apart, so between two texels a letter's edge took in the black of the
  //    empty one beside it: the name lost 5% of its light halfway from one pixel to the next, and had it back there.
  //  - it was sharp where its texels met the screen's pixels, and everywhere else the average of two or four of them.
  // So a name's picture has no colours: it holds how much of each texel the letters cover (green) and how much of it their
  // dark edge does (red), and the shader gives the two their colours (mode 10). Parts can be smoothed: the light is the same
  // wherever the name stands. And it is NAME_FINER times finer than the screen, with each texel already the average over
  // a pixel's width round it, taken twice (NAME_FS), so one reading gives a screen pixel what lies under it. Taken once,
  // single points of a moving name still flickered nearly twice as much. Twice, a name's edges are 6 to 7% crisper than they
  // were on average, and stay so within 5% wherever it stands (20% before; 10% were it two times finer instead of three).
  const NAME_FINER = 3;
  let nameProg = null, nameInk = null;
  // (the average of n texels, averaged over n texels again: n - |i| parts of n x n of the i-th texel either side, each way)
  const NAME_FS = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D uT; out vec4 o;
  void main() {
    const int n = ${NAME_FINER};
    vec4 s = vec4(0.0);
    for (int j = 1 - n; j < n; j++) for (int i = 1 - n; i < n; i++)
      s += texelFetch(uT, ivec2(gl_FragCoord.xy) + ivec2(i, j), 0) * float((n - abs(i)) * (n - abs(j)));
    o = s / float(n * n * n * n);
  }`;
  // A name's picture from its text as drawn on a canvas: on black, the letters in green, their dark edge under them in red,
  // with two texels and more of black all round.
  function nameTexture(src) {
    const tex = gl.createTexture(), w = src.width, h = src.height;
    gl.activeTexture(gl.TEXTURE0);
    gl.bindSampler(0, null);
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texStorage2D(gl.TEXTURE_2D, 1, gl.RG8, w, h);
    gl.bindFramebuffer(gl.FRAMEBUFFER, halfFbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    if (!nameInk) nameInk = gl.createTexture();         // (the text as drawn goes through this one, name after name)
    gl.bindTexture(gl.TEXTURE_2D, nameInk);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);        // (it has no smaller levels)
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, false);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, gl.RGBA, gl.UNSIGNED_BYTE, src);
    gl.useProgram(nameProg);
    gl.uniform1i(gl.getUniformLocation(nameProg, 'uT'), 0);
    gl.bindVertexArray(quadVao);
    gl.disable(gl.BLEND);
    gl.viewport(0, 0, w, h);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    backToFrame();
    const e = { tex, w, h };
    canvasTex.set(e, e);              // (release finds it by itself: its canvas is drawn over for the next name)
    return e;
  }
  // A line of a name: the strip of its picture w x h texels large from the row `row` down, its corner at (x, y) in CSS
  // pixels and `per` texels to one of them, its letters and their edge in these colours (linear).
  function nameLine(entry, x, y, row, w, h, per, color, edge) {
    const x1 = x + w / per, y1 = y + h / per;
    const u = w / entry.w, v0 = row / entry.h, v1 = (row + h) / entry.h;
    use([entry.tex, null, null], [0, 0, 0], 'normal');
    put([x, y, x1, y, x, y1, x1, y1], [[0, v0, u, v0, 0, v1, u, v1]], color, edge, 1, 10, false);
    if (quads >= MAX_QUADS) flush();
  }

  // ---- the icons kept as pictures (mapgl.js markerPicture): the Koroks, whose thin dark outline goes pale when their texture
  // is read smaller (core.js TYPES `crisp`), and the app's own, with a shadow or a halo (markers.js plainSprite,
  // shieldSprite). Each was a picture as fine as the screen: sharp where its texels met the screen's pixels, everywhere else
  // the average of two or four of them, so it pulsed as the map moved with Link. Its steps from pixel to pixel went from 69
  // to 115% of an exact drawing's for a Korok, from 51 to 252% for a Bubbul gem (2026-12-22, docs/RESEARCH.md "The icons kept as
  // pictures, alike at every fraction of a pixel").
  // So a picture is ICON_FINER times finer than the screen, and each of its texels is what a screen pixel with its middle
  // there shows: one reading gives a pixel its icon from wherever it stands. The colours are times their alpha, in linear
  // light: averaged apart from it, an edge would take in the colour of the empty texels beside it (glIconLevels).
  // What a pixel shows is the icon round its middle, weighed by the curve of Catmull and Rom, two pixels either way. A Korok
  // is as sharp by it as by the plain average of what lies under the pixel, which flickers nearly twice as much as it moves;
  // and each of the five kinds comes nearer to the game's own picture, as an eye sees it, than by that average or by the
  // names' way (which leaves a Korok softer than it was at rest). The curve of Lanczos, three pixels either way, comes nearer
  // still, but draws lighter lines beside a Korok's dark ones.
  // 4 times finer, a Korok's steps stay within 3% wherever it stands and a gem's within about 6 (11 at 175%); 3 times, a gem
  // loses up to a sixth of its own; 6 times brings the icons 2% nearer to their own pictures for more than twice the texels.
  const ICON_FINER = 4;
  let iconProg = null;
  // (one way at a time: along uStep, then the other way over what that left)
  const ICON_FS = `#version 300 es
  precision highp float; precision highp int;
  uniform sampler2D uT; uniform ivec2 uStep; out vec4 o;
  float curve(float x) {
    x = abs(x);
    return x < 1.0 ? (1.5 * x - 2.5) * x * x + 1.0 : ((2.5 - 0.5 * x) * x - 4.0) * x + 2.0;
  }
  void main() {
    const int n = ${ICON_FINER};
    ivec2 last = textureSize(uT, 0) - 1;
    vec4 s = vec4(0.0);
    for (int i = 1 - 2 * n; i < 2 * n; i++)
      s += texelFetch(uT, clamp(ivec2(gl_FragCoord.xy) + uStep * i, ivec2(0), last), 0) * curve(float(i) / float(n));
    o = s / float(n);
  }`;
  // The picture of an icon that paint(x, y) draws with its place at (x, y). box: how far it reaches from the place (left, top,
  // right, bottom; CSS pixels). x, y, w, h of what it gives: the picture's own, two pixels more all round, as far as the
  // curve spreads it. (Kept in 8 bits: they are sRGB's, and hold a halo's faintest light as half floats do.)
  function iconPicture(box, paint) {
    const per = dpr * ICON_FINER, room = 2 * ICON_FINER;
    const left = Math.floor(box[0] * per) - room, top = Math.floor(box[1] * per) - room;
    const w = Math.ceil(box[2] * per) + room - left, h = Math.ceil(box[3] * per) + room - top;
    flush();
    gl.activeTexture(gl.TEXTURE0);
    const wide = fboFormat === gl.SRGB8_ALPHA8 ? gl.SRGB8_ALPHA8 : gl.RGBA16F;        // (as the map's own: resize)
    const [drawn, across, tex] = [wide, wide, gl.SRGB8_ALPHA8].map((format) => {
      const t = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texStorage2D(gl.TEXTURE_2D, 1, format, w, h);
      return t;
    });
    const into = (t) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, t, 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, halfFbo);
    gl.viewport(0, 0, w, h);
    into(drawn);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.uniform2f(gl.getUniformLocation(prog, 'uView'), w / per, h / per);
    paint(-left / per, -top / per);
    flush();
    gl.uniform2f(gl.getUniformLocation(prog, 'uView'), viewW, viewH);
    gl.useProgram(iconProg);
    gl.uniform1i(gl.getUniformLocation(iconProg, 'uT'), 0);
    gl.bindVertexArray(quadVao);
    gl.disable(gl.BLEND);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindSampler(0, null);
    for (const [from, to, x, y] of [[drawn, across, 1, 0], [across, tex, 0, 1]]) {
      into(to);
      gl.bindTexture(gl.TEXTURE_2D, from);
      gl.uniform2i(gl.getUniformLocation(iconProg, 'uStep'), x, y);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    }
    gl.deleteTexture(drawn);
    gl.deleteTexture(across);
    backToFrame();
    const e = { tex, x: left / per, y: top / per, w: w / per, h: h / per };
    canvasTex.set(e, e);              // (release finds it by itself, as a name's)
    return e;
  }
  // An icon's picture with its place at (x, y), at k times its size.
  function iconAt(e, x, y, k = 1) {
    const x0 = x + e.x * k, y0 = y + e.y * k, x1 = x0 + e.w * k, y1 = y0 + e.h * k;
    use([e.tex, null, null], [0, 0, 0], 'over');
    put([x0, y1, x1, y1, x0, y0, x1, y0], [FULL_UV], ONE, ZERO, 1, 4, false);      // (a drawn texture's first row is its lowest)
    if (quads >= MAX_QUADS) flush();
  }

  // ---- the ring round the icon of a voice memory being told (voice.js drawVoiceTold): a line given by how far it is from the
  // middle at RING_POINTS places down one side, from the top to the bottom, the other side alike, with a glow, on a disc. Each
  // pixel goes by the nearest piece of the line, so it is sharp at any size, and no brighter where two pieces meet.
  // (RING_REACH: how many pieces to either side a pixel looks at. Those further on are too far away for even their glow, but in
  // the middle, where the portrait lies on it: measured against all of them, 2026-12-25)
  const RING_POINTS = 128, RING_REACH = 16;
  const ringLine = new Float32Array(2 * RING_POINTS);
  let ringProg = null;
  const RING_FS = `#version 300 es
  precision highp float; precision highp int;
  uniform vec4 uAt;                      // its middle (pixels from the bottom left), a unit in pixels, how much of it is there
  uniform vec4 uLine[${RING_POINTS / 2}];
  uniform vec4 uCore, uGlow;             // the line's light and half its width; its glow's and how wide that is (sigma)
  uniform vec2 uDisc;                    // radius, alpha
  out vec4 o;
  vec2 point(int i) { vec4 two = uLine[i >> 1]; return (i & 1) == 0 ? two.xy : two.zw; }
  void main() {
    vec2 p = (gl_FragCoord.xy - uAt.xy) / uAt.z;
    float r = length(p), d = 1000.0;
    p.x = max(abs(p.x), 0.0001);
    int at = int(atan(p.x, p.y) / 3.14159265 * ${RING_POINTS - 1}.0);
    int first = max(at - ${RING_REACH}, 0), last = min(at + ${RING_REACH + 1}, ${RING_POINTS - 1});
    vec2 a = point(first);
    for (int i = first; i < last; i++) {
      vec2 b = point(i + 1), along = b - a, v = p - a;
      d = min(d, length(v - along * clamp(dot(v, along) / dot(along, along), 0.0, 1.0)));
      a = b;
    }
    float line = clamp((uCore.w - d) * uAt.z + 0.5, 0.0, 1.0);
    float glow = max(exp(-d * d / (2.0 * uGlow.w * uGlow.w)) - 0.0111, 0.0);          // (nothing left of it at 3 sigma)
    float disc = uDisc.y * clamp((uDisc.x - r) * uAt.z + 0.5, 0.0, 1.0);
    o = vec4(mix(uGlow.rgb * glow, uCore.rgb, line), max(line, disc)) * uAt.w;
  }`;
  // x, y: its middle, and k its unit (CSS pixels); radii: the line, RING_POINTS of them in units; look: { core: [r, g, b, half the
  // line's width], glow: [r, g, b, sigma], disc: [radius, alpha] }, in linear light and units; there: how much of it is there, 0 to 1.
  function soundRing(x, y, k, radii, { core, glow, disc }, there) {
    if (!ringProg) return;
    flush();
    let far = disc[0];
    for (let i = 0; i < RING_POINTS; i++) {
      const turn = Math.PI * i / (RING_POINTS - 1), r = radii[i];
      ringLine[2 * i] = r * Math.sin(turn);
      ringLine[2 * i + 1] = r * Math.cos(turn);
      if (r > far) far = r;
    }
    const px = k * dpr, cx = x * dpr, cy = fboH - y * dpr, half = Math.ceil((far + 3 * glow[3]) * px) + 1;
    const at = (name) => gl.getUniformLocation(ringProg, name);
    gl.useProgram(ringProg);
    gl.bindVertexArray(quadVao);
    gl.viewport(Math.floor(cx) - half, Math.floor(cy) - half, 2 * half, 2 * half);
    gl.uniform4f(at('uAt'), cx, cy, px, there);
    gl.uniform4fv(at('uLine'), ringLine);
    gl.uniform4fv(at('uCore'), core);
    gl.uniform4fv(at('uGlow'), glow);
    gl.uniform2fv(at('uDisc'), disc);
    BLENDS.over(gl);
    gl.drawArrays(gl.TRIANGLES, 0, 3);
    backToFrame();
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

  return { init, begin, end, picture, mapTexture, mapReading, mapBegin, mapCell, mapEnd, mapCover, NAME_FINER, nameTexture, nameLine, ICON_FINER, iconPicture, iconAt, RING_POINTS, soundRing, material, pictureTexture, hasTexture, iconTexture, release, prepare, emit, flush, setLines,
           pathBegin, pathLines, pathEnd,
           get ok() { return !!gl; }, get format() { return fboFormat; }, get failure() { return failure; } };
})();
