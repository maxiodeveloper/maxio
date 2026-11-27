# maxio app redesign: "light core"

Approved by Prasda on 27 Nov 2026. This folder is the handoff for rebuilding the desktop app UI (NiceGUI + pywebview) in this design. Open the `.html` files in a browser to see each screen; `screens/` has PNG renders at 2x.

| File | What it is |
| --- | --- |
| `home.html` | Home screen: the core and every app around it on the X and Y axes |
| `private-ai.html` | Private AI opened |
| `pc-score.html` | PC Score opened |
| `core.js` | Draws the core and the app forms on a `<canvas>`. Reuse it as is |
| `ui.css` | Fonts, colour tokens, type scale and the few shared controls |
| `fonts/` | Geist and Geist Mono (variable woff2, Latin) + `OFL.txt` licence |
| `mark.png` | Logo mark for the mockups only. In the app keep using `brand/logo/` |
| `screens/*.png` | Renders of the three screens |

## The concept

- **The core** in the centre is maxio itself: an iris of thousands of fine light filaments and particles around a dark pupil, in the brand heat ramp (white-hot inside, orange and red, purple at the edge).
- **Each app is an abstract light form**, placed in the flat screen plane on the X and Y axes around the core. No moons, no 3D orbits.
  - X axis: PC Score (left) and Private AI (right) closest to the core; Earn mode (far left) and On-chain guard (far right).
  - Y axis: Trading desk (top) and Creative studio (bottom).
  - Ready apps glow in heat colours and are linked to the core by a stream of light. Apps not released yet are faint grey with a dashed link. When an app ships, switch it from `state: 'soon'` to `'ready'` and draw a stream instead of a dashed link.
  - One form per app, so each is recognisable everywhere (home, header, avatars): `burst` PC Score, `swirl` Private AI, `grid` Trading desk, `bloom` Creative studio, `shield` On-chain guard, `spark` Earn mode.
- **Opening an app**: the header becomes the navigation. A mini core at the far left is the Home button, then every app as a small form + label in home-screen order; the open app is bold with its form a little larger. The open app's form also appears large inside the screen (Private AI: top of the right panel; PC Score: left of the score) and as the assistant's avatar in chat.
- No animated background. The only allowed motion is optional and slow: the core may redraw with `intensity` 0.6 to 1.2 following GPU load (at most every few seconds), and the Private AI avatar may pulse while an answer is generating.

## Fonts (replaces Archivo in the app UI)

- **Geist** for all UI text, **Geist Mono** for numbers, telemetry and small uppercase labels.
- Both are bundled in `fonts/` and loaded with `@font-face` in `ui.css` (no network; the app works offline). Source: Google Fonts / github.com/vercel/geist-font, SIL Open Font License 1.1. Ship `OFL.txt` with the app.
- The wordmark "maxio" in the logo stays as it is (brand asset); only the UI text changes.

| Use | Font | Size / weight | Notes |
| --- | --- | --- | --- |
| Big score | Geist | 112 px / 250 | letter-spacing -0.045em, heat gradient text (`.heat-text`) |
| Screen greeting / H1 | Geist | 26 px / 600 | letter-spacing -0.02em |
| Panel titles / H2 | Geist | 16 px / 600 | |
| Body, chat | Geist | 15 px / 400 | line-height 1.65 |
| Small text | Geist | 13 px / 400 | |
| Labels | Geist Mono | 11 px / 500 | uppercase, letter-spacing .08em, colour `--ui-faint` |
| Numbers, telemetry | Geist Mono | 12 to 22 px | `font-variant-numeric: tabular-nums` |
| Nav items | Geist | 13 px / 400, active 600 | |

## Colours

All in `ui.css` as `--ui-*` variables. Background `#05070b`, hairlines `#1a2232`, raised surfaces (inputs, user chat bubble, selected chat) `#111723`, text `#e6ebf2` / `#c4ccd8`, muted `#8b97aa`, faint `#6f7b90`. Heat ramp `#241a4d #8a2a8c #e2445c #f7801e #ffd25a #fff4d4` is used only for light: the core, ready forms, streams, the score and the primary button. Green `#3ddc97` only for "offline" and "smooth"; yellow `#ffd25a` for "usable".

Panels have no fill and no shadow: they are separated by 1 px hairlines so the light forms stay the only bright things on screen. Buttons are pills (radius 999 px); the primary button is the heat gradient, everything else outlined.

## Layout (window 1440 x 900, scale proportionally)

- **Home**: core centred at (720, 470), drawn with `scale: .85`. Forms on the X axis at x = 150, 380, 1060, 1290; on the Y axis at y = 166 and 770. Ready forms radius 38 to 40, coming forms 24 to 28. Labels centred under each form (Trading desk to the right of its form). Greeting top left, rig name and live telemetry top right, legend bottom left, the "not financial advice" line bottom right.
- **Opened app header**: 72 px tall, bottom hairline. Mini core at (52, 36), `scale: .11`, 650 fibres. Nav forms at x = 122, 262, 402, 558, 728, 896 (radius 8 to 11), labels 12 px right of each form. Live telemetry + "Offline" on the right.
- **Private AI**: chat list 260 px | chat (title bar 60 px, messages, composer) | side panel 300 px with the swirl form (radius 54), model name, three stats (tok/s, context, bytes sent), Memory list, Attached files.
- **PC Score**: burst form radius 170 at (300, 470); score block at x 560; three sub-scores as light streams 420 px long at full scale (2,100 points), one row per part; right column 334 px with actions, "What this rig can run" and History.

## Building it in NiceGUI

- Serve this folder's `fonts/`, `ui.css` and `core.js` as static files (`app.add_static_files`) and add them to the page head (`ui.add_head_html`).
- Each canvas is a plain `<canvas>` element (`ui.element('canvas')` or `ui.html`); call `MaxioCore.create(...)` and the draw functions from `ui.run_javascript` after `document.fonts.ready`. Drawing is deterministic for a given `seed`, so screens look identical every launch.
- The full home core (2,600 fibres) draws in well under a second on a normal PC. If needed, render it once to an image (`canvas.toDataURL()`) and cache it.

## Sample data

Everything in the mockups is example content in English: the user "Mark", the chat, the memory items, the history rows, "+14 since last run" and the "What this rig can run" table. Show real values from the app, and hide a block the app has no data for yet rather than inventing it.
