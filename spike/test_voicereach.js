// Checks the trial of the voice memories' distances (app/web/voicereach.js; it goes with it): what a slider moved does to the other two
// and tells the server, that news from the server does not pull it back while it is moved, and which circles are drawn.
//
//   node spike/test_voicereach.js        (spike/run_tests.py runs it with the others)
'use strict';
const { check, done, loadScript } = require('./jskit');

const M = (id, layer, x, found = 0, more = {}) => ({ m: { vid: id, layer, pos: [x, 200, 0], ...more }, v: { id, layer, pos: [x, 200, 0], found } });
const all = [M('zelda-1', 'surface', 0), M('zelda-2', 'surface', 300, 5), M('zelda-3', 'surface', 9000), M('zelda-9', 'surface', 100, 0, { dungeon: 'castle' }), M('rauru-1', 'sky', 0)];

function page(trial) {
  const jobs = [], posts = [], drawn = [];
  const voice = { trial, list: all.map((a) => a.v), byId: new Map(all.map((a) => [a.v.id, a.v])), markers: all.map((a) => a.m) };
  const state = { layer: 'surface', scale: 2, markers: [{ type: 'korok' }, ...voice.markers], dungeon: null, live: null, hideIcons: false };
  class Path2D { constructor() { this.arcs = []; } moveTo() {} arc(x, y, r) { this.arcs.push([x, y, r]); } }
  const ctx = { save() {}, restore() {}, setLineDash() {}, beginPath() {}, arc(x, y, r) { drawn.push({ dot: [x, y] }); }, fill(p) { if (p) drawn.push({ fill: p.arcs }); }, stroke(p) { drawn.push({ line: p.arcs }); } };
  const w = loadScript('voicereach.js', { voice, state, ctx, Path2D, COMPACT: true, FLOATING: [], draw: () => {}, $: () => ({ addEventListener() {} }), closeBook() {}, voiceKindOn() {}, loadVoice() { w.again = true; },
    toScreen: (x) => [500 + x * 2, 300], markerShown: (i) => state.markers[i].vid !== 'zelda-1', setTimeout: (fn) => { jobs.push(fn); return jobs.length; }, clearTimeout: (n) => { jobs[n - 1] = null; },
    postJSON: async (url, body) => { posts.push(JSON.parse(JSON.stringify({ url, ...body }))); return { ok: w.ok !== false }; } });
  const go = async () => { for (const fn of jobs.splice(0)) if (fn) await fn(); };
  return { w, voice, state, posts, drawn, go };
}
const T = (reach, shown = true) => ({ reach, first: [15, 40, 200], shown });

(async () => {
  const none = page(undefined);
  none.w.drawVoiceReach(1000, 600);
  check('a server that says nothing of it (the packaged program): no circles', none.drawn.length === 0 && none.w.vreach.now === null, none.drawn);

  const p = page(T([15, 40, 200]));
  const now = () => p.w.vreach.now.join();
  p.w.voiceReachSet(2, 30);
  check('one pulse nearer than two: these come in with it', now() === '15,30,30', now());
  p.w.voiceReachSet(0, 35);
  check('found farther off than both: they go out with it', now() === '35,35,35', now());
  p.w.voiceReachSet(1, 20);
  check('two pulses nearer than found', now() === '20,20,35', now());
  p.voice.trial = T([15, 40, 200]);
  p.w.voiceReachTake();
  check('news from before is not taken while a slider is moved', now() === '20,20,35', now());
  await p.go();
  check('the server is told once, of the last', p.posts.length === 1 && p.posts[0].url === '/api/voice/trial' && p.posts[0].reach.join() === '20,20,35' && p.posts[0].shown === true, p.posts);
  p.voice.trial = T([10, 50, 150]);
  p.w.voiceReachTake();
  check('... and after that its news is: from the other window', now() === '10,50,150', now());
  p.w.ok = false;
  p.w.voiceReachSet(2, 180);
  await p.go();
  check('not taken by the server: what it goes by is asked again', p.w.again === true && !p.w.vreach.busy, p.w.again);

  check('the button tells of numbers that are not the usual ones', page(T([15, 40, 200])).w.voiceReachName() === 'Distances' && page(T([20, 40, 120], false)).w.voiceReachName() === 'Distances: 20, 40, 120 m',
        page(T([20, 40, 120], false)).w.voiceReachName());

  const q = page(T([15, 40, 200])), seen = () => { q.drawn.length = 0; q.w.drawVoiceReach(1000, 600); return q.drawn; };
  const fills = (d) => d.filter((x) => x.fill).map((x) => x.fill), lines = (d) => d.filter((x) => x.line).map((x) => x.line);
  let d = seen();
  check('three circles round each one not found of the layer in view, the widest first, at the map\'s scale', JSON.stringify(fills(d)) ===
        JSON.stringify([400, 80, 30].map((r) => [[500, 300, r], [700, 300, r]])), fills(d));
  check('... only a line round a found one, and none round one far out of view', lines(d).length === 6 && JSON.stringify(lines(d)[1]) === '[[1100,300,400]]', lines(d));
  check('... and a dot where the map shows no icon', JSON.stringify(d.filter((x) => x.dot).map((x) => x.dot)) === '[[500,300]]', d.filter((x) => x.dot));
  q.state.dungeon = { key: 'castle' };
  d = seen();
  check('on the Castle\'s own map only those in it', fills(d).every((f) => f.length === 1 && f[0][0] === 700), fills(d));
  q.voice.trial = T([15, 40, 200], false);
  q.w.voiceReachTake();
  check('closed: none', seen().length === 0, q.drawn);
  done();
})();
