// Autobuild: the builds the save keeps, their codes and QR pictures, and putting one into the game.
// (Part of what was extras.js until 2026-11-23, split by feature for readers: audit step 9.)
// ---- Autobuild (app/autobuild.py): the builds the save keeps, each with a code to share it, and a code to look at

// A build's parts, the same ones counted ("Small Wheel x 3").
function buildParts(b) {
  const counts = new Map();
  for (const p of b.parts) counts.set(p.name, (counts.get(p.name) || 0) + 1);
  return [...counts].map(([n, k]) => `<span class="part">${escapeHtml(n)}${k > 1 ? ` <b>× ${k}</b>` : ''}</span>`).join('');
}

// The page is the game's Autobuild menu (AutoBuilder_00): its three tabs with their own icons (PaAutoBuilderTabBtn_00's
// Pattern: Nt_PauseIconL_06 the star, IconBluePrint_72x72, IconHistory_108x108) and words (LayoutMsg/AutoBuilder_00:
// Header_Favorite, Header_ReadyMadeDraft, Header_Log), and each card as the menu's (PaAutoBuilderPhotoBtn_00): the
// game's own picture of the build, its favourite badge (AutoBuilderFavoriteMark) and its label: "Favorites: 1 / 8"
// (the menu holds at most 8 favourites: "Favorites are full"), the schematic's name, or "History: 1". Favorites are the
// favourite history builds, in the menu's order, then the favourite schematics (on the player's save the menu counted
// 6 of 8: five builds and the Fanplane). Each build keeps its parts and its code to share (the app's own).
const AB_TABS = [['favorites', 'Nt_PauseIconL_06~s', 'Nt_StarIconSh_00~s'],
                 ['schematics', 'IconBluePrint_72x72~s', 'IconBluePrintSh_72x72~s'],
                 ['history', 'IconHistory_108x108~s', 'IconHistorySh_72x72~s']];
const AB_FAVORITES_MAX = 8;
let abCodes = [];

// A build without the game's picture is drawn by the app from its parts (build3d.js), in the card's place; until then
// (and where none of its parts has a model) the card says so.
const abDraw = [];

function abCard(label, pic, favourite, build, isNew = false) {
  let img = pic ? `<img src="${pic}" alt="" loading="lazy">` : '';
  if (!pic && build && build.parts && build.parts.some((p) => p.m)) {
    abDraw.push({ key: build.code, parts: build.parts, box: build.box, eye: build.eye });
    img = `<span class="nopic" data-draw="${abDraw.length - 1}">Drawing…</span>`;
  } else if (!pic) img = '<span class="nopic">The game draws this picture when its Autobuild menu shows the build</span>';
  let extra = '';
  if (build) {
    abCodes.push(build.code);
    extra = `<div class="parts">${buildParts(build)}</div>
      <div class="abbtns"><button class="btn small" data-copy="${abCodes.length - 1}">Copy code</button>
        <button class="btn small" data-qr="${abCodes.length - 1}" data-qrname="${escapeHtml(label)}" title="Show this build's code as a QR picture">QR</button></div>`;
  }
  // The mark of a schematic the player has not looked at yet (IsNew): the word, as the game's menu draws it, at the card's Pa_New_00 place.
  const mark = isNew ? `<span class="abnew">${escapeHtml((book.autobuild.labels || {}).new || 'New')}</span>` : '';
  return `<div class="abcard"><div class="abpic">${img}${favourite ? '<img class="abfav" src="/assets/icons/AutoBuilderFavoriteMark.png" alt="Favorite">' : ''}${mark}</div>
    <div class="ablabel">${escapeHtml(label)}</div>${extra}</div>`;
}

// The Autobuild page: the code bar and what it shows (written once, so a code typed there and the build it shows stay
// while the list below is written again), then the list (#ablist: the tabs and the builds).
function autobuildHtml() {
  if (!book.autobuild) return '<p class="note">No save found.</p>';
  return `<div class="abimport"><input id="abcode" placeholder="Paste a build's code (TOTKAB1:...)" spellcheck="false">
      <button class="btn" id="abcheck">Show</button>
      <button class="btn" id="abqrfile" title="Read a build from a QR picture (you can also paste or drop one here)">QR picture…</button>
      <input type="file" id="abqrinput" accept="image/*" hidden></div><div id="abresult"></div>
    <div id="ablist">${autobuildListHtml()}</div>`;
}

