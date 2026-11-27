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

Nothing is sent anywhere except the one-time downloads from GitHub and Hugging Face.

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
```

The speed test always uses the same prompt, seed 42, temperature 0 and 256 tokens
(`maxio/ai/bench.py`), so anyone on the same version can reproduce a posted number.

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
- `maxio/ai/service.py`: background setup and chat state for the window.
- `maxio/ai/bench.py`: the reproducible speed test.
- `maxio/main.py`: the window (Rig and Private AI tabs).
- `maxio/assets/`: Archivo font (latin subset, SIL OFL) and logos copied from `brand/logo/`.
