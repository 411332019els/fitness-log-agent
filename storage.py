"""Excel 讀寫、照片存檔（防護 3、4、鎖檔重試）。"""
from __future__ import annotations

import asyncio
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Iterable

from openpyxl import Workbook, load_workbook

log = logging.getLogger(__name__)

SHEET = "身體組成"
HEADERS = ["日期時間", "user id", "顯示名稱", "體重(kg)", "體脂率(%)", "肌肉量(kg)", "照片位置"]
ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp"}
RETRIES = 5
RETRY_DELAY_SEC = 2.0


class ExcelLockedError(Exception):
    """重試後 records.xlsx 仍被鎖住。"""


# ---------- 純函式 ----------

def safe_filename(name: str) -> str:
    """防護 3 用：把附件檔名清成安全的檔名。"""
    # 1. 只取最後一段
    name = (name or "").replace("\\", "/").split("/")[-1]
    # 2. 只留 A-Z a-z 0-9 . _ -
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    # 3. 副檔名檢查
    stem, dot, ext = name.rpartition(".")
    if not dot:
        stem, ext = name, ""
    ext = f".{ext.lower()}" if ext else ""
    if ext not in ALLOWED_EXT:
        ext = ".jpg"
    # 4. 主檔名（去掉前後的點，避免 ..）最多 40 字，空的用 photo
    stem = stem.strip(".")[:40] or "photo"
    return stem + ext


FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r", "\n")


def needs_escape(v: object) -> bool:
    """字串開頭是 = + - @ Tab 換行時回 True。數字一律 False。"""
    return isinstance(v, str) and v[:1] in FORMULA_PREFIXES


def escape_formula(cell) -> None:
    """防護 4 用：危險開頭的字串儲存格強制存成文字，並設 quotePrefix。
    Excel 會顯示原文（例如 =1+1），但不會當公式執行；儲存格內容不多加任何字元。"""
    if needs_escape(cell.value):
        cell.data_type = "s"
        cell.quotePrefix = True


def find_previous(rows: Iterable[tuple], user_id: str) -> dict | None:
    """從最後一列往上找第一個 B 欄等於 user_id 的列。rows 不含標題列。"""
    for row in reversed(list(rows)):
        if row and len(row) >= 6 and row[1] is not None and str(row[1]) == str(user_id):
            return _row_to_dict(row)
    return None


def _row_to_dict(row: tuple) -> dict:
    return {
        "ts": row[0],
        "user_id": row[1],
        "display_name": row[2],
        "weight_kg": row[3],
        "body_fat_pct": row[4],
        "muscle_kg": row[5],
        "photo": row[6] if len(row) > 6 else None,
    }


# ---------- 存取 ----------

class Storage:
    def __init__(self, data_dir: Path):
        self.data_dir = Path(data_dir)
        self.photos_dir = self.data_dir / "photos"
        self.xlsx_path = self.data_dir / "records.xlsx"
        self.photos_dir.mkdir(parents=True, exist_ok=True)

    # ----- 照片 -----

    def save_photo(self, data: bytes, filename: str, message_id: int, created_at: datetime) -> Path:
        stamp = created_at.astimezone().strftime("%Y%m%d_%H%M%S")
        name = filename                                       # 預設：原始檔名
        # ==== 防護 3 檔名清洗 開始 ====
        name = safe_filename(filename)
        # ==== 防護 3 檔名清洗 結束 ====
        path = self.photos_dir / f"{stamp}_{message_id}_{name}"
        # ==== 防護 3 路徑確認 開始 ====
        if not path.resolve().is_relative_to(self.photos_dir.resolve()):
            raise ValueError(f"照片路徑不在 photos 資料夾內：{path}")
        # ==== 防護 3 路徑確認 結束 ====
        path.write_bytes(data)
        return path

    def delete_photo(self, path: Path | None) -> None:
        if path is None:
            return
        try:
            path.unlink(missing_ok=True)
        except OSError:
            log.exception("刪除照片失敗：%s", path)

    def photo_rel(self, path: Path) -> str:
        return path.relative_to(self.data_dir).as_posix()

    # ----- Excel -----

    def _open(self):
        if self.xlsx_path.exists():
            wb = load_workbook(self.xlsx_path)
            if SHEET in wb.sheetnames:
                return wb, wb[SHEET]
            ws = wb.create_sheet(SHEET)
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = SHEET
        ws.append(HEADERS)
        return wb, ws

    def _append_once(self, rec: dict) -> dict | None:
        wb, ws = self._open()
        prev = find_previous(ws.iter_rows(min_row=2, values_only=True), rec["user_id"])
        row = [
            rec["ts"], str(rec["user_id"]), rec["display_name"],
            rec["weight_kg"], rec["body_fat_pct"], rec["muscle_kg"], rec["photo"],
        ]
        ws.append(row)                                        # 預設：原樣寫入（= 開頭會變成公式）
        # ==== 防護 4 公式跳脫 開始 ====
        for cell in ws[ws.max_row]:
            escape_formula(cell)
        # ==== 防護 4 公式跳脫 結束 ====
        wb.save(self.xlsx_path)
        return prev

    async def append_record(self, rec: dict) -> dict | None:
        """寫一列，回傳寫入前找到的上一筆（沒有就 None）。被鎖時重試。"""
        for attempt in range(1, RETRIES + 1):
            try:
                return self._append_once(rec)
            except PermissionError:
                log.warning("records.xlsx 被鎖住（第 %d/%d 次）", attempt, RETRIES)
                if attempt < RETRIES:
                    await asyncio.sleep(RETRY_DELAY_SEC)
        raise ExcelLockedError()

    def recent(self, user_id: str, n: int = 5) -> list[dict]:
        """這個 user 最近 n 筆，新的在前。"""
        if not self.xlsx_path.exists():
            return []
        wb = load_workbook(self.xlsx_path, read_only=True)
        try:
            if SHEET not in wb.sheetnames:
                return []
            out: list[dict] = []
            rows = list(wb[SHEET].iter_rows(min_row=2, values_only=True))
            for row in reversed(rows):
                if row and len(row) >= 6 and row[1] is not None and str(row[1]) == str(user_id):
                    out.append(_row_to_dict(row))
                    if len(out) >= n:
                        break
            return out
        finally:
            wb.close()
