#!/usr/bin/env python3
"""
Export Claude Code and Codex CLI dialog sessions to structured markdown.

Usage:
    python3 export_dialogs.py [--output DIR] [--source claude|codex|all]
                              [--all] [--limit N]

Checked with Python 3.9 and 3.13. Sessions are found under the home folder: ~/.claude/projects/*/<id>.jsonl
and the threads of ~/.codex/state_5.sqlite. A session without dialog text is skipped and does not count
towards --limit.

A file in the output folder is replaced or removed only when it is the export's own: `_meta_sessions.json`
records the SHA-256 of each file written, and a file that still has it is replaced when its session is
exported again, or removed when the new export has another name (a Codex thread updated on a later day).
Anything else found under the name of a new export is kept as <name>.edited.md: a file changed since its
export, a symbolic link, a file no entry accounts for. A changed file under an earlier name stays where
it is. An entry written before digests were recorded is settled once, by the first run of this version:
it takes the digest of its file as it stands when that file is a plain file no newer than
`_meta_sessions.json`. Any other such entry (a file changed after the last export run, a file that is
not there, a link) is marked `changed` for good, and what stands at its name is kept when its session is
exported again, however many runs later. A file of such an entry under an earlier name is kept as well.
A change made before a later export run of the version without digests cannot be told from the export.
Each file is written under a temporary name and renamed, so a failed write leaves the earlier one whole.
Half of a surrogate pair in a session's text, an emoji cut in two, is written as U+FFFD.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sqlite3
import sys
import tempfile
import unicodedata

# ---------------------------------------------------------------------------
# Transliteration & slugify (Ukrainian/Cyrillic aware)
# ---------------------------------------------------------------------------

CYR_MAP = {
    "а": "a", "б": "b", "в": "v", "г": "h", "ґ": "g", "д": "d",
    "е": "e", "є": "ye", "ж": "zh", "з": "z", "и": "y", "і": "i",
    "ї": "yi", "й": "y", "к": "k", "л": "l", "м": "m", "н": "n",
    "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh",
    "щ": "shch", "ь": "", "ю": "yu", "я": "ya", "ы": "y",
    "э": "e", "ъ": "",
}


def translit(text: str) -> str:
    out = []
    for ch in text.lower():
        out.append(CYR_MAP.get(ch, ch))
    return "".join(out)


def slugify(text: str, max_words: int = 4, max_len: int = 32) -> str:
    raw = translit(text or "")
    raw = unicodedata.normalize("NFKD", raw)
    raw = "".join(ch for ch in raw if not unicodedata.combining(ch))
    words = re.findall(r"[a-z0-9]+", raw)
    if not words:
        return "session"
    short = "-".join(words[:max_words]).strip("-")
    if len(short) > max_len:
        short = short[:max_len].rstrip("-")
    return short or "session"


# ---------------------------------------------------------------------------
# Incremental metadata (atomic writes)
# ---------------------------------------------------------------------------

def load_meta(meta_path: pathlib.Path) -> dict:
    """The entries of the metadata file. Anything that is not an entry is left out, so its session counts
    as not exported yet and what stands at its name is kept when it is exported again."""
    try:  # a file that is not there, cannot be reached or does not parse: no entries
        data = json.loads(meta_path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            return {k: v for k, v in data.items() if isinstance(v, dict)}
    except Exception:
        pass
    return {}


def _stored(meta: dict, session_id: str, key: str) -> float:
    """The number an earlier export recorded under `key` for this session, 0 when there is none."""
    value = meta.get(session_id, {}).get(key, 0)
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else 0


def save_meta(meta_path: pathlib.Path, data: dict) -> None:
    """Write the metadata under a name of its own and rename it, so nothing that stands in the folder,
    a link included, is written through."""
    try:
        text = json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
    except UnicodeEncodeError:  # half of a surrogate pair in a value: keep it as the escape it came as
        text = json.dumps(data, indent=2).encode("ascii")
    fd, tmp = tempfile.mkstemp(dir=meta_path.parent, prefix=".meta-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(text)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o666 & ~mask)
        os.replace(tmp, meta_path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def _as_exported(path: pathlib.Path, entry: dict | None) -> bool:
    """True when the file is byte for byte what the export recorded in `entry` wrote."""
    want = (entry or {}).get("sha256")
    try:
        return (isinstance(want, str) and not path.is_symlink() and path.is_file()
                and hashlib.sha256(path.read_bytes()).hexdigest() == want)
    except OSError:
        return False


def _plain_name(name) -> bool:
    return (isinstance(name, str) and bool(name) and "\x00" not in name and pathlib.Path(name).name == name
            and name.endswith(".md"))


def adopt(output_dir: pathlib.Path, meta_path: pathlib.Path, meta: dict) -> None:
    """settle() and write the outcome down at once, so that a run that ends early does not lose it."""
    if settle(output_dir, meta_path, meta):
        save_meta(meta_path, meta)


def settle(output_dir: pathlib.Path, meta_path: pathlib.Path, meta: dict) -> bool:
    """Settle, once, each entry written before digests were recorded. Its file as it stands gives the
    digest, marked `adopted`, when it is a plain file no newer than the metadata, so that a later change is
    seen. Any other entry is marked `changed` and never takes a digest this way: its file was changed after
    the last export run, or is not there now, or is a link, or the entry has a digest that is no text.
    What stands at its name later is then kept.
    Returns whether an entry was settled."""
    try:
        last_run = meta_path.stat().st_mtime
    except OSError:
        return False
    settled = False
    for entry in meta.values():
        if not isinstance(entry, dict) or isinstance(entry.get("sha256"), str) or entry.get("changed"):
            continue
        try:
            path = output_dir / entry["filename"] if _plain_name(entry.get("filename")) else None
            if "sha256" in entry:  # a digest was recorded and is not one now: not an entry from before digests
                raise OSError("a digest that is no digest")
            if path is None or path.is_symlink() or not path.is_file() or path.stat().st_mtime > last_run:
                raise OSError("not a file to take a digest from")
            entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            entry["adopted"] = True
        except OSError:
            entry.pop("sha256", None)
            entry["changed"] = True
        settled = True
    return settled


def drop_previous(output_dir: pathlib.Path, entry: dict | None, filename: str, session_id: str) -> str | None:
    """Remove the file an earlier export of this session wrote under another name. It goes only when it is
    still what that export wrote. Returns a note when the file holds this session and was kept: changed
    since its export, or exported before digests were recorded. A file another session took over is left
    alone without a note."""
    old = (entry or {}).get("filename")
    if not _plain_name(old) or old == filename:
        return None
    try:
        path = output_dir / old
        if path.is_symlink():
            return f"kept {old}: it is a symbolic link"
        with path.open(encoding="utf-8", errors="replace") as f:
            head = f.read(2000)
        if f"| Session ID | `{session_id}` |" not in head:
            return None
        recorded = isinstance((entry or {}).get("sha256"), str) and not (entry or {}).get("adopted")
        if recorded and _as_exported(path, entry):
            path.unlink()
            return None
    except OSError:
        return None
    if recorded:
        return f"kept {old}: it was changed after its export"
    return f"kept {old}: exported before changes were tracked"


def _move_aside(path: pathlib.Path) -> pathlib.Path:
    """Give what stands at `path` a second name next to it, <stem>.edited.md or <stem>.edited-N.md, one that
    nothing has. Returns (that name, whether the first name is gone): a plain file keeps its first name
    too, as a second link, until the caller replaces it; where links cannot be made it is renamed."""
    n = 0
    while True:
        n += 1
        aside = path.with_name(f"{path.stem}.edited{'' if n == 1 else f'-{n}'}.md")
        if os.path.lexists(aside):
            continue
        if not path.is_symlink():
            try:
                os.link(path, aside)  # refuses a name that was taken in the meantime
                return aside, False
            except FileExistsError:
                continue
            except OSError:
                pass  # no hard links here: rename instead
        if os.path.lexists(aside):
            continue
        os.rename(path, aside)
        return aside, True


def write_export(output_dir: pathlib.Path, entry: dict | None, filename: str, session_id: str,
                 text: str) -> tuple[str, list[str]]:
    """Write one session's file. Returns (its SHA-256, notes about files that were kept)."""
    notes = []
    out_path = output_dir / filename
    # Half of a surrogate pair, as in an emoji cut in two by a length limit, is no character: U+FFFD stands in.
    data = re.sub("[\ud800-\udfff]", "\ufffd", text).encode("utf-8")
    own = (entry or {}).get("filename") == filename and _as_exported(out_path, entry)
    if not own and not out_path.is_symlink() and out_path.is_dir():  # a link is moved aside, not followed
        raise IsADirectoryError(f"{out_path} is a folder")
    fd, tmp = tempfile.mkstemp(dir=output_dir, prefix=".export-", suffix=".tmp")
    aside, gone = None, False
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        mask = os.umask(0)
        os.umask(mask)
        os.chmod(tmp, 0o666 & ~mask)
        if os.path.lexists(out_path) and not own:  # only now, with the new export whole on disk
            aside, gone = _move_aside(out_path)
        os.replace(tmp, out_path)  # in one step, and in place of a link, not through it
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        if gone and not os.path.lexists(out_path):
            os.rename(aside, out_path)  # the kept file goes back under its own name
        raise
    if aside is not None:
        notes.append(f"kept what was at {filename} as {aside.name}")
    note = drop_previous(output_dir, entry, filename, session_id)
    if note:
        notes.append(note)
    return hashlib.sha256(data).hexdigest(), notes


