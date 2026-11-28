import sys

from maxio import runtime


def test_checkout_paths_and_command():
    assert not runtime.frozen()
    assert runtime.tokens_css().name == "tokens.css" and runtime.tokens_css().exists()
    cmd = runtime.self_command("--brief")
    assert cmd[-3:] == ["-m", "maxio", "--brief"]
    assert "python" in cmd[0].lower()


def test_installed_app_paths_and_command(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path), raising=False)
    monkeypatch.setattr(sys, "executable", r"C:\Programs\maxio\maxio.exe")
    assert runtime.frozen()
    assert runtime.tokens_css() == tmp_path / "brand" / "tokens.css"
    assert runtime.self_command("--brief") == [r"C:\Programs\maxio\maxio.exe", "--brief"]


def test_quiet_stdio_replaces_missing_streams(monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    runtime.quiet_stdio()
    print("does not raise")
    assert sys.stdout is not None
