// An Autobuild build drawn from its parts' models (server: /api/autobuild/part*, app/partmodel.py), for a build the
// game has no picture of (a code pasted from another player). Each object's model stands where its record's first
// matrix puts it (autobuild.py placements).
//
// Drawn the way the game draws its own build pictures (docs/RESEARCH.md 'How the game draws a build's picture' and 'The lighting',
// read from frame dumps of the Autobuild menu, 2026-11-16): a view of its own at a fifth of the game's output size, a
// G-buffer packed as the game's material shaders pack it (albedo; the normal in two bytes with its signs, the gloss from
// the normal map's blue; metalness; emission), lit by a transcription of the game's first lighting shader
// (7b00a8395fc831d1: a sky/ground hemisphere light, the directional light with a shadow map, GGX highlights, reflections
// of a sky cube, a warm rim on some edges) with its constants read from the game, the game's tone map, then resampled to
// 320 x 180 (twice that for the page, from twice the game's size, for smooth edges) and sRGB-encoded as the game's
// Draft_NNN.png pictures are.

// The game's capture light for build pictures (Component/CaptureParam/CaptureLight/Draft): a directional light and a
// hemisphere light. The lighting shader's constant buffer c9 holds these scaled by their intensities: c9[5] the
// directional colour x 5.5, c9[1] and c9[2] the sky and ground colours x 1.5 (equal in the frame dumps).
const BUILD_LIGHT = {
  dir: [0.4773, -0.5736, -0.6657], dirColor: [1.0, 0.95, 0.75], dirIntensity: 5.5,
  sky: [0.6, 0.75, 1.0], ground: [1.0, 0.88, 0.67], hemiIntensity: 1.5,
};
// The constants of the lighting shader not in the dump's listing, read: its own bank c1 from the recomp's
// shader-programs.bin (the program record whose c1 fits every use: offset 4493680), and c13[31].w (4, the hemisphere
// light's saturation under ambient occlusion) from the running game's memory while the menu drew a picture.
const BUILD_C1 = { normalOffset: 0.005, shadowBias: -0.001, aoDiffuse: 0.9, roughFloor: 0.01, f0: 0.04, aoSpec: 0.85 };
// Emission colour x strength of the glowing materials, as the game hands them to its G-buffer shaders (their constant
// buffer c11[12].rgb x c11[30].y, read from the running game's memory while the Autobuild menu drew Draft_008,
// 2026-11-16). They are not in the models' material parameters, and where the game takes them from was not found; a
// material not listed here glows by its emission map x the colour in its parameters (floats 64 to 66, the 17th vec4)
// x 0.4, a fallback that matches the listed Zonai light only.
const BUILD_EMISSION_READ = {
  Mt_SpObj_ZonauLight_A: [0.09 * 0.4, 1 * 0.4, 0],
  Mt_SpObj_ZonauLightPowerYellow_A: [1 * 0.5, 0.45 * 0.5, 0],
  Mt_SpObj_ZonauLightPowerGreen_A: [0.09 * 0.8, 0.8 * 0.8, 0],
  // A Korok friend's lantern (its backpack, partmodel.korok_export): the backpack's NightGlow_fsp gives it (1, 0.3,
  // 0.08) x 5.284 (its first frame; it flickers 5.28 to 6.14), and the frame dump of a Korok friend by day
  // (2026-11-24) has the lantern glowing orange in the emission target (tone-mapped 0.79, 0.54, 0.24), so it plays by
  // day too. (Its own shader was not read: the emission map's red is taken as for the materials above.)
  Mt_Lanthanum: [1 * 5.284, 0.3 * 5.284, 0.08 * 5.284],
};
// Materials drawn by a shader of their own. The Key Crystal's (3c606ea9b911f8fe) tints its albedo by c11[12] (0.09, 1,
// 0.9, from the frame dump) and cuts it out by a dissolve texture, not by the albedo's alpha; the rest of it (a parallax
// layer, a glow at its rim) uses constants past those the dump lists, not read: so it is drawn tinted and whole, its
// glow left out (APPROXIMATE).
// The Control Stick's shaft and white rocket are drawn by the variant that writes metalness 1 (26328d3a8a38ad63; its
// textures in the dump are those two materials': Metal_ZonauParts_A's 128-pixel normal map, Rock_ZonauWhiteRocket_A's);
// the material option that picks the variant is a hashed name, not decoded, so these are kept by material and albedo.
// Layered materials (G-buffer shaders 9ff2037c6a0abffb, the Hover Stone's panel, and bf10feafc81cb7c4, the Ancient
// Ball's band; frame 2250 of cache/work/build_capture/dump2250, 2026-11-17): where the first albedo's alpha is low (times
// the vertex colour's alpha) a second albedo shows, seen through a height map (parallax), and glows: emission =
// weight^4 x the emission map x a colour x a strength. Their constants (c11, read from the running game's memory, two
// or three copies agreeing): colour c11[13], strength c11[30].z, exponent c11[30].w, the two parallax scales c11[25].zw
// and c11[26].xy; c11[12], c11[30].y and c11[31].y, which the shader also uses, are 1 for both (left out). The
// Ancient Ball's strength changes from frame to frame (6.76 and 7.60 read): their mean is used.
// Keyed by material and albedo: the same material name stands for other materials in other models.
const BUILD_LAYER_READ = {
  'Mt_Rock_ZonauPartsGreenDeep_A|Rock_FloatingStone_C_Alb': { colour: [0, 0.83, 0.39], strength: 1, exp: 4, p1: [0.3, -0.3], p2: [0.3, -0.3] },
  'Mt_SwitchLight_11|DgnObj_Small_AncientBallLPattern_A_Alb': { colour: [1, 0.5, 0.05], strength: 7.18, exp: 4, p1: [0.3, -0.3], p2: [0.1, -0.1] },
};
// Decals the game draws with its vertex-weighted decal shader (4c968d68f3107269 in frame 2250 of dump2250: the Hover
// Stone's edge); the others are weighed by their albedo's alpha, as f41e0c9df32c4989 does.
const BUILD_DECAL_VERTEX = new Set(['Mt_Rock_ZonauPartsGreenDeep_bld_A|Rock_FloatingStone_C_Alb']);
const BUILD_MATERIAL_READ = {
  Mt_KeyCrystal: { tint: [0.09, 1, 0.9], cut: false },
  'Mt_Metal_ZonauParts_A|Metal_ZonauParts_A_Alb': { metal: 1 },
  'phong27|Rock_ZonauWhiteRocket_A_Alb': { metal: 1 },
  // The Hover Stone's gear head, drawn by that variant in frame 2250 of dump2250 (its 256-pixel albedo, 128-pixel normal map).
  'Mt_Metal_ZonauGearHead_A|Metal_ZonauGearHead_A_Alb': { metal: 1 },
};
// The framing of a build without its own camera (a code from before codes carried one), fitted on the outlines of the
// game's own pictures (2026-11-10): seen from the front, 24 degrees from above, with an almost flat lens, the record's
// box filling 85% of the height and 80% of the width. Overlap with the game's outlines 0.87 on 22 builds.
let BUILD_CAM = { yaw: 0, pitch: 24, fov: 3, fill: 0.85, fillx: 0.8 };
const BUILD_FOV = 5;          // the game's picture camera: a 5 degree tall perspective view (autobuild.py CAMERA)
// The drawing handed to the page: twice the game's 320 x 180 (the cards show it up to 320 page pixels wide, which is
// 480 to 640 screen pixels on a high-density screen), resampled from the picture drawn at the game's own size, after
// the game's own anti-aliasing (B3_FXAA_FS). BUILD_SUPER draws at that many times the game's size instead (the
// lighting's one-pixel steps kept in the game's pixels). Measured 2026-11-16 against the game's 4K pictures of the 25
// builds (mean |Laplacian| of the luma at 320 x 180, the app's over the game's): at 1, 0.93 inside the builds and 0.77
// along their outlines, interior error 23.6 levels rms; at 2, about 1.0 and 0.85 but a larger error, more so along
// the outlines: so 1, as the game.
const BUILD_W = 640, BUILD_H = 360;
let BUILD_SUPER = 1;
// The size the game draws a picture at: a fifth of its output (256 x 144 at 1280 x 720, 768 x 432 at 3840 x 2160),
// from the game's settings (server: /api/autobuild/picturesize); this until it is known. Checked 2026-11-16: the
// pictures the game redrew at 3840 x 2160 have about 2.3 times the pixel-to-pixel detail of the same builds' pictures
// drawn at 1280 x 720, and the app's drawings match them at 768 x 432 (0.93 of their detail), not at 256 x 144 (0.4).
let BUILD_SIZE = [768, 432];
// The shadow map: the game's is 416 square at 256 x 144 and 1232 at 768 x 432 (its framing, a perspective view of
// the light fitted to the build, was not worked out: docs/RESEARCH.md); this one is square, 416/144 of the picture's height (1248
// at 768 x 432, where the game's is 1232), and frames the build's box from the light's direction (APPROXIMATE framing).
const BUILD_SHADOW_PER_HEIGHT = 416 / 144;

