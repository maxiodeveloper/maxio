"""Settings, updates and error reports (M7)."""

import io
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from maxio import reports, settings, update

SHA = "ab" * 32
URL = update.RELEASES + "v0.7.1/maxio-setup-0.7.1.exe"


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    return tmp_path


# ---- settings -------------------------------------------------------------------------------

def test_settings_defaults_and_round_trip(home):
    assert settings.get("update_check") is True
    settings.put("update_check", False)
    assert settings.get("update_check") is False
    assert json.loads((home / "settings.json").read_text())["update_check"] is False
    with pytest.raises(KeyError):
        settings.put("telemetry", True)


def test_settings_survive_a_damaged_file(home):
    (home / "settings.json").write_text("{half a file")
    assert settings.load() == settings.DEFAULTS


# ---- updates --------------------------------------------------------------------------------

def test_version_comparison():
    assert update.newer("0.7.1", "0.7.0")
    assert update.newer("0.10", "0.9.9")
    assert update.newer("v1.0.0-alpha", "0.9")
    assert not update.newer("0.7.0", "0.7.0")
    assert not update.newer("0.7", "0.7.0")
    assert not update.newer("0.6.9", "0.7.0")


def manifest(**over) -> str:
    return json.dumps({"version": "0.7.1", "url": URL, "sha256": SHA, "size": 31_000_000, "notes": "Fixes", **over})


def test_manifest_must_be_complete_and_point_at_maxio_releases():
    r = update.parse_manifest(manifest())
    assert r == update.Release("0.7.1", URL, SHA, 31_000_000, "Fixes")
    assert update.parse_manifest(manifest(url="https://example.com/maxio-setup.exe")) is None
    assert update.parse_manifest(manifest(url=update.RELEASES + "v0.7.1/readme.txt")) is None
    assert update.parse_manifest(manifest(sha256="1234")) is None
    assert update.parse_manifest('{"version": "0.7.1"}') is None
    assert update.parse_manifest("<html>not found</html>") is None


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def test_check_reports_only_newer_releases():
    def opener(req, timeout=0):
        assert req.full_url == update.MANIFEST_URL and "?" not in req.full_url  # nothing about the user is sent
        return _Resp(manifest().encode())

    assert update.check("0.7.0", opener).version == "0.7.1"
    assert update.check("0.7.1", opener) is None
    assert update.check("0.8.0", opener) is None


def test_check_is_due_once_a_day():
    now = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)
    assert update.due("", now)
    assert update.due("garbage", now)
    assert not update.due((now - timedelta(hours=3)).isoformat(), now)
    assert update.due((now - timedelta(hours=25)).isoformat(), now)


def test_installer_lands_in_the_updates_folder(home):
    r = update.parse_manifest(manifest())
    assert update.installer_path(r) == home / "updates" / "maxio-setup-0.7.1.exe"


# ---- error reports --------------------------------------------------------------------------

def test_scrub_removes_the_user_name_from_paths():
    home_dir = str(Path.home())
    text = reports.scrub(f'File "{home_dir}\\maxio\\models\\x.gguf" and C:\\Users\\Daniel\\Documents\\notes.pdf')
    assert home_dir not in text and "Daniel" not in text
    assert "~\\maxio\\models\\x.gguf" in text and "C:\\Users\\~\\Documents" in text


def _boom() -> Exception:
    try:
        raise RuntimeError(r"llama-server exited: C:\Users\Sarah\AppData\Local\maxio\models\m.gguf")
    except RuntimeError as exc:
        return exc


def test_record_saves_a_scrubbed_report_and_keeps_the_newest(home):
    r = reports.record(_boom(), "Private AI")
    assert r and r["where"] == "Private AI" and r["version"]
    assert "Sarah" not in json.dumps(r) and "RuntimeError" in r["error"] and "_boom" in r["traceback"]
    for _ in range(reports.KEEP + 3):
        reports.record(_boom(), "loop")
    assert len(list((home / "reports").glob("*.json"))) == reports.KEEP
    assert len(reports.recent()) == reports.KEEP
    reports.delete(reports.recent()[0]["id"])
    reports.delete("../settings")  # ignored
    assert len(reports.recent()) == reports.KEEP - 1


def test_report_text_and_issue_link(home):
    r = reports.record(_boom(), "Chart reader")
    text = reports.as_text(r)
    assert text.startswith(f"maxio {r['version']}") and "Where: Chart reader" in text and "RuntimeError" in text
    url = reports.issue_url(r)
    assert url.startswith("https://github.com/maxiodeveloper/maxio/issues/new?title=") and len(url) < 8000


def test_settings_screen_labels(home):
    from maxio import settings_screen
    assert settings_screen.size_label(8_000_000_000) == "8.0 GB"
    assert settings_screen.size_label(42_000_000) == "42 MB"
    assert settings_screen.size_label(120_000) == "120 KB"
    line, button = settings_screen.update_status()
    assert line == "Not checked yet." and button == "Check now"