# ---------------------------------------------------------------------------
# Timestamp utilities
# ---------------------------------------------------------------------------

def _parse_ts(raw) -> dt.datetime | None:
    """Parse ISO string or numeric epoch into datetime."""
    if not raw:
        return None
    if isinstance(raw, (int, float)):
        return dt.datetime.fromtimestamp(raw)
    try:
        return dt.datetime.fromisoformat(str(raw).replace("Z", "+00:00")).astimezone()
    except Exception:
        return None


def fmt_ts(raw) -> str:
    d = _parse_ts(raw)
    return d.strftime("%Y-%m-%d %H:%M:%S") if d else ""


def date_token(raw) -> str:
    d = _parse_ts(raw)
    return (d or dt.datetime.now()).strftime("%Y%m%d")


# ---------------------------------------------------------------------------
# Markdown builder
# ---------------------------------------------------------------------------

def make_markdown(session: dict, source: str) -> str:
    title = session["title"]
    session_id = session["session_id"]
    turns = session["turns"]
    lines = [
        f"# {title}",
        "",
        "| Field | Value |",
        "|-------|-------|",
        f"| Session ID | `{session_id}` |",
        f"| Source | {source} |",
        f"| Project | `{session['cwd']}` |",
        f"| Model | `{session['model']}` |",
        f"| Branch | `{session['branch']}` |",
        f"| Created | `{session['created']}` |",
        f"| Updated | `{session['updated']}` |",
        "",
        "---",
        "",
    ]

    if not turns:
        lines.append("_No dialog text found._")
        lines.append("")
    else:
        for idx, turn in enumerate(turns, 1):
            lines.append(f"## {idx:02d}. {turn['role']}")
            lines.append("")
            lines.append(turn["text"])
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


