"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import { heatAt } from "../../brand/tokens";
import { Bar } from "./Hero";

interface Tier {
  gb: number;
  label: string;
  level: string;
  fit: number;
  text: string;
}

const TIERS: Tier[] = [
  { gb: 6, label: "6 GB", level: "Basics", fit: 0.35, text: "PC Score, a smaller chat model and the trading desk. Painting pictures needs 8 GB. Not tested on a 6 GB card yet." },
  { gb: 8, label: "8 GB", level: "Everything in the alpha", fit: 0.55, text: "An 8B chat model, chart reading, transcripts, pictures and video upscaling. This is the size maxio is tested on." },
  { gb: 12, label: "12 GB", level: "Roomier", fit: 0.7, text: "More room for big documents and faster pictures. Expected, not tested yet." },
  { gb: 16, label: "16 GB", level: "Creator", fit: 0.85, text: "Room for larger models and heavier creative jobs later. Expected, not tested yet." },
  { gb: 24, label: "24 GB+", level: "Maxed out", fit: 1, text: "Large models and several apps at once, later. Expected, not tested yet." },
];

/** "Will my rig run it?" picker, compact enough to sit in a card. */
export function VramPicker() {
  const [index, setIndex] = useState(1);
  const buttons = useRef<Array<HTMLButtonElement | null>>([]);
  const tier = TIERS[index];

  function onKey(e: KeyboardEvent<HTMLButtonElement>, i: number) {
    const d = e.key === "ArrowRight" || e.key === "ArrowDown" ? 1 : e.key === "ArrowLeft" || e.key === "ArrowUp" ? -1 : 0;
    if (!d) return;
    e.preventDefault();
    const next = (i + d + TIERS.length) % TIERS.length;
    setIndex(next);
    buttons.current[next]?.focus();
  }

  return (
    <div className="vram">
      <div className="vram-picker" role="radiogroup" aria-label="Graphics card memory">
        {TIERS.map((t, i) => (
          <button
            key={t.gb}
            ref={(el) => {
              buttons.current[i] = el;
            }}
            type="button"
            role="radio"
            aria-checked={i === index}
            tabIndex={i === index ? 0 : -1}
            onClick={() => setIndex(i)}
            onKeyDown={(e) => onKey(e, i)}
          >
            {t.label}
          </button>
        ))}
      </div>
      <div className="fit" aria-live="polite">
        <div className="fit-head">
          <span className="fit-label">{tier.label}</span>
          <span className="fit-level" style={{ color: heatAt(0.3 + tier.fit * 0.45) }}>
            {tier.level}
          </span>
        </div>
        <Bar value={tier.fit} tall />
        <p className="fit-text">{tier.text}</p>
      </div>
    </div>
  );
}
