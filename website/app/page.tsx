import { Desk } from "../components/Desk";
import { Hero } from "../components/Hero";
import { Pillars } from "../components/Pillars";
import { Notch, SiteFooter } from "../components/SiteFooter";
import { SmoothScroll } from "../components/SmoothScroll";
import { Steps } from "../components/Steps";
import { Wordmark } from "../components/Wordmark";

export default function Home() {
  return (
    <>
      <SmoothScroll />

      <div className="preloader" aria-hidden="true">
        <svg viewBox="0 0 64 64">
          <g fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round">
            <path className="pl-ring" pathLength={100} d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
            <path className="pl-bar" pathLength={100} d="M32 11 V33" />
          </g>
        </svg>
      </div>

      <a className="skip" href="#main">
        Skip to content
      </a>

      <header className="site-header">
        <nav className="header-nav" aria-label="Main">
          <a href="#how">How it works</a>
          <a href="#desk">The app</a>
          <a href="#why">Why local</a>
        </nav>
        <a className="header-brand" href="#top" aria-label="maxio home">
          <Wordmark className="wordmark" />
        </a>
        <a className="btn-tag btn-tag-small" href="#waitlist">
          Get early access
        </a>
      </header>

      <main id="main">
        <Hero />

        <section className="showcase" id="desk">
          <div className="inner showcase-head">
            <h2>Your morning, read for you</h2>
            <p>Pick a coin. maxio has already read the news, scored the mood and looked at your chart.</p>
          </div>
          <div className="inner">
            <Desk />
          </div>
        </section>

        <div className="edge edge-to-light">
          <Notch />
        </div>
        <Steps />
        <div className="edge edge-to-dark">
          <Notch />
        </div>

        <Pillars />
      </main>

      <SiteFooter />
    </>
  );
}
