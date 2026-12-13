#!/bin/bash
# Telegram login only (reuses the saved /etc/tds-agent/agent.env). Run as root: sudo /opt/agent/login.sh
set -e
sudo -u agent bash -c "set -a; source /etc/tds-agent/agent.env; set +a; cd /opt/agent && ./venv/bin/python login.py"
chmod 600 /home/agent/tds.session
echo; echo "Next: sudo -iu agent /home/agent/.local/bin/claude   (then /login, then /exit)"
