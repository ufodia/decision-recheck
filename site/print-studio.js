'use strict';

// Adapted from ufodia/Formsemble Print Studio 1.7.0 (MIT).
// A study identifies a reader. Its geometry never uses report data.
(() => {
  const editions = {
    owner: { study: 0, name: 'Orbit', seed: 727, density: 88, reader: 'product' },
    buyer: { study: 1, name: 'Strata', seed: 317, density: 64, reader: 'buyer' },
    marketing: { study: 2, name: 'Bloom', seed: 932, density: 80, reader: 'marketing' }
  };
  const inks = [
    ['#103930', '#9cdbc5', '#e1f59e', '#ff9367'],
    ['#103930', '#81c5ff', '#f4f6e9', '#87fae0'],
    ['#103930', '#ff9765', '#ffe8b2', '#f28fa2']
  ];
  const tau = Math.PI * 2;
  const { sin, cos } = Math;
  const fixed = n => +n.toFixed(2);
  const studio = document.getElementById('print-studio');
  const sheet = document.getElementById('print-sheet');
  const play = document.getElementById('print-play');
  const phase = document.getElementById('print-phase');
  const angle = document.getElementById('print-angle');
  const settings = document.getElementById('print-settings');
  const adjust = document.getElementById('print-adjust');
  const ink = document.getElementById('print-ink');
  const seedInput = document.getElementById('print-seed');
  const densityInput = document.getElementById('print-density');
  const error = document.getElementById('print-error');
  const motion = matchMedia('(prefers-reduced-motion: reduce)');

  function vector(tag, attributes = {}) {
    const node = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const [key, value] of Object.entries(attributes)) node.setAttribute(key, value);
    return node;
  }

  // Build only on edition changes. Seek directly to any phase using the
  // same paths for playback, keyboard scrubbing and the standalone print.
  function plate({ study, name }, small = false) {
    const seed = seedInput.valueAsNumber;
    const colors = inks[ink.selectedIndex];
    const [paper, primary, secondary, accent] = colors;
    let sequence = seed + 1;
    const random = () => {
      sequence = (Math.imul(1664525, sequence) + 1013904223) >>> 0;
      return sequence / 4294967296;
    };
    const turn = tau * random();
    const slope = (random() * 62 - 31) * (study === 1 ? .28 : 1);
    const variation = random();
    const n = small ? 24 : densityInput.valueAsNumber;
    const svg = vector('svg', { viewBox: '0 0 960 960', width: 960, height: 960, role: 'img' });
    const title = vector('title');
    title.textContent = 'Decision Recheck · ' + name;
    const metadata = vector('metadata');
    const art = vector('g', {
      transform: `translate(480 480) rotate(${fixed(slope)})`,
      fill: 'none', 'stroke-width': small ? 12 : 2.5
    });
    svg.append(title, metadata, vector('rect', { width: 960, height: 960, fill: paper }), art);
    const strokes = [];
    for (let i = 0; i < n; i++) {
      const line = vector(study === 0 ? 'ellipse' : 'path');
      art.append(line);
      const theta = tau * i / n;
      if (study === 0) {
        const a = theta + turn;
        const twist = 2 + Math.floor(variation * 3);
        line.setAttribute('stroke', i < n * .17 ? accent : i < n * .52 ? secondary : primary);
        strokes.push(time => {
          const wave = sin(twist * theta + time);
          const rotation = a * 360 / tau + 32 * sin(theta * 2 + time);
          line.setAttribute('rx', fixed(134 + 22 * wave));
          line.setAttribute('ry', fixed(89 + 51 * cos(theta * 2 + time)));
          line.setAttribute('transform', `translate(${fixed(233 * cos(a))} ${fixed(187 * sin(a) + 32 * wave)}) rotate(${fixed(rotation)})`);
        });
      } else if (study === 1) {
        const d = i / (n - 1);
        const y = 233 + d * 395;
        line.setAttribute('stroke', d < .28 ? accent : d < .63 ? primary : secondary);
        strokes.push(time => {
          const h = 100 + 115 * (1 + sin(d * 4 + time)) * .5;
          const x = 130 * (variation - .5) + 60 * sin(time + d * 4 + turn);
          line.setAttribute('d', `M-382 ${fixed(y - 335)} C-180 ${fixed(y - 330)} ${fixed(x - 146)} ${fixed(y - 310 - h)} ${fixed(x)} ${fixed(y - 310 - h)} S180 ${fixed(y - 335)} 382 ${fixed(y - 335)}`);
        });
      } else {
        const lobes = 4 + Math.floor(variation * 6);
        line.setAttribute('transform', `rotate(${fixed(360 * i / n)})`);
        strokes.push(time => {
          const wave = cos(lobes * theta + time);
          const bend = 53 + 34 * sin(3 * theta + turn + time);
          line.setAttribute('stroke', wave > .35 ? primary : secondary);
          line.setAttribute('d', `M42 0 Q158 ${fixed(-bend)} ${fixed(302 + 72 * wave)} 0 Q180 ${fixed(bend * 1.6)} 42 0`);
        });
      }
    }
    if (study === 1) art.append(vector('circle', { cx: 228, cy: -285, r: 45, fill: accent }));
    if (study === 2) art.append(vector('circle', { r: 29, fill: accent }));
    function draw(degrees) {
      const time = degrees * tau / 360;
      for (const stroke of strokes) stroke(time);
      metadata.textContent = JSON.stringify({ study, seed, density: n, phase: degrees, colors });
    }
    return { svg, draw };
  }

  let edition;
  let current;
  let frame = null;
  function seek(degrees) {
    current.draw(degrees);
    phase.value = degrees;
    phase.setAttribute('aria-valuetext', say(degrees + ' degrees', degrees + ' derece'));
    angle.textContent = String(degrees).padStart(3, '0') + '°';
  }

  function toggle(playing) {
    if (frame !== null) cancelAnimationFrame(frame);
    frame = null;
    play.classList.toggle('playing', playing);
    play.title = playing ? say('Pause animation', 'Animasyonu durdurun') : say('Play animation', 'Animasyonu oynatın');
    play.setAttribute('aria-label', play.title);
    if (!playing) return;
    // One revolution in 12 seconds. Skip duplicate frames on high-refresh screens.
    const start = performance.now();
    const initial = phase.valueAsNumber;
    function tick(now) {
      const degrees = (initial + Math.floor(Math.max(0, now - start) / 1000 * 30)) % 360;
      if (degrees !== phase.valueAsNumber) seek(degrees);
      frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
  }

  function redraw(entering = false) {
    toggle(false);
    error.textContent = !seedInput.validity.valid ? say('Enter a whole seed from 0 to 9999.', 'Tohum için 0 ile 9999 arasında bir tam sayı girin.')
      : !densityInput.validity.valid ? say('Enter a whole line count from 24 to 144.', 'Çizgi için 24 ile 144 arasında bir tam sayı girin.') : '';
    if (error.textContent) return;
    current = plate(edition);
    seek(phase.valueAsNumber);
    if (entering) current.svg.classList.add('arrival');
    sheet.replaceChildren(current.svg);
    const mark = plate(edition, true);
    mark.draw(36);
    document.getElementById('report-print').replaceChildren(mark.svg);
  }

  const choices = new Map();
  function show(audience) {
    if (edition === editions[audience]) return;
    edition = editions[audience];
    const recipe = choices.get(edition) || edition;
    seedInput.value = recipe.seed;
    densityInput.value = recipe.density;
    ink.selectedIndex = recipe.ink ?? 0;
    redraw(true);
    document.getElementById('print-title').textContent = edition.name;
    document.getElementById('print-report').textContent = say(`View ${edition.reader} report ↓`, `${{ product: 'Ürün', buyer: 'Alıcı', marketing: 'Pazarlama' }[edition.reader]} raporunu görün ↓`);
    for (const button of studio.querySelectorAll('[data-edition]')) {
      button.setAttribute('aria-pressed', String(button.dataset.edition === audience));
    }
  }

  // Keep the workbench as the single owner of selection, including during a
  // pending fixture request. No simulated click, focus transfer or fragment jump.
  for (const button of studio.querySelectorAll('[data-edition]')) {
    button.addEventListener('click', () => chooseAudience(button.dataset.edition));
  }
  document.addEventListener('report-audience', event => show(event.detail));
  adjust.addEventListener('click', () => {
    settings.hidden = !settings.hidden;
    adjust.setAttribute('aria-expanded', String(!settings.hidden));
    adjust.querySelector('span').textContent = settings.hidden ? '+' : '−';
  });
  settings.addEventListener('input', () => {
    redraw();
    if (!error.textContent) choices.set(edition, {
      seed: seedInput.valueAsNumber, density: densityInput.valueAsNumber, ink: ink.selectedIndex
    });
  });
  document.getElementById('print-reset').addEventListener('click', () => {
    choices.delete(edition);
    seedInput.value = edition.seed;
    densityInput.value = edition.density;
    ink.selectedIndex = 0;
    phase.value = 36;
    redraw();
  });
  play.addEventListener('click', () => toggle(frame === null));
  phase.addEventListener('pointerdown', () => toggle(false));
  phase.addEventListener('input', () => {
    toggle(false);
    seek(phase.valueAsNumber);
  });
  document.getElementById('print-save').addEventListener('click', () => {
    toggle(false);
    if (error.textContent) {
      if (settings.hidden) adjust.click();
      (seedInput.validity.valid ? densityInput : seedInput).focus();
      return;
    }
    const copy = current.svg.cloneNode(true);
    copy.removeAttribute('class');
    const xml = new XMLSerializer().serializeToString(copy);
    const url = URL.createObjectURL(new Blob([xml], { type: 'image/svg+xml;charset=utf-8' }));
    const link = document.createElement('a');
    link.href = url;
    link.download = `decision-recheck-${edition.name.toLowerCase()}-${phase.value}.svg`;
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  document.addEventListener('visibilitychange', () => { if (document.hidden) toggle(false); });
  window.addEventListener('pagehide', () => toggle(false));
  motion.addEventListener('change', () => { if (motion.matches) toggle(false); });
  const observer = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) toggle(false);
  });
  observer.observe(studio);
  show(document.querySelector('[data-role][aria-selected="true"]').dataset.role);
  studio.classList.add('ready');
})();
