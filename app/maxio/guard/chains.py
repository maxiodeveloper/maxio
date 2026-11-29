"""The EVM chains the guard knows, and the public endpoints it reads them through.

Two kinds of endpoint. ``rpcs`` answer questions about the present (balances, allowances,
contract code) and are tried in order. ``history`` is the one endpoint that searches the whole
event log of a chain for free; few do, so chains without one can check a transaction before it
is signed but cannot list old approvals until the user adds an endpoint of their own.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Chain:
    key: str
    name: str
    chain_id: int
    symbol: str  # the coin that pays for gas
    rpcs: tuple[str, ...]
    history: str = ""  # endpoint that searches all past events, "" if no free one exists
    explorer: str = ""


CHAINS = (
    Chain("ethereum", "Ethereum", 1, "ETH",
          ("https://ethereum-rpc.publicnode.com", "https://1rpc.io/eth", "https://rpc.mevblocker.io"),
          "https://gateway.tenderly.co/public/mainnet", "https://etherscan.io"),
    Chain("arbitrum", "Arbitrum", 42161, "ETH",
          ("https://arbitrum-one-rpc.publicnode.com", "https://1rpc.io/arb"),
          "https://gateway.tenderly.co/public/arbitrum", "https://arbiscan.io"),
    Chain("optimism", "Optimism", 10, "ETH",
          ("https://optimism-rpc.publicnode.com", "https://1rpc.io/op"),
          "https://gateway.tenderly.co/public/optimism", "https://optimistic.etherscan.io"),
    Chain("polygon", "Polygon", 137, "POL",
          ("https://polygon-bor-rpc.publicnode.com", "https://1rpc.io/matic"),
          "https://gateway.tenderly.co/public/polygon", "https://polygonscan.com"),
    Chain("base", "Base", 8453, "ETH",
          ("https://base-rpc.publicnode.com", "https://1rpc.io/base"), "", "https://basescan.org"),
    Chain("bnb", "BNB Chain", 56, "BNB",
          ("https://bsc-rpc.publicnode.com", "https://1rpc.io/bnb"), "", "https://bscscan.com"),
)
BY_KEY = {c.key: c for c in CHAINS}
BY_ID = {c.chain_id: c for c in CHAINS}
_ALIASES = {"eth": "ethereum", "mainnet": "ethereum", "arb": "arbitrum", "op": "optimism", "matic": "polygon",
            "bsc": "bnb", "bnb chain": "bnb"}


def find(name: str) -> Chain | None:
    """A chain by key, name or chain id (base, Arbitrum, 137)."""
    wanted = name.strip().lower()
    for c in CHAINS:
        if wanted in (c.key, c.name.lower(), str(c.chain_id)):
            return c
    return BY_KEY.get(_ALIASES.get(wanted, ""))


def hosts() -> list[str]:
    """Every host the guard may contact, for the list in Settings."""
    seen: list[str] = []
    for c in CHAINS:
        for url in (*c.rpcs, c.history):
            host = url.split("/")[2] if url else ""
            if host and host not in seen:
                seen.append(host)
    return seen
