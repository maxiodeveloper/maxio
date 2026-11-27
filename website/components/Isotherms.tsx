"use client";

import { useEffect, useRef } from "react";

/**
 * Isotherm contour lines (lines of equal temperature), drawn with marching
 * squares over a slowly drifting heat field. Line colour comes from the
 * canvas's CSS `color`, so the surrounding section decides the tint.
 */

type Spot = { x: number; y: number; s: number; a: number; dx: number; dy: number };

const SPOTS: Spot[] = [
  { x: 0.15, y: 0.25, s: 0.16, a: 1.0, dx: 0.03, dy: 0.02 },
  { x: 0.82, y: 0.2, s: 0.2, a: 0.9, dx: -0.02, dy: 0.03 },
  { x: 0.55, y: 0.7, s: 0.22, a: 1.1, dx: 0.025, dy: -0.02 },
  { x: 0.1, y: 0.85, s: 0.14, a: 0.7, dx: 0.02, dy: -0.025 },
  { x: 0.9, y: 0.8, s: 0.15, a: 0.8, dx: -0.03, dy: -0.01 },
  { x: 0.45, y: 0.15, s: 0.1, a: 0.6, dx: 0.01, dy: 0.03 },
];

// For each corner pattern, the pairs of cell edges a contour crosses.
// Edges: 0 top, 1 right, 2 bottom, 3 left. Corners: tl=8, tr=4, br=2, bl=1.
const CASES: number[][][] = [
  [], [[3, 2]], [[2, 1]], [[3, 1]], [[0, 1]], [[3, 0], [2, 1]], [[0, 2]], [[3, 0]],
  [[3, 0]], [[0, 2]], [[0, 1], [3, 2]], [[0, 1]], [[3, 1]], [[2, 1]], [[3, 2]], [],
];

export function Isotherms({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const CELL = 12;
    let w = 0;
    let h = 0;
    let cols = 0;
    let rows = 0;
    let field = new Float32Array(0);

    function draw(now: number) {
      const t = now / 1000;
      const aspect = w / Math.max(1, h);
      for (let j = 0; j <= rows; j++) {
        const ny = j / rows;
        for (let i = 0; i <= cols; i++) {
          const nx = i / cols;
          let v = 0.18 * Math.sin(nx * 5 + t * 0.05) * Math.cos(ny * 4 - t * 0.04);
          for (const s of SPOTS) {
            const sx = s.x + Math.sin(t * 0.07 + s.a * 3) * s.dx * 3;
            const sy = s.y + Math.cos(t * 0.06 + s.a * 2) * s.dy * 3;
            const dx = (nx - sx) * aspect;
            const dy = ny - sy;
            v += s.a * Math.exp(-(dx * dx + dy * dy) / (2 * s.s * s.s));
          }
          field[j * (cols + 1) + i] = v;
        }
      }

      ctx!.clearRect(0, 0, w, h);
      ctx!.strokeStyle = getComputedStyle(canvas!).color;
      ctx!.lineWidth = 1;
      ctx!.beginPath();
      for (let L = 0.12; L < 1.3; L += 0.09) {
        for (let j = 0; j < rows; j++) {
          for (let i = 0; i < cols; i++) {
            const a = field[j * (cols + 1) + i];
            const b = field[j * (cols + 1) + i + 1];
            const c = field[(j + 1) * (cols + 1) + i + 1];
            const d = field[(j + 1) * (cols + 1) + i];
            const idx = (a > L ? 8 : 0) | (b > L ? 4 : 0) | (c > L ? 2 : 0) | (d > L ? 1 : 0);
            const segs = CASES[idx];
            if (!segs.length) continue;
            const x = i * CELL;
            const y = j * CELL;
            const pt = (e: number): [number, number] => {
              if (e === 0) return [x + ((L - a) / (b - a)) * CELL, y];
              if (e === 1) return [x + CELL, y + ((L - b) / (c - b)) * CELL];
              if (e === 2) return [x + ((L - d) / (c - d)) * CELL, y + CELL];
              return [x, y + ((L - a) / (d - a)) * CELL];
            };
            for (const [e1, e2] of segs) {
              const p1 = pt(e1);
              const p2 = pt(e2);
              ctx!.moveTo(p1[0], p1[1]);
              ctx!.lineTo(p2[0], p2[1]);
            }
          }
        }
      }
      ctx!.stroke();
    }

    const resize = () => {
      const r = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = r.width;
      h = r.height;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      cols = Math.ceil(w / CELL);
      rows = Math.ceil(h / CELL);
      field = new Float32Array((cols + 1) * (rows + 1));
      draw(performance.now());
    };
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    resize();

    let raf = 0;
    let last = 0;
    let visible = true;
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
    });
    io.observe(canvas);
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (!visible || document.hidden || now - last < 90) return;
      last = now;
      draw(now);
    };
    if (!reduce) raf = requestAnimationFrame(loop);

    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
    };
  }, []);

  return <canvas ref={ref} className={className} aria-hidden="true" />;
}
