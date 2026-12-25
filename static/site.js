const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
const still = matchMedia('(prefers-reduced-motion: reduce)').matches;

// The top bar remembers which side of the family the reader chose, on pages that belong to both or to that side.
// If the visitor hasn't chosen a side yet, story pages default Home/Tree to Both sides so nothing appears hidden.
const nav = $('.top'), { kind, side } = document.body.dataset;
if (nav) {
  let mode = side;
  try {
    if (kind === 'page') {
      const kept = localStorage.getItem('side');
      if (kept === null) mode = '';
      else if ((!side || !kept || kept === side) && $(`.modes [data-side="${kept}"]`)) mode = kept;
    } else localStorage.setItem('side', side);
  } catch {}
  if (mode !== side) {
    const home = (mode || 'index') + '.html', tree = (mode ? mode + '-' : '') + 'tree.html';
    $$('[data-go]', nav).forEach(a => a.setAttribute('href', (a.dataset.go === 'tree' ? tree : home) + a.hash));
    $$('.modes a').forEach(a => a.dataset.side === mode ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
    if (side) $$(`main a[href^="${side}-tree.html"]`).forEach(a => a.setAttribute('href', tree + a.hash));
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
  [...lines, ...ships].forEach(l => {
    const toggle = () => { const d = items[l.dataset.n]; d.open = !d.open; };
    l.addEventListener('click', toggle);
    l.addEventListener('keydown', ev => { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); toggle(); } });
    l.addEventListener('mouseenter', () => hover(l.dataset.n));
    l.addEventListener('mouseleave', () => hover(null));
    l.addEventListener('focus', () => hover(l.dataset.n));
    l.addEventListener('blur', () => hover(null));
  });
  addEventListener('keydown', ev => {
    if (ev.key !== 'Escape') return;
    const open = $('.voyages details[open]');
    if (open) { open.open = false; $('summary', open).focus({ preventScroll: true }); }
  });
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
    $$('.offshoot').forEach(d => { d.open = open; });
    $$('.open').forEach(b => { let depth = 0; for (let x = b.closest('ul'); x; x = x.parentElement.closest('ul')) depth++; if (open || depth > 3) set(b, open); });
  });
  const el = (tag, text, cls) => { const n = document.createElement(tag); if (text) n.textContent = text; if (cls) n.className = cls; return n; };
  const link = (text, href) => { const a = el('a', text); a.href = href; if (/^https?:/.test(href)) { a.target = '_blank'; a.rel = 'noopener'; } return a; };
  let activeNode = null;
  const closeCard = () => {
    if (cardBox.hidden) return;
    const target = activeNode;
    history.replaceState(null, '', location.pathname);
    show();
    target?.focus();
  };
  const show = () => {
    const id = decodeURIComponent(location.hash.slice(1)), p = people[id];
    $$('.person.on, .person.via').forEach(x => x.classList.remove('on', 'via')); cardBox.hidden = !p; if (!p) { activeNode = null; return; }
    const node = document.getElementById(id); activeNode = node; p.route.slice(0, -1).forEach(([, i]) => document.getElementById(i).classList.add('via')); if (p.route.length > 1) node.closest('details').open = true; node.classList.add('on');
    for (let u = node.closest('ul'); u; u = u.parentElement.closest('ul')) if (u.hidden) set($('.open', u.previousElementSibling), true);
    const mobile = innerWidth <= 800;
    node.scrollIntoView({ block: 'center', inline: 'center', behavior: mobile || still ? 'instant' : 'smooth' });
    if (mobile) node.closest('.scroller').scrollIntoView({ block: 'start', behavior: 'instant' });
    cardBox.className = p.branch; cardBox.replaceChildren();
    const close = el('button', '×', 'close'); close.setAttribute('aria-label', 'Close'); close.onclick = closeCard;
    cardBox.append(close, el('h2', p.name), el('p', `${p.life} · ${p.place}`, 'when'));
    const how = el('div', '', 'how'); how.append(el('p', p.connection));
    if (p.route.length > 1) { const r = el('p', '', 'route'); p.route.forEach(([n, i], k) => { if (k) r.append(' › '); r.append(i === id ? el('b', n) : link(n, '#' + i)); }); how.append(r); }
    cardBox.append(how);
    if (p.picture) {
      const fig = el('figure', '', 'scene'), full = link('', 'static/img/' + p.picture.image), img = el('img'), words = el('figcaption', p.picture.caption + ' ');
      img.src = full.href; img.alt = p.picture.alt; full.append(img);
      words.append(p.picture.source ? link(p.picture.credit, p.picture.source) : el('span', p.picture.credit));
      fig.append(full, words); cardBox.append(fig);
    }
    cardBox.append(el('p', p.text));
    for (const [label, list] of [['Children', p.children], ['Brothers and sisters', p.siblings]]) if (list.length > 1 || (list.length && label !== 'Children')) {
      const box = el('div', '', 'family'), ul = el('ul'); box.append(el('h3', label), ul);
      for (const [n, i, when] of list) { const li = el('li'); li.append(link(n, '#' + i), el('span', when)); if (people[i]?.story) li.append(link('Read the story', people[i].story[1])); ul.append(li); }
      cardBox.append(box);
    }
    for (const [label, list] of [['Parents', p.parents], ['Child', p.children.length === 1 ? p.children : []]]) if (list.length) { const r = el('p', label + ': ', 'kin'); list.forEach(([n, i], k) => { if (k) r.append(', '); r.append(link(n, '#' + i)); }); cardBox.append(r); }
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
    if (p.stops) { const box = el('div', '', 'stops'); box.append(el('h3', p.stops[0]), ...p.stops[1].trim().split(/\n\s*\n/).map(t => el('p', t)), link('See where every line stops', 'line-ends.html')); cardBox.append(box); }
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
      if (input.value) { input.value = ''; search(); input.focus(); }
      else closeCard();
    } else if (ev.target === input && results.firstChild) {
      if (ev.key === 'ArrowDown') { ev.preventDefault(); $('a', results).focus(); }
      if (ev.key === 'Enter' && results.childElementCount === 1) $('a', results).click();
    } else if (results.contains(ev.target)) {
      const links = $$('a', results), i = links.indexOf(ev.target);
      if (ev.key === 'ArrowDown') { ev.preventDefault(); links[(i + 1) % links.length]?.focus(); }
      else if (ev.key === 'ArrowUp') { ev.preventDefault(); (i > 0 ? links[i - 1] : input).focus(); }
    }
  });
  addEventListener('keydown', ev => {
    if (ev.key === 'Escape' && !cardBox.hidden && !lookup.contains(ev.target)) closeCard();
  });
  search();
}

