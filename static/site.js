const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

// The top bar remembers which side of the family the reader chose, on pages that belong to both or to that side
const nav = $('.top'), { kind, side } = document.body.dataset;
if (nav) {
  let mode = side;
  try { if (kind === 'page') { const kept = localStorage.getItem('side'); if (kept !== null && (!side || !kept || kept === side) && $(`.modes [data-side="${kept}"]`)) mode = kept; } else localStorage.setItem('side', side); } catch {}
  if (mode !== side) {
    const home = (mode || 'index') + '.html', tree = (mode ? mode + '-' : '') + 'tree.html';
    $$('[data-go]', nav).forEach(a => a.setAttribute('href', (a.dataset.go === 'tree' ? tree : home) + a.hash));
    $$('.modes a').forEach(a => a.dataset.side === mode ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
    if (side) $$(`main a[href^="${side}-tree.html"]`).forEach(a => a.setAttribute('href', tree + a.hash));   // the full tree has everyone; a side's tree may not
  }
}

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
  const link = (text, href) => { const a = el('a', text); a.href = href; if (/^https?:/.test(href)) { a.target = '_blank'; a.rel = 'noopener'; } return a; };
  const show = () => {
    const id = decodeURIComponent(location.hash.slice(1)), p = people[id];
    $$('.person.on').forEach(x => x.classList.remove('on')); cardBox.hidden = !p; if (!p) return;
    const node = document.getElementById(id); node.classList.add('on');
    for (let u = node.closest('ul'); u; u = u.parentElement.closest('ul')) if (u.hidden) set($('.open', u.previousElementSibling), true);
    const mobile = innerWidth <= 800;
    node.scrollIntoView({ block: 'center', inline: 'center', behavior: mobile || still ? 'instant' : 'smooth' });
    if (mobile) node.closest('.scroller').scrollIntoView({ block: 'start', behavior: 'instant' });
    cardBox.className = p.branch; cardBox.replaceChildren();
    const close = el('button', '×', 'close'); close.setAttribute('aria-label', 'Close'); close.onclick = () => { history.replaceState(null, '', location.pathname); show(); node.focus(); };
    cardBox.append(close, el('h2', p.name), el('p', `${p.life} · ${p.place}`, 'when'));
    if (p.picture) {
      const fig = el('figure', '', 'scene'), full = link('', 'static/img/' + p.picture.image), img = el('img'), words = el('figcaption', p.picture.caption + ' ');
      img.src = full.href; img.alt = p.picture.alt; full.append(img);
      words.append(p.picture.source ? link(p.picture.credit, p.picture.source) : el('span', p.picture.credit));
      fig.append(full, words); cardBox.append(fig);
    }
    cardBox.append(el('p', p.text));
    for (const [label, list] of [['Parents', p.parents], ['Child', p.children]]) if (list.length) { const r = el('p', label + ': ', 'kin'); list.forEach(([n, i], k) => { if (k) r.append(', '); r.append(link(n, '#' + i)); }); cardBox.append(r); }
    if (p.story) { const a = link('Read: ' + p.story[0], p.story[1]); a.className = 'btn'; cardBox.append(a); }
    cardBox.append(el('p', words[p.standing], 'standing ' + p.standing));
    if (p.evidence) {
      const note = el('details', '', 'know'), sources = el('ul');
      for (const [title, url] of p.evidence.sources) {
        const item = el('li');
        item.append(link(title, url));
        sources.append(item);
      }
      note.append(el('summary', p.evidence.question), el('p', p.evidence.answer), sources);
      note.addEventListener('toggle', () => {
        cardBox.scrollTop = note.open ? note.offsetTop - $('h2', cardBox).offsetHeight - 12 : 0;
      });
      cardBox.append(note);
    }
    cardBox.append(link('Add what you know', p.mail));
    cardBox.scrollTop = 0;
  };
  addEventListener('hashchange', show); show();

  const lookup = $('.lookup'), input = $('#ancestor'), results = $('#matches'), status = $('[role=status]', lookup);
  const fold = text => text.toLowerCase().normalize('NFD').replace(/\p{M}/gu, '').replace(/ø/g, 'o').replace(/['’]/g, '').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  const index = Object.entries(people).map(([id, p]) => ({
    id, p, name: fold(p.name), fields: fold([p.name, p.place, p.life].join(' '))
  })).sort((a, b) => a.name.localeCompare(b.name) || a.p.life.localeCompare(b.p.life));
  const search = () => {
    const query = fold(input.value), terms = query.split(' ');
    const hits = query ? index.filter(row => terms.every(t => row.fields.includes(t))) : [];
    results.replaceChildren();
    results.hidden = !hits.length;
    status.textContent = !query ? '' : !hits.length ? 'No matches in this tree. Try a shorter name or a place.' :
      hits.length === 1 ? '1 match' : hits.length + ' matches';
    for (const { id, p } of hits) {
      const item = el('li'), a = link('', '#' + id);
      a.append(el('b', p.name), el('span', [p.life, p.place].filter(Boolean).join(' · ')));
      a.addEventListener('click', ev => {
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey) return;
        ev.preventDefault();
        input.value = '';
        search();
        history.pushState(null, '', a.hash);
        show();
        $('.close', cardBox).focus({ preventScroll: true });
      });
      item.append(a);
      results.append(item);
    }
    results.scrollTop = 0;
  };
  lookup.hidden = false;
  input.addEventListener('input', search);
  lookup.addEventListener('keydown', ev => {
    if (ev.key === 'Escape') {
      input.value = '';
      search();
      input.focus();
    } else if (ev.target === input && results.firstChild) {
      if (ev.key === 'ArrowDown') { ev.preventDefault(); $('a', results).focus(); }
      if (ev.key === 'Enter' && results.childElementCount === 1) $('a', results).click();
    }
  });
  search();
}

