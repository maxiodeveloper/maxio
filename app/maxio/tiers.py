"""VRAM tiers. Same wording as the website's "Will my rig run it?" picker
(website/components/VramPicker.tsx); keep the two in sync."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Tier:
    gb: int
    label: str
    level: str
    fit: float  # 0..1, how much of maxio this card unlocks
    text: str


BELOW = Tier(0, "Under 6 GB", "Starter", 0.15,
             "PC Score works everywhere. Private AI falls back to small models and runs slower.")

TIERS = [
    Tier(6, "6 GB", "Basics", 0.35,
         "PC Score, a compact private AI and the trading desk. Image generation works, a little slower."),
    Tier(8, "8 GB", "Everything in release 1", 0.55,
         "7 to 8B chat models, chart reading and transcription all run on the card."),
    Tier(12, "12 GB", "Roomier", 0.7,
         "Longer memory for big documents, faster image generation, and room to earn while idle."),
    Tier(16, "16 GB", "Creator", 0.85,
         "12 to 14B models, video upscaling and heavier creative jobs."),
    Tier(24, "24 GB+", "Maxed out", 1.0,
         "Large models, several apps at once, and the most demand when you rent out your GPU."),
]


def tier_for(vram_gb: float) -> Tier:
    """Drivers report slightly under the label (an 8 GB card reads 7.98 GiB), so round first."""
    rounded = round(vram_gb)
    best = BELOW
    for t in TIERS:
        if rounded >= t.gb:
            best = t
    return best
