"use client";

import { useEffect, useRef } from "react";
import { heatAt } from "../../brand/tokens";

/**
 * A field of dots drawn in perspective, like a GPU heat map seen from above.
 * Hotter ridges glow up the heat ramp; the ridge follows the cursor and the
 * whole terrain heats up when the rig is powered on ("maxio:power" event).
 */
export function HeatTerrain({ className }: { className?: string }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;

    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const lut = Array.from({ length: 64 }, (_, i) => heatAt(i / 63));
    const COLS = 120;
    const ROWS = 48;
    let w = 0;
    let h = 0;

    let heat = 0.35;
    let target = 0.35;
    const pointer = { x: 0, tx: 0, on: 0, ton: 0 };

    function draw(now: number) {
      const t = now / 1000;
      heat += (target - heat) * (reduce ? 1 : 0.035);
      pointer.x += (pointer.tx - pointer.x) * 0.06;
      pointer.on += (pointer.ton - pointer.on) * 0.05;

      ctx!.clearRect(0, 0, w, h);
      const horizon = h * 0.16;
      const fovY = h * 1.0;
      const fovX = w * 0.34;
      const camH = 0.82;

      for (let j = ROWS - 1; j >= 0; j--) {
        const z = 1 + (j / (ROWS - 1)) * 5.5;
        const depthAlpha = Math.min(1, 1.3 - z / 6.5);
        for (let i = 0; i < COLS; i++) {
          const x = ((i / (COLS - 1)) * 2 - 1) * 3.4;
          let y =
            Math.sin(x * 1.2 + t * 0.5) * 0.1 +
            Math.sin(z * 1.05 - t * 0.7 + x * 0.35) * 0.14 +
            Math.sin((x + z) * 2.2 + t * 1.1) * 0.04;
          const ridge = Math.exp(-(x * x) / 1.8 - ((z - 3.2) * (z - 3.2)) / 3.2);
          y += ridge * (0.18 + 0.32 * heat);
          const d = x - pointer.x * 2.6;
          y += pointer.on * 0.22 * Math.exp(-d * d * 1.6 - (z - 2.2) * (z - 2.2) * 0.5);

          const sx = w / 2 + (x * fovX) / z;
          const sy = horizon + ((camH - y) * fovY) / z;
          if (sx < -4 || sx > w + 4 || sy > h + 4 || sy < -4) continue;

          const level = Math.min(1, Math.max(0, (y + 0.35) / 0.9)) * (0.55 + heat * 0.45);
          ctx!.globalAlpha = Math.min(1, depthAlpha * 1.15);
          ctx!.fillStyle = lut[Math.min(63, (level * 63) | 0)];
          const s = 3.2 / z + 0.7;
          ctx!.fillRect(sx, sy, s, s);
        }
      }
      ctx!.globalAlpha = 1;
    }

    const resize = () => {
      const r = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = r.width;
      h = r.height;
      canvas.width = Math.round(w * dpr);
      canvas.height = Math.round(h * dpr);
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      if (reduce) draw(0);
    };
    const ro = new ResizeObserver(resize);
    ro.observe(canvas);
    resize();

    const onPower = (e: Event) => {
      target = (e as CustomEvent<boolean>).detail ? 1 : 0.35;
      if (reduce) draw(0);
    };
    const onMove = (e: PointerEvent) => {
      pointer.tx = (e.clientX / window.innerWidth) * 2 - 1;
      pointer.ton = 1;
    };

    let raf = 0;
    let last = 0;
    let visible = true;
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
    });
    io.observe(canvas);
    const loop = (now: number) => {
      raf = requestAnimationFrame(loop);
      if (!visible || document.hidden || now - last < 30) return;
      last = now;
      draw(now);
    };

    window.addEventListener("maxio:power", onPower);
    if (!reduce) {
      window.addEventListener("pointermove", onMove, { passive: true });
      raf = requestAnimationFrame(loop);
    }
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      io.disconnect();
      window.removeEventListener("maxio:power", onPower);
      window.removeEventListener("pointermove", onMove);
    };
  }, []);

  return <canvas ref={ref} className={className} aria-hidden="true" />;
}
