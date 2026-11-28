"""Entry point of the installed app (the script PyInstaller freezes into maxio.exe)."""

import multiprocessing

from maxio import runtime

if __name__ == "__main__":
    # NiceGUI opens the native window from a second process; in a frozen exe that process
    # starts here again and must be handed over before anything else runs.
    multiprocessing.freeze_support()
    runtime.quiet_stdio()
    from maxio.main import run

    run()
