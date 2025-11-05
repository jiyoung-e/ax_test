#!/usr/bin/env python3
import os, subprocess, sys, json, re
from pathlib import Path
from .env_loader import load_env

ROOT = Path(__file__).resolve().parents[1]
load_env()

def run(cmd):
  return subprocess.check_output(cmd, cwd=ROOT, text=True)

def guess_range():
  # 기본: origin/main..HEAD, 없으면 마지막 20 커밋 중 첫 부모까지
  try:
    run(["git","fetch","origin","--prune"])
    base = "origin/main"
    run(["git","rev-parse", base])
    return f"{base}..HEAD"
  except:
    logs = run(["git","log","--pretty=%H","-n","20"]).splitlines()
    return f"{logs[-1]}..HEAD"

def files_in_range(rng):
  return run(["git","diff","--name-only",rng]).splitlines()

def shortstat(rng):
  try:
    return run(["git","diff","--shortstat",rng]).strip()
  except:
    return ""

def build_body(rng):
  files = files_in_range(rng)
  topics = {}
  for f in files:
    topic = "misc"
    fl = f.lower()
    if "migrations/" in fl or fl.endswith(".sql"): topic="db"
    elif ".test." in fl or "/test" in fl: topic="tests"
    elif "/web/" in fl: topic="frontend"
    elif "inference" in fl: topic="inference"
    elif "auth" in fl or "login" in fl or "signup" in fl: topic="auth"
    topics.setdefault(topic, []).append(f)

  lines = ["## Summary"]
  top_line = []
  for t, fs in topics.items():
    if t=="misc": continue
    top_line.append(f"{t} ({len(fs)} files)")
  if not top_line: top_line = ["misc"]
  lines.append("- " + ", ".join(top_line))

  lines.append("\n## Changes (by topic)")
  for t, fs in topics.items():
    lines.append(f"### {t}")
    for f in fs[:12]:
      lines.append(f"- {f}")
    if len(fs) > 12:
      lines.append(f"- ... (+{len(fs)-12} more)")
  lines.append(f"\n## Risk & Impact\n- Risk: Low (no schema change assumed)\n- Impacted Areas: {', '.join(topics.keys())}")

  lines.append("\n## Tests\n- [ ] Unit\n- [ ] E2E/Manual")

  lines.append(f"\n## Stats\n- {shortstat(rng)}")
  return "\n".join(lines)

def main():
  rng = os.getenv("PR_RANGE") or (sys.argv[1] if len(sys.argv)>1 else guess_range())
  title = Path(".git/AI_COMMIT_MSG").read_text("utf-8").splitlines()[0] if (ROOT/".git/AI_COMMIT_MSG").exists() else "chore: update"
  body = build_body(rng)

  # gh로 PR 생성 (draft)
  cmd = ["gh","pr","create","--title",title,"--body",body,"--draft"]
  try:
    out = run(cmd)
    print(out)
  except subprocess.CalledProcessError as e:
    print(e.output)
    sys.exit(1)

  # 번호/URL 출력
  pr_url = run(["gh","pr","view","--json","url","--jq",".url"]).strip()
  pr_num = run(["gh","pr","view","--json","number","--jq",".number"]).strip()
  meta = {"pr_url": pr_url, "pr_number": pr_num, "range": rng}
  (ROOT/".git/pr_meta.json").write_text(json.dumps(meta,indent=2), "utf-8")
  print(f"[create_pr] {pr_url} #{pr_num} ({rng})")

if __name__ == "__main__":
  main()