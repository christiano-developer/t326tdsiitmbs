#!/bin/bash
launchctl bootout "gui/$(id -u)/com.tds.ga6watcher" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/com.tds.ga6watcher.plist"
echo "Watcher stopped."
