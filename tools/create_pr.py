#!/usr/bin/env python3
import os, subprocess, sys, json
from pathlib import Path
from .env_loader import load_env

ROOT = Path(__file__).resolve().parents[1]
META = ROOT/".git/pr_meta.json"
AI_MSG = ROOT/".git/AI_COMMIT_MSG"
load_env()

def run(cmd):
    return subprocess.check_output(cmd, cwd=ROOT, text=True)

def guess_range():
    try:
        run(["git","fetch","origin","--prune"])
        run(["git","rev-parse","origin/main"])
        return "origin/main..HEAD"
    except subprocess.CalledProcessError:
        logs = run(["git","log","--pretty=%H","-n","20"]).splitlines()
        base = logs[-1] if logs else "HEAD~1"
        return f"{base}..HEAD"

def shortstat(rng):
    try:
        return run(["git","diff","--shortstat", rng]).strip()
    except subprocess.CalledProcessError:
        return ""

def build_body(rng):
    files = run(["git","diff","--name-only", rng]).splitlines()
    topics = {}
    for f in files:
        fl = f.lower()
        topic = "misc"
        if "migrations/" in fl or fl.endswith(".sql"): topic="db"
        elif ".test." in fl or "/test" in fl: topic="tests"
        elif "/web/" in fl or "frontend" in fl: topic="frontend"
        elif "inference" in fl: topic="inference"
        elif "auth" in fl or "login" in fl or "signup" in fl: topic="auth"
        topics.setdefault(topic, []).append(f)

    lines = ["## Summary"]
    summary = ", ".join([f"{t} ({len(fs)} files)" for t,fs in topics.items() if t!="misc"]) or "misc"
    lines.append(f"- {summary}")

    lines.append("\n## Changes (by topic)")
    for t, fs in topics.items():
        lines.append(f"### {t}")
        for f in fs[:12]:
            lines.append(f"- {f}")
        if len(fs) > 12: lines.append(f"- ... (+{len(fs)-12} more)")
    stats = shortstat(rng)
    if stats:
        lines.append(f"\n## Stats\n- {stats}")

    lines.append("\n## Tests\n- [ ] Unit\n- [ ] E2E/Manual")
    lines.append("\n## Links\n- (add issues/refs)")
    return "\n".join(lines)

def main():
    rng = os.getenv("PR_RANGE") or (sys.argv[1] if len(sys.argv)>1 else guess_range())
    title = "chore: update"
    if AI_MSG.exists():
        title = AI_MSG.read_text("utf-8").splitlines()[0].strip() or title
    body = build_body(rng)

    # gh PR create (draft)
    try:
        run(["gh","auth","status"])
    except subprocess.CalledProcessError:
        print("Please run: gh auth login", file=sys.stderr); sys.exit(1)

    try:
        run(["gh","pr","create","--title", title, "--body", body, "--draft"])
    except subprocess.CalledProcessError as e:
        print("PR creation failed. Ensure upstream is set and branch pushed.", file=sys.stderr)
        sys.exit(1)

    pr_url = run(["gh","pr","view","--json","url","--jq",".url"]).strip()
    pr_num = run(["gh","pr","view","--json","number","--jq",".number"]).strip()
    META.write_text(json.dumps({"pr_url": pr_url, "pr_number": pr_num, "range": rng}, indent=2), "utf-8")
    print(f"[create_pr] {pr_url} #{pr_num} ({rng})")

if __name__ == "__main__":
    main()