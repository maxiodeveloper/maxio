import { PHASES, STATUS_LABEL, type Status } from "../data/roadmap";

export function StatusPill({ status }: { status: Status }) {
  return (
    <span className={`rm-pill rm-pill-${status}`}>
      <i aria-hidden="true" />
      {STATUS_LABEL[status]}
    </span>
  );
}

/** The five phases as one rail; the current phase carries the heat gradient. */
export function RoadmapRail({ linked = false }: { linked?: boolean }) {
  return (
    <ol className="rm-rail" aria-label="Roadmap phases">
      {PHASES.map((p) => {
        const label = p.current ? `Phase ${p.key} · Now` : `Phase ${p.key}`;
        const body = (
          <>
            <span className="rm-rail-key">{label}</span>
            <span className="rm-rail-title">{p.title}</span>
            <span className="rm-rail-when">{p.when}</span>
          </>
        );
        return (
          <li key={p.key} className={p.current ? "is-current" : undefined} aria-current={p.current ? "step" : undefined}>
            {linked ? <a href={`/roadmap/#phase-${p.key.toLowerCase()}`}>{body}</a> : body}
          </li>
        );
      })}
    </ol>
  );
}
