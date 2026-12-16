#!/bin/bash
# Run once as root in a Session Manager shell:  sudo /opt/agent/setup.sh
# Asks for your Telegram API credentials and logs in. Secrets stay on this box only.
set -euo pipefail
ENV=/etc/tds-agent/agent.env

echo "== TDS agent setup =="
read -rp  "Telegram api_id (number): " API_ID
read -rsp "Telegram api_hash (hidden): " API_HASH; echo
read -rp  "Course bot username (e.g. @something_bot): " BOT
read -rsp "Gemini API key (optional with Claude, needed for gemini; Enter to skip, hidden): " GEMINI; echo
read -rp  "Which AI answers, in order: claude / gemini / codex (Enter = claude,gemini): " ORDER
ORDER=$(echo "${ORDER:-claude,gemini}" | tr -d ' ' | tr 'A-Z' 'a-z')
if ! [[ "$ORDER" =~ ^(claude|gemini|codex)(,(claude|gemini|codex))*$ ]]; then
  echo "  '$ORDER' not understood, using claude,gemini"; ORDER=claude,gemini
fi

chgrp agent /etc/tds-agent; chmod 750 /etc/tds-agent   # agent must be able to enter the dir
umask 077
cat > "$ENV" <<EOF
TG_API_ID=$API_ID
TG_API_HASH=$API_HASH
COURSE_BOT=${BOT#@}
TG_SESSION=/home/agent/tds
GEMINI_API_KEY=$GEMINI
LLM_ORDER=$ORDER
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

if [[ "$ORDER" == *codex* ]] && [ ! -x /home/agent/.local/bin/codex ]; then
  echo; echo "== Installing Codex CLI for the agent user (standalone binary from github.com/openai/codex) =="
  case "$(uname -m)" in aarch64|arm64) ARCH=aarch64 ;; x86_64|amd64) ARCH=x86_64 ;; *) echo "unsupported CPU"; exit 1 ;; esac
  TMP=$(mktemp -d)
  curl -fsSL -o "$TMP/codex.tgz" "https://github.com/openai/codex/releases/latest/download/codex-$ARCH-unknown-linux-musl.tar.gz"
  tar -xzf "$TMP/codex.tgz" -C "$TMP"
  install -o agent -g agent -m 755 -D "$TMP/codex-$ARCH-unknown-linux-musl" /home/agent/.local/bin/codex
  rm -rf "$TMP"
  sudo -iu agent /home/agent/.local/bin/codex --version
fi

echo; echo "== Next: sign in the AI(s) you chose ($ORDER) as the agent user =="
[[ "$ORDER" == *claude* ]] && echo "Claude: sudo -iu agent /home/agent/.local/bin/claude   (sign in, then /exit)"
[[ "$ORDER" == *codex*  ]] && echo "Codex:  sudo -iu agent /home/agent/.local/bin/codex login --device-auth   (open the link, enter the code)"
[[ "$ORDER" == *gemini* && -z "$GEMINI" ]] && echo "Gemini: no key given; add GEMINI_API_KEY=... to $ENV"
echo "Then:   sudo systemctl enable --now tds-agent && journalctl -u tds-agent -f"
