# ml/services/predictor.py

import joblib
import pandas as pd

from common.config import settings

MODEL_DIR = settings.MODEL_DIR

diabetes_model = joblib.load(
    MODEL_DIR / "diabetes_model.pkl"
)

kidney_model = joblib.load(
    MODEL_DIR / "kidney_disease_model.pkl"
)

hypertension_model = joblib.load(
    MODEL_DIR / "hypertension_model.pkl"
)


# Training medians, used to fill gaps for the hypertension model only. Left
# blank, a report with few labs scores far too high: 53% on average when 35% of
# held-out patients have hypertension. The other two models rank patients
# better with blanks, so they keep them.
HYPERTENSION_TYPICAL = {
    "hemoglobin": 13.9,
    "rbc": 4.55,
    "wbc": 6.6,
    "glucose": 92.0,
    "creatinine": 0.85,
    "bun": 12.0,
    "albumin": 4.3,
    "hba1c": 5.5,
    "hdl": 50.0,
    "cholesterol": 190.0,
    "avg_sys_bp": 120.67,
    "avg_dia_bp": 71.33,
    "pulse_rate": 72.0,
    "apob": 88.0,
    "triglycerides": 104.0,
    "ldl": 111.0,
    "tg_ldl_ratio": 0.92,
    "urine_albumin_creatinine_ratio": 7.0,
    "urine_osmolality": 658.0,
    "vitamin_d": 60.8,
}

# Without at least one of these results, a score would only reflect the
# patient's age and sex, so none is given.
REQUIRED_LABS = {
    "diabetes_risk": ("hba1c", "glucose"),
    "kidney_risk": ("creatinine", "urine_albumin_creatinine_ratio"),
}


def _risk(model, features: pd.DataFrame) -> float:
    return round(
        float(model.predict_proba(features)[0][1]) * 100,
        1,
    )


def predict_diseases(
    features: pd.DataFrame,
) -> dict:
    """Risk percentages; None where the report lacks the labs needed."""
    risks = {}

    for name, model, model_features in (
        ("diabetes_risk", diabetes_model, features),
        ("kidney_risk", kidney_model, features),
        (
            "hypertension_risk",
            hypertension_model,
            features.fillna(HYPERTENSION_TYPICAL),
        ),
    ):
        required = REQUIRED_LABS.get(name)

        if required and features[list(required)].isna().all(axis=None):
            risks[name] = None
        else:
            risks[name] = _risk(model, model_features)

    return risks
