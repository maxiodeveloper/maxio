"""Check before you sign: what a transaction or a signature request would really do.

The user pastes what the wallet shows (the contract address and the data, a transaction as
JSON, or a typed message to sign). maxio decodes it, looks at who is on the other side, and
says in plain words what is being handed over. It never says "safe": it says what it found.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from . import rpc
from .approvals import DECIMALS, EIP7702, KNOWN, SYMBOL, UNLIMITED, amount, as_int, as_text, is_address, word_address
from .chains import BY_ID, Chain
from .keccak import checksum, selector

APPROVE = selector("approve(address,uint256)")
INCREASE = selector("increaseAllowance(address,uint256)")
APPROVE_ALL = selector("setApprovalForAll(address,bool)")
TRANSFER = selector("transfer(address,uint256)")
TRANSFER_FROM = selector("transferFrom(address,address,uint256)")
SAFE_TRANSFER = selector("safeTransferFrom(address,address,uint256)")
PERMIT = selector("permit(address,address,uint256,uint256,uint8,bytes32,bytes32)")
PERMIT2_APPROVE = selector("approve(address,address,uint160,uint48)")
MULTICALLS = {selector("multicall(bytes[])"), selector("multicall(uint256,bytes[])"),
              selector("multicall(bytes32,bytes[])"), selector("execute(bytes,bytes[],uint256)"),
              selector("execute(bytes,bytes[])")}
PERMIT_TYPES = {"Permit", "PermitSingle", "PermitBatch", "PermitTransferFrom", "PermitBatchTransferFrom",
                "PermitWitnessTransferFrom", "PermitBatchWitnessTransferFrom"}
LEVELS = ("danger", "caution", "note")


@dataclass
class Verdict:
    level: str  # "danger", "caution" or "note" (nothing alarming was found, which is not a promise)
    title: str
    lines: list[str] = field(default_factory=list)


class Unreadable(ValueError):
    """The pasted text is not a transaction or a message maxio can read."""


def _hex(text: str) -> bool:
    t = text.lower().removeprefix("0x")
    return text.lower().startswith("0x") and len(t) % 2 == 0 and all(c in "0123456789abcdef" for c in t)


def parse(text: str) -> dict:
    """{"kind": "message", "typed": {...}} or {"kind": "call", "to", "data", "from", "value", "chain_id"}.
    Raises Unreadable."""
    raw = text.strip()
    if raw.startswith("{"):
        try:
            obj = json.loads(raw)
        except ValueError as exc:
            raise Unreadable("That looks like JSON but it is cut off or broken. Copy all of it.") from exc
        if not isinstance(obj, dict):
            raise Unreadable("I expected one transaction or one message.")
        if "primaryType" in obj or "types" in obj:
            return {"kind": "message", "typed": obj}
        to, data = str(obj.get("to") or ""), str(obj.get("data") or obj.get("input") or "0x")
        if not is_address(to) or not _hex(data):
            raise Unreadable("This JSON has no valid \"to\" address and \"data\".")
        chain = obj.get("chainId")
        return {"kind": "call", "to": to.lower(), "data": data.lower(), "from": str(obj.get("from") or "").lower(),
                "value": as_int(obj.get("value")) if str(obj.get("value") or "").startswith("0x")
                else int(obj.get("value") or 0),
                "chain_id": as_int(chain) if str(chain or "").startswith("0x") else int(chain or 0)}
    parts = raw.replace(",", " ").split()
    addresses = [p for p in parts if is_address(p)]
    blobs = [p for p in parts if _hex(p) and not is_address(p)]
    if len(addresses) == 1 and len(blobs) <= 1:
        return {"kind": "call", "to": addresses[0].lower(), "data": (blobs[0] if blobs else "0x").lower(),
                "from": "", "value": 0, "chain_id": 0}
    if not addresses and len(blobs) == 1 and len(blobs[0]) == 66:
        return {"kind": "hash", "hash": blobs[0].lower()}
    raise Unreadable("Paste the contract address and the data the wallet shows (two values starting with 0x), "
                     "or the whole message it asks you to sign.")


def _who(address: str, is_contract: bool | None) -> str:
    label = KNOWN.get(address.lower(), "")
    full = checksum(address)
    short = full[:8] + "…" + full[-4:]
    if label:
        return f"{label} ({short})"
    if is_contract is False:
        return f"a personal wallet address ({short})"
    if is_contract is None:
        return f"an address maxio does not recognise ({short})"
    return f"a contract maxio does not recognise ({short})"


def _spender_verdict(what: str, spender: str, is_contract: bool | None, unlimited: bool, token: str) -> Verdict:
    who = _who(spender, is_contract)
    known = spender.lower() in KNOWN
    if is_contract is False:
        return Verdict("danger", f"This lets a personal wallet take your {token}",
                       [f"{what} goes to {who}.",
                        "Real apps receive permissions through contracts. A plain wallet asking for one is the "
                        "classic drainer pattern. Do not sign unless that wallet is yours."])
    if unlimited and not known:
        return Verdict("caution", f"This gives unlimited access to your {token}",
                       [f"{what} goes to {who}.",
                        f"It could take all of your {token}, now or any time later, without asking again.",
                        "If you trust this app, a limited amount (only what you are about to use) is the safer choice."])
    return Verdict("note", f"This gives access to your {token}",
                   [f"{what} goes to {who}.", "Known name or limited amount: nothing alarming found. Check that the "
                    "site you are on is the real one."])


def _token(chain: Chain, address: str) -> tuple[str, int]:
    """(symbol, decimals) of a token contract; ("this token", 18) if it does not answer."""
    try:
        got = rpc.batch(chain.rpcs, [("eth_call", [{"to": address, "data": SYMBOL}, "latest"]),
                                     ("eth_call", [{"to": address, "data": DECIMALS}, "latest"])])
    except OSError:
        return "this token", 18
    symbol = as_text(got[0])
    return ("this token" if symbol == "?" else symbol), (min(as_int(got[1]), 36) if got[1] else 18)


def _is_contract(chain: Chain, address: str) -> bool | None:
    """None when the chain could not be asked."""
    try:
        code = str(rpc.call(chain.rpcs, "eth_getCode", [address, "latest"]) or "0x").lower()
    except (OSError, rpc.RpcError):
        return None
    return len(code) > 2 and not code.startswith(EIP7702)


def check_call(chain: Chain, to: str, data: str, value: int = 0) -> Verdict:
    """What sending ``data`` to ``to`` would do."""
    body = data.removeprefix("0x")
    method, args = "0x" + body[:8], body[8:]
    words = [args[i:i + 64] for i in range(0, len(args) - len(args) % 64, 64)]
    coin = f"{amount(value, 18)} {chain.symbol}"
    if not body:
        target = _who(to, _is_contract(chain, to))
        return Verdict("note", f"This sends {coin}", [f"It goes to {target}.", "A plain payment: it gives no "
                       "permission over your tokens. Check the address character by character."])
    if method in (APPROVE, INCREASE) and len(words) >= 2:
        symbol, decimals = _token(chain, to)
        spender, raw = word_address(words[0]), int(words[1], 16)
        if raw == 0 and method == APPROVE:
            return Verdict("note", f"This removes a permission over your {symbol}",
                           [f"{_who(spender, None)} will no longer be able to move it. Revoking is harmless."])
        size = "An unlimited amount" if raw >= UNLIMITED else f"{amount(raw, decimals)} {symbol}"
        return _spender_verdict(f"{size} of spending permission", spender, _is_contract(chain, spender),
                                raw >= UNLIMITED, symbol)
    if method == APPROVE_ALL and len(words) >= 2:
        operator, on = word_address(words[0]), int(words[1], 16) != 0
        if not on:
            return Verdict("note", "This removes a permission over a whole NFT collection",
                           [f"{_who(operator, None)} will no longer be able to move those NFTs."])
        verdict = _spender_verdict("Control of every NFT you hold in this collection", operator,
                                   _is_contract(chain, operator), True, "NFTs")
        if verdict.level == "caution":
            verdict.level, verdict.title = "danger", "This hands over every NFT of a collection"
            verdict.lines.append("Marketplaces ask for this once, on their own site. Anywhere else, a request "
                                 "like this is how NFT wallets get emptied.")
        return verdict
    if method == PERMIT2_APPROVE and len(words) >= 3:
        symbol, decimals = _token(chain, word_address(words[0]))
        spender, raw = word_address(words[1]), int(words[2], 16)
        size = "An unlimited amount" if raw >= (1 << 159) else f"{amount(raw, decimals)} {symbol}"
        return _spender_verdict(f"{size} of spending permission (through Permit2)", spender,
                                _is_contract(chain, spender), raw >= (1 << 159), symbol)
    if method == TRANSFER and len(words) >= 2:
        symbol, decimals = _token(chain, to)
        receiver = word_address(words[0])
        return Verdict("note", f"This sends {amount(int(words[1], 16), decimals)} {symbol}",
                       [f"It goes to {_who(receiver, _is_contract(chain, receiver))}.",
                        "A transfer cannot be undone. Check the address character by character."])
    if method in (TRANSFER_FROM, SAFE_TRANSFER) and len(words) >= 3:
        return Verdict("caution", "This moves a token or an NFT out of a wallet",
                       [f"From {_who(word_address(words[0]), None)} to {_who(word_address(words[1]), None)}.",
                        "Make sure the receiving address is one you chose."])
    inner = [name for name, sig in (("a spending permission", APPROVE[2:]), ("control of an NFT collection",
             APPROVE_ALL[2:]), ("a permit", PERMIT[2:])) if sig in args]
    is_contract = _is_contract(chain, to)
    if method in MULTICALLS or inner:
        lines = [f"It is sent to {_who(to, is_contract)} and bundles several actions into one."]
        if inner:
            lines.append("Inside it maxio found: " + ", ".join(inner) + ". Bundles are how a harmless-looking "
                         "button hides an approval.")
        else:
            lines.append("maxio found no approval inside, but cannot read every kind of bundle.")
        return Verdict("caution" if inner or to.lower() not in KNOWN else "note", "This runs several actions at once",
                       lines)
    if is_contract is False:
        return Verdict("caution", "This sends data to a personal wallet address",
                       [f"{_who(to, False)} is not a contract, so the data does nothing useful there.",
                        f"What does happen: {coin} leaves your wallet." if value else
                        "Legitimate apps do not ask for this."])
    extra = [f"It also sends {coin} along."] if value else []
    return Verdict("note", "maxio does not know this function",
                   [f"It calls function {method} on {_who(to, is_contract)}.", *extra,
                    "maxio reads approvals, transfers and bundles. For anything else, check that you opened the "
                    "site yourself and not from a link someone sent you."])


def check_message(typed: dict) -> Verdict:
    """A typed message (EIP-712) the wallet asks to sign."""
    kind = str(typed.get("primaryType") or "")
    message = typed.get("message") if isinstance(typed.get("message"), dict) else {}
    domain = typed.get("domain") if isinstance(typed.get("domain"), dict) else {}
    name = str(domain.get("name") or "an unnamed app")[:40]
    if kind in PERMIT_TYPES:
        details = message.get("details") if isinstance(message.get("details"), dict) else {}
        spender = str(message.get("spender") or details.get("spender") or "")
        who = _who(spender, None) if is_address(spender) else "the address named in the message"
        return Verdict("danger" if not is_address(spender) or spender.lower() not in KNOWN else "caution",
                       "This signature gives away access to your tokens",
                       [f"It is a permit for {name}: it lets {who} move your tokens.",
                        "It costs no gas and no transaction appears, which is why scam sites prefer it. Whoever "
                        "holds this signature can use it later.",
                        "Sign it only on a site you opened yourself, for a trade you are making right now."])
    if kind in ("OrderComponents", "Order", "BulkOrder"):
        offer, wanted = message.get("offer") or [], message.get("consideration") or []
        lines = [f"It is a marketplace order ({name}): you offer {len(offer)} item(s) and ask for "
                 f"{len(wanted)} in return."]
        if offer and not wanted:
            return Verdict("danger", "This order gives your items away for nothing", lines +
                           ["Nothing comes back to you. This is how NFTs are stolen with one signature."])
        return Verdict("caution", "This signs a marketplace order", lines +
                       ["Check the price it lists. A signed order can be filled by anyone, any time before it "
                        "expires."])
    label = kind or "typed"
    return Verdict("note", "maxio does not recognise this message",
                   [f"It is a {label} message for {name}.",
                    "Logging in to a site looks like this and is harmless. If the text mentions tokens, amounts or "
                    "a spender, do not sign."])


def check(text: str, chain: Chain) -> Verdict:
    """Everything above, from pasted text. Raises Unreadable."""
    what = parse(text)
    if what["kind"] == "message":
        return check_message(what["typed"])
    if what["kind"] == "hash":
        return Verdict("danger", "This asks you to sign something unreadable",
                       ["It is a bare 32-byte value, so nobody can tell what it stands for. A signature like this "
                        "can authorise anything, including emptying the wallet. Do not sign it."])
    chain = BY_ID.get(what["chain_id"], chain)
    return check_call(chain, what["to"], what["data"], what["value"])
