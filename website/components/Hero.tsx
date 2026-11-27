"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { heatAt } from "../../brand/tokens";
import { HeatTerrain } from "./HeatTerrain";
import { Token } from "./Token";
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
  ["", ""],
  ["", "Chart read, BTC 4h (your screenshot):"],
  ["", "Holding above the prior range high. The read flips if price closes back inside the range."],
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

const SIDEBAR = ["Brief", "Charts", "Sentiment", "Rig"];

export function Hero() {
  const [on, setOn] = useState(false);
  const [load, setLoad] = useState<Load>(IDLE);
  const [lines, setLines] = useState<Line[]>([]);
  const [partial, setPartial] = useState<string | null>(null);

  const loadRef = useRef<Load>(IDLE);
  const onRef = useRef(false);
  const frame = useRef(0);
  const jitter = useRef<number | undefined>(undefined);
  const typing = useRef<number | undefined>(undefined);

  const animateTo = useCallback((target: Load, ms: number) => {
    cancelAnimationFrame(frame.current);
    window.clearTimeout(jitter.current);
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
      if (t < 1) {
        frame.current = requestAnimationFrame(step);
      } else if (onRef.current) {
        jitter.current = window.setTimeout(() => {
          animateTo({ gpu: ON.gpu + (Math.random() - 0.5) * 8, vram: ON.vram + (Math.random() - 0.5) * 0.2 }, 500);
        }, 600);
      }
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
      typing.current = window.setTimeout(tick, char === 0 ? 120 : 16);
    };
    typing.current = window.setTimeout(tick, 500);
  }, []);

  const setPower = useCallback(
    (next: boolean) => {
      onRef.current = next;
      setOn(next);
      // Lets the heat terrain warm up with the rig.
      window.dispatchEvent(new CustomEvent("maxio:power", { detail: next }));
      animateTo(next ? ON : IDLE, next ? 1400 : 800);
      if (next) typeBrief();
      else {
        window.clearTimeout(typing.current);
        setLines([]);
        setPartial(null);
      }
    },
    [animateTo, typeBrief],
  );

  // The rig wakes itself once the preloader has cleared.
  useEffect(() => {
    const t = window.setTimeout(() => {
      if (!onRef.current) setPower(true);
    }, prefersReducedMotion() ? 0 : 2400);
    return () => {
      window.clearTimeout(t);
      window.clearTimeout(typing.current);
      window.clearTimeout(jitter.current);
      cancelAnimationFrame(frame.current);
    };
  }, [setPower]);

  const g = Math.min(100, Math.max(0, load.gpu)) / 100;
  const showIdleText = !on && lines.length === 0 && partial === null;

  return (
    <section className="hero" id="top" data-power={on ? "on" : "off"} data-progress="through">
      <HeatTerrain className="hero-terrain" />

      <Token variant="heat" size={118} className="tk tk-1" />
      <Token variant="graphite" size={86} className="tk tk-2" />
      <Token variant="pearl" size={64} className="tk tk-3" />
      <Token variant="heat" size={54} className="tk tk-4" />
      <Token variant="graphite" size={104} className="tk tk-5" />

      <div className="hero-copy inner">
        <h1 className="hook">
          You bought a <span className="hl">supercomputer</span>.
          <span className="hook-b">You use it to draw candles.</span>
        </h1>
        <p className="lede">maxio turns your trading rig into a private AI analyst that runs on your own GPU.</p>
        <div className="actions">
          <a className="btn-tag" href="#waitlist">
            Join the waitlist
          </a>
          <a className="btn-tag btn-tag-ghost" href="#how">
            See how it works
          </a>
        </div>
      </div>

      <div className="device-wrap inner" data-progress="enter">
        <div className="device" aria-label="Demo of the maxio app running on a trading PC">
          <div className="device-bar">
            <Wordmark className="device-logo" />
            <span className="device-title">Morning brief</span>
            <span className="device-controls" aria-hidden="true">
              <i />
              <i />
              <i />
            </span>
          </div>
          <div className="device-body">
            <nav className="device-side" aria-hidden="true">
              {SIDEBAR.map((s, i) => (
                <span key={s} className={i === 0 ? "is-active" : undefined}>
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
    </section>
  );
}
