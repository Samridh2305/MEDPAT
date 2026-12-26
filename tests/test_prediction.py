import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from common.config import settings
from ml.services.build_features import build_prediction_features
from ml.services.prediction import predict_diseases


def predict(labs, **patient):
    patient = {"age": 50, "sex": "female", **patient}
    return predict_diseases(build_prediction_features(labs, **patient))


HEALTHY = {"hba1c": 5.1, "glucose": 88.0, "creatinine": 0.8, "hemoglobin": 14.0}
DIABETIC = {"hba1c": 10.5, "glucose": 260.0, "creatinine": 0.8, "hemoglobin": 14.0}


def test_different_labs_give_different_scores():
    """Every report used to get the same three numbers."""
    healthy, diabetic = predict(HEALTHY), predict(DIABETIC)

    assert healthy["diabetes_risk"] < 10
    assert diabetic["diabetes_risk"] > 50


def test_no_score_without_the_labs_it_depends_on():
    risks = predict({"hemoglobin": 14.0})

    assert risks["diabetes_risk"] is None
    assert risks["kidney_risk"] is None
    assert risks["hypertension_risk"] is not None


def test_hypertension_is_not_overstated_when_most_labs_are_missing():
    data = pd.read_csv(settings.PROCESSED_DATA_DIR / "master_dataset_v1.csv")
    _, test = train_test_split(
        data, test_size=0.2, random_state=42, stratify=data["hypertension"]
    )
    test = test.dropna(subset=["hba1c", "glucose", "avg_sys_bp", "avg_dia_bp"])
    test = test.sample(300, random_state=0)

    scores = [
        predict(
            {"hba1c": row["hba1c"], "glucose": row["glucose"]},
            age=row["age"],
            sex="male" if row["gender"] == 1 else "female",
            systolic_bp=row["avg_sys_bp"],
            diastolic_bp=row["avg_dia_bp"],
        )["hypertension_risk"]
        for _, row in test.iterrows()
    ]

    average = sum(scores) / len(scores)
    assert abs(average - test["hypertension"].mean() * 100) < 10


@pytest.mark.parametrize("disease, column, minimum", [
    ("diabetes", "diabetes_risk", 0.90),
    ("hypertension", "hypertension_risk", 0.72),
])
def test_accuracy_through_the_app_code(disease, column, minimum):
    """Score held-out patients using only what the app can know about them."""
    data = pd.read_csv(settings.PROCESSED_DATA_DIR / "master_dataset_v1.csv")
    _, test = train_test_split(
        data, test_size=0.2, random_state=42, stratify=data[disease]
    )
    labs = ["hemoglobin", "rbc", "wbc", "glucose", "creatinine", "bun",
            "albumin", "hba1c", "hdl", "cholesterol", "triglycerides", "ldl"]
    test = test.dropna(subset=["hba1c", "avg_sys_bp", "avg_dia_bp"])
    test = test.sample(300, random_state=0)

    scores = [
        predict(
            row[labs].dropna().to_dict(),
            age=row["age"],
            sex="male" if row["gender"] == 1 else "female",
            systolic_bp=row["avg_sys_bp"],
            diastolic_bp=row["avg_dia_bp"],
        )[column]
        for _, row in test.iterrows()
    ]

    assert roc_auc_score(test[disease], scores) > minimum
