#!/usr/bin/env python3
"""Save the open Claude Code sessions at the end of the day and reopen them later.

Invoked through two symlinks:

    eod                 Snapshot every live interactive Claude session (id, cwd,
                        name, git branch/dirty state, last prompt and last recap)
                        into ~/.local/state/workday/. Close the terminals after it.
    sod [--pick] [--dry-run] [--list]
                        Read the latest snapshot and open one Windows Terminal tab
                        per session running `claude --resume <id>` in its cwd,
                        inside your login shell ($SHELL). Sessions that are
                        already running are skipped.
        --pick          Choose which sessions to reopen by number.
        --dry-run       Print the wt.exe command instead of running it.
        --list          Only print the snapshot summary.
"""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

CLAUDE_DIR = Path.home() / ".claude"
SESSIONS_DIR = CLAUDE_DIR / "sessions"
PROJECTS_DIR = CLAUDE_DIR / "projects"
STATE_DIR = Path.home() / ".local" / "state" / "workday"
LATEST_SNAPSHOT = STATE_DIR / "latest.json"
SESSION_PICKER = Path(__file__).resolve().parent / "claude-sessions.py"
NOTE_MAX_LEN = 160
COMPACTION_PREFIX = "This session is being continued from a previous conversation"
DEFAULT_SHELL = "/bin/bash"


def load_session_picker():
    """Import claude-sessions.py to reuse its transcript prompt parsing."""
    spec = importlib.util.spec_from_file_location("claude_sessions", SESSION_PICKER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clip(text: str | None) -> str | None:
    """Collapse whitespace and clip text to NOTE_MAX_LEN characters."""
    if not text:
        return None
    flat = " ".join(text.split())
    return flat if len(flat) <= NOTE_MAX_LEN else flat[: NOTE_MAX_LEN - 1] + "…"


def process_start_ticks(pid: int) -> str | None:
    """Return the process start time from /proc, or None when it is gone."""
    try:
        stat = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return None
    fields_after_name = stat.rsplit(")", 1)[1].split()
    return fields_after_name[19]


def is_session_alive(record: dict) -> bool:
    """A registry entry is live when its pid still runs with the same start time."""
    pid = record.get("pid")
    if not isinstance(pid, int):
        return False
    return process_start_ticks(pid) == str(record.get("procStart"))


def read_live_sessions() -> list[dict]:
    """Return live interactive session records, one per session id."""
    by_id: dict[str, dict] = {}
    for path in SESSIONS_DIR.glob("*.json"):
        try:
            record = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        if record.get("kind") != "interactive" or not is_session_alive(record):
            continue
        by_id[record["sessionId"]] = record
    return sorted(by_id.values(), key=lambda r: r.get("startedAt", 0))


def find_transcript(session_id: str) -> Path | None:
    """Locate the transcript file for a session id across all projects."""
    return next(PROJECTS_DIR.glob(f"*/{session_id}.jsonl"), None)


def read_transcript_notes(transcript: Path | None, picker) -> dict:
    """Extract the last user prompt and the last automatic recap of a transcript."""
    notes = {"lastPrompt": None, "recap": None}
    if transcript is None:
        return notes
    with transcript.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("subtype") == "away_summary":
                notes["recap"] = entry.get("content")
                continue
            prompt = picker.read_user_text(entry)
            if prompt and not prompt.startswith(COMPACTION_PREFIX):
                notes["lastPrompt"] = prompt
    return {key: clip(value) for key, value in notes.items()}


def run_git(cwd: str, *args: str) -> str | None:
    """Run a read-only git command in cwd; None when it is not a repository."""
    result = subprocess.run(
        ["git", "-C", cwd, *args], capture_output=True, text=True, check=False
    )
    return result.stdout.strip() if result.returncode == 0 else None


def read_git_state(cwd: str) -> dict | None:
    """Return the branch and the number of uncommitted changes in cwd."""
    branch = run_git(cwd, "rev-parse", "--abbrev-ref", "HEAD")
    if branch is None:
        return None
    status = run_git(cwd, "status", "--porcelain") or ""
    return {"branch": branch, "uncommittedFiles": len(status.splitlines())}


def build_entry(record: dict, picker) -> dict:
    """Combine a live session record with its transcript notes and git state."""
    session_id = record["sessionId"]
    return {
        "sessionId": session_id,
        "name": record.get("name") or Path(record["cwd"]).name,
        "cwd": record["cwd"],
        "status": record.get("status", "unknown"),
        "git": read_git_state(record["cwd"]),
        **read_transcript_notes(find_transcript(session_id), picker),
    }


def save_snapshot(entries: list[dict]) -> Path:
    """Write the snapshot to a timestamped file and point latest.json at it."""
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    snapshot = {"savedAt": datetime.now().isoformat(timespec="seconds"), "sessions": entries}
    target = STATE_DIR / f"{datetime.now():%Y-%m-%dT%H%M%S}.json"
    target.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False))
    LATEST_SNAPSHOT.unlink(missing_ok=True)
    LATEST_SNAPSHOT.symlink_to(target.name)
    return target


