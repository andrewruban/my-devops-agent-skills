#!/usr/bin/env python3
"""Checks export_dialogs.py and analyze_dialogs.py of export-dialogs against invented sessions.

Usage: python3 -I skills/export-dialogs/evals/check_export_dialogs.py
Builds a throwaway home folder with invented Claude Code session files (~/.claude/projects/<project>/<id>.jsonl)
and an invented Codex state database with its rollout files (~/.codex/state_5.sqlite), runs both scripts with
HOME pointing there and TZ=UTC, and removes the folder. The scripts find everything through the home folder,
so the real one is never read. Needs python3, runs offline.
Exit 0 when every case passes, 1 otherwise.
"""
import calendar
import json
import os
import pathlib
import re
import sqlite3
import subprocess
import sys
import tempfile
import time

ASSETS = pathlib.Path(__file__).resolve().parent.parent / "assets"
EXPORT, ANALYZE = ASSETS / "export_dialogs.py", ASSETS / "analyze_dialogs.py"
T0 = 1_780_000_000  # base for the modification times of the Claude Code session files
C1, C2, C3, C4 = ("11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222",
                  "33333333-3333-4333-8333-333333333333", "44444444-4444-4444-8444-444444444444")
NESTED = "55555555-5555-4555-8555-555555555555"
X1, X2, X3, X4 = ("0f1e2d3c-4b5a-4c6d-8e7f-000000000001", "c1c2c3c4-c5c6-4c7c-8c9c-000000000002",
                  "a1b2c3d4-e5f6-4a7b-8c9d-000000000003", "d1d2d3d4-d5d6-4d7d-8d9d-000000000004")
C1_MD = "20260309_why-does-the-service_111111111111.md"
C2_MD = "20260407_perevir-terraform-plan-dlya_222222222222.md"
C4_MD = "20260320_you-are-a-senior_444444444444.md"
X1_MD = "20260407_second-topic-rotate-the_0f1e2d3c4b5a.md"
X3_MD = "20260402_why-does-the-cache_a1b2c3d4e5f6.md"
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {str(detail)[-600:]}" if detail and not ok else ""))
    if not ok:
        failures.append(name.split()[0])