function autobuildListHtml() {
  const ab = book.autobuild;
  const L = ab.labels || {};
  const buildPic = (b) => (b.pic ? `/api/autobuild/pic?k=${b.pic}` : null);
  const schPic = (s) => `/api/autobuild/schematic?a=${encodeURIComponent(s.actor)}`;
  const favBuilds = ab.history.filter((b) => b.favourite), favSch = ab.schematics.filter((s) => s.favourite);
  if (!book.abTab) book.abTab = favBuilds.length + favSch.length ? 'favorites' : 'history';
  abCodes = [];
  abDraw.length = 0;
  let cards = '';
  if (book.abTab === 'favorites') {
    const n = favBuilds.length + favSch.length, no = (i) => `${L.favorite_no || 'Favorites:'} ${i + 1} / ${AB_FAVORITES_MAX}`;
    cards = favBuilds.map((b, i) => abCard(no(i), buildPic(b), true, b)).join('') +
      favSch.map((s, i) => abCard(no(favBuilds.length + i), schPic(s), true, null, s.new)).join('');
    if (!n) cards = '<p class="note">No favorites.</p>';
  } else if (book.abTab === 'schematics') {
    cards = ab.schematics.map((s) => abCard(s.name, schPic(s), s.favourite, null, s.new)).join('') || '<p class="note">No schematics yet.</p>';
  } else {
    cards = ab.history.map((b) => abCard(`${L.history_no || 'History:'} ${b.place + 1}`, buildPic(b), b.favourite, b)).join('')
      || '<p class="note">No builds yet.</p>';
  }
  const tabs = AB_TABS.map(([k, icon, sh]) => `<button class="abtab${book.abTab === k ? ' on' : ''}" data-abtab="${k}" title="${escapeHtml(L[k] || k)}">
      <span class="abicon"><img class="sh" src="/assets/icons/${sh}.png" alt=""><img src="/assets/icons/${icon}.png" alt=""></span>${escapeHtml(L[k] || k)}</button>`).join('');
  const from = ab.source === 'game' ? 'From the running game, as its Autobuild menu lists them.'
    : "From the save. The game's pictures are the ones the app kept while the game ran.";
  return `<div class="abtabs">${tabs}</div>
    <p class="note">${from} "Copy code" gives a code for a build that anyone with TotK Notes can paste above.</p>
    <div class="abgrid">${cards}</div>`;
}

// The list follows the game while the page is open (asked 2026-11-13: a build put in, a favourite set or removed in
// the game, a new build in its history showed only after the page was closed and opened again): asked for every
// AB_POLL ms and written again only when it differs, the list alone (renderBook), so the code bar is left as it is.
const AB_POLL = 2000;
let abTimer = null, abShown = '';
function abSignature(ab) {
  return ab ? JSON.stringify([ab.source, ab.history.map((b) => [b.code, b.place, b.favourite, b.pic]), ab.schematics]) : '';
}
async function abRefresh() {
  if (book.view !== 'autobuild') return;
  const ab = await getJSON('/api/autobuild').catch(() => null);
  if (book.view !== 'autobuild' || !ab) return;
  const sig = abSignature(ab);
  if (sig === abShown) return;
  abShown = sig;
  book.autobuild = ab;
  renderBook();
}
function abFollow() {
  clearTimeout(abTimer);
  if (book.view !== 'autobuild') return;
  abTimer = setTimeout(async () => { await abRefresh(); abFollow(); }, AB_POLL);
}

// Puts the app's drawing of a build into its placeholder (a card's, or the pasted code's).
async function abDrawInto(el, key, parts, box, eye) {
  const url = typeof build3dPicture === 'function' ? await build3dPicture(key, parts, box, eye) : null;
  if (!el.isConnected) return;
  if (!url) {
    el.textContent = typeof build3dInit === 'function' && !build3dInit()
      ? 'No picture: this window cannot draw 3D (WebGL 2)' : 'No picture: none of its parts could be drawn';
    return;
  }
  const img = document.createElement('img');
  img.src = url;
  img.alt = '';
  img.title = 'Drawn by TotK Notes from the build\'s parts: the game has no picture of it';
  el.replaceWith(img);
}

