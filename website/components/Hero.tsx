"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { heatAt } from "../../brand/tokens";
import { CircuitTraces } from "./Ornaments";
import { X_URL, XLogo } from "./SiteFooter";
import { PowerMark, Wordmark } from "./Wordmark";

type Load = { gpu: number; vram: number };
type Line = [cls: "" | "dim" | "up" | "down", text: string];

const IDLE: Load = { gpu: 4, vram: 0.6 };
const ON: Load = { gpu: 94, vram: 6.8 };
const VRAM_TOTAL = 8;

/** Example output only. */
const BRIEF: Line[] = [
  ["dim", "Local model loaded on GPU · offline"],
  ["", ""],
  ["", "News digest, 3 of 44 headlines matter:"],
  ["", "1. Spot ETF inflows for a third day; desks read it as steady demand."],
  ["", "2. Mid-cap L1 token unlock this week; watch added supply."],
  ["", "3. Funding rates back to neutral on majors after the weekend."],
  ["", ""],
  ["", "Sentiment"],
  ["up", "BTC 62/100  ▲ from 48"],
  ["down", "ETH 44/100  ▼ from 51"],
];

function prefersReducedMotion(): boolean {
  return typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
}

/** Bar fill whose heat gradient stays anchored to the full track, so a low bar stays cold. */
export function Bar({ value, tall }: { value: number; tall?: boolean }) {
  const v = Math.min(1, Math.max(0, value));
  return (
    <div className={tall ? "bar bar-tall" : "bar"}>
      <i style={{ width: `${v * 100}%`, ["--bar-span" as string]: `${100 / Math.max(v, 0.01)}%` }} />
    </div>
  );
}

const SIDEBAR = ["PC Score", "Private AI", "Studio", "Trading desk", "Earn"];
const ACTIVE_APP = 3;