// Maps that move as you read. A stage holds several plates; each step names a view on one of them.
const stage = $('.stage');
if (stage) {
  const { views, sizes, open, inland, sheets } = JSON.parse($('#views').textContent), steps = $$('.step'), now = {}; let raf, current, live;
  const sheet = $('.field-sheet', stage), scale = $('.distance', stage);
  const yards = $('.yards', stage), title = $('.maptitle', stage), legend = $$('.legend li', stage);
  const stacked = () => sheet ? getComputedStyle(stage).getPropertyValue('--stacked').trim() === '1' : innerWidth <= 800;
  // Fit an area into the part of the stage the cards don't cover, without running off the edge of the plate.
  // An inland plate has no coast to cut, so its edge may sit behind the cards. The ocean plate is open sea all round.
  const fit = ([name, x, y, w, h]) => {
    const W = stage.clientWidth, H = stage.clientHeight, card = $('.form').getBoundingClientRect(), left = stacked() ? 0 : card.right + 20;
    // On phones the diary scrolls over the map. Frame the action above its entry point.
    if (sheet && name === 'milne') {
      const narrow = stacked(), zoom = Math.min((W - left) * .94 / w, H * (narrow ? .42 : .88) / h);
      const top = y + h / 2 - H * (narrow ? .33 : .5) / zoom;
      // In portrait windows keep the full landing area visible beside the card.
      return [Math.max(0, x + w / 2 - (W + left) / (2 * zoom)), narrow ? Math.max(0, top) : top, W / zoom, H / zoom];
    }
    const [mw, mh] = sizes[name], sea = open.includes(name), whole = Math.min((W - left) * .94 / w, H * .88 / h), slack = inland.includes(name) ? left : 0, k = sea ? whole : Math.max(whole, H / mh, (W - slack) / mw), inside = (v, max, min = 0) => sea ? v : Math.min(Math.max(v, min), Math.max(max, min));
    return [inside(x + w / 2 - (left + (W - left) / 2) / k, mw - W / k, -slack / k), inside(y + h / 2 - H / 2 / k, mh - H / k), W / k, H / k];
  };
  const show = (svg, box) => {
    const units = box[2] / stage.clientWidth;
    svg.setAttribute('viewBox', box.join(' '));
    svg.style.setProperty('--u', units);
    if (yards && !yards.hidden) {   // a scale in yards, as on the Army's maps
      const perPixel = units * sheets[live][2] / .9144, n = [20000, 10000, 5000, 2000, 1000, 500, 200, 100, 50].find(y => y <= 130 * perPixel) || 50;
      yards.style.width = n / perPixel + 'px'; const say = n.toLocaleString('en-AU') + ' yards'; if (yards.textContent !== say) yards.textContent = say;
    }
    if (!sheet || sheet.hidden) return;
    const metresPerPixel = units * 10;
    const length = [5000, 2000, 1000, 500, 200, 100, 50, 20, 10].find(m => m <= 95 * metresPerPixel) || 5;
    scale.style.width = length / metresPerPixel + 'px';
    const caption = length >= 1000 ? length / 1000 + ' km' : length + ' m';
    if (scale.textContent !== caption) scale.textContent = caption;
    svg.classList.toggle('fine-grid', units < .85);
    svg.classList.toggle('compact-map', units > 3.6);
  };
  // Animate the Milne Bay overlays only once the camera has settled.
  const replay = $('.replay', stage);
  let actionFrame, ready = false;
  function playAction() {
    if (!ready) return;
    cancelAnimationFrame(actionFrame);
    const plate = $('.milne', stage), u = plate.viewBox.baseVal.width / stage.clientWidth;
    const events = $$('.layer.on [data-start]', plate).map(el => {
      const ink = $('.ink', el);
      return { el, ink, paths: $$('path:not(.point)', el), point: $('.point', el),
        len: ink?.getTotalLength(), start: +el.dataset.start, duration: +el.dataset.duration || 920 };
    });
    const caption = $('.action-caption', sheet);
    const cues = events.filter(e => e.el.dataset.caption).sort((a, b) => a.start - b.start);
    const begin = performance.now();
    function draw(time) {
      const cue = still ? null : cues.findLast(e => time - begin >= e.start);
      const words = cue?.el.dataset.caption || '';
      if (caption.textContent !== words) {
        caption.textContent = words;
        caption.classList.toggle('opposing', !!cue?.el.classList.contains('enemy'));
      }
      let more = false;
      for (const {el, ink, paths, point, len, start, duration} of events) {
        const t = still ? 1 : Math.max(0, Math.min(1, (time - begin - start) / duration));
        more ||= t < 1;
        el.style.visibility = t ? 'visible' : 'hidden';
        if (!t) continue;
        if (!ink) {
          const halo = $('circle', el);
          halo.setAttribute('r', 4 + 24 * t);
          halo.style.opacity = 1 - t;
          $('path', el).style.opacity = 1 - .45 * t;
          continue;
        }
        const distance = len * t * (2 - t);
        const size = Math.min(u, len / 4, distance / 15) * (el.classList.contains('minor') ? .8 : 1);
        const end = ink.getPointAtLength(distance);
        const prev = ink.getPointAtLength(Math.max(0, distance - 5 * size));
        const angle = Math.atan2(end.y - prev.y, end.x - prev.x) * 180 / Math.PI;
        point.setAttribute('transform', `translate(${end.x} ${end.y}) rotate(${angle}) scale(${size})`);
        for (const line of paths) line.setAttribute('stroke-dasharray', Math.max(0, distance - 12 * size) + ' ' + (len + 1));
      }
      if (more) actionFrame = requestAnimationFrame(draw);
    }
    draw(begin);
  }
  replay?.addEventListener('click', playAction);
  const go = view => {
    cancelAnimationFrame(raf); const name = view[0], svg = $(`[data-plate="${name}"]`), to = fit(view), fresh = live !== name;
    const wide = [to[0] - to[2] * .06, to[1] - to[3] * .06, to[2] * 1.12, to[3] * 1.12], from = fresh ? wide : now[name] || to, t0 = performance.now(), ms = still || (name === 'milne' && from.every((v,i) => v === to[i])) ? 0 : fresh ? 1600 : 1300;
    if (replay) {
      ready = false;
      cancelAnimationFrame(actionFrame);
      $$('.milne [data-start]', stage).forEach(el => el.style.visibility = 'hidden');
      replay.hidden = still || !$('.milne .layer.on [data-start]', stage);
      $('.action-caption', sheet).textContent = '';
      replay.disabled = true;
    }
    live = name; if (title) { const about = sheets[name]; [title, yards, $('.compass', stage)].forEach(x => { x.hidden = !about; }); if (about) { $('b', title).textContent = about[0]; $('span', title).textContent = about[1]; } }
    $$('.plate').forEach(p => p.classList.toggle('on', p === svg));
    const tick = t => {
      const k = ms ? Math.min((t - t0) / ms, 1) : 1, q = fresh ? 1 - (1 - k) ** 3 : k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
      const size = [2, 3].map(i => from[i] * (to[i] / from[i]) ** q), mid = [0, 1].map(i => { const a = from[i] + from[i + 2] / 2; return a + (to[i] + to[i + 2] / 2 - a) * q; });
      show(svg, now[name] = [mid[0] - size[0] / 2, mid[1] - size[1] / 2, ...size]); if (k < 1) raf = requestAnimationFrame(tick);
      else if (replay && name === 'milne') {
        ready = true;
        replay.disabled = false;
        playAction();
      }
    };
    raf = requestAnimationFrame(tick);
  };
  const set = s => {
    if (s === current) return; current = s; steps.forEach(x => x.classList.toggle('on', x === s)); const on = s.dataset.show.split(' ');
    stage.dataset.view = s.dataset.view; stage.classList.toggle('night', 'night' in s.dataset);
    if (sheet) {
      sheet.hidden = !s.dataset.stamp;
      $('.sheet-heading span', sheet).textContent = s.dataset.stamp || '';
    }
    $$('.layer').forEach(l => l.classList.toggle('on', l.classList.contains('always') || on.includes(l.dataset.layer))); $$('.plate').forEach(p => { const moving = on.filter(i => $(`[data-layer="${i}"] .rider`, p)); $$('.layer', p).forEach(l => l.classList.toggle('past', moving.slice(0, -1).includes(l.dataset.layer))); }); go(views[s.dataset.view]);
    legend.forEach(li => { li.hidden = !$(`[data-plate="${live}"] .layer.on ${li.dataset.for}`, stage); });
  };
  const find = () => { const mid = innerHeight * (stacked() ? .72 : .55); set(steps.findLast(s => s.getBoundingClientRect().top < mid) || steps[0]); };
  addEventListener('scroll', find, { passive: true });
  let stageSize;
  const resize = () => {
    // A phone’s address bar can move without changing the map’s dimensions.
    const size = [stage.clientWidth, stage.clientHeight, stacked()].join('/');
    if (!replay || stageSize !== size) current = null;
    stageSize = size;
    find();
  };
  addEventListener('resize', resize);
  resize();
}

