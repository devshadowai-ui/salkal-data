#!/usr/bin/env bash
# Sets up this server as the "israel" runner of salkal-data. Run once:
#   curl -fsSL https://raw.githubusercontent.com/devshadowai-ui/salkal-data/main/setup-runner.sh | bash -s -- <TOKEN>
set -euo pipefail
TOKEN="${1:?missing token — copy it from GitHub: Settings → Actions → Runners → New self-hosted runner}"
REPO="https://github.com/devshadowai-ui/salkal-data"
echo "== 1/4 system packages"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 python3-venv python3-pip git curl jq tar > /dev/null
echo "== 2/4 2 GB swap (the free server has 1 GB of memory)"
if ! swapon --show | grep -q /swapfile; then
  sudo fallocate -l 2G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile > /dev/null && sudo swapon /swapfile
  grep -q /swapfile /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab > /dev/null
fi
echo "== 3/4 GitHub runner"
mkdir -p ~/actions-runner && cd ~/actions-runner
if [ ! -f ./config.sh ]; then
  V=$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | jq -r .tag_name | sed 's/^v//')
  case "$(uname -m)" in aarch64|arm64) A=arm64 ;; *) A=x64 ;; esac
  curl -fsSL -o runner.tgz "https://github.com/actions/runner/releases/download/v${V}/actions-runner-linux-${A}-${V}.tar.gz"
  tar xzf runner.tgz && rm runner.tgz
  sudo ./bin/installdependencies.sh > /dev/null || true
fi
./config.sh --unattended --replace --url "$REPO" --token "$TOKEN" --name oracle-jerusalem --labels israel
echo "== 4/4 start with the server, always"
sudo ./svc.sh install > /dev/null && sudo ./svc.sh start > /dev/null
sleep 3; sudo ./svc.sh status | grep -E "active|Active" || true
echo
echo "✅ Done. In GitHub (Settings → Actions → Runners) you should see oracle-jerusalem as Idle."
