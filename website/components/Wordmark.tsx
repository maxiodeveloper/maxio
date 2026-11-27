import { useId } from "react";

/** The maxio wordmark. "io" is drawn as the power symbol in the heat ramp. */
export function Wordmark({ className }: { className?: string }) {
  const id = useId();
  return (
    <svg className={className} viewBox="0 -4 245 70" aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="194" y1="60" x2="240" y2="0" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#8a2a8c" />
          <stop offset="0.35" stopColor="#e2445c" />
          <stop offset="0.7" stopColor="#f7801e" />
          <stop offset="1" stopColor="#ffd25a" />
        </linearGradient>
      </defs>
      <g fill="none" stroke="currentColor" strokeWidth="10" strokeLinecap="round" strokeLinejoin="round">
        <path d="M5 60 V28 A13 13 0 0 1 31 28 V60 M31 28 A13 13 0 0 1 57 28 V60" />
        <circle cx="97" cy="37.5" r="22.5" />
        <path d="M119.5 15 V60" />
        <path d="M137 15 L177 60 M177 15 L137 60" />
      </g>
      <g fill="none" stroke={`url(#${id})`} strokeWidth="10" strokeLinecap="round">
        <path d="M229.9 19.07 A22.5 22.5 0 1 1 204.1 19.07" />
        <path d="M217 2 V36" />
      </g>
    </svg>
  );
}

/** The power-gauge mark on its own (no tile). */
export function PowerMark({ className }: { className?: string }) {
  const id = useId();
  return (
    <svg className={className} viewBox="0 0 64 64" aria-hidden="true">
      <defs>
        <linearGradient id={id} x1="10" y1="56" x2="54" y2="8" gradientUnits="userSpaceOnUse">
          <stop offset="0" stopColor="#8a2a8c" />
          <stop offset="0.35" stopColor="#e2445c" />
          <stop offset="0.7" stopColor="#f7801e" />
          <stop offset="1" stopColor="#ffd25a" />
        </linearGradient>
      </defs>
      <g fill="none" stroke={`url(#${id})`} strokeWidth="6" strokeLinecap="round">
        <path d="M41.75 21.07 A17 17 0 1 1 22.25 21.07" />
        <path d="M32 11 V33" />
      </g>
    </svg>
  );
}
