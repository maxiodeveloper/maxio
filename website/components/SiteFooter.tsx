import { WaitlistForm } from "./WaitlistForm";
import { Wordmark } from "./Wordmark";

const SWATCHES = ["#0b1018", "#241a4d", "#8a2a8c", "#e2445c", "#f7801e", "#ffd25a", "#fff4d4", "#e6ebf2"];

function MarkGlyph() {
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <g fill="none" stroke="currentColor" strokeWidth="6" strokeLinecap="round">
        <path d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
        <path d="M32 11 V33" />
      </g>
    </svg>
  );
}

export function SiteFooter() {
  return (
    <>
      <section className="cta" id="waitlist">
        <div className="inner cta-inner" data-progress="enter">
          <h2 className="cta-title">Wake your rig up.</h2>
          <p>Get early access when the first version of maxio is ready for Windows.</p>
          <WaitlistForm />
        </div>
      </section>

      <footer className="site-footer">
        <Notch />
        <div className="inner">
          <div className="swatches" aria-hidden="true">
            {SWATCHES.map((c, i) => (
              <span key={c} style={{ background: c, color: i < 4 ? "#e6ebf2" : "#0b1018" }}>
                <MarkGlyph />
              </span>
            ))}
          </div>
          <div className="footer-grid">
            <div className="footer-brand">
              <Wordmark className="footer-wordmark" />
              <p>
                maxio helps you analyze the market. It does not give financial advice, and nothing it says is a signal to
                buy or sell.
              </p>
              <p className="fine">© 2026 maxio</p>
            </div>
            <nav className="footer-links" aria-label="Footer">
              <a href="#how">How it works</a>
              <a href="#desk">The app</a>
              <a href="#why">Why local</a>
              <a href="#waitlist">Waitlist</a>
            </nav>
            <p className="footer-line">
              Max out
              <br />
              your machine.
            </p>
          </div>
        </div>
        <div className="footer-peek" aria-hidden="true">
          <Wordmark className="peek-mark" />
        </div>
      </footer>
    </>
  );
}

/** Section edge with a soft V notch, filled with the colour of the section above. */
export function Notch({ className = "" }: { className?: string }) {
  return (
    <svg className={`notch ${className}`} viewBox="0 0 1440 60" preserveAspectRatio="none" aria-hidden="true">
      <path d="M0 0 H1440 V18 H800 C770 18 752 56 720 56 C688 56 670 18 640 18 H0 Z" />
    </svg>
  );
}