const build3d = { failed: 0, gl: null, canvas: null, progs: null, parts: new Map(), textures: new Map(), targets: null, env: null,
                  sizeAsked: null };

const B3_QUAD_VS = GL_FULLSCREEN_VS;     // (gl.js; its passes read gl_FragCoord, not vUv)

// The G-buffer: what the game's material shaders write (e87028127d719c3a and its variants, read 2026-11-16).
const B3_GBUF_VS = `#version 300 es
  layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec2 aUv; layout(location=3) in vec4 aTan;
  layout(location=4) in vec2 aUv1; layout(location=5) in float aCa;
  uniform mat4 uView; uniform mat4 uProj; uniform mat4 uModel;
  out vec3 vNrm; out vec4 vTan; out vec2 vUv; out float vDepth; out vec2 vUv1; out float vCa; out vec3 vView;
  void main() {
    vec4 vp = uView * uModel * vec4(aPos, 1.0);
    mat3 m = mat3(uView) * mat3(uModel);
    vNrm = m * aNrm; vTan = vec4(m * aTan.xyz, aTan.w); vUv = aUv; vDepth = -vp.z; vUv1 = aUv1; vCa = aCa; vView = vp.xyz;
    gl_Position = uProj * vp;
  }`;
const B3_GBUF_FS = `#version 300 es
  precision highp float; precision highp int;
  in vec3 vNrm; in vec4 vTan; in vec2 vUv; in float vDepth; in vec2 vUv1; in float vCa; in vec3 vView;
  uniform sampler2D uAlb; uniform sampler2D uNrmMap; uniform sampler2D uMtl; uniform sampler2D uEmmMap;
  uniform sampler2D uAlb2; uniform sampler2D uHeight; uniform int uLayer; uniform vec4 uLayerP; uniform vec2 uLayerExp;
  uniform int uCut; uniform int uMetalMode; uniform int uHasEmm; uniform vec3 uEmmColor; uniform int uSilhouette; uniform vec3 uTint; uniform int uDecal; uniform int uDecalVertex;
  uniform sampler2D uGAlb; uniform sampler2D uGNrm; uniform sampler2D uGEmm;
  layout(location=0) out vec4 oAlb; layout(location=1) out vec4 oNrm; layout(location=2) out vec4 oEmm; layout(location=3) out vec4 oDepth;
  void main() {
    vec4 a = texture(uAlb, vUv);
    if (uCut == 1 && a.a < 0.5) discard;          // c11[33].z: the alpha test of a 'mask' material
    // A decal's weight (the game's decal shaders, frame 2250 of dump2250): the albedo's alpha (f41e0c9df32c4989), or for
    // the decals seen drawn by 4c968d68f3107269 (BUILD_DECAL_VERTEX) the vertex colour's alpha; discarded at 0.
    float dw = uDecalVertex == 1 ? vCa : a.a;
    if (uDecal == 1 && dw <= 0.0) discard;
    vec3 nm = texture(uNrmMap, vUv).rgb;
    // The normal map: red and green (v * 255 - 128) / 127 in the tangent frame, the bitangent cross(n, t) x the sign
    // the tangent carries; the result normalized.
    float tx = nm.r * 2.007874 - 1.007874, ty = nm.g * 2.007874 - 1.007874;
    float tz = sqrt(clamp(1.0 - (tx * tx + ty * ty), 0.0, 1.0));
    vec3 n = normalize(vNrm), t = vTan.xyz;
    vec3 N = normalize(n * tz + t * tx + cross(n, t) * (ty * vTan.w));
    // Packed as the game packs it: |x| and |y| scaled so that z = 1 - 2 (x^2 + y^2), their signs in bits 1 and 0 of
    // the third byte, whose bits 2 to 7 are the ambient occlusion (all set: none); the gloss (the normal map's blue)
    // in bits 2 to 7 of the fourth, bit 0 set.
    float k = sqrt(max(0.0, N.z * -0.5 + 0.5) / max(N.x * N.x + N.y * N.y, 1e-12));
    int bits = 252 | (N.x > 0.0 ? 2 : 0) | (N.y > 0.0 ? 1 : 0);
    int gloss = (int(nm.b * 255.0) & 252) | 1;           // Trunc, as the game's shader
    oNrm = vec4(k * abs(N.x), k * abs(N.y), float(bits) / 255.0, float(gloss) / 255.0);
    // The albedo's fourth byte: the metalness in bits 3 to 7 (0, the metal map's, or all of it), bit 2 set, bit 0 for
    // a glowing material (the lighting's alpha, unused here).
    int metal = uMetalMode == 1 ? 248 : (uMetalMode == 2 ? (int(texture(uMtl, vUv).r * 255.0) & 248) : 0);
    int flags = metal | 4 | (uHasEmm == 1 ? 1 : 0);
    vec3 alb = a.rgb;
    // Emission: the map's red (read r r r r) x its alpha x the colour x the strength.
    float e = uHasEmm == 1 ? texture(uEmmMap, vUv).r : 0.0;
    vec3 emm = e * e * uEmmColor;
    if (uLayer == 1) {
      // The layered materials (BUILD_LAYER_READ): the view in the tangent frame shifts the second UVs by the height.
      vec3 V = normalize(vView);
      vec2 tv = vec2(dot(t, V), dot(cross(n, t), V));
      vec2 uv1 = vUv1 + tv * texture(uHeight, vUv1).r * uLayerP.xy;
      vec2 uv2 = vUv1 + tv * texture(uHeight, uv1).r * uLayerP.zw;
      float w = clamp(vCa * (1.0 - a.a), 0.0, 1.0);
      alb = mix(a.rgb, texture(uAlb2, uv1).rgb, w);
      emm = pow(w, uLayerExp.x) * texture(uEmmMap, uv2).r * uEmmColor * uLayerExp.y;
    }
    oAlb = vec4(uSilhouette == 1 ? vec3(1.0) : alb * uTint, float(flags) / 255.0);
    oEmm = vec4(emm, 1.0);
    oDepth = vec4(vDepth, 0.0, 0.0, 1.0);
    if (uDecal == 1 && dw < 1.0) {
      // Under 1 the decal is mixed with the surface, read from copies of the G-buffer as the game reads its own: the
      // albedo and the normal (decoded, mixed, normalized) by the weight, the gloss toward the decal's, the metalness
      // the surface's x (1 - weight), the ambient occlusion toward 1, the emission (a decal with its own) toward the
      // decal's. At 1, the decal's own values (metalness 0).
      ivec2 px = ivec2(gl_FragCoord.xy);
      vec4 sa = texelFetch(uGAlb, px, 0), sn = texelFetch(uGNrm, px, 0);
      int sb = int(sn.z * 255.0 + 0.5), sf = int(sa.a * 255.0 + 0.5);
      float r2 = sn.x * sn.x + sn.y * sn.y, q = sqrt(max(0.0, 1.0 - r2));
      vec3 Ns = vec3(sn.x * q * ((sb & 2) != 0 ? 2.0 : -2.0), sn.y * q * ((sb & 1) != 0 ? 2.0 : -2.0), 1.0 - 2.0 * r2);
      vec3 Nm = normalize(mix(Ns, N, dw));
      float km = sqrt(max(0.0, Nm.z * -0.5 + 0.5) / max(Nm.x * Nm.x + Nm.y * Nm.y, 1e-12));
      float sgloss = float(int(sn.w * 255.0 + 0.5) & 252) / 252.0;
      float gm = mix(sgloss, nm.b, dw);
      float ao = float(sb & 252) / 252.0;
      int mbits = 252 & int(sqrt(ao * ao * (1.0 - dw) + dw) * 255.0);
      int nbits = mbits | (Nm.x > 0.0 ? 2 : 0) | (Nm.y > 0.0 ? 1 : 0);
      oNrm = vec4(km * abs(Nm.x), km * abs(Nm.y), float(nbits) / 255.0, float((252 & int(gm * 255.0)) | 1) / 255.0);
      float smetal = float(sf & 248) * 0.0040323 * (1.0 - float(sf & 2) * 0.5);
      oAlb = vec4(mix(sa.rgb, oAlb.rgb, dw), float((int(smetal * (1.0 - dw) * 255.0) & 248) | 4 | (sf & 1)) / 255.0);
      vec3 se = (sf & 1) != 0 ? texelFetch(uGEmm, px, 0).rgb : vec3(0.0);
      oEmm = vec4(uHasEmm == 1 ? mix(se, emm, dw) : texelFetch(uGEmm, px, 0).rgb, 1.0);
    } else if (uDecal == 1 && uHasEmm == 0) {
      oEmm = vec4(texelFetch(uGEmm, ivec2(gl_FragCoord.xy), 0).rgb, 1.0);
    }
  }`;

