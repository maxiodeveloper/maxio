"use client";

import { useEffect, useRef, useState } from "react";
import { CircuitTraces } from "./Ornaments";

/** Bar fill whose heat gradient stays anchored to the full track, so a low bar stays cold. */
export function Bar({ value, tall }: { value: number; tall?: boolean }) {
  const v = Math.min(1, Math.max(0, value));
  return (
    <div className={tall ? "bar bar-tall" : "bar"}>
      <i style={{ width: `${v * 100}%`, ["--bar-span" as string]: `${100 / Math.max(v, 0.01)}%` }} />
    </div>
  );
}

type Line = [cls: "" | "dim" | "warn", text: string];
type Example = { ask: string; lines: Line[]; picture?: boolean };

/** Example output only: what the one input does with four different things. */
const EXAMPLES: Example[] = [
  {
    ask: "read this chart",
    lines: [
      ["", "Chart: SOLUSDT, 4h. Range 140 to 190."],
      ["", "Trend: downtrend after a strong peak."],
      ["", "Pattern: double top near 190, neckline at 169."],
      ["dim", "Not financial advice. maxio describes the chart."],
    ],
  },
  {
    ask: "/image a red fox in the snow",
    picture: true,
    lines: [["dim", "Painted on this PC in 22 seconds."]],
  },
  {
    ask: "0x52e1b7c04a9d…9c4b",
    lines: [
      ["", "Ethereum: 1 permission to look at, 14 fine."],
      ["warn", "HIGH · USDT → a personal wallet"],
      ["", "Real apps use contracts. This is how drainers work."],
      ["dim", "Read-only. maxio never asks for your keys."],
    ],
  },
  {
    ask: "why does local AI keep my data private?",
    lines: [
      ["", "Because the model runs on your graphics card. Your question never leaves this PC, so there is no server that could keep it."],
      ["dim", "52 tokens a second · offline"],
    ],
  },
];

function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

function Check() {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M4 10.5l4 4 8-9" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

const RAMP = ["#fff4d4", "#ffd25a", "#f7801e", "#e2445c", "#8a2a8c", "#4d33a0"];

/** The light core, drawn as points on a turning sphere that beats like a heart. */
function Core() {
  const ref = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!canvas || !ctx) return;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    const size = 190;
    canvas.width = canvas.height = size * dpr;
    let seed = 7;
    const rnd = () => ((seed = (seed * 1664525 + 1013904223) % 4294967296) / 4294967296);
    const points: Array<[number, number, number, number]> = [];
    for (let f = 0; f < 150; f++) {
      const u = rnd() * 2 - 1;
      const a = rnd() * Math.PI * 2;
      const s = Math.sqrt(1 - u * u);
      const far = 0.62 + rnd() * 0.38;
      for (let k = 0; k < 6; k++) {
        const r = 0.36 + (far - 0.36) * (k / 5);
        points.push([s * Math.cos(a) * r, u * r, s * Math.sin(a) * r, (r - 0.36) / 0.64]);
      }
    }
    const beat = (t: number) => {
      const x = (t % 1.35) / 1.35;
      const g = (c: number, w: number) => Math.exp(-(((x - c) / w) ** 2));
      return Math.min(1, g(0.08, 0.045) + 0.62 * g(0.26, 0.055));
    };
    let frame = 0;
    const draw = (now: number) => {
      const t = now / 1000;
      const b = beat(t);
      const ay = t * 0.22;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      ctx.clearRect(0, 0, size, size);
      ctx.globalCompositeOperation = "lighter";
      for (const [px, py, pz, k] of points) {
        const grow = 1 + b * 0.1 * (1 - k * 0.6);
        const x = (px * Math.cos(ay) + pz * Math.sin(ay)) * grow;
        const z = (-px * Math.sin(ay) + pz * Math.cos(ay)) * grow;
        const y = py * grow * 0.92 - z * 0.38;
        const depth = 0.45 + 0.55 * ((z + 1) / 2);
        ctx.globalAlpha = depth * (0.55 + 0.35 * b) * (1 - 0.45 * k);
        ctx.fillStyle = RAMP[Math.min(5, Math.floor(k * 5.99))];
        ctx.beginPath();
        ctx.arc(size / 2 + x * 84, size / 2 + y * 84, 1.1 + (1 - k) * 0.9, 0, Math.PI * 2);
        ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
      ctx.globalAlpha = 1;
      ctx.fillStyle = "#05070b";
      ctx.beginPath();
      ctx.arc(size / 2, size / 2, 27 * (1 + b * 0.05), 0, Math.PI * 2);
      ctx.fill();
      ctx.strokeStyle = `rgba(255, 238, 205, ${0.55 + 0.4 * b})`;
      ctx.lineWidth = 2;
      ctx.stroke();
      if (!prefersReducedMotion()) frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(frame);
  }, []);
  return <canvas ref={ref} className="pet-core" aria-hidden="true" />;
}

