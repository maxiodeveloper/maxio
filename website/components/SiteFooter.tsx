import { FinDivider } from "./Ornaments";
import { Wordmark } from "./Wordmark";

export const X_URL = "https://x.com/maxioservices";
export const DISCORD_URL = "https://discord.gg/qaU6WCmEbb"; // permanent invite to the maxio server

export function XLogo() {
  return (
    <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true">
      <path
        fill="currentColor"
        d="M18.244 2.25h3.308l-7.227 8.26 8.502 11.24H16.17l-5.214-6.817L4.99 21.75H1.68l7.73-8.835L1.254 2.25H8.08l4.713 6.231zm-1.161 17.52h1.833L7.084 4.126H5.117z"
      />
    </svg>
  );
}

const COLUMNS: Array<{ title: string; links: Array<[string, string]> }> = [
  {
    title: "Product",
    links: [
      ["Download", "/download"],
      ["Apps", "/#apps"],
      ["Trading desk", "/#desk"],
      ["How it works", "/#how"],
      ["Earn and spend", "/#earn"],
    ],
  },
  {
    title: "Trust",
    links: [
      ["Privacy", "/#privacy"],
      ["Hardware", "/#hardware"],
      ["Roadmap", "/#roadmap"],
      ["FAQ", "/#faq"],
    ],
  },
  {
    title: "Follow",
    links: [
      ["X (Twitter)", X_URL],
      ["Discord", DISCORD_URL],
    ],
  },
];

export function SiteFooter() {
  return (
    <>
      <section className="cta" id="follow">
        <FinDivider className="cta-fins" />
        <div className="container cta-inner">
          <div>
            <h2>Put your rig to work.</h2>
            <p>The Windows alpha is ready to download. Follow @maxioservices on X or join the Discord for what comes next.</p>
          </div>
          <div style={{ display: "flex", gap: 12, flexWrap: "wrap" }}>
            <a className="btn btn-primary btn-large" href="/download/">
              Download for Windows
            </a>
            <a className="btn btn-outline btn-large" href={X_URL} target="_blank" rel="noopener noreferrer">
              <XLogo /> Follow @maxioservices
            </a>
            <a className="btn btn-outline btn-large" href={DISCORD_URL} target="_blank" rel="noopener noreferrer">
              Join the Discord
            </a>
          </div>
        </div>
      </section>

      <footer className="site-footer">
        <div className="container footer-grid">
          <div className="footer-brand">
            <Wordmark className="footer-wordmark" />
            <p>Max out your machine. One app that unlocks what your PC can do, running on hardware you already own.</p>
          </div>
          {COLUMNS.map((col) => (
            <nav key={col.title} className="footer-col" aria-label={col.title}>
              <h3>{col.title}</h3>
              {col.links.map(([label, href]) => (
                <a
                  key={href}
                  href={href}
                  {...(href.startsWith("http") ? { target: "_blank", rel: "noopener noreferrer" } : {})}
                >
                  {label}
                </a>
              ))}
            </nav>
          ))}
        </div>
        <div className="container footer-legal">
          <p>
            maxio helps you analyze the market. It does not give financial advice, and nothing it says is a signal to buy
            or sell.
          </p>
          <p>© 2026 maxio</p>
        </div>
      </footer>
    </>
  );
}
