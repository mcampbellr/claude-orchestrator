#!/usr/bin/env python3
"""Orchestrator registry for Claude Code sessions.

Subcommands:
  whoami            Print this session's identity (found via process ancestry).
  slug [path]       Print the project slug for a path (default: cwd).
  register          Register this session as the orchestrator of its project.
                    Fails unless the session is already named orq-<slug>.
  resolve           Print the live orchestrator of this project (exit 2 if none).

All subcommands accept --project <slug> to override the derived slug.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

CLAUDE_HOME = Path.home() / ".claude"
SESSIONS_DIR = CLAUDE_HOME / "sessions"
REGISTRY_DIR = CLAUDE_HOME / "orchestrators"
NAME_PREFIX = "orq-"


def project_slug(path: str) -> str:
    normalized = os.path.realpath(path)
    for marker in ("/.claude/worktrees/", "/code/"):
        index = normalized.find(marker)
        if index != -1:
            normalized = normalized[:index]
    if normalized.endswith("/code"):
        normalized = normalized[: -len("/code")]
    base = os.path.basename(normalized.rstrip("/")) or "root"
    return re.sub(r"[^a-z0-9-]+", "-", base.lower()).strip("-") or "root"


def parent_pid(pid: int) -> Optional[int]:
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
        return int(stat.rsplit(")", 1)[1].split()[1])
    except (OSError, ValueError, IndexError):
        pass
    try:  # macOS fallback
        import subprocess

        output = subprocess.run(
            ["ps", "-o", "ppid=", "-p", str(pid)], capture_output=True, text=True, check=True
        ).stdout.strip()
        return int(output) if output else None
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None


def pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def read_session(pid: int) -> Optional[dict[str, Any]]:
    session_file = SESSIONS_DIR / f"{pid}.json"
    try:
        return json.loads(session_file.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def current_session() -> dict[str, Any]:
    pid: Optional[int] = os.getpid()
    while pid and pid > 1:
        session = read_session(pid)
        if session is not None:
            return session
        pid = parent_pid(pid)
    sys.exit("error: no Claude Code session found in the process ancestry")


def live_sessions() -> list[dict[str, Any]]:
    sessions: list[dict[str, Any]] = []
    for session_file in SESSIONS_DIR.glob("*.json"):
        try:
            session = json.loads(session_file.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(session.get("pid"), int) and pid_alive(session["pid"]):
            sessions.append(session)
    return sessions


def emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, indent=2, ensure_ascii=False))


def command_whoami(project: Optional[str]) -> None:
    session = current_session()
    slug = project or project_slug(session.get("cwd", os.getcwd()))
    emit(
        {
            "name": session.get("name"),
            "nameSource": session.get("nameSource"),
            "sessionId": session.get("sessionId"),
            "pid": session.get("pid"),
            "cwd": session.get("cwd"),
            "project": slug,
            "expectedOrchestratorName": NAME_PREFIX + slug,
        }
    )


def command_register(project: Optional[str]) -> None:
    session = current_session()
    slug = project or project_slug(session.get("cwd", os.getcwd()))
    expected_name = NAME_PREFIX + slug
    if session.get("name") != expected_name:
        emit({"registered": False, "reason": "name-mismatch", "currentName": session.get("name"),
              "expectedName": expected_name, "renameCommand": f"/rename {expected_name}"})
        sys.exit(1)
    duplicates = [
        other for other in live_sessions()
        if other.get("name") == expected_name and other.get("sessionId") != session.get("sessionId")
    ]
    if duplicates:
        emit({"registered": False, "reason": "name-taken",
              "otherSessions": [{"pid": d.get("pid"), "tmux": d.get("tmux"), "cwd": d.get("cwd")} for d in duplicates]})
        sys.exit(1)
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "project": slug,
        "name": expected_name,
        "sessionId": session.get("sessionId"),
        "pid": session.get("pid"),
        "cwd": session.get("cwd"),
        "tmux": session.get("tmux"),
        "registeredAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    registry_file = REGISTRY_DIR / f"{slug}.json"
    registry_file.write_text(json.dumps(record, indent=2) + "\n")
    emit({"registered": True, "registryFile": str(registry_file), **record})


def command_resolve(project: Optional[str]) -> None:
    session = current_session()
    slug = project or project_slug(session.get("cwd", os.getcwd()))
    expected_name = NAME_PREFIX + slug
    registry_file = REGISTRY_DIR / f"{slug}.json"
    live = live_sessions()

    if registry_file.exists():
        try:
            record = json.loads(registry_file.read_text())
        except (OSError, json.JSONDecodeError):
            record = {}
        for other in live:
            if other.get("sessionId") == record.get("sessionId") and other.get("name") == record.get("name"):
                emit({"found": True, "source": "registry", "name": other.get("name"),
                      "sessionId": other.get("sessionId"), "status": other.get("status"),
                      "isSelf": other.get("sessionId") == session.get("sessionId")})
                return

    for other in live:
        if other.get("name") == expected_name:
            emit({"found": True, "source": "name-convention", "name": expected_name,
                  "sessionId": other.get("sessionId"), "status": other.get("status"),
                  "isSelf": other.get("sessionId") == session.get("sessionId")})
            return

    emit({"found": False, "project": slug, "expectedName": expected_name,
          "registryFile": str(registry_file), "registryExists": registry_file.exists()})
    sys.exit(2)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["whoami", "slug", "register", "resolve"])
    parser.add_argument("path", nargs="?")
    parser.add_argument("--project")
    arguments = parser.parse_args()

    if arguments.command == "slug":
        print(arguments.project or project_slug(arguments.path or os.getcwd()))
    elif arguments.command == "whoami":
        command_whoami(arguments.project)
    elif arguments.command == "register":
        command_register(arguments.project)
    else:
        command_resolve(arguments.project)


if __name__ == "__main__":
    main()
