/* PROTOTYPE, throw away. Question: can the reading mode take the best of presenter mode, so the book needs no
   presenter mode at all?  Variant R (the bottom bar):
   - Every page is a flow of steps. Space shows the next step; once a page has none left, Space scrolls again.
     A journey page: the title and pictures, then each code piece (Before / Diff / Now), then How is it tested,
     Why like this? and Who else uses this (each opens as it appears), then each review point.
     The cover and the end page have no steps: they are the overview.
   - A page keeps what you already showed (Q14). "Show all" at the bottom skips the steps.
   - The left column was tried and dropped: not useful enough (verdict on Q27).
   For a room: browser zoom (Cmd +) makes everything bigger. */
(() => {
const pv = window.__pv;
const isR = () => pv.V[0] === 'R';
const mem = new Map(); /* page id → how many steps shown */
const E = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const secOf = id => document.querySelector(`.page[data-id="${CSS.escape(id)}"]`);

/* the steps of a page: each step is a list of elements that appear together, with a label for the column */
function stepsOf(sec) {
  const id = sec.dataset.id, q = s => [...sec.querySelectorAll(s)];
  /* the cover and the end page open complete: they are the overview (verdict on Q25) */
  if (id === 'cover' || id === 'end') return [{label: 'This page', els: []}];
  if (!X[id]) return [{label: 'This page', els: []}];
  const out = [{label: 'The picture', els: []}];
  q('details.f-code .bu').forEach(b => {
    const d = b.querySelector('.does'); out.push({label: d ? d.textContent : b.querySelector('.code-h').textContent, els: [b], code: true});
  });
  /* then the folds, each one step, opened: why like this (it explains the code, Q31), how it is tested, who else uses this */
  const w = sec.querySelector(':scope > details.f-why'), t = sec.querySelector(':scope > details.tests');
  if (w && t) t.before(w);
  q(':scope > details:not(.f-code)').forEach(d => out.push({label: d.querySelector('summary').childNodes[0].textContent.trim(), els: [d], open: true}));
  q(':scope > .check').forEach(c => out.push({label: '! ' + (c.querySelector('h3,b,.t') || c).textContent.trim().slice(0, 70), els: [c]}));
  return out;
}
let steps = [], page = null;
function apply(sec, n, animate) {
  steps.forEach((s, i) => s.els.forEach(e => {
    const shown = i <= n;
    if (e.classList.contains('bu')) { e.classList.toggle('on', shown); e.classList.toggle('dim', shown && i < n && steps[n].code); }
    else e.style.display = shown ? '' : 'none'; /* inline: the book's own drawing resets class names */
    if (shown && animate && i === n) { e.classList.remove('r-in'); e.offsetWidth; e.classList.add('r-in'); if (s.open) e.open = true; }
  }));
  const det = sec.querySelector('details.f-code');
  if (det && steps.some((s, i) => s.code && i <= n)) det.open = true;
  if (steps[n] && steps[n].after) steps[n].after();
  mem.set(sec.dataset.id, n);
  hud();
}
function setup() {
  document.body.classList.toggle('r-on', isR());
  steps.forEach(st => st.els.forEach(e => { if (!e.classList.contains('bu')) e.style.display = ''; }));
  if (!isR()) { hudEl.hidden = true; return; }
  page = cur; const sec = secOf(cur); if (!sec) return;
  steps = stepsOf(sec);
  const det = sec.querySelector('details.f-code');
  if (det) det.ontoggle = () => { if (det.open && (mem.get(cur) || 0) === 0 && steps[1] && steps[1].code) next(); };
  apply(sec, Math.min(mem.get(cur) || 0, steps.length - 1), false);
}
function next() {
  const sec = secOf(cur), n = mem.get(cur) || 0;
  if (n >= steps.length - 1) return false;
  apply(sec, n + 1, true);
  const el = steps[n + 1].els[0];
  if (el) requestAnimationFrame(() => el.scrollIntoView({behavior: 'smooth', block: 'nearest'}));
  return true;
}
function jumpTo(i) { const sec = secOf(cur); apply(sec, Math.max(i, mem.get(cur) || 0), true); const el = steps[i].els[0] || sec; el.scrollIntoView({behavior: 'smooth', block: 'start'}); }

/* a small line above the pager: where you are in this page's steps */
const hudEl = document.createElement('div'); hudEl.id = 'rhud'; hudEl.hidden = true; document.body.appendChild(hudEl);
function hud() {
  const n = mem.get(cur) || 0, left = steps.length - 1 - n;
  hudEl.hidden = !isR() || steps.length < 2 || left === 0;
  hudEl.innerHTML = `<b>Space</b> next · ${n + 1} of ${steps.length} <a href="#" class="rall">Show all</a>`;
  hudEl.querySelector('.rall').onclick = e => { e.preventDefault(); apply(secOf(cur), steps.length - 1, false); };
}

document.addEventListener('keydown', e => {
  if (!isR() || e.key !== ' ' || document.body.classList.contains('presenting')) return;
  if (e.target.closest('input,textarea,[contenteditable],button,a') || (e.target.closest('summary') && !e.target.closest('details.f-code > summary'))) return;
  if (next()) e.preventDefault();
});
document.addEventListener('pv:render', () => { mem.clear(); setup(); });
setInterval(() => { if (isR() && cur !== page) setup(); }, 80);
setup();
})();
