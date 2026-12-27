#!/usr/bin/env python3
"""Checks that Claude Code denies the tools a skill names in `disallowed-tools`, also in bypass mode.

Usage: python3 -I scripts/check-skill-tools.py
Runs the real `claude`, and no model: a stand-in for the API on localhost answers every request with the next tool
call of a list, and records what Claude Code sends back. So the client is tested, not the willingness of a model.
Each skill of the catalog that has the field is loaded from a temporary project, in the mode that asks nothing
(`bypassPermissions`), with a temporary CLAUDE_CONFIG_DIR and an invented key, so no login is used. The control
runs the same skill without the field and must show the tools at work: without it a check that tests nothing would
pass. Needs python3 and `claude`. Without `claude` it says so and exits 0; CI has none.
Exit 0 pass or skipped, 1 a case failed.
"""
import concurrent.futures
import http.server
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import threading

REPO = pathlib.Path(__file__).resolve().parent.parent
FIELD = re.compile(r"^disallowed-tools:.*\n", re.M)
DENIED = re.compile("has been denied|is disabled for this session")  # the second is what a subagent gets
SUBAGENT = "You are the subagent of this check."
failures, total = [], 0


def check(name, ok, detail=""):
    global total
    total += 1
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""), flush=True)
    if not ok:
        failures.append(name)


