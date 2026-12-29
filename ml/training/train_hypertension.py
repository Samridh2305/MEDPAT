"""Train the hypertension model: python -m ml.training.train_hypertension

The label is "ever told you have high blood pressure", so it includes people
whose pressure is now normal because of treatment.
"""
from ml.config import FEATURE_GROUPS, FEATURES
from ml.training.common import (
    add_incomplete_copies,
    build_model,
    load_split,
    report_accuracy,
    save_model,
)

TARGET = "hypertension"

# Reports the model is checked against after training
EXAMPLE_REPORTS = {
    "everything": list(FEATURE_GROUPS),
    "no blood pressure": [
        group for group in FEATURE_GROUPS if group != "blood_pressure"
    ],
    "sugar tests and blood pressure": ["glucose", "hba1c", "blood_pressure"],
    "blood count only": ["blood_count"],
}


def train_hypertension_model() -> None:
    train, test = load_split(TARGET)

    X, y = add_incomplete_copies(train[FEATURES], train[TARGET])
    model = build_model(
        rounds=500, never_lowers_risk=["age", "avg_sys_bp"]
    ).fit(X, y)

    report_accuracy(model, test[FEATURES], test[TARGET], EXAMPLE_REPORTS)
    save_model(model, "hypertension_model.pkl")


if __name__ == "__main__":
    train_hypertension_model()