// Unified scrollytelling map stage: camera pan/zoom, settled animation playback, replay, and step navigation.
const stage = $('.stage');
if (stage) {
  const { views, sizes, open, inland, sheets } = JSON.parse($('#views').textContent), steps = $$('.step'), now = {};
  let raf, actionFrame, current, live, ready = false;
  const sheet = $('.field-sheet', stage), scale = $('.distance', stage);
  const yards = $('.yards', stage), title = $('.maptitle', stage), legend = $$('.legend li', stage);
  const stacked = () => sheet ? getComputedStyle(stage).getPropertyValue('--stacked').trim() === '1' : innerWidth <= 800;

  // Build shared step-pager & replay controls for every scrollytelling map story.
  let bar = null, replay = $('.replay', stage), prevBtn, nextBtn, posEl;
  if (sheet) {
    prevBtn = $('.step-prev', sheet);
    nextBtn = $('.step-next', sheet);
    posEl = $('.step-pos', sheet);
  } else {
    bar = document.createElement('div');
    bar.className = 'stage-bar';
    bar.setAttribute('role', 'region');
    bar.setAttribute('aria-label', 'Map controls');
    bar.innerHTML = '<button type="button" class="step-prev" aria-label="Previous step">‹</button>'
      + '<span class="step-pos"></span>'
      + '<button type="button" class="step-next" aria-label="Next step">›</button>'
      + '<button type="button" class="replay" hidden aria-label="Replay map animation">↻ Replay</button>';
    const dock = $('.map-dock', stage);
    if (dock) dock.prepend(bar);
    else stage.append(bar);
    prevBtn = $('.step-prev', bar);
    nextBtn = $('.step-next', bar);
    posEl = $('.step-pos', bar);
    replay = $('.replay', bar);
  }

  const jumpStep = delta => {
    const idx = Math.max(0, Math.min(steps.length - 1, steps.indexOf(current) + delta));
    const el = steps[idx];
    if (!el) return;
    const offset = innerHeight * (stacked() ? .62 : .3);
    scrollTo({ top: Math.max(0, el.getBoundingClientRect().top + scrollY - offset), behavior: still ? 'auto' : 'smooth' });
  };
  prevBtn?.addEventListener('click', () => jumpStep(-1));
  nextBtn?.addEventListener('click', () => jumpStep(1));
  addEventListener('keydown', ev => {
    if (ev.ctrlKey || ev.metaKey || ev.altKey) return;
    if (/INPUT|TEXTAREA|SELECT|BUTTON|A|SUMMARY/.test(ev.target.tagName)) return;
    const rect = stage.parentElement.getBoundingClientRect();
    if (rect.bottom < 0 || rect.top > innerHeight) return;
    if (ev.key === 'j') { ev.preventDefault(); jumpStep(1); }
    else if (ev.key === 'k') { ev.preventDefault(); jumpStep(-1); }
  });

  // Fit an area into the part of the stage the cards don't cover, without running off the edge of the plate.
  const fit = ([name, x, y, w, h]) => {
    const W = stage.clientWidth, H = stage.clientHeight, card = $('.form').getBoundingClientRect(), left = stacked() ? 0 : card.right + 20;
    if (sheet && name === 'milne') {
      const narrow = stacked(), zoom = Math.min((W - left) * .94 / w, H * (narrow ? .42 : .88) / h);
      const top = y + h / 2 - H * (narrow ? .33 : .5) / zoom;
      return [Math.max(0, x + w / 2 - (W + left) / (2 * zoom)), narrow ? Math.max(0, top) : top, W / zoom, H / zoom];
    }
    const [mw, mh] = sizes[name], sea = open.includes(name), whole = Math.min((W - left) * .94 / w, H * .88 / h), slack = inland.includes(name) ? left : 0, k = sea ? whole : Math.max(whole, H / mh, (W - slack) / mw), inside = (v, max, min = 0) => sea ? v : Math.min(Math.max(v, min), Math.max(max, min));
    return [inside(x + w / 2 - (left + (W - left) / 2) / k, mw - W / k, -slack / k), inside(y + h / 2 - H / 2 / k, mh - H / k), W / k, H / k];
  };
  const show = (svg, box) => {
    const units = box[2] / stage.clientWidth;
    svg.setAttribute('viewBox', box.join(' '));
    svg.style.setProperty('--u', units);
    if (yards && !yards.hidden) {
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

  const hasAnim = plate => {
    if (still || !plate) return false;
    return !!$('.layer.on:not(.past) [data-start], .layer.on:not(.past) .route:not(.doubt), .layer.on:not(.past) .arrow, .layer.on:not(.past) .reveal', plate);
  };

  // Run JS choreography for any plate using [data-start] movements, combat, or deployments.
  function playAction() {
    if (!ready) return;
    cancelAnimationFrame(actionFrame);
    const plate = $('.plate.on', stage);
    if (!plate) return;
    const events = $$('.layer.on [data-start]', plate).map(el => {
      const ink = $('.ink', el);
      return { el, ink, paths: $$('path:not(.point)', el), points: $$('.point', el),
        len: ink?.getTotalLength(), start: +el.dataset.start, duration: +el.dataset.duration || 920 };
    });
    if (!events.length) return;
    const u = plate.viewBox.baseVal.width / stage.clientWidth;
    const caption = $('.action-caption', stage);
    const cues = events.filter(e => e.el.dataset.caption).sort((a, b) => a.start - b.start);
    const begin = performance.now();
    function draw(time) {
      if (caption) {
        const cue = still ? null : cues.findLast(e => time - begin >= e.start);
        const words = cue?.el.dataset.caption || '';
        if (caption.textContent !== words) {
          caption.textContent = words;
          caption.classList.toggle('opposing', !!cue?.el.classList.contains('enemy'));
        }
      }
      let more = false;
      for (const { el, ink, paths, points, len, start, duration } of events) {
        const t = still || el.classList.contains('earlier') ? 1 : Math.max(0, Math.min(1, (time - begin - start) / duration));
        more ||= t < 1;
        el.classList.toggle('playing', t > 0);
        if (!t || !ink) continue;
        const distance = len * t * (2 - t);
        const size = Math.min(u, distance / 20) * (el.classList.contains('minor') ? .8 : 1);
        const end = ink.getPointAtLength(distance);
        const prev = ink.getPointAtLength(Math.max(0, distance - 5 * size));
        const angle = Math.atan2(end.y - prev.y, end.x - prev.x) * 180 / Math.PI;
        for (const point of points) point.setAttribute('transform', `translate(${end.x} ${end.y}) rotate(${angle}) scale(${size})`);
        for (const line of paths) line.setAttribute('stroke-dasharray', Math.max(0, distance - 12 * size) + ' ' + (len + 1));
      }
      if (more) actionFrame = requestAnimationFrame(draw);
    }
    draw(begin);
  }

  function triggerReplay() {
    if (!ready) return;
    cancelAnimationFrame(actionFrame);
    stage.classList.remove('anim-ready');
    $$('[data-start]', stage).forEach(el => el.classList.remove('playing'));
    void stage.offsetWidth;
    stage.classList.add('anim-ready');
    playAction();
  }
  replay?.addEventListener('click', triggerReplay);

  const settle = svg => {
    ready = true;
    stage.classList.add('anim-ready');
    if (replay) {
      replay.hidden = !hasAnim(svg);
      replay.disabled = false;
    }
    playAction();
  };

  const go = view => {
    cancelAnimationFrame(raf);
    cancelAnimationFrame(actionFrame);
    const name = view[0], svg = $(`[data-plate="${name}"]`), to = fit(view), fresh = live !== name;
    const wide = [to[0] - to[2] * .06, to[1] - to[3] * .06, to[2] * 1.12, to[3] * 1.12];
    const from = fresh ? wide : now[name] || to;
    const sameBox = !fresh && from.every((v, i) => Math.abs(v - to[i]) < .05);
    const ms = still || sameBox ? 0 : fresh ? 1400 : 1150;

    ready = false;
    stage.classList.remove('anim-ready');
    $$('[data-start]', stage).forEach(el => el.classList.remove('playing'));
    const caption = $('.action-caption', stage);
    if (caption) caption.textContent = '';
    if (replay) {
      replay.hidden = !hasAnim(svg);
      replay.disabled = ms > 0;
    }

    live = name;
    if (title) {
      const about = sheets[name];
      [title, yards, $('.compass', stage)].forEach(x => { x.hidden = !about; });
      if (about) { $('b', title).textContent = about[0]; $('span', title).textContent = about[1]; }
    }
    $$('.plate').forEach(p => p.classList.toggle('on', p === svg));

    if (!ms) {
      show(svg, now[name] = to);
      void stage.offsetWidth;
      settle(svg);
      return;
    }
    const t0 = performance.now();
    const tick = t => {
      const k = Math.min((t - t0) / ms, 1), q = fresh ? 1 - (1 - k) ** 3 : k < .5 ? 4 * k ** 3 : 1 - (-2 * k + 2) ** 3 / 2;
      const size = [2, 3].map(i => from[i] * (to[i] / from[i]) ** q), mid = [0, 1].map(i => { const a = from[i] + from[i + 2] / 2; return a + (to[i] + to[i + 2] / 2 - a) * q; });
      show(svg, now[name] = [mid[0] - size[0] / 2, mid[1] - size[1] / 2, ...size]);
      if (k < 1) raf = requestAnimationFrame(tick);
      else settle(svg);
    };
    raf = requestAnimationFrame(tick);
  };

  const set = s => {
    if (s === current) return;
    current = s;
    const idx = steps.indexOf(s);
    if (posEl) posEl.textContent = `${idx + 1} / ${steps.length}`;
    if (prevBtn) prevBtn.disabled = idx <= 0;
    if (nextBtn) nextBtn.disabled = idx >= steps.length - 1;
    steps.forEach(x => x.classList.toggle('on', x === s));
    const on = s.dataset.show.split(' ');
    stage.dataset.view = s.dataset.view;
    stage.classList.toggle('night', 'night' in s.dataset);
    if (sheet) {
      sheet.hidden = !s.dataset.stamp;
      $('.sheet-heading span', sheet).textContent = s.dataset.stamp || '';
    }
    $$('.layer').forEach(l => l.classList.toggle('on', l.classList.contains('always') || on.includes(l.dataset.layer)));
    $$('.plate').forEach(p => {
      const moving = on.filter(i => $(`[data-layer="${i}"] .rider`, p));
      $$('.layer', p).forEach(l => l.classList.toggle('past', moving.slice(0, -1).includes(l.dataset.layer)));
    });
    go(views[s.dataset.view]);
    legend.forEach(li => { li.hidden = !$(`[data-plate="${live}"] .layer.on ${li.dataset.for}`, stage); });
  };

  const find = () => { const mid = innerHeight * (stacked() ? .72 : .55); set(steps.findLast(s => s.getBoundingClientRect().top < mid) || steps[0]); };
  addEventListener('scroll', find, { passive: true });
  let stageSize;
  const resize = () => {
    const size = [stage.clientWidth, stage.clientHeight, stacked()].join('/');
    if (!sheet || stageSize !== size) current = null;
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
  const branchBtns = $$('.yr-filter button', atlas), countEl = $('.yr-count', atlas);
  const years = Object.keys(news).map(Number).sort((a, b) => a - b);
  const tip = document.createElement('div');
  tip.className = 'yr-tip';
  tip.hidden = true;
  pair.append(tip);
  let year = 0, timer = 0, branch = '', pinned = null;

  const branchLabel = { '': 'people', robson: 'Robsons', obrien: 'O’Briens', browne: 'Brownes', svendsen: 'Svendsens' };
  const clearTip = () => {
    if (pinned) { pinned.dot.classList.remove('hi'); pinned.link?.classList.remove('hi'); pinned = null; }
    tip.classList.remove('pinned');
    tip.hidden = true;
  };
  const focusFolk = (f, on, pin = false) => {
    if (!on && pinned === f) return;
    if (pin) clearTip();
    f.dot.classList.toggle('hi', on);
    f.link?.classList.toggle('hi', on);
    if (!on) { if (!pinned) tip.hidden = true; return; }
    const s = now(f, year);
    const place = s && s[1] ? places[s[1]] : '';
    const label = f.n + (place ? ' · ' + place : '') + (s?.[2] ? ' (probably)' : '');
    tip.replaceChildren(document.createTextNode(label));
    if (pin) {
      pinned = f;
      const a = document.createElement('a');
      a.href = f.h;
      a.textContent = 'View in tree →';
      tip.append(' ', a);
    }
    tip.classList.toggle('pinned', pin);
    tip.hidden = false;
    const box = pair.getBoundingClientRect(), r = f.dot.getBoundingClientRect();
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    const left = Math.max(8, Math.min(box.width - tw - 8, r.left - box.left + r.width / 2 - tw / 2));
    const top = r.top - box.top - th - 10 > 4 ? r.top - box.top - th - 10 : r.bottom - box.top + 8;
    tip.style.transform = `translate(${left.toFixed(0)}px,${top.toFixed(0)}px)`;
  };

  folk.forEach(f => {
    f.dot = document.createElement('i');
    f.dot.className = f.b;
    f.dot.textContent = f.b[0].toUpperCase();
    f.dot.title = f.n;
    f.dot.addEventListener('pointerdown', ev => { f._touch = ev.pointerType === 'touch' || ev.pointerType === 'pen'; });
    f.dot.onclick = ev => {
      ev.stopPropagation();
      if (f._touch || matchMedia('(hover: none)').matches) {
        if (pinned === f) clearTip();
        else focusFolk(f, true, true);
      } else {
        location.href = f.h;
      }
    };
    f.dot.addEventListener('mouseenter', () => { if (!pinned) focusFolk(f, true); });
    f.dot.addEventListener('mouseleave', () => { if (!pinned) focusFolk(f, false); });
    layer.append(f.dot);
  });
  pair.addEventListener('click', ev => { if (pinned && !tip.contains(ev.target)) clearTip(); });
  addEventListener('keydown', ev => { if (ev.key === 'Escape' && pinned) clearTip(); });

  const now = (f, y) => y > f.e ? null : f.s.findLast(s => s[0] <= y) ?? null;
  const show = y => {
    clearTip();
    year = Math.min(final, Math.max(first, y)); slide.value = year; $('#year').value = year; $('.yr-roll .y', atlas).textContent = year; slide.setAttribute('aria-valuetext', year);
    const box = pair.getBoundingClientRect(), size = box.width < 700 ? 13 : 17, groups = {};
    let shown = 0;
    folk.forEach(f => {
      f.link = null;
      const s = now(f, year);
      if (s && s[1] && (!branch || f.b === branch)) { (groups[s[1]] ??= []).push([f, s]); shown++; }
      else f.dot.classList.remove('on', 'hi');
    });
    if (countEl) countEl.textContent = `${shown} ${shown === 1 ? 'person' : branchLabel[branch]} placed`;
    for (const [p, el] of Object.entries(spots)) {
      const g = groups[p] ?? []; el.classList.toggle('on', g.length > 0);
      const r = el.getBoundingClientRect(), tray = !!el.closest('.yr-tray'), way = el.classList.contains('to-left') ? -1 : 1, across = tray ? Math.max(3, Math.floor((r.width - 12) / size)) : 6;
      const x0 = r.left - box.left + (tray ? size / 2 + 8 : 0), y0 = r.top - box.top + (tray ? 38 : 0);
      g.forEach(([f, s], i) => { const x = x0 + way * (i % across) * size, y = y0 + Math.floor(i / across) * size; f.dot.classList.toggle('unsure', !!s[2]); f.dot.style.transform = `translate(${x.toFixed(1)}px,${y.toFixed(1)}px)`; f.dot.classList.add('on'); });
    }
    list.replaceChildren(...Object.entries(places).filter(([p]) => groups[p]).map(([p, t]) => {
      const d = document.createElement('div'), dt = document.createElement('dt'), dd = document.createElement('dd'); dt.textContent = t;
      groups[p].forEach(([f, s]) => {
        const a = document.createElement('a'); a.href = f.h; a.className = f.b; a.textContent = f.n + (s[2] ? ' (probably)' : '');
        f.link = a;
        a.addEventListener('mouseenter', () => { if (!pinned) focusFolk(f, true); });
        a.addEventListener('mouseleave', () => { if (!pinned) focusFolk(f, false); });
        a.addEventListener('focus', () => { if (!pinned) focusFolk(f, true); });
        a.addEventListener('blur', () => { if (!pinned) focusFolk(f, false); });
        dd.append(a);
      });
      d.append(dt, dd); return d;
    }));
    const last = years.findLast(v => v <= year), h = document.createElement('h2'); h.textContent = last ?? ''; says.classList.toggle('earlier', last !== year);
    says.replaceChildren(h, ...(news[last] ?? []).map(t => { const p = document.createElement('p'); p.textContent = t; return p; }));
  };
  branchBtns.forEach(b => b.addEventListener('click', () => {
    branch = b.dataset.branch;
    branchBtns.forEach(x => x.setAttribute('aria-pressed', x === b ? 'true' : 'false'));
    show(year);
  }));
  const stop = () => { clearTimeout(timer); timer = 0; play.textContent = 'Play'; };
  const tick = () => { if (year >= final) return stop(); show(year + 1); timer = setTimeout(tick, news[year] ? 650 + 260 * news[year].length : 70); };
  play.onclick = () => { if (timer) return stop(); if (year >= final) show(first); play.textContent = 'Pause'; timer = setTimeout(tick, 200); };
  slide.oninput = () => { stop(); show(+slide.value); };
  $$('[data-year]', atlas).forEach(b => b.onclick = () => { stop(); show(+b.dataset.year); pair.scrollIntoView({ block: 'nearest', behavior: still ? 'auto' : 'smooth' }); });
  addEventListener('resize', () => show(year)); document.fonts?.ready.then(() => show(year));
  show(+location.hash.slice(1) || 1854);
}

// In-page archival photo lightbox for any link to static/img/*.{jpg,jpeg,png,webp}
{
  let dlg, img, cap, prev, next, counter, items = [], idx = 0, trigger = null;
  const imgLink = el => el?.closest?.('a[href^="static/img/"]');
  const isImageHref = a => /\.(jpe?g|png|webp)(\?|#|$)/i.test(a.getAttribute('href') || '');
  const captionOf = a => {
    const fig = a.closest('figure');
    const fc = fig?.querySelector('figcaption');
    if (fc) {
      const h = fc.querySelector('h3')?.textContent?.trim();
      const p = fc.querySelector('p')?.textContent?.trim();
      const sm = fc.querySelector('small')?.textContent?.trim();
      if (h || p) return [h, p, sm].filter(Boolean).join(' — ');
      return fc.textContent.trim();
    }
    return a.querySelector('img')?.alt || a.getAttribute('aria-label') || a.textContent.trim();
  };
  const render = () => {
    const a = items[idx];
    if (!a) return;
    img.src = a.href;
    img.alt = a.querySelector('img')?.alt || a.textContent.trim() || 'Enlarged photograph';
    cap.textContent = captionOf(a);
    const multi = items.length > 1;
    prev.hidden = !multi;
    next.hidden = !multi;
    counter.hidden = !multi;
    if (multi) counter.textContent = `${idx + 1} / ${items.length}`;
  };
  const ensure = () => {
    if (dlg) return;
    dlg = document.createElement('dialog');
    dlg.className = 'lightbox';
    dlg.setAttribute('aria-label', 'Enlarged photograph');
    dlg.innerHTML = '<div class="lb-head"><span class="lb-pos" hidden></span><button type="button" class="lb-close" aria-label="Close photograph">×</button></div>'
      + '<div class="lb-stage"><button type="button" class="lb-nav lb-prev" aria-label="Previous photograph" hidden>‹</button>'
      + '<figure><img alt=""><figcaption></figcaption></figure>'
      + '<button type="button" class="lb-nav lb-next" aria-label="Next photograph" hidden>›</button></div>';
    img = $('img', dlg);
    cap = $('figcaption', dlg);
    prev = $('.lb-prev', dlg);
    next = $('.lb-next', dlg);
    counter = $('.lb-pos', dlg);
    $('.lb-close', dlg).onclick = () => dlg.close();
    prev.onclick = () => { idx = (idx - 1 + items.length) % items.length; render(); };
    next.onclick = () => { idx = (idx + 1) % items.length; render(); };
    dlg.addEventListener('click', ev => { if (ev.target === dlg) dlg.close(); });
    dlg.addEventListener('keydown', ev => {
      if (items.length < 2) return;
      if (ev.key === 'ArrowLeft') { ev.preventDefault(); idx = (idx - 1 + items.length) % items.length; render(); }
      if (ev.key === 'ArrowRight') { ev.preventDefault(); idx = (idx + 1) % items.length; render(); }
    });
    dlg.addEventListener('close', () => { trigger?.focus({ preventScroll: true }); trigger = null; });
    document.body.append(dlg);
  };
  document.addEventListener('click', ev => {
    if (ev.defaultPrevented || ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.altKey || ev.button !== 0) return;
    const a = imgLink(ev.target);
    if (!a || !isImageHref(a)) return;
    ev.preventDefault();
    ensure();
    trigger = a;
    const scope = a.closest('#card, .voyage-album, main') || document;
    items = $$('a[href^="static/img/"]', scope).filter(x => isImageHref(x) && !x.closest('[hidden]'));
    idx = Math.max(0, items.indexOf(a));
    render();
    dlg.showModal();
  });
}
