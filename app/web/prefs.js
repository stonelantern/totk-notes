// The page's settings, kept by the server (server.py prefs, prefs.json in the data folder) instead of only in the
// window's own storage. That storage belongs to the page's address, and the app's port was a new one at every start,
// so everything the page stored (pins, legend switches, the skipped rows, the options) was gone the next time it opened
// (found 2026-11-09; the port is now the same at every start where it is free, server.py APP_PORT, but not always). This runs before the other scripts: it puts the kept settings into localStorage, where they all
// read them, and sends every later change of a totknotes.* key to the server. The two windows still tell each other
// through the storage event, as before.
'use strict';

// The scripts this window asked for and did not get (server.py Server.request_queue_size has the likeliest cause). The page
// is then only half there: the map stopped with "placeIcon is not defined" when markers.js had not come (the player,
// 2026-12-21), and another one would leave a feature out without a word. So the page is loaded again by itself, as it is
// for gl.js (core.js, which has its own card: without it there is no map at all), and the app's log says what was missing.
const lostScripts = [];
const LOST_WAITS = [1.5, 3, 6];           // seconds before each new try
const LOST_TRIES = 'totknotes.lostscripts';
window.addEventListener('error', (e) => {
  const src = e.target && e.target.tagName === 'SCRIPT' && e.target.getAttribute('src');
  if (src && src !== 'gl.js') lostScripts.push(src);
}, true);
window.addEventListener('DOMContentLoaded', () => {
  let tries = Infinity;                   // (no storage to count them in: none by itself, or it would never end)
  try {
    tries = Number(sessionStorage.getItem(LOST_TRIES)) || 0;
    if (lostScripts.length) sessionStorage.setItem(LOST_TRIES, String(tries + 1)); else sessionStorage.removeItem(LOST_TRIES);
  } catch (e) { tries = Infinity; }
  if (!lostScripts.length) return;
  const what = lostScripts.join(', '), again = tries < LOST_WAITS.length;
  fetch('/api/pagelog', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                          body: JSON.stringify({ what: 'script', detail: `${what} did not load${Number.isFinite(tries) ? ` (start ${tries + 1})` : ''}` }) }).catch(() => {});
  if (typeof showStop === 'function') {
    if (again) showStop('Starting TotK Notes', 'A part of it did not arrive; trying again.');
    else {
      showStop('TotK Notes did not load fully', `This window did not get a part of it (${what}).`,
               [['Try again', () => { try { sessionStorage.removeItem(LOST_TRIES); } catch (e) { /* (nothing kept) */ } location.reload(); }]],
               'If it keeps happening, close TotK Notes and open it again.');
    }
  }
  if (again) setTimeout(() => location.reload(), LOST_WAITS[tries] * 1000);
});

(() => {
  // Not kept: the time of the last ping, which only holds the two open windows off each other for 2 s, and what the two tell
  // each other of a voice memory playing (voice.js, voiceplay.js).
  const LOCAL_ONLY = new Set(['totknotes.pingat', 'totknotes.leaveat', 'totknotes.voicebeat', 'totknotes.voicenow']);
  const mine = (k) => typeof k === 'string' && k.startsWith('totknotes.') && !LOCAL_ONLY.has(k);
  let kept = null;
  const upload = {};
  try {
    // Synchronous on purpose: the scripts after this one read their settings as they load. A local file read, 1-2 ms.
    const x = new XMLHttpRequest();
    x.open('GET', '/api/prefs', false);
    x.send();
    if (x.status === 200) kept = JSON.parse(x.responseText);
  } catch (e) { /* the server's settings cannot be had: the window's own storage as it is */ }
  let store;
  try { store = window.localStorage; } catch (e) { return; }
  if (!store) return;
  const setItem = Storage.prototype.setItem, removeItem = Storage.prototype.removeItem;
  if (kept) {
    try {
      // The server's settings are the truth.
      for (const [k, v] of Object.entries(kept)) if (mine(k) && store.getItem(k) !== v) setItem.call(store, k, v);
      // What the window holds and the server does not (the window's storage lasts now that the port stays the same)
      // is sent to it below, so the two agree. Not removed: the other window may have just made that change, its
      // message to the server still on the way, and removing it would undo it (the review of 2026-11-17).
      for (let i = 0; i < store.length; i++) {
        const k = store.key(i);
        if (mine(k) && !(k in kept)) upload[k] = store.getItem(k);
      }
    } catch (e) { /* storage full or closed: the settings are not kept */ }
  }

  // Changes made in one go (a pin sets several keys) are sent together, soon after.
  let waiting = null, timer = 0;
  function send(changes) {
    try {
      // keepalive lets a change made just before the window closes still go out, but the browser allows it only for
      // bodies under 64 KiB: a larger one (hundreds of icons pinned one by one) goes as an ordinary request.
      const body = JSON.stringify(changes);
      fetch('/api/prefs', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body,
                            keepalive: body.length < 60000 }).catch(() => { /* the server is gone: not kept */ });
    } catch (e) { /* not kept */ }
  }
  function note(k, v) {
    if (!mine(k)) return;
    waiting = waiting || {};
    waiting[k] = v;
    clearTimeout(timer);
    timer = setTimeout(flush, 150);
  }
  function flush() {
    clearTimeout(timer);
    if (waiting) { send(waiting); waiting = null; }
  }
  Storage.prototype.setItem = function (k, v) {
    setItem.call(this, k, v);
    if (this === store) note(String(k), String(v));
  };
  Storage.prototype.removeItem = function (k) {
    removeItem.call(this, k);
    if (this === store) note(String(k), null);
  };
  // A window closed right after a change still sends it.
  window.addEventListener('pagehide', flush);
  if (Object.keys(upload).length) send(upload);
})();
