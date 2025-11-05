#!/usr/bin/env python3
import os
from pathlib import Path

def load_env():
    """Load key=value pairs from .env in project root."""
    root = Path(__file__).resolve().parents[1]
    env_path = root / ".env"
    if not env_path.exists():
        print("[env_loader] .env file not found.")
        return
    for line in env_path.read_text("utf-8").splitlines():
        if not line.strip() or line.strip().startswith("#"):
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ[key.strip()] = val.strip()

# 자동 로드
load_env()