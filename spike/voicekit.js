// A made-up browser for the voice memories' page code (spike/test_voicepage.js, test_voiceplay.js, test_voiceimport.js): one
// or two windows running the shipped voice.js, voiceplay.js, voicemedia.js, voiceimport.js and voicefix.js whole, on a clock of
// its own, so that minutes of playing take no time and come out the same every run.
//
//   const pc = desk({ memories, sounds })             the clock, the server's answers and what the windows share
//   const w = pc.open(); pc.open({ compact: true })   a window: w('an expression') is what is in it now
//   await pc.run(2500)                                so many milliseconds go by
//   pc.heard, pc.chimes                               what sounded: {from, to (ms), win, id, at, till (s in the file)}, and
//                                                     the chimes: {t, win, which: the game's (pc.game: whether it has them),
//                                                     or the tones [Hz, Hz] made in their place, vol}
//
// The parts of a browser that matter here behave as they do in one. `localStorage` is one store for both windows, each with
// a copy of its own: a write reaches the store and then the other window's copy a few ms later, with a `storage` event there
// and none here; of two writes at once, both windows end with the one the store got last, and each has had an event with the
// other's. A sound's `play` and `pause` events come after play() and pause() have returned, and not at all once it is given
// another file; at its end come `pause`, then `ended`; its length is known only once it has loaded. A hidden window that has
// played nothing yet loads no sound file until it is seen (hide, show); a live stream plays there at once (streams: {muted,
// open}). A window never clicked where the browser wants a click
// first (shy; click) starts no sound, and its chimes' clock stands still until then. A window that is closed does nothing more
// (close: its page is told first, vanish: it is not).
'use strict';
const { loadPage, loadParts } = require('./jskit');

const settle = async () => { for (let i = 0; i < 3; i++) await new Promise((r) => { setImmediate(r); }); };
const C = loadParts(['core.js'], ['X0', 'LEVELS', 'MIN_SCALE']);     // (X0's line has the map's other sizes too)
const escapeHtml = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);

function element(id) {
  return { id, dataset: {}, on: {}, hidden: false, className: '', innerHTML: '', textContent: '', scrollTop: 0, hover: false,
           style: { setProperty() {} }, classList: { add() {}, remove() {}, toggle() {} },
           addEventListener(kind, fn) { (this.on[kind] = this.on[kind] || []).push(fn); },
           fire(kind, e) { return Promise.all((this.on[kind] || []).map((fn) => fn(e))); }, querySelector: () => null, querySelectorAll: () => [],
           matches() { return this.hover; }, append() {}, appendChild() {} };
}

