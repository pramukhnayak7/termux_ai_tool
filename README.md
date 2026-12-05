# PocketDev — Autonomous AI Coding Agent for Termux

PocketDev is a fully functional autonomous AI coding agent that runs directly inside Android through Termux. Describe an application in natural language and PocketDev autonomously plans, scaffolds, codes, installs dependencies, runs, tests, debugs, and publicly exposes it via Cloudflare Tunnel — all from your phone, with no separate computer or remote server required.

## Features

- **Tool-calling agent architecture** — planning, context management, multi-step execution, error recovery
- **Full filesystem & shell access** — create/read/edit/delete files, run commands, install packages
- **Multi-runtime support** — Python, Node.js, Go
- **Autonomous coding workflow** — requirements → plan → code → deps → run → test → debug → deploy
- **Local dev server + Cloudflare Tunnel** — public URL returned to you
- **Project management** — per-project workspaces, conversation history, metadata, Git integration
- **Rich terminal UI** — chat-style, streaming, syntax highlighting, progress tracking
- **Security** — path restrictions, timeouts, destructive-command approval, secret redaction, audit log
- **Termux-native** — no Docker/K8s/VPS required

## Quick Start (Termux)

```bash
# 1. Set up storage
termux-setup-storage

# 2. Clone / copy PocketDev into Termux
cd ~
git clone <your-pocketdev-repo> pocketdev
cd pocketdev

# 3. Run the installer
bash install_termux.sh

# 4. Run PocketDev; first launch securely prompts for your OpenRouter key
python -m pocketdev chat
```

You can also set or replace the key later with `python -m pocketdev configure`.
The key prompt is hidden while typing, and the key is saved locally with private file permissions.

### One-shot build

```bash
python -m pocketdev build "Create a modern portfolio website with a contact form" --project portfolio
```

## Installation Requirements

| Package | Purpose |
|---------|---------|
| python | Core runtime |
| nodejs | Node.js projects |
| git | Version control |
| cloudflared | Public tunneling (installed manually by installer) |
| pip packages | httpx, pydantic, rich, typer, python-dotenv, tenacity, tiktoken |

## Configuration

PocketDev accepts `OPENROUTER_API_KEY` from the environment or a `.env` file. On first launch, it prompts for the key and saves it automatically. To configure it manually, use `python -m pocketdev configure` or set:

```
OPENROUTER_API_KEY=your_key_here
POCKETDEV_DEFAULT_MODEL=openrouter/auto
POCKETDEV_MAX_OUTPUT_TOKENS=4096
```

The output-token limit keeps model requests within smaller OpenRouter credit balances. Lower it if your selected model still reports an insufficient-credit error.

Never hardcode API keys. Keys are redacted in logs and never sent to the model as part of conversation history.

## Architecture

```
pocketdev/
  main.py              # Typer CLI entry point
  config.py            # Configuration (.env + env vars)
  agent/               # orchestrator, planner, context, memory
  providers/           # OpenRouter provider, tool schemas
  tools/               # filesystem, terminal, development, testing, git, deployment
  interface/           # Rich terminal UI, renderer
  runtime/             # process manager, server manager
  security/            # permissions, validation, audit
  database/            # SQLite storage + schema
  workspace/           # per-project workspaces
  tests/               # unit tests
```

## Security

- All file operations are confined to the project workspace (path-traversal protection)
- Shell commands are classified; destructive and network-exposure commands require explicit opt-in
- API keys and secrets are redacted before logging
- Audit log records every tool execution
- Quick Tunnel URLs are temporary — not a production guarantee
- The PocketDev control interface is never exposed through application tunnels

See `SECURITY.md` for details.

## Example Generated App

After running:

```
You > Build a URL shortener website.
[PLANNER] Analysing requirements
[AGENT] Creating project structure
[AGENT] Writing backend
[AGENT] Installing dependencies
[TESTER] Testing endpoints
[DEPLOY] Starting local server
[DEPLOY] Creating public tunnel

SUCCESS: Application is running.
Public URL: https://abc123.trycloudflare.com
```

## Troubleshooting

See `TROUBLESHOOTING.md`.

## License

MIT
