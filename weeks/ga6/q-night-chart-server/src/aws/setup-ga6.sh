#!/bin/bash
# Run as root on the P2 EC2 box from a folder holding: watcher.py prompt.md prompt-linux.md question.txt
# mock_chart.html mcp.json tds-ga6-watcher.service and the P2 agent.py with the notify forwarder
# (projects/p2/q-telegram-agent/src/agent.py). Installs the GA6 watcher (not started) and updates the bot.
# Node 22 must be in /opt/node22 first (official linux-arm64 tarball; Ubuntu 24.04's Node 18 is too old for Playwright).
set -euo pipefail
export PATH=/opt/node22/bin:$PATH
SRC=$(pwd)
echo "== bot code check"
[ -f /opt/agent/agent.py ] || { echo "P2 agent not installed; stopping"; exit 1; }
echo "== packages"
command -v node >/dev/null || { apt-get update -qq; DEBIAN_FRONTEND=noninteractive apt-get install -y -qq nodejs npm >/dev/null; }
node -v
echo "== user ga6"
id ga6 >/dev/null 2>&1 || useradd -r -m -d /home/ga6 -s /bin/bash ga6
install -d -o ga6 -g ga6 -m 700 /opt/ga6 /home/ga6/tds-ga6-runs
for f in watcher.py prompt.md prompt-linux.md mock_chart.html mcp.json; do install -o ga6 -g ga6 -m 600 "$SRC/$f" /opt/ga6/$f; done
touch /opt/ga6/watcher.log; chown ga6:ga6 /opt/ga6/watcher.log; chmod 600 /opt/ga6/watcher.log
echo "== playwright mcp + chromium"
cd /opt/ga6
[ -f package.json ] || sudo -u ga6 env PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin HOME=/home/ga6 npm init -y >/dev/null
sudo -u ga6 env PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin HOME=/home/ga6 npm install --silent --no-fund --no-audit @playwright/mcp@latest
/opt/ga6/node_modules/.bin/playwright install-deps chromium >/dev/null 2>&1 || /opt/ga6/node_modules/.bin/playwright install-deps chromium
sudo -u ga6 env PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin HOME=/home/ga6 /opt/ga6/node_modules/.bin/playwright install chromium >/dev/null
ls /home/ga6/.cache/ms-playwright
echo "== claude code for ga6"
[ -x /home/ga6/.local/bin/claude ] || sudo -iu ga6 bash -c 'curl -fsSL https://claude.ai/install.sh | bash' >/dev/null 2>&1
/home/ga6/.local/bin/claude --version
echo "== git + deploy key"
sudo -u ga6 env PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin HOME=/home/ga6 git config --global user.name ga6-watcher
sudo -u ga6 env PATH=/opt/node22/bin:/usr/local/bin:/usr/bin:/bin HOME=/home/ga6 git config --global user.email ga6-watcher@users.noreply.github.com
install -d -o ga6 -g ga6 -m 700 /home/ga6/.ssh
[ -f /home/ga6/.ssh/id_ed25519 ] || sudo -u ga6 ssh-keygen -q -t ed25519 -N "" -C ga6-watcher@tds-box -f /home/ga6/.ssh/id_ed25519
ssh-keyscan -t ed25519 github.com 2>/dev/null > /home/ga6/.ssh/known_hosts; chown ga6:ga6 /home/ga6/.ssh/known_hosts
echo "== notify queue"
install -d -o ga6 -g agent -m 2750 /var/lib/tds-notify
[ -f /var/lib/tds-notify/ga6.log ] || install -o ga6 -g agent -m 640 /dev/null /var/lib/tds-notify/ga6.log
echo "== service (installed, not started)"
install -m 644 "$SRC/tds-ga6-watcher.service" /etc/systemd/system/tds-ga6-watcher.service
systemctl daemon-reload
echo "== bot: add forwarder, restart"
cp /opt/agent/agent.py /opt/agent/agent.py.bak-before-notify
install -o root -g agent -m 644 "$SRC/agent.py" /opt/agent/agent.py
systemctl restart tds-agent; sleep 12
systemctl is-active tds-agent
tail -n 3 /opt/agent/logs/events.jsonl | cut -c1-200
echo "== isolation check"
sudo -u ga6 cat /etc/tds-agent/agent.env >/dev/null 2>&1 && echo "LEAK: ga6 can read agent.env" || echo "ok: ga6 cannot read agent.env"
sudo -u ga6 ls /home/agent >/dev/null 2>&1 && echo "LEAK: ga6 can list /home/agent" || echo "ok: ga6 cannot read /home/agent"
free -m | head -2
echo "== PUBLIC deploy key"
cat /home/ga6/.ssh/id_ed25519.pub
