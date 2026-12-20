#!/usr/bin/env python3
"""Checks scripts/doctor.py: how it reads a `compatibility` field, and what it reports for links, the
commit setup, commands that are present, missing or too old, and whether Codex lists skills with their
descriptions.

Usage: python3 -I scripts/check-doctor.py
Builds a throwaway catalog (this repo's doctor and validator, two invented skills), a throwaway home
folder and a folder of stand-in commands, and runs the doctor with HOME and PATH pointing only at them,
so nothing installed on this machine decides a result. Also reads the `compatibility` field of every real
skill of this catalog. Git runs with the user's and the system's Git config switched off.
Needs python3 and git, runs offline. Exit 0 when every case passes, 1 otherwise.
"""
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
VALIDATOR = pathlib.Path("skills") / "skill-forge" / "scripts" / "validate_skills.py"
GIT_ENV = {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}
SKILL = """---
name: {name}
description: Use when checking the doctor. Returns nothing useful.
{extra}---

# {name}
"""
NEEDS = ('compatibility: "Requires `python3`, and `alpha` 2.5+ (alpha-cli) or `beta`, tested with beta 9.9. '
         'Optional: `gamma` for the x case, `delta` or `epsilon` to send it."\n')
failures = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + (f": {detail}" if detail and not ok else ""))
    if not ok:
        failures.append(name)


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


doctor = load(REPO / "scripts" / "doctor.py", "doctor")
validator = load(REPO / VALIDATOR, "validate_skills")

# Reading the field.
required, optional, malformed = doctor.needs(NEEDS.split('"')[1])
check("P1 required commands, alternatives and a minimum version",
      required == [[("python3", None)], [("alpha", "2.5"), ("beta", None)]], required)
check("P2 optional commands and optional alternatives",
      optional == [[("gamma", None)], [("delta", None), ("epsilon", None)]], optional)
check("P3 nothing malformed", malformed == [], malformed)
required, optional, malformed = doctor.needs("Requires `scripts/run.py` and `two words`. Needs web access.")
check("P4 a path or a phrase in backticks is reported, not looked up",
      (required, optional, malformed) == ([], [], ["scripts/run.py", "two words"]), (required, optional, malformed))
check("P5 versions compare by number, not by text",
      doctor.older("0.99.0", "0.172") and not doctor.older("0.172", "0.172") and not doctor.older("1.0", "0.172.3")
      and doctor.older("2.4.9", "2.5"))

# The real catalog: every field reads without a malformed word.
for skill in validator.skill_dirs(REPO / "skills"):
    keys, err = validator.frontmatter((skill / "SKILL.md").read_text(errors="replace"))
    bad = err or doctor.needs((keys or {}).get("compatibility", ""))[2]
    check(f"C1 {skill.name}: compatibility names only commands in backticks", not bad, bad)

