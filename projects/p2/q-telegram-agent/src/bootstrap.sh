#!/bin/bash
# One-time box preparation (Ubuntu 24.04, Arm or x86, run as root). Idempotent; ~10-15 min on a t4g.small.
#   sudo bash bootstrap.sh
# Then: sudo bash install.sh  (same folder), sudo /opt/agent/setup.sh, Claude login, start the service.
set -eux
export DEBIAN_FRONTEND=noninteractive

# --- packages (build deps for nsjail + debootstrap for the jail images) ---
apt-get update
apt-get install -y python3-venv python3-pip git jq curl debootstrap build-essential pkg-config \
  libprotobuf-dev protobuf-compiler libnl-route-3-dev bison flex unzip

# --- 2 GB swap: headroom for builds and for Claude Code + sandbox jobs on a 2 GB box ---
if [ ! -f /swapfile ]; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap /swapfile && swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi

# --- users and folders ---
id agent  >/dev/null 2>&1 || useradd -r -m -d /home/agent -s /bin/bash agent      # runs the agent
id runner >/dev/null 2>&1 || useradd -r -M -s /usr/sbin/nologin -u 99999 runner   # owns sandbox jobs
mkdir -p /opt/agent /etc/tds-agent /srv/work /srv/jails
chown agent:agent /opt/agent
chmod 700 /opt/agent /home/agent
chgrp agent /etc/tds-agent && chmod 750 /etc/tds-agent
chmod 711 /srv/work

# --- nsjail from source (not packaged for Ubuntu 24.04) ---
if [ ! -x /usr/local/bin/nsjail ]; then
  rm -rf /root/nsjail && git clone --depth 1 https://github.com/google/nsjail.git /root/nsjail
  make -C /root/nsjail -j2
  install -m 755 /root/nsjail/nsjail /usr/local/bin/nsjail
fi

# --- read-only jail images ---
# base: bash, coreutils, git, curl, jq, python3, sqlite3
# Arm boxes use the ports mirror, x86 boxes the main archive.
case "$(dpkg --print-architecture)" in
  arm64|armhf) MIRROR=http://ports.ubuntu.com/ubuntu-ports ;;
  *)           MIRROR=http://archive.ubuntu.com/ubuntu ;;
esac
if [ ! -d /srv/jails/base/usr ]; then
  rm -rf /srv/jails/base   # leftovers from a failed run
  debootstrap --variant=minbase \
    --include=bash,coreutils,git,curl,ca-certificates,jq,python3,sqlite3,xz-utils,unzip \
    noble /srv/jails/base "$MIRROR"
fi
# tools: base + pip/venv, numpy, pandas, requests, yaml, node/npm
if [ ! -d /srv/jails/tools/usr ]; then
  cp -a /srv/jails/base /srv/jails/tools
  chroot /srv/jails/tools bash -c 'sed -i "s/main$/main universe/" /etc/apt/sources.list; apt-get update;
    DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends python3-pip python3-venv \
    python3-numpy python3-pandas python3-requests python3-yaml nodejs npm file bc;
    apt-get clean; rm -rf /var/lib/apt/lists/*'
fi

# mount point for each job's work folder (nsjail cannot create it inside a read-only image)
for img in base tools; do mkdir -p /srv/jails/$img/work && chmod 711 /srv/jails/$img/work; done

# --- Claude Code for the agent user (logged in later, interactively, by the student) ---
[ -x /home/agent/.local/bin/claude ] || sudo -iu agent bash -c 'curl -fsSL https://claude.ai/install.sh | bash'

echo BOOTSTRAP_OK