// The shadow map. A cut-out material is cut out here too (the game's shadow pass has an alpha-tested pipeline with the
// albedo for those, 96b70183aa982f32).
const B3_SHADOW_VS = `#version 300 es
  layout(location=0) in vec3 aPos; layout(location=2) in vec2 aUv; uniform mat4 uLight; uniform mat4 uModel; out vec2 vUv;
  void main() { vUv = aUv; gl_Position = uLight * uModel * vec4(aPos, 1.0); }`;
const B3_SHADOW_FS = `#version 300 es
  precision highp float; in vec2 vUv; uniform sampler2D uAlb; uniform int uCut; out vec4 o;
  void main() { if (uCut == 1 && texture(uAlb, vUv).a < 0.5) discard; o = vec4(1.0); }`;

// The game's lighting shader 7b00a8395fc831d1 (cache/work/build_capture/dec_7b00a8395fc831d1.txt), line for line; the
// numbers in the comments are its value ids. Positions are in view space, in metres; the linear depth is the view
// depth (the game stores (d - near) / (far - near) and scales it back with c4[16].x and c4[14].x).
const B3_LIGHT_FS = `#version 300 es
  precision highp float; precision highp int; precision highp sampler2DShadow;
  uniform sampler2D uAlb; uniform sampler2D uNrm; uniform sampler2D uEmm; uniform highp sampler2D uDepth;
  uniform sampler2DShadow uShadow; uniform samplerCube uEnv;
  uniform vec2 uSize; uniform vec2 uTan; uniform float uFar; uniform vec3 uUp; uniform vec3 uLdir;
  uniform vec3 uSky; uniform vec3 uGround; uniform vec3 uDirCol; uniform vec3 uW0; uniform vec3 uW1; uniform vec3 uW2;
  uniform mat4 uShadowM; uniform float uShadowBias; uniform float uNormalOffset; uniform float uPx;
  out vec4 o;
  float depthAt(ivec2 p) { return texelFetch(uDepth, clamp(p, ivec2(0), ivec2(uSize) - 1), 0).r; }
  float depthLin(vec2 q) {                    // the game samples its linear depth with a bilinear filter
    vec2 f = q - 0.5; vec2 i = floor(f); vec2 w = f - i; ivec2 a = ivec2(i);
    return mix(mix(depthAt(a), depthAt(a + ivec2(1, 0)), w.x), mix(depthAt(a + ivec2(0, 1)), depthAt(a + ivec2(1, 1)), w.x), w.y);
  }
  vec3 posAt(vec2 q, float d) { vec2 c = q / uSize * 2.0 - 1.0; return vec3(uTan.x * c.x * d, uTan.y * c.y * d, -d); }
  void main() {
    ivec2 px = ivec2(gl_FragCoord.xy); vec2 q = gl_FragCoord.xy;
    float d0 = depthAt(px);                                       // 496
    if (d0 >= uFar) { o = vec4(0.0); return; }
    vec4 g = texelFetch(uNrm, px, 0);                            // 368
    vec4 alb = texelFetch(uAlb, px, 0);                          // 939
    int nb = int(g.z * 255.0 + 0.5);                             // 470
    float r2 = g.y * g.y + g.x * g.x;                             // 476
    float s = sqrt(max(0.0, 1.0 - r2));                           // 487
    vec3 n = vec3(g.x * s * ((nb & 2) != 0 ? 2.0 : -2.0), g.y * s * ((nb & 1) != 0 ? 2.0 : -2.0), 1.0 - 2.0 * r2);  // 549 554 563
    vec3 P = posAt(q, d0);                                        // 535 540 534
    vec3 eR = posAt(q + vec2(1.0, 0.0), depthAt(px + ivec2(1, 0))) - P;    // 561 631 544: the pixel to the right
    vec3 eB = posAt(q + vec2(0.0, -1.0), depthAt(px + ivec2(0, -1))) - P;  // 620 570 624: the pixel below
    vec3 c = vec3(eB.z * eR.y - eB.y * eR.z, eB.x * eR.z - eB.z * eR.x, eB.y * eR.x - eB.x * eR.y);   // 733 691 788
    float ic = -inversesqrt(dot(c, c));                          // 812
    vec2 rd = vec2(c.x * ic + n.x, c.y * ic + n.y); rd *= inversesqrt(dot(rd, rd));   // 847 850
    // Shadow: the point moved 5 mm along its normal, its depth biased and rounded to the map's 16 bits.
    vec4 sc = uShadowM * vec4(P + n * uNormalOffset, 1.0);
    float zr = floor(clamp(sc.z / sc.w + uShadowBias, 0.0, 1.0) * 65535.0 + 0.5) / 65535.0;   // 1145
    float sh = texture(uShadow, vec3(sc.xy / sc.w, zr));          // 1209 (four taps at one place: c9[52] = 0)
    vec3 V = P * inversesqrt(dot(P, P));                          // 806 809 823
    float nv = dot(n, V);                                         // 832
    vec3 R = V - 2.0 * n * nv;                                    // 844 855 860
    vec3 Rw = vec3(dot(R, uW0), dot(R, uW1), dot(R, uW2));        // 879 892 905
    float gl = float(int(g.w * 255.0 + 0.5) & 252);              // 919
    float rough = gl * (-1.0 / 252.0) + 1.0;                      // 932
    vec3 env = textureLod(uEnv, vec3(Rw.x, Rw.y, -Rw.z), rough * 3.0).rgb;   // 966
    float NoV = clamp(-nv, 0.0, 1.0);                            // 972
    vec3 H = normalize(V + uLdir);                               // 1025 1031 1042
    float NL = clamp(-dot(n, uLdir), 0.0, 1.0);                  // 1063
    float NH = clamp(-dot(n, H), 0.0, 1.0);                      // 1091
    float a = clamp(rough * rough + 0.01, 0.0, 1.0), a2 = a * a; // 1120 1127
    float t = dot(n, uUp) * 0.5 + 0.5;                           // 1222
    float kh = rough * 0.5 + 0.5; float kk = kh * 0.5 * kh;       // 1224 1228
    float D = NH * NH * (a2 - 1.0) + 1.0;                        // 1234
    float G1 = D * kk, G2 = D - D * kk;                          // 1237 1242
    int fl = int(alb.a * 255.0 + 0.5);                           // 1247
    float sssOn = float(fl & 2) * 0.5, m8 = float(fl & 248) * 0.0040323;   // 1267 1273
    float sss = sssOn * m8, metal = m8 - sssOn * m8;             // 1276 1283
    vec3 hemi = mix(uGround, uSky, t);                            // 1298 1308 1260
    float shNL = sh * NL;                                         // 1263
    float diffL = shNL + 0.15 * sss - shNL * 0.15 * sss;          // 1325
    float ao = float(nb & 252) * 0.0039683, ao2 = ao * ao;        // 1313 1318
    float mx = max(hemi.r, max(hemi.g, hemi.b));                  // 1330
    float satk = 2.0 - clamp(ao2 * 4.0, 0.0, 1.0);               // 1337
    float aoD = ao2 * 0.9 + 0.1;                                  // 1342
    float LH = 1.0 - clamp(dot(uLdir, H), 0.0, 1.0);             // 1362
    float specOcc = (1.0 - sss) * (ao2 * 0.85 + 0.15);           // 1368
    float f5 = LH * LH * LH * LH * LH;                           // 1376
    float spec = NL * sh * (1.0 - sss) * (a2 / ((NL * G2 + G1) * (NoV * G2 + G1)));   // 1412
    vec3 F0 = vec3(0.04) * (1.0 - metal) + alb.rgb * metal;       // 1419 1426 1433
    float nvi = 1.0 - NoV;                                        // 1250
    float fe = nvi * nvi * nvi * nvi * nvi / (gl * (-1.0 / 84.0) + 4.0);   // 1448
    vec3 envF = fe + F0 - F0 * fe, specF = f5 + F0 - F0 * f5;
    vec3 hemiS = (hemi - mx) * satk + mx;
    vec3 col = alb.rgb * ((hemiS * aoD + diffL * uDirCol) * (1.0 - metal)) + env * (specOcc * envF)
             + specF * uDirCol * 0.25 * spec;                     // 1491 1533 1575
    // The rim: one pixel along the screen direction between the shading and the face normals; where the depth
    // there lies behind along the view (a silhouette) and the edge faces up and left, the colour goes toward
    // (0.97, 0.83, 0.57).
    vec2 qN = q + rd * uPx;                                       // 866 911: one of the game's pixels (its uv y runs down)
    float dN = depthLin(qN);                                      // 985
    vec3 Dv = posAt(qN, dN) - P;                                  // 1005 1074 1078
    float dv = dot(Dv, V);                                        // 1114
    vec3 perp = Dv - V * dv;                                      // 1601 1591 1581
    float rim = clamp(dv * inversesqrt(dot(perp, perp)) * 0.0001, 0.0, 1.0)
              * clamp(-(rd.y * 0.70710677 + rd.x * -0.7071068) - 0.5, 0.0, 1.0);   // 1629
    col += 2.0 * rim * (vec3(0.97, 0.83, 0.57) - col);
    o = vec4(col + texelFetch(uEmm, px, 0).rgb, 1.0);            // onto the emission the G-buffer left
  }`;

