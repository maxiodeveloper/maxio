# maxio brand kit

Shared visual identity for the website (`website/`) and the desktop app.

| File | What it is |
| --- | --- |
| `tokens.css` | CSS custom properties (`--mx-*`): colors, heat ramp, type, scale, radii |
| `tokens.ts` | The same tokens for TypeScript, plus `heatAt(load)` for GPU gauges |
| `kit/` | **Brand kit v2 (current logo, "the rising m")**: PNGs for X, lockups, marks, brand board, SVG sources. See `kit/README.md` |
| `logo/maxio-mark.svg` | App icon / favicon: the rising m on a dark tile (same as `website/app/icon.svg`) |
| `logo/maxio-wordmark.svg` | Old v1 wordmark (power symbol), still used by the desktop app until it is switched |

Rules of thumb:

- Base UI is cold: `--mx-void`, `--mx-surface`, `--mx-line`, `--mx-text`, `--mx-muted`.
- The heat ramp is the signature. Use it for the logo, load gauges and one key moment per screen, not for every button.
- Market green/red (`--mx-up`, `--mx-down`) are data colors only, never brand accents.
- Font: Archivo with the width axis. Load it with
  `https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..900&display=swap`.
  Condensed (`font-stretch: 68%`) for idle states, expanded (`125%`) for maxed-out states and headlines.
- Numbers in tables and tickers: `font-variant-numeric: tabular-nums`.
- If the app is not written in TypeScript, copy the hex values from `tokens.css`; it is the source of truth.
