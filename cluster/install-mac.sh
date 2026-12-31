#!/usr/bin/env bash
# Runs exo as a login item of this Mac (a LaunchAgent), restarted if it stops.
# Usage: install-mac.sh <NFS folder with the models> [arguments for exo]
#   install-mac.sh 192.168.1.83:/mnt/models/exo-models --force-master
# EXO_START_AT_LOGIN=false installs it without starting it: cluster.sh start does.
set -eu
here=$(cd "$(dirname "$0")" && pwd)
share=${1:?"usage: install-mac.sh <NFS folder> [exo arguments]"}
shift
label=org.exo.node
plist="$HOME/Library/LaunchAgents/$label.plist"
at_login=${EXO_START_AT_LOGIN:-true}

arguments="<string>$here/start-node.sh</string>"
for argument in "$@"; do arguments+="<string>$argument</string>"; done

mkdir -p "$HOME/Library/LaunchAgents" "$HOME/.exo"
cat >"$plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key><array>$arguments</array>
  <key>EnvironmentVariables</key><dict>
    <key>EXO_MODELS_SHARE</key><string>$share</string>
    <key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
  </dict>
  <key>RunAtLoad</key><$at_login/>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>$HOME/.exo/node.log</string>
  <key>StandardErrorPath</key><string>$HOME/.exo/node.log</string>
</dict></plist>
PLIST
plutil -lint "$plist"
launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
# bootout returns before a running exo has stopped, and bootstrap fails until it has
for _ in $(seq 30); do
  launchctl print "gui/$(id -u)/$label" >/dev/null 2>&1 || break
  sleep 1
done
launchctl bootstrap "gui/$(id -u)" "$plist"
echo "Panel: http://$(hostname -s).local:52415"