// The game's tone map (9a7d2274e5abdf27; its bank c1 = 0.5866, 0.1144, 0.666667 from shader-programs.bin, c3[0] =
// 0.99, 0.18 from the dump; the bloom it adds is under 0.005 on a build picture and is not drawn), written to 8 bits.
const B3_TONE_FS = `#version 300 es
  precision highp float;
  uniform sampler2D uHdr; uniform highp sampler2D uDepth; uniform float uFar;
  out vec4 o;
  void main() {
    ivec2 px = ivec2(gl_FragCoord.xy);
    vec3 x = min(texelFetch(uHdr, px, 0).rgb, vec3(10000.0));
    float L = x.b * 0.1144 + x.g * 0.5866 + x.r * 0.2989;
    float e = 1.0 - exp2(L * -1.442695);
    float k = L > 0.0 ? e / L : 1.0, e2 = e * e;
    vec3 y = clamp((x * -k + (1.0 - exp2(x * -1.442695))) * e2 + x * k, 0.0, 1.0);
    float s = (y.b * 0.666667 + y.g * 0.666667 + y.r * 0.6666667) - 1.0;
    float f = (1.0 - s * s) * 0.18 + 0.99;
    float m = max(max(y.g, y.b), y.r);
    o = vec4((y - m) * f + m, texelFetch(uDepth, px, 0).r < uFar ? 1.0 : 0.0);
  }`;

// The game's anti-aliasing pass on the tone-mapped picture (cdc2bba1ab096d54, read 2026-11-16): FXAA 3.11, its
// quality form, with the steps of its edge search from its bank c1 in shader-programs.bin (one pixel, then 1, 1, 1, 1,
// 1, 1.5, 2, 2, 2, 2, 4, 8), -1/12 for the neighbourhood's mean, and the sub-pixel blend as smootherstep x 0.75 (the
// code's own form). Not edges only: on Draft_008's frame it changes 31% of the build's pixels and takes 43% of the
// pixel-to-pixel detail out (the app's drawings, without it, were two to three times as busy as the game's pictures).
// Its luma weights and two thresholds are in a constant buffer the dump lists wrongly: run on the dump's own input
// frame, the Rec. 601 weights with FXAA's standard thresholds (0.166 of the local maximum, at least 0.0833) give the
// game's output frame within 1.10 levels rms (4.53 without the pass), the same pixels changed for 99.1% of them; the
// other standard settings tried fit worse (0.15 gives 1.09, not told apart).
const B3_FXAA_FS = `#version 300 es
  precision highp float;
  uniform sampler2D uPic; uniform vec2 uRcp;
  out vec4 o;
  float L(vec4 c) { return dot(c.rgb, vec3(0.299, 0.587, 0.114)); }
  float Lat(vec2 p) { return L(texture(uPic, p)); }
  const float STEP[12] = float[12](1.0, 1.0, 1.0, 1.0, 1.0, 1.5, 2.0, 2.0, 2.0, 2.0, 4.0, 8.0);
  void main() {
    vec2 posM = gl_FragCoord.xy * uRcp;
    vec4 rgbM = texture(uPic, posM);
    float lumaM = L(rgbM);
    float lumaS = L(textureOffset(uPic, posM, ivec2(0, 1))), lumaE = L(textureOffset(uPic, posM, ivec2(1, 0)));
    float lumaN = L(textureOffset(uPic, posM, ivec2(0, -1))), lumaW = L(textureOffset(uPic, posM, ivec2(-1, 0)));
    float rangeMax = max(max(max(lumaN, lumaW), max(lumaS, lumaE)), lumaM);
    float rangeMin = min(min(min(lumaN, lumaW), min(lumaS, lumaE)), lumaM);
    float range = rangeMax - rangeMin;
    if (range < max(rangeMax * 0.166, 0.0833)) { o = rgbM; return; }
    float lumaNW = L(textureOffset(uPic, posM, ivec2(-1, -1))), lumaSE = L(textureOffset(uPic, posM, ivec2(1, 1)));
    float lumaNE = L(textureOffset(uPic, posM, ivec2(1, -1))), lumaSW = L(textureOffset(uPic, posM, ivec2(-1, 1)));
    float lumaNS = lumaN + lumaS, lumaWE = lumaW + lumaE;
    float edgeHorz = abs(-2.0 * lumaW + lumaNW + lumaSW) + abs(-2.0 * lumaM + lumaNS) * 2.0 + abs(-2.0 * lumaE + lumaNE + lumaSE);
    float edgeVert = abs(-2.0 * lumaS + lumaSW + lumaSE) + abs(-2.0 * lumaM + lumaWE) * 2.0 + abs(-2.0 * lumaN + lumaNW + lumaNE);
    bool horzSpan = edgeHorz >= edgeVert;
    float subpixA = (lumaNS + lumaWE) * 2.0 + (lumaNW + lumaSW + lumaNE + lumaSE);
    if (!horzSpan) { lumaN = lumaW; lumaS = lumaE; }
    float lengthSign = horzSpan ? uRcp.y : uRcp.x;
    float subpixC = clamp(abs(subpixA * (-1.0 / 12.0) + lumaM) / range, 0.0, 1.0);
    float gradientN = lumaN - lumaM, gradientS = lumaS - lumaM;
    float lumaNN = lumaN + lumaM, lumaSS = lumaS + lumaM;
    bool pairN = abs(gradientN) >= abs(gradientS);
    float gradient = max(abs(gradientN), abs(gradientS));
    if (pairN) lengthSign = -lengthSign;
    vec2 posB = posM;
    vec2 offNP = horzSpan ? vec2(uRcp.x, 0.0) : vec2(0.0, uRcp.y);
    if (!horzSpan) posB.x += lengthSign * 0.5; else posB.y += lengthSign * 0.5;
    vec2 posN = posB - offNP, posP = posB + offNP;
    if (!pairN) lumaNN = lumaSS;
    float gradientScaled = gradient * 0.25;
    bool lumaMLTZero = lumaM - lumaNN * 0.5 < 0.0;
    float lumaEndN = Lat(posN) - lumaNN * 0.5, lumaEndP = Lat(posP) - lumaNN * 0.5;
    bool doneN = abs(lumaEndN) >= gradientScaled, doneP = abs(lumaEndP) >= gradientScaled;
    for (int i = 0; i < 12; i++) {
      if (doneN && doneP) break;
      if (!doneN) { posN -= offNP * STEP[i]; lumaEndN = Lat(posN) - lumaNN * 0.5; doneN = abs(lumaEndN) >= gradientScaled; }
      if (!doneP) { posP += offNP * STEP[i]; lumaEndP = Lat(posP) - lumaNN * 0.5; doneP = abs(lumaEndP) >= gradientScaled; }
    }
    float dstN = horzSpan ? posM.x - posN.x : posM.y - posN.y;
    float dstP = horzSpan ? posP.x - posM.x : posP.y - posM.y;
    bool goodSpan = ((dstN < dstP ? lumaEndN : lumaEndP) < 0.0) != lumaMLTZero;
    float pixelOffset = -min(dstN, dstP) / (dstN + dstP) + 0.5;
    float subpix = subpixC * subpixC * subpixC * (subpixC * (subpixC * 6.0 - 15.0) + 10.0) * 0.75;
    float off = max(subpix, goodSpan ? pixelOffset : 0.0) * lengthSign;
    if (!horzSpan) posM.x += off; else posM.y += off;
    o = texture(uPic, posM);
  }`;

