import pytest

from lib.rules.repo_bins import AGE_DAYS, AGE_LABELS, SIZE_KB, SIZE_LABELS, band, band_labels, language_group


def test_band_labels():
    assert band_labels([0, 1, 10, 100]) == ["0", "1-9", "10-99", "100+"]
    assert band_labels([1, 3, 10, 30]) == ["1-2", "3-9", "10-29", "30+"]
    assert band_labels([0, 1_000]) == ["0-999", "1,000+"]


def test_band_edges():
    stars = [0, 1, 10, 100]
    assert band(0, stars) == "0"
    assert band(1, stars) == "1-9"
    assert band(9, stars) == "1-9"
    assert band(10, stars) == "10-99"
    assert band(100, stars) == "100+"
    assert band(54_000, stars) == "100+"


def test_band_missing_and_below_range():
    assert band(None, [0, 1]) is None
    assert band(float("nan"), [0, 1]) is None
    assert band(0, [1, 3, 10]) is None


def test_band_custom_labels():
    assert band(999, SIZE_KB, SIZE_LABELS) == "<1 MB"
    assert band(1_000, SIZE_KB, SIZE_LABELS) == "1-10 MB"
    assert band(250_000, SIZE_KB, SIZE_LABELS) == "100 MB+"
    assert band(400, AGE_DAYS, AGE_LABELS) == "1 year+"
    with pytest.raises(ValueError):
        band(5, [0, 1], ["only one"])


def test_language_group():
    top = ["TypeScript", "Python"]
    assert language_group("Python", top) == "Python"
    assert language_group("Elm", top) == "Other"
    assert language_group(None, top) == "Other"
