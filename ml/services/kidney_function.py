"""Kidney results by the standard KDIGO categories instead of a trained model."""
from ml.services.kidney_filtration_rate import calculate_egfr

# (lowest eGFR in the category, category, meaning)
EGFR_CATEGORIES = [
    (90, "G1", "normal or high"),
    (60, "G2", "mildly decreased, which is not kidney disease on its own"),
    (45, "G3a", "mildly to moderately decreased"),
    (30, "G3b", "moderately to severely decreased"),
    (15, "G4", "severely decreased"),
    (0, "G5", "very severely decreased"),
]


def assess_kidney_function(
        lab_values: dict,
        age: int,
        sex: str,
) -> dict | None:
    """Return eGFR and urine albumin findings, or None without either lab.

    lab_values holds creatinine in mg/dL and the urine albumin/creatinine
    ratio in mg/g, as returned by labs_to_features.
    """
    creatinine = lab_values.get("creatinine")
    albumin_ratio = lab_values.get("urine_albumin_creatinine_ratio")

    if creatinine is None and albumin_ratio is None:
        return None

    egfr = category = None
    findings = []
    outside_range = False

    if creatinine is not None:
        # Labs report eGFR as a whole number and grade that number
        egfr = round(float(calculate_egfr(
            creatinine, age, 1 if sex == "male" else 2
        )))
        category, meaning = next(
            (name, text) for lowest, name, text in EGFR_CATEGORIES
            if egfr >= lowest
        )
        findings.append(f"Kidney filtration is {meaning}.")
        outside_range |= egfr < 60

    if albumin_ratio is not None:
        if albumin_ratio < 30:
            findings.append("Urine albumin is normal to mildly increased.")
        elif albumin_ratio <= 300:
            findings.append("Urine albumin is moderately increased.")
        else:
            findings.append("Urine albumin is severely increased.")
        outside_range |= albumin_ratio >= 30

    if egfr is not None and egfr < 15:
        findings.append("Contact a doctor promptly about this result.")
    elif outside_range:
        findings.append(
            "Ask a doctor about repeating the test: kidney disease is only "
            "confirmed when results stay like this for 3 months or more."
        )
    elif albumin_ratio is None:
        findings.append(
            "Early kidney disease can still be present; a urine albumin test "
            "checks for that."
        )

    return {
        "egfr": egfr,
        "egfr_category": category,
        "urine_albumin_creatinine_ratio": albumin_ratio,
        "outside_range": outside_range,
        "summary": " ".join(findings),
    }
