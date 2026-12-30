// Takes the pictures of README.md again (docs/pictures/), so that they show the app as it is now:
//   node spike/readme_pictures.js ADDRESS [NAME,NAME...]
// ADDRESS is the one a test server prints, with its key (CLAUDE.md "Running and testing"): one on a copy of the app's data and of the
// saves, as this pins places there. `map` and `compact` are of the running game, Link in the world, which spike/gamerun.py can play by
// itself: they are taken when it runs and otherwise left as they are. The others stand on a reading written down from a game (READING),
// so that Link's card is filled in as it is in play. A research script, not one of run_tests.py's: it needs a browser and the app's data.
//
// It is the app's own page in a hidden, silent Chrome or Edge. The repository is public, so no picture may show what is not ours to give
// or is somebody's own: a memory's words or the official app's pictures, the texts of the Compendium and the Adventure Log, the album's
// photos, a folder of this computer. Look at each before it is committed.
'use strict';
const { spawn } = require('child_process');
const fs = require('fs');
const os = require('os');
const path = require('path');

const [address, only] = process.argv.slice(2), OUT = path.join(__dirname, '..', 'docs', 'pictures');
if (!/^http:\/\/127\.0\.0\.1:\d+\/\?key=/.test(address || '')) {
  console.log('usage: node spike/readme_pictures.js "http://127.0.0.1:PORT/?key=..." [map,compact,route,voice-memories,autobuild,regions,depths,sky]');
  process.exit(2);
}
const PORT = 9391, QUALITY = 88;

// Beside Hyrule Castle Town's shrine, read off the running game on 2026-12-28.
const READING = { running: true, pos: [-225.3, 126.97, -462.79], facing: [-0.87, -0.5], camera: [-0.55, -0.83], map: 'MainField', layer: 'surface', health: 0,
  vals: { rupees: 68559, hearts: 16.5, maxHearts: 35, playtime: 403800, maxStamina: 3000 }, stamina: { now: 3000, tired: false, extra: 0, max: 3000 } };

// The browser's page: `run` a function in it, `wait` until one there is true, `take` a picture.
async function openPage(url, width, height, scale) {
  const env = process.env, exe = [[env.ProgramFiles, 'Google/Chrome/Application/chrome.exe'], [env['ProgramFiles(x86)'], 'Google/Chrome/Application/chrome.exe'],
                                  [env['ProgramFiles(x86)'], 'Microsoft/Edge/Application/msedge.exe'], [env.ProgramFiles, 'Microsoft/Edge/Application/msedge.exe']]
    .filter(([root]) => root).map((p) => path.join(...p)).find((p) => fs.existsSync(p));
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'totknotes-pictures-'));
  const browser = spawn(exe, ['--headless=new', `--remote-debugging-port=${PORT}`, `--user-data-dir=${dir}`, '--no-first-run', '--no-default-browser-check',
                              '--disable-extensions', '--mute-audio', 'about:blank'], { stdio: 'ignore' });
  const nap = (ms) => new Promise((ok) => setTimeout(ok, ms));
  let tab = null;
  for (let k = 0; k < 100 && !tab; k++) {
    tab = await fetch(`http://127.0.0.1:${PORT}/json`).then((r) => r.json()).then((all) => all.find((t) => t.type === 'page'), () => null);
    if (!tab) await nap(100);
  }
  const ws = new WebSocket(tab.webSocketDebuggerUrl), waits = new Map();
  let n = 0;
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = no; });
  ws.onmessage = (e) => { const d = JSON.parse(e.data); if (waits.has(d.id)) { waits.get(d.id)(d.result || {}); waits.delete(d.id); } };
  const send = (method, params = {}) => new Promise((ok) => { waits.set(++n, ok); ws.send(JSON.stringify({ id: n, method, params })); });
  const run = async (f, ...args) => {
    const v = await send('Runtime.evaluate', { expression: `(${f})(${args.map((a) => JSON.stringify(a)).join(',')})`, awaitPromise: true, returnByValue: true });
    if (v.exceptionDetails) throw new Error(v.exceptionDetails.exception.description);
    return v.result && v.result.value;
  };
  const wait = async (f, ms) => {
    for (const end = Date.now() + ms; Date.now() < end; await nap(150)) if (await run(f).catch(() => false)) return true;
    return false;
  };
  await send('Page.enable');
  await send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: scale, mobile: false });
  await send('Page.navigate', { url });
  return { run, wait, nap,
    take: async (name, clip) => {
      if (await run(() => { const up = !!tour.el; tourEnd(); return up; })) await nap(600);        // (a new player's first tour comes late)
      const { data } = await send('Page.captureScreenshot', { format: 'jpeg', quality: QUALITY, ...(clip ? { clip: { ...clip, scale: 1 } } : {}) });
      fs.writeFileSync(path.join(OUT, `${name}.jpg`), Buffer.from(data, 'base64'));
      console.log(`${name}.jpg`);
    },
    close: async () => {
      await Promise.race([send('Browser.close'), nap(2000)]);
      browser.kill();
      for (let k = 0; k < 40; k++) { try { fs.rmSync(dir, { recursive: true, force: true }); return; } catch (e) { await nap(100); } }
    } };
}

// ---- what each picture shows

