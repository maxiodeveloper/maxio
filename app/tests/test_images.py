"""Image generation (M10): command, errors and gallery. No engine needed."""

import json
from pathlib import Path

import pytest

from maxio.studio import images


def test_command_follows_the_lightning_recipe():
    cmd = images.command(Path("sd-cli.exe"), Path("m.safetensors"), Path("v.safetensors"), "a red fox", "",
                         1216, 832, 42, Path("out.png"))
    joined = " ".join(cmd)
    assert "--steps 4" in joined and "--cfg-scale 1" in joined and "--scheduler sgm_uniform" in joined
    assert "--type q8_0" in joined and "--vae-tiling" in joined and "-W 1216 -H 832" in joined and "-s 42" in joined
    assert cmd[cmd.index("-p") + 1] == "a red fox" and "-n" not in cmd
    assert "-n" in images.command(Path("e"), Path("m"), Path("v"), "fox", "blurry", 1024, 1024, 1, Path("o"))


def test_prompt_is_tidied_and_capped():
    assert images.clean_prompt("  a  red\n fox ") == "a red fox"
    assert len(images.clean_prompt("x" * 5000)) == images.MAX_PROMPT


def test_errors_are_explained():
    oom = "[E] execution engine cannot make enough memory available on Vulkan0: need 1332 MB --- engine.cpp:1"
    assert "ran out of memory" in images.friendly_error(oom)
    assert images.friendly_error("[I] ok\n[E] model file is corrupt --- loader.cpp:9") == \
        "The image engine stopped: model file is corrupt"
    assert images.friendly_error("") == "The image engine stopped: unknown error"


def test_downloads_are_pinned_and_sizes_are_sdxl_friendly():
    for item in (images.ENGINE, images.MODEL, images.VAE):
        assert item.url.startswith("https://") and len(item.sha256) == 64
    assert all(w % 64 == 0 and h % 64 == 0 for w, h in images.SIZES.values())
    assert set(images.SIZES) == set(images.SIZE_LABELS)


def test_gallery_and_not_installed(tmp_path, monkeypatch):
    monkeypatch.setenv("MAXIO_HOME", str(tmp_path))
    assert not images.installed() and images.recent() == []
    with pytest.raises(images.ImageError):
        images.generate("   ")
    folder = tmp_path / "images"
    (folder / "20261128-224500.png").write_bytes(b"png")
    (folder / "20261128-224500.json").write_text(json.dumps({"id": "20261128-224500", "prompt": "a red fox"}))
    assert [e["id"] for e in images.recent()] == ["20261128-224500"]
    assert images.path_of("20261128-224500") == folder / "20261128-224500.png"
    assert images.path_of("../settings") is None
    images.delete("20261128-224500")
    assert images.recent() == [] and images.path_of("20261128-224500") is None
