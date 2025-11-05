#!/usr/bin/env python3
import os, json, requests, sys, re
from pathlib import Path
from .env_loader import load_env

load_env()
ROOT = Path(__file__).resolve().parents[1]
META = ROOT/".git/pr_meta.json"
AI_MSG = ROOT/".git/AI_COMMIT_MSG"

NOTION_API_KEY = os.getenv("NOTION_API_KEY")
NOTION_DEV_DB_ID = os.getenv("NOTION_DEV_DB_ID")

HEADERS = {
    "Authorization": f"Bearer {NOTION_API_KEY}" if NOTION_API_KEY else "",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
}

def extract_topics_from_title(title):
    m = re.search(r"\(([^)]+)\)", title)
    if not m: return ["misc"]
    return [t.strip() for t in m.group(1).split(",") if t.strip()]

def main():
    if not META.exists():
        print("Missing .git/pr_meta.json. Run create_pr.py first.", file=sys.stderr)
        sys.exit(1)
    meta = json.loads(META.read_text("utf-8"))
    pr_url = meta["pr_url"]; pr_num = meta["pr_number"]; rng = meta["range"]

    title = "update"
    body = ""
    if AI_MSG.exists():
        content = AI_MSG.read_text("utf-8")
        lines = content.splitlines()
        title = lines[0].strip() if lines else "update"
        body = content.strip()

    topics = extract_topics_from_title(title)

    page = {
      "parent": {"database_id": NOTION_DEV_DB_ID},
      "properties": {
        "Name": {"title":[{"text":{"content": f"PR #{pr_num}: {title}"}}]},
        "Status": {"select":{"name": "Open"}},
        "Topics": {"multi_select":[{"name": t} for t in topics]},
        "PR Link": {"url": pr_url},
        "Commits": {"rich_text":[{"text":{"content": rng}}]}
      },
      "children": [
        {"object":"block","type":"heading_2","heading_2":{"rich_text":[{"type":"text","text":{"content":"Summary"}}]}},
        {"object":"block","type":"paragraph","paragraph":{"rich_text":[{"type":"text","text":{"content": body[:1900]}}]}}
      ]
    }

    if not (NOTION_API_KEY and NOTION_DEV_DB_ID):
        print("[dry-run] Set NOTION_API_KEY and NOTION_DEV_DB_ID to create the page.")
        print(json.dumps(page, indent=2))
        sys.exit(0)

    resp = requests.post("https://api.notion.com/v1/pages", headers=HEADERS, json=page)
    print(resp.status_code, resp.text)

if __name__ == "__main__":
    main()