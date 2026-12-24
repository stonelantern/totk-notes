// Runs a check's drawing on a real graphics card (test_tilesgpu.js, test_placenamesgpu.js, test_iconpicturesgpu.js,
// test_mapsize.js), or its work on sounds and films (test_voicemedia.js): the page's code alone, in a hidden Chrome or Edge with an empty profile of its own (removed after).
//   onCard(code, inPage, limit, scale, files)   evaluates the text `code` in an empty page, then the function inPage there, and gives what
//                                   it returns: { threw: ... } if either stops, or the browser does. inPage returns { none: why }
//                                   where there is nothing to draw with. On a computer with no such browser, or no WebGL2 in it, this says
//                                   "not checked" and ends the check there, passed. `limit`: seconds it may take. `scale`: the
//                                   scaling the browser takes the screen to have (1.25: 125%). `files`, {name: [its type, its
//                                   bytes]}: the page is at http://localhost/ and these beside it (answered by this kit through the
//                                   browser itself: no server, no port), an address a browser trusts as it does the app's:
//                                   anywhere else it keeps some of what it can do to itself (WebCodecs).
//                                   inPage can have the browser itself do something, as the screen's picture is only its to give:
//                                   await kit('Page.captureScreenshot', { ... }), a DevTools command and its result.
'use strict';
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawn } = require('child_process');

const env = process.env, under = (root, p) => root && path.join(root, p);
const exe = [under(env.ProgramFiles, 'Google/Chrome/Application/chrome.exe'), under(env['ProgramFiles(x86)'], 'Google/Chrome/Application/chrome.exe'),
             under(env.LOCALAPPDATA, 'Google/Chrome/Application/chrome.exe'), under(env['ProgramFiles(x86)'], 'Microsoft/Edge/Application/msedge.exe'),
             under(env.ProgramFiles, 'Microsoft/Edge/Application/msedge.exe')].find((p) => p && fs.existsSync(p));

// (the page's side of `kit`: a number for each command asked for, and what waits for its result)
const KIT = `var kit = (() => { let n = 0; const waits = new Map();
  const ask = (method, params = {}) => new Promise((ok) => { waits.set(++n, ok); toKit(JSON.stringify([n, method, params])); });
  ask.got = (i, v) => { waits.get(i)(v); waits.delete(i); };
  return ask; })();`;

async function onCard(code, inPage, limit = 40, scale = 1, files = null) {
  if (!exe) {
    console.log('not checked: no Chrome or Edge on this computer');
    process.exit(0);
  }
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'totknotes-test-gpu-'));
  // The browser is spoken to through two pipes, not a port. Windows hands out any free port, on some computers from 1024 up, and
  // node's fetch and WebSocket refuse 19 of those whatever answers there (the web's own list of bad ports, 6665 and 10080 among
  // them): a browser given 10080 was taken for one still starting until the time was up (2026-12-22). Edge started with Windows'
  // compatibility settings starts itself anew without them, and the pipes are lost on the way: the switch for it says not to.
  const browser = spawn(exe, ['--headless=new', '--remote-debugging-pipe', `--user-data-dir=${dir}`, '--no-first-run', '--no-default-browser-check', '--disable-extensions',
                              '--disable-sync', '--disable-background-networking', '--disable-component-update', '--edge-skip-compat-layer-relaunch',
                              `--force-device-scale-factor=${scale}`, 'about:blank'],
                        { stdio: ['ignore', 'ignore', 'ignore', 'pipe', 'pipe'] });
  const nap = (ms) => new Promise((ok) => setTimeout(ok, ms)), to = browser.stdio[3], from = browser.stdio[4], waits = new Map();
  let n = 0, page, part = [], late, loaded;                     // (page: the session a command is for; none yet: the browser itself)
  const send = (method, params = {}) => new Promise((ok) => { waits.set(++n, ok); to.write(`${JSON.stringify({ id: n, sessionId: page, method, params })}\0`); });
  const got = (d) => {
    if (waits.has(d.id)) { waits.get(d.id)(d.result); waits.delete(d.id); }
    if (d.method === 'Page.loadEventFired') loaded();
    if (d.method === 'Fetch.requestPaused') {
      const name = new URL(d.params.request.url).pathname.slice(1), [type, body] = name ? files[name] || [] : ['text/html', '<!DOCTYPE html>'];
      send('Fetch.fulfillRequest', { requestId: d.params.requestId, responseCode: type ? 200 : 404, responseHeaders: type ? [{ name: 'Content-Type', value: type }] : [], body: Buffer.from(body || '').toString('base64') });
    }
    if (d.method !== 'Runtime.bindingCalled') return;
    const [i, method, params] = JSON.parse(d.params.payload);
    send(method, params).then((v) => send('Runtime.evaluate', { expression: `kit.got(${i}, ${JSON.stringify(v || null)})` }));
  };
  // (a message ends with a zero byte; a picture's comes in many pieces)
  from.on('data', (b) => {
    for (let i; (i = b.indexOf(0)) >= 0; b = b.subarray(i + 1)) { const whole = Buffer.concat([...part, b.subarray(0, i)]); part = []; got(JSON.parse(whole.toString())); }
    part.push(b);
  });
  // (a browser that ends by itself, or a page that never answers, ends the check there with the reason, and leaves nothing behind)
  const ended = new Promise((ok) => { browser.on('exit', () => ok('the browser ended by itself')); browser.on('error', (e) => ok(`the browser did not start: ${e.message}`)); });
  const stop = new Promise((_, no) => { late = setTimeout(() => no(new Error(`the browser did not answer within ${limit} seconds`)), limit * 1000); ended.then((why) => no(new Error(why))); });
  for (const pipe of [to, from]) pipe.on('error', () => {});    // (broken as the browser ends: `ended` says it)

  const run = async () => {
    let tab = null;
    while (!tab) { tab = (await send('Target.getTargets')).targetInfos.find((t) => t.type === 'page'); if (!tab) await nap(50); }
    page = (await send('Target.attachToTarget', { targetId: tab.targetId, flatten: true })).sessionId;
    await send('Runtime.enable');
    await send('Runtime.addBinding', { name: 'toKit' });
    if (files) {
      const there = new Promise((ok) => { loaded = ok; });
      await send('Page.enable');
      await send('Fetch.enable', { patterns: [{ urlPattern: 'http://localhost/*' }] });
      await send('Page.navigate', { url: 'http://localhost/' });
      await there;
    }
    await send('Runtime.evaluate', { expression: KIT });         // (by itself: put in front of `code`, it would end its 'use strict')
    const src = await send('Runtime.evaluate', { expression: code });
    if (src.exceptionDetails) throw new Error(`the page's code: ${src.exceptionDetails.exception.description}`);
    const v = await send('Runtime.evaluate', { expression: `(${inPage})()`, awaitPromise: true, returnByValue: true });
    return v.exceptionDetails ? { threw: v.exceptionDetails.exception.description } : v.result.value;
  };
  let r = null;
  try { r = await Promise.race([run(), stop]); } catch (e) { r = { threw: String(e) }; }
  clearTimeout(late);
  page = undefined;
  send('Browser.close');
  await Promise.race([ended, nap(2000)]);
  browser.kill();
  for (let i = 0; i < 40; i++) { try { fs.rmSync(dir, { recursive: true, force: true }); break; } catch (e) { await nap(100); } }
  if (r.none && r.none.startsWith('no WebGL2 context')) { console.log(`not checked: ${r.none}`); process.exit(0); }
  return r;
}

module.exports = { onCard };
