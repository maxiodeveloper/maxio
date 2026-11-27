"use client";

import { useEffect } from "react";
import Lenis from "lenis";

const clamp = (v: number) => Math.min(1, Math.max(0, v));

/**
 * Smooth scrolling plus two scroll hooks used by the CSS:
 * - [data-progress] elements get a --p custom property from 0 to 1.
 *   "enter" (default): 0 when the element's top reaches the bottom of the
 *   viewport, 1 when it has risen three quarters of the way up.
 *   "through": 0 when it enters, 1 when it has fully left at the top.
 * - [data-tone] blocks set data-current on their [data-tone-host] parent
 *   when they cross the middle of the viewport, so the host can fade its
 *   background colour.
 */
export function SmoothScroll() {
  useEffect(() => {
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const lenis = reduce ? null : new Lenis({ lerp: 0.1, anchors: { offset: -72 } });

    let progress = Array.from(document.querySelectorAll<HTMLElement>("[data-progress]"));
    let tones = Array.from(document.querySelectorAll<HTMLElement>("[data-tone]"));

    const update = () => {
      const vh = window.innerHeight;
      for (const el of progress) {
        const r = el.getBoundingClientRect();
        const p = el.dataset.progress === "through" ? (vh - r.top) / (vh + r.height) : (vh - r.top) / (vh * 0.75);
        el.style.setProperty("--p", clamp(p).toFixed(4));
      }
      for (const t of tones) {
        const r = t.getBoundingClientRect();
        if (r.top < vh * 0.55 && r.bottom > vh * 0.45) {
          const host = t.closest<HTMLElement>("[data-tone-host]");
          const tone = t.dataset.tone;
          if (host && tone && host.dataset.current !== tone) host.dataset.current = tone;
        }
      }
    };

    let raf = 0;
    const loop = (time: number) => {
      lenis?.raf(time);
      update();
      raf = requestAnimationFrame(loop);
    };
    raf = requestAnimationFrame(loop);

    const onResize = () => {
      progress = Array.from(document.querySelectorAll<HTMLElement>("[data-progress]"));
      tones = Array.from(document.querySelectorAll<HTMLElement>("[data-tone]"));
    };
    window.addEventListener("resize", onResize);
    // The preloader has finished its CSS animation by now; take it out of the page.
    const dropPreloader = window.setTimeout(() => document.querySelector(".preloader")?.remove(), 2400);
    return () => {
      window.clearTimeout(dropPreloader);
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", onResize);
      lenis?.destroy();
    };
  }, []);

  return null;
}