// The picture resampled and sRGB-encoded (the Draft is the last 8-bit picture so encoded), in linear light. Smaller:
// each output pixel the mean of the pixels it covers, weighted by the area covered (one bilinear sample, as the
// game's enlarging from 256 x 144 is, skips most pixels of a picture more than twice as large and leaves jagged edges);
// larger: bilinear, as the game's (its Draft_008 from its last pass within 1.36 levels). The background's colour is 0,
// so the sums are of covered pixels only and are divided by the coverage.
const B3_OUT_FS = `#version 300 es
  precision highp float;
  uniform sampler2D uPic; uniform vec2 uOut;
  out vec4 o;${GL_SRGB_ENCODE}
  void main() {
    vec2 src = vec2(textureSize(uPic, 0)), f = src / uOut;
    vec4 c = vec4(0.0);
    if (f.x <= 1.0 || f.y <= 1.0) c = texture(uPic, gl_FragCoord.xy / uOut);
    else {
      vec2 a = floor(gl_FragCoord.xy) * f, b = a + f;
      float wsum = 0.0;
      for (int j = 0; j < 8; j++) {
        float y = floor(a.y) + float(j); if (y >= b.y) break;
        float wy = min(b.y, y + 1.0) - max(a.y, y);
        for (int i = 0; i < 8; i++) {
          float x = floor(a.x) + float(i); if (x >= b.x) break;
          float w = (min(b.x, x + 1.0) - max(a.x, x)) * wy;
          c += w * texelFetch(uPic, ivec2(x, y), 0); wsum += w;
        }
      }
      c /= wsum;
    }
    o = vec4(c.a > 0.0 ? srgbEncode(clamp(c.rgb / c.a, 0.0, 1.0)) : vec3(0.0), c.a);
  }`;

function build3dProgram(gl, vs, fs) {
  const p = glProgram(gl, vs, fs);
  const loc = new Map();
  return { p, u: (n) => { if (!loc.has(n)) loc.set(n, gl.getUniformLocation(p, n)); return loc.get(n); } };
}

// The reflection cube the game lights build pictures with (texture 1036, 64 x 64, seven levels): drawn every frame by
// its sky shader 0fbe8910e033d2db from the hemisphere light's two colours only, mix(ground, sky, clamp(0.5 + 0.5
// sign(y) |y|^0.33)) for a direction of world height y, at 128 x 128 a face and halved to 64, then a mip chain of
// halvings (the frame dump of 2026-11-16: the six faces' ranges agree with this). So it does not depend on where Link is.
function build3dEnv(gl) {
  const sky = BUILD_LIGHT.sky.map((v) => v * BUILD_LIGHT.hemiIntensity);
  const ground = BUILD_LIGHT.ground.map((v) => v * BUILD_LIGHT.hemiIntensity);
  const faceDir = (f, sc, tc) => [[1, -tc, -sc], [-1, -tc, sc], [sc, 1, tc], [sc, -1, -tc], [sc, -tc, 1], [-sc, -tc, -1]][f];
  const tex = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_CUBE_MAP, tex);
  for (let f = 0; f < 6; f++) {
    // 128 x 128 analytic, then halved by 2 x 2 means to 64, 32 ... 1.
    let size = 128, px = new Float32Array(size * size * 3);
    for (let j = 0; j < size; j++) for (let i = 0; i < size; i++) {
      const d = faceDir(f, (2 * (i + 0.5)) / size - 1, (2 * (j + 0.5)) / size - 1);
      const y = d[1] / Math.hypot(d[0], d[1], d[2]);
      const k = Math.min(1, Math.max(0, 0.5 + 0.5 * Math.sign(y) * Math.pow(Math.abs(y), 0.33)));
      for (let c = 0; c < 3; c++) px[(j * size + i) * 3 + c] = ground[c] + (sky[c] - ground[c]) * k;
    }
    for (let level = 0; size > 1; level++) {
      const h = size / 2, half = new Float32Array(h * h * 3);
      for (let j = 0; j < h; j++) for (let i = 0; i < h; i++) for (let c = 0; c < 3; c++) {
        const a = (y, x) => px[((2 * j + y) * size + 2 * i + x) * 3 + c];
        half[(j * h + i) * 3 + c] = (a(0, 0) + a(0, 1) + a(1, 0) + a(1, 1)) / 4;
      }
      px = half; size = h;
      const rgba = new Float32Array(size * size * 4);
      for (let k = 0; k < size * size; k++) { rgba.set(px.subarray(k * 3, k * 3 + 3), k * 4); rgba[k * 4 + 3] = 1; }
      gl.texImage2D(gl.TEXTURE_CUBE_MAP_POSITIVE_X + f, level, gl.RGBA16F, size, size, 0, gl.RGBA, gl.FLOAT, rgba);
    }
  }
  gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_CUBE_MAP, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
  return tex;
}

function build3dInit() {
  if (build3d.gl) return build3d.gl;
  if (build3d.gl === false) return null;
  const c = document.createElement('canvas');
  c.width = BUILD_W;
  c.height = BUILD_H;
  const gl = c.getContext('webgl2', { premultipliedAlpha: false, preserveDrawingBuffer: true, antialias: false });
  // Float targets (the emission, the linear depth and the lit picture are floating point in the game too).
  if (!gl || !gl.getExtension('EXT_color_buffer_float')) { build3d.gl = false; return null; }
  try {
    build3d.progs = {
      gbuf: build3dProgram(gl, B3_GBUF_VS, B3_GBUF_FS),
      shadow: build3dProgram(gl, B3_SHADOW_VS, B3_SHADOW_FS),
      light: build3dProgram(gl, B3_QUAD_VS, B3_LIGHT_FS),
      tone: build3dProgram(gl, B3_QUAD_VS, B3_TONE_FS),
      fxaa: build3dProgram(gl, B3_QUAD_VS, B3_FXAA_FS),
      out: build3dProgram(gl, B3_QUAD_VS, B3_OUT_FS),
    };
  } catch (e) {                 // a driver that cannot take the shaders: no drawings (and not tried again)
    console.warn('build3d:', e);
    build3d.gl = false;
    return null;
  }
  build3d.gl = gl; build3d.canvas = c;
  const one = (rgba) => {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array(rgba));
    return t;
  };
  build3d.white = one([255, 255, 255, 255]);
  build3d.flat = one([128, 128, 255, 255]);     // a material without a normal map: the game's flat one (r r 1 1)
  build3d.grey = one([200, 200, 200, 255]);
  build3d.black = one([0, 0, 0, 255]);
  build3d.env = build3dEnv(gl);
  return gl;
}

// Render targets for a picture of w x h (the G-buffer, the lit picture, the tone-mapped one) and the shadow map.
function build3dTargets(w, h, shadowSize) {
  const gl = build3d.gl;
  const k = `${w}x${h}x${shadowSize}`;
  if (build3d.targets && build3d.targets.key === k) return build3d.targets;
  const tex = (fmt, type, base, filter, tw = w, th = h) => {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texStorage2D(gl.TEXTURE_2D, 1, fmt, tw, th);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  };
  const fbo = (colours, depth) => {
    const f = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, f);
    colours.forEach((t, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0));
    if (depth) gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, depth, 0);
    gl.drawBuffers(colours.length ? colours.map((_, i) => gl.COLOR_ATTACHMENT0 + i) : [gl.NONE]);
    return f;
  };
  const T = { key: k, w, h, shadowSize };
  T.alb = tex(gl.SRGB8_ALPHA8, 0, 0, gl.NEAREST);       // the game's albedo target is sRGB too
  T.nrm = tex(gl.RGBA8, 0, 0, gl.NEAREST);
  T.emm = tex(gl.RGBA16F, 0, 0, gl.NEAREST);
  T.depth = tex(gl.R32F, 0, 0, gl.NEAREST);
  T.z = tex(gl.DEPTH_COMPONENT24, 0, 0, gl.NEAREST);
  T.gbuf = fbo([T.alb, T.nrm, T.emm, T.depth], T.z);
  // Copies of the albedo, normal and emission targets, which the decals read (the game's decal shaders read its own).
  T.albC = tex(gl.SRGB8_ALPHA8, 0, 0, gl.NEAREST);
  T.nrmC = tex(gl.RGBA8, 0, 0, gl.NEAREST);
  T.emmC = tex(gl.RGBA16F, 0, 0, gl.NEAREST);
  T.copyFbo = [T.albC, T.nrmC, T.emmC].map((t) => fbo([t], null));
  T.hdr = tex(gl.RGBA16F, 0, 0, gl.NEAREST);
  T.hdrFbo = fbo([T.hdr], null);
  T.pic = tex(gl.RGBA8, 0, 0, gl.LINEAR);
  T.picFbo = fbo([T.pic], null);
  T.aa = tex(gl.RGBA8, 0, 0, gl.LINEAR);
  T.aaFbo = fbo([T.aa], null);
  T.shadow = tex(gl.DEPTH_COMPONENT16, 0, 0, gl.LINEAR, shadowSize, shadowSize);
  gl.bindTexture(gl.TEXTURE_2D, T.shadow);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_MODE, gl.COMPARE_REF_TO_TEXTURE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_COMPARE_FUNC, gl.LEQUAL);
  T.shadowFbo = fbo([], T.shadow);
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  build3d.targets = T;
  return T;
}

