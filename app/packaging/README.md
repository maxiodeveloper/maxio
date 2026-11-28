# Packaging maxio for Windows

```powershell
cd app
.venv\Scripts\python -m pip install -e .[dev] pyinstaller
powershell -File packaging\build.ps1
```

This runs the tests, freezes the app with PyInstaller (`dist\maxio\maxio.exe`, about 80 MB) and,
when Inno Setup 6 is installed, builds `dist\maxio-setup-<version>.exe`.

- `launch.py`: entry point of the frozen app.
- `maxio.spec`: what PyInstaller bundles (the app, NiceGUI's files, `maxio/assets`, `brand/tokens.css`).
- `maxio.iss`: the installer. Per-user install into `%LOCALAPPDATA%\Programs\maxio`, no administrator
  prompt, Start menu shortcut, optional desktop shortcut. Uninstalling removes the program and the
  morning-brief task; models, chats and scores in `%LOCALAPPDATA%\maxio` stay until the user deletes them.

AI engines and models are not in the installer. The app downloads them on first use, pinned by
version and SHA-256 (`maxio/ai/catalog.py`).

## Releasing an update

Every release is published in three places, in this order, so the download page never lags behind:

1. Bump `__version__` in `maxio/__init__.py` and `version` in `pyproject.toml`, then run `build.ps1`.
   It prints the installer's SHA-256 and size.
2. **Download page** (https://maxio.services/download): copy `maxio-setup-<version>.exe` to
   `/var/www/maxio/downloads/` on the VPS, add the release at the top of `release/releases.json`
   (version, date, stage, file, size, sha256, a one-line summary and the change log as a list of plain
   sentences for users), then build and deploy the website (`website/`, see `website/deploy/README.md`).
   The page shows the newest entry as the download and keeps earlier versions with their change logs.
3. **GitHub**: create a release tagged `v<version>` with the same installer and notes.
4. **Update check**: put the version, the address, the SHA-256 and the size into `release/latest.json`
   on `main`. Installed apps look at that file once a day, download the installer in the background,
   verify the SHA-256 and offer "Install and restart".

The app accepts update installers only from this repository's releases page.

## Until the installer is signed

The installer and `maxio.exe` are not code-signed yet, so Windows and antivirus tools warn about them:

- **Windows SmartScreen** ("Windows protected your PC"): choose *More info*, then *Run anyway*.
- **Kaspersky** and similar suites may put maxio and the llama.cpp engine in a restricted group; the
  engine then fails to start with error 0xC0000142. Mark `maxio.exe` and `llama-server.exe` as Trusted.

A code-signing certificate removes both warnings and is planned before the public release.
