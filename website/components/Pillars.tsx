import type { ReactNode } from "react";
import { HeatField } from "./HeatField";
import { Token } from "./Token";

function LockArt() {
  return (
    <svg viewBox="0 0 160 90" className="pillar-art" aria-hidden="true">
      <rect x="52" y="38" width="56" height="42" rx="10" className="art-fill" />
      <path d="M64 38 v-10 a16 16 0 0 1 32 0 v10" className="art-line" />
      <circle cx="80" cy="58" r="5" className="art-dot" />
      <path d="M16 20 L144 70" className="art-strike" />
    </svg>
  );
}

function ChipsArt() {
  return (
    <div className="pillar-chips" aria-hidden="true">
      <span>AMD Radeon</span>
      <span>NVIDIA GeForce</span>
      <span className="is-hot">8 GB+</span>
    </div>
  );
}

function EarnArt() {
  return (
    <div className="pillar-tokens" aria-hidden="true">
      <Token variant="pearl" size={44} />
      <Token variant="heat" size={58} />
      <Token variant="graphite" size={44} />
    </div>
  );
}

function SpendArt() {
  return (
    <svg viewBox="0 0 160 90" className="pillar-art" aria-hidden="true">
      <path d="M30 34 H120 l-14 -12 M130 56 H40 l14 12" className="art-line" />
      <circle cx="22" cy="34" r="9" className="art-dot" />
      <circle cx="138" cy="56" r="9" className="art-dot" />
    </svg>
  );
}

const PILLARS: Array<{ when: string; title: string; body: string; art: ReactNode }> = [
  {
    when: "Now",
    title: "Private by design",
    body: "The model runs on your card. No account, no upload, no prompt logs. Unplug the network cable and it still works.",
    art: <LockArt />,
  },
  {
    when: "Now",
    title: "Your card, AMD or NVIDIA",
    body: "maxio runs on Vulkan, so Radeon and GeForce cards both work. 8 GB of video memory covers everything in the first version.",
    art: <ChipsArt />,
  },
  {
    when: "Next",
    title: "Earn while you sleep",
    body: "When your GPU sits idle, rent it to the maxio network and earn tokens.",
    art: <EarnArt />,
  },
  {
    when: "Later",
    title: "Spend what you earn",
    body: "Use tokens for premium tools, or borrow extra GPU power from other rigs when you need it.",
    art: <SpendArt />,
  },
];

export function Pillars() {
  return (
    <section className="pillars" id="why">
      <HeatField contained />
      <div className="pillars-grid inner">
        <div className="pillar-hero">
          <div className="pillar-hero-card">
            <svg viewBox="0 0 64 64" className="big-mark" aria-hidden="true">
              <defs>
                <linearGradient id="big-mark-heat" x1="8" y1="58" x2="56" y2="6" gradientUnits="userSpaceOnUse">
                  <stop offset="0" stopColor="#4a1f6e" />
                  <stop offset="0.35" stopColor="#e2445c" />
                  <stop offset="0.7" stopColor="#f7801e" />
                  <stop offset="1" stopColor="#fff4d4" />
                </linearGradient>
              </defs>
              <g fill="none" stroke="url(#big-mark-heat)" strokeWidth="7" strokeLinecap="round">
                <path d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
                <path d="M32 11 V33" />
              </g>
            </svg>
            <span className="sheen" aria-hidden="true" />
            <p className="pillar-hero-line">Your rig, working for you.</p>
          </div>
        </div>
        <div className="pillar-list">
          {PILLARS.map((p) => (
            <article key={p.title} className={`pillar${p.when === "Now" ? " is-now" : ""}`}>
              {p.art}
              <span className="when">{p.when}</span>
              <h3>{p.title}</h3>
              <p>{p.body}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}
