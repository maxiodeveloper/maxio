# maxio app

The maxio desktop app, written in Python. The UI is NiceGUI in a native window
(pywebview / WebView2), styled from `../brand/tokens.css`.

Milestones done:

- **M1 Hello rig**: the Rig tab reads the PC locally and shows GPU, VRAM, CPU, RAM,
  Windows version and the VRAM tier (same wording as the website).
- **M2 Local AI**: the Private AI tab downloads a pinned llama.cpp Vulkan build and a
  chat model picked by VRAM (Qwen3 8B on 8 GB cards, Qwen3 4B below), checks both
  against SHA-256, runs `llama-server` on 127.0.0.1 and chats with it. Works on AMD
  and NVIDIA without CUDA, and keeps working with Wi-Fi off.
- **M3 PC Score**: a ~45-second benchmark (CPU one core and all cores, memory, and the
  GPU running the AI model), a score, the maxio apps this rig can run, and a 1200x675
  card saved as PNG to `Pictures\maxio\`. Plus the new "rising m" logo and app icon.
- **M4 Private AI, full**: many chats (stored in `chats.db`, titled from the first
  question), long-term memory across chats (facts about the user, extracted locally
  after each question, visible and deletable in the Memory panel), and PDF reading:
  questions use the best-matching pages (BM25), "summarize this" reads the whole
  document section by section and then combines the notes. The 36-page Ethereum
  whitepaper summarizes offline in about 3.5 minutes on an RX 6650 XT.

- **M5 Morning brief** (Trading desk, part 1): every morning the app reads the last 24
  hours of crypto news from six official RSS feeds (CoinDesk, Cointelegraph, Decrypt,
  Bitcoin Magazine, The Defiant, The Block) and the local model writes 2 or 3 points
  and a news tone (-2 to +2) for up to 5 chosen coins, plus a market overview. Runs at
  06:30 through a Windows scheduled task the user switches on in the app, or by itself
  when the window is open after 06:00. Takes about 20 s on an RX 6650 XT.
  `python -m maxio.desk` makes one by hand. "Save image" exports a 1200x675 card for X.
  The tone describes the news, never the price, and advice-like lines are dropped.
- **M6 Chart reader** (Trading desk, part 2): paste a chart screenshot (Ctrl+V), drop it or
  pick a file, and maxio explains it: what it shows, swings, trend, the pattern, support and
  resistance, and visible indicators, in about 12 to 16 seconds on an RX 6650 XT. Small vision
  models describe charts well but misjudge their geometry, so maxio measures the shape itself
  (`maxio/desk/shape.py`: candles found by colour, swings, then the pattern by fixed rules:
  head and shoulders, breakout and breakdown, range, double top and bottom, ascending and
  descending triangles, trends). The vision model (Qwen3-VL 4B on 8 GB cards, 8B from 12 GB)
  reads only the price axis and writes the explanation. Screenshots without green/red candles
  are read by the model alone, in two steps. Every answer ends with "Not financial advice" and
  advice-like sentences are dropped. Chat and vision models take turns in VRAM. Readings stay
  in `charts\` on this PC. `evals/chart_cases.py` draws ten test charts with known patterns
  and levels and grades the reader: 10/10.

- **M7 Closed alpha** (packaging): the app is frozen with PyInstaller into a windowless
  `maxio.exe` and wrapped by an Inno Setup installer (`packaging/`, per-user, no administrator
  prompt). Settings (`/settings`) shows the version, looks for a newer one once a day (one small
  public file, can be switched off), downloads it in the background with a SHA-256 check and
  installs it on the user's click. Crashes are saved as reports on the PC with the user name
  scrubbed from paths; nothing is sent, the user can read a report and share it themselves.
  The rig detail page (`/rig`) moved to the light core design.

- **M8 Leaderboard**: `../server/leaderboard/` is a small standard-library
  service for an opt-in PC Score board. In the app, "Share this score" shows everything that
  would be sent before sending it, and "Top rigs this week" reads the board. The address is set
  in `maxio/score/share.py` (live at maxio.services/board since 28 November 2026).
- **M9 Transcripts** (Creative studio, part 1): `/studio` turns a recording (MP3, WAV, FLAC, OGG;
  M4A and MP4 when FFmpeg is installed) into a timestamped transcript with whisper.cpp, then the
  chat model writes a summary with real times. whisper.cpp ships no Vulkan build for Windows, so
  listening runs on the processor: about 9x real time with the small model on an i5-12400 (a
  2-hour Space in about 13 minutes), 28x with the base model. "Write it in English" translates
  while transcribing; the summary can be in English or 16 other languages.

- **M10 Images and memes** (Creative studio, part 2): `/studio/images` makes a 1024-pixel picture
  from a description with stable-diffusion.cpp (Vulkan build) and SDXL Lightning in 4 steps, about
  20 seconds on an RX 6650 XT including the model load. The image network runs with 8-bit weights:
  at full precision it does not fit an 8 GB card beside Windows. Captions in three layouts (top and
  bottom, caption bar, subtitle) turn a picture into a meme. The chat model leaves the GPU while
  a picture is painted and returns on the next question.

- **The pet** (how the installed app starts since 0.8.0; `--window` opens the classic window). Drag the idle core to move it; it stays where it is put. Without its AI model it says so and offers the download. A scanned PDF is read page by page with the vision model (first 6 pages):
  `python -m maxio --pet` runs maxio as a light core living on the desktop
  instead of an app window. Idle, a small 3D core (WebGL points, beating like a heart) sits bottom
  right in a frameless, see-through, always-on-top window. Ctrl + Space, a click or the tray icon
  calls it: the window grows over the work area, the desktop dims softly and the apps appear on its
  axes. A question typed there is answered by Private AI as free text with no box, and the beat
  follows the load on the graphics card (about 44 a minute at rest, up to 150 at full load).
  Esc sends it back. The apps live in it as free text beside the core (`maxio/pet/apps.py`): PC
  Score with "Measure again", the morning brief, Creative studio and Private AI. Paste a chart
  screenshot (Ctrl + V) and it is read; type `/image` and a description and the picture appears;
  recordings and PDFs are chosen with a file dialog. "Details" opens an app's full screen in a
  normal window.
  Voice (`maxio/pet/voice.py`): F2 or "Speak" opens the microphone for one sentence, whisper.cpp
  writes it down in about a second, and the sentence is routed: "Maxio, read this chart" reads
  the chart that was on screen when the pet was called (the shell hands the server a screenshot
  taken just before it opens, kept in memory for three minutes), "draw me a picture of ..."
  paints, anything else is asked. The microphone is never open while the pet idles; `/chart`
  typed in the ask line does the same as the spoken command.
  A file dropped on the core is read by its kind (PDF, recording, chart picture). A gold ripple
  on the idle core means a brief is waiting unread, and the idle core hides while a fullscreen
  app has the screen. Starting maxio a second time calls the pet that is already running.
  `maxio/pet/shell.py` owns the window, shortcut and tray and starts the app as a windowless
  server; `maxio/pet/page.py` and `assets/pet.js` are what it shows. Windows only.

- **One input** (`maxio/pet/router.py`, since 0.9.1): nobody picks a feature first. The ask line takes
  everything. A `/command` is exact (`/image`, `/chart`, `/pdf`, `/transcribe`, `/brief`, `/score`,
  `/guard`, `/update`, `/help`; typing `/` lists them). Unmistakable sentences ("read this chart", "draw a
  fox") are matched by rule. A sentence that only mentions a feature is sorted by the chat model with a
  one-word answer (about 0.13 s when the model is awake; never when it is asleep or busy), and two plain
  checks stop it from turning a general question into an action. Plain questions skip all of that. Files,
  pictures, addresses and things to sign are recognised by what they are; a picture without candles is
  described instead of being read as a chart. Spoken sentences go through the same input.

- **M12 Release 2** (0.10.0): video upscaling and PC Score v2. `maxio/studio/upscale.py` runs Real-ESRGAN (ncnn,
  Vulkan, pinned download): a video becomes twice as large with the fast video model (FFmpeg cuts it into
  frames and joins them again with the sound; about 16 frames a second for 640 x 360 on an RX 6650 XT), a
  picture four times as large with the photo model. The result is saved next to the original as
  `name-maxio-2x.mp4` or `name-maxio-4x.png`, never over it. In the pet: `/upscale`, "upscale this video", or
  type upscale and drop the file. PC Score v2 (`score/bench.py`) adds an upscaling test when that engine is
  already installed and shows the speed of the last picture and transcript; the total and its formula are
  unchanged, so old runs and the leaderboard stay comparable.

- **M11 On-chain guard** (`maxio/guard/`, lives in the pet only): read-only checks on EVM chains.
  Paste a wallet address into the ask line and maxio lists every approval still in force
  (`approvals.py`: all Approval and ApprovalForAll events of the address, then `allowance()` asked
  again today), judged in plain words: a personal wallet as spender is HIGH, unlimited to an unknown
  contract is MEDIUM, known apps and limited amounts are LOW; approvals the owner did not send
  (permits, or spam tokens faking events) are marked. Paste what a wallet asks you to sign
  (`tx.py`: address and data, a transaction as JSON, or an EIP-712 message) and maxio says what it
  would do: approvals, transfers, bundles hiding approvals, permits, marketplace orders, blind
  hashes. A seed phrase or private key typed into the ask line is refused and never reaches the AI.
  Network: public RPC endpoints only (`chains.py`), read methods only (`rpc.py` refuses anything
  else), no keys. Full approval history is free on Ethereum, Arbitrum, Optimism and Polygon; Base and
  BNB Chain can check a transaction but cannot list old approvals yet. Keccak-256 is implemented in
  `keccak.py` so selectors are computed, not copied.

UI design: "light core" (`../design/app-redesign/`). The home screen draws maxio as a
core of light filaments with every app as a light form on its X and Y axes. Opened apps
(PC Score, Private AI, Trading desk, the rig detail page) share a header where a mini core is the Home button and every app
is a small form. Drawing: `maxio/assets/ui/core.js`, placed by `assets/home.js` and
`assets/screens.js`. UI text uses Geist, numbers Geist Mono, both bundled in
`maxio/assets/ui/fonts/` (SIL OFL); the wordmark keeps Archivo. Live GPU load and VRAM
come from Windows performance counters (`maxio/telemetry.py`).

Nothing about the user is sent anywhere. The network is used for the one-time downloads from GitHub and
Hugging Face, public news headlines for the morning brief, and the daily update check (Settings lists these).

## Run

```powershell
cd app
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m maxio
```

`--browser` opens it in a browser tab instead of a window (handy while developing).

## Test and benchmark

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m maxio.hardware   # print what was detected
.venv\Scripts\python -m maxio.ai         # fixed speed test, writes bench.json
.venv\Scripts\python evals\chart_cases.py run   # grade the chart reader on ten test charts
```