// A part's texture, as the game's shader samples it: the albedo stored as sRGB (decoded to linear when sampled, as the
// game's BC1 sRGB textures are), the others as they are.
function build3dTexture(name, srgb) {
  const gl = build3d.gl;
  if (!name) return Promise.resolve(null);
  const key = `${name}|${srgb ? 1 : 0}`;
  if (build3d.textures.has(key)) return build3d.textures.get(key);
  // The texture's own mip levels (partmodel: every level the game's file holds), as the game samples them: an alpha-cut
  // texture keeps its holes at every level (levels made by averaging close them). Without them, made here.
  const url = (l) => `/api/autobuild/parttex?a=${encodeURIComponent(name)}&f=${build3d.format || 0}${l ? `&l=${l}` : ''}`;
  const load = (src) => new Promise((res) => { const img = new Image(); img.onload = () => res(img); img.onerror = () => res(null); img.src = src; });
  const pr = (async () => {
    const top = await load(url(0));
    if (!top) return null;
    const count = Math.floor(Math.log2(Math.max(top.width, top.height)));
    const more = await Promise.all(Array.from({ length: count }, (_, i) => load(url(i + 1))));
    const levels = [top];
    for (const img of more) { if (!img) break; levels.push(img); }
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.pixelStorei(gl.UNPACK_COLORSPACE_CONVERSION_WEBGL, gl.NONE);
    const fmt = srgb ? gl.SRGB8_ALPHA8 : gl.RGBA8;
    levels.forEach((img, l) => gl.texImage2D(gl.TEXTURE_2D, l, fmt, gl.RGBA, gl.UNSIGNED_BYTE, img));
    // The levels the file holds; a chain that stops before 1 pixel ends there (TEXTURE_MAX_LEVEL), not remade.
    if (levels.length > 1) gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAX_LEVEL, levels.length - 1);
    else gl.generateMipmap(gl.TEXTURE_2D);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.REPEAT);
    return t;
  })();
  build3d.textures.set(key, pr);
  return pr;
}

// One object's model on the GPU ({info, vao, shapes with textures}), or null when it has none. A model that could not
// be had (the server busy, a request that failed) is not kept: it is asked for again by the next picture, which is not
// kept either (build3dPicture), where before one failed request left that part out of every picture until the page
// reloaded (audit 2026-11-17).
function build3dPart(actor) {
  if (build3d.parts.has(actor)) return build3d.parts.get(actor);
  const gl = build3d.gl;
  const pr = (async () => {
    const info = await getJSON(`/api/autobuild/part?a=${encodeURIComponent(actor)}`);
    if (!info || info.none) return null;
    build3d.format = info.format;
    // The format in the address: the file is cached by the window, and a model exported again in another format must
    // not be read from an older copy (it drew nothing when that happened, 2026-11-16).
    const r = await fetch(`/api/autobuild/partbin?a=${encodeURIComponent(actor)}&f=${info.format}`);
    if (!r.ok) throw new Error(`part ${actor}: ${r.status}`);
    const buf = await r.arrayBuffer();
    const n = info.vertices;
    const vao = gl.createVertexArray();
    gl.bindVertexArray(vao);
    const attr = (loc, size, byteOff, count) => {
      const b = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, b);
      gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(buf, byteOff, count), gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    };
    attr(0, 3, 0, n * 3);
    attr(1, 3, n * 12, n * 3);
    attr(2, 2, n * 24, n * 2);
    attr(3, 4, n * 32, n * 4);
    attr(4, 2, n * 48, n * 2);
    attr(5, 1, n * 56, n);
    const ib = gl.createBuffer();
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(buf, n * 60, info.indices), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    const shapes = await Promise.all(info.shapes.map(async (s) => {
      // The emission's colour x strength: as read from the game (BUILD_EMISSION_READ), else the fallback.
      let emmColor = BUILD_EMISSION_READ[s.material];
      if (!emmColor) {
        const p = s.params || [];
        const c = p.length >= 67 ? [p[64], p[65], p[66]] : [1, 1, 1];
        emmColor = c.map((v) => v * 0.4);
      }
      const own = BUILD_MATERIAL_READ[`${s.material}|${s.albedo}`] || BUILD_MATERIAL_READ[s.material] || {};
      if (own.tint) emmColor = [0, 0, 0];
      return { ...s, metalOne: own.metal === 1, tint: own.tint || [1, 1, 1], cut: own.cut ?? ((s.mode === 'mask' || s.mode === 'translucent') && !s.decal), alb: await build3dTexture(s.albedo, true), nrm: await build3dTexture(s.normal, false),
               mtl: await build3dTexture(s.metal, false), emm: s.emission ? await build3dTexture(s.emission, false) : null,
               layer: BUILD_LAYER_READ[`${s.material}|${s.albedo}`] || null,
               alb2: s.albedo2 ? await build3dTexture(s.albedo2, true) : null, hgt: s.height ? await build3dTexture(s.height, false) : null,
               emmColor };
    }));
    return { info, vao, shapes };
  })().catch((e) => {
    console.warn(e);
    build3d.parts.delete(actor);
    build3d.failed++;
    return null;
  });
  build3d.parts.set(actor, pr);
  return pr;
}

// Column-major 4 x 4 from a record's row-major 3 x 4.
function build3dModel(m) {
  return new Float32Array([m[0], m[4], m[8], 0, m[1], m[5], m[9], 0, m[2], m[6], m[10], 0, m[3], m[7], m[11], 1]);
}

// The build's corners in its own space (each model's box, placed), for framing.
function build3dCorners(parts) {
  const pts = [];
  for (const { part, m } of parts) {
    const [a, b] = [part.info.min, part.info.max];
    for (let i = 0; i < 8; i++) {
      const x = i & 1 ? b[0] : a[0], y = i & 2 ? b[1] : a[1], z = i & 4 ? b[2] : a[2];
      pts.push([m[0] * x + m[1] * y + m[2] * z + m[3], m[4] * x + m[5] * y + m[6] * z + m[7], m[8] * x + m[9] * y + m[10] * z + m[11]]);
    }
  }
  return pts;
}

function mat4Mul(a, b) {
  const o = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
    let s = 0;
    for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
    o[c * 4 + r] = s;
  }
  return o;
}

// A view (column-major 4 x 4) looking along f from eye, the world's up kept up; with its axes.
function build3dViewOf(eye, f) {
  let r = [-f[2], 0, f[0]];                         // f x (0, 1, 0)
  const rl = Math.hypot(...r); r = r.map((v) => v / rl);
  const u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]];
  const view = new Float32Array([r[0], u[0], -f[0], 0, r[1], u[1], -f[1], 0, r[2], u[2], -f[2], 0,
    -(r[0] * eye[0] + r[1] * eye[1] + r[2] * eye[2]), -(u[0] * eye[0] + u[1] * eye[1] + u[2] * eye[2]),
    f[0] * eye[0] + f[1] * eye[1] + f[2] * eye[2], 1]);
  return { view, r, u, f };
}

function build3dPerspective(t, aspect, near, far) {
  return new Float32Array([1 / (t * aspect), 0, 0, 0, 0, 1 / t, 0, 0, 0, 0, (far + near) / (near - far), -1,
    0, 0, 2 * far * near / (near - far), 0]);
}

// The camera: {view, proj, tanX, tanY, near, far}. With the build's own camera (eye: where the game's picture camera
// stands, autobuild.py CAMERA), the game's: a 5 degree tall view from there aimed at the origin, its near and far planes
// the eye's distance less and plus half the diagonal of the record's box (48.1966 and 54.7643 for Draft_008's build:
// 51.4805 -+ 3.2838, read from the game's constant buffer c4[14]). Without one, BUILD_CAM's fitted framing.
function build3dCamera(corners, cam, box, eye, aspect) {
  if (eye) {
    const d = Math.hypot(...eye);
    const r = box ? Math.hypot(box[3] - box[0], box[4] - box[1], box[5] - box[2]) / 2
      : Math.max(...corners.map((c) => Math.hypot(...c)));
    const f = eye.map((v) => -v / d);
    const t = Math.tan(BUILD_FOV * Math.PI / 360);
    const near = Math.max(0.05, d - r), far = d + r;
    return { ...build3dViewOf(eye, f), proj: build3dPerspective(t, aspect, near, far), tanX: t * aspect, tanY: t, near, far };
  }
  const yaw = cam.yaw * Math.PI / 180, pitch = cam.pitch * Math.PI / 180;
  const f = [Math.cos(pitch) * Math.sin(yaw), -Math.sin(pitch), -Math.cos(pitch) * Math.cos(yaw)];   // looking along
  const lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  for (const p of corners) for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], p[i]); hi[i] = Math.max(hi[i], p[i]); }
  const c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
  const { r, u } = build3dViewOf([0, 0, 0], f);
  const t = Math.tan(cam.fov * Math.PI / 360);
  // The distance at which every corner fits, in x and in y.
  let d = 0;
  for (const p of corners) {
    const q = [p[0] - c[0], p[1] - c[1], p[2] - c[2]];
    const x = q[0] * r[0] + q[1] * r[1] + q[2] * r[2], y = q[0] * u[0] + q[1] * u[1] + q[2] * u[2];
    const z = q[0] * f[0] + q[1] * f[1] + q[2] * f[2];
    d = Math.max(d, Math.abs(y) / (t * cam.fill) - z, Math.abs(x) / (t * aspect * (cam.fillx || cam.fill)) - z);
  }
  const eyeP = [c[0] - f[0] * d, c[1] - f[1] * d, c[2] - f[2] * d];
  const rad = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2;
  const near = Math.max(0.05, d - rad - 1), far = d + rad + 1;
  return { ...build3dViewOf(eyeP, f), proj: build3dPerspective(t, aspect, near, far), tanX: t * aspect, tanY: t, near, far };
}

