#!/bin/bash
# One-time setup on macOS. Safe to run again.
set -euo pipefail
cd "$(dirname "$0")"
DIR="$PWD"
LABEL=com.tds.ga6watcher
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

# AGENT=claude (default) | claude-chrome | codex | gemini | custom
[ -n "${AGENT:-}" ] || { [ -f .env ] && AGENT="$(sed -n 's/^AGENT=//p' .env)"; } || true
AGENT="${AGENT:-claude}"
export AGENT
case "$AGENT" in
  claude) NEEDS="claude npx" ;;
  claude-chrome) NEEDS="claude" ;;
  codex) NEEDS="codex npx" ;;
  gemini) NEEDS="gemini npx" ;;
  custom) NEEDS="" ;;
  *) echo "Unknown AGENT=$AGENT"; exit 1 ;;
esac
for c in python3 git gh $NEEDS; do
  command -v "$c" >/dev/null || { echo "Missing: $c. Install it, then rerun."; exit 1; }
done
gh auth status >/dev/null 2>&1 || { echo "Run: gh auth login"; exit 1; }

if [ ! -f .env ]; then
  echo
  echo "On the GA6 page, open the browser console (Cmd+Option+J) and run:"
  echo "  copy(document.querySelector('a[href^=\"/questionData\"]').href)"
  echo "Then paste here (input stays hidden) and press Enter."
  read -r -s LINK; echo
  REPO="$(gh api user -q .login)/tds-ga6-chart"
  LINK="$LINK" REPO="$REPO" python3 - <<'PY'
import os, urllib.parse as u
q = u.parse_qs(u.urlsplit(os.environ["LINK"]).query)
if not q.get("email") or not q.get("quizSign"):
    raise SystemExit("That was not the chart link. Run install.sh again.")
with open(os.open(".env", os.O_WRONLY | os.O_CREAT, 0o600), "w") as f:
    f.write(f"EMAIL={q['email'][0]}\nQUIZ_SIGN={q['quizSign'][0]}\nGH_REPO={os.environ['REPO']}\n")
PY
fi

# remember the agent for the background job
{ grep -v '^AGENT=' .env; echo "AGENT=$AGENT"; } > .env.tmp
cat .env.tmp > .env; rm .env.tmp

REPO="$(sed -n 's/^GH_REPO=//p' .env)"
gh repo view "$REPO" >/dev/null 2>&1 || gh repo create "$REPO" --public --add-readme

python3 watcher.py --check
python3 watcher.py --test || { echo "Fix the test before starting the watcher."; exit 1; }

mkdir -p "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PL
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key><array>
    <string>/usr/bin/caffeinate</string><string>-is</string>
    <string>$(command -v python3)</string><string>$DIR/watcher.py</string>
  </array>
  <key>WorkingDirectory</key><string>$DIR</string>
  <key>EnvironmentVariables</key><dict><key>PATH</key><string>$PATH</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>$DIR/watcher.log</string>
  <key>StandardErrorPath</key><string>$DIR/watcher.log</string>
</dict></plist>
PL
launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
sleep 2
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Watcher running. Log: $DIR/watcher.log"