# ---------------------------------------------------------------------------
# File naming
# ---------------------------------------------------------------------------

def make_filename(date_token: str, title: str, session_id: str) -> str:
    slug = slugify(title, max_words=4, max_len=32)
    # Use 12 hex chars (without hyphens) to avoid collision on timestamp-prefix ULIDs
    short_id = session_id.replace("-", "")[:12]
    return f"{date_token}_{slug}_{short_id}.md"


# ---------------------------------------------------------------------------
# Claude Code parser
# ---------------------------------------------------------------------------

_SKIP_PREFIXES = (
    "<ide_opened_file>",
    "<function_calls>",
    "<system",
    "<local-command-caveat>",
    "<local-command-stdout>",
    "<local-command-stderr>",
    "<task-notification>",
    "<bash-",
    "[Request interrupted",
    "This session is being continued from a previous conversation",
    "<command-name>",
    "<command-message>",
    "<command-args>",
    "```",
)


def _extract_text_from_content(content) -> str:
    """Extract text from assistant message content array."""
    parts = []
    for block in (content if isinstance(content, list) else []):
        if isinstance(block, dict) and block.get("type") == "text":
            text = (block.get("text") or "").strip()
            if text:
                parts.append(text)
    return "\n\n".join(parts)


def parse_claude_session(jsonl_path: pathlib.Path) -> dict | None:
    """
    Parse a Claude Code JSONL session file.
    Returns dict with keys: session_id, title, cwd, model, branch,
    created, updated, turns. Returns None if no usable content.
    """
    session_id = jsonl_path.stem
    turns = []
    title = None
    cwd = ""
    model = ""
    branch = ""
    first_ts = ""
    last_ts = ""

    try:
        with open(jsonl_path, encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except Exception:
                    continue

                # Grab metadata from any entry
                if not cwd and obj.get("cwd"):
                    cwd = obj["cwd"]
                if not branch and obj.get("gitBranch"):
                    branch = obj["gitBranch"]

                ts = obj.get("timestamp", "")
                if ts:
                    if not first_ts:
                        first_ts = ts
                    last_ts = ts

                msg = obj.get("message", {})
                if not isinstance(msg, dict):
                    continue

                role = msg.get("role")
                content = msg.get("content")

                # User turn
                if obj.get("type") == "user" and role == "user":
                    if obj.get("isMeta"):
                        continue  # written by the client, such as the body of a loaded skill
                    if isinstance(content, list):
                        # Typed text arrives as a list of text blocks, with an image block next to a
                        # pasted image. A list of tool results has no text block and is skipped.
                        # A block the client put there (an opened file, a reminder) goes; what was
                        # typed next to it stays.
                        content = "\n\n".join(
                            b["text"] for b in content
                            if isinstance(b, dict) and b.get("type") == "text" and isinstance(b.get("text"), str)
                            and not any(b["text"].lstrip().startswith(p) for p in _SKIP_PREFIXES))
                    if not isinstance(content, str):
                        continue
                    text = content.strip() if content else ""
                    if not text:
                        continue
                    # Skip system/IDE injected messages
                    if any(text.startswith(p) for p in _SKIP_PREFIXES):
                        continue
                    if title is None:
                        title = text[:60].replace("\n", " ")
                    turns.append({"role": "user", "text": text})

                # Assistant turn
                elif role == "assistant":
                    if not model and isinstance(msg.get("model"), str):
                        model = msg["model"]
                    text = _extract_text_from_content(content)
                    if text:
                        turns.append({"role": "assistant", "text": text})

    except Exception as e:
        print(f"  WARNING: error reading {jsonl_path}: {e}", file=sys.stderr)
        return None

    if not turns:
        return None

    return {
        "session_id": session_id,
        "title": title or "Untitled",
        "cwd": cwd,
        "model": model or "claude",
        "branch": branch or "",
        "created": fmt_ts(first_ts),
        "updated": fmt_ts(last_ts),
        "date_token": date_token(first_ts),
        "turns": turns,
    }


def export_claude(
    output_dir: pathlib.Path,
    force_all: bool = False,
    limit: int | None = None,
) -> int:
    """Export Claude Code sessions. Returns count of new exports."""
    projects_root = pathlib.Path.home() / ".claude" / "projects"
    meta_path = output_dir / "_meta_sessions.json"
    meta = load_meta(meta_path)
    adopt(output_dir, meta_path, meta)

    # glob("*/*.jsonl") matches exactly one level deep — avoids tool-results/, subagents/, etc.
    file_mtimes = []
    for p in projects_root.glob("*/*.jsonl"):
        try:
            file_mtimes.append((p, p.stat().st_mtime))
        except OSError as e:  # a link whose target is gone, a file that went away meanwhile
            print(f"  WARNING: skipped {p}: {e.strerror or e}", file=sys.stderr)
    file_mtimes.sort(key=lambda x: x[1], reverse=True)

    exported = 0
    eligible = []

    for jsonl_path, mtime in file_mtimes:
        session_id = jsonl_path.stem
        # Skip non-UUID filenames
        if not re.match(r"^[0-9a-f\-]{36}$", session_id):
            continue

        stored_mtime = _stored(meta, session_id, "last_exported_mtime")

        if not force_all and mtime <= stored_mtime:
            continue

        eligible.append((jsonl_path, mtime))

    try:
        for jsonl_path, mtime in eligible:
            if limit is not None and exported >= limit:
                break
            session_id = jsonl_path.stem
            print(f"  [claude] parsing {session_id[:8]}…", end=" ", flush=True)

            session = parse_claude_session(jsonl_path)
            if session is None:
                print("skip (no content)")
                continue

            filename = make_filename(session["date_token"], session["title"], session_id)
            sha256, notes = write_export(output_dir, meta.get(session_id), filename, session_id,
                                         make_markdown(session, "Claude Code"))

            meta[session_id] = {
                "last_exported_mtime": mtime,
                "filename": filename,
                "sha256": sha256,
            }
            exported += 1
            print(f"→ {filename}")
            for note in notes:
                print(f"      {note}")
    finally:
        save_meta(meta_path, meta)  # also after a failed write: what was exported is on record
    return exported


# ---------------------------------------------------------------------------
# Codex CLI parser
# ---------------------------------------------------------------------------

_CODEX_SKIP_PREFIXES = (
    "<environment_context>",
    "<sandbox_mode>",
    "<function_calls>",
    "# AGENTS.md instructions",
    "<AGENTS.md>",
    "<system_prompt>",
)

_IDE_CONTEXT_MARKER = "# Context from my IDE setup:"
_USER_REQUEST_MARKER = "## My request for Codex:"


def _extract_codex_user_text(text: str) -> str | None:
    """
    Extract real user request from a Codex input_text block.

    VSCode extension wraps the user request in IDE context like:
      # Context from my IDE setup:
      ...IDE context...
      ## My request for Codex:
      <actual user request>

    CLI sessions produce plain text with no wrapper.
    """
    stripped = text.strip()

    # Skip known injection prefixes
    if any(stripped.startswith(p) for p in _CODEX_SKIP_PREFIXES):
        return None

    # IDE context block — extract user request if present
    if stripped.startswith(_IDE_CONTEXT_MARKER):
        marker_idx = stripped.find(_USER_REQUEST_MARKER)
        if marker_idx == -1:
            return None  # Pure IDE context, no user request
        user_text = stripped[marker_idx + len(_USER_REQUEST_MARKER):].strip()
        return user_text if user_text else None

    # Plain user message (CLI sessions)
    return stripped if stripped else None


def parse_codex_session(rollout_path: str, thread_row: dict) -> dict | None:
    """Parse a Codex JSONL session file. Returns dict or None."""
    turns = []

    try:
        with open(rollout_path, encoding="utf-8", errors="replace") as fh:
            for raw in fh:
                raw = raw.strip()
                if not raw:
                    continue
                try:
                    obj = json.loads(raw)
                except Exception:
                    continue

                if obj.get("type") != "response_item":
                    continue

                payload = obj.get("payload", {})
                if payload.get("type") != "message":
                    continue

                role = payload.get("role")
                content = payload.get("content", [])

                if role == "user":
                    parts = []
                    for item in content:
                        if item.get("type") != "input_text":
                            continue
                        raw_text = item.get("text") or ""
                        extracted = _extract_codex_user_text(raw_text)
                        if extracted:
                            parts.append(extracted)
                    if parts:
                        turns.append({"role": "user", "text": "\n\n".join(parts)})

                elif role == "assistant":
                    parts = []
                    for item in content:
                        if item.get("type") != "output_text":
                            continue
                        text = (item.get("text") or "").strip()
                        if text:
                            parts.append(text)
                    if parts:
                        turns.append({"role": "assistant", "text": "\n\n".join(parts)})

    except Exception as e:
        print(f"  WARNING: error reading {rollout_path}: {e}", file=sys.stderr)
        return None

    if not turns:
        return None

    raw_title = (thread_row.get("title") or "").strip()
    title = raw_title[:80].replace("\n", " ") if raw_title else "Untitled"

    return {
        "session_id": thread_row["id"],
        "title": title,
        "cwd": thread_row.get("cwd") or "",
        "model": thread_row.get("model") or thread_row.get("model_provider") or "codex",
        "branch": thread_row.get("git_branch") or "",
        "created": fmt_ts(thread_row.get("created_at")),
        "updated": fmt_ts(thread_row.get("updated_at")),
        "date_token": date_token(thread_row.get("updated_at")),
        "turns": turns,
    }


def export_codex(
    output_dir: pathlib.Path,
    force_all: bool = False,
    limit: int | None = None,
) -> int:
    """Export Codex CLI sessions. Returns count of new exports."""
    meta_path = output_dir / "_meta_sessions.json"
    meta = load_meta(meta_path)
    adopt(output_dir, meta_path, meta)  # before anything that can end the run early

    db_path = pathlib.Path.home() / ".codex" / "state_5.sqlite"
    if not db_path.exists():
        print(f"  WARNING: Codex DB not found at {db_path}", file=sys.stderr)
        return 0

    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT id, title, rollout_path, updated_at, created_at, cwd, model,"
            " model_provider, git_branch FROM threads ORDER BY updated_at DESC"
        ).fetchall()
        conn.close()
    except Exception as e:
        print(f"  ERROR: cannot open Codex DB: {e}", file=sys.stderr)
        return 0

    exported = 0
    eligible = []

    for row in rows:
        row = dict(row)
        session_id = row["id"]
        updated_at = row.get("updated_at", 0)
        stored_updated = _stored(meta, session_id, "last_updated_at")

        if not force_all and updated_at <= stored_updated:
            continue

        eligible.append(row)

    try:
        for row in eligible:
            if limit is not None and exported >= limit:
                break
            session_id = row["id"]
            rollout_path = row.get("rollout_path", "")

            print(f"  [codex] parsing {session_id[:8]}…", end=" ", flush=True)

            if not rollout_path or not os.path.exists(rollout_path):
                print(f"skip (rollout_path not found: {rollout_path})")
                continue

            session = parse_codex_session(rollout_path, row)
            if session is None:
                print("skip (no content)")
                continue

            filename = make_filename(session["date_token"], session["title"], session_id)
            sha256, notes = write_export(output_dir, meta.get(session_id), filename, session_id,
                                         make_markdown(session, "Codex CLI"))

            meta[session_id] = {
                "last_updated_at": row.get("updated_at", 0),
                "filename": filename,
                "sha256": sha256,
            }
            exported += 1
            print(f"→ {filename}")
            for note in notes:
                print(f"      {note}")
    finally:
        save_meta(meta_path, meta)  # also after a failed write: what was exported is on record
    return exported


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> int:
    parser = argparse.ArgumentParser(
        description="Export Claude Code and Codex CLI sessions to markdown."
    )
    parser.add_argument(
        "--output",
        default=os.path.expanduser("~/Documents/ai-dialogs"),
        help="Output directory (default: ~/Documents/ai-dialogs)",
    )
    parser.add_argument(
        "--source",
        choices=["claude", "codex", "all"],
        default="all",
        help="Which source to export (default: all)",
    )
    parser.add_argument(
        "--all",
        dest="force_all",
        action="store_true",
        help="Force re-export all sessions (ignore incremental watermarks)",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Export only the N most recent sessions per source that have dialog text",
    )
    args = parser.parse_args()

    output_root = pathlib.Path(args.output).expanduser().resolve()
    claude_dir = output_root / "claude"
    codex_dir = output_root / "codex"

    claude_count = 0
    codex_count = 0

    if args.source in ("claude", "all"):
        claude_dir.mkdir(parents=True, exist_ok=True)
        print("Exporting Claude Code sessions…")
        claude_count = export_claude(claude_dir, force_all=args.force_all, limit=args.limit)

    if args.source in ("codex", "all"):
        codex_dir.mkdir(parents=True, exist_ok=True)
        print("Exporting Codex CLI sessions…")
        codex_count = export_codex(codex_dir, force_all=args.force_all, limit=args.limit)

    total = claude_count + codex_count
    parts = []
    if args.source in ("claude", "all"):
        parts.append(f"{claude_count} Claude")
    if args.source in ("codex", "all"):
        parts.append(f"{codex_count} Codex")
    print(f"\nExported {' + '.join(parts)} = {total} sessions → {output_root}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
