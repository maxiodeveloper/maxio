/*
 * maxio core visuals: the light-filament core and the abstract feature forms.
 * Plain browser JS, no dependencies. Draws into a <canvas> with 2D context.
 * Output is deterministic (seeded), so the same screen always looks the same.
 *
 * Usage:
 *   const mx = MaxioCore.create(canvas, {width: 1440, height: 900, seed: 7});
 *   mx.core(720, 470, {scale: .85});                 // big iris
 *   mx.form(1060, 470, 40, {state: 'ready', kind: 'swirl'});
 *   mx.stream(945, 470, 1018, 470);                  // link core -> ready app
 *   mx.link(1112, 470, 1254, 470);                   // dashed link -> coming app
 *
 * Kinds: 'swirl' (Private AI), 'burst' (PC Score), 'ring' (any coming app),
 *        'grid' (Trading desk), 'bloom' (Creative studio), 'shield' (On-chain guard), 'spark' (Earn mode).
 * State: 'ready' (heat colours, glow) or 'soon' (cold grey, faint).
 * The core can "breathe" with GPU load: redraw with {intensity: 0.6..1.2}.
 */
(function (root) {
  const HOT = [[255,244,212],[255,210,90],[247,128,30],[226,68,92],[138,42,140],[70,40,130]];
  const COLD = [[200,210,228],[150,160,185],[110,118,150],[90,80,130],[60,55,100],[40,40,70]];

  function create(canvas, opts) {
    opts = opts || {};
    const W = opts.width || canvas.clientWidth, H = opts.height || canvas.clientHeight;
    const dpr = opts.dpr || window.devicePixelRatio || 1;
    canvas.width = Math.round(W * dpr); canvas.height = Math.round(H * dpr);
    canvas.style.width = W + 'px'; canvas.style.height = H + 'px';
    const x = canvas.getContext('2d'); x.scale(dpr, dpr);
    let seed = opts.seed || 7;
    const R = () => { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
    const G = () => { let u = 0; for (let i = 0; i < 4; i++) u += R(); return u / 4; };
    function col(t, a, p) {
      p = p || HOT; const q = Math.min(.999, Math.max(0, t)) * (p.length - 1), i = Math.floor(q), f = q - i;
      const m = p[i].map((v, k) => Math.round(v + (p[i + 1][k] - v) * f));
      return `rgba(${m[0]},${m[1]},${m[2]},${a})`;
    }
    function glow(cx, cy, r, inner, outer) {
      const g = x.createRadialGradient(cx, cy, 0, cx, cy, r);
      g.addColorStop(0, inner); g.addColorStop(1, outer); x.fillStyle = g;
      x.beginPath(); x.arc(cx, cy, r, 0, Math.PI * 2); x.fill();
    }

    /* The big core: an iris of radial fibres, swirl strands and particles around a dark pupil. */
    function core(cx, cy, o) {
      o = o || {}; const s = o.scale || 1, n = o.fibres || 2600, k = o.intensity || 1, pupil = (o.pupil || 68) * s;
      x.save(); x.globalCompositeOperation = 'lighter';
      glow(cx, cy, 320 * s, `rgba(247,128,30,${.18 * k})`, 'rgba(36,26,77,0)');
      for (let i = 0; i < n; i++) {
        const a0 = R() * Math.PI * 2, r0 = pupil + R() * 18 * s, r1 = r0 + 40 * s + Math.pow(R(), .7) * 190 * s, bend = (R() - .5) * .9;
        x.beginPath();
        for (let j = 0; j <= 18; j++) { const t = j / 18, r = r0 + (r1 - r0) * t, a = a0 + bend * t * t; const px = cx + Math.cos(a) * r, py = cy + Math.sin(a) * r; j ? x.lineTo(px, py) : x.moveTo(px, py); }
        x.strokeStyle = col((r1 - r0) / (230 * s) * .9, (.05 + R() * .10) * k); x.lineWidth = .5 + R() * .8; x.stroke();
      }
      for (let i = 0; i < n * .55; i++) {
        const r0 = pupil + 8 + Math.pow(R(), 1.3) * 220 * s, a0 = R() * Math.PI * 2, span = .3 + R() * 1.6, dr = (R() - .5) * 30 * s;
        x.beginPath();
        for (let j = 0; j <= 40; j++) { const t = j / 40, a = a0 + span * t, r = r0 + dr * t; const px = cx + Math.cos(a) * r, py = cy + Math.sin(a) * r; j ? x.lineTo(px, py) : x.moveTo(px, py); }
        x.strokeStyle = col((r0 - pupil) / (220 * s), (.04 + R() * .12) * k); x.lineWidth = .4 + R() * .9; x.stroke();
      }
      for (let i = 0; i < n * 1.2; i++) {
        const a = R() * Math.PI * 2, r = pupil + Math.abs(G() - .5) * 2 * 260 * s;
        x.fillStyle = col((r - pupil) / (240 * s), (.15 + R() * .55) * k); x.fillRect(cx + Math.cos(a) * r, cy + Math.sin(a) * r, .8, .8);
      }
      x.globalCompositeOperation = 'source-over';
      const bg = o.background || '5,7,11';
      const g = x.createRadialGradient(cx, cy, 0, cx, cy, pupil * 1.05);
      g.addColorStop(0, `rgba(${bg},1)`); g.addColorStop(.75, `rgba(${bg},.95)`); g.addColorStop(1, `rgba(${bg},0)`);
      x.fillStyle = g; x.beginPath(); x.arc(cx, cy, pupil * 1.05, 0, Math.PI * 2); x.fill();
      x.globalCompositeOperation = 'lighter';
      x.beginPath(); x.arc(cx, cy, pupil * .97, 0, Math.PI * 2); x.strokeStyle = 'rgba(255,244,212,.85)'; x.lineWidth = Math.max(.8, 1.2 * s); x.stroke();
      x.restore();
    }

    /* An abstract feature form. r = visual radius in px. */
    function form(cx, cy, r, o) {
      o = o || {}; const ready = o.state !== 'soon', pal = ready ? HOT : COLD, a = ready ? 1 : .7, kind = o.kind || (ready ? 'swirl' : 'ring');
      const dens = o.density || Math.max(60, Math.round(r * (kind === 'shield' ? 6 : 10.5)));
      x.save(); x.globalCompositeOperation = 'lighter';
      if (ready) glow(cx, cy, r * 1.8, 'rgba(255,210,90,.22)', 'rgba(247,128,30,0)');
      for (let i = 0; i < dens; i++) {
        x.beginPath();
        if (kind === 'swirl') {
          const r0 = r * (.15 + R() * .85), a0 = R() * Math.PI * 2, span = .8 + R() * 2.2;
          for (let j = 0; j <= 30; j++) { const t = j / 30, an = a0 + span * t, rr = r0 * (1 - .35 * t); const px = cx + Math.cos(an) * rr, py = cy + Math.sin(an) * rr * .92; j ? x.lineTo(px, py) : x.moveTo(px, py); }
        } else if (kind === 'burst' || kind === 'spark') {
          const an = R() * Math.PI * 2, r0 = r * .12 * R(), r1 = r * (.4 + Math.pow(R(), .6) * .7), b = (R() - .5) * .25;
          for (let j = 0; j <= 10; j++) { const t = j / 10, rr = r0 + (r1 - r0) * t, aa = an + b * t; const px = cx + Math.cos(aa) * rr, py = cy + Math.sin(aa) * rr; j ? x.lineTo(px, py) : x.moveTo(px, py); }
        } else if (kind === 'grid') {
          const vertical = R() < .5, off = (R() - .5) * 1.6 * r, len = r * (.3 + R() * .9), st = (R() - .5) * r;
          if (vertical) { x.moveTo(cx + off, cy + st - len / 2); x.lineTo(cx + off, cy + st + len / 2); } else { x.moveTo(cx + st - len / 2, cy + off); x.lineTo(cx + st + len / 2, cy + off); }
        } else if (kind === 'bloom') {
          const an = R() * Math.PI * 2, rr = r * (.4 + R() * .6);
          x.ellipse(cx + Math.cos(an) * rr * .45, cy + Math.sin(an) * rr * .45, rr * .55, rr * .18, an, 0, Math.PI * 2);
        } else if (kind === 'shield') {
          const k2 = .25 + R() * .75, w = r * .8 * k2, jx = (R() - .5) * 4, jy = (R() - .5) * 4, side = R() < .5 ? -1 : 1;
          x.moveTo(cx + jx, cy - r * .85 * k2 + jy); x.quadraticCurveTo(cx + side * w, cy - r * .7 * k2 + jy, cx + side * w + jx, cy - r * .2 * k2);
          x.quadraticCurveTo(cx + side * w * .9, cy + r * .5 * k2, cx + jx, cy + r * .95 * k2 + jy);
        } else {
          const a0 = R() * Math.PI * 2, rr = r * (.5 + R() * .5), span = .2 + R() * .9; x.arc(cx, cy, rr, a0, a0 + span);
        }
        x.strokeStyle = col(R() * .8, (.06 + R() * .2) * a, pal); x.lineWidth = .5 + R() * .7; x.stroke();
      }
      for (let i = 0; i < dens * .8; i++) {
        const an = R() * Math.PI * 2, rr = Math.abs(G() - .5) * 2 * r * 1.2;
        x.fillStyle = col(rr / r * .8, (.2 + R() * .5) * a, pal); x.fillRect(cx + Math.cos(an) * rr, cy + Math.sin(an) * rr, .8, .8);
      }
      x.restore();
    }

    /* A stream of light particles and strands between two points (ready apps). */
    function stream(x0, y0, x1, y1, o) {
      o = o || {}; const n = o.particles || 900, w = o.width || 10;
      const dx = x1 - x0, dy = y1 - y0, L = Math.hypot(dx, dy) || 1, nx = -dy / L, ny = dx / L;
      x.save(); x.globalCompositeOperation = 'lighter';
      for (let i = 0; i < n; i++) {
        const t = R(), sp = (G() - .5) * w * (1 - Math.abs(t - .5)), px = x0 + dx * t + nx * sp, py = y0 + dy * t + ny * sp;
        x.fillStyle = col(.25 + t * .4, .10 + R() * .35); x.fillRect(px, py, .8, .8);
      }
      for (let k = 0; k < 14; k++) {
        const off = (R() - .5) * 8; x.beginPath(); x.moveTo(x0 + nx * off, y0 + ny * off);
        x.bezierCurveTo(x0 + dx * .33 + nx * (off + (R() - .5) * 14), y0 + dy * .33 + ny * (off + (R() - .5) * 14), x0 + dx * .66 + nx * (off + (R() - .5) * 14), y0 + dy * .66 + ny * (off + (R() - .5) * 14), x1, y1);
        x.strokeStyle = col(.3, .05 + R() * .07); x.lineWidth = .6; x.stroke();
      }
      x.restore();
    }

    /* Dashed link to an app that is not released yet. */
    function link(x0, y0, x1, y1) {
      x.save(); x.setLineDash([2, 6]); x.strokeStyle = 'rgba(120,135,165,.35)'; x.lineWidth = 1;
      x.beginPath(); x.moveTo(x0, y0); x.lineTo(x1, y1); x.stroke(); x.restore();
    }

    /* Faint X/Y axes through a point, with ticks. */
    function axes(cx, cy, o) {
      o = o || {}; const x0 = o.x0 ?? 60, x1 = o.x1 ?? (W - 60), y0 = o.y0 ?? 130, y1 = o.y1 ?? (H - 70), gap = o.gap ?? 300;
      x.save(); x.strokeStyle = 'rgba(120,135,165,.16)'; x.lineWidth = 1;
      x.beginPath(); x.moveTo(x0, cy); x.lineTo(x1, cy); x.moveTo(cx, y0); x.lineTo(cx, y1); x.stroke();
      x.fillStyle = 'rgba(120,135,165,.35)';
      for (let t = -600; t <= 600; t += 60) { if (Math.abs(t) < gap) continue; x.fillRect(cx + t - .5, cy - 3, 1, 6); }
      if (o.labels !== false) { x.font = '10px "Geist Mono", monospace'; x.fillStyle = 'rgba(120,135,165,.55)'; x.fillText('X', x1 + 6, cy + 4); x.fillText('Y', cx + 6, y0 - 2); }
      x.restore();
    }

    return { ctx: x, core, form, stream, link, axes };
  }
  root.MaxioCore = { create };
})(window);
