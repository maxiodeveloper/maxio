import type { ReactNode } from "react";
import { Isotherms } from "./Isotherms";
import { Token } from "./Token";
import { VramPicker } from "./VramPicker";

/* ---------- Illustrations for each step ---------- */

function HeatDefs({ id }: { id: string }) {
  return (
    <defs>
      <linearGradient id={id} x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stopColor="#8a2a8c" />
        <stop offset="0.4" stopColor="#e2445c" />
        <stop offset="0.75" stopColor="#f7801e" />
        <stop offset="1" stopColor="#ffd25a" />
      </linearGradient>
    </defs>
  );
}

function GpuRender() {
  return (
    <svg viewBox="0 0 320 200" className="render-svg" aria-hidden="true">
      <HeatDefs id="gpu-heat" />
      <ellipse cx="160" cy="168" rx="120" ry="14" className="render-shadow" />
      <rect x="34" y="58" width="252" height="96" rx="16" className="gpu-body" />
      <rect x="34" y="58" width="252" height="6" rx="3" fill="url(#gpu-heat)" />
      <rect x="70" y="154" width="110" height="8" rx="2" className="gpu-pins" />
      {[112, 210].map((cx) => (
        <g key={cx}>
          <circle cx={cx} cy="106" r="36" className="gpu-fan-ring" />
          <g className="gpu-fan" style={{ transformOrigin: `${cx}px 106px` }}>
            {[0, 60, 120, 180, 240, 300].map((a) => (
              <path
                key={a}
                d={`M${cx} 106 q 10 -14 0 -30 q -8 12 0 30`}
                transform={`rotate(${a} ${cx} 106)`}
                className="gpu-blade"
              />
            ))}
          </g>
          <circle cx={cx} cy="106" r="7" fill="url(#gpu-heat)" />
        </g>
      ))}
    </svg>
  );
}

function ModelRender() {
  return (
    <svg viewBox="0 0 320 200" className="render-svg" aria-hidden="true">
      <HeatDefs id="model-heat" />
      <ellipse cx="160" cy="176" rx="96" ry="12" className="render-shadow" />
      {[0, 1, 2].map((i) => (
        <g key={i} className={`layer layer-${i}`}>
          <path
            d={`M160 ${118 - i * 34} l 86 -30 l -86 -30 l -86 30 z`}
            className="layer-face"
            stroke="url(#model-heat)"
          />
        </g>
      ))}
    </svg>
  );
}

function ReadRender() {
  const candles = [44, 47, 45, 50, 49, 54, 52, 57, 55, 60, 58, 63];
  return (
    <svg viewBox="0 0 320 200" className="render-svg" aria-hidden="true">
      <HeatDefs id="read-heat" />
      <rect x="44" y="26" width="232" height="148" rx="14" className="shot" />
      {candles.map((c, i) => {
        const x = 64 + i * 17;
        const o = i ? candles[i - 1] : c - 3;
        const up = c >= o;
        const y = (v: number) => 160 - (v - 38) * 4.2;
        return (
          <g key={i}>
            <line x1={x} x2={x} y1={y(Math.max(o, c) + 2)} y2={y(Math.min(o, c) - 2)} stroke={up ? "#2fae7d" : "#d94a66"} strokeWidth="1.5" />
            <rect x={x - 4} width="8" y={y(Math.max(o, c))} height={Math.max(2, Math.abs(y(o) - y(c)))} rx="1.5" fill={up ? "#2fae7d" : "#d94a66"} />
          </g>
        );
      })}
      <rect x="44" y="26" width="232" height="10" className="scanline" fill="url(#read-heat)" />
    </svg>
  );
}

function BriefRender() {
  return (
    <div className="brief-render" aria-hidden="true">
      <span className="ripple r1" />
      <span className="ripple r2" />
      <span className="ripple r3" />
      <Token variant="heat" size={120} className="brief-token" />
    </div>
  );
}

/* ---------- UI cards under each step ---------- */

