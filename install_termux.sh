#!/usr/bin/env bash
#
# install_termux.sh — Install PocketDev dependencies on Termux (Android)
#
# Usage:
#   termux-setup-storage
#   curl -fsSL https://raw.githubusercontent.com/.../install_termux.sh | bash
#   or run: bash install_termux.sh
#
set -euo pipefail

echo "=== PocketDev Termux Installer ==="

# 1. Grant storage access (run once)
if command -v termux-setup-storage >/dev/null 2>&1; then
    echo "[*] Requesting storage access..."
    termux-setup-storage || true
fi

# 2. Update packages
echo "[*] Updating Termux packages..."
pkg update -y
pkg upgrade -y

# 3. Install core packages
echo "[*] Installing core packages..."
pkg install -y python nodejs git openssh curl wget

# cloudflared is not in Termux repos; install the binary manually
echo "[*] Installing cloudflared (Cloudflare Tunnel)..."
ARCH=$(dpkg --print-architecture)
case "$ARCH" in
  aarch64) CF_ARCH="arm64" ;;
  arm)     CF_ARCH="arm" ;;
  amd64|x86_64) CF_ARCH="amd64" ;;
  *) echo "[!] Unsupported architecture: $ARCH"; CF_ARCH="" ;;
esac

if [ -n "$CF_ARCH" ]; then
    CF_URL="https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-${CF_ARCH}"
    echo "    Downloading $CF_URL"
    if command -v curl >/dev/null 2>&1; then
        curl -fsL "$CF_URL" -o "$PREFIX/bin/cloudflared" || echo "[!] cloudflared download failed"
    else
        wget -q "$CF_URL" -O "$PREFIX/bin/cloudflared" || echo "[!] cloudflared download failed"
    fi
    chmod +x "$PREFIX/bin/cloudflared" 2>/dev/null || true
fi

# 4. Python dependencies
echo "[*] Installing Python dependencies..."
pip install --upgrade pip
pip install httpx pydantic pydantic-settings rich typer python-dotenv tenacity tiktoken

# 5. Create workspace and config
echo "[*] Creating PocketDev workspace..."
mkdir -p ~/pocketdev/workspace
cd ~/pocketdev 2>/dev/null || mkdir -p ~/pocketdev && cd ~/pocketdev

if [ ! -f .env ]; then
    cp .env.example .env 2>/dev/null || echo "[!] .env.example not found; create .env manually with OPENROUTER_API_KEY"
fi

echo ""
echo "=== Installation complete ==="
echo "Next steps:"
echo "  1. Edit ~/pocketdev/.env and set OPENROUTER_API_KEY"
echo "  2. Run: python -m pocketdev chat"
echo ""
echo "Note: Quick Tunnel URLs are temporary and not a production guarantee."
echo "Never expose the PocketDev control interface through a tunnel."
