// Runs a check's drawing on a real graphics card (test_tilesgpu.js, test_placenamesgpu.js, test_iconpicturesgpu.js,
// test_mapsize.js): the page's code alone, in a hidden Chrome or Edge with an empty profile of its own (removed after).
//   onCard(code, inPage, limit, scale)   evaluates the text `code` in an empty page, then the function inPage there, and gives what
//                                   it returns: { threw: ... } if either stops. inPage returns { none: why } where there is
//                                   nothing to draw with. On a computer with no such browser, or no WebGL2 in it, this says
//                                   "not checked" and ends the check there, passed. `limit`: seconds it may take. `scale`: the
//                                   scaling the browser takes the screen to have (1.25: 125%).
//                                   inPage can have the browser itself do something, as the screen's picture is only its to give:
//                                   await kit('Page.captureScreenshot', { ... }), a DevTools command and its result.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');
const { check, done } = require('./jskit');

const env = process.env, under = (root, p) => root && path.join(root, p);
const exe = [under(env.ProgramFiles, 'Google/Chrome/Application/chrome.exe'), under(env['ProgramFiles(x86)'], 'Google/Chrome/Application/chrome.exe'),
             under(env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe'), under(env['ProgramFiles(x86)'], 'Microsoft/Edge/Application/msedge.exe'),
             under(env.ProgramFiles, 'Microsoft/Edge/Application/msedge.exe')].find((p) => p && fs.existsSync(p));

// (the page's side of `kit`: a number for each command asked for, and what waits for its result)
const KIT = `var kit = (() => { let n = 0; const waits = new Map();
  const ask = (method, params = {}) => new Promise((ok) => { waits.set(++n, ok); toKit(JSON.stringify([n, method, params])); });
  ask.got = (i, v) => { waits.get(i)(v); waits.delete(i); };
  return ask; })();`;

async function onCard(code, inPage, limit = 40, scale = 1) {
  if (!exe || typeof WebSocket === 'undefined') {
    console.log(`not checked: no ${exe ? 'WebSocket in this node' : 'Chrome or Edge on this computer'}`);
    process.exit(0);
  }
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'totknotes-test-gpu-'));
  const browser = spawn(exe, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run', '--no-default-browser-check', '--disable-extensions',
                              '--disable-sync', '--disable-background-networking', '--disable-component-update', `--force-device-scale-factor=${scale}`, 'about:blank'], { stdio: 'ignore' });
  const nap = (ms) => new Promise((r) => setTimeout(r, ms));
  // (a page that never answers must not leave the browser running)
  const late = setTimeout(() => { browser.kill(); check(`the browser answers within ${limit} seconds`, false); done(); }, limit * 1000);
  let r = null, ws = null, n = 0;
  const waits = new Map(), send = (method, params = {}) => new Promise((ok) => { waits.set(++n, ok); ws.send(JSON.stringify({ id: n, method, params })); });
  try {
    // (as long as `limit` lets it: on a busy computer the browser has taken over ten seconds to start)
    let port = 0, page = null;
    while (!port) { await nap(50); try { port = +fs.readFileSync(path.join(dir, 'DevToolsActivePort'), 'utf8').split('\n')[0]; } catch (e) { /* not up yet */ } }
    while (!page) { try { page = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((p) => p.type === 'page'); } catch (e) { /* not up yet */ } if (!page) await nap(50); }
    ws = new WebSocket(page.webSocketDebuggerUrl);
    await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('no connection to the browser')); });
    ws.onmessage = (m) => {
      const d = JSON.parse(m.data);
      if (waits.has(d.id)) { waits.get(d.id)(d.result); waits.delete(d.id); }
      if (d.method !== 'Runtime.bindingCalled') return;
      const [i, method, params] = JSON.parse(d.params.payload);
      send(method, params).then((v) => send('Runtime.evaluate', { expression: `kit.got(${i}, ${JSON.stringify(v || null)})` }));
    };
    await send('Runtime.enable');
    await send('Runtime.addBinding', { name: 'toKit' });
    await send('Runtime.evaluate', { expression: KIT });         // (by itself: put in front of `code`, it would end its 'use strict')
    const src = await send('Runtime.evaluate', { expression: code });
    if (src.exceptionDetails) throw new Error(`the page's code: ${src.exceptionDetails.exception.description}`);
    const got = await send('Runtime.evaluate', { expression: `(${inPage})()`, awaitPromise: true, returnByValue: true });
    r = got.exceptionDetails ? { threw: got.exceptionDetails.exception.description } : got.result.value;
  } catch (e) { r = { threw: String(e) }; }
  if (ws && ws.readyState === 1) { send('Browser.close'); await nap(300); }
  browser.kill();
  for (let i = 0; i < 40; i++) { try { fs.rmSync(dir, { recursive: true, force: true }); break; } catch (e) { await nap(100); } }
  clearTimeout(late);
  if (r.none && r.none.startsWith('no WebGL2 context')) { console.log(`not checked: ${r.none}`); process.exit(0); }
  return r;
}

module.exports = { onCard };
