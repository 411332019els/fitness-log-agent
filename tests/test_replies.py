from replies import diff, fmt_delta, format_recent, format_recorded

NEW = {"weight_kg": 70.2, "body_fat_pct": 18.3, "muscle_kg": 31.5}
OLD = {"weight_kg": 70.7, "body_fat_pct": 19.1, "muscle_kg": 31.3, "ts": "2026-12-07 08:12:33"}


def test_fmt_delta():
    assert fmt_delta(0.3) == "+0.3"
    assert fmt_delta(-0.5) == "-0.5"
    assert fmt_delta(0) == "±0"
    assert fmt_delta(0.04) == "±0"


def test_diff():
    assert diff(NEW, OLD) == {"weight_kg": -0.5, "body_fat_pct": -0.8, "muscle_kg": 0.2}


def test_format_recorded_with_prev():
    assert format_recorded(NEW, OLD) == (
        "已記錄 ✅\n"
        "體重 70.2 kg（-0.5kg）\n"
        "體脂率 18.3%（-0.8%）\n"
        "肌肉量 31.5 kg（+0.2kg）\n"
        "與上一筆（2026-12-07 08:12）相比"
    )


def test_format_recorded_first():
    assert format_recorded(NEW, None).endswith("這是你的第一筆紀錄")


def test_format_recent():
    out = format_recent([{**NEW, "ts": "2026-12-14 20:30:00"}])
    assert "1. 2026-12-14 20:30｜70.2 kg｜18.3%｜31.5 kg" in out
    assert format_recent([]) == "你還沒有任何紀錄"
