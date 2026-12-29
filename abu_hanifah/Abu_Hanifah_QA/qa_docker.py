"""Docker lifecycle helpers for Fasa 8 — AI-Assisted QA & Visual Audit.

Peranan modul ini (read-only terhadap kod projek):
  * cari folder projek & fail docker-compose (utamakan *.prod.yml)
  * baca port dari compose untuk teka URL asas
  * hidupkan Docker Desktop + `docker compose up -d --build` (persekitaran production-like)
  * tunggu pelayan sedia
  * selepas audit: `docker compose down -v --rmi local`, buang imej baharu,
    prune build cache (kesan run Docker) + hentikan Docker Desktop jika kita yang mulakan
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import time
from pathlib import Path

import requests

try:
    import yaml  # type: ignore
except Exception:  # noqa: BLE001 - compose parsing falls back to regex when PyYAML absent
    yaml = None

COMPOSE_CANDIDATES = (
    "docker-compose.prod.yml",
    "docker-compose.production.yml",
    "compose.prod.yml",
    "docker-compose.yml",
    "compose.yaml",
    "docker-compose.yaml",
)
DOCKER_DESKTOP_EXE = Path(r"C:\Program Files\Docker\Docker\Docker Desktop.exe")
_SKIP_DIRS = frozenset({
    "node_modules", "venv", ".venv", ".git", "__pycache__", "vendor",
    "threads_profile", "dist", "build", ".next",
})
_SKIP_DIR_NAMES = frozenset({
    "node_modules", "venv", ".venv", ".git", "__pycache__", "vendor",
    "threads_profile", "dist", "build", ".next", "correct-videos",
})
_HOST_PORT_PREF = (80, 443, 3000, 3001, 5173, 8000, 8080, 8081, 5000, 9000, 4000, 4200, 4321)
# Servis sisi keluar (tunnel/webhook) tidak diperlukan untuk QA visual tempatan dan
# boleh mendedahkan laman ke Internet / gagal tanpa token — dikecualikan secara lalai.
_EXCLUDE_SERVICE_RE = re.compile(r"(cloudflared?|tunnel|ngrok|stripe)", re.IGNORECASE)


def run_cmd(cmd: list[str], cwd: Path | str | None = None, timeout: int = 120) -> tuple[int, str]:
    """Run a command safely and return (returncode, combined output)."""
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd) if cwd else None,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        output = ((proc.stdout or "") + "\n" + (proc.stderr or "")).strip()
        return proc.returncode, output
    except FileNotFoundError:
        return 127, f"arahan tidak dijumpai: {cmd[0]}"
    except subprocess.TimeoutExpired as exc:
        partial = exc.stdout if isinstance(exc.stdout, str) else ""
        return 124, f"tamat masa ({timeout}s): {partial[-400:]}"


# ---------------------------------------------------------------------------
# Projek & fail compose
# ---------------------------------------------------------------------------

def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (text or "").lower()).strip()


def has_compose_file(folder: Path) -> bool:
    return any((folder / name).is_file() for name in COMPOSE_CANDIDATES)


def find_project_dir(spec: str, roots: list[Path]) -> Path | None:
    """Cari folder projek daripada nama atau laluan penuh (case-insensitive)."""
    raw = (spec or "").strip().strip("\"'")
    if not raw:
        return None
    direct = Path(raw)
    if direct.is_dir():
        return direct
    # Laluan belum wujud? cuba relatif kepada mana-mana root.
    for root in roots:
        cand = Path(root) / raw
        if cand.is_dir():
            return cand
    wanted = _norm(raw)
    if not wanted:
        return None
    tokens = wanted.split()
    hits: list[Path] = []
    for root in roots:
        try:
            children = list(Path(root).iterdir())
        except OSError:
            continue
        for child in children:
            if not child.is_dir() or child.name.startswith(".") or child.name.lower() in _SKIP_DIRS:
                continue
            name_n = _norm(child.name)
            if name_n == wanted or (tokens and all(tok in name_n for tok in tokens)):
                hits.append(child)
    if not hits:
        return None
    with_compose = [h for h in hits if has_compose_file(h)]
    pool = with_compose or hits
    return sorted(pool, key=lambda p: (len(p.name), str(p)))[0]


def projects_with_compose(roots: list[Path]) -> list[Path]:
    """Senarai folder projek (aras atas) yang mempunyai fail docker-compose."""
    found: dict[str, Path] = {}
    for root in roots:
        try:
            children = list(Path(root).iterdir())
        except OSError:
            continue
        for child in children:
            if not child.is_dir() or child.name.startswith(".") or child.name.lower() in _SKIP_DIRS:
                continue
            if has_compose_file(child):
                found[str(child.resolve()).lower()] = child
    return sorted(found.values(), key=lambda p: p.name.lower())


def detect_compose_file(project_dir: Path, explicit: str | None = None) -> Path | None:
    """Pilih fail compose: explicit -> QA_COMPOSE_FILE -> prod -> dev."""
    for value in (explicit, os.getenv("QA_COMPOSE_FILE", "")):
        if value and value.strip():
            p = Path(value.strip().strip("\"'"))
            if not p.is_absolute():
                p = project_dir / p
            return p if p.is_file() else None
    for name in COMPOSE_CANDIDATES:
        p = project_dir / name
        if p.is_file():
            return p
    return None


def _load_compose_yaml(compose_path: Path) -> dict:
    if yaml is None:
        return {}
    try:
        data = yaml.safe_load(Path(compose_path).read_text(encoding="utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return {}
    return data if isinstance(data, dict) else {}


def _parse_port_entry(entry) -> int | None:
    if isinstance(entry, dict):
        published = entry.get("published")
        return int(published) if str(published).isdigit() else None
    text = str(entry).strip().strip("\"'").split("/")[0]
    parts = text.split(":")
    if len(parts) == 2:
        host = parts[0]
    elif len(parts) >= 3:
        host = parts[-2]
    else:
        return None
    host = host.strip()
    if "-" in host:
        host = host.split("-")[0]
    return int(host) if host.isdigit() else None


def compose_info(compose_path: Path) -> dict:
    """Ringkasan compose: senarai servis, port hos, ada `build:` atau tidak."""
    data = _load_compose_yaml(compose_path)
    services = data.get("services") if isinstance(data.get("services"), dict) else {}
    out_services: dict[str, dict] = {}
    ports: list[int] = []
    has_build = False
    raw_text = ""
    try:
        raw_text = compose_path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        pass
    if not services and raw_text:
        # Fallback mudah jika YAML gagal dibaca: cari `ports:` + `build:`.
        has_build = bool(re.search(r"^\s+build\s*:", raw_text, re.MULTILINE))
        for m in re.finditer(r"^\s*-\s*[\"']?(\d{2,5}):\d{2,5}[\"']?\s*$", raw_text, re.MULTILINE):
            ports.append(int(m.group(1)))
    for name, svc in services.items():
        if not isinstance(svc, dict):
            continue
        svc_ports: list[int] = []
        for entry in svc.get("ports") or []:
            port = _parse_port_entry(entry)
            if port is not None:
                svc_ports.append(port)
        built = bool(svc.get("build"))
        has_build = has_build or built
        profiles = [str(p) for p in (svc.get("profiles") or [])]
        out_services[str(name)] = {
            "image": str(svc.get("image") or ""),
            "build": built,
            "container_name": str(svc.get("container_name") or ""),
            "ports": svc_ports,
            "profiles": profiles,
        }
        ports.extend(svc_ports)
    uniq_ports = sorted(set(ports), key=lambda p: (_HOST_PORT_PREF.index(p) if p in _HOST_PORT_PREF else 99, p))
    return {
        "services": out_services,
        "service_names": list(out_services.keys()),
        "ports": uniq_ports,
        "has_build": has_build,
    }


def candidate_base_urls(info: dict, env_url: str | None = None) -> list[str]:
    """Teka URL asas: QA_BASE_URL -> port compose (diutamakan) -> lalai biasa."""
    urls: list[str] = []

    def add(url: str) -> None:
        u = (url or "").strip().rstrip("/")
        if u and u not in urls:
            urls.append(u)

    for raw in (env_url, os.getenv("QA_BASE_URL", "")):
        for part in str(raw or "").split(","):
            if part.strip():
                u = part.strip().rstrip("/")
                add(u if u.startswith("http") else f"http://{u}")
    if urls:
        return urls
    ports = sorted(
        set(info.get("ports") or []),
        key=lambda p: (_HOST_PORT_PREF.index(p) if p in _HOST_PORT_PREF else 99, p),
    )
    for port in ports:
        add("http://localhost" if port == 80 else f"http://localhost:{port}")
    for port in (3000, 8000, 8080, 80):
        add("http://localhost" if port == 80 else f"http://localhost:{port}")
    return urls


def compose_project_name(project_dir: Path) -> str:
    slug = re.sub(r"[^a-z0-9]", "", project_dir.name.lower())[:24] or "project"
    return f"abuqa_{slug}"


def select_services(
    info: dict, explicit: list[str] | None = None, excluded: tuple[str, ...] | None = None
) -> list[str]:
    """Pilih servis compose untuk QA: buang tunnel/webhook, hormati `profiles` & QA_EXCLUDE_SERVICES."""
    names = list(info.get("service_names") or [])
    if explicit:
        wanted = [s for s in explicit if s in names] or explicit
        return wanted
    if excluded is None:
        excluded = tuple(
            s.strip() for s in os.getenv("QA_EXCLUDE_SERVICES", "").split(",") if s.strip()
        )
    extra_excluded = set(excluded)
    chosen: list[str] = []
    for name in names:
        svc = (info.get("services") or {}).get(name) or {}
        if svc.get("profiles"):
            continue  # servis berprofil (cth debug/dev tools) tidak dimulakan secara lalai
        if name in extra_excluded or _EXCLUDE_SERVICE_RE.search(name):
            continue
        chosen.append(name)
    return chosen or names


def extract_debug_hint(output: str, limit: int = 240) -> str:
    """Ambil baris ralat paling relevan daripada output docker compose."""
    lines = [ln.strip() for ln in (output or "").splitlines() if ln.strip()]
    if not lines:
        return ""
    keywords = (
        "error", "failed", "cannot", "unable", "no such", "pull access denied",
        "denied", "invalid", "port is already allocated", "not found", "conflict",
    )
    for line in reversed(lines):
        low = line.lower()
        if any(k in low for k in keywords):
            return line[:limit]
    return lines[-1][:limit]


# ---------------------------------------------------------------------------
# Docker Desktop & compose up
# ---------------------------------------------------------------------------

def docker_available() -> tuple[bool, str]:
    rc, out = run_cmd(["docker", "info", "--format", "{{.ServerVersion}}"], timeout=20)
    if rc == 0 and out.strip():
        return True, out.strip().splitlines()[-1].strip()
    return False, out.strip()[-300:]


def ensure_docker_running(timeout: int = 150) -> tuple[bool, str, bool]:
    """Pastikan Docker daemon hidup. Returns (ok, versi_atau_ralat, kita_mulakan)."""
    ok, detail = docker_available()
    if ok:
        return True, detail, False
    if shutil.which("docker"):
        try:
            subprocess.Popen(
                ["docker", "desktop", "start"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except OSError:
            pass
    elif DOCKER_DESKTOP_EXE.is_file():
        try:
            subprocess.Popen([str(DOCKER_DESKTOP_EXE)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
    else:
        return False, "Docker Desktop tidak dijumpai pada komputer ini", False
    deadline = time.time() + max(30, timeout)
    while time.time() < deadline:
        time.sleep(5)
        ok, detail = docker_available()
        if ok:
            return True, detail, True
    return False, f"Docker daemon tidak sedia dalam {timeout}s ({detail})", True


def compose_up(
    compose_path: Path,
    project_name: str,
    cwd: Path,
    services: list[str] | None = None,
    timeout: int = 1200,
) -> tuple[bool, str, list[str]]:
    """Jalankan `docker compose up -d --build` (production-like, tiada fallback dev)."""
    cmd = [
        "docker", "compose", "-f", str(compose_path), "-p", project_name,
        "up", "-d", "--build",
    ]
    if services:
        cmd.extend(services)
    rc, out = run_cmd(cmd, cwd=cwd, timeout=timeout)
    return rc == 0, out, cmd


def wait_for_base_url(
    urls: list[str], timeout: float = 180.0, interval: float = 3.0
) -> tuple[str | None, int, str]:
    """Tunggu salah satu URL memberi HTTP < 500. Pulangkan (url, status, ralat)."""
    deadline = time.time() + max(5.0, timeout)
    fallback: tuple[str, int] | None = None
    last_error = "tiada respons"
    while True:
        for url in urls:
            try:
                resp = requests.get(url, timeout=5, allow_redirects=True)
                if resp.status_code < 500:
                    return url, resp.status_code, ""
                fallback = fallback or (url, resp.status_code)
                last_error = f"HTTP {resp.status_code}"
            except requests.RequestException as exc:
                last_error = type(exc).__name__
        if time.time() >= deadline:
            break
        time.sleep(interval)
    if fallback:
        return fallback[0], fallback[1], f"HTTP {fallback[1]}"
    return None, 0, last_error


# ---------------------------------------------------------------------------
# Pembersihan kesan Docker
# ---------------------------------------------------------------------------

def snapshot_image_ids() -> set[str]:
    rc, out = run_cmd(["docker", "images", "-q"], timeout=30)
    return set(out.split()) if rc == 0 else set()


def docker_df_text() -> str:
    rc, out = run_cmd(["docker", "system", "df"], timeout=30)
    return out.strip() if rc == 0 else f"(ralat docker system df: {out.strip()[:200]})"


def cleanup_docker(
    compose_path: Path,
    project_name: str,
    cwd: Path,
    images_before: set[str],
    df_before: str,
    started_docker: bool = False,
    keep_docker: bool = False,
) -> dict:
    """Padam kesan run Docker: container, volume, network, imej baharu, build cache."""
    summary: dict = {
        "skipped": bool(keep_docker),
        "commands": [],
        "errors": [],
        "df_before": df_before,
        "df_after": df_before,
        "stopped_desktop": False,
    }
    if keep_docker:
        return summary

    def run_logged(cmd: list[str], timeout: int = 240) -> tuple[int, str]:
        rc, out = run_cmd(cmd, cwd=cwd, timeout=timeout)
        summary["commands"].append(
            {"cmd": " ".join(cmd), "ok": rc == 0, "output": out[-400:] if out else ""}
        )
        if rc != 0:
            summary["errors"].append(f"{' '.join(cmd[:4])}... -> {out[-200:]}")
        return rc, out

    run_logged(
        [
            "docker", "compose", "-f", str(compose_path), "-p", project_name,
            "down", "-v", "--rmi", "local", "--remove-orphans",
        ],
        timeout=180,
    )

    # Imej yang muncul semasa run ini (imej yang di-pull/di-build oleh compose)
    new_ids = sorted(snapshot_image_ids() - images_before)
    if new_ids:
        run_logged(["docker", "image", "rm", "-f", *new_ids], timeout=180)

    # Dangling images + build cache yang dihasilkan semasa build
    run_logged(["docker", "image", "prune", "-f"], timeout=120)
    run_logged(["docker", "builder", "prune", "-f"], timeout=180)

    summary["df_after"] = docker_df_text()
    if started_docker:
        rc, out = run_cmd(["docker", "desktop", "stop"], timeout=90)
        summary["stopped_desktop"] = rc == 0
        summary["commands"].append({"cmd": "docker desktop stop", "ok": rc == 0, "output": out[-200:]})
    return summary
