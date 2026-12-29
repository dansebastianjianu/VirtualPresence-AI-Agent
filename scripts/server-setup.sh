#!/bin/sh
# Run once on a new Ubuntu or Oracle Linux server: adds swap, installs Docker
# and creates the app folder. Safe to run again.
set -e

# 2 GB of swap: a 1 GB server can run out of memory while Docker unpacks an image.
# Servers with more memory, or with swap already, are left as they are.
memory=$(awk '/^MemTotal/ {print $2}' /proc/meminfo)
swap=$(awk '/^SwapTotal/ {print $2}' /proc/meminfo)
if [ "$memory" -lt 3000000 ] && [ "$swap" -eq 0 ]; then
    sudo dd if=/dev/zero of=/swapfile.new bs=1M count=2048 status=none
    sudo chmod 600 /swapfile.new
    sudo mkswap /swapfile.new >/dev/null
    sudo mv /swapfile.new /swapfile
    sudo swapon /swapfile
    grep -q '^/swapfile ' /etc/fstab || echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab >/dev/null
fi

command -v docker >/dev/null || curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
mkdir -p "$HOME/virtudan/twin"
echo "Done. Log out and back in once, so that Docker works without sudo."
