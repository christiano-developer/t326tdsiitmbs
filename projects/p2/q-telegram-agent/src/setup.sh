#!/bin/bash
# Run once as root in a Session Manager shell:  sudo /opt/agent/setup.sh
# Asks for your Telegram API credentials and logs in. Secrets stay on this box only.
set -euo pipefail
ENV=/etc/tds-agent/agent.env

echo "== TDS agent setup =="
read -rp  "Telegram api_id (number): " API_ID
read -rsp "Telegram api_hash (hidden): " API_HASH; echo
read -rp  "Course bot username (e.g. @something_bot): " BOT
read -rsp "Gemini API key for fallback (optional, Enter to skip, hidden): " GEMINI; echo

chgrp agent /etc/tds-agent; chmod 750 /etc/tds-agent   # agent must be able to enter the dir
umask 077
cat > "$ENV" <<EOF
TG_API_ID=$API_ID
TG_API_HASH=$API_HASH
COURSE_BOT=${BOT#@}
TG_SESSION=/home/agent/tds
GEMINI_API_KEY=$GEMINI
LLM_ORDER=claude,gemini
GAMES_POLL_MIN=0
AUTO_REPLY_MIN_CONF=0.5
LOW_CONF_HOLD_SECONDS=120
MAX_STEPS=8
MAX_SENDS_PER_HOUR=40
EOF
chown root:agent "$ENV"; chmod 640 "$ENV"
echo "Saved $ENV (root:agent, 640)."

echo; echo "== Telegram login (code arrives in your Telegram app) =="
sudo -u agent bash -c "set -a; source $ENV; set +a; cd /opt/agent && ./venv/bin/python login.py"
chmod 600 /home/agent/tds.session

echo; echo "== Next: log in Claude Code as the agent user =="
echo "Run:  sudo -iu agent /home/agent/.local/bin/claude   then /login, follow the link, then /exit"
echo "Then: sudo systemctl enable --now tds-agent && journalctl -u tds-agent -f"
