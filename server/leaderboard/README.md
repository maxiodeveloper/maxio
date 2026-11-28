# maxio leaderboard

A small HTTP service for the opt-in PC Score leaderboard. Python 3.10+ standard library only.

```bash
python server.py --port 8787 --db /var/lib/maxio/scores.db --trust-proxy
```

Run it on 127.0.0.1 behind a reverse proxy that terminates TLS (see `deploy/` for a systemd unit, an nginx
snippet and step-by-step notes),
passing `X-Forwarded-For`. Then set `LEADERBOARD_URL` in `app/maxio/score/share.py` to the public
`https://` address and release a new app version: sharing is hidden in the app until that is set.

What it stores per shared score: time, display name (or "Anonymous rig"), score and its three
parts, formula and app version, graphics card name and VRAM, processor name, RAM. Nothing else.
The sender's address is kept in memory for the rate limit (6 shares per hour) and is never written
to the database or a log.

Tests live with the app: `app/tests/test_share.py` starts this server on a local port.
