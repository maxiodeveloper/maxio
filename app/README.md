# maxio app

The maxio desktop app, written in Python. The UI is NiceGUI in a native window
(pywebview / WebView2), styled from `../brand/tokens.css`.

Current milestone: **M1 Hello rig**. The window reads the PC locally and shows the
GPU, VRAM, CPU, RAM and Windows version, plus the VRAM tier (same wording as the
website). Nothing is sent anywhere.

## Run

```powershell
cd app
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m maxio
```

`--browser` opens it in a browser tab instead of a window (handy while developing).

## Test

```powershell
.venv\Scripts\python -m pytest
.venv\Scripts\python -m maxio.hardware   # print what was detected
```

## Layout

- `maxio/hardware.py`: reads GPU and VRAM from the Windows registry (WMI caps VRAM at 4 GB), CPU and RAM via psutil.
- `maxio/tiers.py`: VRAM tiers, kept in sync with `website/components/VramPicker.tsx`.
- `maxio/main.py`: the window.
- `maxio/assets/`: Archivo font (latin subset, SIL OFL) and logos copied from `brand/logo/`.
