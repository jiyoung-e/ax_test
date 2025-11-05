#!/usr/bin/env python3
import os, subprocess, re, json, sys
from pathlib import Path

from .env_loader import load_env

ROOT = Path(__file__).resolve().parents[1]
load_env()

OUT = ROOT/".git/AI_COMMIT_MSG"
USE_GEMINI = bool(os.getenv("GEMINI_API_KEY"))

def run(cmd):
    return subprocess.check_output(cmd, cwd=ROOT, text=True)

def staged_files():
    out = run(["git","diff","--cached","--name-only"])
    return [l.strip() for l in out.splitlines() if l.strip()]

def shortstat():
    try:
        return run(["git","diff","--cached","--shortstat"]).strip()
    except subprocess.CalledProcessError:
        return ""

def detect_type(paths):
    t = "chore"
    text = "\n".join(paths)
    if re.search(r"\.md(\s|$)", text): t="docs"
    if re.search(r"(tests?/|\.test\.)", text): t="test"
    if re.search(r"(migrations/|\.sql(\s|$))", text): t="feat"
    if re.search(r"\.(ts|tsx|js|py|go|java|rs|cs)(\s|$)", text): t="feat"
    return t

def topic_of(p):
    pl = p.lower()
    if "migrations/" in pl or pl.endswith(".sql"): return "db"
    if ".test." in pl or "/test" in pl: return "tests"
    if "/web/" in pl or "frontend" in pl: return "frontend"
    if "inference" in pl: return "inference"
    if "auth" in pl or "login" in pl or "signup" in pl: return "auth"
    if pl.endswith(".md"): return "docs"
    return "misc"

def bucketize(paths):
    b = {}
    for p in paths:
        b.setdefault(topic_of(p), []).append(p)
    return b

def rule_based_body(buckets):
    lines = []
    for topic, files in buckets.items():
        lines.append(f"### {topic}")
        for f in files[:10]:
            lines.append(f"- {f}")
        if len(files) > 10:
            lines.append(f"- ... (+{len(files)-10} more)")
        lines.append("")
    return "\n".join(lines).strip()

def gemini_polish(title, body):
    try:
        import google.generativeai as genai
        genai.configure(api_key=os.getenv("GEMINI_API_KEY"))
        model = genai.GenerativeModel("gemini-1.5-pro")
        prompt = f"""
You are a senior engineer. Convert the rule-based draft into a concise Conventional Commit.
Keep the title <= 72 chars. Keep sections short. Do not invent changes.

TITLE:
{title}

BODY:
{body}

Return as: First line is title, then markdown body.
"""
        resp = model.generate_content(prompt)
        txt = (resp.text or "").strip()
        if not txt:
            return title, body + "\n\n(Gemini produced empty text; using rule-based version.)"
        parts = txt.splitlines()
        new_title = parts[0].strip() if parts else title
        new_body = "\n".join(parts[1:]).strip() if len(parts) > 1 else body
        # 안전장치: 말도 안 되는 제목이면 원본 유지
        if ":" not in new_title or len(new_title) > 100:
            return title, txt
        return new_title, new_body
    except Exception as e:
        return title, body + f"\n\n(Gemini error: {e})"

def main():
    paths = staged_files()
    if not paths:
        print("No staged changes. Run: git add -p", file=sys.stderr)
        sys.exit(1)
    buckets = bucketize(paths)
    scope = ",".join([k for k in buckets.keys() if k!="misc"]) or "misc"
    ctype = detect_type(paths)
    title = f"{ctype}({scope}): update"
    body = rule_based_body(buckets) + (f"\n\nStats: {shortstat()}" if shortstat() else "")

    if USE_GEMINI:
        title, body = gemini_polish(title, body)

    OUT.write_text(f"{title}\n\n{body}\n", "utf-8")
    print(f"[gen_commit] wrote {OUT}")
    print(title)

if __name__ == "__main__":
    main()# test
