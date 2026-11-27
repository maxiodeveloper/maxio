import { HeatField } from "../components/HeatField";
import { Hero } from "../components/Hero";
import { ChartRead, NewsStack, SentimentGauge } from "../components/Visuals";
import { VramPicker } from "../components/VramPicker";
import { WaitlistForm } from "../components/WaitlistForm";
import { Wordmark } from "../components/Wordmark";

const TICKER = [
  "Max out your machine",
  "Private by default",
  "Runs on your GPU",
  "No cloud account",
  "News, sentiment, charts",
  "Works offline",
];

const ROADMAP = [
  { when: "Now", title: "Private AI desk", body: "News digest, sentiment and chart reads on your own GPU. In development.", now: true },
  { when: "Next", title: "Earn while you sleep", body: "When your GPU sits idle, rent it to the maxio network and earn tokens." },
  { when: "Later", title: "Spend what you earn", body: "Use tokens for premium tools, or borrow extra GPU power from other rigs." },
];

function Ticker() {
  const items = [...TICKER, ...TICKER];
  return (
    <div className="ticker" aria-hidden="true">
      <div className="ticker-track">
        {items.map((t, i) => (
          <span key={i} className="ticker-item">
            {t}
            <svg viewBox="0 0 64 64" className="ticker-dot">
              <g fill="none" stroke="currentColor" strokeWidth="7" strokeLinecap="round">
                <path d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
                <path d="M32 11 V33" />
              </g>
            </svg>
          </span>
        ))}
      </div>
    </div>
  );
}

export default function Home() {
  return (
    <>
      <HeatField />
      <a className="skip" href="#main">
        Skip to content
      </a>

      <header className="site-header">
        <div className="header-pill glass">
          <a className="brand" href="#top" aria-label="maxio home">
            <Wordmark className="wordmark" />
          </a>
          <nav aria-label="Main">
            <a href="#what">What it does</a>
            <a href="#privacy">Privacy</a>
            <a href="#hardware">Your rig</a>
            <a href="#roadmap">Roadmap</a>
          </nav>
          <a className="btn btn-small" href="#waitlist">
            Get early access
          </a>
        </div>
      </header>

      <main id="main">
        <Hero />
        <Ticker />

        <section className="section" id="what">
          <div className="inner">
            <div className="section-head">
              <h2>An analyst that lives on your desk</h2>
              <p>Three jobs a trader does every morning, done by a model running on your own graphics card.</p>
            </div>
            <div className="collage">
              <article className="card glass card-news">
                <NewsStack />
                <h3>News digest</h3>
                <p>Reads the headlines you follow and keeps only the few that can move your coins, with a line on why.</p>
              </article>
              <article className="card glass card-sentiment">
                <SentimentGauge value={62} label="BTC" />
                <h3>Sentiment read</h3>
                <p>Scores the mood across news and social posts per coin, so you notice when the crowd turns.</p>
                <span className="delta">▲ 14 since yesterday</span>
              </article>
              <article className="card glass card-chart">
                <div className="card-chart-copy">
                  <h3>Chart read</h3>
                  <p>Drop in a screenshot. Get structure, key levels and what would change the picture, in plain words.</p>
                </div>
                <ChartRead />
              </article>
              <span className="sticker" aria-hidden="true">
                example
                <br />
                output
              </span>
            </div>
          </div>
        </section>

        <section className="section" id="privacy">
          <div className="inner privacy">
            <h2 className="privacy-title">
              Your edge
              <br />
              shouldn&apos;t be
              <br />
              uploaded.
            </h2>
            <div className="privacy-chat">
              <div className="bubble bubble-user">
                I&apos;m long SOL from 182, stop at 171. Does the 4h still look good or should I trim?
              </div>
              <div className="route">
                <span className="route-pill route-cloud">
                  <b>Cloud chatbot</b>
                  Their servers keep the prompt
                </span>
                <span className="route-pill route-local">
                  <b>maxio</b>
                  Your GPU answers. Nothing is sent.
                </span>
              </div>
              <div className="stamp" aria-hidden="true">
                stays on
                <br />
                your desk
              </div>
            </div>
          </div>
        </section>

        <section className="section" id="hardware">
          <div className="inner">
            <VramPicker />
          </div>
        </section>

        <section className="section" id="roadmap">
          <div className="inner">
            <div className="section-head">
              <h2>Where maxio is going</h2>
            </div>
            <div className="road">
              <svg className="road-line" viewBox="0 0 1000 300" preserveAspectRatio="none" aria-hidden="true">
                <path d="M10 250 C 200 260, 220 60, 420 70 S 700 250, 990 90" />
              </svg>
              <ol className="road-stops">
                {ROADMAP.map((s, i) => (
                  <li key={s.when} className={`stop stop-${i} glass${s.now ? " is-now" : ""}`}>
                    <span className="when">{s.when}</span>
                    <h3>{s.title}</h3>
                    <p>{s.body}</p>
                  </li>
                ))}
              </ol>
            </div>
          </div>
        </section>

        <section className="section cta" id="waitlist">
          <div className="inner cta-inner">
            <h2 className="cta-title">
              <span className="cta-outline">Wake your</span>
              <span className="cta-hot">rig up.</span>
            </h2>
            <div className="cta-box glass">
              <p>Get early access when the first version of maxio is ready for Windows.</p>
              <WaitlistForm />
            </div>
          </div>
        </section>
      </main>

      <footer className="site-footer">
        <div className="inner footer-inner">
          <Wordmark className="wordmark wordmark-small" />
          <p>
            maxio helps you analyze the market. It does not give financial advice, and nothing it says is a signal to buy
            or sell.
          </p>
          <p className="fine">© 2026 maxio</p>
        </div>
      </footer>
    </>
  );
}