with tempfile.TemporaryDirectory() as tmp:
    tmp = pathlib.Path(tmp).resolve()
    catalog, home, bin_dir = tmp / "catalog", tmp / "home", tmp / "bin"
    (catalog / "scripts").mkdir(parents=True)
    (catalog / VALIDATOR).parent.mkdir(parents=True)
    shutil.copy2(REPO / "scripts" / "doctor.py", catalog / "scripts")
    shutil.copy2(REPO / VALIDATOR, catalog / VALIDATOR)
    for name, extra in (("demo-needs", NEEDS), ("demo-plain", "")):
        (catalog / "skills" / name).mkdir()
        (catalog / "skills" / name / "SKILL.md").write_text(SKILL.format(name=name, extra=extra))
    (catalog / ".githooks").mkdir()
    (catalog / ".githooks" / "pre-commit").write_text("#!/bin/sh\nexit 0\n")
    (catalog / ".githooks" / "pre-commit").chmod(0o755)
    real_git = shutil.which("git")
    subprocess.run([real_git, "-C", str(catalog), "init", "-q"], env=dict(os.environ, **GIT_ENV), check=True)
    claude_dir, agents_dir = home / ".claude" / "skills", home / ".agents" / "skills"
    denylist = home / ".config" / "skills-denylist"

    def command(name, output=""):
        (bin_dir / name).write_text(f"#!/bin/sh\necho '{output}'\n")
        (bin_dir / name).chmod(0o755)

    def reset():
        """A complete setup: both folders linked, the hook on, a denylist, every command present."""
        for d in (home, bin_dir):
            shutil.rmtree(d, ignore_errors=True)
            d.mkdir()
        for d in (claude_dir, agents_dir):
            d.mkdir(parents=True)
            for name in ("demo-needs", "demo-plain"):
                os.symlink(catalog / "skills" / name, d / name)
        denylist.parent.mkdir()
        denylist.write_text("# invented\nexample-term\n")
        (bin_dir / "git").write_text(f'#!/bin/sh\nexec "{real_git}" "$@"\n')
        (bin_dir / "git").chmod(0o755)
        for name in ("python3", "beta", "gamma", "delta", "epsilon"):
            command(name)
        command("alpha", "alpha-cli 2.7.1 (build 4)")
        hooks("set")

    def hooks(state):
        args = ["core.hooksPath", ".githooks"] if state == "set" else ["--unset", "core.hooksPath"]
        subprocess.run([real_git, "-C", str(catalog), "config", *args], env=dict(os.environ, **GIT_ENV), check=True)

    def run(*args):
        env = {k: v for k, v in os.environ.items() if k != "SKILLS_DENYLIST"}
        env.update(GIT_ENV, HOME=str(home), PATH=str(bin_dir))
        r = subprocess.run([sys.executable, "-I", str(catalog / "scripts" / "doctor.py"), *args],
                           env=env, capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def has(out, level, *parts):
        return any(line.startswith(level) and all(p in line for p in parts) for line in out.splitlines())

    reset()
    code, out = run()
    check("D1 a complete setup has no problems and no warnings",
          code == 0 and "doctor: no problems, no warnings" in out and not has(out, "FAIL") and not has(out, "warn")
          and has(out, "ok", "demo-needs", "alpha 2.7.1") and has(out, "ok", "demo-plain", "no compatibility field")
          and has(out, "ok", "~/.claude/skills", "2 skill(s)") and has(out, "ok", "~/.agents/skills"), out)
    check("D2 the report names home folders as ~", str(home) not in out, out)

    reset()
    (bin_dir / "gamma").unlink()
    (bin_dir / "delta").unlink()
    code, out = run()
    check("D3 a missing optional command is a warning; one optional alternative is enough",
          code == 0 and has(out, "warn", "demo-needs", "gamma not found") and "doctor: no problems, 1 warning" in out
          and has(out, "ok", "demo-needs", "epsilon"), out)

    reset()
    (bin_dir / "python3").unlink()
    code, out = run()
    check("D4 a missing required command is a problem",
          code == 1 and has(out, "FAIL", "demo-needs", "python3 not found") and "doctor: 1 problem," in out, out)

    reset()
    command("alpha", "alpha-cli 2.4.9")
    code, out = run()
    check("D5 a command below its minimum version is passed over for its alternative",
          code == 0 and has(out, "ok", "demo-needs", "beta", "alpha 2.4.9 is older than 2.5"), out)
    (bin_dir / "beta").unlink()
    code, out = run()
    check("D6 a command below its minimum version with no alternative is a problem",
          code == 1 and has(out, "FAIL", "demo-needs", "one of alpha or beta", "alpha 2.4.9 is older than 2.5",
                            "beta not found"), out)

    reset()
    (bin_dir / "alpha").unlink()
    code, out = run()
    check("D7 one required alternative is enough, and the missing one is named",
          code == 0 and has(out, "ok", "demo-needs", "beta (alpha not found)"), out)

    reset()
    shutil.rmtree(agents_dir)
    code, out = run()
    check("L1 a skills folder with none of the skills is skipped",
          code == 0 and has(out, "skip", "~/.agents/skills", "scripts/install.sh ~/.agents/skills")
          and has(out, "ok", "~/.claude/skills"), out)
    shutil.rmtree(claude_dir)
    code, out = run()
    check("L2 the skills linked nowhere is a problem",
          code == 1 and has(out, "FAIL", "no skills folder", "scripts/install.sh"), out)

    reset()
    (claude_dir / "demo-plain").unlink()
    (agents_dir / "demo-needs").unlink()
    shutil.copytree(catalog / "skills" / "demo-needs", agents_dir / "demo-needs")
    code, out = run()
    check("L3 a missing link and a copy in place of a link are problems",
          code == 1 and has(out, "FAIL", "~/.claude/skills/demo-plain is missing")
          and has(out, "FAIL", "~/.agents/skills/demo-needs is a copy"), out)

    reset()
    other = home / "elsewhere" / "demo-plain"
    other.mkdir(parents=True)
    (claude_dir / "demo-plain").unlink()
    os.symlink(other, claude_dir / "demo-plain")
    os.symlink(catalog / "skills" / "gone-skill", agents_dir / "gone-skill")
    code, out = run()
    check("L4 a link to another folder is a problem; a dead link into the clone is a warning",
          code == 1 and has(out, "FAIL", "~/.claude/skills/demo-plain links to ~/elsewhere/demo-plain")
          and has(out, "warn", "~/.agents/skills/gone-skill is a dead link"), out)

    reset()
    (claude_dir / "demo-plain").unlink()
    code, out = run("demo-needs")
    check("S1 naming a skill checks only that skill",
          code == 0 and "demo-plain" not in out and has(out, "ok", "~/.claude/skills", "1 skill(s)"), out)
    code, out = run("no-such-skill")
    check("S2 an unknown skill is a usage error", code == 2 and "no-such-skill" in out, out)
    extra = tmp / "extra-skills"
    extra.mkdir()
    os.symlink(catalog / "skills" / "demo-needs", extra / "demo-needs")
    code, out = run("--skills-dir", str(extra), "demo-needs")
    check("S3 --skills-dir checks that folder instead of the defaults",
          code == 0 and has(out, "ok", str(extra)) and ".claude" not in out, out)

    reset()
    hooks("unset")
    denylist.unlink()
    code, out = run()
    check("G1 no hook and no denylist are warnings: the clone is not set up for commits",
          code == 0 and has(out, "warn", "core.hooksPath is not set") and has(out, "warn", "no denylist")
          and "doctor: no problems, 2 warnings" in out, out)
    hooks("set")
    code, out = run()
    check("G2 the hook on without a denylist is a problem",
          code == 1 and has(out, "FAIL", "no denylist at ~/.config/skills-denylist", "refuses every commit"), out)
    denylist.write_text("# only a comment\n\n")
    code, out = run()
    check("G3 a denylist with no terms counts as none", code == 1 and has(out, "FAIL", "has no terms"), out)

    reset()
    (catalog / ".githooks" / "pre-commit").chmod(0o644)
    code, out = run()
    check("G4 a hook that is not executable is a problem", code == 1 and has(out, "FAIL", "not executable"), out)
    (catalog / ".githooks" / "pre-commit").chmod(0o755)

    reset()
    (bin_dir / "git").unlink()
    code, out = run()
    check("G5 without git the hook setting is a warning, not a crash",
          code == 0 and has(out, "warn", "git not found"), out)

    def codex(state, code=0):
        """A stand-in `codex` that answers only `codex features list`, in the layout of Codex CLI 0.178.0."""
        rows = ["apps                                     stable             true"]
        if state is not None:
            rows.append(f"omit_skill_descriptions                  stable             {state}")
        rows.append("plugins                                  stable             true")
        (bin_dir / "codex").write_text(
            '#!/bin/sh\n[ "$1 $2" = "features list" ] || exit 3\n'
            + "".join(f"echo '{row}'\n" for row in (rows if code == 0 else [])) + f"exit {code}\n")
        (bin_dir / "codex").chmod(0o755)

    reset()
    code, out = run()
    check("X1 without codex on PATH the Codex check is skipped",
          code == 0 and has(out, "skip", "codex not found", "~/.agents/skills")
          and "doctor: no problems, no warnings" in out, out)
    codex("true")
    code, out = run()
    check("X2 Codex that leaves descriptions out of its list is a warning that names the command",
          code == 0 and has(out, "warn", "without their descriptions", "codex features disable omit_skill_descriptions")
          and "doctor: no problems, 1 warning" in out, out)
    codex("false")
    code, out = run()
    check("X3 Codex that lists descriptions is ok",
          code == 0 and has(out, "ok", "Codex lists skills with their descriptions")
          and "doctor: no problems, no warnings" in out, out)
    codex(None)
    code, out = run()
    check("X4 a Codex without the feature is skipped, not warned about",
          code == 0 and has(out, "skip", "no feature omit_skill_descriptions")
          and "doctor: no problems, no warnings" in out, out)
    codex("true", code=1)
    code, out = run()
    check("X5 a `codex features list` that fails is a warning, not a crash",
          code == 0 and has(out, "warn", "`codex features list` did not run")
          and "doctor: no problems, 1 warning" in out, out)
    codex("true")
    shutil.rmtree(agents_dir)
    code, out = run()
    check("X6 with the skills in no .agents/skills folder Codex is not asked",
          code == 0 and has(out, "skip", "no .agents/skills folder") and not has(out, "warn")
          and "doctor: no problems, no warnings" in out, out)
    code, out = run("--skills-dir", str(extra), "demo-needs")
    check("X7 another skills folder given with --skills-dir is not taken for Codex's",
          code == 0 and has(out, "skip", "no .agents/skills folder") and not has(out, "warn"), out)

print(f"check-doctor: {'FAILED: ' + ', '.join(failures) if failures else 'all cases pass'}")
sys.exit(1 if failures else 0)
