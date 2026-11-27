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
  { gb: 6, label: "6 GB", level: "Basics", fit: 0.35, text: "Small 3 to 4B models. News and sentiment run well; chart reading is a bit slower." },
  { gb: 8, label: "8 GB", level: "Everything in v1", fit: 0.55, text: "7 to 8B models, compressed to 4-bit. News, sentiment and chart reads all run on the card." },
  { gb: 12, label: "12 GB", level: "Roomier", fit: 0.7, text: "Same models with a longer memory, so a full day of headlines fits in one pass." },
  { gb: 16, label: "16 GB", level: "Sharper", fit: 0.85, text: "12 to 14B models. Noticeably sharper chart reads and better reasoning about news." },
  { gb: 24, label: "24 GB+", level: "Maxed out", fit: 1, text: "Larger models and long context, with room to run several jobs at once." },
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
