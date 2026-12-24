const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

// Front page: link the chart lines and the list
const chart = $('.chart');
if (chart) {
  const items = $$('.voyages details'), lines = $$('.voyage'), ships = $$('.vessel');
  const pick = n => { chart.classList.toggle('picked', n !== null); [...lines, ...ships].forEach(l => l.classList.toggle('on', l.dataset.n === n)); };
  const hover = n => { if (!$('.voyages details[open]')) pick(n); };
  items.forEach(d => {
    d.addEventListener('toggle', () => { const now = $('.voyages details[open]'); pick(now?.dataset.n ?? null); chart.classList.toggle('reading', !!now); if (d.open) $('.ticket', d).scrollIntoView({ block: 'nearest', behavior: still ? 'auto' : 'smooth' }); });
    const shut = document.createElement('button'); shut.className = 'close'; shut.textContent = '×'; shut.setAttribute('aria-label', 'Close'); shut.onclick = () => { d.open = false; $('summary', d).focus({ preventScroll: true }); }; $('.ticket', d).append(shut);
    d.addEventListener('mouseenter', () => hover(d.dataset.n));
    d.addEventListener('mouseleave', () => hover(null));
  });
  [...lines, ...ships].forEach(l => { l.addEventListener('click', () => { const d = items[l.dataset.n]; d.open = !d.open; }); l.addEventListener('mouseenter', () => hover(l.dataset.n)); l.addEventListener('mouseleave', () => hover(null)); });
}

// Tree
const cardBox = $('#card');
if (cardBox) {
  const people = JSON.parse($('#people').textContent);
  const words = { recorded: 'Named in records', strong: 'Strong match', lead: 'Still a lead' };
  const set = (b, open) => { b.setAttribute('aria-expanded', open); b.parentElement.nextElementSibling.hidden = !open; };
  $$('.open').forEach(b => b.addEventListener('click', () => set(b, b.getAttribute('aria-expanded') !== 'true')));
  $('#all').addEventListener('click', ev => {
    const open = ev.target.dataset.on !== '1'; ev.target.dataset.on = open ? '1' : ''; ev.target.textContent = open ? 'Close the older branches' : 'Open every branch';
    $$('.open').forEach(b => { let depth = 0; for (let x = b.closest('ul'); x; x = x.parentElement.closest('ul')) depth++; if (open || depth > 3) set(b, open); });
  });
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text) n.textContent = text; if (cls) n.className = cls; return n; };
  const link = (text, href) => { const a = el('a', text); a.href = href; return a; };
  const show = () => {
    const id = decodeURIComponent(location.hash.slice(1)), p = people[id];
    $$('.person.on').forEach(x => x.classList.remove('on')); cardBox.hidden = !p; if (!p) return;
    const node = document.getElementById(id); node.classList.add('on');
    for (let u = node.closest('ul'); u; u = u.parentElement.closest('ul')) if (u.hidden) set($('.open', u.previousElementSibling), true);
    node.scrollIntoView({ block: 'center', inline: 'center', behavior: still ? 'auto' : 'smooth' });
    cardBox.className = p.branch; cardBox.replaceChildren();
    const close = el('button', '×', 'close'); close.setAttribute('aria-label', 'Close'); close.onclick = () => { history.replaceState(null, '', location.pathname); show(); node.focus(); };
    cardBox.append(close, el('h2', p.name), el('p', `${p.life} · ${p.place}`, 'when'), el('p', p.text));
    for (const [label, list] of [['Parents', p.parents], ['Child', p.children]]) if (list.length) { const r = el('p', label + ': ', 'kin'); list.forEach(([n, i], k) => { if (k) r.append(', '); r.append(link(n, '#' + i)); }); cardBox.append(r); }
    if (p.story) { const a = link('Read: ' + p.story[0], p.story[1]); a.className = 'btn'; cardBox.append(a); }
    cardBox.append(el('p', words[p.standing], 'standing ' + p.standing), link('Add what you know', p.mail));
  };
  addEventListener('hashchange', show); show();
}

// Maps that move as you read. A stage holds several plates; each step names a view on one of them.
const stage = $('.stage');
if (stage) {
  const { views, sizes } = JSON.parse($('#views').textContent), steps = $$('.step'), now = {}; let raf, current, live;
  // Fit an area into the part of the stage the cards don't cover, without running off the edge of the plate
  const fit = ([name, x, y, w, h]) => {
    const W = stage.clientWidth, H = stage.clientHeight, card = $('.form').getBoundingClientRect(), left = innerWidth > 800 ? card.right + 20 : 0;
    const [mw, mh] = sizes[name], k = Math.max(Math.min((W - left) * .94 / w, H * .88 / h), H / mh, W / mw), inside = (v, max) => Math.min(Math.max(v, 0), Math.max(max, 0));
    return [inside(x + w / 2 - (left + (W - left) / 2) / k, mw - W / k), inside(y + h / 2 - H / 2 / k, mh - H / k), W / k, H / k];
  };
  const show = (svg, box) => { svg.setAttribute('viewBox', box.join(' ')); svg.style.setProperty('--u', box[2] / stage.clientWidth); };
  const go = view => {
    cancelAnimationFrame(raf); const name = view[0], svg = $(`[data-plate="${name}"]`), to = fit(view), fresh = live !== name;
    const wide = [to[0] - to[2] * .06, to[1] - to[3] * .06, to[2] * 1.12, to[3] * 1.12], from = fresh ? wide : now[name] || to, t0 = performance.now(), ms = still ? 0 : fresh ? 1600 : 1300;
    live = name; $$('.plate').forEach(p => p.classList.toggle('on', p === svg));
    const tick = t => {
      const k = ms ? Math.min((t - t0) / ms, 1) : 1, q = fresh ? 1 - (1 - k) ** 3 : k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
      const size = [2, 3].map(i => from[i] * (to[i] / from[i]) ** q), mid = [0, 1].map(i => { const a = from[i] + from[i + 2] / 2; return a + (to[i] + to[i + 2] / 2 - a) * q; });
      show(svg, now[name] = [mid[0] - size[0] / 2, mid[1] - size[1] / 2, ...size]); if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
  };
  const set = s => {
    if (s === current) return; current = s; steps.forEach(x => x.classList.toggle('on', x === s)); const on = s.dataset.show.split(' ');
    stage.dataset.view = s.dataset.view; stage.classList.toggle('night', 'night' in s.dataset);
    $$('.layer').forEach(l => l.classList.toggle('on', l.classList.contains('always') || on.includes(l.dataset.layer))); go(views[s.dataset.view]);
  };
  const find = () => { const mid = innerHeight * (innerWidth < 800 ? .72 : .55); set(steps.findLast(s => s.getBoundingClientRect().top < mid) || steps[0]); };
  addEventListener('scroll', find, { passive: true }); addEventListener('resize', () => { current = null; find(); }); find();
}

// The safe
const door = $('.door');
if (door) door.addEventListener('click', () => { const open = door.parentElement.classList.toggle('ajar'); door.setAttribute('aria-expanded', open); door.setAttribute('aria-label', open ? 'Shut the safe' : 'Open the safe'); });

// Start the tree at its trunk, which sits halfway down
const scroller = $('.scroller');
if (scroller && !location.hash) scroller.scrollTop = (scroller.scrollHeight - scroller.clientHeight) / 2;
