# maxio

**A small core of light that lives on your Windows desktop and puts your graphics card to work for you.**

maxio is a desktop AI companion for people with a capable PC, built first for crypto traders. It is not a
window and not a chat tab: it waits in a corner of the screen, comes out when you press `Ctrl + Space`, and
answers as plain text over your desktop. Everything it does runs on your own GPU. Your questions, documents,
charts and wallet addresses are not sent to an AI company, because there is none in the loop.

**Download for Windows 10 and 11: [maxio.services/download](https://maxio.services/download/)** (alpha)

![The maxio pet with its one input](media/pet-one-input.png)

## What it does today

There is one input. Type, speak, paste or drop, and maxio works out what you want.

| You do this | maxio does this |
| --- | --- |
| Ask a question | Answers with a language model running on your PC, and remembers what you tell it across chats |
| Say "read this chart" or paste a screenshot | Measures the candles and explains trend, pattern and key levels |
| Drop a PDF onto the core | Reads it and sums it up, scanned PDFs included |
| Drop a recording | Writes a timestamped transcript and a summary |
| Type `/image a red fox in the snow` | Paints the picture on your GPU |
| Paste a wallet address | Lists every app that can still move its tokens, and which ones to worry about |
| Paste what a wallet asks you to sign | Says what the transaction or signature would really do |
| Type `/brief` | Shows a morning news brief for your coins |
| Type `/score` | Benchmarks your PC and says what it can run |

Type `/` to see every command. Press `F2` to talk instead of typing.

![On-chain guard judging an approval](media/onchain-guard.png)

## Why it is built this way

- **Private by design.** The AI models run locally through llama.cpp, whisper.cpp and stable-diffusion.cpp.
  The app listens only on `127.0.0.1`. Settings lists every case where the network is used at all.
- **Works on the GPU you already have.** AMD, NVIDIA and Intel cards through Vulkan. No CUDA needed.
  It is developed on an 8 GB Radeon RX 6650 XT.
- **Honest about money.** The chart reader and the news brief describe; they do not tell you what to trade.
  The On-chain guard is read-only: it never asks for a seed phrase or a private key, and it cannot sign or
  send anything.
- **Nothing downloads behind your back.** Models are fetched once, each checked against a fixed SHA-256.
  A new version is announced with its change log and installed only if you say yes.

## What you need

- Windows 10 or 11, 64-bit
- A graphics card that supports Vulkan. With 8 GB of memory everything runs; smaller cards get a smaller
  chat model, and painting pictures needs 8 GB. So far it has only been tested on an 8 GB card
- About 16 GB of free disk space if you use every feature (the chat model alone is about 5 GB)

The installer is not code-signed yet, so Windows SmartScreen shows a warning: choose **More info**, then
**Run anyway**. Each installer's SHA-256 is listed on the download page.

## Where it is heading

Built so far: PC Score, Private AI, Trading desk (news brief and chart reader), Creative studio (transcripts,
images), On-chain guard, the desktop pet with one input, and updates from inside the app.

Planned, not built yet:

- Video upscaling and a second version of PC Score
- A one-click prover: run proving software for networks that pay for it
- Earn mode: let your idle GPU work for others, with points first

These plans can change. Nothing in this repository is an offer of a token or an investment.

## What is in this repository

| Folder | What it holds |
| --- | --- |
| [`app/`](app/) | The desktop app: Python, NiceGUI, pywebview. Start with [`app/README.md`](app/README.md) |
| [`website/`](website/) | The site at maxio.services: Next.js and TypeScript |
| [`server/`](server/) | The small leaderboard service behind PC Score |
| [`release/`](release/) | The list of versions and change logs that the app and the download page read |
| [`brand/`](brand/README.md) | Color tokens, fonts and the logo, shared by the app and the website |
| [`design/`](design/) | Design handoff for the "light core" look |

## Run it from source

```powershell
cd app
python -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python -m maxio --pet
```

`--window` opens the classic app window instead of the pet, and `--browser` opens it in a browser tab, which
is handy while developing. Run the tests with `.venv\Scripts\python -m pytest`. To build the installer, see
[`app/packaging/README.md`](app/packaging/README.md).

## Status

maxio is an alpha made by a very small team. Expect rough edges, and tell us about them:

- [@maxioservices](https://x.com/maxioservices) on X
- The [maxio Discord](https://discord.gg/qaU6WCmEbb), where each release is announced
