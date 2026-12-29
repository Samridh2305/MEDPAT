"""Compare a result with the reference range printed beside it.

Anything ambiguous is left uncompared: separate ranges for men and women,
several stages, or a range in another unit. A wrong flag is worse than none.
"""
import re
from dataclasses import dataclass
from typing import Literal

from ml.services.lab_units import clean_unit

RangeStatus = Literal["low", "normal", "high"]


@dataclass(frozen=True)
class ReferenceRange:
    low: float | None = None
    high: float | None = None
    # False for "<200", where 200 itself is outside
    includes_limit: bool = True


# 11000, 11,000 or 1,50,000. "3,5" is not accepted: it may mean 3.5.
_NUMBER = r"(?:\d{1,3}(?:,\d{2,3})*,\d{3}|\d+)(?:\.\d+)?"
_LABEL = r"(?:(?:normal|desirable|non-?diabetic|ref(?:erence)?\.?)(?: range)?\s*:?\s*)?"

_BETWEEN = re.compile(
    rf"{_LABEL}([-+]?{_NUMBER})\s*(?:-|–|—|to)\s*(\+?{_NUMBER})(?![\d,.])(.*)"
)
_ONE_LIMIT = re.compile(
    rf"{_LABEL}(<=|>=|[<>≤≥]|up ?to|less than|below|more than|greater than"
    rf"|above|at least)\s*({_NUMBER})(?![\d,.])(.*)"
)
_UPPER = {"<", "<=", "≤", "up to", "upto", "less than", "below"}
_INCLUSIVE = {"<=", ">=", "≤", "≥", "up to", "upto", "at least"}


def _number(text: str) -> float:
    return float(text.replace(",", ""))


def parse_reference_range(
        text: str | None,
        unit: str | None = None,
) -> ReferenceRange | None:
    """Return the range, or None if it cannot be read with certainty.

    `unit` is the unit of the result. If the range shows a unit, they must match.
    """
    cleaned = re.sub(r"[()\[\]]", " ", (text or "").lower())
    cleaned = " ".join(cleaned.split())

    if match := _BETWEEN.fullmatch(cleaned):
        found = ReferenceRange(_number(match[1]), _number(match[2]))
        if found.low >= found.high:
            return None
    elif match := _ONE_LIMIT.fullmatch(cleaned):
        limit, inclusive = _number(match[2]), match[1] in _INCLUSIVE
        found = (
            ReferenceRange(high=limit, includes_limit=inclusive)
            if match[1] in _UPPER
            else ReferenceRange(low=limit, includes_limit=inclusive)
        )
    else:
        return None

    # Whatever follows the numbers must be the result's own unit
    rest = match[3].strip()
    if rest and clean_unit(rest) != clean_unit(unit or ""):
        return None

    return found


def range_status(
        value: float | None,
        unit: str | None,
        reference_range: str | None,
) -> RangeStatus | None:
    """None means the result could not be compared."""
    limits = parse_reference_range(reference_range, unit)
    if value is None or limits is None:
        return None

    on_limit_is_outside = not limits.includes_limit
    if limits.low is not None and (
            value < limits.low or on_limit_is_outside and value == limits.low
    ):
        return "low"
    if limits.high is not None and (
            value > limits.high or on_limit_is_outside and value == limits.high
    ):
        return "high"
    return "normal"
