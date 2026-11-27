import { useId } from "react";

/* Small illustrations for the feature cards. Server components, no state. */

function HeatStops() {
  return (
    <>
      <stop offset="0" stopColor="#8a2a8c" />
      <stop offset="0.4" stopColor="#e2445c" />
      <stop offset="0.75" stopColor="#f7801e" />
      <stop offset="1" stopColor="#ffd25a" />
    </>
  );
}

/** A fanned stack of headline slips: two skipped as noise, one kept. */
export function NewsStack() {
  return (
    <div className="news-stack" aria-hidden="true">
      <div className="slip slip-skip">Influencer says altseason starts Monday</div>
      <div className="slip slip-skip">Top 10 memecoins to watch this week</div>
      <div className="slip slip-keep">
        <span className="slip-tag">Matters for SOL</span>
        Large token unlock scheduled for Thursday
      </div>
    </div>
  );
}

/** Half-circle gauge with the heat ramp and a needle at `value` (0..100). */
export function SentimentGauge({ value, label }: { value: number; label: string }) {
  const id = useId();
  const a = Math.PI * (1 - value / 100);
  const nx = 100 + Math.cos(a) * 62;
  const ny = 100 - Math.sin(a) * 62;
  return (
    <svg className="gauge" viewBox="0 0 200 128" role="img" aria-label={`${label} sentiment ${value} out of 100`}>
      <defs>
        <linearGradient id={id} x1="20" y1="0" x2="180" y2="0" gradientUnits="userSpaceOnUse">
          <HeatStops />
        </linearGradient>
      </defs>
      <path d="M22 100 A78 78 0 0 1 178 100" fill="none" stroke="var(--mx-line)" strokeWidth="16" strokeLinecap="round" />
      <path
        d="M22 100 A78 78 0 0 1 178 100"
        fill="none"
        stroke={`url(#${id})`}
        strokeWidth="16"
        strokeLinecap="round"
        pathLength={100}
        strokeDasharray={`${value} 100`}
      />
      <line x1="100" y1="100" x2={nx} y2={ny} stroke="var(--mx-text)" strokeWidth="4" strokeLinecap="round" />
      <circle cx="100" cy="100" r="7" fill="var(--mx-text)" />
      <text x="100" y="126" textAnchor="middle" className="gauge-num">
        {label} {value}/100
      </text>
    </svg>
  );
}

// Example candles (open, close, high, low), scaled into the drawing below.
const CANDLES: Array<[number, number, number, number]> = [
  [40, 44, 46, 38], [44, 42, 47, 40], [42, 47, 49, 41], [47, 45, 50, 43], [45, 50, 52, 44],
  [50, 49, 53, 46], [49, 55, 57, 48], [55, 53, 58, 51], [53, 59, 61, 52], [59, 57, 62, 55],
  [57, 62, 65, 56], [62, 60, 64, 58], [60, 64, 66, 59], [64, 63, 67, 61], [63, 68, 70, 62],
];

/** A mini candlestick chart with a "range high" level and an AI annotation. */
export function ChartRead() {
  const lo = 36;
  const hi = 72;
  const y = (v: number) => 150 - ((v - lo) / (hi - lo)) * 140;
  const level = 58;
  return (
    <div className="chart-read">
      <svg viewBox="0 0 320 160" role="img" aria-label="Example BTC 4h chart with price holding above the range high">
        <line x1="0" x2="320" y1={y(level)} y2={y(level)} stroke="var(--mx-heat-4)" strokeWidth="1.5" strokeDasharray="5 5" />
        <text x="6" y={y(level) - 6} className="chart-label">
          range high
        </text>
        {CANDLES.map(([o, c, h, l], i) => {
          const x = 14 + i * 20;
          const color = c >= o ? "var(--mx-up)" : "var(--mx-down)";
          return (
            <g key={i}>
              <line x1={x} x2={x} y1={y(h)} y2={y(l)} stroke={color} strokeWidth="1.5" />
              <rect x={x - 5} width="10" y={y(Math.max(o, c))} height={Math.max(2, Math.abs(y(o) - y(c)))} rx="2" fill={color} />
            </g>
          );
        })}
      </svg>
      <div className="chart-note">Holding above the range high. Flips if a 4h candle closes back below it.</div>
    </div>
  );
}

/** Circular rotating badge around the power mark. */
export function SpinBadge() {
  const path = useId();
  const grad = useId();
  return (
    <div className="spin-badge" aria-hidden="true">
      <svg viewBox="0 0 200 200" className="spin-ring">
        <defs>
          <path id={path} d="M100,100 m-80,0 a80,80 0 1,1 160,0 a80,80 0 1,1 -160,0" />
        </defs>
        <text>
          <textPath href={`#${path}`}>max out your machine • runs on your GPU • nothing leaves your desk •</textPath>
        </text>
      </svg>
      <svg viewBox="0 0 64 64" className="spin-core">
        <defs>
          <linearGradient id={grad} x1="10" y1="56" x2="54" y2="8" gradientUnits="userSpaceOnUse">
            <HeatStops />
          </linearGradient>
        </defs>
        <g fill="none" stroke={`url(#${grad})`} strokeWidth="6" strokeLinecap="round">
          <path d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
          <path d="M32 11 V33" />
        </g>
      </svg>
    </div>
  );
}
