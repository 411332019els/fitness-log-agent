import pytest

from analyzer import AnalyzeError, InvalidResult, extract_json, validate

GOOD = {
    "is_body_composition": True,
    "weight_kg": 70.24,
    "body_fat_pct": 18.3,
    "muscle_kg": 31.5,
    "description": "InBody 報告",
}


def test_valid_passes_and_rounds():
    out = validate(GOOD)
    assert out["weight_kg"] == 70.2
    assert out["is_body_composition"] is True


def test_not_body_composition():
    out = validate({"is_body_composition": False, "description": "一隻貓\n在睡覺" + "x" * 50,
                    "weight_kg": None, "body_fat_pct": None, "muscle_kg": None})
    assert out["is_body_composition"] is False
    assert "\n" not in out["description"]
    assert len(out["description"]) <= 30


@pytest.mark.parametrize("patch", [
    {"weight_kg": None},
    {"body_fat_pct": "18.3"},
    {"muscle_kg": True},
    {"is_body_composition": "true"},
    {"description": None},
    {"weight_kg": 19.9},
    {"weight_kg": 301},
    {"body_fat_pct": 0.5},
    {"body_fat_pct": 76},
    {"muscle_kg": 4},
    {"muscle_kg": 151},
    {"weight_kg": 30, "muscle_kg": 31},
    {"weight_kg": float("nan")},
])
def test_invalid(patch):
    with pytest.raises(InvalidResult):
        validate({**GOOD, **patch})


def test_missing_field():
    d = dict(GOOD)
    del d["muscle_kg"]
    with pytest.raises(InvalidResult):
        validate(d)


def test_not_dict():
    with pytest.raises(InvalidResult):
        validate([1, 2])


def test_extract_json_from_code_block():
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}


def test_extract_json_missing():
    with pytest.raises(AnalyzeError):
        extract_json("沒有 JSON")
