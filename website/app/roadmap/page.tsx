import type { Metadata } from "next";
import { RoadmapRail, StatusPill } from "../../components/Roadmap";
import { SiteFooter, X_URL, XLogo } from "../../components/SiteFooter";
import { Wordmark } from "../../components/Wordmark";
import { CLOSING, IN_ALPHA_TODAY, LEAD, PHASES, STATUS_LABEL, STATUS_ORDER, type Phase } from "../../data/roadmap";

const TITLE = "maxio roadmap · Where maxio is going";
const DESCRIPTION =
  "maxio grows in five phases, from a daily companion on your desktop to maxio 1.0, an app store for your GPU, the maxio Grid and an open network. Dates are estimates, not promises.";
const PREVIEW = { url: "/og.jpg", width: 1200, height: 630, alt: "maxio: private AI that lives on your desktop and runs on your own GPU" };

export const metadata: Metadata = {
  title: TITLE,
  description: DESCRIPTION,
  alternates: { canonical: "/roadmap/" },
  // A page that sets openGraph replaces the whole block from the layout, so the picture is named again here.
  openGraph: {
    type: "website",
    url: "/roadmap/",
    siteName: "maxio",
    title: TITLE,
    description: DESCRIPTION,
    locale: "en_US",
    images: [PREVIEW],
  },
  twitter: {
    card: "summary_large_image",
    site: "@maxioservices",
    title: TITLE,
    description: DESCRIPTION,
    images: [PREVIEW],
  },
};

function OpensWhen({ phase }: { phase: Phase }) {
  const next = PHASES[PHASES.indexOf(phase) + 1];
  if (!next || !phase.opensNext) return null;
  return (
    <aside className="rm-opens">
      <h3>Phase {next.key} opens when</h3>
      <p>{phase.opensNext}</p>
    </aside>
  );
}

export default function RoadmapPage() {
  const withCards = PHASES.filter((p) => p.features.length > 0);
  const textOnly = PHASES.filter((p) => p.features.length === 0);

  return (
    <>
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="site-header">
        <div className="container header-inner">
          <a className="header-brand" href="/" aria-label="maxio home">
            <Wordmark className="wordmark" tone="light" />
          </a>
          <nav className="header-nav" aria-label="Main">
            <a href="/#apps">Apps</a>
            <a href="/#how">How it works</a>
            <a href="/#privacy">Privacy</a>
            <a href="/roadmap/" aria-current="page">
              Roadmap
            </a>
            <a href="/#faq">FAQ</a>
            <a href="/download/">Download</a>
          </nav>
          <a className="btn btn-primary btn-small" href={X_URL} target="_blank" rel="noopener noreferrer">
            <XLogo /> Follow on X
          </a>
        </div>
      </header>

      <main id="main" className="section rm">
        <div className="container rm-wrap">
          <div className="rm-intro">
            <p className="kicker rm-eyebrow">Roadmap</p>
            <h1 className="rm-title">Where maxio is going</h1>
            <p className="section-lede">{LEAD}</p>
            <ul className="rm-legend" aria-label="Status legend">
              {STATUS_ORDER.map((s) => (
                <li key={s}>
                  <StatusPill status={s} />
                </li>
              ))}
            </ul>
          </div>

          <RoadmapRail />

          <div className="rm-panel rm-alpha">
            <div className="rm-alpha-head">
              <h2>In the alpha today</h2>
              <StatusPill status="shipped" />
            </div>
            <ul className="rm-chips">
              {IN_ALPHA_TODAY.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>

          {withCards.map((phase) => (
            <section key={phase.key} className="rm-phase" id={`phase-${phase.key.toLowerCase()}`}>
              <div className="rm-phase-head">
                <div className="rm-phase-copy">
                  <p className="kicker">
                    Phase {phase.key} · {STATUS_LABEL[phase.status]}
                  </p>
                  <h2>{phase.title}</h2>
                  <p className="rm-phase-summary">{phase.summary}</p>
                </div>
                <OpensWhen phase={phase} />
              </div>
              <div className="rm-cards">
                {phase.features.map((f) => (
                  <article key={f.title} className={`rm-card${f.status === "building" ? " is-building" : ""}`}>
                    <div className="rm-card-top">
                      <StatusPill status={f.status} />
                      {phase.current && f.version && <span className="rm-version">{f.version}</span>}
                    </div>
                    <h3>{f.title}</h3>
                    <p>{f.body}</p>
                    {f.example && <p className="rm-example">{f.example}</p>}
                  </article>
                ))}
              </div>
            </section>
          ))}

          <div className="rm-phase rm-later">
            {textOnly.map((phase) => (
              <section key={phase.key} id={`phase-${phase.key.toLowerCase()}`}>
                <p className="kicker">
                  Phase {phase.key} · {STATUS_LABEL[phase.status]}
                </p>
                <h2>{phase.title}</h2>
                <p className="rm-phase-summary">{phase.summary}</p>
                <OpensWhen phase={phase} />
              </section>
            ))}
          </div>

          <div className="rm-panel rm-closing">
            {CLOSING.map((c) => (
              <div key={c.title}>
                <h2>{c.title}</h2>
                <p>{c.body}</p>
              </div>
            ))}
          </div>
        </div>
      </main>

      <SiteFooter />
    </>
  );
}