def render_entry(index: int, entry: dict) -> str:
    """Format one snapshot entry as a few readable lines."""
    home = str(Path.home())
    directory = entry["cwd"].replace(home, "~", 1)
    git = entry.get("git")
    git_text = ""
    if git:
        dirty = f", {git['uncommittedFiles']} uncommitted" if git["uncommittedFiles"] else ""
        git_text = f"  [{git['branch']}{dirty}]"
    lines = [f"{index:>2}  {entry['name']}  {directory}{git_text}"]
    if entry.get("recap"):
        lines.append(f"      recap: {entry['recap']}")
    if entry.get("lastPrompt"):
        lines.append(f"      last : {entry['lastPrompt']}")
    return "\n".join(lines)


def end_of_day() -> int:
    """Snapshot live Claude sessions and warn about the ones still working."""
    picker = load_session_picker()
    entries = [build_entry(record, picker) for record in read_live_sessions()]
    if not entries:
        print("No live Claude sessions found; nothing saved.")
        return 1
    target = save_snapshot(entries)
    for index, entry in enumerate(entries, start=1):
        print(render_entry(index, entry))
    print(f"\nSaved {len(entries)} sessions to {target}")
    busy = [entry["name"] for entry in entries if entry["status"] == "busy"]
    if busy:
        print(
            "WARNING: still working (background tasks, loops and running commands "
            f"are lost when closed): {', '.join(busy)}"
        )
    print("You can close the terminals now. Run `sod` to reopen them.")
    return 0


def load_latest_snapshot() -> dict | None:
    """Read the snapshot that latest.json points at."""
    try:
        return json.loads(LATEST_SNAPSHOT.read_text())
    except (OSError, json.JSONDecodeError):
        return None


def ask_selection(entries: list[dict]) -> list[dict]:
    """Ask on the terminal which entries to reopen; Enter keeps all of them."""
    answer = input("\nNumbers to reopen (e.g. 1 3 4, Enter = all): ").split()
    if not answer:
        return entries
    chosen = {int(token) for token in answer if token.isdigit()}
    return [entry for index, entry in enumerate(entries, start=1) if index in chosen]


def resolve_login_shell() -> str:
    """Return the user's login shell from $SHELL, falling back to bash."""
    return os.environ.get("SHELL") or DEFAULT_SHELL


def build_tab_args(entry: dict, distro: str, shell: str) -> list[str]:
    """Arguments for one wt.exe tab resuming a session and keeping a shell after it."""
    # wt.exe splits subcommands on ';', so the inner one must be escaped.
    shell_command = f"claude --resume {entry['sessionId']} \\; exec {shell} -l"
    return [
        "new-tab", "--title", entry["name"], "--suppressApplicationTitle",
        "wsl.exe", "-d", distro, "--cd", entry["cwd"], "--",
        shell, "-l", "-i", "-c", shell_command,
    ]


def build_wt_command(entries: list[dict], distro: str, shell: str) -> list[str]:
    """Full wt.exe invocation opening all entries as tabs of one new window."""
    command = ["wt.exe", "-w", "new"]
    for position, entry in enumerate(entries):
        if position:
            command.append(";")
        command.extend(build_tab_args(entry, distro, shell))
    return command


def start_of_day(args: list[str]) -> int:
    """Reopen the sessions of the latest snapshot in Windows Terminal tabs."""
    snapshot = load_latest_snapshot()
    if snapshot is None:
        print(f"No snapshot found at {LATEST_SNAPSHOT}. Run `eod` first.")
        return 1
    entries = snapshot["sessions"]
    print(f"Snapshot from {snapshot['savedAt']}:\n")
    for index, entry in enumerate(entries, start=1):
        print(render_entry(index, entry))
    if "--list" in args:
        return 0

    running = {record["sessionId"] for record in read_live_sessions()}
    skipped = [entry["name"] for entry in entries if entry["sessionId"] in running]
    if skipped:
        print(f"\nAlready running, skipped: {', '.join(skipped)}")
    pending = [entry for entry in entries if entry["sessionId"] not in running]
    if "--pick" in args:
        pending = ask_selection(pending)
    if not pending:
        print("\nNothing to reopen.")
        return 0

    distro = os.environ.get("WSL_DISTRO_NAME", "Ubuntu")
    command = build_wt_command(pending, distro, resolve_login_shell())
    if "--dry-run" in args:
        print("\n" + " ".join(f"'{part}'" for part in command))
        return 0
    subprocess.run(command, check=True)
    print(f"\nOpened {len(pending)} tabs in a new Windows Terminal window.")
    return 0


def main() -> int:
    invoked_as = Path(sys.argv[0]).name
    if invoked_as == "eod":
        return end_of_day()
    if invoked_as == "sod":
        return start_of_day(sys.argv[1:])
    print("Run through the `eod` or `sod` symlinks.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
