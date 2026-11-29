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


def test_time_left_never_divides_by_zero():
    assert upscale.time_left(0, 180, 0.0) == "" and upscale.time_left(0, 180, 2.5) == ""  # nothing done yet
    assert upscale.time_left(20, 180, 1.0) == ""  # too early to tell
    assert upscale.time_left(60, 180, 4.0) == ", under a minute left"
    assert upscale.time_left(600, 18000, 60.0) == ", about 29 min left"


def test_a_video_run_reports_progress_from_the_first_frame_on(tmp_path, monkeypatch):
    """The whole video path with stand-ins for FFmpeg and the engine: 0.10.0 crashed on its first progress tick."""
    import subprocess

    src = tmp_path / "clip.mp4"
    src.write_bytes(b"x")
    monkeypatch.setattr(upscale, "ensure", lambda status=None: tmp_path / "engine.exe")
    monkeypatch.setattr(upscale, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(upscale.shutil, "which", lambda name: name)
    monkeypatch.setattr(upscale, "probe", lambda path: {"width": 64, "height": 36, "fps": 30.0, "frames": 3, "audio": False})
    monkeypatch.setattr(upscale.time, "sleep", lambda seconds: None)

    class Step:
        def __init__(self, cmd):
            self.cmd, self.polls, self.returncode = cmd, 0, None

        def poll(self):
            self.polls += 1
            if self.polls < 3:  # two progress ticks before the step finishes
                return None
            if self.returncode is None:
                target = upscale.Path(self.cmd[-1])
                if "%08d" in target.name:  # FFmpeg cutting frames
                    for i in range(3):
                        (target.parent / f"{i:08d}.jpg").write_bytes(b"x")
                elif "-o" in self.cmd:  # the engine
                    out = upscale.Path(self.cmd[self.cmd.index("-o") + 1])
                    for i in range(3):
                        (out / f"{i:08d}.jpg").write_bytes(b"x")
                else:  # FFmpeg writing the result
                    target.write_bytes(b"video")
                self.returncode = 0
            return 0

    monkeypatch.setattr(upscale, "_run", lambda cmd, holder, cwd=None: Step(cmd))
    seen = []
    out = upscale.video(src, lambda text, part: seen.append(text))
    assert out.name == "clip-maxio-2x.mp4" and out.read_bytes() == b"video"
    assert any(text.startswith("Sharpening frame 0 of 3") for text in seen)
