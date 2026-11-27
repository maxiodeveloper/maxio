import type { CSSProperties } from "react";

/** A glossy coin with the power mark stamped on it. Pure CSS + SVG. */
export function Token({
  variant = "heat",
  size = 96,
  className = "",
  style,
}: {
  variant?: "heat" | "graphite" | "pearl";
  size?: number;
  className?: string;
  style?: CSSProperties;
}) {
  return (
    <div
      className={`token token-${variant} ${className}`}
      style={{ ...style, ["--size" as string]: `${size}px` }}
      aria-hidden="true"
    >
      <div className="token-face">
        <svg viewBox="0 0 64 64">
          <g fill="none" stroke="currentColor" strokeWidth="5" strokeLinecap="round">
            <path d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
            <path d="M32 11 V33" />
          </g>
        </svg>
      </div>
    </div>
  );
}
