#!/bin/bash
# GA6 night-chart watcher: one-time setup on an Ubuntu 22.04/24.04 server (ARM or x86).
#   sudo bash setup.sh        (from this folder; safe to run again)
# Installs: 2 GB swap (if none), Node 22, user ga6, the watcher in /opt/ga6, the Playwright MCP + headless
# Chromium, Claude Code for ga6, an SSH deploy key, the key proxy (user ga6key; holds the exam email and token so the
# watcher and its AI never do), the systemd services (watcher installed, NOT started) and the `ga6-watcher` /
# `ga6-secrets` helpers. If the Project 2 Telegram agent is on this box (user `agent`), alerts go to Telegram too.
set -euo pipefail
SRC=$(cd "$(dirname "$0")" && pwd)
PLAYWRIGHT_MCP_VERSION=0.0.87          # the version this was tested with
[ "$(id -u)" = 0 ] || { echo "Run with sudo: sudo bash setup.sh"; exit 1; }

echo "== 1/10 swap"
if [ -z "$(swapon --show)" ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile >/dev/null && swapon /swapfile
  grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
swapon --show | tail -n +2

echo "== 2/10 packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq && apt-get install -y -qq git python3 curl xz-utils ca-certificates openssh-client >/dev/null

echo "== 3/10 Node 22 (/opt/node22)"
if ! /opt/node22/bin/node -v 2>/dev/null | grep -q '^v2[2-9]'; then
  case "$(uname -m)" in aarch64|arm64) ARCH=arm64 ;; x86_64|amd64) ARCH=x64 ;; *) echo "unsupported CPU $(uname -m)"; exit 1 ;; esac
  cd /tmp
  LINE=$(curl -fsSL https://nodejs.org/dist/latest-v22.x/SHASUMS256.txt | grep "linux-$ARCH.tar.xz$" | head -1)
  FILE=$(echo "$LINE" | awk '{print $2}')
  curl -fsSLO "https://nodejs.org/dist/latest-v22.x/$FILE"
  echo "$LINE" | sha256sum -c - >/dev/null
  rm -rf /opt/node22 && mkdir -p /opt/node22 && tar xJf "$FILE" -C /opt/node22 --strip-components=1 && rm -f "$FILE"
  cd "$SRC"
fi
/opt/node22/bin/node -v
export PATH=/opt/node22/bin:$PATH
AS_GA6="sudo -u ga6 env HOME=/home/ga6 PATH=/opt/node22/bin:/home/ga6/.local/bin:/usr/local/bin:/usr/bin:/bin"

echo "== 4/10 user ga6 + files in /opt/ga6"
id ga6 >/dev/null 2>&1 || useradd -r -m -d /home/ga6 -s /bin/bash ga6
install -d -o ga6 -g ga6 -m 700 /opt/ga6 /home/ga6/tds-ga6-runs
for f in watcher.py prompt.md mock_chart.html mcp.json; do install -o ga6 -g ga6 -m 600 "$SRC/$f" "/opt/ga6/$f"; done
[ -f /opt/ga6/watcher.log ] || install -o ga6 -g ga6 -m 600 /dev/null /opt/ga6/watcher.log

echo "== 5/10 Playwright MCP $PLAYWRIGHT_MCP_VERSION + headless Chromium"
cd /opt/ga6
[ -f package.json ] || $AS_GA6 npm init -y >/dev/null
$AS_GA6 npm install --silent --no-fund --no-audit "@playwright/mcp@$PLAYWRIGHT_MCP_VERSION"
/opt/ga6/node_modules/.bin/playwright install-deps chromium >/dev/null
$AS_GA6 /opt/ga6/node_modules/.bin/playwright install chromium >/dev/null
cd "$SRC"

echo "== 6/10 Claude Code for ga6"
[ -x /home/ga6/.local/bin/claude ] || sudo -iu ga6 bash -c 'curl -fsSL https://claude.ai/install.sh | bash' >/dev/null 2>&1
/home/ga6/.local/bin/claude --version

echo "== 7/10 git identity + SSH deploy key"
cd /tmp     # ga6 may not be able to enter the folder this script runs from
$AS_GA6 git config --global user.name ga6-watcher
$AS_GA6 git config --global user.email ga6-watcher@users.noreply.github.com
install -d -o ga6 -g ga6 -m 700 /home/ga6/.ssh
[ -f /home/ga6/.ssh/id_ed25519 ] || sudo -u ga6 ssh-keygen -q -t ed25519 -N "" -C "ga6-watcher@$(hostname)" -f /home/ga6/.ssh/id_ed25519
ssh-keyscan -t ed25519 github.com 2>/dev/null > /home/ga6/.ssh/known_hosts && chown ga6:ga6 /home/ga6/.ssh/known_hosts

cd "$SRC"

echo "== 8/10 alerts"
if id agent >/dev/null 2>&1; then      # Project 2 Telegram agent present: it forwards these lines to Saved Messages
  install -d -o ga6 -g agent -m 2750 /var/lib/tds-notify
  [ -f /var/lib/tds-notify/ga6.log ] || install -o ga6 -g agent -m 640 /dev/null /var/lib/tds-notify/ga6.log
  chgrp agent /var/lib/tds-notify/ga6.log
  NOTIFY="Telegram (via the P2 agent) + watcher.log"
else
  NOTIFY="watcher.log only (set up the P2 Telegram agent, then rerun this script, for Telegram alerts)"
fi
echo "alerts: $NOTIFY"

echo "== 9/10 key proxy (user ga6key)"
id ga6key >/dev/null 2>&1 || useradd -r -M -d /nonexistent -s /usr/sbin/nologin ga6key
install -d -o root -g root -m 755 /usr/local/lib/tds-ga6
install -o root -g root -m 644 "$SRC/keyproxy.py" /usr/local/lib/tds-ga6/keyproxy.py
install -d -o root -g root -m 700 /etc/tds-ga6
install -o root -g root -m 755 "$SRC/ga6-secrets" /usr/local/sbin/ga6-secrets
# Migrate an older install: move EMAIL / QUIZ_SIGN out of /opt/ga6/.env (which the agent can read) into the root-only file.
if [ ! -f /etc/tds-ga6/keyproxy.env ] && grep -qs '^QUIZ_SIGN=.' /opt/ga6/.env; then
  ( umask 077; sed -n -e 's/^EMAIL=/GA6_EMAIL=/p' -e 's/^QUIZ_SIGN=/GA6_QUIZ_SIGN=/p' /opt/ga6/.env > /etc/tds-ga6/keyproxy.env )
  sed -i -e '/^EMAIL=/d' -e '/^QUIZ_SIGN=/d' /opt/ga6/.env
  echo "moved EMAIL and QUIZ_SIGN from /opt/ga6/.env into /etc/tds-ga6/keyproxy.env (root-only)"
fi
install -m 644 "$SRC/tds-ga6-keyproxy.service" /etc/systemd/system/tds-ga6-keyproxy.service

echo "== 10/10 service + helpers"
if id agent >/dev/null 2>&1; then
  install -m 644 "$SRC/tds-ga6-watcher.service" /etc/systemd/system/tds-ga6-watcher.service
else
  grep -v '^Environment=NOTIFY_FILE=' "$SRC/tds-ga6-watcher.service" > /etc/systemd/system/tds-ga6-watcher.service
fi
systemctl daemon-reload
cat > /usr/local/bin/ga6-watcher <<'H'
#!/bin/bash
# Run the GA6 watcher by hand as user ga6, e.g.  sudo ga6-watcher --check | --publish-test | --test
exec sudo -u ga6 env HOME=/home/ga6 TZ=Asia/Kolkata PATH=/opt/node22/bin:/home/ga6/.local/bin:/usr/local/bin:/usr/bin:/bin \
  GA6_RUNS=/home/ga6/tds-ga6-runs MCP_CONFIG=/opt/ga6/mcp.json GA6_KEYPROXY=http://127.0.0.1:8765 \
  python3 /opt/ga6/watcher.py "$@"
H
chmod 755 /usr/local/bin/ga6-watcher
systemctl enable -q tds-ga6-keyproxy
if [ -f /etc/tds-ga6/keyproxy.env ]; then systemctl restart tds-ga6-keyproxy; fi

cat <<DONE

Setup done. Next (by hand):
 1. GitHub: create a PUBLIC repo <you>/tds-ga6-chart (with a README), then Settings -> Deploy keys -> Add,
    tick "Allow write access", paste:
    $(cat /home/ga6/.ssh/id_ed25519.pub)
    Check: sudo -u ga6 ssh -T git@github.com   (must greet <you>/tds-ga6-chart)
 2. Claude login:  sudo -iu ga6 /home/ga6/.local/bin/claude   (sign in, then /exit)
 3. Secrets:       sudo ga6-secrets   (paste the chart link at the hidden prompt, then user/repo)
 4. Tests:         sudo ga6-watcher --check ; sudo ga6-watcher --publish-test ; sudo ga6-watcher --test
 5. Start:         sudo systemctl enable --now tds-ga6-watcher ; sudo tail -f /opt/ga6/watcher.log
DONE
