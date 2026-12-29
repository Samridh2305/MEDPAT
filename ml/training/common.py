"""Steps shared by the diabetes and hypertension training scripts."""
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier

from common.config import settings
from common.logger_config import logger
from ml.config import FEATURE_GROUPS, FEATURES

# Real reports hold only some labs. Training also on copies with random groups
# removed keeps scores realistic when little is known.
COPIES = 4
DROP_CHANCE = 0.5
DROP_CHANCE_BLOOD_PRESSURE = 0.3


def load_split(target: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (train, test). The test part is never used for training."""
    data = pd.read_csv(
        settings.PROCESSED_DATA_DIR / "master_dataset_v1.csv"
    ).dropna(subset=[target])

    # NHANES records 0 when no diastolic sound was heard: not a real pressure
    data.loc[data["avg_dia_bp"] < 30, "avg_dia_bp"] = np.nan

    return train_test_split(
        data, test_size=0.2, random_state=42, stratify=data[target]
    )


def keep_only(X: pd.DataFrame, groups: list[str]) -> pd.DataFrame:
    """Blank every feature group except the given ones and demographics."""
    X = X.copy()
    for group, features in FEATURE_GROUPS.items():
        if group not in groups and group != "demographics":
            X[features] = np.nan
    return X


def add_incomplete_copies(
        X: pd.DataFrame, y: pd.Series
) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(42)
    copies = [X]

    for _ in range(COPIES):
        copy = X.copy()
        for group, features in FEATURE_GROUPS.items():
            if group == "demographics":
                continue
            chance = (
                DROP_CHANCE_BLOOD_PRESSURE
                if group == "blood_pressure" else DROP_CHANCE
            )
            copy.loc[rng.random(len(copy)) < chance, features] = np.nan
        copies.append(copy)

    return pd.concat(copies), pd.concat([y] * len(copies))


def build_model(rounds: int, never_lowers_risk: list[str]) -> XGBClassifier:
    """A higher value of any `never_lowers_risk` feature cannot lower a score."""
    # No class weighting: it would inflate the percentages shown to users
    return XGBClassifier(
        n_estimators=rounds,
        max_depth=2,
        learning_rate=0.05,
        subsample=0.8,
        colsample_bytree=0.7,
        min_child_weight=20,
        reg_lambda=5,
        monotone_constraints={feature: 1 for feature in never_lowers_risk},
        random_state=42,
        n_jobs=4,
    )


def report_accuracy(
        model: XGBClassifier,
        X: pd.DataFrame,
        y: pd.Series,
        example_reports: dict[str, list[str]],
) -> None:
    """Log held-out accuracy for reports holding only some of the labs."""
    logger.info(
        "Held-out patients=%s, with the disease=%.1f%%", len(y), y.mean() * 100
    )
    for name, groups in example_reports.items():
        scores = model.predict_proba(keep_only(X, groups))[:, 1]
        logger.info(
            "%s: AUC=%.3f, Brier=%.3f, average score=%.1f%%",
            name,
            roc_auc_score(y, scores),
            brier_score_loss(y, scores),
            scores.mean() * 100,
        )


def save_model(model: XGBClassifier, filename: str) -> None:
    path = settings.MODEL_DIR / filename
    joblib.dump(model, path)
    logger.info("Model saved to %s", path)
