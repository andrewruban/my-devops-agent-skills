#!/usr/bin/env python3
"""
Analyze exported AI dialog sessions and generate a structured report.

Usage:
    python3 analyze_dialogs.py [--input DIR] [--output DIR] [--source claude|codex|all]

Checked with Python 3.9 and 3.13.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import re
import sys
from collections import Counter, defaultdict


# ---------------------------------------------------------------------------
# Tech keyword categories
# ---------------------------------------------------------------------------

TECH_KEYWORDS = {
    "Cloud / Infra": [
        "aws", "ec2", "s3", "lambda", "cloudfront", "iam", "vpc",
        "gcp", "azure", "terraform", "ansible", "docker",
    ],
    "Kubernetes / GitOps": [
        "kubernetes", "k8s", "helm", "flux", "kustomize", "argocd",
        "kubectl", "pod", "deployment", "statefulset", "daemonset",
    ],
    "CI/CD": [
        "gitlab", "gitlab-ci", "ci/cd", "pipeline", "github-actions",
        "jenkins",
    ],
    "Networking / LB": [
        "haproxy", "nginx", "ingress", "traefik", "envoy",
    ],
    "Databases / Search": [
        "postgres", "mysql", "redis", "meilisearch", "elasticsearch",
        "mongodb",
    ],
    "Languages / Frameworks": [
        "python", "rust", "typescript", "javascript", "react", "node",
        "go", "java",
    ],
    "Project Management": [
        "jira", "confluence", "linear", "slack",
    ],
    "Observability": [
        "grafana", "prometheus", "datadog", "loki",
    ],
}

# Flatten for matching
_ALL_KEYWORDS = {}
for category, words in TECH_KEYWORDS.items():
    for w in words:
        _ALL_KEYWORDS[w] = category


# ---------------------------------------------------------------------------
# Parse exported markdown files
# ---------------------------------------------------------------------------

_META_RE = re.compile(r"^\| (\w[\w\s]*?) \| `?(.*?)`? \|$")


def parse_exported_md(path: pathlib.Path) -> dict | None:
    """Parse an exported markdown file and extract metadata + stats."""
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return None

    lines = text.split("\n")
    if not lines:
        return None

    title = lines[0].lstrip("# ").strip() if lines[0].startswith("#") else path.stem

    meta = {}
    for line in lines[1:30]:
        m = _META_RE.match(line)
        if m:
            meta[m.group(1).strip()] = m.group(2).strip()

    # Count turns
    user_turns = 0
    assistant_turns = 0
    for line in lines:
        if re.match(r"^## \d+\.\s+user$", line):
            user_turns += 1
        elif re.match(r"^## \d+\.\s+assistant$", line):
            assistant_turns += 1

    # Tech keyword scan (case-insensitive on full text)
    text_lower = text.lower()
    found_keywords = Counter()
    for kw in _ALL_KEYWORDS:
        count = len(re.findall(r"\b" + re.escape(kw) + r"\b", text_lower))
        if count > 0:
            found_keywords[kw] = count

    return {
        "path": path,
        "filename": path.name,
        "title": title[:80],
        "session_id": meta.get("Session ID", ""),
        "source": meta.get("Source", ""),
        "project": meta.get("Project", ""),
        "model": meta.get("Model", ""),
        "branch": meta.get("Branch", ""),
        "created": meta.get("Created", ""),
        "updated": meta.get("Updated", ""),
        "user_turns": user_turns,
        "assistant_turns": assistant_turns,
        "total_turns": user_turns + assistant_turns,
        "size_kb": round(path.stat().st_size / 1024, 1),
        "keywords": found_keywords,
    }


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def generate_report(sessions: list[dict], source_label: str) -> str:
    """Generate a markdown analysis report from parsed sessions."""
    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    total = len(sessions)

    if not sessions:
        return f"# Dialog Analysis Report\n\nGenerated: {now}\n\nNo sessions found.\n"

    # --- Basic stats ---
    total_turns = sum(s["total_turns"] for s in sessions)
    total_size_kb = sum(s["size_kb"] for s in sessions)
    avg_turns = total_turns / total if total else 0

    # --- By source ---
    by_source = Counter(s["source"] for s in sessions)

    # --- By month ---
    by_month = Counter()
    for s in sessions:
        created = s["created"]
        if created and len(created) >= 7:
            by_month[created[:7]] += 1

    # --- By project ---
    by_project = Counter()
    for s in sessions:
        proj = s["project"]
        if proj:
            # Shorten path: keep last 2 components
            parts = proj.strip("/").split("/")
            short = "/".join(parts[-2:]) if len(parts) >= 2 else proj
            by_project[short] += 1

    # --- By model ---
    by_model = Counter(s["model"] for s in sessions if s["model"])

    # --- Tech keywords ---
    keyword_totals = Counter()
    category_totals = Counter()
    for s in sessions:
        for kw, count in s["keywords"].items():
            keyword_totals[kw] += count
            category_totals[_ALL_KEYWORDS[kw]] += count

    # --- Largest sessions ---
    largest = sorted(sessions, key=lambda s: s["size_kb"], reverse=True)[:10]

    # --- Most active sessions (by turns) ---
    most_turns = sorted(sessions, key=lambda s: s["total_turns"], reverse=True)[:10]

    # --- Title word frequency (for topic detection) ---
    title_words = Counter()
    stop_words = {
        "the", "a", "an", "and", "or", "to", "in", "for", "of", "is",
        "it", "you", "are", "we", "i", "my", "this", "that", "with",
        "from", "on", "at", "by", "as", "do", "not", "all", "how",
        "what", "when", "where", "which", "who", "will", "can", "be",
        "have", "has", "had", "was", "were", "been", "being", "its",
    }
    for s in sessions:
        words = re.findall(r"[a-z0-9]+", s["title"].lower())
        for w in words:
            if w not in stop_words and len(w) > 2:
                title_words[w] += 1

    # --- Repeated role prompts ---
    role_sessions = [s for s in sessions if re.search(
        r"you are.*(senior|principal|world)", s["title"].lower()
    )]

    # --- Build report ---
    lines = [
        f"# Dialog Analysis Report",
        "",
        f"Generated: {now}",
        f"Source filter: {source_label}",
        "",
        "---",
        "",
        "## Summary",
        "",
        f"| Metric | Value |",
        f"|--------|-------|",
        f"| Total sessions | {total} |",
        f"| Total turns | {total_turns} |",
        f"| Avg turns/session | {avg_turns:.1f} |",
        f"| Total size | {total_size_kb:.0f} KB |",
    ]

    if len(by_source) > 1:
        for src, cnt in by_source.most_common():
            lines.append(f"| {src} sessions | {cnt} |")

    lines += ["", "---", "", "## Activity by Month", ""]
    lines.append("| Month | Sessions |")
    lines.append("|-------|----------|")
    for month, cnt in sorted(by_month.items()):
        bar = "█" * min(cnt, 40)
        lines.append(f"| {month} | {cnt} {bar} |")

    lines += ["", "---", "", "## Projects", ""]
    lines.append("| Project | Sessions |")
    lines.append("|---------|----------|")
    for proj, cnt in by_project.most_common(15):
        lines.append(f"| `{proj}` | {cnt} |")

    lines += ["", "---", "", "## Models Used", ""]
    lines.append("| Model | Sessions |")
    lines.append("|-------|----------|")
    for model, cnt in by_model.most_common():
        lines.append(f"| `{model}` | {cnt} |")

    lines += ["", "---", "", "## Technology Categories", ""]
    lines.append("| Category | Mentions |")
    lines.append("|----------|----------|")
    for cat, cnt in category_totals.most_common():
        lines.append(f"| {cat} | {cnt} |")

    lines += ["", "## Top Keywords", ""]
    lines.append("| Keyword | Mentions | Category |")
    lines.append("|---------|----------|----------|")
    for kw, cnt in keyword_totals.most_common(25):
        lines.append(f"| {kw} | {cnt} | {_ALL_KEYWORDS[kw]} |")

    lines += ["", "---", "", "## Top Topics (from session titles)", ""]
    lines.append("| Word | Appearances |")
    lines.append("|------|-------------|")
    for word, cnt in title_words.most_common(20):
        lines.append(f"| {word} | {cnt} |")

    lines += ["", "---", "", "## Largest Sessions (by file size)", ""]
    lines.append("| Date | Title | Size | Turns | Source |")
    lines.append("|------|-------|------|-------|--------|")
    for s in largest:
        date = s["created"][:10] if s["created"] else "?"
        lines.append(
            f"| {date} | {s['title'][:50]} | {s['size_kb']} KB"
            f" | {s['total_turns']} | {s['source']} |"
        )

    lines += ["", "## Most Interactive Sessions (by turns)", ""]
    lines.append("| Date | Title | Turns | Size | Source |")
    lines.append("|------|-------|-------|------|--------|")
    for s in most_turns:
        date = s["created"][:10] if s["created"] else "?"
        lines.append(
            f"| {date} | {s['title'][:50]} | {s['total_turns']}"
            f" | {s['size_kb']} KB | {s['source']} |"
        )

    if role_sessions:
        lines += ["", "---", "", "## Role-Prompt Sessions (skill candidates)", ""]
        lines.append(
            "These sessions used explicit role prompts — "
            "prime candidates for codifying as skills."
        )
        lines.append("")
        lines.append("| Date | Title | Project | Turns |")
        lines.append("|------|-------|---------|-------|")
        for s in role_sessions:
            date = s["created"][:10] if s["created"] else "?"
            proj = s["project"].split("/")[-1] if s["project"] else ""
            lines.append(
                f"| {date} | {s['title'][:50]} | `{proj}` | {s['total_turns']} |"
            )

    lines += ["", "---", "", "## Skill Candidates", ""]
    lines.append(
        "Based on repeated patterns in your dialogs, "
        "these are candidates for `/skill-creator`:"
    )
    lines.append("")

    # Detect repeated title patterns
    title_prefixes = Counter()
    for s in sessions:
        # First 3 words of title
        words = s["title"].split()[:3]
        prefix = " ".join(words).lower()
        if len(prefix) > 5:
            title_prefixes[prefix] += 1

    repeated = [(prefix, cnt) for prefix, cnt in title_prefixes.items() if cnt >= 2]
    repeated.sort(key=lambda x: x[1], reverse=True)

    if repeated:
        lines.append("| Repeated pattern | Count | Action |")
        lines.append("|-----------------|-------|--------|")
        for prefix, cnt in repeated[:10]:
            lines.append(
                f"| \"{prefix}...\" | {cnt} sessions"
                f" | Extract common workflow → `/skill-creator` |"
            )
    else:
        lines.append("_No strongly repeated patterns detected._")

    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def next_report_number(reports_dir: pathlib.Path, date_str: str) -> int:
    """Find the next report number for today's date."""
    existing = list(reports_dir.glob(f"{date_str}_report_*.md"))
    if not existing:
        return 1
    numbers = []
    for p in existing:
        m = re.search(r"_report_(\d+)\.md$", p.name)
        if m:
            numbers.append(int(m.group(1)))
    return max(numbers, default=0) + 1


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Analyze exported AI dialog sessions and generate a report."
    )
    parser.add_argument(
        "--input",
        default=os.path.expanduser("~/Documents/ai-dialogs"),
        help="Input directory with exported dialogs (default: ~/Documents/ai-dialogs)",
    )
    parser.add_argument(
        "--output",
        default=os.path.expanduser("~/Documents/ai-dialogs/reports"),
        help="Output directory for reports (default: ~/Documents/ai-dialogs/reports)",
    )
    parser.add_argument(
        "--source",
        choices=["claude", "codex", "all"],
        default="all",
        help="Which source to analyze (default: all)",
    )
    args = parser.parse_args()

    input_root = pathlib.Path(args.input).expanduser().resolve()
    reports_dir = pathlib.Path(args.output).expanduser().resolve()
    reports_dir.mkdir(parents=True, exist_ok=True)

    # Collect markdown files
    md_files = []
    if args.source in ("claude", "all"):
        claude_dir = input_root / "claude"
        if claude_dir.exists():
            md_files.extend(
                p for p in claude_dir.glob("*.md")
                if not p.name.startswith("_")
            )
    if args.source in ("codex", "all"):
        codex_dir = input_root / "codex"
        if codex_dir.exists():
            md_files.extend(
                p for p in codex_dir.glob("*.md")
                if not p.name.startswith("_")
            )

    print(f"Found {len(md_files)} exported dialog files.")

    # Parse all files
    sessions = []
    for p in md_files:
        parsed = parse_exported_md(p)
        if parsed:
            sessions.append(parsed)

    # One session, one row: a file changed after its export stays next to the newer export of its session.
    # The export's own file is the one its metadata names; without that, the newest by header and by time.
    current = set()
    for folder in {p.parent for p in md_files}:
        try:
            meta = json.loads((folder / "_meta_sessions.json").read_text(encoding="utf-8"))
            current |= {folder / e["filename"] for e in meta.values()
                        if isinstance(e, dict) and isinstance(e.get("filename"), str)}
        except (OSError, ValueError, AttributeError):
            pass
    newest = {}
    for s in sessions:
        key = s["session_id"] or str(s["path"])
        rank = (s["path"] in current, s["updated"] or "", s["path"].stat().st_mtime)
        if key not in newest or rank > newest[key][0]:
            newest[key] = (rank, s)
    if len(newest) < len(sessions):
        print(f"Left out {len(sessions) - len(newest)} earlier copies of sessions that were exported again.")
        sessions = [s for _, s in newest.values()]

    print(f"Parsed {len(sessions)} sessions successfully.")

    # Sort by created date
    sessions.sort(key=lambda s: s["created"] or "", reverse=True)

    # Generate report
    source_label = args.source if args.source != "all" else "all (Claude + Codex)"
    report = generate_report(sessions, source_label)

    # Write report
    date_str = dt.datetime.now().strftime("%Y%m%d")
    num = next_report_number(reports_dir, date_str)
    filename = f"{date_str}_report_{num}.md"
    out_path = reports_dir / filename
    out_path.write_text(report, encoding="utf-8")

    print(f"\nReport saved: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
