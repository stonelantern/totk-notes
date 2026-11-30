// The dragons' own models on the map, flying their Wait loop, from the game's files (app/dragonmodel.py writes them
// to /assets/dragons/): a WebGL2 canvas over the map draws every dragon each frame, skinned on the GPU, its body bent
// along its rail, climbing and diving with it, sharp at any zoom. The legend's other choice, and the fallback where
// the models are not there or WebGL2 is not available, is the Compendium pictures (dragons.js).
//
// How a dragon moves is the game's: it follows its rail exactly (Set_DragonRail; the game's readings are within 0.1
// units of it, facing its tangent) at its speed (5 units a second, read with it). Between readings, twice a second,
// it is carried on along the rail at that speed; its body follows the same rail behind the head, each bone placed
// at its distance back along it, with the Wait loop's own movement kept on top. The game's "up" at the head is
// carried along the body (parallel transport), so the body does not twist where the rail climbs straight up.
// The body's line is drawn at the head's height (skin): the view's slant (TILT) then shows the body's own shape and
// not the rail's climb, so the body lies on its rail's line on the map wherever the rail climbs or dives (it slid off
// the line by TILT x the height difference, the more so zoomed out where the body is drawn longer, 2026-11-30); the
// climb shows as the body turning up or down along its rail. Measured on the running game (the drawn pixels' mean
// distance from their rail's line, at zoom 0.135, 0.3 and 1): Ice, on a rail climbing 990 units within 500 of it, 21,
// 21 and 46 px before, 2, 3 and 6 after; Fire (911) 5, 8 and 20 before, 2, 2 and 8 after; Light (level) 2, 2 and 4
// both ways.

