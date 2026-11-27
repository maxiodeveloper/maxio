import { Hero } from "../components/Hero";
import { VramPicker } from "../components/VramPicker";
import { WaitlistForm } from "../components/WaitlistForm";
import { Wordmark } from "../components/Wordmark";

const JOBS = [
  {
    title: "News digest",
    body: "maxio reads the crypto headlines you follow and boils them down to the few that can move your coins, with a line on why each one matters.",
    sample: "3 stories that matter for SOL today, 41 skipped as noise.",
  },
  {
    title: "Sentiment read",
    body: "It scores the mood across news and social posts per coin, so you see when the crowd shifts before you scroll through it yourself.",
    sample: "BTC sentiment 62/100, up from 48 yesterday.",
  },
  {
    title: "Chart read",
    body: "Drop in a chart screenshot and get a plain-language read of structure, key levels and what would change the picture.",
    sample: "4h: holding above the range high. Invalidated below it.",
  },
];

const COMPARE: Array<[string, string, string]> = [
  ["Where the AI runs", "Their servers", "Your GPU"],
  ["Who sees your prompts", "The provider", "Only you"],
  ["Works offline", "No", "Yes"],
  ["Cost per question", "Subscription or credits", "Your electricity"],
];

const ROADMAP = [
  { when: "Now", title: "Private AI desk", body: "News digest, sentiment and chart reads on your own GPU. In development.", now: true },
  { when: "Next", title: "Earn while you sleep", body: "When your GPU sits idle, rent it to the maxio network and earn tokens." },
  { when: "Later", title: "Spend what you earn", body: "Use tokens for premium tools, or borrow extra GPU power from other rigs when you need it." },
];

export default function Home() {
  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>

      <header className="site-header">
        <div className="inner">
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

        <section className="band" id="what">
          <div className="inner">
            <h2>An analyst that lives on your desk</h2>
            <p className="section-lede">
              Three jobs a trader does every morning, done by a model running on your own graphics card.
            </p>
            <div className="jobs">
              {JOBS.map((job) => (
                <article className="job" key={job.title}>
                  <h3>{job.title}</h3>
                  <p>{job.body}</p>
                  <div className="sample">
                    <b>Example</b>
                    {job.sample}
                  </div>
                </article>
              ))}
            </div>
          </div>
        </section>

        <section className="band band-alt" id="privacy">
          <div className="inner split">
            <div>
              <h2>Your edge shouldn&apos;t be uploaded</h2>
              <p>
                When you ask a cloud chatbot about a trade, you type your position, your levels and your plan into
                someone else&apos;s server. maxio runs the model on your machine. It works with the network cable unplugged.
              </p>
            </div>
            <div className="table-wrap">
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

        <section className="band" id="hardware">
          <VramPicker />
        </section>

        <section className="band band-alt" id="roadmap">
          <div className="inner">
            <h2>Where maxio is going</h2>
            <ol className="roadmap">
              {ROADMAP.map((step) => (
                <li key={step.when} className={step.now ? "is-now" : undefined}>
                  <span className="when">{step.when}</span>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section className="band cta" id="waitlist">
          <div className="inner cta-inner">
            <h2>Wake your rig up</h2>
            <p>Get early access when the first version of maxio is ready for Windows.</p>
            <WaitlistForm />
          </div>
        </section>
      </main>

      <footer className="site-footer">
        <div className="inner">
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
