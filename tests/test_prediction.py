import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import train_test_split

from common.config import settings
from ml.config import FEATURES
from ml.services.build_features import build_prediction_features
from ml.services.prediction import (
    diabetes_model,
    hypertension_model,
    predict_diseases,
)
from ml.training import train_diabetes, train_hypertension
from ml.training.common import keep_only, load_split


def predict(labs, **patient):
    patient = {"age": 50, "sex": "female", **patient}
    return predict_diseases(build_prediction_features(labs, **patient))


HEALTHY = {"hba1c": 5.1, "glucose": 88.0, "creatinine": 0.8, "hemoglobin": 14.0}
DIABETIC = {"hba1c": 10.5, "glucose": 260.0, "creatinine": 0.8, "hemoglobin": 14.0}


def test_different_labs_give_different_scores():
    """Every report used to get the same three numbers."""
    healthy, diabetic = predict(HEALTHY), predict(DIABETIC)

    # Never exactly 0 or 100: no lab report can be that certain
    assert 0 < healthy["diabetes_risk"] < 10
    assert 80 < diabetic["diabetes_risk"] < 100


def test_no_score_without_the_labs_it_depends_on():
    risks = predict({"hemoglobin": 14.0})

    assert risks["diabetes_risk"] is None
    assert risks["hypertension_risk"] is not None


EXAMPLES = [
    pytest.param(model, script, groups, minimum, id=f"{script.TARGET}: {name}")
    for model, script, minimum in (
        (diabetes_model, train_diabetes, 0.88),
        (hypertension_model, train_hypertension, 0.70),
    )
    for name, groups in script.EXAMPLE_REPORTS.items()
]


@pytest.mark.parametrize("model, script, groups, minimum", EXAMPLES)
def test_scores_are_realistic_however_few_labs(model, script, groups, minimum):
    _, test = load_split(script.TARGET)
    if script is train_diabetes:
        test = test.dropna(subset=["hba1c", "glucose"])
    scores = model.predict_proba(keep_only(test[FEATURES], groups))[:, 1]

    assert abs(scores.mean() - test[script.TARGET].mean()) < 0.04
    assert roc_auc_score(test[script.TARGET], scores) > minimum


@pytest.mark.parametrize("lab, values", [
    ("hba1c", [4.5, 5, 5.5, 6, 6.5, 7, 8, 10, 14]),
    ("glucose", [70, 90, 100, 126, 150, 200, 300, 500]),
])
def test_higher_sugar_never_lowers_diabetes_risk(lab, values):
    risks = [predict({**HEALTHY, lab: v})["diabetes_risk"] for v in values]

    assert risks == sorted(risks)
    assert risks[0] < risks[-1]


def test_higher_blood_pressure_or_age_never_lowers_hypertension_risk():
    by_pressure = [
        predict(HEALTHY, systolic_bp=bp, diastolic_bp=75)["hypertension_risk"]
        for bp in range(100, 200, 10)
    ]
    by_age = [
        predict(HEALTHY, age=age)["hypertension_risk"] for age in range(20, 90, 5)
    ]

    assert by_pressure == sorted(by_pressure)
    assert by_age == sorted(by_age)


@pytest.mark.parametrize("disease, column, minimum", [
    ("diabetes", "diabetes_risk", 0.90),
    ("hypertension", "hypertension_risk", 0.75),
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
