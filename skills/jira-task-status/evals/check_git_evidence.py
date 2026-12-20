#!/usr/bin/env python3
"""Checks git-evidence.sh of jira-task-status: which repos it lists and the age of the last fetch, with the
`stat` of this machine and with stand-ins for GNU and BSD `stat`.

Usage: python3 -I skills/jira-task-status/evals/check_git_evidence.py
Builds throwaway repos in a temporary folder (one cloned and fetched, one never fetched, one that does not
mention the key), runs the script against them and removes them. Git runs with the user's and the
system's Git config switched off. Needs python3, bash and git, runs offline.
Exit 0 when every case passes, 1 otherwise.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import time

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "git-evidence.sh"
ENV = dict(os.environ, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1", GIT_AUTHOR_NAME="check",
           GIT_AUTHOR_EMAIL="check@example.com", GIT_COMMITTER_NAME="check", GIT_COMMITTER_EMAIL="check@example.com")
ENV.pop("TASK_STATUS_ROOT", None)
KEY = "PROJ-1234"
# What each `stat` does with the other one's flags: GNU reads -f as "file system", prints that report to
# stdout and fails; BSD rejects -c and prints nothing to stdout.
GNU_STAT = """#!/bin/sh
if [ "$1" = -c ] && [ "$2" = %Y ]; then echo {epoch}; exit 0; fi
echo "stat: cannot read file system information for '%m'" >&2
echo '  File: "FETCH_HEAD"'
echo '    ID: 10000110000001a Namelen: 255     Type: ext2/ext3'
exit 1
"""
BSD_STAT = """#!/bin/sh
if [ "$1" = -f ] && [ "$2" = %m ]; then echo {epoch}; exit 0; fi
echo "stat: illegal option -- c" >&2
exit 1
"""
NO_STAT = "#!/bin/sh\nexit 1\n"
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), *args], env=ENV, check=True, capture_output=True)


def commit(repo, message):
    (repo / "notes.txt").write_text(message + "\n")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", message)


with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    root, origin, bin_dir = tmp / "work", tmp / "origin.git", tmp / "bin"
    root.mkdir()
    bin_dir.mkdir()
    seed = tmp / "seed"
    seed.mkdir()
    git(seed, "init", "-q", "-b", "main")
    commit(seed, f"{KEY} add the cache")
    subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(origin)], env=ENV, check=True, capture_output=True)
    fetched = root / "service-a"
    subprocess.run(["git", "clone", "-q", str(origin), str(fetched)], env=ENV, check=True, capture_output=True)
    git(fetched, "fetch", "-q")
    never = root / "service-b"
    never.mkdir()
    git(never, "init", "-q", "-b", "main")
    commit(never, f"{KEY} tune the timeout")
    other = root / "service-c"
    other.mkdir()
    git(other, "init", "-q", "-b", "main")
    commit(other, "PROJ-9999 something else")

    def run(stat=None):
        env = dict(ENV)
        if stat is not None:
            (bin_dir / "stat").write_text(stat)
            (bin_dir / "stat").chmod(0o755)
            env["PATH"] = f"{bin_dir}{os.pathsep}{env['PATH']}"
        r = subprocess.run(["bash", str(SCRIPT), KEY, str(root)], env=env, capture_output=True, text=True)
        blocks = {}
        for line in r.stdout.splitlines():
            if line.startswith("== "):
                name = pathlib.Path(line[3:]).name
                blocks[name] = ""
            elif blocks:
                blocks[name] += line + "\n"
        return r, blocks

    hours = 5
    stamp = time.time() - hours * 3600 - 120
    os.utime(fetched / ".git" / "FETCH_HEAD", (stamp, stamp))
    r, blocks = run()
    check("E1 lists the repos that mention the key and no other",
          r.returncode == 0 and sorted(blocks) == ["service-a", "service-b"], r.stdout + r.stderr)
    check("E2 the age of the last fetch, with this machine's stat",
          f"last fetch: {hours}h ago" in blocks.get("service-a", ""), r.stdout + r.stderr)
    check("E3 a repo that was never fetched says so", "last fetch: never" in blocks.get("service-b", ""), r.stdout)
    check("E4 the commit with the key is counted on the default branch",
          "on origin/main: 1 commit(s)" in blocks.get("service-a", "") and "add the cache" in blocks.get("service-a", ""),
          r.stdout)
    check("E5 nothing on stderr", r.stderr == "", r.stderr)

    epoch = int(time.time()) - 7 * 3600 - 120
    for label, stat in (("GNU", GNU_STAT), ("BSD", BSD_STAT)):
        r, blocks = run(stat.format(epoch=epoch))
        check(f"E6 the age of the last fetch, with a stand-in for {label} stat",
              "last fetch: 7h ago" in blocks.get("service-a", "") and r.stderr == "", r.stdout + r.stderr)
    r, blocks = run(NO_STAT)
    check("E7 a stat that answers neither form gives `unknown`, not a wrong number",
          r.returncode == 0 and "last fetch: unknown" in blocks.get("service-a", "") and r.stderr == "",
          r.stdout + r.stderr)

    r = subprocess.run(["bash", str(SCRIPT), KEY, str(fetched)], env=ENV, capture_output=True, text=True)
    check("E8 exit 0 when the last repo listed has no unmerged commits, as after a run that found the work",
          r.returncode == 0 and "== " in r.stdout and "unmerged commits" not in r.stdout, f"exit {r.returncode}\n{r.stdout}")

print("all git-evidence checks passed" if not failures else f"FAILED: {', '.join(failures)}")
sys.exit(1 if failures else 0)
