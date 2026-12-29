import joblib
import pandas as pd

from common.config import settings

MODEL_DIR = settings.MODEL_DIR

diabetes_model = joblib.load(
    MODEL_DIR / "diabetes_model.pkl"
)

hypertension_model = joblib.load(
    MODEL_DIR / "hypertension_model.pkl"
)


def _risk(model, features: pd.DataFrame) -> float:
    return round(
        float(model.predict_proba(features)[0][1]) * 100,
        1,
    )


def predict_diseases(
    features: pd.DataFrame,
) -> dict:
    """Risk percentages from one row of features."""
    # Without either sugar test, a diabetes score would only reflect the
    # patient's age and sex, so none is given.
    has_sugar_test = features[["hba1c", "glucose"]].notna().any(axis=None)

    return {
        "diabetes_risk": (
            _risk(diabetes_model, features) if has_sugar_test else None
        ),
        "hypertension_risk": _risk(hypertension_model, features),
    }
