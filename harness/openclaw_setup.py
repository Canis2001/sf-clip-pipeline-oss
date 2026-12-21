"""First-class OpenClaw setup helper: registers the SFCP MCP v2 server and sf-clip-director skill.

Designed so OpenClaw running under a separate OS user account (Windows companion user) can launch
the MCP server without touching the caller's user-profile Python, and without writing any secrets
or personal usernames into configuration or logs.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

from . import core

DEFAULT_SERVER_NAME = "sfcp"
DEFAULT_SKILL_SLUG = "sf-clip-director"
DEFAULT_TIMEOUT_S = 600


def select_cross_user_python(explicit: str | None = None) -> str:
    """Prefer Blender's bundled Python on Windows so isolated OpenClaw accounts can run it."""
    if explicit:
        return explicit
    if os.name == "nt":
        blender = core.find_blender()
        if blender and os.path.exists(blender):
            bpy = core.blender_python(blender)
            if bpy and os.path.exists(bpy):
                return bpy
    return sys.executable


def skill_source_dir(repo: str | None = None) -> str:
    return os.path.join(repo or core.REPO, "plugin", "skills", DEFAULT_SKILL_SLUG)


def build_mcp_add_argv(
    name: str = DEFAULT_SERVER_NAME,
    python_exe: str | None = None,
    repo: str | None = None,
    runs_dir: str | None = None,
    home_dir: str | None = None,
    safe_mode: bool = True,
    no_local_compute: bool = True,
    allowed_roots: list[str] | None = None,
    timeout_s: int = DEFAULT_TIMEOUT_S,
    openclaw_exe: str = "openclaw",
    no_probe: bool = False,
) -> list[str]:
    repo_dir = repo or core.REPO
    py = select_cross_user_python(python_exe)
    roots = list(allowed_roots or [])
    if not roots:
        roots.append(repo_dir)
        if runs_dir:
            roots.append(runs_dir)
        if home_dir:
            roots.append(home_dir)
    # Deduplicate while preserving order
    dedup_roots = []
    for r in roots:
        if r and r not in dedup_roots:
            dedup_roots.append(r)

    argv = [
        openclaw_exe, "mcp", "add", name,
        "--command", py,
        "--arg", "-m",
        "--arg", "harness",
        "--arg", "mcp",
        "--cwd", repo_dir,
        "--timeout", str(int(timeout_s)),
    ]
    if safe_mode:
        argv += ["--env", "SFCP_SAFE_MODE=1"]
        argv += ["--env", f"SFCP_ALLOWED_ROOTS={os.pathsep.join(dedup_roots)}"]
    if no_local_compute:
        argv += ["--env", "SFCP_NO_LOCAL_COMPUTE=1"]
    if runs_dir:
        argv += ["--env", f"SFCP_RUNS_DIR={runs_dir}"]
    if home_dir:
        argv += ["--env", f"SFCP_HOME={home_dir}"]
    if no_probe:
        argv.append("--no-probe")
    return argv


def build_skill_install_argv(
    repo: str | None = None,
    slug: str = DEFAULT_SKILL_SLUG,
    openclaw_exe: str = "openclaw",
    force: bool = True,
    acknowledge_policy_warning: bool = False,
) -> list[str]:
    argv = [openclaw_exe, "skills", "install", skill_source_dir(repo), "--as", slug]
    if force:
        argv.append("--force")
    if acknowledge_policy_warning:
        argv.append("--acknowledge-install-policy-warning")
    return argv


def _creationflags() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0


def run_openclaw_setup(
    write: bool = False,
    mcp_only: bool = False,
    skill_only: bool = False,
    name: str = DEFAULT_SERVER_NAME,
    python_exe: str | None = None,
    runs_dir: str | None = None,
    home_dir: str | None = None,
    safe_mode: bool = True,
    no_local_compute: bool = True,
    timeout_s: int = DEFAULT_TIMEOUT_S,
    no_probe: bool = False,
    acknowledge_policy_warning: bool = False,
) -> dict:
    openclaw_exe = shutil.which("openclaw") or "openclaw"
    commands = []
    if not skill_only:
        commands.append((
            "mcp_add",
            build_mcp_add_argv(
                name=name,
                python_exe=python_exe,
                runs_dir=runs_dir,
                home_dir=home_dir,
                safe_mode=safe_mode,
                no_local_compute=no_local_compute,
                timeout_s=timeout_s,
                openclaw_exe=openclaw_exe,
                no_probe=no_probe,
            ),
        ))
    if not mcp_only:
        commands.append((
            "skill_install",
            build_skill_install_argv(
                openclaw_exe=openclaw_exe,
                force=True,
                acknowledge_policy_warning=acknowledge_policy_warning,
            ),
        ))

    plan = {
        "python": select_cross_user_python(python_exe),
        "repo": core.REPO,
        "runs_dir": runs_dir,
        "home_dir": home_dir,
        "safe_mode": safe_mode,
        "no_local_compute": no_local_compute,
        "commands": [{"step": label, "argv": argv} for label, argv in commands],
    }
    if not write:
        plan["mode"] = "dry_run"
        return plan

    if runs_dir:
        os.makedirs(runs_dir, exist_ok=True)
    if home_dir:
        os.makedirs(home_dir, exist_ok=True)

    results = []
    ok_all = True
    for label, argv in commands:
        proc = subprocess.run(
            argv,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=_creationflags(),
            timeout=120,
        )
        results.append({
            "step": label,
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
        })
        if proc.returncode != 0:
            ok_all = False
    plan["mode"] = "write"
    plan["ok"] = ok_all
    plan["results"] = results
    return plan


def format_result(res: dict) -> str:
    return json.dumps(res, ensure_ascii=False, indent=2)
