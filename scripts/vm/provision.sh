#!/usr/bin/env bash
# One-time provisioning for a fresh Ubuntu 22.04/24.04 VM in Mumbai
# (AWS ap-south-1 / DigitalOcean BLR / E2E). Run as a sudo-capable user:
#   bash scripts/vm/provision.sh
set -euo pipefail

echo "== docker =="
if ! command -v docker >/dev/null 2>&1; then
  curl -fsSL https://get.docker.com | sudo sh
  sudo usermod -aG docker "$USER"
fi

echo "== firewall (ufw) =="
sudo ufw allow 22/tcp        # ssh (restrict source IPs in your cloud firewall too)
sudo ufw allow 80/tcp        # ACME + http->https
sudo ufw allow 443/tcp       # dashboard + livekit wss
sudo ufw allow 7881/tcp      # WebRTC over TCP
sudo ufw allow 443/udp       # TURN/UDP (if later enabled)
sudo ufw allow 50000:60000/udp   # WebRTC RTP
sudo ufw allow 5060/udp      # SIP signaling  (restrict to Plivo IPs after signup)
sudo ufw allow 5060/tcp
sudo ufw allow 10000:20000/udp   # SIP RTP
sudo ufw --force enable
sudo ufw status verbose

echo "== app directory =="
sudo mkdir -p /opt/voiceagents
sudo chown "$USER":"$USER" /opt/voiceagents
echo "Clone the repo into /opt/voiceagents, copy .env.example to .env and fill it,"
echo "then run: bash scripts/vm/deploy.sh"
