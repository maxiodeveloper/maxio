import type { ReactNode } from "react";

/*
 * Static ornaments drawn from the hardware maxio runs on:
 * circuit-board traces, heatsink fins that double as candlesticks,
 * and icons framed like a chip package.
 */

/** PCB traces with 45° bends and vias. Decorative, placed behind content. */
export function CircuitTraces({ className = "" }: { className?: string }) {
  const quiet = [
    "M0 70 H220 L260 110 H520",
    "M0 150 H140 L190 200 H420 L460 160 H640",
    "M80 0 V60 L120 100 V260",
    "M0 300 H300 L340 340 H600",
    "M560 0 V80 L520 120 V230 L560 270 V420",
    "M640 60 H520 L480 20 H360",
  ];
  const vias: Array<[number, number]> = [
    [520, 110], [640, 160], [120, 260], [600, 340], [560, 420], [360, 20], [420, 200],
  ];
  return (
    <svg className={`traces ${className}`} viewBox="0 0 640 440" fill="none" aria-hidden="true">
      <defs>
        <linearGradient id="trace-heat" x1="0" y1="0" x2="640" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#8a2a8c" stopOpacity="0" />
          <stop offset="0.5" stopColor="#e2445c" />
          <stop offset="1" stopColor="#f7801e" />
        </linearGradient>
      </defs>
      {quiet.map((d) => (
        <path key={d} d={d} className="trace" />
      ))}
      <path d="M0 230 H180 L220 190 H400 L440 230 H640" stroke="url(#trace-heat)" strokeWidth="2" />
      {vias.map(([x, y]) => (
        <g key={`${x}-${y}`}>
          <circle cx={x} cy={y} r="6" className="via" />
          <circle cx={x} cy={y} r="2" className="via-core" />
        </g>
      ))}
    </svg>
  );
}

// Fin heights: read as a heatsink fin stack and as a run of candles.
const FINS = [
  28, 34, 30, 42, 38, 46, 40, 52, 48, 44, 56, 50, 60, 54, 48, 58, 64, 58, 66, 60, 70, 62, 56, 64,
  72, 68, 76, 70, 62, 74, 80, 72, 66, 78, 84, 76, 70, 82, 88, 80, 74, 86, 92, 84, 78, 90, 96, 88,
];

/** A row of thin bars: heatsink fins and a rising candle chart at once. */
export function FinDivider({ className = "" }: { className?: string }) {
  const w = 8;
  const gap = 6;
  const total = FINS.length * (w + gap);
  return (
    <svg className={`fins ${className}`} viewBox={`0 0 ${total} 100`} preserveAspectRatio="none" aria-hidden="true">
      {FINS.map((h, i) => {
        const hot = i > FINS.length - 8;
        return (
          <rect
            key={i}
            x={i * (w + gap)}
            y={100 - h}
            width={w}
            height={h}
            rx="1.5"
            className={hot ? "fin fin-hot" : i % 7 === 3 ? "fin fin-down" : "fin"}
            style={hot ? { opacity: 0.45 + (i - (FINS.length - 8)) * 0.07 } : undefined}
          />
        );
      })}
    </svg>
  );
}

/** Icon inside a chip package outline with pins on every side. */
export function ChipIcon({ children }: { children: ReactNode }) {
  const pins = [14, 24, 34, 44];
  return (
    <span className="chip-icon" aria-hidden="true">
      <svg viewBox="0 0 58 58" fill="none">
        {pins.map((p) => (
          <g key={p} className="pin">
            <path d={`M${p} 2 V8`} />
            <path d={`M${p} 50 V56`} />
            <path d={`M2 ${p} H8`} />
            <path d={`M50 ${p} H56`} />
          </g>
        ))}
        <rect x="8" y="8" width="42" height="42" rx="7" className="chip-body" />
        <g transform="translate(17 17)" className="chip-glyph">
          {children}
        </g>
      </svg>
    </span>
  );
}

/* 24x24 line glyphs used inside ChipIcon */
export const Glyphs = {
  news: (
    <>
      <rect x="2" y="3" width="20" height="18" rx="2" />
      <path d="M6 8h12M6 12h12M6 16h7" />
    </>
  ),
  gauge: (
    <>
      <path d="M3 17a9 9 0 0 1 18 0" />
      <path d="M12 17l5-6" />
      <circle cx="12" cy="17" r="1.5" />
    </>
  ),
  candles: (
    <>
      <path d="M6 3v18M12 6v14M18 2v14" />
      <rect x="4" y="7" width="4" height="8" rx="1" />
      <rect x="10" y="9" width="4" height="6" rx="1" />
      <rect x="16" y="4" width="4" height="8" rx="1" />
    </>
  ),
  gpu: (
    <>
      <rect x="2" y="6" width="20" height="12" rx="2" />
      <circle cx="9" cy="12" r="3" />
      <circle cx="16" cy="12" r="3" />
    </>
  ),
  download: (
    <>
      <path d="M12 3v12M7 10l5 5 5-5" />
      <path d="M4 19h16" />
    </>
  ),
  eye: (
    <>
      <path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z" />
      <circle cx="12" cy="12" r="3" />
    </>
  ),
  chat: (
    <>
      <path d="M4 5h16v11H9l-5 4z" />
      <path d="M8 9.5h8M8 12.5h5" />
    </>
  ),
  studio: (
    <>
      <rect x="2" y="4" width="20" height="16" rx="2" />
      <path d="M2 16l6-6 5 5 3-3 6 6" />
      <circle cx="16.5" cy="8.5" r="1.5" />
    </>
  ),
  shield: (
    <>
      <path d="M12 2l8 3v6c0 5-3.5 9-8 11-4.5-2-8-6-8-11V5z" />
      <path d="M8.5 12l2.5 2.5 4.5-5" />
    </>
  ),
  node: (
    <>
      <path d="M12 2l9 5v10l-9 5-9-5V7z" />
      <path d="M3 7l9 5 9-5M12 12v10" />
    </>
  ),
  coin: (
    <>
      <circle cx="12" cy="12" r="9" />
      <path d="M14.5 9a3 3 0 0 0-2.5-1c-1.7 0-3 1-3 2.2 0 2.8 6 1.4 6 4.2 0 1.2-1.3 2.1-3 2.1a3.4 3.4 0 0 1-2.8-1.2M12 6v2M12 16.5v1.5" />
    </>
  ),
  doc: (
    <>
      <path d="M6 2h9l5 5v15H6z" />
      <path d="M14 2v6h6M9 13h7M9 17h5" />
    </>
  ),
};
