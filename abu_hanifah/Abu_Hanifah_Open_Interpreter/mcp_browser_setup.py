"""MCP setup helper registering @playwright/mcp for persistent Saham (9222) and Threads (9223) Chrome."""

from __future__ import annotations

import json
import os
from pathlib import Path
import shutil


def resolve_npx_command() -> str:
    """Return Windows-safe npx executable path (`npx.cmd` preferred for stdio MCP servers)."""
    for candidate in ("npx.cmd", "npx"):
        found = shutil.which(candidate)
        if found:
            return found
    prog = Path(r"C:\Program Files\nodejs\npx.cmd")
    return str(prog) if prog.is_file() else "npx"


def validate_cdp_port(port: int) -> int:
    """Validate strictly local high port for loopback CDP MCP binding."""
    val = int(port)
    if val < 1024 or val > 65535:
        raise ValueError(f"Port CDP tidak sah: {port!r}")
    return val


def build_playwright_mcp_servers(saham_port: int = 9222, threads_port: int = 9223) -> dict[str, dict]:
    """Build Antigravity `mcpServers` entries pointing to persistent Chrome CDP endpoints."""
    p_saham = validate_cdp_port(saham_port)
    p_threads = validate_cdp_port(threads_port)
    npx_cmd = resolve_npx_command()
    return {
        "playwright-saham": {
            "command": npx_cmd,
            "args": ["-y", "@playwright/mcp@latest", f"--cdp-endpoint=http://127.0.0.1:{p_saham}", "--caps=vision"],
        },
        "playwright-threads": {
            "command": npx_cmd,
            "args": ["-y", "@playwright/mcp@latest", f"--cdp-endpoint=http://127.0.0.1:{p_threads}", "--caps=vision"],
        },
    }


def sync_mcp_config_file(config_path: Path, servers: dict[str, dict]) -> Path:
    """Safely merge `mcpServers` into a JSON config file without clobbering existing entries."""
    target = Path(config_path)
    target.parent.mkdir(parents=True, exist_ok=True)
    data: dict = {}
    if target.is_file():
        raw = target.read_text(encoding="utf-8", errors="replace").strip()
        if raw:
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                data = loaded
    existing = data.get("mcpServers")
    if not isinstance(existing, dict):
        existing = {}
    existing.update(servers)
    data["mcpServers"] = existing
    target.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def sync_default_antigravity_mcp(user_home: Path | None = None) -> list[Path]:
    """Update global ~/.gemini/config/mcp_config.json and ~/.gemini/antigravity/mcp_config.json."""
    home = Path(user_home) if user_home else Path(os.environ.get("USERPROFILE", Path.home()))
    servers = build_playwright_mcp_servers()
    written: list[Path] = []
    for rel in (Path(".gemini/config/mcp_config.json"), Path(".gemini/antigravity/mcp_config.json")):
        written.append(sync_mcp_config_file(home / rel, servers))
    return written