function DetectCard() {
  return (
    <div className="ui-card">
      <div className="ui-row">
        <span>Graphics card</span>
        <b>Radeon RX 6650 XT</b>
      </div>
      <div className="ui-row">
        <span>Runs through</span>
        <b>Vulkan</b>
      </div>
      <p className="ui-caption">Not sure what your card can do? Pick its memory:</p>
      <VramPicker />
    </div>
  );
}

function LoadCard() {
  return (
    <div className="ui-card">
      {[
        { name: "Analyst 8B", meta: "Text · 4-bit · 4.9 GB", job: "News and sentiment" },
        { name: "Vision 7B", meta: "Images · 4-bit · 4.4 GB", job: "Chart screenshots" },
      ].map((m) => (
        <div key={m.name} className="model-row">
          <div className="model-top">
            <b>{m.name}</b>
            <span className="ok">Ready</span>
          </div>
          <span className="model-meta">
            {m.meta} · {m.job}
          </span>
          <div className="bar">
            <i style={{ width: "100%" }} />
          </div>
        </div>
      ))}
      <p className="ui-caption">Example models. Downloaded once, then everything runs offline.</p>
    </div>
  );
}

function SourcesCard() {
  const sources = [
    { name: "Crypto news feeds", on: true },
    { name: "Your watchlist", on: true },
    { name: "Chart screenshots", on: true },
    { name: "Social posts", on: false },
  ];
  return (
    <div className="ui-card">
      {sources.map((s) => (
        <div key={s.name} className="ui-row">
          <span>{s.name}</span>
          <span className={s.on ? "switch is-on" : "switch"} aria-label={s.on ? "On" : "Off"} />
        </div>
      ))}
      <div className="drop">Drop a chart screenshot here</div>
    </div>
  );
}

function BriefCard() {
  return (
    <div className="ui-card">
      <div className="ui-row">
        <b>Morning brief</b>
        <span className="pill-note pill-note-light">Example</span>
      </div>
      <ul className="brief-list">
        <li>BTC mood up 14 points; ETF inflows for a third day.</li>
        <li>SOL unlock on Thursday; expect extra supply.</li>
        <li>Your BTC 4h screenshot: holding above the range high.</li>
      </ul>
      <p className="ui-caption">Written on your GPU. Nothing was sent anywhere.</p>
    </div>
  );
}

const STEPS: Array<{ tone: string; title: string; body: string; render: ReactNode; ui: ReactNode }> = [
  {
    tone: "apricot",
    title: "Detect",
    body: "maxio checks your graphics card, its memory and drivers, then tells you what it can run.",
    render: <GpuRender />,
    ui: <DetectCard />,
  },
  {
    tone: "apricot",
    title: "Load",
    body: "It picks models that fit your card and downloads them once. After that, no internet needed.",
    render: <ModelRender />,
    ui: <LoadCard />,
  },
  {
    tone: "mauve",
    title: "Read",
    body: "Point it at the news you follow and drop in your chart screenshots. It reads them on your desk.",
    render: <ReadRender />,
    ui: <SourcesCard />,
  },
  {
    tone: "mauve",
    title: "Brief",
    body: "Every morning you get a short brief: what moved, how the mood shifted and what your charts say.",
    render: <BriefRender />,
    ui: <BriefCard />,
  },
];

export function Steps() {
  return (
    <div className="tone-host" data-tone-host data-current="apricot" id="how">
      <div className="iso-layer" aria-hidden="true">
        <Isotherms className="iso-canvas" />
      </div>

      <div className="steps-intro inner" data-tone="apricot">
        <h2>From idle to insight</h2>
        <p>Four steps, all on your own machine.</p>
      </div>

      <ol className="steps inner">
        {STEPS.map((s, i) => (
          <li key={s.title} className="step" data-tone={s.tone}>
            <div className="render-card" data-progress="enter">
              {s.render}
            </div>
            <div className="step-text">
              <span className="step-num">{i + 1}</span>
              <h3>{s.title}</h3>
              <p>{s.body}</p>
            </div>
            {s.ui}
          </li>
        ))}
      </ol>
    </div>
  );
}
