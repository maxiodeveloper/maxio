"""JSON-RPC to public EVM endpoints: plain HTTPS POSTs, no keys, no cookies.

Only read methods are ever sent (eth_call, eth_getCode, eth_getBalance, eth_getLogs,
eth_blockNumber). There is no code path here that signs or broadcasts a transaction.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

from ..ai.download import USER_AGENT

READ_ONLY = {"eth_call", "eth_getCode", "eth_getBalance", "eth_getLogs", "eth_blockNumber", "eth_chainId",
             "eth_getTransactionByHash"}
TIMEOUT = 40
BATCH = 50


class RpcError(RuntimeError):
    """The endpoint answered with an error. ``data`` carries its hint, if any."""

    def __init__(self, message: str, data: str = "") -> None:
        super().__init__(message)
        self.data = data


def _post(url: str, payload) -> object:
    req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return json.loads(resp.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:  # many endpoints put the JSON-RPC error in a 4xx body
        try:
            return json.loads(exc.read().decode("utf-8", "replace"))
        except ValueError:
            host = url.split("/")[2]
            raise OSError(f"HTTP {exc.code} from {host}") from exc


def _result(answer) -> object:
    if not isinstance(answer, dict):
        raise RpcError("The endpoint sent something that is not an answer")
    if "error" in answer:
        err = answer["error"] if isinstance(answer["error"], dict) else {"message": str(answer["error"])}
        raise RpcError(str(err.get("message", "error")), str(err.get("data", "")))
    return answer.get("result")


def _check(method: str) -> None:
    if method not in READ_ONLY:
        raise ValueError(f"{method} is not a read-only method")


def call(urls: tuple[str, ...] | list[str], method: str, params: list) -> object:
    """One read call, trying each endpoint in turn. Raises OSError if none could be reached,
    RpcError if the last one answered with an error."""
    _check(method)
    last: Exception = OSError("no endpoint")
    for url in urls:
        try:
            return _result(_post(url, {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}))
        except (OSError, RpcError, ValueError) as exc:
            last = exc
    raise last


def batch(urls: tuple[str, ...] | list[str], calls: list[tuple[str, list]], size: int = BATCH) -> list[object]:
    """Many read calls in few requests. A call that failed gives None in its place. Use a small
    ``size`` for calls with big answers (contract code), which endpoints refuse in large batches."""
    for method, _ in calls:
        _check(method)
    out: list[object] = []
    for start in range(0, len(calls), size):
        chunk = calls[start:start + size]
        payload = [{"jsonrpc": "2.0", "id": i, "method": m, "params": p} for i, (m, p) in enumerate(chunk)]
        answers: list | None = None
        for url in urls:
            try:
                got = _post(url, payload)
            except (OSError, ValueError):
                continue
            if isinstance(got, list) and len(got) == len(chunk):
                answers = got
                break
        if answers is None:
            raise OSError("No endpoint answered")
        by_id = {a.get("id"): a for a in answers if isinstance(a, dict)}
        for i in range(len(chunk)):
            a = by_id.get(i, {})
            out.append(None if "error" in a or "result" not in a else a["result"])
    return out


def range_end(hint: str) -> int | None:
    """The last block of the range an endpoint suggests, as in
    "Query returned more than 20000 results. Try with this block range [earliest, 0xca519c]."."""
    opened = hint.rfind("[")
    closed = hint.find("]", opened)
    if opened < 0 or closed < 0:
        return None
    parts = hint[opened + 1:closed].split(",")
    try:
        return int(parts[1].strip(), 16) if len(parts) == 2 else None
    except ValueError:
        return None


def logs(url: str, topics: list, address: str | None = None, max_pages: int = 60) -> list[dict]:
    """Every matching event since the chain began. When the endpoint says the answer is too
    big and names a smaller block range, the search continues range by range."""
    found: list[dict] = []
    start = 0
    for _ in range(max_pages):
        query: dict = {"fromBlock": hex(start), "toBlock": "latest", "topics": topics}
        if address:
            query["address"] = address
        try:
            found += call([url], "eth_getLogs", [query])  # type: ignore[operator]
            return found
        except RpcError as exc:
            end = range_end(exc.data or str(exc))
            if end is None or end < start:
                raise
            found += call([url], "eth_getLogs", [{**query, "toBlock": hex(end)}])  # type: ignore[operator]
            start = end + 1
    raise RpcError("This address has more history than can be read in one go")