def write_jsonl(path, rows, mtime=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join((r if isinstance(r, str) else json.dumps(r, ensure_ascii=False)) + "\n" for r in rows),
                    encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def c_user(content, ts, cwd="/home/user/src/service-a", branch="main"):
    return {"type": "user", "timestamp": ts, "cwd": cwd, "gitBranch": branch,
            "message": {"role": "user", "content": content}}


def c_asst(blocks, ts, model="model-x-1"):
    return {"type": "assistant", "timestamp": ts, "message": {"role": "assistant", "model": model, "content": blocks}}


def x_msg(role, *texts):
    kind = "input_text" if role == "user" else "output_text"
    return {"type": "response_item",
            "payload": {"type": "message", "role": role, "content": [{"type": kind, "text": t} for t in texts]}}


def epoch(*ymdhm):
    return calendar.timegm(ymdhm + (0,))


def build_home(home):
    """Four Claude Code sessions (one without dialog text), two files that are not sessions, four Codex threads."""
    proj_a = home / ".claude" / "projects" / "-home-user-src-service-a"
    proj_b = home / ".claude" / "projects" / "-home-user-src-service-b"
    tool_result = [{"type": "tool_result", "tool_use_id": "t1", "content": "TOOL-RESULT-TEXT"}]
    write_jsonl(proj_a / f"{C1}.jsonl", [
        {"type": "summary", "summary": "probe restarts", "leafUuid": "x"},
        c_user("Why does the service-a deployment restart after the helm upgrade?", "2026-03-09T10:00:00.000Z",
               branch="PROJ-1234-probe"),
        c_asst([{"type": "thinking", "thinking": "SECRET-THOUGHT about probes"},
                {"type": "text", "text": "The liveness probe fails while the pod warms up."},
                {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "TOOL-CALL describe"}}],
               "2026-03-09T10:00:20.000Z"),
        c_user(tool_result, "2026-03-09T10:00:25.000Z"),
        "{not json",
        c_user("<command-name>/clear</command-name>", "2026-03-09T10:01:00.000Z"),
        c_user("<local-command-stdout>LOCAL-STDOUT</local-command-stdout>", "2026-03-09T10:01:01.000Z"),
        c_user("Which value should initialDelaySeconds have?", "2026-03-09T10:05:00.000Z"),
        c_asst([{"type": "text", "text": "Set it to 30 seconds."}], "2026-03-09T10:05:30.000Z"),
        # The same kinds of record as a list of blocks, which is how the client writes typed text.
        c_user([{"type": "text", "text": "And the readiness probe, typed as a list of blocks?"}],
               "2026-03-09T10:06:00.000Z"),
        c_user([{"type": "text", "text": "[Image #1] What does this dashboard of service-a show?"},
                {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "IMAGE-DATA"}}],
               "2026-03-09T10:06:30.000Z"),
        dict(c_user([{"type": "text", "text": "SKILL-BODY-TEXT of a loaded skill"}], "2026-03-09T10:06:40.000Z"),
             isMeta=True),
        dict(c_user("CLIENT-NOTE as plain text", "2026-03-09T10:06:41.000Z"), isMeta=True),
        c_user([{"type": "text", "text": "<ide_opened_file>IDE-FILE</ide_opened_file>"}], "2026-03-09T10:06:45.000Z"),
        c_user([{"type": "text", "text": "<ide_opened_file>IDE-FILE-2</ide_opened_file>"},
                {"type": "text", "text": "Typed after the file the editor had open."}], "2026-03-09T10:06:46.000Z"),
        c_user([{"type": "text", "text": "[Request interrupted by user]"}], "2026-03-09T10:06:47.000Z"),
        c_user("This session is being continued from a previous conversation. SUMMARY-TEXT",
               "2026-03-09T10:06:48.000Z"),
        c_user("<task-notification>TASK-NOTE</task-notification>", "2026-03-09T10:06:50.000Z"),
        c_user("<bash-input>BASH-INPUT</bash-input>", "2026-03-09T10:06:55.000Z"),
    ], T0 + 100)
    write_jsonl(proj_b / f"{C2}.jsonl", [
        c_user("Перевір terraform план для example.com", "2026-04-07T23:30:00.000Z", cwd="/home/user/src/service-b"),
        c_asst([{"type": "text", "text": "План створює один запис DNS і нічого не видаляє."}],
               "2026-04-07T23:31:00.000Z", model="model-x-2"),
    ], T0 + 200)
    write_jsonl(proj_a / f"{C3}.jsonl", [  # the newest file, and it holds no dialog text
        c_asst([{"type": "tool_use", "id": "t1", "name": "Bash", "input": {"command": "ls"}}],
               "2026-04-08T09:00:00.000Z"),
        c_user(tool_result, "2026-04-08T09:00:05.000Z"),
    ], T0 + 300)
    write_jsonl(proj_a / f"{C4}.jsonl", [
        c_user("You are a senior SRE. Review the runbook for service-a.", "2026-03-20T08:00:00.000Z"),
        c_asst([{"type": "text", "text": "The rollback step lacks a verification."}], "2026-03-20T08:01:00.000Z"),
    ], T0 + 50)
    write_jsonl(proj_a / "agent-notes.jsonl", [c_user("NON-UUID-FILE", "2026-03-01T08:00:00.000Z")], T0 + 20)
    write_jsonl(proj_a / C1 / "subagents" / f"{NESTED}.jsonl", [c_user("NESTED-FILE", "2026-03-01T08:00:00.000Z")],
                T0 + 20)

    sessions = home / ".codex" / "sessions" / "2026" / "04"
    write_jsonl(sessions / "rollout-x1.jsonl", [
        {"type": "session_meta", "payload": {"id": X1}},
        x_msg("user", "<environment_context>\n<cwd>/home/user/src/service-a</cwd>\n</environment_context>"),
        x_msg("user", "# AGENTS.md instructions for /home/user/src/service-a\nAGENTS-INJECTED"),
        x_msg("user", "# Context from my IDE setup:\n\n## Open tabs:\n- IDE-TAB-values.yaml\n\n"
                      "## My request for Codex:\nRotate the certificate of example.com before it expires."),
        {"type": "response_item", "payload": {"type": "reasoning",
                                               "summary": [{"type": "summary_text", "text": "CODEX-REASONING"}]}},
        {"type": "response_item", "payload": {"type": "function_call", "name": "shell",
                                               "arguments": "{\"command\": \"CODEX-TOOL-CALL\"}"}},
        "{broken",
        {"type": "event_msg", "payload": {"type": "agent_message", "message": "EVENT-MESSAGE"}},
        x_msg("assistant", "The certificate is renewed by cert-manager; the secret updates on its own."),
        x_msg("user", "And the ingress?"),
        x_msg("assistant", "The ingress reads the new secret without a restart."),
    ])
    write_jsonl(sessions / "rollout-x3.jsonl", [
        x_msg("user", "Why does the cache of service-a miss after a deploy?"),
        x_msg("assistant", "The key includes the build id, so every deploy starts cold on all nodes."),
    ])
    write_jsonl(sessions / "rollout-x4.jsonl", [
        {"type": "response_item", "payload": {"type": "reasoning",
                                               "summary": [{"type": "summary_text", "text": "CODEX-REASONING"}]}},
    ])
    db = home / ".codex" / "state_5.sqlite"
    conn = sqlite3.connect(str(db))
    conn.execute("CREATE TABLE threads (id TEXT PRIMARY KEY, rollout_path TEXT, created_at INTEGER, "
                 "updated_at INTEGER, model_provider TEXT, cwd TEXT, title TEXT, git_branch TEXT, model TEXT)")
    cwd = "/home/user/src/service-a"
    conn.executemany("INSERT INTO threads VALUES (?,?,?,?,?,?,?,?,?)", [
        (X1, str(sessions / "rollout-x1.jsonl"), epoch(2026, 4, 7, 11, 0), epoch(2026, 4, 7, 12, 0), "provider-y",
         cwd, "Second topic: rotate the example.com certificate", "PROJ-1234-cert", "model-y-1"),
        # the most recently updated thread, and its rollout file is gone
        (X2, str(sessions / "rollout-gone.jsonl"), epoch(2026, 4, 8, 9, 0), epoch(2026, 4, 8, 10, 0), "provider-y",
         cwd, "MISSING-ROLLOUT", None, "model-y-1"),
        (X3, str(sessions / "rollout-x3.jsonl"), epoch(2026, 4, 2, 9, 0), epoch(2026, 4, 2, 9, 30), "provider-y",
         cwd, "Why does the cache of service-a miss?", None, None),
        (X4, str(sessions / "rollout-x4.jsonl"), epoch(2026, 4, 1, 9, 0), epoch(2026, 4, 1, 9, 30), "provider-y",
         cwd, "NO-DIALOG-TEXT", None, "model-y-1"),
    ])
    conn.commit()
    conn.close()
    return proj_a, db, sessions


def md_names(folder):
    return sorted(p.name for p in folder.glob("*.md")) if folder.is_dir() else []


def read(path):
    try:
        return path.read_text(encoding="utf-8")
    except OSError:
        return ""


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def last_line(r):
    lines = r.stdout.strip().splitlines()
    return lines[-1] if lines else ""


