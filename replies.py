"""回覆文字的格式（比較、列表、說明）。只有數字與增減，不給健康建議。"""
from __future__ import annotations

FIELDS = ("weight_kg", "body_fat_pct", "muscle_kg")

HELP_TEXT = (
    "📷 傳身體組成報告照片（例如 InBody）→ 記錄體重、體脂率、肌肉量，並跟你的上一筆比較\n"
    "!紀錄 → 你最近 5 筆紀錄\n"
    "!說明 → 顯示這段說明\n"
    "只記錄數字，不提供健康建議。"
)

UNCLEAR = "看不清楚數字，請拍清楚一點再傳"
TOO_BIG = "照片太大，請小於 10 MB"
LOCKED = "紀錄檔正被其他程式開啟，請關閉 Excel 後重傳"
ERROR = "處理時發生錯誤，未記錄"
NO_RECORDS = "你還沒有任何紀錄"


def diff(new: dict, old: dict) -> dict:
    """每個欄位 new - old，四捨五入到 1 位。"""
    return {k: round(float(new[k]) - float(old[k]), 1) for k in FIELDS}


def fmt_delta(x: float) -> str:
    r = round(x, 1)
    if r == 0:
        return "±0"
    return f"{r:+.1f}"


def _num(v) -> str:
    return f"{float(v):.1f}"


def _short_ts(ts) -> str:
    """'YYYY-MM-DD HH:MM:SS' → 'YYYY-MM-DD HH:MM'"""
    s = str(ts or "")
    return s[:16]


def format_recorded(new: dict, prev: dict | None) -> str:
    if prev is None:
        return (
            "已記錄 ✅\n"
            f"體重 {_num(new['weight_kg'])} kg\n"
            f"體脂率 {_num(new['body_fat_pct'])}%\n"
            f"肌肉量 {_num(new['muscle_kg'])} kg\n"
            "這是你的第一筆紀錄"
        )
    d = diff(new, prev)
    return (
        "已記錄 ✅\n"
        f"體重 {_num(new['weight_kg'])} kg（{fmt_delta(d['weight_kg'])}kg）\n"
        f"體脂率 {_num(new['body_fat_pct'])}%（{fmt_delta(d['body_fat_pct'])}%）\n"
        f"肌肉量 {_num(new['muscle_kg'])} kg（{fmt_delta(d['muscle_kg'])}kg）\n"
        f"與上一筆（{_short_ts(prev['ts'])}）相比"
    )


def format_not_body_composition(description: str) -> str:
    return f"這不是身體組成報告，是{description or '其他圖片'}"


def format_recent(rows: list[dict]) -> str:
    if not rows:
        return NO_RECORDS
    lines = [f"你最近 {len(rows)} 筆紀錄："]
    for i, r in enumerate(rows, 1):
        lines.append(
            f"{i}. {_short_ts(r['ts'])}｜{_num(r['weight_kg'])} kg｜"
            f"{_num(r['body_fat_pct'])}%｜{_num(r['muscle_kg'])} kg"
        )
    return "\n".join(lines)
