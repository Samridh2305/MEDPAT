import math

import pandas as pd

from extraction.normalizer import normalize_test_name
from ml.config import FEATURES
from ml.services.lab_units import SPECS, to_feature

# Not on lab reports and not asked for. Everyone gets the most common value in
# the training data, which keeps average risk levels right; leaving them blank
# makes the hypertension model score too low.
TYPICAL_VALUES = {
    "race": 3,
    "activity_score": 1,
}

MAX_TRAINING_AGE = 80  # NHANES records everyone older as 80


def labs_to_features(
        labs,
) -> tuple[dict, list[str]]:
    """Return model features, plus the names of labs that could not be used.

    Only tests the models know about are listed as unusable. If a test appears
    more than once, the first usable result wins.
    """
    values = {}
    unusable = []

    for lab in labs:
        # Use the printed name: rows saved by older versions may hold a
        # wrong normalized_name.
        name, _ = normalize_test_name(lab.raw_name)

        if name not in SPECS or lab.value is None:
            continue

        result = to_feature(name, lab.value, lab.unit)

        if result is None:
            unusable.append(lab.raw_name)
            continue

        feature, value = result
        values.setdefault(feature, value)

    return values, unusable


def build_prediction_features(
        lab_values: dict,
        age: int,
        sex: str,
        systolic_bp: float | None = None,
        diastolic_bp: float | None = None,
) -> pd.DataFrame:
    """Build one model row. Unknown values stay NaN, as in the training data."""
    row = {**TYPICAL_VALUES, **lab_values}

    row["age"] = min(age, MAX_TRAINING_AGE)
    row["gender"] = 1 if sex == "male" else 2

    sys_bp = math.nan if systolic_bp is None else systolic_bp
    dia_bp = math.nan if diastolic_bp is None else diastolic_bp
    row["avg_sys_bp"] = sys_bp
    row["avg_dia_bp"] = dia_bp

    # These flags are 0, not blank, when the measurement is missing, and the
    # vitamin D cutoff is applied to nmol/L. Both match how the current models
    # were trained (ml/scripts/features_dataset.py): change them together.
    row["hypertension_stage1"] = int(sys_bp >= 130 or dia_bp >= 80)
    row["hypertension_stage2"] = int(sys_bp >= 140 or dia_bp >= 90)
    row["vitamin_d_deficient"] = int(row.get("vitamin_d", math.nan) < 20)

    if "triglycerides" in row and "ldl" in row:
        row["tg_ldl_ratio"] = row["triglycerides"] / row["ldl"]

    return pd.DataFrame(
        [{feature: row.get(feature, math.nan) for feature in FEATURES}]
    ).astype(float)
