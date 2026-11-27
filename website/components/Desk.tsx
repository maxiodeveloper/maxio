"use client";

import { useState } from "react";
import { ChartRead, SentimentGauge } from "./Visuals";

type Coin = {
  sym: string;
  name: string;
  score: number;
  delta: number;
  spark: number[];
  digest: Array<{ title: string; why: string }>;
};

// Example data only, so the showcase reads like the real app.
const COINS: Coin[] = [
  {
    sym: "BTC", name: "Bitcoin", score: 62, delta: 14,
    spark: [40, 42, 41, 45, 44, 48, 47, 52, 55, 54, 58, 62],
    digest: [
      { title: "Spot ETF inflows for a third day", why: "Steady demand from funds; dips have been bought." },
      { title: "Funding back to neutral on majors", why: "Leverage reset, so a squeeze is less likely." },
      { title: "Miner outflows slowing", why: "Less supply hitting exchanges this week." },
    ],
  },
  {
    sym: "ETH", name: "Ethereum", score: 44, delta: -7,
    spark: [55, 54, 56, 52, 51, 50, 48, 49, 47, 46, 45, 44],
    digest: [
      { title: "Staking queue lengthens", why: "More ETH locked, but exits are rising too." },
      { title: "L2 fees hit new lows", why: "Good for users, less fee burn on mainnet." },
      { title: "Options skew turns defensive", why: "Traders are paying up for downside cover." },
    ],
  },
  {
    sym: "SOL", name: "Solana", score: 57, delta: 9,
    spark: [38, 40, 39, 43, 46, 45, 49, 48, 52, 53, 55, 57],
    digest: [
      { title: "Large token unlock on Thursday", why: "Extra supply can weigh on price around the date." },
      { title: "DEX volume up for the week", why: "On-chain activity backs the recent move." },
      { title: "New validator client in testing", why: "Long-term reliability story, little short-term effect." },
    ],
  },
  {
    sym: "LINK", name: "Chainlink", score: 51, delta: 2,
    spark: [48, 47, 49, 50, 48, 49, 51, 50, 52, 51, 50, 51],
    digest: [
      { title: "Range-bound for three weeks", why: "No catalyst yet; mood is neutral." },
      { title: "Whale wallets adding slowly", why: "Quiet accumulation, not a signal on its own." },
      { title: "Integration news cycle cooling", why: "Fewer headlines means less hype-driven volatility." },
    ],
  },
  {
    sym: "DOGE", name: "Dogecoin", score: 38, delta: -12,
    spark: [60, 58, 57, 55, 52, 50, 47, 45, 43, 41, 40, 38],
    digest: [
      { title: "Social mentions down sharply", why: "Meme attention moved elsewhere this week." },
      { title: "Open interest falling", why: "Speculators are closing positions." },
      { title: "No major news", why: "Price is following overall risk mood." },
    ],
  },
];

function Spark({ values, up }: { values: number[]; up: boolean }) {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const pts = values
    .map((v, i) => `${(i / (values.length - 1)) * 100},${28 - ((v - min) / Math.max(1, max - min)) * 24}`)
    .join(" ");
  return (
    <svg className="spark" viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={pts} fill="none" stroke={up ? "var(--mx-up)" : "var(--mx-down)"} strokeWidth="2" vectorEffect="non-scaling-stroke" />
    </svg>
  );
}

export function Desk() {
  const [sel, setSel] = useState(0);
  const [tab, setTab] = useState<"digest" | "chart">("digest");
  const coin = COINS[sel];

  return (
    <div className="desk" data-progress="enter">
      <div className="desk-bar">
        <span className="desk-title">Watchlist</span>
        <span className="pill-note">Example data</span>
      </div>
      <div className="desk-body">
        <ul className="desk-list" role="listbox" aria-label="Watchlist">
          {COINS.map((c, i) => (
            <li key={c.sym}>
              <button
                type="button"
                role="option"
                aria-selected={i === sel}
                className="desk-row"
                onClick={() => setSel(i)}
              >
                <span className="coin-badge">{c.sym.slice(0, 1)}</span>
                <span className="coin-name">
                  <b>{c.sym}</b>
                  <small>{c.name}</small>
                </span>
                <Spark values={c.spark} up={c.delta >= 0} />
                <span className="coin-score">
                  {c.score}
                  <small className={c.delta >= 0 ? "up" : "down"}>
                    {c.delta >= 0 ? "+" : "−"}
                    {Math.abs(c.delta)}
                  </small>
                </span>
              </button>
            </li>
          ))}
        </ul>

        <div className="desk-detail">
          <div className="detail-head">
            <div>
              <span className="detail-sym">{coin.name}</span>
              <span className="detail-score">
                {coin.score}
                <small>/100 sentiment</small>
              </span>
              <span className={coin.delta >= 0 ? "detail-delta up" : "detail-delta down"}>
                {coin.delta >= 0 ? "▲" : "▼"} {Math.abs(coin.delta)} since yesterday
              </span>
            </div>
            <SentimentGauge value={coin.score} label={coin.sym} />
          </div>

          <div className="tabs" role="tablist" aria-label="Brief sections">
            <button type="button" role="tab" aria-selected={tab === "digest"} onClick={() => setTab("digest")}>
              News digest
            </button>
            <button type="button" role="tab" aria-selected={tab === "chart"} onClick={() => setTab("chart")}>
              Chart read
            </button>
          </div>

          {tab === "digest" ? (
            <ol className="digest" role="tabpanel">
              {coin.digest.map((d) => (
                <li key={d.title}>
                  <b>{d.title}</b>
                  <span>{d.why}</span>
                </li>
              ))}
            </ol>
          ) : (
            <div role="tabpanel" className="chart-panel">
              <ChartRead />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
