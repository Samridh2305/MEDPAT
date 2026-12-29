import pytest
from openai.lib._pydantic import to_strict_json_schema

from extraction.lab_metric_extraction import enrich_lab_value
from extraction.reference_range import range_status
from extraction.schema import ExtractedReport, LabValue


@pytest.mark.parametrize("text, unit, low, normal, high", [
    # range, unit of the result, then a value of each kind (None: not possible)
    ("12.0 - 15.5", "g/dL", 11.9, 12.0, 15.6),
    ("12.0\u201315.5", "g/dL", 11.9, 15.5, 15.6),
    ("12.0 \u2014 15.5", "g/dL", 11.9, 13, 15.6),
    ("0.6 to 1.1", "mg/dL", 0.5, 0.9, 1.2),
    ("(70 - 99)", "mg/dL", 69, 80, 100),
    ("70-99 mg/dL", "mg/dL", 69, 80, 100),
    ("12 - 15 gm/dl", "g/dL", 11, 13, 16),
    ("150 - 400 10^3/uL", "x10^3/\u00b5L", 140, 250, 410),
    ("4,000 - 11,000", "cells/cumm", 3900, 7200, 11001),
    ("1,50,000 - 4,50,000", "/cumm", 149999, 250000, 450001),
    ("-2 - 2", "mmol/L", -3, 0, 3),
    ("< 200", "mg/dL", None, 199, 200),
    ("<=200", "mg/dL", None, 200, 201),
    ("Up to 1.2", "mg/dL", None, 1.2, 1.3),
    ("Less than 5.0", "mg/L", None, 4.9, 5.0),
    ("Desirable: <200", "mg/dL", None, 180, 240),
    ("Normal: 4.0 - 5.6 %", "%", 3.9, 5.0, 5.7),
    ("> 40", "mg/dL", 40, 41, None),
    ("\u2265 60", "mL/min", 59, 60, None),
])
def test_ranges_are_compared(text, unit, low, normal, high):
    for value, expected in ((low, "low"), (normal, "normal"), (high, "high")):
        if value is not None:
            assert range_status(value, unit, text) == expected, value


@pytest.mark.parametrize("text, unit", [
    (None, "g/dL"),
    ("", "g/dL"),
    ("Negative", None),
    ("100", "mg/dL"),
    ("Male: 13-17, Female: 12-15", "g/dL"),
    ("M: 13.0-17.0 F: 12.0-15.0", "g/dL"),
    ("Normal <5.7 Prediabetes 5.7-6.4 Diabetes >=6.5", "%"),
    ("Desirable: <200 Borderline: 200-239", "mg/dL"),
    ("70 - 99 fasting", "mg/dL"),
    ("4.0 - 11.0 x10^3/uL", "cells/cumm"),  # another unit than the result
    ("3.9 - 5.5 mmol/L", "mg/dL"),
    ("3,5 - 5,1", "mmol/L"),                # decimal commas
    ("15.5 - 12.0", "g/dL"),
    ("1.5.2 - 3", "g/dL"),
])
def test_unclear_ranges_are_not_compared(text, unit):
    assert range_status(7, unit, text) is None


def test_results_without_a_number_are_not_compared():
    assert range_status(None, "g/dL", "12 - 15") is None


def lab(**fields):
    return LabValue(**{
        "raw_name": "Total Leucocyte Count", "value": 7200, "unit": "cells/cumm",
        "reference_range": "4,000 - 11,000", "normalized_name": None,
        "low_ref": None, "high_ref": None, **fields,
    })


def test_stored_limits():
    result = enrich_lab_value(lab())
    assert (result.low_ref, result.high_ref) == (4000, 11000)

    unclear = enrich_lab_value(lab(reference_range="M: 13-17 F: 12-15"))
    assert (unclear.low_ref, unclear.high_ref) == (None, None)


def test_the_ai_is_not_asked_for_the_status():
    assert "range_status" not in str(to_strict_json_schema(ExtractedReport))