with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()

    def run(script, home, *args):
        env = {"HOME": str(home), "TZ": "UTC", "PATH": os.environ.get("PATH", "")}
        return subprocess.run([sys.executable, "-I", str(script), *map(str, args)], env=env, capture_output=True,
                              text=True, encoding="utf-8", timeout=120)

    # --- a home folder without sessions ------------------------------------------------------------------
    empty = tmp / "empty-home"
    empty.mkdir()
    r = run(EXPORT, empty, "--help")
    r2 = run(ANALYZE, empty, "--help")
    check("S1 both scripts start under this python3",
          r.returncode == 0 and r2.returncode == 0 and "--limit" in r.stdout and "--input" in r2.stdout,
          r.stderr + r2.stderr)
    r = run(EXPORT, empty)
    out = empty / "Documents" / "ai-dialogs"
    check("S2 a home folder without sessions: exit 0, a summary line with zeros and no Markdown",
          r.returncode == 0 and last_line(r) == f"Exported 0 Claude + 0 Codex = 0 sessions → {out}"
          and not list(out.rglob("*.md")), r.stdout + r.stderr)
    check("S3 a missing Codex database is a warning on stderr", "Codex DB not found" in r.stderr, r.stderr)
    r = run(ANALYZE, empty)
    reports = sorted((out / "reports").glob("*.md"))
    check("S4 the analysis of an empty export: exit 0 and a report that says no sessions were found",
          r.returncode == 0 and "Found 0 exported dialog files." in r.stdout and len(reports) == 1
          and "No sessions found." in read(reports[0]), r.stdout + r.stderr)

    # --- the export, with defaults ------------------------------------------------------------------------
    home = tmp / "home"
    proj_a, db, sessions = build_home(home)
    out = home / "Documents" / "ai-dialogs"
    r = run(EXPORT, home)
    first = r
    check("E1 the default output folder is ~/Documents/ai-dialogs, and the summary line counts both sources",
          r.returncode == 0 and last_line(r) == f"Exported 3 Claude + 2 Codex = 5 sessions → {out}",
          r.stdout + r.stderr)
    check("E2 nothing on stderr when every source is there", r.stderr == "", r.stderr)
    check("E3 Claude Code files are named <date of the first entry>_<slug of the first request>_<12 hex of the id>",
          md_names(out / "claude") == sorted([C1_MD, C2_MD, C4_MD]), md_names(out / "claude"))
    check("E4 Codex files are named <date of the last update>_<slug of the title>_<12 hex of the id>",
          md_names(out / "codex") == sorted([X1_MD, X3_MD]), md_names(out / "codex"))
    c1 = read(out / "claude" / C1_MD)
    check("E5 the head of a Claude Code file: title, session id, source, project, model, branch and both times",
          c1.startswith("# Why does the service-a deployment restart after the helm upg\n")
          and all(row in c1 for row in (f"| Session ID | `{C1}` |", "| Source | Claude Code |",
                                        "| Project | `/home/user/src/service-a` |", "| Model | `model-x-1` |",
                                        "| Branch | `PROJ-1234-probe` |", "| Created | `2026-03-09 10:00:00` |",
                                        "| Updated | `2026-03-09 10:06:55` |")), c1[:700])
    heads = re.findall(r"^## (\d+\. \w+)$", c1, re.M)
    check("E6 user and assistant turns are numbered in order, each with its text",
          heads == ["01. user", "02. assistant", "03. user", "04. assistant", "05. user", "06. user", "07. user"]
          and "## 01. user\n\nWhy does the service-a deployment restart after the helm upgrade?\n" in c1
          and "## 02. assistant\n\nThe liveness probe fails while the pod warms up.\n" in c1
          and "## 04. assistant\n\nSet it to 30 seconds.\n" in c1, c1)
    check("E7 thinking, tool calls and tool results stay out of a Claude Code file",
          c1 and not any(s in c1 for s in ("SECRET-THOUGHT", "TOOL-CALL", "TOOL-RESULT-TEXT")), c1)
    check("E8 slash commands and their output stay out, and a line that is not JSON does not end the session",
          c1 and "command-name" not in c1 and "LOCAL-STDOUT" not in c1
          and "Which value should initialDelaySeconds have?" in c1, c1)
    check("E8b text typed as a list of blocks is a user turn, also next to an image; the image itself stays out",
          "## 05. user\n\nAnd the readiness probe, typed as a list of blocks?\n" in c1
          and "## 06. user\n\n[Image #1] What does this dashboard of service-a show?\n" in c1
          and "IMAGE-DATA" not in c1, c1)
    check("E8d text typed next to a block the client added is kept, and the block is not",
          "## 07. user\n\nTyped after the file the editor had open.\n" in c1 and "IDE-FILE-2" not in c1, c1)
    check("E8c records the client wrote stay out: isMeta as a list and as text, an opened file, a task "
          "notification, a shell line",
          c1 and not any(s in c1 for s in ("SKILL-BODY-TEXT", "CLIENT-NOTE", "IDE-FILE", "TASK-NOTE", "BASH-INPUT",
                                        "Request interrupted", "SUMMARY-TEXT")),
          c1)
    claude_all = "".join(read(p) for p in (out / "claude").glob("*.md"))
    check("E9 a session without dialog text, a file whose name is not a session id and a file one folder deeper "
          "are not exported",
          "skip (no content)" in r.stdout and C3[:12] not in "".join(md_names(out / "claude"))
          and "NON-UUID-FILE" not in claude_all and "NESTED-FILE" not in claude_all, r.stdout)
    c2 = read(out / "claude" / C2_MD)
    check("E10 a Cyrillic request is transliterated in the file name and kept as written in the file",
          "## 01. user\n\nПеревір terraform план для example.com\n" in c2
          and "План створює один запис DNS" in c2 and "| Model | `model-x-2` |" in c2, c2)
    x1 = read(out / "codex" / X1_MD)
    check("E11 the head of a Codex file comes from the thread row",
          x1.startswith("# Second topic: rotate the example.com certificate\n")
          and all(row in x1 for row in (f"| Session ID | `{X1}` |", "| Source | Codex CLI |",
                                        "| Project | `/home/user/src/service-a` |", "| Model | `model-y-1` |",
                                        "| Branch | `PROJ-1234-cert` |", "| Created | `2026-04-07 11:00:00` |",
                                        "| Updated | `2026-04-07 12:00:00` |")), x1[:700])
    check("E12 Codex turns: the request is taken out of the IDE wrapper, and injected context, reasoning, tool "
          "calls and events stay out",
          re.findall(r"^## (\d+\. \w+)$", x1, re.M) == ["01. user", "02. assistant", "03. user", "04. assistant"]
          and "## 01. user\n\nRotate the certificate of example.com before it expires.\n" in x1
          and "## 04. assistant\n\nThe ingress reads the new secret without a restart.\n" in x1
          and not any(s in x1 for s in ("environment_context", "AGENTS-INJECTED", "IDE-TAB", "CODEX-REASONING",
                                        "CODEX-TOOL-CALL", "EVENT-MESSAGE")), x1)
    x3 = read(out / "codex" / X3_MD)
    check("E13 a Codex thread without a model shows its provider, and a plain request is kept whole",
          "| Model | `provider-y` |" in x3
          and "## 01. user\n\nWhy does the cache of service-a miss after a deploy?\n" in x3, x3)
    check("E14 a thread whose rollout file is gone and a thread without dialog text are skipped, and say so",
          "skip (rollout_path not found" in r.stdout and r.stdout.count("skip (no content)") == 2
          and "MISSING-ROLLOUT" not in x1 + x3 and len(md_names(out / "codex")) == 2, r.stdout)
    meta_c, meta_x = read_json(out / "claude" / "_meta_sessions.json"), read_json(out / "codex" / "_meta_sessions.json")
    check("E15 _meta_sessions.json names the file of every exported session and of no other",
          {k: v.get("filename") for k, v in meta_c.items()} == {C1: C1_MD, C2: C2_MD, C4: C4_MD}
          and {k: v.get("filename") for k, v in meta_x.items()} == {X1: X1_MD, X3: X3_MD}, (meta_c, meta_x))

    # --- the analysis --------------------------------------------------------------------------------------
    r = run(ANALYZE, home)
    reports = sorted((out / "reports").glob("*.md"))
    check("A1 the analysis reads the default folder and prints how many files it found and where the report is",
          r.returncode == 0 and "Found 5 exported dialog files." in r.stdout
          and "Parsed 5 sessions successfully." in r.stdout and len(reports) == 1
          and last_line(r) == f"Report saved: {reports[0]}", r.stdout + r.stderr)
    check("A2 the report is reports/<date>_report_1.md",
          len(reports) == 1 and re.match(r"^\d{8}_report_1\.md$", reports[0].name), [p.name for p in reports])
    rep = read(reports[0]) if reports else ""
    check("A3 the summary counts sessions and turns, per source too",
          all(row in rep for row in ("Source filter: all (Claude + Codex)", "| Total sessions | 5 |",
                                     "| Total turns | 17 |", "| Avg turns/session | 3.4 |",
                                     "| Claude Code sessions | 3 |", "| Codex CLI sessions | 2 |")), rep[:900])
    check("A4 sessions per month, project and model",
          all(row in rep for row in ("| 2026-03 | 2 ██ |", "| 2026-04 | 3 ███ |", "| `src/service-a` | 4 |",
                                     "| `src/service-b` | 1 |", "| `model-x-1` | 2 |", "| `provider-y` | 1 |")), rep)
    check("A5 technology keywords are counted as whole words, with their category",
          "| terraform | 2 | Cloud / Infra |" in rep and "| ingress | 2 | Networking / LB |" in rep
          and "| Kubernetes / GitOps |" in rep and "| node |" not in rep, rep)
    check("A6 a title that sets a role is listed as a skill candidate, and so is a repeated start of a title",
          "## Role-Prompt Sessions (skill candidates)" in rep
          and "| 2026-03-20 | You are a senior SRE. Review the runbook for servi | `service-a` | 2 |" in rep
          and "| \"why does the...\" | 2 sessions |" in rep, rep[-1500:])
    r = run(ANALYZE, home)
    check("A7 a second report on the same day gets the next number, and reports are not counted as dialogs",
          r.returncode == 0 and "Found 5 exported dialog files." in r.stdout
          and [bool(re.match(r"^\d{8}_report_[12]\.md$", p.name)) for p in sorted((out / "reports").glob("*.md"))]
          == [True, True], r.stdout + r.stderr)
    (out / "claude").mkdir(parents=True, exist_ok=True)
    (out / "claude" / "_scratch.md").write_text("# not a dialog\n", encoding="utf-8")
    rep_dir = tmp / "reports-claude"
    r = run(ANALYZE, home, "--source", "claude", "--input", out, "--output", rep_dir)
    reports = sorted(rep_dir.glob("*.md"))
    rep = read(reports[0]) if reports else ""
    check("A8 --source claude with --input and --output: only Claude Code files, a file that starts with _ is "
          "left out, and the report goes to the folder given",
          r.returncode == 0 and "Found 3 exported dialog files." in r.stdout and len(reports) == 1
          and "Source filter: claude" in rep and "| Total sessions | 3 |" in rep and "Second topic" not in rep,
          r.stdout + r.stderr)
    (out / "claude" / "_scratch.md").unlink()
    rep_dir = tmp / "reports-codex"
    r = run(ANALYZE, home, "--source", "codex", "--input", out, "--output", rep_dir)
    reports = sorted(rep_dir.glob("*.md"))
    rep = read(reports[0]) if reports else ""
    check("A9 --source codex: only Codex files",
          r.returncode == 0 and "Found 2 exported dialog files." in r.stdout and "| Total sessions | 2 |" in rep
          and "Second topic" in rep and "You are a senior" not in rep, r.stdout + r.stderr)

    # --- a second export: only what changed ---------------------------------------------------------------
    before = {p: p.stat().st_mtime_ns for p in out.rglob("*.md")}
    r = run(EXPORT, home)
    check("I1 a second export writes no session again",
          r.returncode == 0 and last_line(r) == f"Exported 0 Claude + 0 Codex = 0 sessions → {out}"
          and before == {p: p.stat().st_mtime_ns for p in out.rglob("*.md")}, r.stdout + r.stderr)
    path = proj_a / f"{C1}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(c_user("And the readiness probe?", "2026-03-09T11:00:00.000Z")) + "\n")
    os.utime(path, (T0 + 400, T0 + 400))
    r = run(EXPORT, home)
    c1 = read(out / "claude" / C1_MD)
    check("I2 a session that grew is exported again, alone and into the same file",
          last_line(r) == f"Exported 1 Claude + 0 Codex = 1 sessions → {out}"
          and "## 08. user\n\nAnd the readiness probe?\n" in c1 and "| Updated | `2026-03-09 11:00:00` |" in c1
          and md_names(out / "claude") == sorted([C1_MD, C2_MD, C4_MD]), r.stdout + r.stderr)
    r = run(EXPORT, home, "--all")
    check("I3 --all exports every session again",
          last_line(r) == f"Exported 3 Claude + 2 Codex = 5 sessions → {out}"
          and md_names(out / "claude") == sorted([C1_MD, C2_MD, C4_MD])
          and md_names(out / "codex") == sorted([X1_MD, X3_MD]), r.stdout + r.stderr)
    with (sessions / "rollout-x1.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(x_msg("user", "And the staging cluster?")) + "\n")
    conn = sqlite3.connect(str(db))
    conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (epoch(2026, 4, 9, 8, 0), X1))
    conn.commit()
    conn.close()
    r = run(EXPORT, home)
    renamed = X1_MD.replace("20260407", "20260409")
    meta_x = read_json(out / "codex" / "_meta_sessions.json")
    check("I4 a Codex thread updated on a later day moves to the file with the new date; the old file does not "
          "stay as a second copy of the session",
          last_line(r) == f"Exported 0 Claude + 1 Codex = 1 sessions → {out}"
          and md_names(out / "codex") == sorted([renamed, X3_MD]) and meta_x.get(X1, {}).get("filename") == renamed
          and "And the staging cluster?" in read(out / "codex" / renamed),
          (r.stdout, md_names(out / "codex")))

    # What may be removed as "the earlier file of this session", asked of the function itself.
    import hashlib
    import importlib.util
    spec = importlib.util.spec_from_file_location("export_dialogs", EXPORT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    box = tmp / "drop"
    box.mkdir()
    mine = f"# t\n\n| Session ID | `{C1}` |\n"
    sha = hashlib.sha256(mine.encode("utf-8")).hexdigest()
    for name in ("mine.md", "edited.md", "untracked.md"):
        (box / name).write_text(mine + ("\nA note of my own.\n" if name == "edited.md" else ""), encoding="utf-8")
    (box / "taken.md").write_text(f"# t\n\n| Session ID | `{C2}` |\n", encoding="utf-8")
    (tmp / "outside.md").write_text(mine, encoding="utf-8")
    quiet = [mod.drop_previous(box, {"filename": "taken.md", "sha256": sha}, "new.md", C1),
             mod.drop_previous(box, {"filename": "../outside.md", "sha256": sha}, "new.md", C1),
             mod.drop_previous(box, {"filename": 7}, "new.md", C1),
             mod.drop_previous(box, {"filename": "gone.md", "sha256": sha}, "new.md", C1)]
    check("I5 no file goes that another session took over or that lies outside the folder, and a broken entry "
          "raises nothing", quiet == [None] * 4 and (box / "taken.md").exists() and (tmp / "outside.md").exists(),
          quiet)
    note = mod.drop_previous(box, {"filename": "edited.md", "sha256": sha}, "new.md", C1)
    check("I5b an earlier file changed after its export is kept, with a note",
          (box / "edited.md").exists() and "edited.md" in (note or "") and "changed after its export" in (note or ""),
          note)
    note = mod.drop_previous(box, {"filename": "untracked.md"}, "new.md", C1)
    check("I5c an earlier file of an export that recorded no digest is kept, with a note",
          (box / "untracked.md").exists() and "untracked.md" in (note or ""), note)
    note = mod.drop_previous(box, {"filename": "untracked.md", "sha256": sha, "adopted": True}, "new.md", C1)
    check("I5e nor is one whose digest was taken from the file as it stood, not from an export",
          (box / "untracked.md").exists() and "untracked.md" in (note or ""), note)
    (box / "there.md").write_text("Not an export at all.\n", encoding="utf-8")
    _, notes = mod.write_export(box, None, "there.md", C1, mine)
    check("I5f a file that no entry accounts for is kept when an export takes its name",
          read(box / "there.edited.md") == "Not an export at all.\n" and read(box / "there.md") == mine
          and any("there.edited.md" in n for n in notes), notes)
    real_replace = mod.os.replace

    def no_space(*_):
        raise OSError(28, "No space left on device")

    mod.os.replace = no_space
    try:
        mod.write_export(box, {"filename": "there.md", "sha256": sha}, "there.md", C1, mine + "more\n")
        raised = False
    except OSError:
        raised = True
    finally:
        mod.os.replace = real_replace
    check("I5g a write that fails leaves the earlier file whole and no temporary file behind",
          raised and read(box / "there.md") == mine and not [f.name for f in box.iterdir() if f.name.endswith(".tmp")],
          sorted(f.name for f in box.iterdir()))
    real_link = mod.os.link

    def no_links(*_, **__):
        raise OSError(1, "Operation not permitted")

    (box / "plain.md").write_text("Mine, where links cannot be made.\n", encoding="utf-8")
    mod.os.link, mod.os.replace = no_links, no_space
    try:
        mod.write_export(box, None, "plain.md", C1, mine)
        raised = False
    except OSError:
        raised = True
    finally:
        mod.os.link, mod.os.replace = real_link, real_replace
    check("I5h and the same where links cannot be made: the file is back under its own name",
          raised and read(box / "plain.md") == "Mine, where links cannot be made.\n"
          and not (box / "plain.edited.md").exists()
          and not [f.name for f in box.iterdir() if f.name.endswith(".tmp")], sorted(f.name for f in box.iterdir()))
    mod.os.link = no_links
    try:
        _, notes = mod.write_export(box, None, "plain.md", C1, mine)
    finally:
        mod.os.link = real_link
    check("I5i where links cannot be made, a kept file is renamed and the export takes its name",
          read(box / "plain.edited.md") == "Mine, where links cannot be made.\n" and read(box / "plain.md") == mine
          and any("plain.edited.md" in n for n in notes), notes)
    locked = tmp / "locked"
    locked.mkdir()
    (locked / "note.md").write_text("Behind a folder that cannot be entered.\n", encoding="utf-8")
    (box / "link.md").symlink_to(locked / "note.md")
    os.chmod(locked, 0)
    try:
        try:
            _, notes = mod.write_export(box, None, "link.md", C1, mine)
            raised = None
        except OSError as e:
            raised, notes = e, []
    finally:
        os.chmod(locked, 0o700)
    check("I5j a link whose target cannot be looked at is kept aside like any other link",
          raised is None and (box / "link.edited.md").is_symlink() and not (box / "link.md").is_symlink()
          and read(box / "link.md") == mine and read(locked / "note.md") == "Behind a folder that cannot be entered.\n",
          (repr(raised), notes))
    (box / "meta-link.json").symlink_to(locked / "note.md")
    os.chmod(locked, 0)
    try:
        try:
            got = mod.load_meta(box / "meta-link.json")
        except OSError as e:
            got = e
    finally:
        os.chmod(locked, 0o700)
    (box / "meta-link.json").unlink()
    check("I5k metadata that cannot be reached reads as no entries", got == {}, repr(got))
    note = mod.drop_previous(box, {"filename": "mine.md", "sha256": sha}, "new.md", C1)
    check("I5d an earlier file that is still what the export wrote is removed",
          note is None and not (box / "mine.md").exists(), note)

    # --- options of the export -----------------------------------------------------------------------------
    out2 = tmp / "out-claude"
    r = run(EXPORT, home, "--source", "claude", "--output", out2)
    check("O1 --source claude with --output: only Claude Code sessions, in the folder given",
          r.returncode == 0 and last_line(r) == f"Exported 3 Claude = 3 sessions → {out2}"
          and md_names(out2 / "claude") == sorted([C1_MD, C2_MD, C4_MD]) and not (out2 / "codex").exists(),
          r.stdout + r.stderr)
    out3 = tmp / "out-codex"
    r = run(EXPORT, home, "--source", "codex", "--output", out3)
    check("O2 --source codex: only Codex sessions",
          r.returncode == 0 and last_line(r) == f"Exported 2 Codex = 2 sessions → {out3}"
          and md_names(out3 / "codex") == sorted([renamed, X3_MD]) and not (out3 / "claude").exists(),
          r.stdout + r.stderr)
    out4 = tmp / "out-limit"
    r = run(EXPORT, home, "--limit", "1", "--output", out4)
    check("O3 --limit 1 exports the most recent session of each source that has dialog text",
          r.returncode == 0 and last_line(r) == f"Exported 1 Claude + 1 Codex = 2 sessions → {out4}"
          and md_names(out4 / "claude") == [C1_MD] and md_names(out4 / "codex") == [renamed], r.stdout + r.stderr)
    r = run(EXPORT, home, "--limit", "1", "--output", out4)
    check("O4 the next --limit 1 goes on with the session before it",
          last_line(r) == f"Exported 1 Claude + 1 Codex = 2 sessions → {out4}"
          and md_names(out4 / "claude") == sorted([C1_MD, C2_MD])
          and md_names(out4 / "codex") == sorted([renamed, X3_MD]),
          r.stdout + r.stderr)
    r = run(EXPORT, home, "--source", "elsewhere")
    check("O5 an unknown --source is a usage error", r.returncode == 2 and "invalid choice" in r.stderr, r.stderr)

    # --- a file the user changed after its export is never lost -------------------------------------------
    c1_path, x_path = out / "claude" / C1_MD, out / "codex" / renamed
    for path in (c1_path, x_path):
        with path.open("a", encoding="utf-8") as fh:
            fh.write("\nMy own note: ask about the probe timeout.\n")
    path = proj_a / f"{C1}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(c_user("And the liveness probe?", "2026-03-09T12:00:00.000Z")) + "\n")
    os.utime(path, (T0 + 500, T0 + 500))
    with (sessions / "rollout-x1.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(x_msg("user", "And the production cluster?")) + "\n")
    conn = sqlite3.connect(str(db))
    conn.execute("UPDATE threads SET updated_at = ? WHERE id = ?", (epoch(2026, 4, 11, 8, 0), X1))
    conn.commit()
    conn.close()
    r = run(EXPORT, home)
    aside = C1_MD[:-len(".md")] + ".edited.md"
    again = X1_MD.replace("20260407", "20260411")
    c1 = read(c1_path)
    check("I6 a file changed after its export moves to <name>.edited.md when its session is exported again "
          "under the same name",
          last_line(r) == f"Exported 1 Claude + 1 Codex = 2 sessions → {out}"
          and "And the liveness probe?" in c1 and "My own note" not in c1
          and "My own note" in read(out / "claude" / aside) and f"kept what was at {C1_MD} as {aside}" in r.stdout,
          (r.stdout, md_names(out / "claude")))
    check("I7 a file changed after its export stays when its session is exported again under another name",
          md_names(out / "codex") == sorted([renamed, again, X3_MD]) and "My own note" in read(x_path)
          and "And the production cluster?" in read(out / "codex" / again)
          and f"kept {renamed}: it was changed after its export" in r.stdout, (r.stdout, md_names(out / "codex")))
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(c_user("And the startup probe?", "2026-03-09T13:00:00.000Z")) + "\n")
    os.utime(path, (T0 + 600, T0 + 600))
    with c1_path.open("a", encoding="utf-8") as fh:
        fh.write("\nA second note.\n")
    r = run(EXPORT, home)
    aside2 = C1_MD[:-len(".md")] + ".edited-2.md"
    check("I8 a second changed copy gets its own name, and the first one is not written over",
          "A second note." in read(out / "claude" / aside2) and "A second note." not in read(out / "claude" / aside)
          and "And the startup probe?" in read(c1_path), (r.stdout, md_names(out / "claude")))
    # The kept copy is made to look newer than the export in every way a reader of the files could go by.
    def turns(path):
        return len(re.findall(r"(?m)^## \d+\. (?:user|assistant)$", read(path)))

    own = [out / src / e["filename"] for src in ("claude", "codex")
           for e in read_json(out / src / "_meta_sessions.json").values()]
    kept = out / "claude" / aside
    kept.write_text(re.sub(r"\| Updated \| `[^`]*` \|", "| Updated | `2099-01-01 00:00:00` |", read(kept))
                    + "".join(f"\n## {n}. user\n\nMore of my notes.\n" for n in range(60, 80)), encoding="utf-8")
    os.utime(kept, (time.time() + 500, time.time() + 500))
    rep_dir = tmp / "reports-kept"
    r = run(ANALYZE, home, "--input", out, "--output", rep_dir)
    reports = sorted(rep_dir.glob("*.md"))
    rep = read(reports[0]) if reports else ""
    check("A10 the report counts a session once, by the file the export's metadata names, when a kept copy "
          "lies next to it",
          r.returncode == 0 and "Found 8 exported dialog files." in r.stdout
          and "Left out 3 earlier copies" in r.stdout and "| Total sessions | 5 |" in rep and len(own) == 5
          and f"| Total turns | {sum(turns(f) for f in own)} |" in rep, r.stdout + r.stderr)

    # --- entries written before digests were recorded -----------------------------------------------------
    def grow(path, text, mtime):
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(c_user(text, "2026-04-07T15:00:00.000Z")) + "\n")
        os.utime(path, (mtime, mtime))

    def forget_digest(src, *ids):
        mp = out / src / "_meta_sessions.json"
        m = read_json(mp)
        for i in ids:
            m[i].pop("sha256", None)
            m[i].pop("adopted", None)
        mp.write_text(json.dumps(m), encoding="utf-8")
        return mp.stat().st_mtime

    proj_b = proj_a.parent / "-home-user-src-service-b"
    c2_path, c4_path = out / "claude" / C2_MD, out / "claude" / C4_MD
    last_run = forget_digest("claude", C2, C4)
    os.utime(c4_path, (last_run - 100, last_run - 100))
    with c2_path.open("a", encoding="utf-8") as fh:
        fh.write("\nA note written after the last export.\n")
    os.utime(c2_path, (last_run + 1, last_run + 1))  # one second after the last run is after it
    between = run(EXPORT, home)  # exports nothing, and writes the metadata anew
    marked = read_json(out / "claude" / "_meta_sessions.json")[C2]
    check("I9a a run that does not export the session marks such an entry and gives it no digest",
          last_line(between) == f"Exported 0 Claude + 0 Codex = 0 sessions → {out}"
          and marked.get("changed") is True and "sha256" not in marked, marked)
    grow(proj_b / f"{C2}.jsonl", "And the state lock?", T0 + 700)
    grow(proj_a / f"{C4}.jsonl", "And one more review?", T0 + 701)
    r = run(EXPORT, home)
    c2_aside = C2_MD[:-len(".md")] + ".edited.md"
    meta_c = read_json(out / "claude" / "_meta_sessions.json")
    check("I9 without a digest, a file newer than the last export run is kept when its session is exported "
          "again, also after a run in between",
          last_line(r) == f"Exported 2 Claude + 0 Codex = 2 sessions → {out}"
          and "A note written after the last export." in read(out / "claude" / c2_aside)
          and "And the state lock?" in read(c2_path) and "A note written" not in read(c2_path),
          (r.stdout, md_names(out / "claude")))
    check("I10 and one that is not newer is replaced as before, and has a digest from then on",
          "And one more review?" in read(c4_path) and not (out / "claude" / (C4_MD[:-3] + ".edited.md")).exists()
          and isinstance(meta_c[C4].get("sha256"), str) and "adopted" not in meta_c[C4], meta_c.get(C4))
    x3_path = out / "codex" / X3_MD
    last_run = forget_digest("codex", X3)
    os.utime(x3_path, (last_run - 100, last_run - 100))
    r = run(EXPORT, home)
    meta_x = read_json(out / "codex" / "_meta_sessions.json")
    adopted = meta_x[X3].get("adopted") is True and isinstance(meta_x[X3].get("sha256"), str)
    with x3_path.open("a", encoding="utf-8") as fh:
        fh.write("\nA note written after the digest was taken.\n")
    with (sessions / "rollout-x3.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(x_msg("user", "And the eviction policy?")) + "\n")
    conn = sqlite3.connect(str(db))
    conn.execute("UPDATE threads SET updated_at = updated_at + 60 WHERE id = ?", (X3,))
    conn.commit()
    conn.close()
    r2 = run(EXPORT, home)
    check("I11 a run that exports nothing still takes the digest of such a file, and a change made after that "
          "is kept",
          last_line(r) == f"Exported 0 Claude + 0 Codex = 0 sessions → {out}" and adopted
          and "A note written after the digest" in read(out / "codex" / (X3_MD[:-3] + ".edited.md"))
          and "And the eviction policy?" in read(x3_path), (r.stdout, r2.stdout, meta_x.get(X3)))

    # An older file that is away during the first run of this version, and back afterwards with its changes.
    x3_aside = out / "codex" / (X3_MD[:-3] + ".edited.md")
    x3_aside.unlink()
    last_run = forget_digest("codex", X3)
    with x3_path.open("a", encoding="utf-8") as fh:
        fh.write("\nA note in a file that was away for one run.\n")
    # The last export run was 100 s ago and the note is 50 s old: newer than that run, older than the next.
    os.utime(out / "codex" / "_meta_sessions.json", (last_run - 100, last_run - 100))
    os.utime(x3_path, (last_run - 50, last_run - 50))
    away = tmp / "away.md"
    os.rename(x3_path, away)
    r = run(EXPORT, home)
    os.rename(away, x3_path)
    with (sessions / "rollout-x3.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(x_msg("user", "And the memory limit?")) + "\n")
    conn = sqlite3.connect(str(db))
    conn.execute("UPDATE threads SET updated_at = updated_at + 60 WHERE id = ?", (X3,))
    conn.commit()
    conn.close()
    r2 = run(EXPORT, home)
    check("I11b an older file that was away for a run and came back changed is kept as well",
          last_line(r) == f"Exported 0 Claude + 0 Codex = 0 sessions → {out}"
          and x3_aside.exists() and "A note in a file that was away" in read(x3_aside)
          and "And the memory limit?" in read(x3_path), (r2.stdout, md_names(out / "codex")))

    # The Codex database is away during the first run of this version: the older entry is settled all the same.
    last_run = forget_digest("codex", X3)
    os.utime(x3_path, (last_run - 100, last_run - 100))
    db_away = tmp / "state-away.sqlite"
    os.rename(db, db_away)
    guard = tmp / "guard.md"
    guard.write_text("NOT THE EXPORT'S FILE\n", encoding="utf-8")
    meta_link = out / "codex" / "_meta_sessions.tmp"
    meta_link.symlink_to(guard)
    r = run(EXPORT, home)
    os.rename(db_away, db)
    meta_x = read_json(out / "codex" / "_meta_sessions.json")
    check("I11c a run that finds no Codex database still settles an older entry",
          "Codex DB not found" in r.stderr and meta_x[X3].get("adopted") is True
          and isinstance(meta_x[X3].get("sha256"), str), (r.stdout, r.stderr, meta_x.get(X3)))
    check("I11d the metadata is not written through a link that stands in the folder",
          read(guard) == "NOT THE EXPORT'S FILE\n" and not (out / "codex" / "_meta_sessions.json").is_symlink()
          and not [n.name for n in (out / "codex").iterdir() if n.name.startswith(".meta-")],
          sorted(n.name for n in (out / "codex").iterdir()))
    if meta_link.is_symlink():
        meta_link.unlink()

    # --- links ---------------------------------------------------------------------------------------------
    elsewhere = tmp / "elsewhere.md"
    elsewhere.write_text("OUTSIDE THE EXPORT FOLDER\n", encoding="utf-8")
    c4_path.unlink()
    c4_path.symlink_to(elsewhere)
    (out / "claude" / (C2_MD[:-3] + ".edited-2.md")).symlink_to(tmp / "nowhere.md")
    with c2_path.open("a", encoding="utf-8") as fh:
        fh.write("\nA third note.\n")
    grow(proj_b / f"{C2}.jsonl", "And the plan file?", T0 + 800)
    grow(proj_a / f"{C4}.jsonl", "And the last review?", T0 + 801)
    r = run(EXPORT, home)
    c4_aside = out / "claude" / (C4_MD[:-3] + ".edited.md")
    check("I12 an export is not written through a link that stands at its name: the link is kept aside",
          read(elsewhere) == "OUTSIDE THE EXPORT FOLDER\n" and not c4_path.is_symlink()
          and "And the last review?" in read(c4_path) and c4_aside.is_symlink(), (r.stdout, md_names(out / "claude")))
    check("I13 a kept copy never takes a name that something has, a link that leads nowhere included",
          (out / "claude" / (C2_MD[:-3] + ".edited-2.md")).is_symlink()
          and "A third note." in read(out / "claude" / (C2_MD[:-3] + ".edited-3.md"))
          and "A note written after the last export." in read(out / "claude" / c2_aside), md_names(out / "claude"))

    # --- what a run meets and goes on ----------------------------------------------------------------------
    dangling = proj_a / "99999999-9999-4999-8999-999999999999.jsonl"
    dangling.symlink_to(tmp / "moved-away.jsonl")
    grow(proj_a / f"{C4}.jsonl", "And one more review?", T0 + 900)
    r = run(EXPORT, home)
    dangling.unlink()
    check("I14 a session file that is a link to nothing is skipped with a warning and the rest is exported",
          r.returncode == 0 and "skipped" in r.stderr and dangling.name in r.stderr
          and "And one more review?" in read(c4_path), r.stdout + r.stderr)

    mp = out / "claude" / "_meta_sessions.json"
    m = read_json(mp)
    m[C2] = None
    m[C4]["last_exported_mtime"] = "yesterday"
    m["not-a-session"] = ["a", "list"]
    mp.write_text(json.dumps(m), encoding="utf-8")
    before = read(c2_path)
    r = run(EXPORT, home, "--source", "claude")
    m = read_json(mp)
    kept = [n for n in md_names(out / "claude") if n.startswith(C2_MD[:-3] + ".edited") and
            read(out / "claude" / n) == before]
    check("I15 an entry of the metadata that is no entry does not stop the run: its session is exported again "
          "and what stood at its name is kept",
          r.returncode == 0 and isinstance(m.get(C2), dict) and isinstance(m[C2].get("sha256"), str)
          and "not-a-session" not in m and isinstance(m[C4].get("last_exported_mtime"), (int, float))
          and len(kept) == 1, (r.stdout + r.stderr, md_names(out / "claude")))

    with c2_path.open("a", encoding="utf-8") as fh:
        fh.write("\nA note next to a digest that is none.\n")
    m = read_json(mp)
    m[C2]["sha256"] = None
    m[C4]["filename"] = "bad\u0000.md"
    mp.write_text(json.dumps(m), encoding="utf-8")  # the metadata is newer than the note
    r = run(EXPORT, home, "--source", "claude", "--all")
    kept = [n for n in md_names(out / "claude") if n.startswith(C2_MD[:-3] + ".edited") and
            "A note next to a digest that is none." in read(out / "claude" / n)]
    check("I16 a digest that is no digest does not make a changed file the export's own, and a recorded name "
          "that is no file name does not stop the run",
          r.returncode == 0 and "Traceback" not in r.stderr and len(kept) == 1
          and "A note next to a digest" not in read(c2_path) and read_json(mp)[C4].get("filename") == C4_MD,
          (r.stdout + r.stderr, md_names(out / "claude")))

    # --- half of a surrogate pair ------------------------------------------------------------------------
    # json.dumps writes it as the escape \ud83d, which is how a client that cut an emoji in two leaves it.
    cut = "77777777-7777-4777-8777-777777777777"
    write_jsonl(proj_a / f"{cut}.jsonl",
                [json.dumps(c_user("Why is the queue slow \ud83d", "2026-04-12T10:00:00.000Z")),
                 json.dumps(c_asst([{"type": "text", "text": "It waits for a lock."}], "2026-04-12T10:00:05.000Z"))],
                mtime=T0 + 950)
    m = read_json(mp)
    m["orphan"] = {"filename": "old.md", "sha256": "\ud800"}
    mp.write_text(json.dumps(m), encoding="utf-8")
    r = run(EXPORT, home, "--source", "claude")
    cut_md = [n for n in md_names(out / "claude") if n.endswith("_777777777777.md")]
    check("I17 a session with half of an emoji in its text is exported, with U+FFFD in its place",
          r.returncode == 0 and len(cut_md) == 1 and "Why is the queue slow \ufffd" in read(out / "claude" / cut_md[0])
          and "It waits for a lock." in read(out / "claude" / cut_md[0]), r.stdout + r.stderr)
    m = read_json(mp)
    check("I18 and metadata with such a value is saved as it came, next to the new entry",
          r.returncode == 0 and m.get("orphan") == {"filename": "old.md", "sha256": "\ud800"}
          and isinstance(m.get(cut, {}).get("sha256"), str) and m[C2].get("filename") == C2_MD,
          (r.stdout + r.stderr, sorted(m)))

print("all export-dialogs checks passed" if not failures else f"FAILED: {', '.join(failures)}")
sys.exit(1 if failures else 0)
