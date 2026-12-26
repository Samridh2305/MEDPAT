import pytest

from common.lab_test import LAB_TEST_ALIASES
from extraction.normalizer import normalize_test_name


@pytest.mark.parametrize("raw, expected", [
    ("HEMOGLOBIN", "Hemoglobin"),
    ("Hemoglobin (Hb)", "Hemoglobin"),
    ("Hemaglobin", "Hemoglobin"),
    ("Glycated Hemoglobin", "HbA1c"),
    ("Glycosylated Hemoglobin (HbA1c)", "HbA1c"),
    ("Mean Corpuscular Hemoglobin", "MCH"),
    ("MCHC", "MCHC"),
    ("Serum Creatinine", "Creatinine"),
    ("Creatinine, Serum", "Creatinine"),
    ("Blood Urea", "Urea"),
    ("Blood Urea Nitrogen (BUN)", "BUN"),
    ("Total Leucocyte Count (TLC)", "WBC"),
    ("HDL-Cholesterol", "HDL Cholesterol"),
    ("VLDL Cholesterol", "VLDL Cholesterol"),
    ("Non-HDL Cholesterol", "Non-HDL Cholesterol"),
    ("Triglycerdes", "Triglycerides"),
    ("Vitamin D (25-OH)", "Vitamin D"),
])
def test_known_names(raw, expected):
    assert normalize_test_name(raw)[0] == expected


@pytest.mark.parametrize("raw", [
    "Urine Glucose",
    "Glucose (Urine)",
    "Creatinine, Urine",
    "Creatine Kinase",
    "Creatinine Clearance",
    "Globulin",
    "Prealbumin",
    "Fetal Hemoglobin",
    "Vitamin B6",
    "1,25-Dihydroxy Vitamin D",
    "Cholesterol/HDL Ratio",
    "",
])
def test_other_tests_are_not_mistaken_for_known_ones(raw):
    assert normalize_test_name(raw)[0] is None


def test_every_alias_points_to_its_own_test():
    for test, aliases in LAB_TEST_ALIASES.items():
        for alias in [test, *aliases]:
            assert normalize_test_name(alias) == (test, 1.0)
