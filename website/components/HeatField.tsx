"use client";

import { useEffect, useRef } from "react";

/**
 * Full-page animated background that looks like a thermal camera feed.
 * Slow-moving heat blobs plus one that follows the cursor. The whole field
 * runs cooler while the rig is idle and heats up when the hero's power button
 * fires the "maxio:power" event.
 */

// Ironbow ramp, starting from the page's cold void so low heat disappears.
const STOPS: Array<[number, string]> = [
  [0, "#0b1018"],
  [0.2, "#16163a"],
  [0.4, "#4a1f6e"],
  [0.56, "#a8305f"],
  [0.7, "#e2552f"],
  [0.84, "#f9a23a"],
  [0.94, "#ffd25a"],
  [1, "#fff4d4"],
];

function buildLut(): Uint8ClampedArray {
  const rgb = STOPS.map(([t, h]) => {
    const n = parseInt(h.slice(1), 16);
    return [t, (n >> 16) & 255, (n >> 8) & 255, n & 255] as const;
  });
  const lut = new Uint8ClampedArray(256 * 3);
  for (let i = 0; i < 256; i++) {
    const t = i / 255;
    let k = 0;
    while (k < rgb.length - 2 && t > rgb[k + 1][0]) k++;
    const a = rgb[k];
    const b = rgb[k + 1];
    const f = Math.min(1, Math.max(0, (t - a[0]) / (b[0] - a[0])));
    lut[i * 3] = a[1] + (b[1] - a[1]) * f;
    lut[i * 3 + 1] = a[2] + (b[2] - a[2]) * f;
    lut[i * 3 + 2] = a[3] + (b[3] - a[3]) * f;
  }
  return lut;
}

type Blob = { cx: number; cy: number; ax: number; ay: number; fx: number; fy: number; ph: number; r: number };

// Lissajous paths keep the motion organic and smooth.
const BLOBS: Blob[] = [
  { cx: 0.78, cy: 0.22, ax: 0.14, ay: 0.12, fx: 0.11, fy: 0.07, ph: 0, r: 0.2 },
  { cx: 0.92, cy: 0.62, ax: 0.08, ay: 0.2, fx: 0.06, fy: 0.09, ph: 1.7, r: 0.17 },
  { cx: 0.12, cy: 0.85, ax: 0.12, ay: 0.08, fx: 0.08, fy: 0.05, ph: 3.1, r: 0.16 },
  { cx: 0.5, cy: 1.05, ax: 0.3, ay: 0.06, fx: 0.04, fy: 0.1, ph: 4.2, r: 0.18 },
  { cx: 0.05, cy: 0.12, ax: 0.06, ay: 0.1, fx: 0.09, fy: 0.06, ph: 5.3, r: 0.12 },
  { cx: 0.6, cy: 0.5, ax: 0.22, ay: 0.25, fx: 0.05, fy: 0.04, ph: 2.4, r: 0.1 },
];

/** `contained` sizes the field to its positioned parent instead of the whole window. */
export function HeatField({ contained = false }: { contained?: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const small = document.createElement("canvas");
    const sctx = small.getContext("2d");
    if (!ctx || !sctx) return;

    const lut = buildLut();
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let W = 0;
    let H = 0;
    let aspect = 1;
    let img = sctx.createImageData(1, 1);

    const resize = () => {
      aspect = window.innerWidth / Math.max(1, window.innerHeight);
      W = 128;
      H = Math.max(56, Math.min(240, Math.round(W / aspect)));
      small.width = W;
      small.height = H;
      img = sctx.createImageData(W, H);
      canvas.width = Math.round(window.innerWidth / 2);
      canvas.height = Math.round(window.innerHeight / 2);
    };
    resize();

    let intensity = 0.62;
    let target = 0.62;
    const pointer = { x: 0.7, y: 0.4, tx: 0.7, ty: 0.4, heat: 0, theat: 0 };
    let scroll = 0;

    function draw(now: number) {
      const t = now / 1000;
      intensity += (target - intensity) * (reduce ? 1 : 0.03);
      pointer.x += (pointer.tx - pointer.x) * 0.08;
      pointer.y += (pointer.ty - pointer.y) * 0.08;
      pointer.heat += (pointer.theat - pointer.heat) * 0.04;

      const pos = BLOBS.map((b) => ({
        x: b.cx + Math.sin(t * b.fx * 6.28 + b.ph) * b.ax,
        // Blobs drift up a little as the page scrolls, so the field feels deep.
        y: b.cy + Math.cos(t * b.fy * 6.28 + b.ph) * b.ay - Math.min(0.35, scroll * 0.12),
        r2: b.r * b.r,
      }));
      const pr2 = 0.11 * 0.11 * pointer.heat;
      const data = img.data;
      let p = 0;
      for (let y = 0; y < H; y++) {
        const ny = y / H;
        for (let x = 0; x < W; x++) {
          const nx = x / W;
          let f = 0;
          for (let i = 0; i < pos.length; i++) {
            const dx = (nx - pos[i].x) * aspect;
            const dy = ny - pos[i].y;
            f += pos[i].r2 / (dx * dx + dy * dy + pos[i].r2 * 0.5);
          }
          if (pr2 > 0) {
            const dx = (nx - pointer.x) * aspect;
            const dy = ny - pointer.y;
            f += pr2 / (dx * dx + dy * dy + pr2 * 0.4);
          }
          let v = 1 - Math.exp(-0.9 * f);
          v = Math.pow(v, 1.7) * intensity;
          const li = Math.min(255, (v * 255) | 0) * 3;
          data[p++] = lut[li];
          data[p++] = lut[li + 1];
          data[p++] = lut[li + 2];
          data[p++] = 255;
        }
      }
      sctx!.putImageData(img, 0, 0);
      ctx!.imageSmoothingEnabled = true;
      ctx!.imageSmoothingQuality = "high";
      ctx!.drawImage(small, 0, 0, canvas!.width, canvas!.height);
    }

    const onPower = (e: Event) => {
      target = (e as CustomEvent<boolean>).detail ? 1 : 0.62;
      if (reduce) draw(0);
    };
    const onMove = (e: PointerEvent) => {
      pointer.tx = e.clientX / window.innerWidth;
      pointer.ty = e.clientY / window.innerHeight;
      pointer.theat = 1;
    };
    const onLeave = () => {
      pointer.theat = 0;
    };
    const onScroll = () => {
      scroll = window.scrollY / Math.max(1, window.innerHeight);
    };
    const onResize = () => {
      resize();
      if (reduce) draw(0);
    };

    let raf = 0;
    let last = 0;
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (document.hidden || now - last < 33) return;
      last = now;
      draw(now);
    };

    window.addEventListener("maxio:power", onPower);
    window.addEventListener("resize", onResize);
    if (reduce) {
      draw(0);
    } else {
      window.addEventListener("scroll", onScroll, { passive: true });
      window.addEventListener("pointermove", onMove, { passive: true });
      document.documentElement.addEventListener("pointerleave", onLeave);
      raf = requestAnimationFrame(loop);
    }
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("maxio:power", onPower);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
    };
  }, []);

  return (
    <div className={contained ? "heat-bg is-contained" : "heat-bg"} aria-hidden="true">
      <canvas ref={ref} className="heat-field" />
      <div className="heat-grain" />
    </div>
  );
}