// Not from the game (audit A49, to do): the light, its shading (0.5 + 0.7 x the facing), the slant TILT and the depth
// scale are the app's own, picked by eye; the models, their textures, rails and motion are the game's. The game's map
// draws its dragons as flat icons, so there is no in-game picture of this view to match; the frame dump of a dragon
// in the world (CLAUDE.md, TOTK_DUMP) would give its real lighting.
const Dragon3D = (() => {
  const MIN_LENGTH = 190;          // on-screen length (layout px) below which a dragon is drawn larger than life
  const TILT = 0.35;               // the 3D view's slant: how far a point's height moves it up the screen
  let manifest = null, gl = null, glCanvas = null, program = null, models = {}, textures = {}, failed = false;
  const tracks = {};               // kind -> {rail, s, dir, speed, up, t, fix}
  const rails = {};                // rail name -> {pts, cum, total, closed}

  const VS = `#version 300 es
  in vec3 aPos; in vec3 aNrm; in vec2 aUv; in vec2 aUv1; in uvec4 aBone; in vec4 aW;
  uniform highp sampler2D uSkin;   // this dragon's skinning matrices now, 3 texels (rows) a bone: to world - map centre
  uniform vec4 uMap;               // world (x, z) -> clip: x * uMap.x + uMap.z, z * uMap.y + uMap.w
  uniform float uTilt, uDepth, uBaseY;
  out vec2 vUv; out vec2 vUv1; out vec3 vN;
  mat4 bone(uint b) {
    int x = int(b) * 3;
    vec4 r0 = texelFetch(uSkin, ivec2(x, 0), 0), r1 = texelFetch(uSkin, ivec2(x + 1, 0), 0),
         r2 = texelFetch(uSkin, ivec2(x + 2, 0), 0);
    return mat4(r0.x, r1.x, r2.x, 0.0, r0.y, r1.y, r2.y, 0.0, r0.z, r1.z, r2.z, 0.0, r0.w, r1.w, r2.w, 1.0);
  }
  void main() {
    mat4 m = mat4(0.0);
    for (int i = 0; i < 4; i++) if (aW[i] > 0.0) m += aW[i] * bone(aBone[i]);
    vec4 w = m * vec4(aPos, 1.0);
    vN = normalize(mat3(m) * aNrm);
    vUv = vec2(aUv.x, 1.0 - aUv.y);        // the models' UVs count v from the bottom
    vUv1 = vec2(aUv1.x, 1.0 - aUv1.y);
    float up = w.y - uBaseY;               // height above the dragon's head, for the view's slant and depth
    gl_Position = vec4(w.x * uMap.x + uMap.z, (w.z - up * uTilt) * uMap.y + uMap.w, -up * uDepth, 1.0);
  }`;
  const FS = `#version 300 es
  precision mediump float;
  in vec2 vUv; in vec2 vUv1; in vec3 vN;
  uniform sampler2D uAlb, uEmc, uBelly; uniform float uEmcOn, uBellyOn; uniform vec3 uLight, uGlow;
  out vec4 o;
  void main() {
    // Opaque, as every material is in the game; the albedo's alpha is where the belly scales show instead.
    vec4 a = texture(uAlb, vUv);
    if (uBellyOn > 0.0) a.rgb = mix(texture(uBelly, vUv1).rgb, a.rgb, a.a);
    float d = max(dot(normalize(vN), uLight), 0.0);
    vec3 c = a.rgb * (0.5 + 0.7 * d) + texture(uEmc, vUv).r * uEmcOn * uGlow;
    o = vec4(c, 1.0);
  }`;


  function texture(name) {
    if (!name) return null;
    if (textures[name]) return textures[name];
    const t = gl.createTexture();
    textures[name] = t;
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, 1, 1, 0, gl.RGBA, gl.UNSIGNED_BYTE, new Uint8Array([128, 128, 128, 255]));
    const img = new Image();
    img.onload = () => {
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, img);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
    };
    img.src = `/assets/dragons/${encodeURIComponent(name)}.png?v=${manifest.version || 0}`;
    return t;
  }

  async function loadModel(name) {
    const m = manifest.models[name];
    const buf = await (await fetch(`/assets/dragons/${encodeURIComponent(name)}.bin?v=${manifest.version || 0}`)).arrayBuffer();
    const shapes = m.shapes.map((s) => {
      const n = s.vertices, at = s.offset;
      const vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      const parts = [['aPos', 3, 12], ['aNrm', 3, 12], ['aUv', 2, 8], ['aUv1', 2, 8], ['aBone', 4, 8], ['aW', 4, 16]];
      let o = at;
      for (const [attr, size, bytes] of parts) {
        const vb = gl.createBuffer();
        gl.bindBuffer(gl.ARRAY_BUFFER, vb);
        gl.bufferData(gl.ARRAY_BUFFER, new Uint8Array(buf, o, n * bytes), gl.STATIC_DRAW);
        const loc = gl.getAttribLocation(program, attr);
        gl.enableVertexAttribArray(loc);
        if (attr === 'aBone') gl.vertexAttribIPointer(loc, 4, gl.UNSIGNED_SHORT, 0, 0);
        else gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
        o += n * bytes;
      }
      const ib = gl.createBuffer();
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint32Array(buf, o, s.indices), gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      return { vao, count: s.indices, material: s.material };
    });
    const length = m.max[2] - m.min[2];
    models[name] = {
      shapes, bones: m.bones, frames: m.frames, seconds: m.seconds, length, back: -m.min[2], front: m.max[2],
      inv: new Float32Array(buf, m.inverse_bind, m.bones * 12),
      posed: new Float32Array(buf, m.matrices, m.bones * 12 * m.frames),
    };
  }

  async function init() {
    try {
      manifest = await (await fetch('/assets/dragons/dragons.json', { cache: 'no-store' })).json();
    } catch (e) {
      failed = true;
      return false;
    }
    glCanvas = document.createElement('canvas');
    glCanvas.id = 'dragongl';
    gl = glCanvas.getContext('webgl2', { premultipliedAlpha: true, alpha: true, antialias: true });
    if (!gl) { failed = true; return false; }
    // (a shader that does not compile or link leaves the dragons as pictures: before, a compile error rejected init
    // with `failed` still false, audit C91)
    try { program = glProgram(gl, VS, FS); } catch (e) { console.error(e); failed = true; return false; }
    // (a model that cannot be fetched leaves the pictures too, and says so once)
    try { await Promise.all(Object.keys(manifest.models).map(loadModel)); } catch (e) { console.error(e); failed = true; return false; }
    try {
      for (const r of await (await fetch('/api/dragons/rails')).json()) rails[r.name] = railOf(r);
    } catch (e) { /* no rails: the bodies stay straight */ }
    for (const d of Object.values(manifest.dragons)) for (const s of d.shapes) { texture(s.albedo); texture(s.emission); texture(s.belly); }
    // Above the overlay's rails, so a dragon flies over its route line.
    ($('overlay') || $('canvas')).after(glCanvas);
    return true;
  }

  // ---- drawing one dragon with the GL context

  const u = {};
  function uniform(name) { return u[name] || (u[name] = gl.getUniformLocation(program, name)); }

  const skinTex = {};               // kind -> its skinning matrices' texture
  // A material's glow colour at a time: its colour animation's samples, blended (the game's loop, in seconds).
  const glowNow = new Float32Array(3);
  function glowAt(g, time) {
    const n = g.samples.length, f = ((time / g.seconds) % 1) * n, i = Math.floor(f), u = f - i;
    const a = g.samples[i % n], b = g.samples[(i + 1) % n];
    for (let k = 0; k < 3; k++) glowNow[k] = a[k] + (b[k] - a[k]) * u;
    return glowNow;
  }

  function drawDragon(kind, skin, baseY, map, tilt, time) {
    const look = manifest.dragons[kind], m = models[look.model];
    let t = skinTex[kind];
    gl.activeTexture(gl.TEXTURE0);
    if (!t) {
      t = skinTex[kind] = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, m.bones * 3, 1, 0, gl.RGBA, gl.FLOAT, skin);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    } else {
      gl.bindTexture(gl.TEXTURE_2D, t);
      gl.texSubImage2D(gl.TEXTURE_2D, 0, 0, 0, m.bones * 3, 1, gl.RGBA, gl.FLOAT, skin);
    }
    gl.uniform1i(uniform('uSkin'), 0);
    gl.uniform4fv(uniform('uMap'), map);
    gl.uniform1f(uniform('uTilt'), tilt);
    gl.uniform1f(uniform('uBaseY'), baseY);
    gl.uniform1f(uniform('uDepth'), 1 / 2000);
    gl.uniform1i(uniform('uAlb'), 1);
    gl.uniform1i(uniform('uEmc'), 2);
    gl.uniform1i(uniform('uBelly'), 3);
    for (const s of look.shapes) {
      const sh = m.shapes[s.shape];
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D, texture(s.albedo));
      gl.activeTexture(gl.TEXTURE2);
      gl.bindTexture(gl.TEXTURE_2D, texture(s.emission || s.albedo));
      gl.uniform1f(uniform('uEmcOn'), s.emission ? 1 : 0);
      if (s.glow) gl.uniform3fv(uniform('uGlow'), glowAt(s.glow, time));
      gl.activeTexture(gl.TEXTURE3);
      gl.bindTexture(gl.TEXTURE_2D, texture(s.belly || s.albedo));
      gl.uniform1f(uniform('uBellyOn'), s.belly ? 1 : 0);
      gl.bindVertexArray(sh.vao);
      gl.drawElements(gl.TRIANGLES, sh.count, gl.UNSIGNED_INT, 0);
    }
    gl.bindVertexArray(null);
  }

  function begin(w, h, lightTurn = 0) {
    gl.useProgram(program);
    gl.viewport(0, 0, w, h);
    gl.enable(gl.DEPTH_TEST);
    gl.disable(gl.CULL_FACE);
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    // Light from above and the north-west of the map (as the map's relief is lit).
    const L = [-0.45, 0.8, -0.4], c = Math.cos(lightTurn), s = Math.sin(lightTurn);
    const v = [L[0] * c + L[2] * s, L[1], -L[0] * s + L[2] * c], n = Math.hypot(...v);
    gl.uniform3f(uniform('uLight'), v[0] / n, v[1] / n, v[2] / n);
  }

  // ---- 3 x 4 matrices (row-major: three rows of rotation | translation)

  function mul34(a, ao, b, bo, out, oo) {
    for (let r = 0; r < 3; r++) {
      const a0 = a[ao + r * 4], a1 = a[ao + r * 4 + 1], a2 = a[ao + r * 4 + 2], a3 = a[ao + r * 4 + 3];
      for (let c = 0; c < 4; c++) {
        out[oo + r * 4 + c] = a0 * b[bo + c] + a1 * b[bo + 4 + c] + a2 * b[bo + 8 + c] + (c === 3 ? a3 : 0);
      }
    }
  }

  const norm = (v) => { const n = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / n, v[1] / n, v[2] / n]; };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];

  // ---- rails: polylines by arc length

  function railOf(r) {
    const pts = r.line, cum = [0];
    for (let i = 1; i < pts.length; i++) {
      cum.push(cum[i - 1] + Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1], pts[i][2] - pts[i - 1][2]));
    }
    let total = cum[cum.length - 1];
    if (r.closed) {
      const a = pts[pts.length - 1], b = pts[0];
      total += Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]);
    }
    return { pts, cum, total, closed: r.closed };
  }

  // The point at arc length s (wrapped on a closed rail; beyond an open rail's ends, straight on).
  function railPoint(rail, s) {
    const { pts, cum, total, closed } = rail, n = pts.length;
    if (closed) s = ((s % total) + total) % total;
    else if (s <= 0 || s >= cum[n - 1]) {
      const end = s <= 0 ? 0 : n - 1, other = s <= 0 ? 1 : n - 2;
      const t = norm([0, 1, 2].map((k) => pts[end][k] - pts[other][k]));
      const over = s <= 0 ? -s : s - cum[n - 1];
      return [0, 1, 2].map((k) => pts[end][k] + t[k] * over);
    }
    let lo = 0, hi = n - 1;
    if (s >= cum[n - 1]) lo = n - 1;
    else while (hi - lo > 1) { const mid = (lo + hi) >> 1; if (cum[mid] <= s) lo = mid; else hi = mid; }
    const a = pts[lo], b = pts[(lo + 1) % n], len = (lo + 1 < n ? cum[lo + 1] : total) - cum[lo];
    const t = len > 0 ? (s - cum[lo]) / len : 0;
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  }

  // Arc length of the rail's point nearest p.
  function railProject(rail, p) {
    const { pts, cum, closed } = rail, n = pts.length;
    let best = Infinity, at = 0;
    for (let i = 0; i < (closed ? n : n - 1); i++) {
      const a = pts[i], b = pts[(i + 1) % n];
      const ab = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], ap = [p[0] - a[0], p[1] - a[1], p[2] - a[2]];
      const l2 = dot(ab, ab);
      const t = l2 > 0 ? Math.max(0, Math.min(1, dot(ap, ab) / l2)) : 0;
      const d = Math.hypot(ap[0] - ab[0] * t, ap[1] - ab[1] * t, ap[2] - ab[2] * t);
      if (d < best) { best = d; at = cum[i] + Math.sqrt(l2) * t; }
    }
    return at;
  }

  // ---- where each dragon is now: the game's reading on its rail, carried on at its speed

  function track(list) {
    const now = performance.now() / 1000;
    const seen = new Set();
    for (const d of list) {
      seen.add(d.kind);
      const rail = rails[d.rail];
      let t = tracks[d.kind];
      if (!rail) {
        tracks[d.kind] = { rail: null, pos: d.pos, forward: d.forward || [0, 0, 1], up: d.up || [0, 1, 0], t: now };
        continue;
      }
      const s = railProject(rail, d.pos);
      const tan = norm([0, 1, 2].map((k) => railPoint(rail, s + 1)[k] - railPoint(rail, s - 1)[k]));
      const dir = dot(tan, d.forward || tan) >= 0 ? 1 : -1;
      if (!t || t.rail !== rail || t.dir !== dir) {
        tracks[d.kind] = { rail, s, dir, speed: d.speed || 5, up: d.up || [0, 1, 0], t: now, fix: 0, readS: s, readT: now, run: 1 };
        continue;
      }
      // Where it was carried to since the last reading; what the reading says it is off by is taken out over the
      // next frames (a reading far off, a jump to another place on the rail, is taken at once).
      const ahead = t.s + t.dir * t.speed * t.run * (now - t.t);
      let off = s - ahead;
      if (rail.closed) off = (((off + rail.total / 2) % rail.total) + rail.total) % rail.total - rail.total / 2;
      // Carried on only while the game's dragon moves: when it moved less than 60% of what its speed gives between the
      // last two readings (the game paused, in a menu or the map: its dragons stand still), it is not carried on until
      // a reading says it moves, instead of running ahead and being pulled back at every reading (asked 2026-11-13).
      let moved = s - t.readS;
      if (rail.closed) moved = (((moved + rail.total / 2) % rail.total) + rail.total) % rail.total - rail.total / 2;
      const gap = now - t.readT, speed = d.speed || t.speed;
      if (gap > 0.2) { t.run = t.dir * moved < 0.6 * speed * gap ? 0 : 1; t.readS = s; t.readT = now; }
      Object.assign(t, { s: ahead, t: now, speed: d.speed || t.speed, up: d.up || t.up });
      if (Math.abs(off) > 50) { t.s = s; t.fix = 0; } else t.fix = off;
    }
    for (const k of Object.keys(tracks)) if (!seen.has(k)) delete tracks[k];
  }

  // The dragon's body now: {head, at(d)}: at(distance back from the head, world units) gives that point of the body
  // and its axes {p, x (right), y (up), z (the way it flies)}. Null when the dragon is not tracked.
  function body(kind, length) {
    const t = tracks[kind];
    if (!t) return null;
    if (!t.rail) {
      const z = norm(t.forward), x = norm(cross(t.up, z)), y = cross(z, x);
      return { head: t.pos, at: (d) => ({ p: [0, 1, 2].map((k) => t.pos[k] - z[k] * d), x, y, z }) };
    }
    const take = t.fix * 0.15;
    t.fix -= take;
    t.s += take;
    const sHead = t.s + t.dir * t.speed * t.run * (performance.now() / 1000 - t.t);
    const step = Math.max(2, length / 48), n = Math.ceil(length / step) + 1;
    const frames = [];
    let up = t.up;
    for (let i = 0; i <= n; i++) {
      const sd = sHead - t.dir * i * step;
      const p = railPoint(t.rail, sd), a = railPoint(t.rail, sd + t.dir), b = railPoint(t.rail, sd - t.dir);
      const z = norm([a[0] - b[0], a[1] - b[1], a[2] - b[2]]);
      up = norm([0, 1, 2].map((k) => up[k] - z[k] * dot(up, z)));
      const x = norm(cross(up, z));
      frames.push({ p, x, y: cross(z, x), z });
    }
    const f0 = frames[0];
    // The frame d back from the head, written into one frame kept for it (called for every bone, every frame: no
    // arrays made).
    const out = { p: [0, 0, 0], x: [0, 0, 0], y: [0, 0, 0], z: [0, 0, 0] };
    return {
      head: f0.p,
      at(d) {
        const { p, x, y, z } = out;
        if (d <= 0) {
          for (let k = 0; k < 3; k++) { p[k] = f0.p[k] - f0.z[k] * d; x[k] = f0.x[k]; y[k] = f0.y[k]; z[k] = f0.z[k]; }
          return out;
        }
        const f = Math.min(frames.length - 1.001, d / step), i = Math.floor(f), u = f - i;
        const a = frames[i], b = frames[i + 1];
        let zx = a.z[0] + (b.z[0] - a.z[0]) * u, zy = a.z[1] + (b.z[1] - a.z[1]) * u, zz = a.z[2] + (b.z[2] - a.z[2]) * u;
        let n = Math.hypot(zx, zy, zz) || 1;
        zx /= n; zy /= n; zz /= n;
        const ux = a.y[0] + (b.y[0] - a.y[0]) * u, uy = a.y[1] + (b.y[1] - a.y[1]) * u, uz = a.y[2] + (b.y[2] - a.y[2]) * u;
        // x = norm(up x z), y = z x x: as norm(cross(...)) and cross() did.
        let xx = uy * zz - uz * zy, xy = uz * zx - ux * zz, xz = ux * zy - uy * zx;
        n = Math.hypot(xx, xy, xz) || 1;
        xx /= n; xy /= n; xz /= n;
        for (let k = 0; k < 3; k++) p[k] = a.p[k] + (b.p[k] - a.p[k]) * u;
        z[0] = zx; z[1] = zy; z[2] = zz;
        x[0] = xx; x[1] = xy; x[2] = xz;
        y[0] = zy * xz - zz * xy; y[1] = zz * xx - zx * xz; y[2] = zx * xy - zy * xx;
        return out;
      },
    };
  }

  // The dragon's skinning matrices now: each bone of the loop's pose moved to its place along the body (how far
  // back it is in the model, its z, the head end near 0), keeping its offset across and up from the body's line;
  // all scaled by size about the head.
  const skinBuf = {};
  const A = new Float32Array(12), F = new Float32Array(12), B = new Float32Array(12);
  function skin(kind, size, time, centre) {
    const m = models[manifest.dragons[kind].model];
    const b = body(kind, (m.length + 40) * size);
    if (!b) return null;
    const out = skinBuf[kind] || (skinBuf[kind] = new Float32Array(m.bones * 12));
    const f = (time / m.seconds * m.frames) % m.frames, f0 = Math.floor(f), f1 = (f0 + 1) % m.frames, u = f - f0;
    for (let i = 0; i < m.bones; i++) {
      const o0 = (f0 * m.bones + i) * 12, o1 = (f1 * m.bones + i) * 12;
      for (let k = 0; k < 12; k++) A[k] = (m.posed[o0 + k] + (m.posed[o1 + k] - m.posed[o0 + k]) * u) * size;
      const back = -A[11];
      A[11] = 0;
      const fr = b.at(back);
      F[0] = fr.x[0]; F[1] = fr.y[0]; F[2] = fr.z[0]; F[3] = fr.p[0] - centre[0];
      F[4] = fr.x[1]; F[5] = fr.y[1]; F[6] = fr.z[1]; F[7] = b.head[1];      // (at the head's height: above)
      F[8] = fr.x[2]; F[9] = fr.y[2]; F[10] = fr.z[2]; F[11] = fr.p[2] - centre[1];
      mul34(F, 0, A, 0, B, 0);
      mul34(B, 0, m.inv, i * 12, out, i * 12);
    }
    return { skin: out, head: b.head };
  }

  function sizeFor(m) {
    // Life size, or MIN_LENGTH on screen when that is smaller.
    return Math.max(1, MIN_LENGTH * iconScale() / (m.length * state.scale));
  }

  function headOf(kind) {
    const t = tracks[kind];
    if (!t) return null;
    return t.rail ? railPoint(t.rail, t.s + t.dir * t.speed * t.run * (performance.now() / 1000 - t.t)) : t.pos;
  }

  // ---- C: live, in the overlay

  // Only the dragons on screen are posed and drawn (a dragon's body trails its head by its length); with none,
  // the overlay is cleared once and then left alone.
  let drewLast = true;
  function drawLive(list, show) {
    const w = canvas.width, h = canvas.height;
    const resized = glCanvas.width !== w || glCanvas.height !== h;
    if (resized) { glCanvas.width = w; glCanvas.height = h; }
    glCanvas.style.display = show ? '' : 'none';
    if (!show) { drewLast = true; return; }     // cleared again when shown
    const cw = canvas.clientWidth, ch = canvas.clientHeight, time = performance.now() / 1000;
    const seen = [];
    for (const d of list) {
      const head = headOf(d.kind);
      if (!head || !dragonOnLayer(head)) continue;
      const m = models[manifest.dragons[d.kind].model];
      const size = sizeFor(m), reach = (m.length + 40) * size * state.scale + 40;
      const [x, y] = toScreen(head[0], head[2]);
      if (x < -reach || y < -reach || x > cw + reach || y > ch + reach) continue;
      seen.push([d, m, size]);
    }
    if (!seen.length && !drewLast && !resized) return;
    drewLast = seen.length > 0;
    begin(w, h);
    for (const [d, m, size] of seen) {
      const sk = skin(d.kind, size, time + d.kind.length, [state.cx, state.cz]);
      if (sk) drawDragon(d.kind, sk.skin, sk.head[1], [2 * state.scale / cw, -2 * state.scale / ch, 0, 0], TILT, time);
    }
  }

  return {
    init, track, drawLive, headOf,
    get ready() { return !!manifest && !failed && Object.keys(models).length === Object.keys(manifest.models).length; },
    get failed() { return failed; },
    hide() { if (glCanvas) glCanvas.style.display = 'none'; },
  };
})();