// The light's view of the build for its shadow map: an orthographic view along the light, framing the box's corners
// (APPROXIMATE: the game's own framing is a perspective view fitted by rules not read). Returns the world-to-map
// matrix (x, y to 0..1, depth to 0..1) and the depth range, in metres.
function build3dShadowCamera(corners) {
  const L = BUILD_LIGHT.dir, ll = Math.hypot(...L), f = L.map((v) => v / ll);
  const { view, r, u } = build3dViewOf([0, 0, 0], f);
  let lo = [1e9, 1e9, 1e9], hi = [-1e9, -1e9, -1e9];
  for (const p of corners) {
    const q = [p[0] * r[0] + p[1] * r[1] + p[2] * r[2], p[0] * u[0] + p[1] * u[1] + p[2] * u[2], -(p[0] * f[0] + p[1] * f[1] + p[2] * f[2])];
    for (let i = 0; i < 3; i++) { lo[i] = Math.min(lo[i], q[i]); hi[i] = Math.max(hi[i], q[i]); }
  }
  const pad = 0.05;
  lo = lo.map((v) => v - pad); hi = hi.map((v) => v + pad);
  // Ortho into clip space (x, y, z in -1..1), z: -hi[2] near (closest to the light) ... -lo[2].
  const sx = 2 / (hi[0] - lo[0]), sy = 2 / (hi[1] - lo[1]), sz = -2 / (hi[2] - lo[2]);
  const proj = new Float32Array([sx, 0, 0, 0, 0, sy, 0, 0, 0, 0, sz, 0,
    -(hi[0] + lo[0]) / (hi[0] - lo[0]), -(hi[1] + lo[1]) / (hi[1] - lo[1]), (hi[2] + lo[2]) / (hi[2] - lo[2]), 1]);
  const clip = mat4Mul(proj, view);
  // To the map's 0..1 (x, y, depth).
  const toMap = new Float32Array([0.5, 0, 0, 0, 0, 0.5, 0, 0, 0, 0, 0.5, 0, 0.5, 0.5, 0.5, 1]);
  return { clip, map: mat4Mul(toMap, clip), range: hi[2] - lo[2] };
}

function build3dInvert(m) {
  // Inverse of a rigid (rotation + translation) column-major 4 x 4.
  const o = new Float32Array(16);
  for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) o[j * 4 + i] = m[i * 4 + j];
  for (let i = 0; i < 3; i++) o[12 + i] = -(o[i] * m[12] + o[4 + i] * m[13] + o[8 + i] * m[14]);
  o[15] = 1;
  return o;
}