The speed test always uses the same prompt, seed 42, temperature 0 and 256 tokens
(`maxio/ai/bench.py`), so anyone on the same version can reproduce a posted number.

```powershell
.venv\Scripts\python -m maxio.score      # PC Score from the command line, saved to scores.json
```

**PC Score v1** = 1000 x the weighted geometric mean of each measurement divided by a
fixed reference (a mid-range 2022-23 gaming PC scores 1000). Weights: AI generation 35%,
AI prompt reading 25%, CPU all cores 15%, CPU one core 10%, memory 15%. AI speed is
multiplied by the model's size, so a small card running the 4B model isn't scored as
faster. Each test keeps the best of three samples, because background work can only
slow a sample down. Never change the references silently: a new formula is v2.

## Antivirus

Kaspersky (and likely other suites) can put the unsigned llama.cpp binaries in a
restricted group; they then crash at start with 0xC0000142 even though the files are
fine. Setting them to Trusted fixes it. The real installer needs code signing.

## Where files go

`%LOCALAPPDATA%\maxio\` (engines, models, bench.json). Set `MAXIO_HOME` to move it.

If Python comes from the Microsoft Store, Windows silently redirects AppData writes
into the Store package folder, and `llama-server.exe` then can't find its DLLs. In
that case maxio uses `%USERPROFILE%\.maxio\` instead.

## Layout

- `maxio/hardware.py`: GPU and VRAM from the Windows registry (WMI caps VRAM at 4 GB), CPU and RAM via psutil.
- `maxio/tiers.py`: VRAM tiers, kept in sync with `website/components/VramPicker.tsx`.
- `maxio/ai/catalog.py`: pinned engine build and models, with checksums. Bump only after testing on AMD and NVIDIA.
- `maxio/ai/download.py`: resumable downloads, refused unless the checksum matches.
- `maxio/ai/server.py`: starts and talks to `llama-server` (OpenAI-style API, localhost only).
- `maxio/ai/service.py`: background setup and the answer pipeline (history, memory, PDF, summary).
- `maxio/ai/chats.py`: SQLite store for chats, messages, memories and documents.
- `maxio/ai/context.py`: fits system prompt, excerpts and history into the 8k window.
- `maxio/ai/memory.py`: long-term memory extraction (never stores secrets).
- `maxio/ai/pdf.py`: PDF text, chunking, ranking and summary sections.
- `maxio/ai/bench.py`: the reproducible speed test.
- `maxio/ai/winjob.py`: ties llama-server to the app's lifetime (it dies with the app, even on a crash).
- `maxio/score/`: PC Score (`bench.py` measures, `scoring.py` scores and lists apps, `store.py` keeps runs, `card.py` renders the card and exports it with headless Edge).
- `maxio/brand.py`: the rising-m logo as inline SVG (same path as `website/components/Wordmark.tsx`).
- `maxio/desk/`: Trading desk (`feeds.py`, `coins.py`, `brief.py`, `store.py`, `card.py` for the morning brief; `chart.py` for the chart reader's prompts, image preparation and history; `shape.py` measures candles, swings and the pattern).
- `maxio/screens.py`: the PC Score, Private AI and Morning brief screens; `maxio/chart_screen.py`: the Chart reader screen.
- `maxio/rig_screen.py`: the rig detail screen (`/rig`): graphics card, VRAM tier, live load, the rest of the rig.
- `maxio/settings_screen.py`, `maxio/settings.py`, `maxio/update.py`, `maxio/reports.py`: Settings, the update check and local error reports.
- `maxio/runtime.py`: paths and commands that differ between a checkout and the installed app.
- `packaging/`: PyInstaller spec, Inno Setup script, build script and release notes for maintainers.
- `maxio/studio/speech.py`, `maxio/studio_screen.py`: Creative studio's transcripts (engine, summary, storage) and its screen.
- `maxio/studio/images.py`, `maxio/studio/meme.py`, `maxio/images_screen.py`: image generation, meme captions and their screen.
- `maxio/score/share.py`: the opt-in leaderboard client.
- `maxio/main.py`: the window, home screen and startup.
- `evals/chart_cases.py`: ten synthetic chart screenshots and the grader for the chart reader (`make`, `run`).
- `maxio/assets/`: Archivo font (latin subset, SIL OFL), app icon (`maxio.ico`, made from `brand/kit/maxio-app-icon.png`) and its SVG source.
