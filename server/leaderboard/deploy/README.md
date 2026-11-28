# Deploying the leaderboard

One Python file, no packages. It runs as its own unprivileged user and listens on 127.0.0.1 only.
Nothing else on the server is touched except one `location` block in the maxio nginx site.

```bash
# 1. the service's user, program folder and database folder
sudo useradd --system --no-create-home --shell /usr/sbin/nologin maxio-board
sudo mkdir -p /opt/maxio-leaderboard /var/lib/maxio-leaderboard
sudo cp server.py /opt/maxio-leaderboard/
sudo chown -R maxio-board:maxio-board /var/lib/maxio-leaderboard

# 2. the service
sudo cp deploy/maxio-leaderboard.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now maxio-leaderboard
curl -s http://127.0.0.1:8787/api/health          # {"ok": true}

# 3. nginx: paste deploy/nginx-location.conf into the maxio site's server block, then
sudo nginx -t && sudo systemctl reload nginx
curl -s https://maxio.services/board/api/health   # {"ok": true}
```

Check the other sites on the server still answer after the nginx reload.

Then set `LEADERBOARD_URL = "https://maxio.services/board"` in `app/maxio/score/share.py` and release a
new app version. Until then the leaderboard links stay hidden in the app.

Roll back: `sudo systemctl disable --now maxio-leaderboard`, remove the `location /board/` block,
reload nginx. Scores stay in `/var/lib/maxio-leaderboard/scores.db`; copy that file to back them up.