// Draws a build ([{actor, m}]) and returns the canvas (BUILD_W x BUILD_H), or null.
// box: the record's own box round the build (autobuild.py bounds). eye: the build's own camera (autobuild.py CAMERA:
// where the game's picture camera stands, the build's origin at the world's), drawn as the game does; else
// BUILD_CAM's fitted framing. size: the size the game draws the picture at (a fifth of its output), BUILD_SIZE if not
// given; drawn at BUILD_SUPER times that.
async function drawBuild3d(list, cam = BUILD_CAM, silhouette = false, box = null, eye = null, size = null) {
  const gl = build3dInit();
  if (!gl) return null;
  const parts = [];
  for (const p of list) {
    const part = await build3dPart(p.actor);
    if (part) parts.push({ part, m: p.m });
  }
  if (!parts.length) return null;
  const [GW, GH] = size || BUILD_SIZE;
  const W = GW * BUILD_SUPER, H = GH * BUILD_SUPER;
  const corners = box ? [0, 1, 2, 3, 4, 5, 6, 7].map((i) => [box[i & 1 ? 3 : 0], box[i & 2 ? 4 : 1], box[i & 4 ? 5 : 2]])
    : build3dCorners(parts);
  const C = build3dCamera(corners, cam, box, eye, W / H);
  const shadowSize = Math.round(BUILD_SHADOW_PER_HEIGHT * GH);
  const T = build3dTargets(W, H, shadowSize);
  const S = build3dShadowCamera(build3dCorners(parts));
  const P = build3d.progs;

  // Shadow map.
  gl.bindFramebuffer(gl.FRAMEBUFFER, T.shadowFbo);
  gl.viewport(0, 0, shadowSize, shadowSize);
  gl.enable(gl.DEPTH_TEST);
  gl.depthFunc(gl.LESS);
  gl.clear(gl.DEPTH_BUFFER_BIT);
  gl.useProgram(P.shadow.p);
  gl.uniformMatrix4fv(P.shadow.u('uLight'), false, S.clip);
  gl.uniform1i(P.shadow.u('uAlb'), 0);
  for (const { part, m } of parts) {
    gl.uniformMatrix4fv(P.shadow.u('uModel'), false, build3dModel(m));
    gl.bindVertexArray(part.vao);
    for (const s of part.shapes) {
      if (s.decal || s.hide) continue;
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, s.alb || build3d.grey);
      gl.uniform1i(P.shadow.u('uCut'), s.cut ? 1 : 0);
      gl.drawElements(gl.TRIANGLES, s.count, gl.UNSIGNED_INT, s.first * 4);
    }
  }

  // G-buffer.
  gl.bindFramebuffer(gl.FRAMEBUFFER, T.gbuf);
  gl.viewport(0, 0, W, H);
  gl.clearBufferfv(gl.COLOR, 0, [0, 0, 0, 0]);
  gl.clearBufferfv(gl.COLOR, 1, [0, 0, 0, 0]);
  gl.clearBufferfv(gl.COLOR, 2, [0, 0, 0, 0]);
  gl.clearBufferfv(gl.COLOR, 3, [C.far, 0, 0, 0]);
  gl.clearBufferfv(gl.DEPTH, 0, [1]);
  gl.useProgram(P.gbuf.p);
  gl.uniformMatrix4fv(P.gbuf.u('uView'), false, C.view);
  gl.uniformMatrix4fv(P.gbuf.u('uProj'), false, C.proj);
  gl.uniform1i(P.gbuf.u('uSilhouette'), silhouette ? 1 : 0);
  ['uAlb', 'uNrmMap', 'uMtl', 'uEmmMap', 'uAlb2', 'uHeight'].forEach((n, i) => gl.uniform1i(P.gbuf.u(n), i));
  const bind = (unit, t) => { gl.activeTexture(gl.TEXTURE0 + unit); gl.bindTexture(gl.TEXTURE_2D, t); };
  // Solid surfaces, then decals (materials with the 'seal' render state: the game draws them over the G-buffer in a pass
  // of their own, shaders 4c968d68f3107269 and f41e0c9df32c4989 in frame 2250 of dump2250, mixing the decal with the
  // surface under it, read from copies of the G-buffer: the decal branch of B3_GBUF_FS). The depth is left as it is.
  const drawShapes = (decals) => {
    for (const { part, m } of parts) {
      gl.uniformMatrix4fv(P.gbuf.u('uModel'), false, build3dModel(m));
      gl.bindVertexArray(part.vao);
      for (const s of part.shapes) {
        if (s.hide || !!s.decal !== decals) continue;
        bind(0, s.alb || build3d.grey);
        bind(1, s.nrm || build3d.flat);
        bind(2, s.mtl || build3d.white);
        bind(3, s.emm || build3d.white);
        bind(4, s.alb2 || build3d.grey);
        bind(5, s.hgt || build3d.black);
        const L1 = s.layer && s.alb2 ? s.layer : null;
        gl.uniform1i(P.gbuf.u('uLayer'), L1 ? 1 : 0);
        if (L1) {
          gl.uniform4f(P.gbuf.u('uLayerP'), L1.p1[0], L1.p1[1], L1.p2[0], L1.p2[1]);
          gl.uniform2f(P.gbuf.u('uLayerExp'), L1.exp, L1.strength);
        }
        // The faces the material draws (its render state: 'front', back faces culled, or 'both'). Applied to the alpha-cut
        // ('mask') materials, where back faces otherwise show through the holes (the fans' fences: 751f 18.3 -> 9.6
        // levels). Not yet to the opaque ones: the open inner panels of the Zonai container show their dark faces once
        // culled, where the game covers them with its glass and their glow (render mode 'custom' and a layered
        // emission, neither captured): culled, those builds came out 12 levels further off.
        if (s.mode === 'mask' && s.face !== 'both') gl.enable(gl.CULL_FACE); else gl.disable(gl.CULL_FACE);
        gl.uniform1i(P.gbuf.u('uCut'), s.cut ? 1 : 0);
        gl.uniform1i(P.gbuf.u('uDecalVertex'), BUILD_DECAL_VERTEX.has(`${s.material}|${s.albedo}`) ? 1 : 0);
        gl.uniform3fv(P.gbuf.u('uTint'), s.tint);
        gl.uniform1i(P.gbuf.u('uMetalMode'), s.metalOne ? 1 : (s.mtl ? 2 : 0));
        gl.uniform1i(P.gbuf.u('uHasEmm'), s.emm ? 1 : 0);
        gl.uniform3fv(P.gbuf.u('uEmmColor'), L1 ? L1.colour : s.emmColor);
        gl.drawElements(gl.TRIANGLES, s.count, gl.UNSIGNED_INT, s.first * 4);
      }
    }
  };
  gl.uniform1i(P.gbuf.u('uDecal'), 0);
  drawShapes(false);
  if (parts.some(({ part }) => part.shapes.some((s) => s.decal && !s.hide))) {
    gl.bindFramebuffer(gl.READ_FRAMEBUFFER, T.gbuf);
    [0, 1, 2].forEach((i) => {
      gl.readBuffer(gl.COLOR_ATTACHMENT0 + i);
      gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER, T.copyFbo[i]);
      gl.blitFramebuffer(0, 0, W, H, 0, 0, W, H, gl.COLOR_BUFFER_BIT, gl.NEAREST);
    });
    gl.bindFramebuffer(gl.FRAMEBUFFER, T.gbuf);
    gl.readBuffer(gl.COLOR_ATTACHMENT0);
    gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1, gl.COLOR_ATTACHMENT2, gl.NONE]);
    gl.uniform1i(P.gbuf.u('uDecal'), 1);
    [[T.albC, 'uGAlb'], [T.nrmC, 'uGNrm'], [T.emmC, 'uGEmm']].forEach(([t, n], i) => { bind(6 + i, t); gl.uniform1i(P.gbuf.u(n), 6 + i); });
    gl.depthFunc(gl.LEQUAL);
    gl.depthMask(false);
    gl.enable(gl.POLYGON_OFFSET_FILL);
    gl.polygonOffset(-1, -1);
    drawShapes(true);
    gl.disable(gl.POLYGON_OFFSET_FILL);
    gl.depthMask(true);
    gl.depthFunc(gl.LESS);
    gl.drawBuffers([gl.COLOR_ATTACHMENT0, gl.COLOR_ATTACHMENT1, gl.COLOR_ATTACHMENT2, gl.COLOR_ATTACHMENT3]);
  }
  gl.bindVertexArray(null);
  gl.disable(gl.CULL_FACE);
  gl.disable(gl.DEPTH_TEST);

  // Lighting.
  const v = C.view, L = BUILD_LIGHT;
  const toView = (w) => [v[0] * w[0] + v[4] * w[1] + v[8] * w[2], v[1] * w[0] + v[5] * w[1] + v[9] * w[2], v[2] * w[0] + v[6] * w[1] + v[10] * w[2]];
  const ld = toView(L.dir), lln = Math.hypot(...ld);
  gl.bindFramebuffer(gl.FRAMEBUFFER, T.hdrFbo);
  gl.useProgram(P.light.p);
  const U = P.light.u;
  [[T.alb, 'uAlb'], [T.nrm, 'uNrm'], [T.emm, 'uEmm'], [T.depth, 'uDepth'], [T.shadow, 'uShadow']].forEach(([t, n], i) => {
    bind(i, t); gl.uniform1i(U(n), i);
  });
  gl.activeTexture(gl.TEXTURE5); gl.bindTexture(gl.TEXTURE_CUBE_MAP, build3d.env); gl.uniform1i(U('uEnv'), 5);
  gl.uniform2f(U('uSize'), W, H);
  gl.uniform2f(U('uTan'), C.tanX, C.tanY);
  gl.uniform1f(U('uFar'), C.far);
  gl.uniform3fv(U('uUp'), toView([0, 1, 0]));
  gl.uniform3fv(U('uLdir'), ld.map((x) => x / lln));
  gl.uniform3fv(U('uSky'), L.sky.map((x) => x * L.hemiIntensity));
  gl.uniform3fv(U('uGround'), L.ground.map((x) => x * L.hemiIntensity));
  gl.uniform3fv(U('uDirCol'), L.dirColor.map((x) => x * L.dirIntensity));
  // View to world: the transpose of the view's rotation (rows of c4[11..13]).
  gl.uniform3fv(U('uW0'), [v[0], v[1], v[2]]);
  gl.uniform3fv(U('uW1'), [v[4], v[5], v[6]]);
  gl.uniform3fv(U('uW2'), [v[8], v[9], v[10]]);
  gl.uniformMatrix4fv(U('uShadowM'), false, mat4Mul(S.map, build3dInvert(v)));
  // The game's bias, 0.001 of its light view's depth, is about 5 mm there (its depth runs 0.198 a metre, c4 of its
  // shadow pass); kept at 5 mm in this map's depth.
  gl.uniform1f(U('uShadowBias'), BUILD_C1.shadowBias * (1 / 0.198) / S.range);
  gl.uniform1f(U('uNormalOffset'), BUILD_C1.normalOffset);
  gl.uniform1f(U('uPx'), BUILD_SUPER);
  gl.drawArrays(gl.TRIANGLES, 0, 3);

  // Tone map.
  gl.bindFramebuffer(gl.FRAMEBUFFER, T.picFbo);
  gl.useProgram(P.tone.p);
  bind(0, T.hdr); gl.uniform1i(P.tone.u('uHdr'), 0);
  bind(1, T.depth); gl.uniform1i(P.tone.u('uDepth'), 1);
  gl.uniform1f(P.tone.u('uFar'), C.far);
  gl.drawArrays(gl.TRIANGLES, 0, 3);

  // Anti-aliasing (FXAA, as the game).
  gl.bindFramebuffer(gl.FRAMEBUFFER, T.aaFbo);
  gl.useProgram(P.fxaa.p);
  bind(0, T.pic); gl.uniform1i(P.fxaa.u('uPic'), 0);
  gl.uniform2f(P.fxaa.u('uRcp'), 1 / W, 1 / H);
  gl.drawArrays(gl.TRIANGLES, 0, 3);

  // Out: BUILD_W x BUILD_H, sRGB.
  gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  gl.viewport(0, 0, BUILD_W, BUILD_H);
  gl.clearColor(0, 0, 0, 0);
  gl.clear(gl.COLOR_BUFFER_BIT);
  gl.useProgram(P.out.p);
  bind(0, T.aa); gl.uniform1i(P.out.u('uPic'), 0);
  gl.uniform2f(P.out.u('uOut'), BUILD_W, BUILD_H);
  gl.drawArrays(gl.TRIANGLES, 0, 3);
  gl.activeTexture(gl.TEXTURE0);
  return build3d.canvas;
}

// The size the game draws its pictures at (a fifth of its output), asked once.
function build3dSize() {
  if (!build3d.sizeAsked) {
    build3d.sizeAsked = getJSON('/api/autobuild/picturesize').then((r) => {
      if (r && r.size) BUILD_SIZE = r.size;
    }).catch(() => {});
  }
  return build3d.sizeAsked;
}

// A build's picture as a data URL (kept for the page's life, by the build's key), or null when none of its parts has
// a model.
// One at a time: the drawings share one canvas, read back as each finishes.
const build3dDrawn = new Map();
let build3dQueue = Promise.resolve();
function build3dPicture(key, parts, box = null, eye = null) {
  if (!build3dDrawn.has(key)) {
    let failed = 0;
    const job = build3dQueue.then(build3dSize).then(() => { failed = build3d.failed; return drawBuild3d(parts, BUILD_CAM, false, box, eye); })
      .then((c) => (c ? c.toDataURL() : null)).catch(() => null)
      .then((url) => {
        // A picture drawn while a part could not be had, or not drawn at all, is drawn again the next time it is asked for.
        if (!url || build3d.failed !== failed) build3dDrawn.delete(key);
        return url;
      });
    build3dQueue = job;
    build3dDrawn.set(key, job);
  }
  return build3dDrawn.get(key);
}
