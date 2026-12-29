#!/bin/sh
# Run once on a new Ubuntu server: installs Docker and creates the app folder.
set -e
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"
mkdir -p "$HOME/virtudan/twin"
echo "Done. Log out and back in once, so that Docker works without sudo."
