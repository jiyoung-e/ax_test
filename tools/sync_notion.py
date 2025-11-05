#!/usr/bin/env python3
import os, json, requests, sys
from pathlib import Path
from .env_loader import load_env

load_env()

ROOT = Path(__file__).resolve().parents[1]
NOTION_TOKEN = os.getenv("NOTION_API_KEY")
DEV_DB = os.getenv("NOTION_DEV_DB_ID")

def notion_headers():
  return {
    "Authorization": f"Bearer {NOTION_TOKEN}",
    "Notion-Version": "2022-06-28",
    "Content-Type": "application/json",
  }

def create_or_update(pr_number, pr_url, title, summary, topics, commit_range):
  # 간단: 동일 제목 검색은 비용↑ → PR 번호를 제목에 넣어 idempotent
  page = {
    "parent": {"database_id": DEV_DB},
    "properties": {
      "Name": {"title":[{"text":{"content": f"PR #{pr_number}: {title}"}}]},
      "Status": {"select":{"name":"Open"}},
      "Topics": {"multi_select":[{"name": t} for t in topics]},
      "PR Link": {"url": pr_url},
      "Commits": {"rich_text":[{"text":{"content": commit_range}}]},
    },
    "children": [
      {"object":"block","type":"heading_2","heading_2":{"rich_text":[{"type":"text","text":{"content":"Summary"}}]}},
      {"object":"block","type":"paragraph","paragraph":{"rich_text":[{"type":"text","text":{"content":summary[:1900]}}]}},
    ]
  }
  resp = requests.post("https://api.notion.com/v1/pages", headers=notion_headers(), json=page)
  print(resp.status_code, resp.text)

def main():
  pr_meta = json.loads((ROOT/".git/pr_meta.json").read_text("utf-8"))
  pr_url = pr_meta["pr_url"]; pr_number = pr_meta["pr_number"]; rng = pr_meta["range"]
  title = Path(".git/AI_COMMIT_MSG").read_text("utf-8").splitlines()[0] if (ROOT/".git/AI_COMMIT_MSG").exists() else "update"
  # 토픽은 title에서 괄호 안 스코프 추출
  topics = []
  m = re_search = None
  import re
  m = re.search(r"\(([^)]+)\)", title)
  if m: topics = [t.strip() for t in m.group(1).split(",")]
  summary = Path(".git/AI_COMMIT_MSG").read_text("utf-8")
  create_or_update(pr_number, pr_url, title, summary, topics or ["misc"], rng)

if __name__ == "__main__":
  if not (NOTION_TOKEN and DEV_DB):
    print("Set NOTION_API_KEY and NOTION_DEV_DB_ID", file=sys.stderr); sys.exit(1)
  main()