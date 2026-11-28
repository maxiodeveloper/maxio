// Opened-app screens in the "light core" design (design/app-redesign/private-ai.html and
// pc-score.html). The drawing lives in ui/core.js; this file only places it.
// Every screen is a 1440x900 stage scaled to the window, like the home screen.
(function () {
  const Y = 36;
  // Home-screen order. Apps that are not released yet are drawn faint.
  const NAV = [
    { key: 'score', x: 122, kind: 'burst', ready: true },
    { key: 'ai', x: 262, kind: 'swirl', ready: true },
    { key: 'trading', x: 402, kind: 'grid', ready: true },
    { key: 'creative', x: 558, kind: 'bloom', ready: true },
    { key: 'onchain', x: 728, kind: 'shield' },
    { key: 'earn', x: 896, kind: 'spark' },
  ];

  // Header: a mini core (the Home button) and every app as a small form. The open app is larger.
  function drawHeader(canvas, active) {
    const mx = MaxioCore.create(canvas, { width: 1000, height: 72, seed: active === 'score' ? 23 : 11 });
    mx.core(52, Y, { scale: .11, fibres: 650, pupil: 62 });
    NAV.forEach(n => {
      const on = n.key === active;
      const r = n.ready ? (on ? 11 : 8) : 7;
      const density = n.ready ? (on ? 110 : 75) : (n.kind === 'shield' ? 40 : 50);
      mx.form(n.x, Y, r, { state: n.ready ? 'ready' : 'soon', kind: n.kind, density });
    });
  }

  // The open app's own form, large: PC Score left of the score, Private AI atop the side panel.
  function drawArt(canvas, which) {
    const mx = MaxioCore.create(canvas, { width: 1440, height: 828, seed: which === 'score' ? 29 : 13 });
    if (which === 'score') mx.form(300, 470 - 72, 170, { state: 'ready', kind: 'burst', density: 1600 });
    if (which === 'ai') mx.form(1290, 92, 54, { state: 'ready', kind: 'swirl' });
    if (which === 'trading') mx.form(1237, 70, 44, { state: 'ready', kind: 'grid', density: 520 });
    if (which === 'creative') mx.form(1237, 70, 44, { state: 'ready', kind: 'bloom', density: 520 });
    if (which === 'rig') mx.core(300, 470 - 72, { scale: .62, fibres: 2200 });  // the core is the PC itself
  }

  // Sub-scores as light streams: full length (420 px) is 2,100 points.
  function drawStreams(canvas, values) {
    const mx = MaxioCore.create(canvas, { width: 440, height: 160, seed: 31 });
    const len = v => 420 * Math.min(v, 2100) / 2100;
    values.forEach((v, i) => {
      const y = 8 + i * 70;
      mx.ctx.fillStyle = 'rgba(120,135,165,.12)'; mx.ctx.fillRect(0, y, 420, 1);
      if (v > 0) mx.stream(0, y, len(v), y, { particles: 1400, width: 12 });
    });
  }

  // Tiny swirl next to each answer in the chat; drawn once per canvas.
  function drawAvatars() {
    document.querySelectorAll('canvas.mx-av:not([data-drawn])').forEach(c => {
      const av = MaxioCore.create(c, { width: 28, height: 28, seed: 5 });
      av.form(14, 14, 11, { state: 'ready', kind: 'swirl', density: 110 });
      c.dataset.drawn = '1';
    });
  }

  function fitStage() {
    const stage = document.querySelector('.mx-stage');
    if (!stage) return;
    const s = Math.min(window.innerWidth / 1440, window.innerHeight / 900);
    stage.style.transform = `scale(${s})`;
    stage.style.left = `${(window.innerWidth - 1440 * s) / 2}px`;
    stage.style.top = `${(window.innerHeight - 900 * s) / 2}px`;
  }

  function start(active) {
    fitStage();
    document.fonts.ready.then(() => {
      drawHeader(document.getElementById('mx-head'), active);
      drawArt(document.getElementById('mx-art'), active);
      drawAvatars();
    });
  }

  window.maxioScreens = { start, drawHeader, drawArt, drawStreams, drawAvatars, fitStage };
  window.addEventListener('resize', fitStage);
})();