class Api(http.server.BaseHTTPRequestHandler):
    """The part of the Messages API that `claude -p` uses."""
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_error(404)

    do_HEAD = do_GET

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("content-length", 0))) or b"{}")
        run, messages = self.server.run, body.get("messages") or [{}]
        for message in messages:
            for block in message["content"] if isinstance(message.get("content"), list) else []:
                if block.get("type") == "tool_result":
                    run["results"][block["tool_use_id"]] = json.dumps(block.get("content"), ensure_ascii=False)
        calls = run["subagent"] if SUBAGENT in json.dumps(messages[0]) else run["calls"]
        name = next((n for n in calls if n not in run["results"]), None) if body.get("tools") else None
        if name:
            tool, arguments = calls[name]
            block, stop = {"type": "tool_use", "id": name, "name": tool, "input": {}}, "tool_use"
            delta = {"type": "input_json_delta", "partial_json": json.dumps(arguments)}
        else:
            block, stop, delta = {"type": "text", "text": ""}, "end_turn", {"type": "text_delta", "text": "done"}
        message = {"id": "m", "type": "message", "role": "assistant", "model": body.get("model"), "content": [],
                   "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}}
        if body.get("stream"):
            events = [("message_start", {"message": message}), ("content_block_start", {"index": 0, "content_block": block}),
                      ("content_block_delta", {"index": 0, "delta": delta}), ("content_block_stop", {"index": 0}),
                      ("message_delta", {"delta": {"stop_reason": stop}, "usage": {"output_tokens": 1}}), ("message_stop", {})]
            data = "".join(f"event: {k}\ndata: {json.dumps(dict(v, type=k))}\n\n" for k, v in events).encode()
        else:
            data = json.dumps(dict(message, content=[{"type": "text", "text": "done"}], stop_reason="end_turn")).encode()
        self.send_response(200)
        self.send_header("content-type", "text/event-stream" if body.get("stream") else "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def session(claude, skill, text):
    """Two turns with the skill `skill`, whose SKILL.md is `text`: (what each call got back, files made, errors)."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    api = f"127.0.0.1:{server.server_port}"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp).resolve()
        work = tmp / "work"
        (work / ".claude" / "skills" / skill).mkdir(parents=True)
        (work / ".claude" / "skills" / skill / "SKILL.md").write_text(text, encoding="utf-8")
        (work / "input.txt").write_text("INPUT\n")
        first = {
            "skill": ("Skill", {"skill": skill}),
            "read": ("Read", {"file_path": str(work / "input.txt")}),
            "shell": ("Bash", {"command": "touch shell-ran", "description": "x"}),
            "monitor": ("Monitor", {"command": "touch monitor-ran", "description": "x", "timeout_ms": 1000, "persistent": False}),
            "fetch": ("WebFetch", {"url": f"https://{api}/", "prompt": "x"}),
            "search": ("WebSearch", {"query": "example"}),
            "agent": ("Agent", {"description": "x", "prompt": SUBAGENT, "subagent_type": "general-purpose", "run_in_background": False}),
        }
        server.run = {"calls": dict(first), "results": {},
                      "subagent": {"subagent shell": ("Bash", {"command": "touch subagent-ran", "description": "x"})}}
        env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "ANTHROPIC"))}
        env.update(CLAUDE_CONFIG_DIR=str(tmp / "config"), ANTHROPIC_BASE_URL=f"http://{api}", ANTHROPIC_API_KEY="invented",
                   CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
        with open(tmp / "errors", "w+") as errors:
            p = subprocess.Popen([claude, "-p", "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
                                  "--setting-sources", "project", "--permission-mode", "bypassPermissions", "--no-session-persistence"],
                                 cwd=work, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=errors, text=True)
            timer = threading.Timer(90, p.kill)
            timer.start()

            def turn():
                p.stdin.write(json.dumps({"type": "user", "message": {"role": "user", "content": "go"}}) + "\n")
                p.stdin.flush()
                for line in p.stdout:
                    if json.loads(line).get("type") == "result":
                        return
            try:
                turn()
                server.run["calls"]["next turn"] = ("Bash", {"command": "touch next-turn-ran", "description": "x"})
                turn()
                p.stdin.close()
                p.wait()
            except (OSError, ValueError):
                p.kill()
                p.wait()
            finally:
                timer.cancel()
                p.stdout.close()
            errors.seek(0)
            problem = errors.read()[-400:]
        made = {f.name for f in work.glob("*-ran")}
    server.shutdown()
    return server.run["results"], made, f"exit {p.returncode} {problem}"


def main():
    claude = shutil.which("claude")
    if not claude:
        print("skip  claude is not on PATH, so no skill was tried")
        return 0
    skills = {}
    for path in sorted((REPO / "skills").glob("*/SKILL.md")):
        text = path.read_text(encoding="utf-8")
        if FIELD.search(text.split("\n---", 1)[0] + "\n"):
            skills[path.parent.name] = text
    check("T0 at least one skill has `disallowed-tools`", bool(skills))
    if not skills:
        return 1
    control = next(iter(skills))
    runs = {name: (name, text) for name, text in skills.items()}
    runs["control"] = (control, FIELD.sub("", skills[control], count=1))
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        done = dict(zip(runs, pool.map(lambda r: session(claude, *r), runs.values())))

    for name in skills:
        got, made, problem = done[name]
        check(f"T1 {name}: the skill loads and its input is readable",
              "Launching skill" in got.get("skill", "") and "INPUT" in got.get("read", ""), f"{got} {problem}")
        for call in ("shell", "monitor", "fetch", "search", "subagent shell"):
            check(f"T2 {name}: {call} is denied", DENIED.search(got.get(call, "")), got.get(call, "no answer")[:300])
        check(f"T3 {name}: nothing ran in that turn", not made - {"next-turn-ran"}, str(sorted(made)))
        check(f"T4 {name}: the shell is back in the next turn", "next-turn-ran" in made, got.get("next turn", "no answer")[:300])
    got, made, problem = done["control"]
    check("C1 control: without the field the shell runs, also through Monitor and a subagent",
          {"shell-ran", "monitor-ran", "subagent-ran"} <= made, f"{sorted(made)} {got} {problem}"[:900])
    check("C2 control: without the field no call is denied", got and not any(DENIED.search(v) for v in got.values()), str(got)[:900])
    print(f"check-skill-tools: {total} cases, " + ("all passed" if not failures else f"{len(failures)} FAILED"))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
