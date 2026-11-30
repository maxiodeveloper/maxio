import { Desk } from "../components/Desk";
import { Hero } from "../components/Hero";
import { ChipIcon, CircuitTraces, FinDivider, Glyphs } from "../components/Ornaments";
import { RoadmapRail } from "../components/Roadmap";
import { SiteFooter } from "../components/SiteFooter";
import { VramPicker } from "../components/VramPicker";
import { Wordmark } from "../components/Wordmark";

const SPECS: Array<[string, string]> = [
  ["Apps in one install", "5"],
  ["Data sent to servers", "0 bytes"],
  ["Video memory that runs it all", "8 GB"],
  ["Subscription", "None"],
];

const APPS = [
  {
    icon: Glyphs.gauge,
    tag: "Start here",
    title: "PC Score",
    body: "Benchmark your machine in a minute. See your score, how it ranks against other rigs, and exactly which apps it can run.",
    example: "Score 7,420. Top 18% of rigs.",
  },
  {
    icon: Glyphs.chat,
    tag: "Every day",
    title: "Private AI",
    body: "A chat assistant that runs offline. Ask questions, read your documents, get help with code. No subscription, and nothing leaves your PC.",
    example: "Summarize this 40-page whitepaper.",
  },
  {
    icon: Glyphs.studio,
    tag: "Every day",
    title: "Creative studio",
    body: "Generate images and memes, upscale video, and transcribe or translate Spaces and podcasts, all on your graphics card.",
    example: "Transcribe a 2-hour Space, with a summary in English or Spanish.",
  },
  {
    icon: Glyphs.candles,
    tag: "For traders",
    title: "Trading desk",
    body: "News digests, sentiment scores and chart reads for the coins you follow, ready before the market moves.",
    example: "BTC sentiment 62/100, up 14 since yesterday.",
  },
  {
    icon: Glyphs.shield,
    tag: "Web3",
    title: "On-chain guard",
    body: "Paste a wallet address to see every app that can still move its tokens, and check a transaction before you sign it. Read-only: it never asks for your keys.",
    example: "This contract can move every token you approved.",
  },
  {
    icon: Glyphs.node,
    tag: "Planned · 2028",
    title: "Grid and Earn",
    body: "Later, idle GPUs share heavy jobs, first across your own PCs, then the maxio community, and earn points. Phase D on the roadmap. Not built yet.",
    example: "Points first. A token only after legal review and an audit.",
  },
];

const STEPS = [
  { icon: Glyphs.gpu, title: "Scan", body: "maxio benchmarks your PC, gives it a score and shows which apps your hardware can run." },
  { icon: Glyphs.download, title: "Install", body: "Pick an app and maxio sets it up with the right models for your card. One click, no setup." },
  { icon: Glyphs.chat, title: "Use", body: "Chat, create, trade and guard your wallets every day, privately, on your own GPU." },
  { icon: Glyphs.coin, title: "Earn", body: "Planned for 2028, not built yet: when you step away, your idle GPU shares heavy jobs through the maxio Grid and earns points." },
];

const LOOP = [
  {
    icon: Glyphs.coin,
    title: "Earn",
    body: "Share your idle GPU through the maxio Grid, first with your own PCs, then the maxio community. It starts with points, not a token.",
  },
  {
    icon: Glyphs.shield,
    title: "Hold",
    body: "What you earn is meant to give discounts and early access to new apps.",
  },
  {
    icon: Glyphs.studio,
    title: "Spend",
    body: "And to pay for premium AI models, heavy creative jobs, or extra GPU power borrowed from other rigs.",
  },
];

const COMPARE: Array<[string, string, string]> = [
  ["Where the AI runs", "Provider's servers", "Your graphics card"],
  ["Who sees your prompts and files", "The provider", "Only you"],
  ["Needs an account", "Yes", "No"],
  ["Works offline", "No", "Yes"],
  ["Cost", "Monthly subscription", "Free core apps"],
];

