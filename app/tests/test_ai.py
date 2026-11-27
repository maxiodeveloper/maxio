import hashlib
import io

import pytest

from maxio.ai.catalog import MODELS, Download, pick_model
from maxio.ai.download import ChecksumError, fetch, running_on_store_python
from maxio.ai.server import parse_device, parse_layers, parse_sse

BODY = b"x" * (3 * 1024 * 1024 + 17)
ITEM = Download("blob", "https://example.invalid/blob", hashlib.sha256(BODY).hexdigest(), len(BODY))


class FakeResp(io.BytesIO):
    def __init__(self, data: bytes, status: int = 200):
        super().__init__(data)
        self.status = status
        self.headers = {"Content-Length": str(len(data))}


def opener_for(data: bytes):
    seen = []

    def opener(req):
        seen.append(req.get_header("Range"))
        rng = req.get_header("Range")
        if rng:
            start = int(rng.split("=")[1].rstrip("-"))
            return FakeResp(data[start:], status=206)
        return FakeResp(data)

    return opener, seen


def test_pick_model_by_vram():
    assert pick_model(7.98).id == "qwen3-8b"
    assert pick_model(6).id == "qwen3-4b"
    assert pick_model(0).id == "qwen3-4b"
    assert MODELS[0].min_vram_gb > MODELS[-1].min_vram_gb  # biggest first


def test_fetch_verifies_and_skips_second_time(tmp_path):
    opener, seen = opener_for(BODY)
    progress = []
    out = fetch(ITEM, tmp_path / "blob", lambda d, t: progress.append((d, t)), opener=opener)
    assert out.read_bytes() == BODY
    assert progress[-1] == (len(BODY), len(BODY))
    fetch(ITEM, tmp_path / "blob", opener=opener)
    assert len(seen) == 1  # verified file is not downloaded again


def test_fetch_resumes_partial(tmp_path):
    (tmp_path / "blob.part").write_bytes(BODY[:1000])
    opener, seen = opener_for(BODY)
    out = fetch(ITEM, tmp_path / "blob", opener=opener)
    assert seen == ["bytes=1000-"]
    assert out.read_bytes() == BODY


def test_fetch_rejects_tampered_file(tmp_path):
    opener, _ = opener_for(b"evil" + BODY[4:])
    with pytest.raises(ChecksumError):
        fetch(ITEM, tmp_path / "blob", opener=opener)
    assert not (tmp_path / "blob").exists()
    assert not (tmp_path / "blob.part").exists()


def test_store_python_detection():
    assert running_on_store_python(r"C:\Program Files\WindowsApps\PythonSoftwareFoundation.Python.3.13_x64__qbz")
    assert not running_on_store_python(r"C:\Users\me\AppData\Local\Programs\Python\Python313")


def test_parse_server_log():
    log = [
        "load_backend: loaded Vulkan backend from ggml-vulkan.dll",
        "ggml_vulkan: 0 = AMD Radeon RX 6650 XT (AMD proprietary driver) | uma: 0 | fp16: 1 | warp size: 64",
        "load_tensors: offloaded 37/37 layers to GPU",
    ]
    assert parse_device(log) == "AMD Radeon RX 6650 XT"
    assert parse_layers(log) == (37, 37)
    assert parse_device(["nothing here"]) is None


def test_parse_sse_stream():
    stream = [b"data: {\"choices\":[{\"delta\":{\"content\":\"Hi\"}}]}\n", b"\n", b": ping\n",
              b"data: {\"choices\":[],\"timings\":{\"predicted_per_second\":42.5}}\n", b"data: [DONE]\n",
              b"data: {\"never\":true}\n"]
    events = list(parse_sse(stream))
    assert events[0]["choices"][0]["delta"]["content"] == "Hi"
    assert events[1]["timings"]["predicted_per_second"] == 42.5
    assert len(events) == 2
