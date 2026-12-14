"""讀 .env、檢查設定。任一項不通過就印出原因並結束，不連 Discord。"""
from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
REQUIRED = ("DISCORD_TOKEN", "CHANNEL_ID", "CLAUDE_MODEL", "DATA_DIR")


@dataclass(frozen=True)
class Config:
    discord_token: str
    channel_id: int
    claude_model: str
    data_dir: Path
    claude_bin: str


def load_config() -> Config:
    load_dotenv(PROJECT_ROOT / ".env")
    errors: list[str] = []

    values = {k: (os.getenv(k) or "").strip() for k in REQUIRED}
    for k, v in values.items():
        if not v:
            errors.append(f"{k} 沒有設定")

    channel_id = 0
    if values["CHANNEL_ID"]:
        try:
            channel_id = int(values["CHANNEL_ID"])
        except ValueError:
            errors.append("CHANNEL_ID 必須是整數")

    data_dir = Path(values["DATA_DIR"] or "./data")
    if not data_dir.is_absolute():
        data_dir = PROJECT_ROOT / data_dir
    data_dir = data_dir.resolve()
    if values["DATA_DIR"]:
        try:
            (data_dir / "photos").mkdir(parents=True, exist_ok=True)
        except OSError as e:
            errors.append(f"無法建立 DATA_DIR：{e}")

    claude_bin = shutil.which("claude") or ""
    if not claude_bin:
        errors.append("找不到 claude CLI（shutil.which('claude') 失敗）")

    if errors:
        for e in errors:
            print(f"[設定錯誤] {e}", file=sys.stderr)
        sys.exit(1)

    return Config(
        discord_token=values["DISCORD_TOKEN"],
        channel_id=channel_id,
        claude_model=values["CLAUDE_MODEL"],
        data_dir=data_dir,
        claude_bin=claude_bin,
    )
