// Home screen: the core in the middle and every app on its X and Y axes.
// Same calls as the approved design (design/app-redesign/home.html); the drawing
// itself lives in ui/core.js. The stage is 1440x900 and is scaled to the window.
(function () {
  const CX = 720, CY = 470;

  function drawHome(canvas, ready) {
    ready = Object.assign({ score: true, ai: true, desk: false, studio: false }, ready || {});
    const mx = MaxioCore.create(canvas, { width: 1440, height: 900, seed: 7 });
    mx.axes(CX, CY, { y0: 130, y1: 830, x0: 60, x1: 1380 });
    // Ready apps get a stream of light from the core; the rest a dashed link.
    if (ready.ai) mx.stream(CX + 225, CY, 1018, CY); else mx.link(CX + 225, CY, 1018, CY);
    if (ready.score) mx.stream(CX - 225, CY, 422, CY); else mx.link(CX - 225, CY, 422, CY);
    mx.core(CX, CY, { scale: .85 });
    mx.form(1060, CY, 40, { state: ready.ai ? 'ready' : 'soon', kind: 'swirl' });   // Private AI
    mx.form(380, CY, 38, { state: ready.score ? 'ready' : 'soon', kind: 'burst' }); // PC Score
    mx.form(1290, CY, 28, { state: 'soon', kind: 'shield' });  // On-chain guard
    mx.form(150, CY, 26, { state: 'soon', kind: 'spark' });    // Earn mode
    // Trading desk (top): its morning brief has shipped, so it glows and is linked.
    if (ready.desk) mx.stream(CX, CY - 236, CX, 166 + 34, { particles: 700, width: 9 });
    else mx.link(CX, CY - 236, CX, 198);
    mx.form(CX, 166, ready.desk ? 30 : 24, { state: ready.desk ? 'ready' : 'soon', kind: 'grid',
                                             density: ready.desk ? 420 : undefined });
    // Creative studio (bottom): transcripts have shipped.
    mx.form(CX, 770, ready.studio ? 30 : 24, { state: ready.studio ? 'ready' : 'soon', kind: 'bloom',
                                               density: ready.studio ? 420 : undefined });
    mx.link(1112, CY, 1254, CY); mx.link(328, CY, 184, CY);
    if (ready.studio) mx.stream(CX, CY + 236, CX, 770 - 34, { particles: 700, width: 9 });
    else mx.link(CX, CY + 236, CX, 738);
  }

  // Fit the 1440x900 stage into the window, keeping its proportions.
  function fitStage() {
    const stage = document.querySelector('.mx-stage');
    if (!stage) return;
    const s = Math.min(window.innerWidth / 1440, window.innerHeight / 900);
    stage.style.transform = `scale(${s})`;
    stage.style.left = `${(window.innerWidth - 1440 * s) / 2}px`;
    stage.style.top = `${(window.innerHeight - 900 * s) / 2}px`;
  }

  function start(ready) {
    fitStage();
    document.fonts.ready.then(() => drawHome(document.getElementById('mx-core'), ready));
  }

  window.maxioHome = { drawHome, fitStage, start };
  window.addEventListener('resize', fitStage);
})();
