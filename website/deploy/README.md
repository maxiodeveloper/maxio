# Deploying the website

The site is a static export served by nginx from `/var/www/maxio/current`, a symlink to a folder in
`/var/www/maxio/releases/`. Installers are served from `/var/www/maxio/downloads/` (see
`nginx-downloads.conf`), outside the releases, so a deploy never removes them.

```bash
cd website && npm run build                  # writes out/ (trailingSlash: download/index.html)
tar -czf site.tgz -C out .
scp site.tgz <vps>:/tmp/maxio-site.tgz
# on the VPS
REL=/var/www/maxio/releases/<date>-<name>
mkdir -p $REL && tar -xzf /tmp/maxio-site.tgz -C $REL && chmod -R a+rX $REL
cd /var/www/maxio && ln -sfn $REL current.tmp && mv -T current.tmp current
```

No nginx reload is needed. Roll back by pointing `current` at the previous release folder the same way.
After a deploy, check that the home page, `/download/`, the installer link and the other sites on the
server still answer.

The download page reads `release/releases.json` at build time: the first entry is the current download,
the rest are listed as earlier versions with their change logs.
