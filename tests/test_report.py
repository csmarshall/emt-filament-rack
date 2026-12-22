"""Wording of the spare stock."""
import re

import pytest

from rack import report
from rack.model import Params

INCH = 25.4
STICK = 120 * INCH


@pytest.mark.parametrize(("inches", "unit", "text"), [
    (61.2, "in", "5 ft 1 3/16 in"), (6.0, "in", "6 in"), (0.0, "in", "0 in"), (143.98, "in", "12 ft 0 in"),
    (120.0, "in", "10 ft 0 in"), (185 / 2.54, "cm", "1 m 85 cm"), (61.2 / 2.54, "cm", "61.2 cm"), (0.0, "cm", "0 cm")])
def test_the_remainder_is_in_the_pages_units(inches: float, unit: str, text: str) -> None:
    assert report.spare_text(inches * INCH, unit) == text


def test_the_percentage_is_of_a_whole_stick() -> None:
    assert report.spare_percent(0.61 * STICK, STICK) == 61
    assert report.spare_percent(1.06 * STICK, STICK) == 106
    assert report.spare_percent(0.2149 * STICK, STICK) == 21


@pytest.mark.parametrize(("inches", "text"), [
    (1.125, '1 1/8"'), (6.0, '6"'), (0.5, '1/2"'), (0.0, '0"'), (15.625, '15 5/8"'), (2.6875, '2 11/16"'),
    (16.9764, '17"'), (11.99, '12"'), (0.01, '0"'), (-1.25, '-1 1/4"'), (-0.01, '0"')])
def test_inches_read_like_a_tape_measure(inches: float, text: str) -> None:
    assert report.inch_text(inches * INCH) == text


@pytest.mark.parametrize(("kerf", "text"), [(0.125, '1/8"'), (0.046875, '3/64"'), (0.035, '0.035"'), (0.005, '0.005"')])
def test_a_kerf_is_never_rounded(kerf: float, text: str) -> None:
    assert f"assuming {text} lost per cut" == report.waste_note(Params(kerf=kerf * INCH))


def test_the_cut_sheet_has_no_decimal_inches() -> None:
    assert not re.search(r'\d\.\d+"', report.sheet(Params(depth=6.3 * INCH)))
