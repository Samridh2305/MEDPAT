"""Train the diabetes model: python -m ml.training.train_diabetes

The label is "ever told you have diabetes", so it includes people whose sugar
is now normal because of treatment, and misses people not yet diagnosed.
"""
import pandas as pd

from ml.config import FEATURE_GROUPS, FEATURES
from ml.training.common import (
    add_incomplete_copies,
    build_model,
    load_split,
    report_accuracy,
    save_model,
)

TARGET = "diabetes"

# Reports the model is checked against after training
EXAMPLE_REPORTS = {
    "everything": list(FEATURE_GROUPS),
    "both sugar tests": ["glucose", "hba1c"],
    "HbA1c only": ["hba1c"],
    "glucose only": ["glucose"],
}


def has_sugar_test(X: pd.DataFrame) -> pd.Series:
    """The app gives no diabetes score without HbA1c or glucose."""
    return X[["hba1c", "glucose"]].notna().any(axis=1)


def train_diabetes_model() -> None:
    train, test = load_split(TARGET)
    test = test[test["hba1c"].notna() & test["glucose"].notna()]

    X, y = add_incomplete_copies(train[FEATURES], train[TARGET])
    usable = has_sugar_test(X).to_numpy()
    model = build_model(
        rounds=250, never_lowers_risk=["age", "hba1c", "glucose"]
    ).fit(X[usable], y[usable])

    report_accuracy(model, test[FEATURES], test[TARGET], EXAMPLE_REPORTS)
    save_model(model, "diabetes_model.pkl")


if __name__ == "__main__":
    train_diabetes_model()