export function Hero() {
  const [index, setIndex] = useState(0);
  const [ask, setAsk] = useState("");
  const [shown, setShown] = useState(0);

  // Type each example into the one input, then let its answer appear line by line.
  useEffect(() => {
    if (prefersReducedMotion()) {
      setAsk(EXAMPLES[0].ask);
      setShown(EXAMPLES[0].lines.length);
      return;
    }
    let cancelled = false;
    const wait = (ms: number) => new Promise<void>((done) => window.setTimeout(done, ms));
    (async () => {
      await wait(700);
      for (let i = 0; !cancelled; i = (i + 1) % EXAMPLES.length) {
        const example = EXAMPLES[i];
        setIndex(i);
        setShown(0);
        for (let c = 0; c <= example.ask.length && !cancelled; c++) {
          setAsk(example.ask.slice(0, c));
          await wait(42);
        }
        await wait(550);
        for (let line = 1; line <= example.lines.length && !cancelled; line++) {
          setShown(line);
          await wait(480);
        }
        await wait(3400);
        setAsk("");
        setShown(0);
        await wait(450);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const example = EXAMPLES[index];
  const answered = shown > 0;

  return (
    <section className="hero" id="top" data-power="on">
      <CircuitTraces className="hero-traces" />
      <div className="container hero-grid">
        <div className="hero-copy">
          <span className="badge">
            <i aria-hidden="true" />
            Alpha for Windows, out now
          </span>
          <h1 className="hero-title">
            You bought a supercomputer. <span>You use it to draw candles.</span>
          </h1>
          <p className="hero-lede">
            maxio is a small core of light that lives on your desktop and puts your graphics card to work: a private
            AI, a trading desk, a creative studio and a wallet guard, behind one input. Nothing is sent to a cloud.
          </p>
          <div className="hero-actions">
            <a className="btn btn-primary" href="/download/">
              Download for Windows
            </a>
            <a className="btn btn-outline" href="#how">
              See how it works
            </a>
          </div>
          <ul className="hero-trust">
            <li>
              <Check /> Runs offline
            </li>
            <li>
              <Check /> No subscription
            </li>
            <li>
              <Check /> AMD and NVIDIA
            </li>
          </ul>
        </div>

        <div className="pet-stage" aria-label="Demo: maxio on a desktop, answering what is typed into its one input">
          <div className="pet-label">
            <span>Your desktop · Ctrl + Space calls maxio</span>
            <span>Example output</span>
          </div>
          <div className="pet-body">
            <Core />
            <div className="pet-answer" aria-live="polite">
              {answered && example.picture && (
                // eslint-disable-next-line @next/next/no-img-element
                <img src="/fox.jpg" width={170} height={170} alt="A red fox in the snow, painted by maxio" />
              )}
              {example.lines.slice(0, shown).map(([cls, text]) => (
                <p key={text} className={cls || undefined}>
                  {text}
                </p>
              ))}
            </div>
          </div>
          <div className="pet-ask">
            {ask ? (
              <>
                {ask}
                {!answered && <span className="caret" />}
              </>
            ) : (
              <span className="ph">Ask, paste or drop anything</span>
            )}
          </div>
          <div className="pet-hint">One input for everything · / for commands · F2 to speak</div>
        </div>
      </div>
    </section>
  );
}