const FAQ: Array<[string, string]> = [
  [
    "What is maxio?",
    "A small core of light that lives on your Windows desktop and puts your graphics card to work: a private AI, a trading desk, a creative studio and a wallet guard, all behind one input. Earning with idle hardware is planned for 2028.",
  ],
  [
    "Is the trading desk financial advice?",
    "No. It summarizes and explains what is happening so you can make your own decisions. It never tells you to buy or sell.",
  ],
  [
    "Does it need the internet?",
    "Only to download apps and models, fetch the news you follow and read on-chain data. The AI itself runs on your graphics card, and your prompts and files never leave your PC.",
  ],
  [
    "Which graphics cards work?",
    "AMD Radeon and NVIDIA GeForce cards. 8 GB of video memory runs everything in the alpha; smaller cards get a smaller chat model. maxio runs through Vulkan, so you do not need CUDA. So far it has been tested on an 8 GB Radeon.",
  ],
  [
    "What will it cost?",
    "The core apps are free. An optional Pro plan is planned for later in 2027. From 2028, idle GPUs are planned to earn points that pay for heavy jobs. None of that exists yet.",
  ],
  ["When can I try it?", "Now. The Windows alpha is on the download page, with a list of what changed in each version. It is an alpha: expect rough edges, and tell us what you find on X (@maxioservices) or in the maxio Discord, linked at the bottom of this page."],
];