const live = async (p) => p.wait(() => state.live && state.running, 4000);
// (The page's own readings stop, and this one comes in their place. With the first one the map goes to Link: what a picture asks of it before
// that is lost, and the sky's showed the surface.)
const written = async (p) => {
  await p.run((r) => {
    applyLive = ((real) => (res) => { if (res.written) real(res); })(applyLive);
    setInterval(() => applyLive({ ...r, voice: [voice.near || 0, voice.ver], written: true, t: performance.now() / 1000 }), 200);
  }, READING);
  await p.wait(() => state.live && $('followchip').textContent === 'Following Link', 5000);
  await p.nap(500);
};
const undiscovered = (p, on) => p.run((v) => { const box = $('undiscovered'); if (box.checked !== v) box.click(); }, on);
const unpin = (p) => p.run(() => { focus.icons.clear(); Object.assign(focus, { showAll: false, still: true, foot: true, route: true }); focusChanged(); });
const book = async (p, name, view) => {
  await p.run((v) => openBook(v), view);
  await p.nap(2000);
  await p.take(name, await p.run(() => { const r = document.querySelector('#book .book').getBoundingClientRect(); return { x: r.x, y: r.y, width: r.width, height: r.height }; }));
};
const layer = async (p, name) => {
  await unpin(p);
  await undiscovered(p, false);
  await p.run((l) => { pauseFollow(); setLayer(l); }, name);
  await p.nap(2600);
  if (await p.run(() => state.layer) !== name) throw new Error(`the map does not show ${name}`);
  await p.take(name);
};

const PICTURES = {
  // The map on Link with a shrine's card open beside him, and the Compact window at the same moment.
  map: { size: [1600, 900, 1], game: true, make: async (p) => {
    await p.run(() => {
      if ($('followchip').textContent !== 'Following Link') $('followchip').click();
      pinZoom.off = true;
      state.scale = 0.6;
      const east = (m) => m.pos[0] - state.live[0], near = (m) => Math.hypot(east(m), m.pos[2] - state.live[2]);
      const at = state.markers.filter((m) => m.type === 'shrine' && east(m) > 250 && near(m) < 700).sort((a, b) => near(a) - near(b))[0];
      if (at) { state.selected = state.markers.indexOf(at); openCard(); }
      draw();
    });
    await p.nap(2500);
    await p.take('map');
  } },
  compact: { size: [420, 560, 2], game: true, compact: true, make: async (p) => { await p.nap(1500); await p.take('compact'); } },
  // Four pinned places round Castle Town, two wells and two Koroks, and the way to them.
  route: { size: [1200, 886, 1], make: async (p) => {
    await unpin(p);
    await undiscovered(p, true);
    await p.run(() => {
      const at = (type, x, z) => state.markers.filter((m) => m.type === type).sort((a, b) => Math.hypot(a.pos[0] - x, a.pos[2] - z) - Math.hypot(b.pos[0] - x, b.pos[2] - z))[0];
      for (const m of [at('well', 63, -548), at('korok', 384, -462), at('korok', 290, 247), at('well', -68, 163)]) togglePin(m);
      if ($('followchip').textContent !== 'Following Link') $('followchip').click();
    });
    await p.nap(5500);
    await p.run(() => { pinZoom.off = true; state.scale = 0.52; draw(); });
    await p.nap(1500);
    if (await p.run(() => visibleMarkers().filter(([m, done]) => isFocused(m, done)).length) < 4) throw new Error('the four pins are not on the map');
    await p.take('route');
    await unpin(p);
  } },
  // Some found, all with a sound, and the sensor noticing one (`near`: what a reading says of it, 2 for close by). The pictures of what
  // they are about are the ones the app fetches: the server has to have them already (`voice-pictures/` in its data folder).
  'voice-memories': { size: [1100, 820, 1], make: async (p) => {
    if (!await p.run(() => voice.photos.set)) throw new Error('the server has no pictures of the memories yet');
    await undiscovered(p, false);
    await p.run(() => {
      Object.assign(voice, { on: true, near: 2, who: 'Zelda' });
      for (const v of voice.list) {
        const found = v.who === 'Zelda' ? [1, 2, 3, 5, 6, 8, 11, 12, 14, 15].includes(v.no) : v.who === 'Rauru' ? v.no < 5 : v.no < 8;
        Object.assign(v, { sound: 1, words: 1, exact: 1, pic: 0, found: found ? Date.now() / 1000 - 86400 : 0 });
      }
    });
    await book(p, 'voice-memories', 'voice');
  } },
  autobuild: { size: [1100, 820, 1], make: async (p) => { await p.run(() => { book.abTab = 'schematics'; }); await book(p, 'autobuild', 'autobuild'); } },
  regions: { size: [1100, 820, 1], make: async (p) => book(p, 'regions', 'regions') },
  depths: { size: [1600, 900, 1], make: async (p) => layer(p, 'depths') },
  sky: { size: [1600, 900, 1], make: async (p) => layer(p, 'sky') },
};

(async () => {
  for (const name of only ? only.split(',') : Object.keys(PICTURES)) {
    const what = PICTURES[name];
    if (!what) throw new Error(`no picture is named ${name}`);
    const p = await openPage(address + (what.compact ? '&compact=1' : ''), ...what.size);
    try {
      if (!await p.wait(() => state.markers.length > 1000 && voice.list.length && !!PARTS, 30000)) throw new Error('the page did not load');
      // (no sound, and no tour over the picture: on settings of its own every page would open with one)
      await p.run(() => {
        voiceAudio.muted = vimpAudio.muted = true;
        voiceChime = () => {};
        for (const t of Object.values(TOURS)) localStorage[t.seen] = '1';
        tourEnd();
      });
      if (what.game && !await live(p)) { console.log(`${name}: no running game with Link in the world; left as it is`); continue; }
      if (!what.game) await written(p);
      await what.make(p);
    } finally { await p.close(); }
  }
})().catch((e) => { console.error(String(e)); process.exitCode = 1; });
