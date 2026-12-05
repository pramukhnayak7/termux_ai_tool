# PocketDev Security Documentation

## Threat Model

PocketDev executes AI-generated code and shell commands on your Android device via Termux. **All AI-generated code and commands are treated as untrusted.** Direct Termux execution is not a secure sandbox — PocketDev adds layers of protection but cannot isolate you from a malicious or compromised model.

## Security Controls

### 1. Workspace path restrictions
Every file operation is resolved relative to the active project directory. Path traversal (`..`, absolute paths outside the project) is rejected. One project cannot modify another project's files.

### 2. Command execution timeouts
All shell commands run with a configurable timeout (default 120s). Interrupted/killed processes are cleaned up.

### 3. Destructive command approval
Commands matching destructive patterns (`rm`, `sudo`, `chmod`, `chown`, `dd`, `mkfs`, `shutdown`, `kill`, `curl | sh`, etc.) are blocked unless `POCKETDEV_ALLOW_DESTRUCTIVE=true` is set.

### 4. Explicit permission for network exposure
Cloudflare Tunnel (`cloudflared`, `ngrok`, etc.) is blocked unless `POCKETDEV_ALLOW_NETWORK_EXPOSURE=true`. You must opt in before the agent exposes a port publicly.

### 5. Environment variable & secret protection
- API keys are never hardcoded; they come from `.env` or environment variables.
- API keys are redacted from logs, tool results, and conversation history.
- Never paste secrets into your request to the agent.

### 6. Audit logging
Every tool execution is recorded in SQLite (`pocketdev.db`) with the tool name, arguments (redacted), result (redacted), exit code, and duration. Review with the `audit_log` table.

### 7. Resource & iteration limits
- Max agent iterations per request (default 25) prevents runaway loops.
- File reads are capped at 2 MB.

### 8. Isolated execution mode (optional)
Set `POCKETDEV_ISOLATED=true` to opt into stricter execution where available (future: Termux subprocess isolation / user IDs).

## What PocketDev Does NOT Do

- Does not sandbox the Android OS or Termux itself.
- Does not provide a hardened container (no Docker).
- Does not guarantee Quick Tunnel URLs are stable or production-safe.

## Recommended Usage

1. Run PocketDev only on your own device.
2. Keep `POCKETDEV_ALLOW_DESTRUCTIVE=false` and `POCKETDEV_ALLOW_NETWORK_EXPOSURE=false` unless you explicitly need them.
3. Review `pocketdev.db` audit log periodically.
4. Do not use PocketDev to build or run malicious software.
