#!/bin/sh
# install.sh — One-line installer for PocketDev
#
# Usage (Termux or Linux):
#   curl -fsSL https://raw.githubusercontent.com/pramukhnayak7/termux_ai_tool/main/install.sh | sh
#
# What it does:
#   - Installs python, pip, nodejs, git (Termux: pkg; Linux: apt/dnf)
#   - Installs Python dependencies from requirements.txt
#   - Clones PocketDev into ~/pocketdev
#   - Creates a `bison` command on your PATH (runs `python -m pocketdev`)
#   - Sets up .env from .env.example
#
# After install: run `bison`; first launch securely prompts for the API key.
set -eu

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
        err "No supported package manager found. Install python3, python3-pip, nodejs, git manually."
    fi
}

# --- require a command, or install a hint package ---------------------------
need_cmd() {
    # Keep this POSIX sh compatible; Termux invokes this script with /bin/sh.
    need_cmd_name="$1"
    need_cmd_hint="$2"
    if command -v "$need_cmd_name" >/dev/null 2>&1; then
        return 0
    fi
    info "$need_cmd_name not found; installing $need_cmd_hint..."
    pkg_install "$need_cmd_hint" || warn "could not install $need_cmd_hint automatically"
    command -v "$need_cmd_name" >/dev/null 2>&1 || warn "$need_cmd_name still missing after install"
}

# --- detect environment -----------------------------------------------------
info "PocketDev auto-installer"
info "Environment: $([ "$IS_TERMUX" -eq 1 ] && echo Termux || echo Linux)"

# --- install system packages ------------------------------------------------
if [ "$IS_TERMUX" -eq 1 ]; then
    info "Requesting Termux storage access..."
    termux-setup-storage 2>/dev/null || true
fi

info "Installing system packages (python, pip, nodejs, git)..."
need_cmd python   python   || need_cmd python3 python3 || true
need_cmd pip      python-pip  || need_cmd pip   python3-pip || true
need_cmd git      git
command -v node >/dev/null 2>&1 || { warn "node not found (install manually: pkg install nodejs)"; }

# --- pick python & pip executables ------------------------------------------
PY="python"
command -v "$PY" >/dev/null 2>&1 || PY="python3"
command -v "$PY" >/dev/null 2>&1 || err "python not found after install"

PIP="pip"
command -v "$PIP" >/dev/null 2>&1 || PIP="pip3"
if ! command -v "$PIP" >/dev/null 2>&1; then
    PIP=""
fi

run_pip() {
    if [ -n "$PIP" ]; then
        "$PIP" "$@"
    else
        "$PY" -m pip "$@"
    fi
}

info "Using python: $PY  pip: ${PIP:-$PY -m pip}"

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
run_pip install --upgrade pip >/dev/null 2>&1 || true
run_pip install -r requirements.txt >/dev/null 2>&1 || {
    warn "pip install -r requirements.txt had failures; retrying core packages individually..."
    run_pip install httpx pydantic pydantic-settings rich typer python-dotenv tenacity || true
}

# --- environment config -----------------------------------------------------
if [ ! -f .env ]; then
    if [ -f .env.example ]; then
        cp .env.example .env
        info "Created .env from .env.example"
    else
        warn "No .env.example found; create .env manually"
    fi
fi
info "The first time you run 'bison', it will securely ask for your OpenRouter API key."

# --- create `bison` command -------------------------------------------------
if [ "$IS_TERMUX" -eq 1 ]; then
    BIN_DIR="$PREFIX/bin"
else
    BIN_DIR="/usr/local/bin"
fi
mkdir -p "$BIN_DIR"

info "Installing 'bison' command to $BIN_DIR..."
cat > "$BIN_DIR/bison" <<EOF
#!/bin/sh
# PocketDev launcher — replaces 'python -m pocketdev'
# Runs from anywhere; PYTHONPATH points to the parent of the cloned repo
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
        *) warn "Add $PREFIX/bin to your PATH (or restart Termux) so 'bison' is found." ;;
    esac
fi

# --- done -------------------------------------------------------------------
echo
echo "========================================================================"
echo "  PocketDev installed."
echo "========================================================================"
echo "  Next steps:"
echo "    1. Run:  bison              (set your key and start chat)"
echo "    2. Or:   bison build \"Describe your app\" --project myapp"
echo "    3. Change your key later: bison configure"
echo
echo "  The 'bison' command replaces 'python -m pocketdev'."
echo "  Quick Tunnel URLs are temporary — not a production guarantee."
echo "========================================================================"
