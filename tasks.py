#!/usr/bin/env python3
"""Cross-platform task runner (stdlib only). Works on Windows and Linux.

Usage:  uv run tasks.py <task> [args...]        e.g.  uv run tasks.py test
List:   uv run tasks.py --list
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TASKS: dict[str, tuple] = {}


def task(name: str, help_: str):
    def deco(fn):
        TASKS[name] = (fn, help_)
        return fn

    return deco


def run(
    cmd: list[str], *, cwd: Path | None = None, env: dict | None = None, check: bool = True
) -> int:
    print(f"$ {' '.join(cmd)}", flush=True)
    merged = {**os.environ, **(env or {})}
    code = subprocess.call(cmd, cwd=str(cwd or ROOT), env=merged)
    if check and code != 0:
        sys.exit(code)
    return code


def npm() -> str:
    exe = shutil.which("npm")
    if not exe:
        print("npm not found on PATH — install Node.js 20+", file=sys.stderr)
        sys.exit(1)
    return exe


# ---------------------------------------------------------------- tasks


@task("setup", "Install python deps (uv sync) and create .env from the example if missing")
def setup(args):
    run(["uv", "sync"])
    env_file = ROOT / ".env"
    if not env_file.exists():
        shutil.copyfile(ROOT / ".env.example", env_file)
        print(
            "created .env from .env.example — fill in keys as you get them (mock mode needs none)"
        )


@task("lint", "Ruff lint + format check")
def lint(args):
    run(["uv", "run", "ruff", "check", "src", "tests", "db", "scripts", "tasks.py"])
    run(["uv", "run", "ruff", "format", "--check", "src", "tests", "db", "scripts", "tasks.py"])


@task("fmt", "Ruff auto-format + fix")
def fmt(args):
    run(["uv", "run", "ruff", "format", "src", "tests", "db", "scripts", "tasks.py"])
    run(["uv", "run", "ruff", "check", "--fix", "src", "tests", "db", "scripts", "tasks.py"])


@task("test", "Run pytest (keyless: SQLite + mock providers)")
def test(args):
    run(["uv", "run", "pytest", *args])


@task(
    "migrate",
    "Apply DB migrations to DATABASE_URL (default ./dev.db). Args: [--url URL] [--dry-run]",
)
def migrate(args):
    run(["uv", "run", "python", "db/migrate.py", *args])


@task("seed", "Seed the Spice Route demo tenant. Args: [--fresh] [--url URL]")
def seed(args):
    run(["uv", "run", "python", "db/seeds/seed.py", *args])


@task("demo", "Scripted keyless demo conversation (tools + RAG + ₹ metering), prints transcript")
def demo(args):
    run(["uv", "run", "python", "-m", "voiceagents.testing.demo", *args])


@task(
    "console", "Talk to the agent locally (terminal audio, no LiveKit server). Keyless with mocks."
)
def console(args):
    run(["uv", "run", "python", "-m", "voiceagents.worker", "console", *args])


@task("dev-agent", "Run the worker against LiveKit (Cloud or self-host) in dev mode")
def dev_agent(args):
    run(["uv", "run", "python", "-m", "voiceagents.worker", "dev", *args])


@task("start-agent", "Run the worker in production mode")
def start_agent(args):
    run(["uv", "run", "python", "-m", "voiceagents.worker", "start", *args])


@task("download-files", "Pre-download model weights (Silero VAD, turn detector) for offline start")
def download_files(args):
    run(["uv", "run", "python", "-m", "voiceagents.worker", "download-files", *args])


@task("dashboard-dev", "Run the Next.js dashboard in dev mode")
def dashboard_dev(args):
    dash = ROOT / "dashboard"
    if not (dash / "node_modules").exists():
        run([npm(), "install", "--silent"], cwd=dash)
    run([npm(), "run", "dev"], cwd=dash)


@task("dashboard-build", "Production build of the dashboard")
def dashboard_build(args):
    dash = ROOT / "dashboard"
    if not (dash / "node_modules").exists():
        run([npm(), "install", "--silent"], cwd=dash)
    run([npm(), "run", "build"], cwd=dash)


@task("trunks", "Render/create LiveKit SIP trunks + dispatch rule. Args: --dry-run | --apply")
def trunks(args):
    run(["uv", "run", "python", "scripts/telephony/create_trunks.py", *args])


@task("deploy", "Deploy to the Mumbai VM over ssh (see docs/deploy-mumbai.md)")
def deploy(args):
    host = os.environ.get("DEPLOY_HOST", "")
    user = os.environ.get("DEPLOY_USER", "ubuntu")
    if not host:
        print("Set DEPLOY_HOST (and DEPLOY_USER) in .env first", file=sys.stderr)
        sys.exit(1)
    run(["ssh", f"{user}@{host}", "bash /opt/voiceagents/scripts/vm/deploy.sh"])


@task("verify", "Full keyless verification battery (lint, tests, migrate, seed, trunks dry-run)")
def verify(args):
    lint([])
    test([])
    tmp = ROOT / "verify.db"
    if tmp.exists():
        tmp.unlink()
    try:
        migrate(["--url", "sqlite+aiosqlite:///./verify.db"])
        seed(["--url", "sqlite+aiosqlite:///./verify.db"])
        trunks(["--dry-run"])
    finally:
        if tmp.exists():
            tmp.unlink()
    print(
        "\nverify: ALL GREEN (keyless battery). Dashboard: run `uv run tasks.py dashboard-build`."
    )


# ---------------------------------------------------------------- main


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("task", nargs="?", help="task name (see --list)")
    parser.add_argument("--list", action="store_true", help="list tasks")
    ns, rest = parser.parse_known_args()

    if ns.list or not ns.task:
        width = max(len(n) for n in TASKS)
        for name, (_, help_) in TASKS.items():
            print(f"  {name:<{width}}  {help_}")
        return

    entry = TASKS.get(ns.task)
    if not entry:
        print(f"unknown task: {ns.task} (use --list)", file=sys.stderr)
        sys.exit(2)
    entry[0](rest)


if __name__ == "__main__":
    main()
