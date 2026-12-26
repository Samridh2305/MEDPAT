import math
from types import SimpleNamespace

import pytest

from ml.config import FEATURES
from ml.services.build_features import (
    build_prediction_features,
    labs_to_features,
)
from ml.services.lab_units import SPECS, to_feature


def lab(name, value, unit=None):
    return SimpleNamespace(raw_name=name, value=value, unit=unit)


def test_every_spec_feeds_a_real_model_feature():
    assert {spec.feature for spec in SPECS.values()} <= set(FEATURES)


@pytest.mark.parametrize("name, value, unit, feature, expected", [
    ("Hemoglobin", 14.2, "g/dL", "hemoglobin", 14.2),
    ("Hemoglobin", 142, "g/L", "hemoglobin", 14.2),
    ("Hemoglobin", 14.2, "gm%", "hemoglobin", 14.2),
    ("RBC", 4.5, "mill/cumm", "rbc", 4.5),
    ("RBC", 4.5, "x10^12/L", "rbc", 4.5),
    ("RBC", 4.5, "10*6/µL", "rbc", 4.5),
    ("RBC", 4500000, "cells/cumm", "rbc", 4.5),
    ("WBC", 7.2, "10^3/µL", "wbc", 7.2),
    ("WBC", 7.2, "10³/uL", "wbc", 7.2),
    ("WBC", 7.2, "K/uL", "wbc", 7.2),
    ("WBC", 7.2, "10⁹/L", "wbc", 7.2),
    ("WBC", 7200, "/cumm", "wbc", 7.2),
    ("WBC", 7200, "cells/mm3", "wbc", 7.2),
    ("Glucose", 5.5, "mmol/L", "glucose", 99.09),
    ("Creatinine", 88.42, "µmol/L", "creatinine", 1.0),
    ("Urea", 30, "mg/dL", "bun", 14.02),
    ("Urea", 5, "mmol/L", "bun", 14.0),
    ("HbA1c", 48, "mmol/mol", "hba1c", 6.54),
    ("Total Cholesterol", 5, "mmol/L", "cholesterol", 193.35),
    ("Vitamin D", 20, "ng/mL", "vitamin_d", 49.92),
    ("Vitamin D", 50, "nmol/L", "vitamin_d", 50),
])
def test_units_are_converted(name, value, unit, feature, expected):
    assert to_feature(name, value, unit) == (
        feature, pytest.approx(expected, abs=0.01)
    )


@pytest.mark.parametrize("name, value, unit", [
    ("Glucose", 100, "bananas"),   # unknown unit
    ("RBC", 3, "/HPF"),            # urine microscopy
    ("Hemoglobin", 142, None),     # g/L with the unit missing
    ("WBC", 7200, None),
])
def test_unclear_results_are_not_used(name, value, unit):
    assert to_feature(name, value, unit) is None


def test_labs_to_features():
    values, unusable = labs_to_features([
        lab("Hemoglobin", 14, "g/dL"),
        lab("Glycated Hemoglobin", 6.1, "%"),
        lab("Glucose", 100, "bananas"),
        lab("Urine Glucose", 300, "mg/dL"),
        lab("Creatinine", None, "mg/dL"),
        lab("Hemoglobin", 9, "g/dL"),
    ])

    assert values == {"hemoglobin": 14, "hba1c": pytest.approx(6.1)}
    assert unusable == ["Glucose"]


def test_missing_values_stay_blank_instead_of_zero():
    row = build_prediction_features({"hba1c": 6.0}, age=95, sex="female").iloc[0]

    assert list(row.index) == FEATURES
    assert row["hba1c"] == 6.0
    assert row["age"] == 80
    assert row["gender"] == 2
    for feature in ("hemoglobin", "glucose", "avg_sys_bp", "vitamin_d"):
        assert math.isnan(row[feature])


def test_blood_pressure_and_ratio_features():
    row = build_prediction_features(
        {"triglycerides": 150.0, "ldl": 100.0},
        age=50, sex="male", systolic_bp=135, diastolic_bp=75,
    ).iloc[0]

    assert (row["hypertension_stage1"], row["hypertension_stage2"]) == (1, 0)
    assert row["tg_ldl_ratio"] == 1.5