// ---- QR pictures of a build's code (the code is about 410 characters: a version 17 to 18 QR). The generator
// (qrcode.js, Kazuhiko Arase, MIT) and the reader (jsQR.js, Cosmo Wolfe, Apache-2.0) are loaded the first time they are
// needed, so they cost nothing at start.
let abQrTarget = null;      // set while the Autobuild page is open: reads a QR picture file into the code box
const abScripts = {};
function abLoad(src) {
  return abScripts[src] || (abScripts[src] = new Promise((ok, no) => {
    const s = document.createElement('script');
    s.src = src; s.onload = ok; s.onerror = () => { delete abScripts[src]; no(new Error(src)); };
    document.head.appendChild(s);
  }));
}
// The QR as a canvas: black on white, a 4-module quiet zone, `px` pixels a module.
async function abQrCanvas(text, px = 6) {
  await abLoad('qrcode.js');
  const q = qrcode(0, 'M');
  q.addData(text, 'Byte');
  q.make();
  const n = q.getModuleCount(), size = (n + 8) * px;
  const c = document.createElement('canvas');
  c.width = c.height = size;
  const g = c.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, size, size);
  g.fillStyle = '#000';
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (q.isDark(y, x)) g.fillRect((x + 4) * px, (y + 4) * px, px, px);
  return c;
}
async function abShowQr(code, name) {
  let c;
  try { c = await abQrCanvas(code); } catch (e) { alert('The QR picture could not be made.'); return; }
  document.getElementById('abqr')?.remove();
  const box = document.createElement('div');
  box.id = 'abqr';
  box.innerHTML = `<div class="abqrbox"><div class="ablabel"></div><div class="abqrpic"></div>
    <p class="note">Scan it, or save the picture: TotK Notes reads the build back from it (Autobuild, QR picture…).</p>
    <div class="abbtns"><a class="btn small" id="abqrsave" download="build-qr.png">Save picture</a>
    <button class="btn small" id="abqrclose">Close</button></div></div>`;
  box.querySelector('.ablabel').textContent = name || '';
  c.style.cssText = 'width:100%;height:auto;image-rendering:pixelated';
  box.querySelector('.abqrpic').appendChild(c);
  box.querySelector('#abqrsave').href = c.toDataURL('image/png');
  box.onclick = (ev) => { if (ev.target === box) box.remove(); };
  box.querySelector('#abqrclose').onclick = () => box.remove();
  document.body.appendChild(box);
}
// The text of the QR code in an image file, or null. Tries the picture as it is and then smaller (a screenshot of a
// zoomed page has modules many pixels wide, which the reader does better with scaled down).
async function abReadQr(file) {
  await abLoad('jsQR.js');
  const bmp = await createImageBitmap(file);
  for (const scale of [1, 0.5, 0.35, 0.7, 0.25]) {
    const w = Math.max(40, Math.round(bmp.width * scale * Math.min(1, 2000 / bmp.width))), h = Math.max(40, Math.round(bmp.height * (w / bmp.width)));
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.fillStyle = '#fff'; g.fillRect(0, 0, w, h);
    g.drawImage(bmp, 0, 0, w, h);
    const r = jsQR(g.getImageData(0, 0, w, h).data, w, h, { inversionAttempts: 'attemptBoth' });
    if (r && r.data) return r.data;
  }
  return null;
}
// Pasting or dropping a picture on the page while Autobuild is open.
document.addEventListener('paste', (ev) => {
  if (!abQrTarget || !document.getElementById('abcode')) return;
  const f = [...(ev.clipboardData ? ev.clipboardData.files : [])].find((x) => x.type.startsWith('image/'));
  if (f) { ev.preventDefault(); abQrTarget(f); }
});
document.addEventListener('dragover', (ev) => { if (abQrTarget && document.getElementById('abcode')) ev.preventDefault(); });
document.addEventListener('drop', (ev) => {
  if (!abQrTarget || !document.getElementById('abcode')) return;
  const f = [...(ev.dataTransfer ? ev.dataTransfer.files : [])].find((x) => x.type.startsWith('image/'));
  if (f) { ev.preventDefault(); abQrTarget(f); }
});

function wireAutobuild(body) {
  wireAutobuildList(body);
  wireAutobuildCode(body);
}

// The list's own buttons (the tabs, each card's Copy code and QR) and the app's drawings of builds without a picture.
function wireAutobuildList(body) {
  for (const b of body.querySelectorAll('[data-abtab]')) b.onclick = () => { book.abTab = b.dataset.abtab; renderBook(); };
  for (const el of body.querySelectorAll('[data-draw]')) {
    const d = abDraw[+el.dataset.draw];
    if (d) abDrawInto(el, d.key, d.parts, d.box, d.eye);
  }
  for (const b of body.querySelectorAll('[data-copy]')) {
    b.onclick = async () => {
      const code = abCodes[+b.dataset.copy];
      try { await navigator.clipboard.writeText(code); b.textContent = 'Copied'; } catch (e) { prompt("The build's code:", code); }
      setTimeout(() => { b.textContent = 'Copy code'; }, 1500);
    };
  }
  for (const b of body.querySelectorAll('[data-qr]')) b.onclick = () => abShowQr(abCodes[+b.dataset.qr], b.dataset.qrname);
}

