"""Plain-words reports for the pet, and the one thing the guard refuses to read: secrets."""

from __future__ import annotations

from .approvals import Approval, Report, amount
from .chains import BY_KEY, CHAINS
from .keccak import checksum
from .tx import Verdict

SHOWN = 6  # permissions listed per chain; the rest are counted
SEED_SIZES = (12, 15, 18, 21, 24)
SECRET = ("That looks like a seed phrase or a private key. Never type it into any app or site, this one "
          "included. I did not keep it and did not send it anywhere. If you have pasted it somewhere else "
          "today, move your funds to a new wallet.")
INTRO = ("Paste a wallet address into the ask line and I list every app that can still move its tokens. "
         "Paste what a wallet asks you to sign and I say what it would do.\n\n"
         "I only read public chain data. I never ask for a seed phrase or a private key, and I cannot sign "
         "or send anything.")


def looks_secret(text: str) -> bool:
    """A recovery phrase (12 to 24 short lowercase words) or a bare 64-digit hex key."""
    t = text.strip()
    words = t.split()
    if len(words) in SEED_SIZES and all(w.isalpha() and w.islower() and w.isascii() and 3 <= len(w) <= 8 for w in words):
        return True
    return len(t) == 64 and all(c in "0123456789abcdefABCDEF" for c in t)


def short(address: str) -> str:
    full = checksum(address)
    return full[:8] + "…" + full[-4:]


def _line(a: Approval) -> str:
    what = f"{a.symbol}" if a.kind == "token" else f"NFT collection {a.symbol}"
    holder = a.spender_label or ("a personal wallet" if not a.spender_is_contract else "unknown contract")
    origin = "" if a.by_owner else " Not sent by this address: a signed permit, or a spam token faking it."
    return f"- **{a.risk.upper()}** {what} → {holder} ({short(a.spender)}). {' '.join(a.reasons)}{origin}"


def chain_report(report: Report) -> str:
    name = BY_KEY[report.chain].name
    worth = [a for a in report.approvals if a.risk != "low"]
    fine = len(report.approvals) - len(worth)
    if not report.approvals:
        return f"**{name}**: no permission is in force."
    head = f"**{name}**: {len(worth)} to look at, {fine} to known apps or for limited amounts."
    lines = [_line(a) for a in worth[:SHOWN]]
    if len(worth) > SHOWN:
        lines.append(f"- and {len(worth) - SHOWN} more like these.")
    if report.capped:
        lines.append("- This address has a very long history; only its newest permissions were checked.")
    return "\n".join([head, *lines])


def scan_report(address: str, reports: list[Report], failed: list[str]) -> str:
    parts = [chain_report(r) for r in reports]
    if failed:
        parts.append("Could not be read right now: " + ", ".join(failed) + ".")
    blind = [c.name for c in CHAINS if not c.history]
    parts.append(f"Not covered yet: {', '.join(blind)} (no free endpoint lists old permissions there).")
    if any(a.risk != "low" for r in reports for a in r.approvals):
        parts.append("To remove a permission, revoke it from your own wallet (or a tool such as revoke.cash). "
                     "maxio never signs anything for you.")
    return "\n\n".join(parts)


def verdict_report(v: Verdict) -> str:
    label = {"danger": "DANGER", "caution": "CAREFUL", "note": "NOTHING ALARMING FOUND"}[v.level]
    return f"**{label}: {v.title}**\n\n" + "\n\n".join(v.lines)


def coin(report: Report) -> str:
    return f"{amount(report.native, 18)} {BY_KEY[report.chain].symbol}"