// memories: [{id, who, no, pos, layer, title, found, sound}]; sounds: {id: {length: the file's seconds, broken, slow: ms its file
// takes to come, about: what
// the server says of it}}. feed: a live reading so many ms apart (0: none; pc.deaf: none any more, the server is gone). pc.slow:
// how many ms the chimes' files take to come.
function desk({ memories, sounds = {}, feed = 50, on = true }) {
  const DAY = 1.8e12;
  let t = 0, count = 0;
  const jobs = [], windows = [], store = new Map();
  const later = (fn, ms = 0, every = 0) => { jobs.push({ at: t + Math.max(0, ms || 0), n: ++count, fn, every }); return count; };
  const drop = (n) => { const k = jobs.findIndex((j) => j.n === n); if (k >= 0) jobs.splice(k, 1); };
  const pc = { memories, sounds, windows, heard: [], chimes: [], game: true, running: true, deaf: false, ver: 1, on, state: on ? 0 : null, get t() { return t; } };

  pc.run = async (ms) => {
    const end = t + ms;
    await settle();
    for (;;) {
      jobs.sort((a, b) => a.at - b.at || a.n - b.n);
      if (!jobs.length || jobs[0].at > end) break;
      const j = jobs.shift();
      t = Math.max(t, j.at);
      if (j.every) jobs.push({ ...j, at: t + j.every });
      j.fn();
      await settle();
    }
    t = end;
  };
  pc.playing = () => windows.filter((w) => w.audio.sounding).map((w) => w.win);
  // Something the server keeps has changed: every window hears of it at its next live reading.
  pc.news = (change) => { change(); pc.ver++; };
  if (feed) later(() => { for (const w of pc.deaf ? [] : windows) later(() => { if (w.up) w('noteVoice')({ voice: [pc.state, pc.ver], running: pc.running }); }, w.lag); }, 0, feed);

  function storage(w) {
    const mine = new Map(store), pending = new Map(), has = (k) => (mine.has(k) ? mine.get(k) : null);
    const put = (k, v) => { if (v === null) mine.delete(k); else mine.set(k, v); };
    w.took = (k, v, own) => {                      // the store's word on k, in the store's order
      if (own) { pending.set(k, pending.get(k) - 1); return; }
      const old = has(k);
      if (!(pending.get(k) > 0)) put(k, v);        // (this window's own still on its way there comes after it, and stays)
      if (w.up) w.fire('storage', { key: k, newValue: v, oldValue: old });
    };
    const write = (k, v) => {
      if (has(k) === v) return;
      put(k, v);
      pending.set(k, (pending.get(k) || 0) + 1);
      later(() => {
        if (v === null) store.delete(k); else store.set(k, v);
        for (const o of [...windows, w].filter((o, i, all) => all.indexOf(o) === i)) later(() => o.took(k, v, o === w), 2);
      }, 2);
    };
    return { getItem: has, setItem: (k, v) => write(k, String(v)), removeItem: (k) => write(k, null) };
  }

  const sound = (w, later) => class {
    constructor(url) {
      Object.assign(this, { dataset: {}, paused: true, ended: false, volume: 1, muted: false, on: {}, base: 0, sounding: null, url: '', duration: NaN, loads: 0, srcObject: null });
      w.audio = w.audio || this;                   // (voiceplay.js's; the others come after it)
      if (url) this.src = url;
    }
    addEventListener(kind, fn, o = {}) { (this.on[kind] = this.on[kind] || []).push({ fn, once: !!o.once }); }
    fire(kind) {
      const list = this.on[kind] || [];
      this.on[kind] = list.filter((h) => !h.once);
      for (const h of list) h.fn({ type: kind });
      if (this[`on${kind}`]) this[`on${kind}`]({ type: kind });
    }
    removeAttribute() { this.stop(); this.url = ''; this.loads++; }
    load() {}
    get currentTime() { return this.sounding ? Math.min(this.duration, this.base + (t - this.sounding.from) / 1000) : this.base; }
    set currentTime(s) { const was = this.sounding; this.stop(); this.base = s; this.ended = false; if (was) this.go(); }
    get src() { return this.url; }
    set src(url) {
      this.stop();
      Object.assign(this, { url, base: 0, duration: NaN, paused: true, ended: false });
      const n = ++this.loads, s = pc.sounds[(/[?&]id=([^&]*)/.exec(url) || [])[1]];
      w.loaded.push(url);
      const load = () => later(() => {
        if (n !== this.loads) return;
        if (!s || s.broken) { this.fire('error'); return; }
        this.duration = s.length;
        this.fire('loadedmetadata');
      }, (s && s.slow) || 20);
      if (w.hidden && !w.played) w.waiting.push(load); else load();
    }
    go() {
      w.played = true;
      const s = this.sounding = { from: t, to: null, win: w.win, id: (/[?&]id=([^&]*)/.exec(this.url) || [])[1], at: this.base };
      later(() => {
        if (this.sounding !== s) return;
        this.stop();
        this.paused = this.ended = true;
        this.fire('pause');
        this.fire('ended');
      }, (this.duration - this.base) * 1000);
    }
    stop() {
      if (!this.sounding) return;
      this.base = this.currentTime;
      if (!this.muted) pc.heard.push({ ...this.sounding, to: t, till: +this.base.toFixed(3) });
      this.sounding = null;
    }
    play() {
      if (this.srcObject) {
        w.streams.push(this.srcObject);
        if (w.refuses-- > 0) return Promise.reject(new Error('not now'));
        this.srcObject.muted = this.muted;
        w.played = true;
        return Promise.resolve();
      }
      if (w.shy) return Promise.reject(Object.assign(new Error('the window was never clicked'), { name: 'NotAllowedError' }));
      const still = this.paused;
      this.paused = this.ended = false;
      return new Promise((ok, no) => {
        const start = () => later(() => { if (!this.paused && !this.sounding) this.go(); ok(); }, 5);
        if (still) this.tell('play');
        if (this.duration >= 0) { start(); return; }         // (NaN until it has loaded)
        this.addEventListener('loadedmetadata', start, { once: true });
        this.addEventListener('error', () => no(new Error('no such sound')), { once: true });
      });
    }
    pause() { if (this.paused) return; this.paused = true; this.stop(); this.tell('pause'); }
    tell(kind) { const n = this.loads; later(() => { if (n === this.loads) this.fire(kind); }); }
  };

  // The chimes' side: what is started, and when; stopped before its time it does not sound.
  const mixer = (w) => class {
    constructor() { this.destination = {}; this.off = w.shy ? null : 0; }       // (off: how far its clock is behind)
    get state() { return this.off === null ? 'suspended' : 'running'; }
    get currentTime() { return this.off === null ? 0 : t / 1000 - this.off; }
    resume() {
      if (!w.shy && this.off === null) { this.off = t / 1000; for (const go of w.held_.splice(0)) go(); }
      return w.shy ? new Promise((ok) => { w.clicked.push(() => { this.resume(); ok(); }); }) : Promise.resolve();
    }
    createGain() {
      const g = { value: 1, setValueAtTime(v) { this.value = v; }, exponentialRampToValueAtTime() {} };
      return { gain: g, connect: (to) => to };
    }
    node(more) {
      let rec = null, gain = null;
      const one = { ...more, connect(to) { gain = to.gain; return to; },
               start: (when = 0) => {
                 const go = () => { rec = { t: Math.max(t, Math.round((when + this.off) * 1000)), win: w.win, which: one.buffer ? one.buffer.which : one.tones.join(), vol: gain.value }; pc.chimes.push(rec); };
                 if (this.off === null) w.held_.push(go); else go();
               },
               stop: (when = 0) => { if (rec && Math.max(t, (when + this.off) * 1000) <= rec.t && pc.chimes.includes(rec)) pc.chimes.splice(pc.chimes.indexOf(rec), 1); } };
      return one;
    }
    createBufferSource() { return this.node({ buffer: null }); }
    createOscillator() { const tones = []; return this.node({ tones, frequency: { setValueAtTime(hz) { tones.push(hz); } } }); }
    async decodeAudioData(b) { return b; }
    createMediaStreamDestination() { this.live = { open: true }; return { stream: this.live }; }
    async close() { if (this.live) this.live.open = false; }
  };

  // What a click or a change on an element with these data- attributes hands the page ({vi: 'keep'}), within others (up).
  pc.on_ = (data, more = {}, up = {}) => { const el = { dataset: data, ...more, closest: (q) => { const k = /^\[data-([a-z]+)\]$/.exec(q)[1]; return k in data ? el : up[k] ? { dataset: { [k]: up[k] } } : null; } }; return { target: el, preventDefault() {} }; };

  // lag: how much later than the other window it hears a live reading. shy: a window the browser lets no sound start in yet.
  // hidden: one opened minimised. refuses: how many times a live stream does not play there.
  pc.open = ({ compact = false, lag = 0, shy = false, hidden = false, refuses = 0, state = {}, ...more } = {}) => {
    let page = null;
    const w = (code) => page(code), els = new Map(), handlers = {};
    Object.assign(w, { win: compact ? 'compact' : 'main', up: true, lag, shy, hidden, played: false, waiting: [], loaded: [], streams: [], refuses, audio: null, asked: [], held_: [], clicked: [], holds: 0, pictures: [],
                       $: (id) => { if (!els.has(id)) els.set(id, element(id)); return els.get(id); },
                       fire: (kind, e = {}) => { for (const fn of handlers[kind] || []) fn(e); } });
    const listen = (kind, fn) => { (handlers[kind] = handlers[kind] || []).push(fn); };
    const mine = (fn, ms, every) => later(() => { if (w.up) fn(); }, ms, every);             // (of this window, while it is there)
    w.$('book').hidden = w.$('voicebar').hidden = true;            // (as index.html has them)
    page = loadPage(['voice.js', 'voiceplay.js', 'voicemedia.js', 'voicepic.js', 'voiceimport.js', 'voicefix.js'], {
      COMPACT: compact, $: w.$, document: { querySelector: () => null, querySelectorAll: () => [], addEventListener: listen, createElement: element, get visibilityState() { return w.hidden ? 'hidden' : 'visible'; } },
      addEventListener: listen, localStorage: storage(w), Audio: sound(w, mine), Intl, URLSearchParams, btoa, navigator: {}, Image: class { set src(url) { w.pictures.push(url); } }, File: class {},
      canvas: { addEventListener: (kind, fn) => listen(`map ${kind}`, fn) }, drag: null,
      Date: class extends Date { static now() { return DAY + t; } }, performance: { now: () => t },
      setTimeout: mine, clearTimeout: drop, setInterval: (fn, ms) => mine(fn, ms, ms), clearInterval: drop, requestAnimationFrame: (fn) => mine(() => fn(t), 16), cancelAnimationFrame: drop,
      getJSON: (url) => new Promise((ok, no) => {
        w.asked.push(url);
        const id = (/^\/api\/voice\/about\?id=(.*)$/.exec(url) || [])[1], s = id && pc.sounds[id];
        mine(() => {
          if (url === '/api/voice') ok(pc.public());
          else if (s) ok({ key: `${id}-1`, long: null, shape: '', talk: [], name: '', words: null, exact: null, ...s.about });
          else no(new Error('404'));
        }, 10);
      }),
      postJSON: async () => ({ ok: true }), AudioContext: mixer(w),
      fetch: (url) => new Promise((ok) => {
        const which = (/^\/api\/voice\/chime\?k=(.*)$/.exec(url) || [])[1];
        mine(() => ok({ ok: !!which && pc.game, arrayBuffer: async () => ({ which }) }), pc.slow || 10);
      }),
      state: { showUndiscovered: false, layer: 'surface', enabled: { voice: true }, live: [0, 0, 0], running: true, cx: 0, cz: 0, scale: 1, markers: [], done: '', dungeon: null, ...state },
      book: { view: null }, card: { m: null }, toFront: (el) => { w.front = el.id; }, mapView: { w: 1000, h: 600 }, UI_FPS: 30, WARP_KINDS: { decide: { anim: 'DecideEffect', frames: 30, extra: { Select: 1 } } }, devicePixelRatio: 1, layerOf: () => 'surface', regionOf: () => 'a region', variant: () => 'v',
      draw() {}, iconsArrived() {}, setDone() {}, doneChanged() {}, renderBook() {}, closeBook() {}, finishMapChange() {},
      openBook: (view) => { page('book').view = view; w.$('book').hidden = false; }, pauseFollow: () => { w.held = true; w.holds++; }, setLayer: (layer) => { page('state').layer = layer; },
      focus: { icons: new Set() }, focusKeeps: () => true, focusChanged() {}, keyOf: (m) => m.vid,
      X0: C.X0, Z0: C.Z0, SECTION: C.SECTION, COLS: C.COLS, ROWS: C.ROWS, LEVELS: C.LEVELS, MIN_SCALE: C.MIN_SCALE, MAX_SCALE: C.MAX_SCALE, escapeHtml,
      ...more });
    w.vanish = () => { w.up = false; w.audio.stop(); windows.splice(windows.indexOf(w), 1); };
    w.close = () => { w.fire('pagehide'); w.vanish(); };
    w.click = () => { w.shy = false; for (const go of w.clicked.splice(0)) go(); };
    w.hide = () => { w.hidden = true; w.fire('visibilitychange'); };
    w.show = () => { w.hidden = false; for (const load of w.waiting.splice(0)) load(); w.fire('visibilitychange'); };
    windows.push(w);
    page('takeVoice')(pc.public());
    return w;
  };
  pc.public = () => ({ ver: pc.ver, on: pc.on, memories: pc.memories.map((m) => ({ ...m })), ...(pc.photos ? { photos: { ...pc.photos } } : {}) });
  return pc;
}

module.exports = { desk, settle, C };
