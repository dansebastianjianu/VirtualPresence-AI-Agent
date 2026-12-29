#!/bin/sh
# Run once on a new Ubuntu server: adds swap, installs Docker
# and creates the app folder. Safe to run again.
set -e

# 2 GB of swap: a 1 GB server can run out of memory while Docker unpacks an image.
if [ ! -f /swapfile ]; then
    sudo dd if=/dev/zero of=/swapfile.new bs=1M count=2048 status=none
    sudo chmod 600 /swapfile.new
    sudo mkswap /swapfile.new >/dev/null
    sudo mv /swapfile.new /swapfile
fi
grep -q '^/swapfile ' /proc/swaps || sudo swapon /swapfile
grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null

command -v docker >/dev/null || curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
mkdir -p "$HOME/virtudan/twin"
echo "Done. Log out and back in once, so that Docker works without sudo."
