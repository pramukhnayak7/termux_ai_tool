# PocketDev Troubleshooting

## OpenRouter / API issues

**"OpenRouter API key not configured"**
- Set `OPENROUTER_API_KEY` in `.env` or export it: `export OPENROUTER_API_KEY=...`
- Get a key at https://openrouter.ai

**Model returns no tool calls / keeps chatting**
- Use a tool-calling capable model (e.g. `openrouter/auto`, `anthropic/claude-3.5-sonnet`, `openai/gpt-4o`).
- Set `POCKETDEV_DEFAULT_MODEL` accordingly.

**Rate limits / 429**
- PocketDev retries transient failures with exponential backoff. Wait and retry.
- Consider a lower-cost model or reduce iterations.

## Termux / Android

**"command not found: cloudflared"**
- `cloudflared` is not in Termux repos. `install_termux.sh` downloads it from GitHub.
- Or install manually: get the `cloudflared-linux-aarch64` binary for your arch, place it in `$PREFIX/bin`, `chmod +x`.

**Storage / permission errors**
- Run `termux-setup-storage` first and grant the permission when prompted.

**Background process killed**
- Android battery optimization may kill long-running servers/tunnels. Disable battery optimization for Termux.
- Keep Termux in the foreground while the agent runs.

**"package not found" (pip/npm/go)**
- PocketDev auto-detects the package manager. Ensure `python`, `nodejs`, and `go` are installed via `pkg install`.
- For Python: `pip install -r requirements.txt` inside the project if a `requirements.txt` exists.

## Agent behavior

**Agent loops / hits iteration limit**
- Increase `POCKETDEV_MAX_ITERATIONS` or simplify the request.
- Check `pocketdev.db` `tool_executions` to see which tool keeps failing.

**Server doesn't respond**
- The agent auto-detects the start command. If detection fails, provide a command via `start_server` tool or check `inspect_project`.
- Verify the port isn't already in use.

**Tunnel URL not captured**
- cloudflared prints the URL to stderr; PocketDev reads it for ~20s. If it fails, run `tunnel_status` to check, or check cloudflared logs.

## Reset / cleanup

- Stop all background processes: `pkill -f cloudflared` and `pkill -f http.server` / `pkill -f node`.
- Delete the DB to start fresh: `rm pocketdev.db` (loses project history).
