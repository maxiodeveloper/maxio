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
datas = ng_datas + [
    (str(APP / "maxio" / "assets"), "maxio/assets"),
    (str(REPO / "brand" / "tokens.css"), "brand"),
]

a = Analysis(
    [str(APP / "packaging" / "launch.py")],
    pathex=[str(APP)],
    binaries=ng_binaries,
    datas=datas,
    hiddenimports=ng_hidden + ["maxio.desk.__main__"],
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
