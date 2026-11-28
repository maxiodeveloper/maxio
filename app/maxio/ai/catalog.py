"""What maxio downloads to run AI locally, pinned by version and SHA-256.

Pinned instead of "latest" on purpose: every user gets the build we tested,
no GitHub API call (it rate-limits), and a tampered download is refused.
Bump these together with a test run on AMD and NVIDIA.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Download:
    name: str
    url: str
    sha256: str
    size: int  # bytes, for progress before the server sends Content-Length


# llama.cpp, Vulkan build: runs on AMD, NVIDIA and Intel GPUs without CUDA.
ENGINE_VERSION = "b12814"
ENGINE = Download(
    name=f"llama.cpp {ENGINE_VERSION} (Vulkan)",
    url=f"https://github.com/ggml-org/llama.cpp/releases/download/{ENGINE_VERSION}/llama-{ENGINE_VERSION}-bin-win-vulkan-x64.zip",
    sha256="0611e4e4c9d5fccd1a4a58efde59062dc3859458b15e851b577589cb02e20dc8",
    size=0,
)


@dataclass(frozen=True)
class Model:
    id: str
    label: str
    file: Download
    min_vram_gb: float  # weights + 8k context must fit on the card
    params_b: float = 0.0  # billions of parameters; PC Score scales speed by this
    context: int = 8192
    mmproj: Download | None = None  # vision models: the image encoder llama-server loads beside them


MODELS = [
    Model(
        id="qwen3-8b",
        label="Qwen3 8B",
        file=Download(
            name="Qwen3-8B-Q4_K_M.gguf",
            url="https://huggingface.co/Qwen/Qwen3-8B-GGUF/resolve/main/Qwen3-8B-Q4_K_M.gguf",
            sha256="d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785",
            size=5027783488,
        ),
        min_vram_gb=7.5,
        params_b=8.2,
    ),
    Model(
        id="qwen3-4b",
        label="Qwen3 4B",
        file=Download(
            name="Qwen3-4B-Q4_K_M.gguf",
            url="https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/main/Qwen3-4B-Q4_K_M.gguf",
            sha256="7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
            size=2497280256,
        ),
        min_vram_gb=0,
        params_b=4.0,
    ),
]


# Vision models for the chart reader. Chat and vision never sit in VRAM together: the
# engine swaps models on demand (see service.py). The 8B needs ~6 GB of weights plus
# context, too tight next to Windows on an 8 GB card, so 8 GB cards get the 4B.
VISION_MODELS = [
    Model(
        id="qwen3-vl-8b",
        label="Qwen3-VL 8B",
        file=Download(
            name="Qwen3VL-8B-Instruct-Q4_K_M.gguf",
            url="https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/Qwen3VL-8B-Instruct-Q4_K_M.gguf",
            sha256="67d1659bfe71b89d50b45a4ad1a9e5b997e5bb16ce5da66a6a6167abd569e9e2",
            size=5027784800,
        ),
        min_vram_gb=11.5,
        params_b=8.2,
        mmproj=Download(
            name="mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf",
            url="https://huggingface.co/Qwen/Qwen3-VL-8B-Instruct-GGUF/resolve/main/mmproj-Qwen3VL-8B-Instruct-Q8_0.gguf",
            sha256="c6ba85508d82f42590e6eb77d5340369ab6fecf107a7561d809523d8aa5f3bfd",
            size=752289728,
        ),
    ),
    Model(
        id="qwen3-vl-4b",
        label="Qwen3-VL 4B",
        file=Download(
            name="Qwen3VL-4B-Instruct-Q4_K_M.gguf",
            url="https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF/resolve/main/Qwen3VL-4B-Instruct-Q4_K_M.gguf",
            sha256="66358cb18bb6b3b1b6675aa412c7a88ef01d228f481184d13668e5201c730a0a",
            size=2497281664,
        ),
        min_vram_gb=0,
        params_b=4.0,
        mmproj=Download(
            name="mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf",
            url="https://huggingface.co/Qwen/Qwen3-VL-4B-Instruct-GGUF/resolve/main/mmproj-Qwen3VL-4B-Instruct-Q8_0.gguf",
            sha256="30ba2c7dd3127a4561b6cba9d13d0f711c91bdb38742e2f56d73c8cb596bd06d",
            size=453974304,
        ),
    ),
]


def pick_vision_model(vram_gb: float) -> Model:
    for m in VISION_MODELS:  # biggest first
        if vram_gb >= m.min_vram_gb:
            return m
    return VISION_MODELS[-1]


def pick_model(vram_gb: float) -> Model:
    """Biggest model that fits. Cards report a bit under their label (8 GB -> 7.98)."""
    for m in MODELS:  # ordered biggest first
        if vram_gb >= m.min_vram_gb:
            return m
    return MODELS[-1]
