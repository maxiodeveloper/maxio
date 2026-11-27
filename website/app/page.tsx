import { Desk } from "../components/Desk";
import { Hero } from "../components/Hero";
import { ChipIcon, CircuitTraces, FinDivider, Glyphs } from "../components/Ornaments";
import { SiteFooter } from "../components/SiteFooter";
import { VramPicker } from "../components/VramPicker";
import { Wordmark } from "../components/Wordmark";

const SPECS: Array<[string, string]> = [
  ["Runs on", "Your own GPU"],
  ["Data sent to servers", "0 bytes"],
  ["Minimum video memory", "6 GB"],
  ["Works offline", "Yes"],
];

const FEATURES = [
  {
    icon: Glyphs.news,
    title: "News digest",
    body: "Reads the crypto headlines you follow and keeps only the few that can move your coins, each with one line on why it matters.",
    example: "3 of 44 headlines matter for SOL today.",
  },
  {
    icon: Glyphs.gauge,
    title: "Sentiment read",
    body: "Scores the mood around each coin across news and social posts, so you notice when the crowd turns before you scroll through it yourself.",
    example: "BTC sentiment 62/100, up 14 since yesterday.",
  },
  {
    icon: Glyphs.candles,
    title: "Chart read",
    body: "Drop in a chart screenshot and get a plain-language read of structure, key levels and what would change the picture.",
    example: "4h: holding above the range high.",
  },
];

const STEPS = [
  { icon: Glyphs.gpu, title: "Detect", body: "maxio checks your graphics card, its memory and drivers, and tells you what it can run." },
  { icon: Glyphs.download, title: "Load", body: "It downloads models that fit your card, once. After that the analysis runs without internet." },
  { icon: Glyphs.eye, title: "Read", body: "Point it at the news you follow and drop in your chart screenshots." },
  { icon: Glyphs.doc, title: "Brief", body: "Every morning you get a short brief: what moved, how the mood shifted and what your charts say." },
];

const COMPARE: Array<[string, string, string]> = [
  ["Where the AI runs", "Provider's servers", "Your graphics card"],
  ["Who sees your prompts", "The provider", "Only you"],
  ["Needs an account", "Yes", "No"],
  ["Works offline", "No", "Yes"],
  ["Cost per question", "Subscription or credits", "Your electricity"],
];

const ROADMAP = [
  { when: "Now", title: "Private AI desk", body: "News digest, sentiment and chart reads on your own GPU. In development for Windows.", now: true },
  { when: "Next", title: "Earn while you sleep", body: "Rent your idle GPU to the maxio network and earn tokens while you are away." },
  { when: "Later", title: "Spend what you earn", body: "Use tokens for premium tools, or borrow extra GPU power from other rigs when you need it." },
];

const FAQ: Array<[string, string]> = [
  [
    "Is maxio financial advice?",
    "No. maxio summarizes and explains what is happening so you can make your own decisions. It never tells you to buy or sell.",
  ],
  [
    "Does it need the internet?",
    "Only to download the models once and to fetch the news you follow. The analysis itself runs on your graphics card, and your prompts and screenshots never leave your PC.",
  ],
  [
    "Which graphics cards work?",
    "AMD Radeon and NVIDIA GeForce cards with at least 6 GB of video memory. 8 GB covers everything in the first version. maxio runs through Vulkan, so you do not need CUDA.",
  ],
  [
    "What will it cost?",
    "The core tools are free. Premium tools will use maxio tokens, which you will be able to earn by renting out your idle GPU.",
  ],
  ["When can I try it?", "We are building the Windows version now. Join the waitlist and we will email you when early access opens."],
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
            <Wordmark className="wordmark" />
          </a>
          <nav className="header-nav" aria-label="Main">
            <a href="#features">Features</a>
            <a href="#how">How it works</a>
            <a href="#privacy">Privacy</a>
            <a href="#hardware">Hardware</a>
            <a href="#faq">FAQ</a>
          </nav>
          <a className="btn btn-primary btn-small" href="#waitlist">
            Get early access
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

        <section className="section" id="features">
          <div className="container">
            <div className="section-head">
              <p className="kicker">What it does</p>
              <h2>One analyst, three morning jobs</h2>
              <p className="section-lede">
                maxio does the reading you would otherwise do yourself before the market opens, using the computer you
                already own.
              </p>
            </div>
            <div className="feature-grid">
              {FEATURES.map((f) => (
                <article key={f.title} className="feature">
                  <ChipIcon>{f.icon}</ChipIcon>
                  <h3>{f.title}</h3>
                  <p>{f.body}</p>
                  <p className="feature-example">
                    <span>Example</span>
                    {f.example}
                  </p>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="section section-tint" id="desk">
          <div className="container">
            <div className="section-head section-head-center">
              <p className="kicker">The app</p>
              <h2>Your morning brief, in one screen</h2>
              <p className="section-lede">Pick a coin to see what maxio has already read, scored and charted for you.</p>
            </div>
            <Desk />
          </div>
        </section>

        <section className="section" id="how">
          <div className="container">
            <div className="section-head">
              <p className="kicker">How it works</p>
              <h2>From idle hardware to a daily brief</h2>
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

        <section className="section section-dark" id="privacy">
          <CircuitTraces className="privacy-traces" />
          <div className="container split">
            <div>
              <p className="kicker">Privacy</p>
              <h2>Your edge stays on your desk</h2>
              <p className="section-lede">
                When you ask a cloud chatbot about a trade, you type your position, your levels and your plan into
                someone else&apos;s server. maxio runs the model on your machine instead.
              </p>
              <ul className="ticks">
                <li>No account and no sign-in</li>
                <li>Prompts and screenshots stay on your PC</li>
                <li>Analysis keeps working with the network unplugged</li>
              </ul>
            </div>
            <div className="table-card">
              <table className="compare">
                <thead>
                  <tr>
                    <th scope="col">
                      <span className="sr-only">Question</span>
                    </th>
                    <th scope="col">Cloud chatbot</th>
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
                  <dd>6 GB minimum, 8 GB recommended</dd>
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
            <ol className="roadmap">
              {ROADMAP.map((r) => (
                <li key={r.when} className={r.now ? "is-now" : undefined}>
                  <span className="when">{r.when}</span>
                  <h3>{r.title}</h3>
                  <p>{r.body}</p>
                </li>
              ))}
            </ol>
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
