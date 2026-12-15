#!/bin/bash
# Optional: let the agent publish files to ONE GitHub repo (and its GitHub Pages site).
# Run as root after install.sh:   sudo bash publish-setup.sh <owner>/<repo>
# Prints a public deploy key: add it to that repo with "Allow write access", then turn on Pages.
set -euo pipefail
REPO="${1:?usage: sudo bash publish-setup.sh <owner>/<repo>}"
[[ "$REPO" =~ ^[A-Za-z0-9-]+/[A-Za-z0-9._-]+$ ]] || { echo "bad repo name: $REPO"; exit 1; }
SRC=$(cd "$(dirname "$0")" && pwd)

install -o root -g root -m 755 "$SRC/tds-publish" /usr/local/sbin/tds-publish
install -d -m 700 -o root -g root /etc/tds-publish /var/lib/tds-publish
printf '{"repo": "%s"}\n' "$REPO" > /etc/tds-publish/config.json
chmod 600 /etc/tds-publish/config.json
[ -f /etc/tds-publish/id_ed25519 ] || ssh-keygen -q -t ed25519 -N "" -C "tds-p2-publish deploy key" -f /etc/tds-publish/id_ed25519
chmod 600 /etc/tds-publish/id_ed25519

# the agent may run the publisher as root, but can never read the key itself
grep -q tds-publish /etc/sudoers.d/tds-agent || echo 'agent ALL=(root) NOPASSWD: /usr/local/sbin/tds-publish' >> /etc/sudoers.d/tds-agent
visudo -cf /etc/sudoers.d/tds-agent

cat <<EOF

Next, on GitHub (repo $REPO, it must have at least one commit, e.g. a README):
  1. Settings -> Deploy keys -> Add deploy key, tick "Allow write access", paste:

$(cat /etc/tds-publish/id_ed25519.pub)

  2. Settings -> Pages -> Deploy from a branch -> main, / (root) -> Save
  3. Test:
     echo '{"files":{"index.html":"<h1>publish OK</h1>"},"folder":"selftest"}' | sudo -u agent sudo -n /usr/local/sbin/tds-publish
     -> "ok": true and "pages_live": true (about 30-60 s)
  4. sudo systemctl restart tds-agent
EOF
