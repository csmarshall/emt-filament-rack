"""Wording of the spare stock."""
import pytest

from rack import report

INCH = 25.4
STICK = 120 * INCH


@pytest.mark.parametrize(("inches", "unit", "text"), [
    (61.2, "in", "5 ft 1.2 in"), (6.0, "in", "6 in"), (0.0, "in", "0 in"), (143.96, "in", "12 ft 0 in"),
    (120.0, "in", "10 ft 0 in"), (185 / 2.54, "cm", "1 m 85 cm"), (61.2 / 2.54, "cm", "61.2 cm"), (0.0, "cm", "0 cm")])
def test_the_remainder_is_in_the_pages_units(inches: float, unit: str, text: str) -> None:
    assert report.spare_text(inches * INCH, unit) == text


def test_the_percentage_is_of_a_whole_stick() -> None:
    assert report.spare_percent(0.61 * STICK, STICK) == 61
    assert report.spare_percent(1.06 * STICK, STICK) == 106
    assert report.spare_percent(0.2149 * STICK, STICK) == 21
