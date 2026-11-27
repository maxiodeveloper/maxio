# maxio brand kit

Shared visual identity for the website (`website/`) and the desktop app.

| File | What it is |
| --- | --- |
| `tokens.css` | CSS custom properties (`--mx-*`): colors, heat ramp, type, scale, radii |
| `tokens.ts` | The same tokens for TypeScript, plus `heatAt(load)` for GPU gauges |
| `logo/maxio-mark.svg` | App icon / favicon: the power-gauge mark on a dark tile |
| `logo/maxio-wordmark.svg` | Wordmark; "io" is drawn as the power symbol |

Rules of thumb:

- Base UI is cold: `--mx-void`, `--mx-surface`, `--mx-line`, `--mx-text`, `--mx-muted`.
- The heat ramp is the signature. Use it for the logo, load gauges and one key moment per screen, not for every button.
- Market green/red (`--mx-up`, `--mx-down`) are data colors only, never brand accents.
- Font: Archivo with the width axis. Load it with
  `https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,300..900&display=swap`.
  Condensed (`font-stretch: 68%`) for idle states, expanded (`125%`) for maxed-out states and headlines.
- Numbers in tables and tickers: `font-variant-numeric: tabular-nums`.
- If the app is not written in TypeScript, copy the hex values from `tokens.css`; it is the source of truth.