function Check() {
  return (
    <svg viewBox="0 0 20 20" aria-hidden="true">
      <path d="M4 10.5l4 4 8-9" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Hero() {
  const [on, setOn] = useState(false);
  const [load, setLoad] = useState<Load>(IDLE);
  const [lines, setLines] = useState<Line[]>([]);
  const [partial, setPartial] = useState<string | null>(null);

  const loadRef = useRef<Load>(IDLE);
  const onRef = useRef(false);
  const frame = useRef(0);
  const typing = useRef<number | undefined>(undefined);

  const animateTo = useCallback((target: Load, ms: number) => {
    cancelAnimationFrame(frame.current);
    if (prefersReducedMotion()) {
      loadRef.current = target;
      setLoad(target);
      return;
    }
    const from = { ...loadRef.current };
    const start = performance.now();
    const step = (now: number) => {
      const t = Math.min(1, (now - start) / ms);
      const e = 1 - Math.pow(1 - t, 3);
      const next = {
        gpu: from.gpu + (target.gpu - from.gpu) * e,
        vram: from.vram + (target.vram - from.vram) * e,
      };
      loadRef.current = next;
      setLoad(next);
      if (t < 1) frame.current = requestAnimationFrame(step);
    };
    frame.current = requestAnimationFrame(step);
  }, []);

  const typeBrief = useCallback(() => {
    window.clearTimeout(typing.current);
    if (prefersReducedMotion()) {
      setLines(BRIEF);
      setPartial(null);
      return;
    }
    let line = 0;
    let char = 0;
    setLines([]);
    setPartial("");
    const tick = () => {
      if (!onRef.current) return;
      if (line >= BRIEF.length) {
        setLines(BRIEF);
        setPartial(null);
        return;
      }
      const text = BRIEF[line][1];
      char += 3;
      if (char >= text.length) {
        line += 1;
        char = 0;
        setLines(BRIEF.slice(0, line));
        setPartial("");
      } else {
        setPartial(text.slice(0, char));
      }
      typing.current = window.setTimeout(tick, char === 0 ? 110 : 14);
    };
    typing.current = window.setTimeout(tick, 400);
  }, []);

  const setPower = useCallback(
    (next: boolean) => {
      onRef.current = next;
      setOn(next);
      animateTo(next ? ON : IDLE, next ? 1200 : 700);
      if (next) typeBrief();
      else {
        window.clearTimeout(typing.current);
        setLines([]);
        setPartial(null);
      }
    },
    [animateTo, typeBrief],
  );

  // Show the product working shortly after the page opens.
  useEffect(() => {
    const t = window.setTimeout(() => {
      if (!onRef.current) setPower(true);
    }, prefersReducedMotion() ? 0 : 700);
    return () => {
      window.clearTimeout(t);
      window.clearTimeout(typing.current);
      cancelAnimationFrame(frame.current);
    };
  }, [setPower]);

  const g = Math.min(100, Math.max(0, load.gpu)) / 100;
  const showIdleText = !on && lines.length === 0 && partial === null;

  return (
    <section className="hero" id="top" data-power={on ? "on" : "off"}>
      <CircuitTraces className="hero-traces" />
      <div className="container hero-grid">
        <div className="hero-copy">
          <span className="badge">
            <i aria-hidden="true" />
            Early access for Windows
          </span>
          <h1 className="hero-title">
            You bought a supercomputer. <span>You use it to draw candles.</span>
          </h1>
          <p className="hero-lede">
            maxio unlocks what your PC can really do: a private AI, a creative studio, a trading desk and on-chain
            tools, all running on your own graphics card. And when you step away, your rig earns for you.
          </p>
          <div className="hero-actions">
            <a className="btn btn-primary" href={X_URL} target="_blank" rel="noopener noreferrer">
              <XLogo /> Follow on X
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

        <div className="product-frame">
          <div className="device" aria-label="Demo of the maxio app">
            <div className="device-bar">
              <Wordmark className="device-logo" />
              <span className="device-title">Trading desk · Morning brief</span>
              <span className="device-controls" aria-hidden="true">
                <i />
                <i />
                <i />
              </span>
            </div>
            <div className="device-body">
              <nav className="device-side" aria-hidden="true">
                {SIDEBAR.map((s, i) => (
                  <span key={s} className={i === ACTIVE_APP ? "is-active" : undefined}>
                    {s}
                  </span>
                ))}
              </nav>
              <div className="device-main">
                <div className="rig-head">
                  <button
                    className="power"
                    type="button"
                    aria-pressed={on}
                    aria-label={on ? "Turn maxio off" : "Turn maxio on"}
                    onClick={() => setPower(!on)}
                  >
                    <PowerMark />
                  </button>
                  <div className="rig-status">
                    <span className="rig-title">{on ? "maxio running" : "Rig idle"}</span>
                    <span className="rig-sub">Example rig · Radeon RX 6650 XT · 8 GB</span>
                  </div>
                </div>

                <dl className="meters">
                  <div className="meter">
                    <dt>GPU load</dt>
                    <dd style={{ color: g > 0.15 ? heatAt(0.45 + g * 0.45) : undefined }}>{Math.round(g * 100)}%</dd>
                    <Bar value={g} />
                  </div>
                  <div className="meter">
                    <dt>VRAM</dt>
                    <dd>{load.vram.toFixed(1)} / 8.0 GB</dd>
                    <Bar value={load.vram / VRAM_TOTAL} />
                  </div>
                </dl>

                <div className="console" aria-live="polite">
                  <div className="console-head">
                    <span>Today, 07:30</span>
                    <span>Example output</span>
                  </div>
                  <pre>
                    {showIdleText
                      ? "Press the power button to wake your rig."
                      : lines.map(([cls, text], i) => (
                          <span key={i}>
                            <span className={cls || undefined}>{text}</span>
                            {i < lines.length - 1 || partial !== null ? "\n" : null}
                          </span>
                        ))}
                    {partial !== null && (
                      <>
                        {partial}
                        <span className="caret" />
                      </>
                    )}
                  </pre>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  );
}