// The code bar: a code typed, pasted or read from a QR picture, the build it holds, and putting it in the game.
function wireAutobuildCode(body) {
  const check = body.querySelector('#abcheck');
  if (!check) return;
  // A QR picture (opened, pasted or dropped) is read for its code, which then goes where a typed one does.
  abQrTarget = async (file) => {
    const note = body.querySelector('#abresult');
    note.innerHTML = '<p class="note">Reading the picture…</p>';
    let text = null;
    try { text = await abReadQr(file); } catch (e) { text = null; }
    if (!text) { note.innerHTML = '<p class="note">No QR code could be read in that picture.</p>'; return; }
    body.querySelector('#abcode').value = text;
    check.onclick();
  };
  body.querySelector('#abqrfile').onclick = () => body.querySelector('#abqrinput').click();
  body.querySelector('#abqrinput').onchange = (ev) => { const f = ev.target.files[0]; ev.target.value = ''; if (f) abQrTarget(f); };
  check.onclick = async () => {
    const code = body.querySelector('#abcode').value.trim();
    const res = await getJSON(`/api/autobuild/check?code=${encodeURIComponent(code)}`).catch(() => ({ ok: false }));
    body.querySelector('#abresult').innerHTML = res.ok
      ? `<div class="build"><div class="bh"><span class="no">This code builds</span><span class="muted">${res.parts.length} parts</span></div>
         <div class="abpic">${res.pic ? `<img src="/api/autobuild/pic?k=${res.pic}" alt="">` : '<span class="nopic" id="abdraw">Drawing…</span>'}</div>
         <div class="parts">${buildParts(res)}</div>
         <button class="btn" id="abput">Put it in the game</button>
         <p class="note" id="abputnote" hidden></p>
         <p class="note">It goes into the game's Autobuild history as its first build, marked a favourite so newer builds
         never push it out (it takes the place of the build listed last that is not a favourite). The game lists it the
         next time its Autobuild menu opens, drawing the builds' pictures again as it does. Save in the game to keep
         it.</p></div>`
      : `<p class="note">${res.error ? `That code cannot be put in: ${escapeHtml(res.error)}.` : 'That is not a TotK Notes build code.'}</p>`;
    // A build the game has drawn on this PC shows the game's picture; one it has not (another player's code) the
    // app's own drawing of its parts. (Until 2026-11-13 a link under the game's picture swapped it for the app's
    // drawing, to compare the two while the drawing was being made; taken out as the player has no use for it.)
    const drawEl = body.querySelector('#abdraw');
    if (drawEl && res.ok) abDrawInto(drawEl, res.key || code, res.parts, res.box, res.eye);
    const put = body.querySelector('#abput');
    if (put) {
      // What happened is said in a line under the button, not on it (asked 2026-11-13: a button that read "Put in
      // the game: ..." still looked like one to press). Once the build is in, the button goes; when it could not be
      // put in, the line says why and the button stays for another try ("Save your game once, then try again").
      const note = body.querySelector('#abputnote');
      put.onclick = async () => {
        put.disabled = true;
        note.hidden = false;
        note.textContent = 'Putting it in the game…';
        const r = await fetch('/api/autobuild/put', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                                      body: JSON.stringify({ code }) }).then((x) => x.json()).catch(() => ({ ok: false }));
        if (!r.ok) {
          note.textContent = `Not put in: ${r.error || 'the app could not reach the game'}`;
          put.disabled = false;
          return;
        }
        note.textContent = r.camera ? "It is in the game: open the game's Autobuild menu to see it."
          : "It is in the game, but its picture camera could not be set: the game draws it from that slot's old view.";
        put.remove();
        // Counted for the Achievements page's Extraordinary Designer (kept with the settings, prefs.js).
        try { localStorage.setItem('totknotes.abimports', String((+localStorage.getItem('totknotes.abimports') || 0) + 1)); } catch (e) { /* not kept */ }
        abRefresh();
      };
    }
  };
}