// The safe
const door = $('.door');
if (door) door.addEventListener('click', () => { const open = door.parentElement.classList.toggle('ajar'); door.setAttribute('aria-expanded', open); door.setAttribute('aria-label', open ? 'Shut the safe' : 'Open the safe'); });

// Start the tree at its trunk, which sits halfway down
const scroller = $('.scroller');
if (scroller && !location.hash) scroller.scrollTop = (scroller.scrollHeight - scroller.clientHeight) / 2;

// Blood and dysentery: a pin on the map opens its card, and an open card lights its pin
const tags = $$('.tags details'), pins = $$('.pin');
if (tags.length) {
  const light = () => { const now = tags.find(d => d.open); pins.forEach(p => p.classList.toggle('on', p.hash === '#' + now?.id)); };
  tags.forEach(d => d.addEventListener('toggle', light));
  pins.forEach(p => p.addEventListener('click', ev => { ev.preventDefault(); const d = $(p.hash); tags.forEach(x => { x.open = x === d; }); light(); d.scrollIntoView({ block: innerWidth <= 1000 ? 'start' : 'nearest', behavior: still ? 'auto' : 'smooth' }); $('summary', d).focus({ preventScroll: true }); }));
  if (location.hash.startsWith('#hurt-') && $(location.hash)) $(location.hash).open = true;
  light();
}

