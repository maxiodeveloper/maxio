import { useId } from "react";

/**
 * The maxio mark: "the rising m". The two arches of a lowercase m step upward,
 * like GPU load climbing from idle to full, coloured cold (left) to hot (right).
 * Source of truth: brand/kit/ (see brand/kit/README.md).
 */
export const RISING_M_PATH = "M31 92 V68 A14.5 14.5 0 0 1 60 68 V92 M60 68 V46 A14.5 14.5 0 0 1 89 46 V92";

// The heat ramp on dark backgrounds, and a deeper one for white (yellow is too pale on white).
const RAMP_DARK = ["#7a2a8f", "#e2445c", "#f7801e", "#ffd25a"];
const RAMP_LIGHT = ["#5e1f78", "#c7304f", "#e5680c", "#f39a1e"];
const OFFSETS_DARK = [0, 0.38, 0.7, 1];
const OFFSETS_LIGHT = [0, 0.4, 0.75, 1];

type Tone = "dark" | "light";

/** The rising-m mark on its own, cropped tight to the glyph (71 x 67). */
export function Mark({ className, tone = "dark" }: { className?: string; tone?: Tone }) {
  const id = useId();
  const ramp = tone === "light" ? RAMP_LIGHT : RAMP_DARK;
  const offsets = tone === "light" ? OFFSETS_LIGHT : OFFSETS_DARK;
  return (
    <svg className={className} viewBox="24.5 25 71 67" aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="24" y1="92" x2="96" y2="25" gradientUnits="userSpaceOnUse">
          {ramp.map((c, i) => (
            <stop key={c} offset={offsets[i]} stopColor={c} />
          ))}
        </linearGradient>
      </defs>
      <path d={RISING_M_PATH} fill="none" stroke={`url(#${id})`} strokeWidth="13" />
    </svg>
  );
}

/**
 * Logo lockup: mark + "maxio" set in Archivo Bold at width 112%.
 * Size it with font-size on the className; the text colour follows `color`.
 */
export function Wordmark({ className, tone = "dark" }: { className?: string; tone?: Tone }) {
  return (
    <span className={`lockup${className ? ` ${className}` : ""}`}>
      <Mark className="lockup-mark" tone={tone} />
      <span className="lockup-text">maxio</span>
    </span>
  );
}

/** Kept for the hero's power button: the mark greys out when the rig is idle. */
export const PowerMark = Mark;
