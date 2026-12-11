/* PROTOTYPE, throw away. Question: how should the code on a storybook page animate?
   Four variants of "Show me the code", switchable with ?variant= and the bar at the bottom ([ and ] keys).
   0: static, with syntax colours and word diff (the Q3 + Q4 baseline, no animation)
   A: build-up: Space shows the next piece, earlier pieces dim
   B: morph: each piece starts as the old code and turns into the new code, token by token
   AB: build-up; each piece rests in Diff, and you click Before or Now: the other side's lines fold away,
       and between Before and Now the code words slide. Nothing plays on its own.
   C: code along the journey (rejected: too big)
   Injected into a real book by inject.py. It reads the book's own globals: D, X, cur, colour, laneOf. */
(() => {
const VARIANTS = [['0', 'Static: colours + word diff'], ['A', 'Build-up'], ['B', 'Morph before → now'], ['AB', 'Build-up + Before / Diff / Now'], ['R1', 'Reading flow, column: journey'], ['R2', 'Reading flow, column: journey + steps'], ['R3', 'Reading flow, column: journey + pictures'], ['C', 'Code along the journey (rejected)']];
let V = new URLSearchParams(location.search).get('variant') || 'R2';
const E = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

/* ---------- syntax colours: a small lexer, no dependency ---------- */
const KW = new Set(('abstract assert boolean break byte case catch char class const continue default do double else enum extends final finally float for if implements import instanceof int interface long native new package private protected public return short static super switch synchronized this throw throws transient try void volatile while var val fun let function export type record sealed permits yield null true false undefined async await of in as from readonly override def self None True False').split(' '));
function lex(text, st) {
  const out = []; let i = 0;
  const push = (t, c) => t && out.push({t, c});
  while (i < text.length) {
    const r = text.slice(i);
    if (st.block) { const e = text.indexOf('*/', i); if (e < 0) { push(r, 'cm'); break; } push(text.slice(i, e + 2), 'cm'); i = e + 2; st.block = false; continue; }
    let m;
    if (r.startsWith('//')) { push(r, 'cm'); break; }
    if (r.startsWith('/*')) { st.block = true; push('/*', 'cm'); i += 2; continue; }
    if ((m = r.match(/^\s+/))) { push(m[0], ''); i += m[0].length; continue; }
    if ((m = r.match(/^("(?:[^"\\]|\\.)*"?|'(?:[^'\\]|\\.)*'?|`[^`]*`?)/))) { push(m[0], 'st'); i += m[0].length; continue; }
    if ((m = r.match(/^@[\w.]+/))) { push(m[0], 'an'); i += m[0].length; continue; }
    if ((m = r.match(/^\d[\d_.]*[a-zA-Z]?/))) { push(m[0], 'nu'); i += m[0].length; continue; }
    if ((m = r.match(/^[A-Za-z_$][\w$]*/))) {
      const w = m[0], after = text.slice(i + w.length).trimStart()[0];
      push(w, KW.has(w) ? 'kw' : /^[A-Z]/.test(w) ? 'ty' : after === '(' ? 'fn' : ''); i += w.length; continue; }
    push(r[0], 'p'); i++;
  }
  return out;
}
/* split lexed tokens into words, so a diff can mark one word inside a comment */
const fine = toks => toks.flatMap(k => (k.t.match(/\s+|[\w$]+|[^\w\s]/g) || []).map(t => ({t, c: k.c})));
const ws = t => /^\s+$/.test(t);

function lcs(a, b) {
  const n = a.length, m = b.length, dp = Array.from({length: n + 1}, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
  const pairs = []; let i = 0, j = 0;
  while (i < n && j < m) { if (a[i] === b[j]) { pairs.push([i, j]); i++; j++; } else if (dp[i + 1][j] >= dp[i][j + 1]) i++; else j++; }
  return pairs;
}

/* ---------- one code view → rows with coloured tokens and word-diff marks ---------- */
function rowsOf(v) {
  const so = {block: false}, sn = {block: false};
  const rows = v.diff
    ? v.diff.map(([m, t, n]) => {
        let toks;
        if (m === '-') toks = lex(t, so); else if (m === '+') toks = lex(t, sn); else { lex(t, so); toks = lex(t, sn); }
        return {m, n, toks: fine(toks)};
      })
    : v.lines.map((t, i) => ({m: ' ', n: v.start + i, toks: fine(lex(t, sn))}));
  /* word diff over each run of removed lines and the added lines after it: reflowed text still lines up */
  for (let i = 0; i < rows.length;) {
    if (rows[i].m !== '-') { i++; continue; }
    let j = i; while (j < rows.length && rows[j].m === '-') j++;
    let k = j; while (k < rows.length && rows[k].m === '+') k++;
    if (k > j) {
      const flat = rs => rs.flatMap(r => r.toks.filter(x => !ws(x.t)));
      const a = flat(rows.slice(i, j)), b = flat(rows.slice(j, k)), pairs = lcs(a.map(x => x.t), b.map(x => x.t));
      const ratio = pairs.length / Math.max(a.length, b.length, 1);
      if (ratio > 0.3) {
        const ka = new Set(pairs.map(p => p[0])), kb = new Set(pairs.map(p => p[1]));
        a.forEach((x, n) => { if (!ka.has(n)) x.wd = 1; }); b.forEach((x, n) => { if (!kb.has(n)) x.wd = 1; });
      }
    }
    i = Math.max(k, j);
  }
  return rows;
}
const tokHtml = x => x.c || x.wd ? `<span class="${x.c ? 'x-' + x.c : ''}${x.wd ? ' wd' : ''}">${E(x.t)}</span>` : E(x.t);
const rowsHtml = rows => rows.map((r, i) => `<div class="pl ${r.m === '+' ? 'p-add' : r.m === '-' ? 'p-del' : 'p-ctx'}" style="--i:${i}"><span class="pn">${r.n || ''}</span><span class="pm">${r.m === ' ' ? '' : r.m}</span><span class="pt">${r.toks.map(tokHtml).join('') || ' '}</span></div>`).join('');
const head = v => { const path = v.ref.replace(/:[\d-]+$/, ''), range = v.ref.match(/:([\d-]+)$/)[1];
  return `<div class="code-h" title="${E(v.ref)}">${E(path.split('/').pop())}:${range}</div>` + (v.does ? `<div class="does">${md(v.does)}</div>` : ''); };
const pieceStatic = (v, cls = '') => `<div class="code px ${cls}">${head(v)}<div class="pb">${rowsHtml(rowsOf(v))}</div></div>`;

/* ---------- B: the morph ---------- */
function sides(v) {
  const rows = rowsOf(v), side = keep => {
    const out = [];
    rows.filter(r => keep.includes(r.m)).forEach((r, i, all) => { out.push(...r.toks.map(x => ({...x, wd: r.m === ' ' ? 0 : 1}))); if (i < all.length - 1) out.push({t: '\n', c: ''}); });
    return out; };
  return {before: side([' ', '-']), after: side([' ', '+'])};
}
function morphHtml(toks, keys) {
  return toks.map((x, i) => ws(x.t) ? E(x.t) : `<span data-k="${keys[i]}" class="${x.c ? 'x-' + x.c : ''}">${E(x.t)}</span>`).join('');
}
/* Q12: how a piece moves. grow: only new lines. comment: only comment words changed, no morph.
   fade: under 30 % shared words, the old code fades out and the new code fades in. morph: the rest.
   Comment words never fly, even in a morph: only code words are paired. */
const PLANS = new Map();
function planOf(v) { if (!PLANS.has(v)) PLANS.set(v, planOf1(v)); return PLANS.get(v); }
function planOf1(v) {
  if (!(v.diff && v.diff.some(r => r[0] === '-') && v.diff.some(r => r[0] === '+'))) return {mode: 'grow'};
  const {before, after} = sides(v);
  const nw = xs => xs.map((x, i) => [x, i]).filter(([x]) => !ws(x.t));
  const a = nw(before), b = nw(after), all = lcs(a.map(p => p[0].t), b.map(p => p[0].t));
  const ma = new Set(all.map(p => p[0])), mb = new Set(all.map(p => p[1]));
  const changed = [...a.filter((_, i) => !ma.has(i)), ...b.filter((_, j) => !mb.has(j))];
  if (changed.every(([x]) => x.c === 'cm')) return {mode: 'comment'};
  const ratio = all.length / Math.max(a.length, b.length, 1);
  return {mode: ratio < .3 ? 'fade' : 'morph', before, after, a, b, pairs: ratio < .3 ? [] : all.filter(([i]) => a[i][0].c !== 'cm')};
}
/* Three views, nothing plays on its own: Diff (the default) shows both sides. Before and Now fold the other
   side's lines away. Between Before and Now the code words slide (mode morph), or cross-fade (mode fade);
   in modes grow and comment the lines only fold. */
function morphPiece(v) {
  const p = planOf(v);
  if (!v.diff) return pieceStatic(v);
  return `<div class="code px morph" data-mode="${p.mode}" data-ref="${E(v.ref)}" data-view="diff">${head(v)}` +
    `<div class="mbar"><button data-to="before">Before</button><button data-to="diff">Diff</button><button data-to="after">Now</button>` +
    `${p.mode === 'fade' ? '<span class="mute">rewritten: fades</span>' : p.mode === 'comment' ? '<span class="mute">comments only: no slide</span>' : ''}</div>` +
    `<div class="pb rows">${rowsHtml(rowsOf(v))}</div><pre class="mp" hidden></pre></div>`;
}
function setupMorph(el, v) {
  const pl = planOf(v), rows = el.querySelector('.rows'), pre = el.querySelector('.mp');
  const slides = pl.mode === 'morph' || pl.mode === 'fade';
  let ka, kb;
  if (slides) { ka = pl.before.map((_, i) => 'o' + i); kb = pl.after.map((_, i) => 'n' + i);
    pl.pairs.forEach(([i, j], n) => { ka[pl.a[i][1]] = 'k' + n; kb[pl.b[j][1]] = 'k' + n; }); }
  let busy = false;
  const paint = s => { pre.innerHTML = morphHtml(s === 'before' ? pl.before : pl.after, s === 'before' ? ka : kb);
    pre.querySelectorAll('[data-k^=o]').forEach(x => x.classList.add('m-old')); pre.querySelectorAll('[data-k^=n]').forEach(x => x.classList.add('m-new')); };
  function slide(from, to, done) {
    paint(from); rows.hidden = true; pre.hidden = false;
    const o = pre.getBoundingClientRect(), pos = {}, h0 = pre.offsetHeight;
    pre.querySelectorAll('[data-k]').forEach(x => { const r = x.getBoundingClientRect(); pos[x.dataset.k] = {x: r.left - o.left, y: r.top - o.top}; });
    const gone = [...pre.querySelectorAll(to === 'after' ? '[data-k^=o]' : '[data-k^=n]')].map(x => ({x, p: pos[x.dataset.k]}));
    paint(to);
    const h1 = pre.offsetHeight; pre.style.height = h0 + 'px';
    const ov = document.createElement('div'); ov.className = 'mov'; pre.appendChild(ov);
    gone.forEach(({x, p}) => { const c = x.cloneNode(true); c.className += ' m-gone'; c.style.left = p.x + 'px'; c.style.top = p.y + 'px'; ov.appendChild(c); });
    const r0 = pre.getBoundingClientRect();
    const kept = [...pre.querySelectorAll('[data-k^=k]')].map(x => { const r = x.getBoundingClientRect(), p = pos[x.dataset.k];
      return {x, dx: p.x - (r.left - r0.left), dy: p.y - (r.top - r0.top)}; });
    const fresh = [...pre.querySelectorAll(to === 'after' ? '[data-k^=n]' : '[data-k^=o]')];
    kept.forEach(({x, dx, dy}) => { x.style.display = 'inline-block'; x.style.transform = `translate(${dx}px,${dy}px)`; });
    fresh.forEach(x => x.classList.add('m-wait'));
    pre.offsetHeight;
    requestAnimationFrame(() => {
      ov.querySelectorAll('.m-gone').forEach(c => c.classList.add('m-out'));
      setTimeout(() => { pre.style.height = h1 + 'px'; kept.forEach(({x}) => { x.style.transition = 'transform .55s cubic-bezier(.3,.7,.2,1)'; x.style.transform = ''; }); }, 200);
      setTimeout(() => fresh.forEach((x, i) => { x.style.transitionDelay = Math.min(i * 10, 250) + 'ms'; x.classList.remove('m-wait'); }), kept.length ? 550 : 250);
      setTimeout(() => { pre.style.height = ''; pre.hidden = true; ov.remove(); rows.hidden = false; done(); }, 1400);
    });
  }
  el.querySelector('.mbar').onclick = e => {
    const to = e.target.dataset.to, from = el.dataset.view; if (!to || to === from || busy) return;
    if (slides && from !== 'diff' && to !== 'diff' && !matchMedia('(prefers-reduced-motion: reduce)').matches) {
      busy = true; rows.classList.add('instant'); el.dataset.view = to; rows.offsetHeight; rows.classList.remove('instant');
      slide(from, to, () => { busy = false; });
    } else el.dataset.view = to; /* CSS folds the other side's lines away, or back */
  };
}

/* ---------- C: the journey so far ---------- */
function journeyHtml(pid) {
  const at = D.journey.findIndex(s => s.id === pid);
  if (at < 0) return X[pid].code.map(v => pieceStatic(v)).join('');
  return '<ol class="pj-tl">' + D.journey.map((s, i) => {
    const lane = D.lanes[i].layer, st = `style="${colour(lane)}"`;
    const when = i < at ? 'past' : i === at ? 'now' : 'later';
    if (s.grey) return `<li class="t-grey ${when}" ${st}><span class="dot"></span><span class="lbl">${E(s.grey)}</span> <span class="ln2">${E(lane)} · unchanged</span></li>`;
    if (s.gone) return `<li class="t-grey ${when}" ${st}><span class="dot"></span><s>${E(s.gone)}</s></li>`;
    const p = s, vs = X[p.id].code;
    let body = '';
    if (when === 'past') body = vs.map(v => `<details class="tp"><summary>${v.does ? md(v.does) : E(v.ref.split('/').pop())}</summary>${pieceStatic(v)}</details>`).join('');
    if (when === 'now') body = vs.map((v, n) => pieceStatic(v, 'tin').replace('class="code px tin"', `class="code px tin" style="--n:${n}"`)).join('');
    return `<li class="t-stop ${when}" ${st}><span class="dot"></span><a class="lbl" href="#${p.id}" data-go="${p.id}">${E(p.label)}</a> <span class="ln2">${E(lane)}</span>${body}</li>`;
  }).join('') + '</ol>';
}

/* ---------- render every page's fold for the current variant ---------- */
const BUILD = () => V === 'A' || V === 'AB';
function render() {
  document.querySelectorAll('.page[data-id]').forEach(sec => {
    const pid = sec.dataset.id, x = X[pid], det = sec.querySelector('details.f-code');
    if (!x || !det) return;
    const sum = det.querySelector('summary').outerHTML;
    const bubar = `<div class="bubar"><button class="bnext">▶ Next piece</button> <span class="bcount"></span> <span class="mute">Space</span> <a href="#" class="ball">Show all</a></div>`;
    let body;
    const one = x.code.length < 2; /* one piece: nothing to step through, so no bar */
    if (V === '0') body = x.code.map(v => pieceStatic(v)).join('');
    else if (V === 'A' && one) body = x.code.map(v => pieceStatic(v)).join('');
    else if (V === 'AB' && one) body = x.code.map(morphPiece).join('');
    else if (V === 'A') body = x.code.map(v => `<div class="bu">${pieceStatic(v)}</div>`).join('') + bubar;
    else if (V === 'B') body = x.code.map(morphPiece).join('');
    else if (V === 'AB') body = x.code.map(v => `<div class="bu">${morphPiece(v)}</div>`).join('') + bubar;
    else if (V[0] === 'R') body = x.code.map(v => `<div class="bu">${morphPiece(v)}</div>`).join(''); /* r.js steps through them */
    else body = journeyHtml(pid);
    det.innerHTML = sum + body;
    det.querySelectorAll('.morph').forEach(el => setupMorph(el, x.code.find(v => v.ref === el.dataset.ref)));
    /* Q11: the build-up starts when you open the fold; Q14: a page keeps what you already showed */
    det.open = !BUILD() && V[0] !== 'R'; det.ontoggle = null;
    if (BUILD() && det.querySelector('.bubar')) {
      det.ontoggle = () => { if (det.open && !sec.querySelector('.bu.on')) setTimeout(() => step(sec), 250); };
      det.querySelector('.bnext').onclick = () => step(sec);
      det.querySelector('.ball').onclick = e => { e.preventDefault(); showAll(sec); };
      count(sec);
    }
  });
  document.body.dataset.pv = V;
  document.dispatchEvent(new Event('pv:render'));
}
function play(bu) { /* nothing plays on its own: the piece fades in, in its Diff view */ }
function count(sec) {
  if (!sec.querySelector('.bubar')) return;
  const ps = [...sec.querySelectorAll('.bu')], k = ps.filter(p => p.classList.contains('on')).length;
  sec.querySelector('.bcount').textContent = `${k} of ${ps.length}`;
  sec.querySelector('.bnext').disabled = k === ps.length; sec.querySelector('.ball').hidden = k === ps.length;
}
function step(sec) {
  const ps = [...sec.querySelectorAll('.bu')], n = ps.findIndex(p => !p.classList.contains('on'));
  if (n < 0) return false;
  ps.forEach(p => p.classList.add('dim')); ps[n].classList.remove('dim'); ps[n].classList.add('on');
  play(ps[n]); count(sec);
  ps[n].scrollIntoView({behavior: 'smooth', block: 'nearest'});
  return true;
}
function showAll(sec) {
  sec.querySelectorAll('.bu').forEach(b => { b.classList.add('on'); b.classList.remove('dim'); });
  count(sec);
}
function onShow(pid) {
  const sec = document.querySelector(`.page[data-id="${CSS.escape(pid)}"]`); if (!sec) return;
  if (V === 'C') { sec.querySelectorAll('.t-stop.now').forEach(li => { li.classList.remove('go'); li.offsetHeight; li.classList.add('go'); }); }
}

/* ---------- the switcher ---------- */
const bar = document.createElement('div'); bar.id = 'pvbar';
bar.innerHTML = '<button data-d="-1">‹</button><span></span><button data-d="1">›</button>';
document.body.appendChild(bar);
function setV(v) {
  V = v; const u = new URL(location); u.searchParams.set('variant', v); history.replaceState(null, '', u);
  const [k, name] = VARIANTS.find(x => x[0] === v); bar.querySelector('span').textContent = `PROTOTYPE · ${k} ${name}`;
  render(); onShow(cur);
}
const cycle = d => { const i = VARIANTS.findIndex(x => x[0] === V); setV(VARIANTS[(i + d + VARIANTS.length) % VARIANTS.length][0]); };
bar.onclick = e => e.target.dataset.d && cycle(+e.target.dataset.d);
document.addEventListener('keydown', e => {
  if (e.target.closest('input,textarea,[contenteditable]')) return;
  if (e.key === '[') cycle(-1); if (e.key === ']') cycle(1);
  /* Space shows the next piece while the open fold has one left; after that, Space scrolls again */
  /* the fold's own summary keeps focus after you open it: Space then steps too, instead of closing the fold */
  if (e.key === ' ' && BUILD() && !e.target.closest('button,a') && !(e.target.closest('summary') && !e.target.closest('details.f-code > summary'))) {
    const sec = document.querySelector(`.page[data-id="${CSS.escape(cur)}"]`), det = sec && sec.querySelector('details.f-code');
    if (det && det.open && step(sec)) e.preventDefault(); }
});
let last = null;
setInterval(() => { if (cur !== last) { last = cur; onShow(cur); } }, 80);
setV(VARIANTS.some(x => x[0] === V) ? V : 'R2');
window.__pv = {morphPiece, setupMorph, bar, get V() { return V; }};
})();
