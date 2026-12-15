#!/bin/bash
# Installs agent files, venv, sudo rule, firewall and systemd unit. Run as root from the unpacked folder.
set -eux
SRC=$(cd "$(dirname "$0")" && pwd)

install -o agent -g agent -m 640 "$SRC/agent.py" "$SRC/brain.py" "$SRC/login.py" /opt/agent/
install -o root -g root -m 750 "$SRC/setup.sh" "$SRC/login.sh" /opt/agent/
install -o root -g root -m 755 "$SRC/tds-jail-run" /usr/local/sbin/tds-jail-run
mkdir -p /opt/agent/logs && chown agent:agent /opt/agent/logs

if [ ! -x /opt/agent/venv/bin/python ]; then
  sudo -u agent python3 -m venv /opt/agent/venv
fi
sudo -u agent /opt/agent/venv/bin/pip install -q --upgrade pip telethon httpx

# agent may run ONLY the sandbox runner as root
echo 'agent ALL=(root) NOPASSWD: /usr/local/sbin/tds-jail-run' > /etc/sudoers.d/tds-agent
# ...and the GitHub publisher, if publish-setup.sh was run (optional feature)
if [ -f /etc/tds-publish/config.json ]; then
  install -o root -g root -m 755 "$SRC/tds-publish" /usr/local/sbin/tds-publish
  echo 'agent ALL=(root) NOPASSWD: /usr/local/sbin/tds-publish' >> /etc/sudoers.d/tds-agent
fi
chmod 440 /etc/sudoers.d/tds-agent; visudo -cf /etc/sudoers.d/tds-agent

# sandbox uid 99999 may not reach instance metadata or the private network
cat > /usr/local/sbin/tds-jail-firewall <<'EOF'
#!/bin/sh
for d in 169.254.0.0/16 172.16.0.0/12 10.0.0.0/8 192.168.0.0/16 100.64.0.0/10; do
  iptables -C OUTPUT -m owner --uid-owner 99999 -d $d -j REJECT 2>/dev/null || \
  iptables -I OUTPUT -m owner --uid-owner 99999 -d $d -j REJECT
done
# DNS goes to the VPC resolver at 169.254.169.253 (blocked above) -> allow only that, port 53
iptables -C OUTPUT -m owner --uid-owner 99999 -d 169.254.169.253 -p udp --dport 53 -j ACCEPT 2>/dev/null || \
iptables -I OUTPUT -m owner --uid-owner 99999 -d 169.254.169.253 -p udp --dport 53 -j ACCEPT
iptables -C OUTPUT -m owner --uid-owner 99999 -d 169.254.169.253 -p tcp --dport 53 -j ACCEPT 2>/dev/null || \
iptables -I OUTPUT -m owner --uid-owner 99999 -d 169.254.169.253 -p tcp --dport 53 -j ACCEPT
EOF
chmod 755 /usr/local/sbin/tds-jail-firewall

cat > /etc/systemd/system/tds-jail-firewall.service <<'EOF'
[Unit]
Description=Firewall rules for TDS sandbox uid
After=network-online.target
[Service]
Type=oneshot
ExecStart=/usr/local/sbin/tds-jail-firewall
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
EOF

cat > /etc/systemd/system/tds-agent.service <<'EOF'
[Unit]
Description=TDS Project 2 Telegram agent
After=network-online.target tds-jail-firewall.service
Wants=network-online.target
Requires=tds-jail-firewall.service
[Service]
User=agent
WorkingDirectory=/opt/agent
EnvironmentFile=/etc/tds-agent/agent.env
Environment=PYTHONUNBUFFERED=1 HOME=/home/agent
ExecStart=/opt/agent/venv/bin/python /opt/agent/agent.py
Restart=always
RestartSec=10
[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now tds-jail-firewall
echo INSTALL_OK
