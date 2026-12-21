---
name: export-dialogs
description: Export Claude Code and Codex CLI dialog sessions to structured markdown files, then generate an analysis report. Triggers on /export-dialogs.
compatibility: "Requires `python3` 3.9+. Reads Claude Code and Codex session files under the home folder."
disable-model-invocation: true
---

# Export & Analyze AI Dialogs

Export all Claude Code and Codex CLI sessions to `~/Documents/ai-dialogs/` as structured markdown, then generate an analysis report.

## When invoked via /export-dialogs

`<skill base directory>` below is the path given when this skill loads.

Run both steps in sequence:

```bash
# Step 1: Export sessions
python3 <skill base directory>/assets/export_dialogs.py

# Step 2: Generate analysis report
python3 <skill base directory>/assets/analyze_dialogs.py
```

Report both summary lines to the user, plus the report path.

## Export options

```bash
python3 <skill base directory>/assets/export_dialogs.py [OPTIONS]
```

- `--source claude|codex|all` — which source to export (default: all)
- `--output DIR` — output directory (default: ~/Documents/ai-dialogs)
- `--all` — force re-export all sessions (ignore incremental watermarks)
- `--limit N` — export only the N most recent sessions per source

## Analysis options

```bash
python3 <skill base directory>/assets/analyze_dialogs.py [OPTIONS]
```

- `--source claude|codex|all` — which source to analyze (default: all)
- `--input DIR` — directory with exported dialogs (default: ~/Documents/ai-dialogs)
- `--output DIR` — where to save reports (default: ~/Documents/ai-dialogs/reports)

## Output Structure

```
~/Documents/ai-dialogs/
    claude/
        _meta_sessions.json           # incremental watermarks
        20260309_first-topic_a1b2c3d4e5f6.md
        ...
    codex/
        _meta_sessions.json
        20260407_second-topic_0f1e2d3c4b5a.md
        ...
    reports/
        20260409_report_1.md           # auto-incrementing per day
        20260409_report_2.md
        ...
```

A session that is exported again replaces its own file, and a Codex thread updated on a later day moves to a file with the new date. A file you changed after its export is never removed: under the same name it moves to `<name>.edited.md`, under an earlier name it stays where it is, and the export prints a `kept …` line for it. Report those lines to the user. The analysis counts each session once, by its newest file.
