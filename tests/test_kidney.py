import pytest

from ml.services.kidney_function import assess_kidney_function

ACR = "urine_albumin_creatinine_ratio"


# Worked by hand from the CKD-EPI 2021 equation
@pytest.mark.parametrize("creatinine, age, sex, egfr, category", [
    (0.7, 40, "female", 112, "G1"),
    (0.9, 40, "male", 111, "G1"),
    (1.8, 50, "female", 34, "G3b"),
    (1.8, 50, "male", 45, "G3a"),
    (9.0, 60, "male", 6, "G5"),
])
def test_egfr(creatinine, age, sex, egfr, category):
    result = assess_kidney_function({"creatinine": creatinine}, age, sex)
    assert (result["egfr"], result["egfr_category"]) == (egfr, category)


@pytest.mark.parametrize("labs, outside", [
    ({"creatinine": 0.8}, False),
    ({"creatinine": 2.0}, True),
    ({"creatinine": 0.8, ACR: 10}, False),
    ({"creatinine": 0.8, ACR: 30}, True),
    ({ACR: 500}, True),
])
def test_results_outside_the_healthy_range_are_flagged(labs, outside):
    result = assess_kidney_function(labs, 50, "female")
    assert result["outside_range"] is outside
    assert ("Ask a doctor" in result["summary"]) is outside


def test_kidney_failure_range_asks_for_prompt_contact():
    result = assess_kidney_function({"creatinine": 9.0}, 60, "male")
    assert "promptly" in result["summary"]


def test_no_kidney_labs():
    assert assess_kidney_function({"hba1c": 6}, 50, "male") is None
