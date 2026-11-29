"""Which apps may still move the tokens of an address, and how worrying each permission is.

An ERC-20 "approval" lets another address (the spender) take tokens later without asking
again. Wallet drainers live on approvals people forgot or were tricked into. The scan reads
every Approval and ApprovalForAll event the address ever emitted, keeps the latest for each
token and spender, then asks the chain what is still in force today, because events alone
go stale (an allowance may have been used up or revoked since).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from . import rpc
from .chains import Chain
from .keccak import checksum, selector, topic

APPROVAL = topic("Approval(address,address,uint256)")
APPROVAL_ALL = topic("ApprovalForAll(address,address,bool)")
ALLOWANCE = selector("allowance(address,address)")
IS_APPROVED_ALL = selector("isApprovedForAll(address,address)")
BALANCE_OF = selector("balanceOf(address)")
SYMBOL = selector("symbol()")
DECIMALS = selector("decimals()")
UNLIMITED = 1 << 200  # anything this large is "as much as there will ever be"
MAX_PAIRS = 400  # token and spender pairs checked against the chain, newest first
EIP7702 = "0xef0100"  # the code of a wallet that delegates to a contract: still a wallet

# Spenders many people approve on purpose. A label is information, not a guarantee.
KNOWN = {
    "0x000000000022d473030f116ddee9f6b43ac78ba3": "Uniswap Permit2",
    "0x7a250d5630b4cf539739df2c5dacb4c659f2488d": "Uniswap V2 router",
    "0xe592427a0aece92de3edee1f18e0157c05861564": "Uniswap V3 router",
    "0x68b3465833fb72a70ecdf485e0e4c7bd8665fc45": "Uniswap router 2",
    "0x1111111254eeb25477b68fb85ed929f73a960582": "1inch router v5",
    "0x1111111254fb6c44bac0bed2854e76f90643097d": "1inch router v4",
    "0xdef1c0ded9bec7f1a1670819833240f027b25eff": "0x exchange proxy",
    "0x1e0049783f008a0085193e00003d00cd54003c71": "OpenSea conduit",
    "0xc92e8bdf79f0507f65a392b0ab4667716bfe0110": "CoW Protocol relayer",
}
RISKS = ("high", "medium", "low")


class NoHistory(RuntimeError):
    """This chain has no free endpoint that searches its whole event log."""


def is_address(text: str) -> bool:
    t = text.strip()
    return len(t) == 42 and t[:2].lower() == "0x" and all(c in "0123456789abcdefABCDEF" for c in t[2:])


def pad(address: str) -> str:
    """An address as one 32-byte ABI word (hex, no 0x)."""
    return address.lower().removeprefix("0x").rjust(64, "0")


def word_address(word: str) -> str:
    return "0x" + word.removeprefix("0x")[-40:].lower()


def as_int(value: object) -> int:
    text = str(value or "").removeprefix("0x")[:64]
    return int(text, 16) if text else 0


def as_text(value: object) -> str:
    """A symbol() answer: an ABI string, or the bytes32 some old tokens return."""
    raw = bytes.fromhex(str(value or "").removeprefix("0x")) if value else b""
    if len(raw) >= 96 and int.from_bytes(raw[:32], "big") == 32:
        size = int.from_bytes(raw[32:64], "big")
        raw = raw[64:64 + min(size, 64)]
    text = raw.rstrip(bytes(1)).decode("utf-8", "replace")
    clean = "".join(c for c in text if c.isprintable() and c.isascii()).strip()
    return clean[:16] or "?"


def amount(raw: int, decimals: int) -> str:
    """Token units for people: 1,234.5 (at most 4 decimals)."""
    if raw >= UNLIMITED:
        return "unlimited"
    whole, part = divmod(raw, 10 ** decimals) if decimals else (raw, 0)
    frac = str(part).rjust(decimals, "0")[:4].rstrip("0") if decimals else ""
    return f"{whole:,}" + (f".{frac}" if frac else "")


@dataclass
class Approval:
    token: str
    spender: str
    kind: str  # "token" (an amount of an ERC-20) or "collection" (every NFT of a collection)
    symbol: str = "?"
    decimals: int = 18
    allowance: int = 0
    balance: int = 0  # what the owner holds of this token right now
    spender_is_contract: bool = True
    spender_label: str = ""
    block: int = 0
    tx: str = ""  # the transaction that set it
    # False when someone else sent that transaction: a signed permit message, or a spam token that
    # faked the event to show up in tools like this one. The chain cannot tell the two apart.
    by_owner: bool = True
    risk: str = "low"
    reasons: list[str] = field(default_factory=list)

    @property
    def exposed(self) -> int:
        """How much could be taken today."""
        return min(self.allowance, self.balance)


@dataclass
class Report:
    chain: str
    owner: str
    approvals: list[Approval]
    events: int = 0  # approval events found in the history
    capped: bool = False  # more pairs than MAX_PAIRS: the oldest were not checked
    native: int = 0  # balance of the gas coin, in wei

    def count(self, risk: str) -> int:
        return sum(1 for a in self.approvals if a.risk == risk)


def candidates(logs: list[dict]) -> dict[tuple[str, str, str], tuple[int, int, str]]:
    """{(token, spender, kind): (value, block, transaction)} from raw events, latest event winning."""
    def order(log: dict) -> tuple[int, int]:
        return as_int(log.get("blockNumber")), as_int(log.get("logIndex"))

    latest: dict[tuple[str, str, str], tuple[int, int, str]] = {}
    for log in sorted(logs, key=order):
        topics = log.get("topics") or []
        if len(topics) != 3:  # four topics is one single NFT, which is not worth a warning
            continue
        kind = "token" if topics[0] == APPROVAL else "collection" if topics[0] == APPROVAL_ALL else ""
        if kind:
            key = (str(log.get("address", "")).lower(), word_address(topics[2]), kind)
            latest[key] = (as_int(log.get("data")), as_int(log.get("blockNumber")), str(log.get("transactionHash", "")))
    return {k: v for k, v in latest.items() if v[0]}


def judge(a: Approval) -> None:
    """Set ``risk`` and the reasons, in plain words."""
    who = a.spender_label or "a contract maxio does not recognise"
    if a.kind == "collection" and not a.by_owner:
        # Nobody can set this for you with a signature, so the event is made up by the collection itself.
        a.risk = "low"
        a.reasons = ["A spam NFT that fakes a permission so it shows up in tools like this one. Ignore it and "
                     "do not visit any site it names."]
        return
    if not a.spender_is_contract:
        a.risk = "high"
        a.reasons = ["The spender is a plain wallet address, not an app. Real apps use contracts; a personal "
                     "wallet holding this permission is how drainers work."]
    elif a.kind == "collection":
        a.risk = "low" if a.spender_label else "medium"
        a.reasons = [f"{who[0].upper() + who[1:]} can move every NFT of this collection."]
    elif a.allowance >= UNLIMITED:
        a.risk = "low" if a.spender_label else "medium"
        a.reasons = [f"Unlimited amount, given to {who}."]
    else:
        a.risk = "low"
        a.reasons = [f"Limited to {amount(a.allowance, a.decimals)} {a.symbol}, given to {who}."]
    if a.kind == "token" and a.exposed and a.risk != "low":
        a.reasons.append(f"You hold {amount(a.balance, a.decimals)} {a.symbol} right now, and "
                         f"{amount(a.exposed, a.decimals)} of it could be taken.")


def scan(chain: Chain, owner: str, progress: Callable[[str], None] = lambda text: None) -> Report:
    """Every approval of ``owner`` that is still in force on ``chain``. Network errors raise OSError
    or rpc.RpcError; a chain without a history endpoint raises NoHistory."""
    if not chain.history:
        raise NoHistory(chain.name)
    owner = owner.strip().lower()
    progress(f"Reading the history of this address on {chain.name}")
    logs = rpc.logs(chain.history, [[APPROVAL, APPROVAL_ALL], "0x" + pad(owner)])
    pairs = sorted(candidates(logs).items(), key=lambda item: -item[1][1])
    capped = len(pairs) > MAX_PAIRS
    pairs = pairs[:MAX_PAIRS]

    progress(f"Checking {len(pairs)} permission{'' if len(pairs) == 1 else 's'} against the chain")

    def question(key: tuple[str, str, str]) -> tuple[str, list]:
        token, spender, kind = key
        method = ALLOWANCE if kind == "token" else IS_APPROVED_ALL
        return "eth_call", [{"to": token, "data": method + pad(owner) + pad(spender)}, "latest"]

    answers = rpc.batch(chain.rpcs, [question(key) for key, _ in pairs]) if pairs else []
    found = [Approval(key[0], key[1], key[2], allowance=as_int(answer), block=seen[1], tx=seen[2])
             for (key, seen), answer in zip(pairs, answers) if as_int(answer)]

    progress("Looking at who holds these permissions")
    tokens = sorted({a.token for a in found})
    spenders = sorted({a.spender for a in found})
    calls: list[tuple[str, list]] = []
    for token in tokens:
        calls += [("eth_call", [{"to": token, "data": SYMBOL}, "latest"]),
                  ("eth_call", [{"to": token, "data": DECIMALS}, "latest"]),
                  ("eth_call", [{"to": token, "data": BALANCE_OF + pad(owner)}, "latest"])]
    calls.append(("eth_getBalance", [owner, "latest"]))
    facts = rpc.batch(chain.rpcs, calls)
    about = {token: facts[i * 3:i * 3 + 3] for i, token in enumerate(tokens)}
    codes = rpc.batch(chain.rpcs, [("eth_getCode", [spender, "latest"]) for spender in spenders], size=6)
    code = {spender: str(answer or "") for spender, answer in zip(spenders, codes)}
    senders = rpc.batch(chain.rpcs, [("eth_getTransactionByHash", [a.tx]) for a in found]) if found else []
    for a, sent in zip(found, senders):
        a.by_owner = isinstance(sent, dict) and str(sent.get("from", "")).lower() == owner
    for a in found:
        symbol, decimals, balance = about[a.token]
        a.symbol = as_text(symbol)
        a.decimals = min(as_int(decimals), 36) if a.kind == "token" else 0
        a.balance = as_int(balance)
        # Unknown code (the endpoint did not answer) counts as a contract: never cry wolf on a guess.
        a.spender_is_contract = code[a.spender] == "" or (len(code[a.spender]) > 2
                                                          and not code[a.spender].lower().startswith(EIP7702))
        a.spender_label = KNOWN.get(a.spender, "")
        judge(a)
    found.sort(key=lambda a: (not a.by_owner, RISKS.index(a.risk), -(a.exposed > 0), -a.block))
    return Report(chain.key, checksum(owner), found, len(logs), capped, as_int(facts[-1]))
