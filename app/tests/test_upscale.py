"""Creative studio: upscaling. The engine itself is not run here; these are the rules around it."""

import pytest

from maxio.pet import apps, page, router
from maxio.studio import upscale


def test_what_can_be_upscaled():
    assert upscale.kind_of("Clip.MP4") == "video" and upscale.kind_of("photo.jpeg") == "picture"
    assert upscale.kind_of("notes.pdf") == "" and upscale.kind_of("song.mp3") == ""


def test_the_result_never_overwrites_anything(tmp_path):
    src = tmp_path / "holiday.mov"
    src.write_bytes(b"x")
    first = upscale.output_path(src, 2)
    assert first.name == "holiday-maxio-2x.mp4"
    first.write_bytes(b"x")
    assert upscale.output_path(src, 2).name == "holiday-maxio-2x-2.mp4"
    assert upscale.output_path(tmp_path / "cat.webp", 4).name == "cat-maxio-4x.png"


def test_videos_that_are_too_long_or_already_huge_are_refused():
    upscale.check_video({"frames": 900, "width": 1280, "height": 720})
    with pytest.raises(upscale.UpscaleError, match="ten minutes"):
        upscale.check_video({"frames": 20000, "width": 640, "height": 360})
    with pytest.raises(upscale.UpscaleError, match="beyond 4K"):
        upscale.check_video({"frames": 900, "width": 2560, "height": 1440})


def test_the_engine_download_is_pinned():
    assert upscale.ENGINE.url.startswith("https://github.com/xinntao/Real-ESRGAN/releases/download/")
    assert len(upscale.ENGINE.sha256) == 64 and upscale.ENGINE.size > 40_000_000


def test_asking_for_an_upscale_in_the_one_input(monkeypatch):
    assert router.command("/upscale") == ("/upscale", "") and router.command("/enhance") == ("/upscale", "")
    assert router.route("upscale this video") == ("upscale", "")
    assert router.route("what is upscaling?", lambda prompt: "upscale")[0] == "chat"
    assert router.route("can you make my holiday video higher resolution", lambda prompt: "upscale")[0] == "upscale"
    monkeypatch.setattr(page, "pet_chat", lambda: 1)
    assert page.dispatch("/upscale") == {"ok": True, "pick": "media", "do": "studio.upscale"}


def test_a_dropped_video_is_transcribed_unless_upscale_was_typed(tmp_path, monkeypatch):
    clip = tmp_path / "talk.mp4"
    clip.write_bytes(b"x")
    started = []
    monkeypatch.setattr(apps.UPSCALE, "start", lambda path: started.append(("upscale", path)) or True)
    monkeypatch.setattr(apps.STUDIO, "start", lambda *a: started.append(("transcribe", a[0])) or True)
    monkeypatch.setattr(apps.speech, "can_read", lambda name: "")
    assert apps.do("drop", 1, str(clip), "upscale please")["did"] == "studio.upscale"
    assert apps.do("drop", 1, str(clip), "")["did"] == "studio.transcribe"
    assert [kind for kind, _ in started] == ["upscale", "transcribe"]
    assert apps.do("studio.upscale", 1, str(tmp_path / "notes.pdf"))["ok"] is False


def test_only_files_maxio_made_can_be_revealed(tmp_path):
    from maxio.pet import shell

    class Fake(shell.Pet):
        def __init__(self):
            pass

    other = tmp_path / "passwords.txt"
    other.write_text("x")
    assert Fake().reveal(str(other)) is False and Fake().reveal(str(tmp_path / "gone-maxio-2x.mp4")) is False
