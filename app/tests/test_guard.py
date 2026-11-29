"""On-chain guard: hashing, reading approvals, judging them, and checking what is about to be signed.
No test touches the network: the RPC layer is replaced with canned answers."""

import json

import pytest

from maxio.guard import approvals as ap
from maxio.guard import chains, keccak, rpc, tx

OWNER = "0x" + "a1" * 20
TOKEN = "0x" + "70" * 20
APP = "0x" + "c0" * 20  # a contract nobody has heard of
WALLET = "0x" + "ee" * 20  # a plain wallet
PERMIT2 = "0x000000000022d473030f116ddee9f6b43ac78ba3"
ETH = chains.BY_KEY["ethereum"]


def word(n: int) -> str:
    return hex(n)[2:].rjust(64, "0")


def text_word(s: str) -> str:
    return "0x" + word(32) + word(len(s)) + s.encode().hex().ljust(64, "0")


def test_keccak_matches_the_known_answers():
    assert keccak.keccak256(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    assert keccak.selector("transfer(address,uint256)") == "0xa9059cbb"
    assert keccak.selector("approve(address,uint256)") == "0x095ea7b3"
    assert keccak.checksum("0xd8da6bf26964af9d7eed9e03e53415d37aa96045") == "0xd8dA6BF26964aF9D7eEd9e03E53415D37aA96045"


def test_only_read_methods_can_be_sent():
    for method in ("eth_sendRawTransaction", "eth_sendTransaction", "eth_sign", "personal_sign"):
        with pytest.raises(ValueError):
            rpc.call(["http://unused.invalid"], method, [])
        with pytest.raises(ValueError):
            rpc.batch(["http://unused.invalid"], [(method, [])])


def test_every_endpoint_is_https_and_listed_for_settings():
    for c in chains.CHAINS:
        assert all(u.startswith("https://") for u in (*c.rpcs, c.history) if u)
    assert "gateway.tenderly.co" in chains.hosts() and chains.find("ARB").key == "arbitrum"
    assert chains.find("8453").name == "Base" and chains.find("nonsense") is None


def test_the_range_hint_of_an_endpoint_is_understood():
    assert rpc.range_end("Query returned more than 20000 results. Try with this block range [earliest, 0xca519c].") == 0xCA519C
    assert rpc.range_end("rate limit exceeded") is None


def log(spender: str, value: int, block: int, kind=ap.APPROVAL, tx_hash="0x01") -> dict:
    return {"address": TOKEN, "topics": [kind, "0x" + ap.pad(OWNER), "0x" + ap.pad(spender)], "data": "0x" + word(value),
            "blockNumber": hex(block), "logIndex": "0x0", "transactionHash": tx_hash}


def test_the_latest_event_wins_and_revoked_ones_drop_out():
    found = ap.candidates([log(APP, 5, 10), log(APP, 0, 20), log(WALLET, 7, 5), log(WALLET, 9, 30)])
    assert list(found) == [(TOKEN, WALLET, "token")] and found[(TOKEN, WALLET, "token")][:2] == (9, 30)


def fake_chain(monkeypatch, allowance: dict, code: dict, sender: dict, balance: int = 50 * 10**6):
    def batch(urls, calls, size=50):
        out = []
        for method, params in calls:
            if method == "eth_getCode":
                out.append(code.get(params[0], "0x"))
            elif method == "eth_getBalance":
                out.append(hex(3 * 10**18))
            elif method == "eth_getTransactionByHash":
                out.append({"from": sender.get(params[0], OWNER)})
            else:
                data = params[0]["data"]
                if data.startswith(ap.ALLOWANCE):
                    out.append("0x" + word(allowance.get("0x" + data[-40:], 0)))
                elif data == ap.SYMBOL:
                    out.append(text_word("USDX"))
                elif data == ap.DECIMALS:
                    out.append("0x" + word(6))
                else:
                    out.append("0x" + word(balance))
        return out

    monkeypatch.setattr(rpc, "batch", batch)
    monkeypatch.setattr(rpc, "call", lambda urls, method, params: code.get(params[0], "0x"))


def test_a_scan_reports_what_is_still_in_force_and_how_bad_it_is(monkeypatch):
    big = (1 << 256) - 1
    events = [log(APP, big, 10), log(WALLET, big, 11, tx_hash="0x02"), log(PERMIT2, big, 12), log("0x" + "dd" * 20, 9, 13)]
    monkeypatch.setattr(rpc, "logs", lambda url, topics, address=None: events)
    fake_chain(monkeypatch, {APP: big, WALLET: big, PERMIT2: big},  # the last one was used up since
               {APP: "0x6080", PERMIT2: "0x6080", WALLET: "0x"}, {"0x02": "0x" + "99" * 20})
    report = ap.scan(ETH, OWNER.upper().replace("0X", "0x"))
    by_spender = {a.spender: a for a in report.approvals}
    assert set(by_spender) == {APP, WALLET, PERMIT2} and report.native == 3 * 10**18
    assert by_spender[WALLET].risk == "high" and "drainers" in by_spender[WALLET].reasons[0]
    assert by_spender[WALLET].by_owner is False  # someone else sent it: a permit, or a faked event
    assert by_spender[APP].risk == "medium" and "50 USDX" in by_spender[APP].reasons[1]
    assert by_spender[PERMIT2].risk == "low" and by_spender[PERMIT2].spender_label == "Uniswap Permit2"
    assert report.approvals[0].by_owner is True  # what the owner really sent comes first


def test_a_spam_collection_faking_a_permission_is_not_an_alarm():
    fake = ap.Approval(TOKEN, WALLET, "collection", allowance=1, spender_is_contract=False, by_owner=False)
    ap.judge(fake)
    assert fake.risk == "low" and "spam" in fake.reasons[0]
    real = ap.Approval(TOKEN, WALLET, "collection", allowance=1, spender_is_contract=False, by_owner=True)
    ap.judge(real)
    assert real.risk == "high"


def test_a_chain_without_free_history_says_so():
    with pytest.raises(ap.NoHistory):
        ap.scan(chains.BY_KEY["base"], OWNER)


def test_amounts_read_like_money():
    assert ap.amount(1_234_500_000, 6) == "1,234.5" and ap.amount(1 << 255, 18) == "unlimited" and ap.amount(7, 0) == "7"
    assert ap.as_text("0x" + b"MKR".hex().ljust(64, "0")) == "MKR" and ap.as_text(None) == "?"


# ---- check before you sign ---------------------------------------------------------------------
def test_pasted_text_is_read_three_ways():
    call = tx.parse(f"{TOKEN}  {tx.APPROVE}{ap.pad(APP)}{word(5)}")
    assert call["kind"] == "call" and call["to"] == TOKEN and call["data"].startswith(tx.APPROVE)
    as_json = tx.parse(json.dumps({"to": TOKEN, "data": "0x", "value": "0xde0b6b3a7640000", "chainId": 8453}))
    assert as_json["value"] == 10**18 and as_json["chain_id"] == 8453
    assert tx.parse(json.dumps({"primaryType": "Permit", "types": {}, "message": {}}))["kind"] == "message"
    assert tx.parse("0x" + "ab" * 32)["kind"] == "hash"
    for junk in ("hello", "{broken", "0x1234", f"{TOKEN} {APP}"):
        with pytest.raises(tx.Unreadable):
            tx.parse(junk)


def test_an_approval_to_a_wallet_is_danger_and_to_a_stranger_is_caution(monkeypatch):
    fake_chain(monkeypatch, {}, {APP: "0x6080", WALLET: "0x", PERMIT2: "0x6080"}, {})
    unlimited = "f" * 64
    to_wallet = tx.check(f"{TOKEN} {tx.APPROVE}{ap.pad(WALLET)}{unlimited}", ETH)
    assert to_wallet.level == "danger" and "personal wallet" in to_wallet.title and "USDX" in to_wallet.title
    to_stranger = tx.check(f"{TOKEN} {tx.APPROVE}{ap.pad(APP)}{unlimited}", ETH)
    assert to_stranger.level == "caution" and "unlimited" in to_stranger.title
    limited = tx.check(f"{TOKEN} {tx.APPROVE}{ap.pad(PERMIT2)}{word(250 * 10**6)}", ETH)
    assert limited.level == "note" and "250 USDX" in limited.lines[0] and "Uniswap Permit2" in limited.lines[0]
    revoke = tx.check(f"{TOKEN} {tx.APPROVE}{ap.pad(APP)}{word(0)}", ETH)
    assert revoke.level == "note" and "removes" in revoke.title


def test_handing_over_a_collection_and_hidden_approvals_are_flagged(monkeypatch):
    fake_chain(monkeypatch, {}, {APP: "0x6080", TOKEN: "0x6080"}, {})
    collection = tx.check(f"{TOKEN} {tx.APPROVE_ALL}{ap.pad(APP)}{word(1)}", ETH)
    assert collection.level == "danger" and "every NFT" in collection.title
    multicall = next(iter(tx.MULTICALLS))
    bundle = tx.check(f"{APP} {multicall}{word(32)}{tx.APPROVE[2:]}{ap.pad(WALLET)}{'f' * 64}", ETH)
    assert bundle.level == "caution" and "a spending permission" in bundle.lines[1]
    plain = tx.check(json.dumps({"to": WALLET, "data": "0x", "value": hex(2 * 10**18)}), ETH)
    assert plain.level == "note" and plain.title == "This sends 2 ETH"


def test_signatures_that_move_tokens_are_called_out():
    permit = tx.check(json.dumps({"primaryType": "PermitSingle", "domain": {"name": "Permit2"}, "types": {},
                                  "message": {"details": {"token": TOKEN, "amount": "1"}, "spender": WALLET}}), ETH)
    assert permit.level == "danger" and "no gas" in permit.lines[1]
    gift = tx.check(json.dumps({"primaryType": "OrderComponents", "domain": {"name": "Seaport"}, "types": {},
                                "message": {"offer": [{}], "consideration": []}}), ETH)
    assert gift.level == "danger" and "for nothing" in gift.title
    login = tx.check(json.dumps({"primaryType": "Login", "domain": {"name": "Some site"}, "types": {}, "message": {}}), ETH)
    assert login.level == "note"
    assert tx.check("0x" + "00" * 32, ETH).level == "danger"


# ---- in the pet ------------------------------------------------------------------------------------
def test_secrets_are_refused_and_never_reach_the_ai(tmp_path, monkeypatch):
    from maxio.ai import download
    from maxio.guard import words
    from maxio.pet import apps
    monkeypatch.setattr(download, "data_dir", lambda: tmp_path)
    seed = "abandon ability able about above absent absorb abstract absurd abuse access accident"
    assert words.looks_secret(seed) and words.looks_secret("ab" * 32)
    assert not words.looks_secret("what is the best way to cook rice for two people today")
    assert apps.guard_input(seed) == {"ok": True, "panel": "guard"}
    assert "STOP" in apps.GUARD.note and "abandon" not in apps.GUARD.note
    assert apps.guard_input("Why is the sky blue?") is None  # ordinary questions go to the AI


def test_an_address_typed_into_the_pet_is_watched_and_scanned(tmp_path, monkeypatch):
    from maxio.ai import download
    from maxio.guard import store
    from maxio.pet import apps
    monkeypatch.setattr(download, "data_dir", lambda: tmp_path)
    started = []
    monkeypatch.setattr(apps.GUARD, "scan", lambda address: started.append(address) or True)
    apps.GUARD.note = ""
    assert apps.guard_input(OWNER) == {"ok": True, "panel": "guard"}
    assert started == [keccak.checksum(OWNER)] and store.load()["addresses"] == started
    store.remember(started[0], {"high": 1, "medium": 0, "low": 2}, "**Ethereum**: 1 to look at.")
    panel = apps.panel("guard")
    assert "1 to look at" in panel["text"] and [a["id"] for a in panel["actions"]] == ["guard.scan", "guard.forget"]
    assert apps.do("guard.forget", 1) == {"ok": True} and store.load()["addresses"] == []
    assert "never ask for a seed phrase" in apps.panel("guard")["text"]


def test_something_to_sign_typed_into_the_pet_gets_a_verdict(monkeypatch):
    from maxio.pet import apps
    fake_chain(monkeypatch, {}, {WALLET: "0x"}, {})
    assert apps.guard_input(f"{TOKEN} {tx.APPROVE}{ap.pad(WALLET)}{'f' * 64}") == {"ok": True, "panel": "guard"}
    assert "DANGER" in apps.GUARD.note and "Checked on Ethereum" in apps.GUARD.note
    assert apps.guard_input("0x1234")["ok"] is False