export default function Home() {
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>

      <header className="site-header">
        <div className="container header-inner">
          <a className="header-brand" href="#top" aria-label="maxio home">
            <Wordmark className="wordmark" tone="light" />
          </a>
          <nav className="header-nav" aria-label="Main">
            <a href="#apps">Apps</a>
            <a href="#how">How it works</a>
            <a href="#earn">Earn</a>
            <a href="#privacy">Privacy</a>
            <a href="/roadmap/">Roadmap</a>
            <a href="#faq">FAQ</a>
            <a href="/download">Download</a>
          </nav>
          <a className="btn btn-primary btn-small" href="/download/">
            Download
          </a>
        </div>
      </header>

      <main id="main">
        <Hero />

        <section className="specs" aria-label="Key facts">
          <FinDivider className="specs-fins" />
          <dl className="container spec-grid">
            {SPECS.map(([k, v]) => (
              <div key={k} className="spec">
                <dt>{k}</dt>
                <dd>{v}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section className="section" id="apps">
          <div className="container">
            <div className="section-head">
              <p className="kicker">What&apos;s inside</p>
              <h2>One app. Everything your rig can do.</h2>
              <p className="section-lede">
                maxio scans your PC, then unlocks the tools your hardware can actually run. Each one installs with a
                click and runs on your own graphics card.
              </p>
            </div>
            <div className="feature-grid">
              {APPS.map((a) => (
                <article key={a.title} className="feature">
                  <div className="feature-top">
                    <ChipIcon>{a.icon}</ChipIcon>
                    <span className="app-tag">{a.tag}</span>
                  </div>
                  <h3>{a.title}</h3>
                  <p>{a.body}</p>
                  <p className="feature-example">
                    <span>Example</span>
                    {a.example}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="section section-tint" id="desk">
          <div className="container">
            <div className="section-head section-head-center">
              <p className="kicker">Inside the trading desk</p>
              <h2>Your morning brief, in one screen</h2>
              <p className="section-lede">
                One of the apps in maxio. Pick a coin to see what it has already read, scored and charted for you.
              </p>
            </div>
            <Desk />
          </div>
        </section>

        <section className="section" id="how">
          <div className="container">
            <div className="section-head">
              <p className="kicker">How it works</p>
              <h2>From idle hardware to a machine that works for you</h2>
            </div>
            <ol className="steps">
              {STEPS.map((s, i) => (
                <li key={s.title} className="step">
                  <div className="step-top">
                    <ChipIcon>{s.icon}</ChipIcon>
                    <span className="step-num">Step {i + 1}</span>
                  </div>
                  <h3>{s.title}</h3>
                  <p>{s.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="section section-tint" id="earn">
          <div className="container">
            <div className="section-head">
              <p className="kicker">Earn and spend · Planned for 2028</p>
              <h2>The plan: a rig that pays its own way</h2>
              <p className="section-lede">
                This part is not built yet. It is phase D on the roadmap, estimated for 2028, after maxio 1.0 and the
                app store work for real users. The plan is a simple loop: your idle GPU earns points, and points unlock
                more of what your rig can do. A token comes only after legal review and an audit, and never before Earn
                works with points. Nothing here is a promise of income.
              </p>
            </div>
            <ol className="loop">
              {LOOP.map((l) => (
                <li key={l.title} className="loop-card">
                  <ChipIcon>{l.icon}</ChipIcon>
                  <h3>{l.title}</h3>
                  <p>{l.body}</p>
                </li>
              ))}
            </ol>
            <p className="note">
              Earn is planned for 2028 and is not in the app today. The core apps are free.{" "}
              <a href="/roadmap/#phase-d">See phase D on the roadmap</a>.
            </p>
          </div>
        </section>

        <section className="section section-dark" id="privacy">
          <CircuitTraces className="privacy-traces" />
          <div className="container split">
            <div>
              <p className="kicker">Privacy</p>
              <h2>Your data stays on your desk</h2>
              <p className="section-lede">
                Your prompts, documents, wallets and trading plans are exactly what you should not upload. maxio runs
                the models on your machine instead of someone else&apos;s server.
              </p>
              <ul className="ticks">
                <li>No account and no sign-in</li>
                <li>Prompts, files and screenshots stay on your PC</li>
                <li>The AI keeps working with the network unplugged</li>
              </ul>
            </div>
            <div className="table-card">
              <table className="compare">
                <thead>
                  <tr>
                    <th scope="col">
                      <span className="sr-only">Question</span>
                    </th>
                    <th scope="col">Cloud AI</th>
                    <th scope="col">maxio</th>
                  </tr>
                </thead>
                <tbody>
                  {COMPARE.map(([q, cloud, ours]) => (
                    <tr key={q}>
                      <th scope="row">{q}</th>
                      <td>{cloud}</td>
                      <td>{ours}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>

        <section className="section section-tint" id="hardware">
          <div className="container split">
            <div>
              <p className="kicker">Hardware</p>
              <h2>Built for the card you already have</h2>
              <p className="section-lede">
                maxio runs through Vulkan, so it works on AMD Radeon and NVIDIA GeForce cards alike. Choose your card&apos;s
                video memory to see what it can handle.
              </p>
              <dl className="support">
                <div>
                  <dt>Operating system</dt>
                  <dd>Windows 10 and 11</dd>
                </div>
                <div>
                  <dt>Graphics</dt>
                  <dd>AMD Radeon, NVIDIA GeForce</dd>
                </div>
                <div>
                  <dt>Video memory</dt>
                  <dd>8 GB runs everything; smaller cards get a smaller chat model</dd>
                </div>
              </dl>
            </div>
            <div className="card">
              <h3 className="card-title">Will my rig run it?</h3>
              <VramPicker />
            </div>
          </div>
        </section>

        <section className="section" id="roadmap">
          <div className="container">
            <div className="section-head">
              <p className="kicker">Roadmap</p>
              <h2>Where maxio is going</h2>
            </div>
            <div className="rm-teaser">
              <RoadmapRail linked />
              <div className="rm-teaser-foot">
                <p>
                  Five phases, from a daily companion on your desktop to an open network. Each one opens only after the
                  one before it works for real users, so the dates are estimates, not promises.
                </p>
                <a className="btn btn-ink" href="/roadmap/">
                  See the full roadmap
                </a>
              </div>
            </div>
          </div>
        </section>

        <section className="section section-tint" id="faq">
          <div className="container faq-wrap">
            <div className="section-head">
              <p className="kicker">FAQ</p>
              <h2>Common questions</h2>
            </div>
            <div className="faq">
              {FAQ.map(([q, a]) => (
                <details key={q}>
                  <summary>{q}</summary>
                  <p>{a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>
      </main>

      <SiteFooter />
    </>
  );
}
