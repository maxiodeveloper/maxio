import type { Metadata } from "next";
import releases from "../../../release/releases.json";
import { ChipIcon, FinDivider, Glyphs } from "../../components/Ornaments";
import { SiteFooter, X_URL, XLogo } from "../../components/SiteFooter";
import { Wordmark } from "../../components/Wordmark";

// The list in release/releases.json (newest first) is the single source for this page:
// adding a release there and deploying the site publishes its download and change log.
type Release = {
  version: string;
  date: string;
  stage: string;
  file: string;
  size: number;
  sha256: string;
  summary: string;
  changes: string[];
};

const ALL = releases as Release[];
const LATEST = ALL[0];
const EARLIER = ALL.slice(1);

const DOWNLOAD_TITLE = `Download maxio ${LATEST.version} for Windows`;
const PREVIEW = { url: "/og.jpg", width: 1200, height: 630, alt: "maxio: private AI that lives on your desktop and runs on your own GPU" };

export const metadata: Metadata = {
  title: DOWNLOAD_TITLE,
  description: "Download the maxio installer for Windows 10 and 11. See what is new in each version.",
  alternates: { canonical: "/download/" },
  // A page that sets openGraph replaces the whole block from the layout, so the picture is named again here.
  openGraph: {
    type: "website",
    url: "/download/",
    siteName: "maxio",
    title: DOWNLOAD_TITLE,
    description: LATEST.summary,
    locale: "en_US",
    images: [PREVIEW],
  },
  twitter: {
    card: "summary_large_image",
    site: "@maxioservices",
    title: DOWNLOAD_TITLE,
    description: LATEST.summary,
    images: [PREVIEW],
  },
};

const fileUrl = (r: Release) => `/downloads/${r.file}`;
const megabytes = (bytes: number) => `${Math.round(bytes / 1_000_000)} MB`;
const longDate = (iso: string) =>
  new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

const NEEDS: Array<[string, string]> = [
  ["System", "Windows 10 or 11, 64-bit"],
  ["Graphics card", "AMD, NVIDIA or Intel with 6 GB of video memory or more"],
  ["Disk space", "About 6 GB for the first AI model, more for each tool you switch on"],
  ["Account", "None"],
];

const STEPS = [
  {
    title: "Run the installer",
    body: "It installs for your Windows user only. No administrator prompt, and it uninstalls cleanly from Settings.",
  },
  {
    title: "Pass the Windows warning",
    body: "This alpha is not code-signed yet, so Windows shows “Windows protected your PC”. Choose More info, then Run anyway.",
  },
  {
    title: "Let maxio fetch its AI model",
    body: "On first use maxio downloads the model that fits your card, about 5 GB, and checks it against a fixed fingerprint.",
  },
];

export default function DownloadPage() {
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
            <a href="/roadmap/">Roadmap</a>
            <a href="/#faq">FAQ</a>
            <a href="/download" aria-current="page">
              Download
            </a>
          </nav>
          <a className="btn btn-primary btn-small" href={X_URL} target="_blank" rel="noopener noreferrer">
            <XLogo /> Follow on X
          </a>
        </div>
      </header>

      <main id="main">
        <section className="section section-dark dl-hero">
          <div className="container dl-hero-grid">
            <div className="dl-hero-copy">
              <p className="badge">
                Version {LATEST.version} · {LATEST.stage} · {longDate(LATEST.date)}
              </p>
              <h1 className="dl-title">Download maxio for Windows</h1>
              <p className="section-lede">{LATEST.summary}</p>
              <div className="dl-actions">
                <a className="btn btn-primary btn-large" href={fileUrl(LATEST)} download>
                  Download {megabytes(LATEST.size)}
                </a>
                <a className="btn btn-outline btn-large" href="#whats-new">
                  What&apos;s new
                </a>
              </div>
              <p className="dl-file">
                {LATEST.file} · served from maxio.services
                <br />
                SHA-256 <code>{LATEST.sha256}</code>
              </p>
            </div>
            <dl className="dl-needs">
              {NEEDS.map(([label, value]) => (
                <div key={label}>
                  <dt>{label}</dt>
                  <dd>{value}</dd>
                </div>
              ))}
            </dl>
          </div>
          <FinDivider className="specs-fins" />
        </section>

        <section className="section" id="install">
          <div className="container">
            <div className="section-head">
              <p className="kicker">Install</p>
              <h2>Three steps, about five minutes.</h2>
              <p className="section-lede">
                AI models are not inside the installer. maxio downloads the ones your hardware can run, then works
                offline.
              </p>
            </div>
            <ol className="steps dl-steps">
              {STEPS.map((step, i) => (
                <li className="step" key={step.title}>
                  <div className="step-top">
                    <ChipIcon>{Glyphs.download}</ChipIcon>
                    <span className="step-num">{i + 1}</span>
                  </div>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                </li>
              ))}
            </ol>
            <p className="note dl-note">
              Some antivirus tools restrict programs that are not signed yet. If the AI engine does not start, mark
              maxio.exe and llama-server.exe as trusted. A signed installer is planned before the public release.
            </p>
          </div>
        </section>

        <section className="section section-tint" id="whats-new">
          <div className="container">
            <div className="section-head">
              <p className="kicker">Change log</p>
              <h2>What&apos;s new in {LATEST.version}</h2>
              <p className="section-lede">Released {longDate(LATEST.date)}.</p>
            </div>
            <div className="card dl-log">
              <ul>
                {LATEST.changes.map((change) => (
                  <li key={change}>{change}</li>
                ))}
              </ul>
            </div>

            {EARLIER.length > 0 && (
              <div className="dl-earlier">
                <h3>Earlier versions</h3>
                {EARLIER.map((r) => (
                  <details className="card dl-log" key={r.version}>
                    <summary>
                      <span>
                        {r.version} · {r.stage} · {longDate(r.date)}
                      </span>
                      <a href={fileUrl(r)} download>
                        Download {megabytes(r.size)}
                      </a>
                    </summary>
                    <p>{r.summary}</p>
                    <ul>
                      {r.changes.map((change) => (
                        <li key={change}>{change}</li>
                      ))}
                    </ul>
                  </details>
                ))}
              </div>
            )}
          </div>
        </section>
      </main>

      <SiteFooter />
    </>
  );
}
