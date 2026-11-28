# PyInstaller spec for the installed maxio app: one folder with a windowless maxio.exe.
#   .venv\Scripts\python -m PyInstaller packaging\maxio.spec --noconfirm
# AI engines and models are not bundled; the app downloads them (pinned, checksummed) on first use.
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

APP = Path(SPECPATH).parent  # app/
REPO = APP.parent
VERSION = re.search(r'__version__ = "([^"]+)"', (APP / "maxio" / "__init__.py").read_text(encoding="utf-8")).group(1)

ng_datas, ng_binaries, ng_hidden = collect_all("nicegui")
# The pet: the microphone (PortAudio comes as a data file) and the tray icon.
sd_datas, sd_binaries, sd_hidden = collect_all("_sounddevice_data")
# Scanned PDFs are turned into pictures with PDFium (a DLL inside pypdfium2_raw).
for package in ("pypdfium2", "pypdfium2_raw"):
    extra = collect_all(package)
    sd_datas, sd_binaries, sd_hidden = sd_datas + extra[0], sd_binaries + extra[1], sd_hidden + extra[2]
datas = ng_datas + sd_datas + [
    (str(APP / "maxio" / "assets"), "maxio/assets"),
    (str(REPO / "brand" / "tokens.css"), "brand"),
]

a = Analysis(
    [str(APP / "packaging" / "launch.py")],
    pathex=[str(APP)],
    binaries=ng_binaries + sd_binaries,
    datas=datas,
    hiddenimports=ng_hidden + sd_hidden + ["maxio.desk.__main__", "sounddevice", "pystray._win32", "webview.dom",
                                           "PIL.ImageGrab"],
    excludes=["pytest", "tkinter", "matplotlib", "numpy.tests"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="maxio",
    console=False,  # no terminal window behind the app
    icon=str(APP / "maxio" / "assets" / "maxio.ico"),
)
coll = COLLECT(exe, a.binaries, a.datas, name="maxio")
