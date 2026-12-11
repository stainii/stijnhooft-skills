/* PROTOTYPE, throw away. Question: what should presenter mode look like?
   P (or "▶ Present" in the top bar) toggles it; Esc leaves. → / Space: next step, ←: back.
   Steps of a journey page: 1 the title and pictures, then each code piece (Before / Diff / Now, Diff first),
   then each review point, without its buttons. Tests, Why and Who-else-uses stay out. Each visit starts fresh.
   Three layouts, switched with the same bottom bar while presenting ([ and ]):
   S  Stage: one step on screen at a time, like a slide; the title shrinks to a header after step 1
   F  Flow: the steps stack up under each other; earlier steps fade back
   L  Split: title and pictures stay on the left; the right side shows one code piece or review point,
      with the list of steps as an agenda above it */
(() => {
const {morphPiece, setupMorph, bar} = window.__pv;
const LAYOUTS = [['S', 'Stage'], ['F', 'Flow'], ['L', 'Split']];
let L = 'S', on = false, page = null, steps = [], at = 0;
const E = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
const root = document.createElement('div'); root.id = 'pres'; root.hidden = true; document.body.appendChild(root);

/* the steps of one page, built from the page the book already drew */
function build(pid) {
  const sec = document.querySelector(`.page[data-id="${CSS.escape(pid)}"]`), x = X[pid];
  const pick = q => { const e = sec.querySelector(q); return e ? e.outerHTML : ''; };
  const headHtml = pick(':scope > .kick') + pick(':scope > h1') + pick(':scope > .sub');
  if (!x) return {sec, headHtml, steps: [{kind: 'whole', label: 'page', html: sec.innerHTML}]};
  const out = [{kind: 'title', label: 'The picture', html: pick(':scope > .pics') + pick(':scope > .contract')}];
  x.code.forEach((v, i) => out.push({kind: 'code', label: v.does ? v.does.replace(/[`*]/g, '') : v.ref.split('/').pop(), v}));
  sec.querySelectorAll(':scope > .check').forEach(c => {
    const k = c.cloneNode(true); k.querySelectorAll('.acts').forEach(a => a.remove());
    out.push({kind: 'check', label: (c.querySelector('h3,b,.t') || c).textContent.trim().slice(0, 80), html: k.outerHTML});
  });
  return {sec, headHtml, steps: out};
}
function stepHtml(s, i) {
  if (s.kind === 'code') return `<div class="ps ps-code" data-i="${i}">${morphPiece(s.v)}</div>`;
  return `<div class="ps ps-${s.kind}" data-i="${i}">${s.html}</div>`;
}
function wire(scope) {
  scope.querySelectorAll('.ps-code .morph').forEach(el => { const s = steps[+el.closest('.ps').dataset.i]; setupMorph(el, s.v); });
}
const agenda = () => `<ol class="pagenda">${steps.map((s, i) => `<li class="${i < at ? 'done' : i === at ? 'now' : ''}"><span>${s.kind === 'check' ? '!' : s.kind === 'code' ? '‹›' : '▣'}</span>${E(s.label)}</li>`).join('')}</ol>`;
const dots = () => `<div class="pdots">${steps.map((_, i) => `<i class="${i === at ? 'on' : i < at ? 'done' : ''}"></i>`).join('')}<span>${at + 1} / ${steps.length} · page ${MAIN.indexOf(cur) + 1} of ${MAIN.length}</span></div>`;

function draw(dir = 1) {
  root.dataset.layout = L;
  const pid = cur, b = page;
  let h = '';
  if (L === 'S') {
    h = `<div class="pstage">${at === 0 ? `<div class="phead big">${b.headHtml}</div>` : `<div class="phead small">${b.headHtml}</div>`}` +
      `<div class="pslot" style="--dir:${dir}">${stepHtml(steps[at], at)}</div></div>`;
  } else if (L === 'F') {
    h = `<div class="pflow"><div class="phead big">${b.headHtml}</div>${steps.slice(0, at + 1).map((s, i) => stepHtml(s, i).replace('class="ps ', `class="ps ${i < at ? 'past ' : 'cur '}`)).join('')}</div>`;
  } else {
    const right = at === 0 ? agenda() : agenda() + `<div class="pslot" style="--dir:${dir}">${stepHtml(steps[at], at)}</div>`;
    h = `<div class="psplit"><div class="pleft"><div class="phead">${b.headHtml}</div>${stepHtml(steps[0], 0)}</div><div class="pright">${right}</div></div>`;
  }
  root.innerHTML = h + dots();
  wire(root);
  const c = root.querySelector('.ps.cur'); if (c) c.scrollIntoView({behavior: 'smooth', block: 'end'});
  root.querySelector('.pright')?.scrollTo(0, 0);
}
function open(pid) { page = build(pid); steps = page.steps; at = 0; draw(); }
function next() { if (at < steps.length - 1) { at++; draw(1); return; } const n = window.next(); if (n !== cur) { go(n); setTimeout(() => open(cur), 30); } }
function back() { if (at > 0) { at--; draw(-1); return; } const p = window.prev(); if (p !== cur) { go(p); setTimeout(() => open(cur), 30); } }
function toggle() {
  on = !on; root.hidden = !on; document.body.classList.toggle('presenting', on);
  if (on) { open(cur); try { document.documentElement.requestFullscreen && document.documentElement.requestFullscreen().catch(() => {}); } catch (e) {} }
  else if (document.fullscreenElement) document.exitFullscreen().catch(() => {});
  label();
}
/* the bottom bar switches layouts while presenting */
function label() { if (on) bar.querySelector('span').textContent = `PROTOTYPE · presenter ${L} ${LAYOUTS.find(x => x[0] === L)[1]}`; }
bar.addEventListener('click', e => { if (!on || !e.target.dataset.d) return; e.stopImmediatePropagation();
  const i = LAYOUTS.findIndex(x => x[0] === L); L = LAYOUTS[(i + +e.target.dataset.d + 3) % 3][0]; draw(); label(); }, true);

window.addEventListener('keydown', e => {
  if (e.target.closest && e.target.closest('input,textarea,[contenteditable]')) return;
  if (!on) { if (e.key === 'p' || e.key === 'P') { e.preventDefault(); toggle(); } return; }
  const k = e.key;
  if (['ArrowRight', 'ArrowLeft', ' ', 'Escape', 'p', 'P', '[', ']', 'PageDown', 'PageUp'].includes(k)) { e.preventDefault(); e.stopImmediatePropagation(); }
  if (k === 'ArrowRight' || k === ' ' || k === 'PageDown') next();
  if (k === 'ArrowLeft' || k === 'PageUp') back();
  if (k === 'Escape' || k === 'p' || k === 'P') toggle();
  if (k === '[' || k === ']') { const i = LAYOUTS.findIndex(x => x[0] === L); L = LAYOUTS[(i + (k === ']' ? 1 : -1) + 3) % 3][0]; draw(); label(); }
}, true);
document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement && on) toggle(); });

const btn = document.createElement('a'); btn.className = 'stop'; btn.href = '#'; btn.textContent = '▶ Present (P)';
btn.onclick = e => { e.preventDefault(); toggle(); };
document.querySelector('.top .bk').prepend(btn);
window.__pres = {toggle, next, back, get at() { return at; }, get steps() { return steps; }, set layout(v) { L = v; draw(); label(); }};
})();