// The year map: a dot for each person, which slides to wherever they were
const atlas = $('.everybody');
if (atlas) {
  const { first, final, folk, news, places } = JSON.parse($('#whereabouts').textContent);
  const slide = $('#slide'), play = $('#play'), pair = $('.yr-sheetpair', atlas), layer = $('.yr-dots', atlas), list = $('.yr-roll dl', atlas), says = $('.yr-news', atlas);
  const spots = Object.fromEntries($$('.yr-spot', atlas).map(s => [s.dataset.place, s]));
  const years = Object.keys(news).map(Number).sort((a, b) => a - b);
  let year = 0, timer = 0;
  folk.forEach(f => { f.dot = document.createElement('i'); f.dot.className = f.b; f.dot.textContent = f.b[0].toUpperCase(); f.dot.title = f.n; f.dot.onclick = () => { location.href = f.h; }; layer.append(f.dot); });
  const now = (f, y) => y > f.e ? null : f.s.findLast(s => s[0] <= y) ?? null;
  const show = y => {
    year = Math.min(final, Math.max(first, y)); slide.value = year; $('#year').value = year; $('.yr-roll .y', atlas).textContent = year; slide.setAttribute('aria-valuetext', year);
    const box = pair.getBoundingClientRect(), size = box.width < 700 ? 13 : 17, groups = {};
    folk.forEach(f => { const s = now(f, year); if (s && s[1]) (groups[s[1]] ??= []).push([f, s]); else f.dot.classList.remove('on'); });
    for (const [p, el] of Object.entries(spots)) {
      const g = groups[p] ?? []; el.classList.toggle('on', g.length > 0);
      const r = el.getBoundingClientRect(), tray = !!el.closest('.yr-tray'), way = el.classList.contains('to-left') ? -1 : 1, across = tray ? Math.max(3, Math.floor((r.width - 12) / size)) : 6;
      const x0 = r.left - box.left + (tray ? size / 2 + 8 : 0), y0 = r.top - box.top + (tray ? 38 : 0);
      g.forEach(([f, s], i) => { const x = x0 + way * (i % across) * size, y = y0 + Math.floor(i / across) * size; f.dot.classList.toggle('unsure', !!s[2]); f.dot.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; f.dot.classList.add('on'); });
    }
    list.replaceChildren(...Object.entries(places).filter(([p]) => groups[p]).map(([p, t]) => {
      const d = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd'); dt.textContent = t;
      groups[p].forEach(([f, s]) => { const a = document.createElement('a'); a.href = f.h; a.className = f.b; a.textContent = f.n + (s[2] ? ' (probably)' : ''); dd.append(a); }); d.append(dt, dd); return d; }));
    const last = years.findLast(v => v <= year), h = document.createElement('h2'); h.textContent = last ?? ''; says.classList.toggle('earlier', last !== year);
    says.replaceChildren(h, ...(news[last] ?? []).map(t => { const p = document.createElement('p'); p.textContent = t; return p; }));
  };
  const stop = () => { clearTimeout(timer); timer = 0; play.textContent = 'Play'; };
  const tick = () => { if (year >= final) return stop(); show(year + 1); timer = setTimeout(tick, news[year] ? 650 + 260 * news[year].length : 70); };
  play.onclick = () => { if (timer) return stop(); if (year >= final) show(first); play.textContent = 'Pause'; timer = setTimeout(tick, 200); };
  slide.oninput = () => { stop(); show(+slide.value); };
  $$('[data-year]', atlas).forEach(b => b.onclick = () => { stop(); show(+b.dataset.year); pair.scrollIntoView({ block: 'nearest', behavior: still ? 'auto' : 'smooth' }); });
  addEventListener('resize', () => show(year)); document.fonts?.ready.then(() => show(year));
  show(+location.hash.slice(1) || 1854);
}
