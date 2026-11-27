import { FinDivider } from "./Ornaments";
import { WaitlistForm } from "./WaitlistForm";
import { Wordmark } from "./Wordmark";

const COLUMNS: Array<{ title: string; links: Array<[string, string]> }> = [
  {
    title: "Product",
    links: [
      ["Apps", "#apps"],
      ["Trading desk", "#desk"],
      ["How it works", "#how"],
      ["Earn and spend", "#earn"],
    ],
  },
  {
    title: "Trust",
    links: [
      ["Privacy", "#privacy"],
      ["Hardware", "#hardware"],
      ["Roadmap", "#roadmap"],
      ["FAQ", "#faq"],
    ],
  },
];

export function SiteFooter() {
  return (
    <>
      <section className="cta" id="waitlist">
        <FinDivider className="cta-fins" />
        <div className="container cta-inner">
          <div>
            <h2>Put your rig to work.</h2>
            <p>Get early access when the first version of maxio is ready for Windows.</p>
          </div>
          <WaitlistForm />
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
                <a key={href} href={href}>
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
