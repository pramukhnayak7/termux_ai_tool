#!/bin/sh
# install.sh — One-line installer for PocketDev
#
# Usage (Termux or Linux):
#   curl -fsSL https://raw.githubusercontent.com/pramukhnayak7/termux_ai_tool/main/install.sh | sh
#
# What it does:
#   - Installs python, nodejs, git (Termux: pkg; Linux: apt/dnf)
#   - Installs Python dependencies from requirements.txt
#   - Clones PocketDev into ~/pocketdev
#   - Creates a `bison` command on your PATH (runs `python -m pocketdev`)
#   - Sets up .env from .env.example
#
# After install: edit ~/pocketdev/.env and set OPENROUTER_API_KEY, then run `bison`
set -euo pipefail

REPO="https://github.com/pramukhnayak7/termux_ai_tool.git"
INSTALL_DIR="$HOME/pocketdev"

info() { printf '[*] %s\n' "$*"; }
warn() { printf '[!] %s\n' "$*" >&2; }
err()  { printf '[x] %s\n' "$*" >&2; exit 1; }

# --- detect environment -----------------------------------------------------
IS_TERMUX=0
if [ -n "${TERMUX_VERSION:-}" ] || [ -d /data/data/com.termux ]; then
    IS_TERMUX=1
fi

# --- package install helpers ------------------------------------------------
pkg_install() {
    if [ "$IS_TERMUX" -eq 1 ]; then
        pkg install -y "$@"
    elif command -v apt-get >/dev/null 2>&1; then
        sudo apt-get update -y && sudo apt-get install -y "$@"
    elif command -v dnf >/dev/null 2>&1; then
        sudo dnf install -y "$@"
    elif command -v yum >/dev/null 2>&1; then
        sudo yum install -y "$@"
    elif command -v pkg >/dev/null 2>&1; then
        sudo pkg install -y "$@"
    else
        err "No supported package manager found. Install python3, nodejs, git manually."
    fi
}

# --- require tools ----------------------------------------------------------
require_cmd() {
    command -v "$1" >/dev/null 2>&1 || err "$1 is required but not installed (and could not be auto-installed)."
}

info "PocketDev auto-installer"
info "Environment: $([ "$IS_TERMUX" -eq 1 ] && echo Termux || echo Linux)"

# --- install system packages ------------------------------------------------
info "Installing system packages (python, nodejs, git)..."
pkg_install python python-pip nodejs git || pkg_install python3 python3-pip nodejs git || true
require_cmd python || require_cmd python3 || true
require_cmd git || err "git is required"
# node is optional but nice; don't hard-fail if missing
command -v node >/dev/null 2>&1 || warn "node not found (Node.js projects won't work until you install it)"

# --- pick python executable -------------------------------------------------
PY="python"
command -v "$PY" >/dev/null 2>&1 || PY="python3"
command -v "$PY" >/dev/null 2>&1 || err "python not found after install"

# --- clone repo -------------------------------------------------------------
if [ -d "$INSTALL_DIR/.git" ]; then
    info "PocketDev already present at $INSTALL_DIR; updating..."
    git -C "$INSTALL_DIR" pull --ff-only || warn "could not auto-update; you may need to re-clone"
else
    info "Cloning PocketDev into $INSTALL_DIR..."
    git clone "$REPO" "$INSTALL_DIR"
fi

cd "$INSTALL_DIR"

# --- python dependencies ----------------------------------------------------
info "Installing Python dependencies..."
"$PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
"$PY" -m pip install -r requirements.txt >/dev/null 2>&1 || {
    warn "pip install -r requirements.txt failed; trying individual packages..."
    "$PY" -m pip install httpx pydantic pydantic-settings rich typer python-dotenv tenacity || true
}

# --- environment config -----------------------------------------------------
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        info "Created .env from .env.example"
    else
        warn "No .env.example found; you must create .env manually"
    fi
fi
warn "IMPORTANT: Edit $INSTALL_DIR/.env and set OPENROUTER_API_KEY before running bison."

# --- create `bison` command -------------------------------------------------
BIN_DIR=""
if [ "$IS_TERMUX" -eq 1 ]; then
    BIN_DIR="$PREFIX/bin"
else
    BIN_DIR="/usr/local/bin"
fi

info "Installing 'bison' command to $BIN_DIR..."
cat > "$BIN_DIR/bison" <<EOF
#!/bin/sh
# PocketDev launcher — replaces 'python -m pocketdev'
# Run from anywhere; PYTHONPATH points to the parent of the cloned repo
# (the repo root itself is the 'pocketdev' package).
INSTALL_DIR="$INSTALL_DIR"
INSTALL_PARENT=\$(CDPATH= cd -- "\$(dirname -- "\$INSTALL_DIR")" && pwd)
export PYTHONPATH="\$INSTALL_PARENT:\${PYTHONPATH:-}"
exec "$PY" -m pocketdev "\$@"
EOF
chmod +x "$BIN_DIR/bison"

# --- ensure PATH includes bin dir (Termux) ----------------------------------
if [ "$IS_TERMUX" -eq 1 ]; then
    case ":$PATH:" in
        *":$PREFIX/bin:"*) ;;
        *) warn "Add $PREFIX/bin to your PATH, or restart Termux, so 'bison' is found." ;;
    esac
fi

# --- done -------------------------------------------------------------------
echo
echo "========================================================================"
echo "  PocketDev installed."
echo "========================================================================"
echo "  Next steps:"
echo "    1. Edit $INSTALL_DIR/.env   (set OPENROUTER_API_KEY)"
echo "    2. Run:  bison              (interactive chat)"
echo "    3. Or:   bison build \"Describe your app\" --project myapp"
echo
echo "  The 'bison' command replaces 'python -m pocketdev'."
echo "  Quick Tunnel URLs are temporary — not a production guarantee."
echo "========================================================================"
