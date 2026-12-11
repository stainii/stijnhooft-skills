/* PROTOTYPE, throw away. Question: what should presenter mode look like?
   P (or "▶ Present" in the top bar) toggles it; Esc leaves. → / Space: next step, ←: back.
   Steps of a journey page: 1 the title and pictures, then each code piece (Before / Diff / Now, Diff first),
   then each review point, without its buttons. Tests, Why and Who-else-uses stay out. Each visit starts fresh.
   The book's own top bar and journey map stay above, for the overview.
   Steps are added and removed one at a time, never redrawn: that keeps the motion smooth.
   Two layouts, switched with the bottom bar while presenting ([ and ]):
   F   Flow: the steps stack up under each other; earlier steps fade back
   FC  Flow with context: the same flow on the right; a narrow column on the left keeps the context:
       where you are on the journey, the title, the pictures (from step 2 on), and the list of steps */
(() => {
const {morphPiece, setupMorph, bar} = window.__pv;
const LAYOUTS = [['FC', 'Flow with context'], ['F', 'Flow']];
let L = 'FC', on = false, page = null, steps = [], at = 0;
const E = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const root = document.createElement('div'); root.id = 'pres'; root.hidden = true;
document.querySelector('main').after(root);
const dotsEl = document.createElement('div'); dotsEl.className = 'pdots'; dotsEl.hidden = true; document.body.appendChild(dotsEl);

/* the steps of one page, taken from the page the book already drew */
function build(pid) {
  const sec = document.querySelector(`.page[data-id="${CSS.escape(pid)}"]`), x = X[pid];
  const pick = q => { const e = sec.querySelector(q); return e ? e.outerHTML : ''; };
  const head = pick(':scope > .kick') + pick(':scope > h1') + pick(':scope > .sub');
  if (!x) return {head: '', pics: '', steps: [{kind: 'whole', label: 'This page', html: sec.innerHTML}]};
  const pics = pick(':scope > .pics') + pick(':scope > .contract');
  const out = [{kind: 'title', label: 'The picture', html: pics}];
  x.code.forEach(v => out.push({kind: 'code', label: v.does ? v.does.replace(/[`*]/g, '') : v.ref.split('/').pop(), v}));
  sec.querySelectorAll(':scope > .check').forEach(c => {
    const k = c.cloneNode(true); k.querySelectorAll('.acts').forEach(a => a.remove());
    out.push({kind: 'check', label: (c.querySelector('h3,b,.t') || c).textContent.trim().slice(0, 90), html: k.outerHTML});
  });
  return {head, pics, steps: out};
}
function stepEl(i) {
  const s = steps[i], d = document.createElement('div');
  d.className = `ps ps-${s.kind} cur`; d.dataset.i = i;
  d.innerHTML = s.kind === 'code' ? morphPiece(s.v) : s.html;
  d.querySelectorAll('.morph').forEach(el => setupMorph(el, s.v));
  return d;
}
/* where you are on the journey: the stops as a short vertical list */
function mini() {
  return '<ol class="pmini">' + D.journey.map((s, i) => {
    const lane = D.lanes[i].layer, st = colour(lane);
    if (s.grey || s.gone) return `<li class="g" style="${st}"><i></i>${E(s.grey || s.gone)}</li>`;
    return `<li class="${s.id === cur ? 'now' : ''}" style="${st}"><i></i>${E(s.label)}</li>`;
  }).join('') + '</ol>';
}
const agenda = () => steps.map((s, i) => `<li data-i="${i}" class="${i < at ? 'done' : i === at ? 'now' : ''}"><span>${s.kind === 'check' ? '!' : s.kind === 'code' ? '‹›' : '▣'}</span>${E(s.label)}</li>`).join('');
function chrome() {
  dotsEl.innerHTML = steps.map((_, i) => `<i class="${i === at ? 'on' : i < at ? 'done' : ''}"></i>`).join('') + `<span>${at + 1} / ${steps.length} · page ${MAIN.indexOf(cur) + 1} of ${MAIN.length}</span>`;
  const ag = root.querySelector('.pagenda'); if (ag) ag.innerHTML = agenda();
  const rp = root.querySelector('.prail-pics'); if (rp) rp.classList.toggle('show', at > 0);
}
function open(pid) {
  page = build(pid); steps = page.steps; at = 0;
  root.dataset.layout = L;
  root.innerHTML = L === 'FC'
    ? `<div class="pfc"><aside class="prail">${mini()}<div class="phead">${page.head}</div><ol class="pagenda"></ol><div class="prail-pics">${page.pics}</div></aside><div class="psteps"></div></div>`
    : `<div class="pflow"><div class="phead big">${page.head}</div><div class="psteps"></div></div>`;
  root.querySelector('.psteps').appendChild(stepEl(0));
  root.querySelector('.pagenda')?.addEventListener('click', e => { const li = e.target.closest('li'); if (li) jump(+li.dataset.i); });
  chrome();
}
function show(el) { requestAnimationFrame(() => el.scrollIntoView({behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth', block: 'start'})); }
function forward() {
  if (at >= steps.length - 1) { const n = window.next(); if (n !== cur) { go(n); setTimeout(() => { open(cur); window.scrollTo(0, 0); }, 30); } return; }
  root.querySelectorAll('.ps.cur').forEach(p => p.classList.replace('cur', 'past'));
  at++; const el = stepEl(at); root.querySelector('.psteps').appendChild(el); chrome(); show(el);
}
function backward() {
  if (at === 0) { const p = window.prev(); if (p !== cur) { go(p); setTimeout(() => { open(cur); window.scrollTo(0, 0); }, 30); } return; }
  root.querySelector(`.ps[data-i="${at}"]`).remove(); at--;
  const el = root.querySelector(`.ps[data-i="${at}"]`); el.classList.replace('past', 'cur'); chrome(); show(el);
}
function jump(i) { while (at < i) forward(); while (at > i) backward(); }
function toggle() {
  on = !on; root.hidden = !on; dotsEl.hidden = !on; document.body.classList.toggle('presenting', on);
  if (on) { open(cur); window.scrollTo(0, 0); try { document.documentElement.requestFullscreen?.().catch(() => {}); } catch (e) {} }
  else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  label();
}
function setLayout(d) { const i = LAYOUTS.findIndex(x => x[0] === L); L = LAYOUTS[(i + d + LAYOUTS.length) % LAYOUTS.length][0];
  const keep = at; open(cur); jump(keep); label(); }
function label() { if (on) bar.querySelector('span').textContent = `PROTOTYPE · presenter ${L} ${LAYOUTS.find(x => x[0] === L)[1]}`; }
bar.addEventListener('click', e => { if (!on || !e.target.dataset.d) return; e.stopImmediatePropagation(); setLayout(+e.target.dataset.d); }, true);

window.addEventListener('keydown', e => {
  if (e.target.closest && e.target.closest('input,textarea,[contenteditable]')) return;
  if (!on) { if (e.key === 'p' || e.key === 'P') { e.preventDefault(); toggle(); } return; }
  const k = e.key;
  if (['ArrowRight', 'ArrowLeft', ' ', 'Escape', 'p', 'P', '[', ']', 'PageDown', 'PageUp'].includes(k)) { e.preventDefault(); e.stopImmediatePropagation(); }
  if (k === 'ArrowRight' || k === ' ' || k === 'PageDown') forward();
  if (k === 'ArrowLeft' || k === 'PageUp') backward();
  if (k === 'Escape' || k === 'p' || k === 'P') toggle();
  if (k === '[' || k === ']') setLayout(k === ']' ? 1 : -1);
}, true);
document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement && on) toggle(); });

const btn = document.createElement('a'); btn.className = 'stop'; btn.href = '#'; btn.textContent = '▶ Present (P)';
btn.onclick = e => { e.preventDefault(); toggle(); };
document.querySelector('.top .bk').prepend(btn);
window.__pres = {toggle, next: forward, back: backward, jump, get at() { return at; }, get steps() { return steps; }, set layout(v) { L = v; open(cur); label(); }};
})();
