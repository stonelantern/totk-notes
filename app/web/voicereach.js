// A TRIAL, not for a release (the player, 2026-12-25: "temporarily draw the radius of the icons ... and give me sliders"): how near a
// voice memory is found, and from how far the sensor pulses twice and once, drawn as circles round every one on the map and set by hand
// while the game runs. The server keeps the numbers and goes by them (voicememories.py "trial"), and says nothing of them in the
// packaged program, so nothing of this shows there. Once the player has chosen, their numbers become the constants and all of it goes:
// this file, its line in index.html, and what is named "trial" or voiceReach... in voicememories.py, server.py, voice.js, mapgl.js and
// the tests (spike/test_voice.py fails while it is here and the version is 1.5.0). With "found" nearer than 15, look at how far the places
// were taken from the guides' (spike/voice_merge.py REACH).
'use strict';

// What each is, the slider's ends and step, the colour of its circle (the sensor's green; gold as what is found) and how it is known.
const REACH_KINDS = [
  { name: 'Found', from: 5, to: 40, step: 1, rgb: '255, 214, 92', tint: 0.2, why: 'Measured on the official app, to about 1 m. Mind: a memory whose gold circle reaches Link is found, and stays found' },
  { name: 'Two pulses', from: 15, to: 150, step: 1, rgb: '110, 255, 150', tint: 0.13, why: 'Measured there too: between 39 and 47 m' },
  { name: 'One pulse', from: 50, to: 400, step: 5, rgb: '170, 235, 255', tint: 0.1, why: 'The official app still pulses at 140 m; where it stops is not known, 200 is our own choice' },
];
const vreach = { now: null, shown: false, busy: false, timer: 0, sent: 0, el: null };

// The button on the book's page, which tells of numbers that are not the usual ones: they stay in force with the panel closed.
const voiceReachName = () => (vreach.now.every((v, i) => v === voice.trial.first[i]) ? 'Distances' : `Distances: ${vreach.now.join(', ')} m`);

// The server's news (voice.js takeVoice); not while a slider is being moved, whose numbers are newer.
function voiceReachTake() {
  if (!voice.trial || vreach.busy) return;
  Object.assign(vreach, { now: [...voice.trial.reach], shown: voice.trial.shown });
  voiceReachPanel();
  draw();
}

function voiceReachSend() {
  vreach.busy = true;
  clearTimeout(vreach.timer);
  vreach.timer = setTimeout(async () => {
    vreach.timer = 0;
    const n = ++vreach.sent, res = await postJSON('/api/voice/trial', { reach: vreach.now, shown: vreach.shown }).catch(() => null);
    if (n !== vreach.sent || vreach.timer) return;
    vreach.busy = false;
    if (!res || !res.ok) loadVoice();              // (not taken: what the server goes by)
  }, 120);
}

// One of the three, and those it would pass with it: what is found is never farther off than two pulses, nor these than one.
function voiceReachSet(i, value) {
  vreach.now[i] = value;
  for (let k = i + 1; k < 3; k++) vreach.now[k] = Math.max(vreach.now[k], vreach.now[k - 1]);
  for (let k = i - 1; k >= 0; k--) vreach.now[k] = Math.min(vreach.now[k], vreach.now[k + 1]);
  voiceReachPanel();
  voiceReachSend();
  draw();
}
function voiceReachShow(on) {
  vreach.shown = on;
  if (on) voiceKindOn();
  voiceReachPanel();
  voiceReachSend();
  draw();
}

