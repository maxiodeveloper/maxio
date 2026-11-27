/**
 * maxio brand tokens (TypeScript). Shared by the website and the desktop app.
 * Keep in sync with tokens.css.
 */
export const color = {
  void: "#0b1018",
  surface: "#121925",
  surface2: "#182131",
  line: "#243044",
  text: "#e6ebf2",
  muted: "#8b97aa",
  faint: "#566278",
  up: "#3ddc97",
  down: "#ff5c7a",
  warn: "#ffd25a",
} as const;

/** Ironbow thermal ramp, cold to white-hot. Index = heat level. */
export const heat = ["#241a4d", "#8a2a8c", "#e2445c", "#f7801e", "#ffd25a", "#fff4d4"] as const;
export const accent = heat[3];

export const font = {
  family: `"Archivo", "Segoe UI", system-ui, -apple-system, sans-serif`,
  /** font-stretch values: condensed reads as idle, expanded as maxed out */
  width: { idle: 68, body: 100, max: 125 },
} as const;

/** Map a load value 0..1 to a color on the heat ramp. Use for GPU gauges. */
export function heatAt(load: number): string {
  const t = Math.min(1, Math.max(0, load)) * (heat.length - 1);
  const i = Math.min(heat.length - 2, Math.floor(t));
  const f = t - i;
  const a = hex(heat[i]);
  const b = hex(heat[i + 1]);
  const mix = a.map((v, k) => Math.round(v + (b[k] - v) * f));
  return `rgb(${mix[0]} ${mix[1]} ${mix[2]})`;
}

function hex(h: string): [number, number, number] {
  const n = parseInt(h.slice(1), 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}
