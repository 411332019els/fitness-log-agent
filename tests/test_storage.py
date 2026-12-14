import asyncio
from datetime import datetime, timezone

import pytest

from storage import Storage, escape_formula, find_previous, safe_filename


@pytest.mark.parametrize("raw,expected", [
    ("../../.env", "photo.jpg"),
    ("a/b\\c.png", "c.png"),
    ("體重報告.PNG", "____.png"),
    ("virus.exe", "virus.jpg"),
    ("", "photo.jpg"),
    ("inbody.jpeg", "inbody.jpeg"),
    ("x" * 100 + ".webp", "x" * 40 + ".webp"),
])
def test_safe_filename(raw, expected):
    assert safe_filename(raw) == expected


@pytest.mark.parametrize("v", ["=1+1", "+X", "-X", "@X", "\tX"])
def test_escape_formula_escapes(v):
    assert escape_formula(v) == "'" + v


@pytest.mark.parametrize("v", [-0.5, 70.2, 0, "一般文字", "Alice", None])
def test_escape_formula_unchanged(v):
    assert escape_formula(v) == v


def _row(uid, w):
    return ("2026-12-01 08:00:00", uid, "n", w, 20.0, 30.0, "photos/x.jpg")


def test_find_previous_interleaved():
    rows = [_row("111", 70.0), _row("222", 80.0), _row("111", 69.5), _row("222", 79.0)]
    assert find_previous(rows, "111")["weight_kg"] == 69.5
    assert find_previous(rows, "222")["weight_kg"] == 79.0
    assert find_previous(rows, "333") is None


def test_storage_roundtrip(tmp_path):
    st = Storage(tmp_path)
    p = st.save_photo(b"abc", "../../.env", 42, datetime(2026, 12, 14, 12, 0, tzinfo=timezone.utc))
    assert p.parent == st.photos_dir
    assert p.name.endswith("_42_photo.jpg")

    uid_a = "123456789012345678"
    uid_b = "987654321098765432"

    def rec(uid, w, name="A"):
        return {"ts": "2026-12-14 20:00:00", "user_id": uid, "display_name": name,
                "weight_kg": w, "body_fat_pct": 18.0, "muscle_kg": 30.0, "photo": st.photo_rel(p)}

    assert asyncio.run(st.append_record(rec(uid_a, 70.0, "=1+1"))) is None
    assert asyncio.run(st.append_record(rec(uid_b, 80.0))) is None
    prev = asyncio.run(st.append_record(rec(uid_a, 69.5)))
    assert prev["weight_kg"] == 70.0
    assert prev["user_id"] == uid_a  # 文字，18 位不失真

    recent = st.recent(uid_a)
    assert [r["weight_kg"] for r in recent] == [69.5, 70.0]
    assert recent[1]["display_name"] == "'=1+1"
    assert st.recent("nobody") == []