// The panel, in the main window (the Compact window draws the circles too).
function voiceReachPanel() {
  if (COMPACT) return;
  if (!vreach.el) {
    const css = document.createElement('style'), el = vreach.el = document.createElement('div');
    css.textContent = `#vreach { position: fixed; right: 16px; top: 64px; z-index: 6; width: 300px; padding: 10px 13px 12px; border-radius: 8px; background: var(--glass-hi);
        border: 1px solid var(--line); box-shadow: 0 6px 22px rgba(0, 0, 0, .55); color: var(--text); font-size: 13px; }
      #vreach[hidden], #vreach [hidden] { display: none; }
      #vreach.front { z-index: 7; }
      #vreach .vrx { position: absolute; right: 6px; top: 4px; border: 0; background: none; color: var(--muted); font-size: 19px; line-height: 1; padding: 3px 6px; cursor: pointer; }
      #vreach .vrx:hover { color: var(--text); }
      #vreach label { display: grid; grid-template-columns: 14px 1fr auto; gap: 0 8px; align-items: center; margin-top: 10px; }
      #vreach label i { width: 12px; height: 12px; border-radius: 50%; border: 2px solid rgb(var(--c)); background: rgba(var(--c), .25); }
      #vreach label input { grid-column: 1 / -1; width: 100%; margin: 4px 0 1px; accent-color: rgb(var(--c)); }
      #vreach label small { grid-column: 1 / -1; }
      #vreach small, #vreach p { color: var(--muted); font-size: 12px; margin: 0; }
      #vreach p { margin: 11px 0 9px; }
      #vreach .vrstay { display: block; margin-top: 7px; }`;
    document.head.append(css);
    el.id = 'vreach';
    el.innerHTML = '<button class="vrx" title="Hide the circles">×</button><b>Voice memory distances</b>' + REACH_KINDS.map((k, i) =>
      `<label style="--c: ${k.rgb}"><i></i><span>${k.name}</span><b></b><input type="range" min="${k.from}" max="${k.to}" step="${k.step}" data-vr="${i}"><small>${k.why}</small></label>`).join('') +
      '<p></p><button class="btn small" data-vr="first"></button><small class="vrstay">Yours stay in force when this is closed.</small>';
    document.body.append(el);
    FLOATING.push('vreach');                       // (over an icon's card once it is pressed, as that is over it: card.js)
    el.addEventListener('input', (e) => { voiceReachSet(+e.target.dataset.vr, +e.target.value); });
    el.addEventListener('click', (e) => {
      if (e.target.closest('.vrx')) voiceReachShow(false);
      else if (e.target.dataset.vr === 'first') { vreach.now = [...voice.trial.first]; voiceReachPanel(); voiceReachSend(); draw(); }
    });
  }
  const { el, now } = vreach, first = voice.trial.first;
  el.hidden = !vreach.shown;
  el.querySelectorAll('label').forEach((row, i) => { row.querySelector('b').textContent = `${now[i]} m`; row.querySelector('input').value = now[i]; });
  const back = el.querySelector('[data-vr="first"]');
  back.textContent = `Back to ${first[0]}, ${first[1]} and ${first[2]} m`;
  back.disabled = el.querySelector('.vrstay').hidden = now.every((v, i) => v === first[i]);
  voiceReachLink();
}

// How far Link is from the nearest one that is not found, as the sensor measures it: straight, so height counts too.
function voiceReachLink() {
  if (!vreach.el || vreach.el.hidden) return;
  let say = 'With the game running, this says how far Link is from the nearest one not found.';
  if (state.live) {
    const [x, y, z] = state.live, off = (v) => Math.hypot(v.pos[0] - x, v.pos[1] - y, v.pos[2] - z), left = voice.list.filter((v) => !v.found);
    const v = left.reduce((a, b) => (a && off(a) <= off(b) ? a : b), null), up = v && Math.round(v.pos[1] - y);
    if (v) say = `Link is ${Math.round(off(v))} m from the nearest one not found${Math.abs(up) >= 5 ? `, which is ${Math.abs(up)} m ${up > 0 ? 'higher' : 'lower'} (height counts too)` : ''}.`;
  }
  const p = vreach.el.querySelector('p');
  if (p.textContent !== say) p.textContent = say;
}

// The circles, on the map's 2D overlay: of every memory of the layer in view the sensor still listens for, shown on the map or not (one
// that is not gets a dot in its middle); of the found ones, which it leaves alone, only thin lines.
function drawVoiceReach(w, h) {
  if (!vreach.shown || !vreach.now || state.hideIcons) return;
  voiceReachLink();
  const dg = state.dungeon, base = state.markers.indexOf(voice.markers[0]), here = [];
  voice.markers.forEach((m, j) => {
    if (m.layer !== state.layer || (dg && m.dungeon !== dg.key)) return;
    const [x, y] = toScreen(m.pos[0], m.pos[2]);
    here.push({ x, y, found: !!voice.byId.get(m.vid).found, icon: markerShown(base + j) });
  });
  ctx.save();
  ctx.setLineDash([]);
  for (let i = 2; i >= 0; i--) {
    const r = vreach.now[i] * state.scale, { rgb, tint } = REACH_KINDS[i], paths = [new Path2D(), new Path2D()];
    for (const { x, y, found } of here) {
      if (x < -r || y < -r || x > w + r || y > h + r) continue;
      paths[+found].moveTo(x + r, y);
      paths[+found].arc(x, y, r, 0, 2 * Math.PI);
    }
    ctx.fillStyle = `rgba(${rgb}, ${tint})`;
    ctx.fill(paths[0]);                             // (all at once: where two lie over each other it is no brighter)
    ctx.lineWidth = 1.5;
    ctx.strokeStyle = `rgba(${rgb}, .85)`;
    ctx.stroke(paths[0]);
    ctx.lineWidth = 1;
    ctx.strokeStyle = `rgba(${rgb}, .3)`;
    ctx.stroke(paths[1]);
  }
  ctx.fillStyle = `rgb(${REACH_KINDS[0].rgb})`;
  for (const { x, y, icon } of here) if (!icon) { ctx.beginPath(); ctx.arc(x, y, 2, 0, 2 * Math.PI); ctx.fill(); }
  ctx.restore();
}

$('bookbody').addEventListener('click', (e) => {
  if (!e.target.closest('[data-vreach]')) return;
  closeBook();
  voiceReachShow(true);
});
voiceReachTake();
