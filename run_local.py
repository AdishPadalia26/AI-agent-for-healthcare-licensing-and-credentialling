#!/usr/bin/env python3
"""Run the whole app on this machine with one command: python run_local.py

First run creates backend/.venv, installs dependencies, and writes gitignored env files with
generated secrets. No AWS, Docker, or Elasticsearch needed. Add GEMINI_API_KEY to
backend/config/.env for AI mapping and scanned documents.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import shutil
import signal
import subprocess
import sys
import time
import urllib.error
import urllib.request
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = BACKEND / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
BACKEND_ENV = BACKEND / "config" / ".env"
FRONTEND_ENV = FRONTEND / ".env.local"
HEALTH_URL = "http://127.0.0.1:5000/api/health"
APP_URL = "http://localhost:3000"


def read_env(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    pairs = (ln.split("=", 1) for ln in path.read_text(encoding="utf-8").splitlines() if "=" in ln and not ln.startswith("#"))
    return {key.strip(): value.strip() for key, value in pairs}


def git_email() -> str:
    try:
        return subprocess.run(["git", "config", "user.email"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    except OSError:
        return ""


def write_env_files() -> None:
    secret = read_env(BACKEND_ENV).get("BACKEND_JWT_SECRET") or read_env(FRONTEND_ENV).get("NEXTAUTH_SECRET") or secrets.token_hex(32)
    if not BACKEND_ENV.exists():
        BACKEND_ENV.parent.mkdir(parents=True, exist_ok=True)
        BACKEND_ENV.write_text(
            "# Local configuration. Gitignored. With LLM_PROVIDER=auto, a Groq key wins over a Gemini key.\n"
            "GROQ_API_KEY=\n"
            "GROQ_MODEL=openai/gpt-oss-120b\n"
            "GROQ_FALLBACK_MODELS=openai/gpt-oss-20b\n"
            "LLM_AUTO_FILL=false\n"
            "# Batches run on every model at once, paced by Groq's rate-limit headers.\n"
            "GROQ_MIN_INTERVAL_SECONDS=0\n"
            "LLM_MAP_BATCH=30\n"
            "GEMINI_API_KEY=\n"
            "GEMINI_MODEL=gemini-3.5-flash-lite\n"
            "GEMINI_FALLBACK_MODELS=gemini-3.1-flash-lite\n"
            "# 13 seconds keeps a job under about 5 requests per minute for free-tier keys.\n"
            "GEMINI_MIN_INTERVAL_SECONDS=13\n"
            "LLM_PROVIDER=auto\n"
            "OCR_PROVIDER=auto\n"
            "EMBEDDING_PROVIDER=local\n"
            "STORAGE_BACKEND=local\n"
            f"BACKEND_JWT_SECRET={secret}\n"
            f"DATA_ENCRYPTION_KEY={secrets.token_hex(32)}\n"
            f"ADMIN_EMAILS={git_email()}\n",
            encoding="utf-8",
        )
        print(f"Created {BACKEND_ENV.relative_to(ROOT)}")
    if not FRONTEND_ENV.exists():
        FRONTEND_ENV.write_text(
            f"NEXTAUTH_SECRET={secret}\nNEXTAUTH_URL={APP_URL}\nBACKEND_URL=http://127.0.0.1:5000\n", encoding="utf-8"
        )
        print(f"Created {FRONTEND_ENV.relative_to(ROOT)}")


def install_backend() -> None:
    if not PYTHON.exists():
        print("Creating Python environment ...")
        venv.create(VENV, with_pip=True)
    requirements = BACKEND / "requirements.txt"
    stamp = VENV / ".requirements.sha256"
    digest = hashlib.sha256(requirements.read_bytes()).hexdigest()
    if not stamp.exists() or stamp.read_text() != digest:
        print("Installing backend dependencies ...")
        subprocess.run([str(PYTHON), "-m", "pip", "install", "-q", "-r", str(requirements)], check=True)
        stamp.write_text(digest)


def npm() -> str:
    found = shutil.which("npm")
    if not found:
        raise SystemExit("npm was not found. Install Node.js 22.3 or newer.")
    return found


def install_frontend() -> None:
    if not (FRONTEND / "node_modules").exists():
        print("Installing frontend dependencies ...")
        subprocess.run([npm(), "ci", "--no-audit", "--no-fund"], cwd=FRONTEND, check=True)


def wait_for(url: str, process: subprocess.Popen, name: str, seconds: int = 300) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise SystemExit(f"{name} stopped during startup. See the output above.")
        try:
            # Generous timeout: the first page request waits for a cold Next.js compile.
            urllib.request.urlopen(url, timeout=120)
            return
        except urllib.error.HTTPError:
            return  # The server answered, so it is up.
        except (urllib.error.URLError, OSError):
            time.sleep(1)
    raise SystemExit(f"{name} did not start within {seconds} seconds.")


def stop(process: subprocess.Popen) -> None:
    if process.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        process.terminate()


def main() -> None:
    if sys.version_info < (3, 10):
        raise SystemExit("Python 3.10 or newer is required.")
    write_env_files()
    install_backend()
    install_frontend()

    api = subprocess.Popen(
        [str(PYTHON), "app.py"], cwd=BACKEND, env={**os.environ, "FLASK_DEBUG": "0", "PYTHONDONTWRITEBYTECODE": "1"}
    )
    web = None
    try:
        wait_for(HEALTH_URL, api, "Backend")
        web = subprocess.Popen([npm(), "run", "dev"], cwd=FRONTEND)
        wait_for(APP_URL, web, "Frontend")
        has_key = bool(read_env(BACKEND_ENV).get("GEMINI_API_KEY"))
        print(f"\nApp running at {APP_URL}")
        print("Mode: Gemini" if has_key else "Mode: offline. Add GEMINI_API_KEY to backend/config/.env and restart for AI mapping.")
        print("Press Ctrl+C to stop.\n")
        while api.poll() is None and web.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        stop(api)
        if web:
            stop(web)


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    main()
