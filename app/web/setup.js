// The first-run page (setup.html): follows the build of the app's data (/api/setup) and reloads into the map when it
// is done. In its own file, as the server's Content-Security-Policy runs no inline scripts. The steps' names are the
// server's (firstrun.STEPS).
async function poll() {
  let s;
  try { s = await (await fetch('/api/setup')).json(); } catch (e) { return setTimeout(poll, 1000); }
  if (s.ready) { location.replace('/'); return; }
  const names = s.names || [], n = s.steps || names.length, at = s.step || 0;
  document.getElementById('steps').innerHTML = names.map((name, i) => {
    const cls = i + 1 < at || s.done ? 'done' : i + 1 === at ? 'now' : '';
    return `<li class="${cls}"><span class="mark">${cls === 'done' ? '✓' : cls === 'now' ? '…' : '·'}</span>${name}</li>`;
  }).join('');
  document.getElementById('bar').style.width = `${(Math.max(0, at - 1) / n) * 100}%`;
  if (s.error) {
    const e = document.getElementById('error');
    e.hidden = false;
    document.getElementById('again').hidden = false;
    e.textContent = `Setup stopped: ${s.error}\nGame folder: ${s.recomp}`
      + (s.again ? `\n\nThe app builds its data again the next time it starts (a minute or two). Close it and open it again; if this comes back, choose another game folder below.`
         : s.back ? `\n\nThe app goes back to the game it used before (${s.back}) the next time it starts, and builds its data for it again (a minute or two). Close it and open it again.`
                : `\n\nChoose another game folder below, or close the app.`);
    return;
  }
  setTimeout(poll, 400);
}
// Choose another game folder: the same folder dialog as the panel's Game setup (gamereport.game_choose), kept for the next start.
document.getElementById('choose').addEventListener('click', async (ev) => {
  const b = ev.currentTarget, note = document.getElementById('choosenote');
  b.disabled = true;
  note.textContent = 'Choose the folder in the window that opened...';
  try {
    const res = await (await fetch('/api/game/choose', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{}' })).json();
    note.textContent = res.ok ? `Saved: ${res.folder}\n\nClose TotK Notes and open it again to use it (its data is built then).`
                              : res.note || 'Nothing changed.';
  } catch (e) { note.textContent = 'Could not open the folder dialog.'; }
  b.disabled = false;
});
poll();
