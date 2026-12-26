"""Turn a lab result into the model feature it belongs to, in training units."""
import re
from dataclasses import dataclass, field
from typing import Callable

Convert = Callable[[float], float]


def times(factor: float) -> Convert:
    return lambda value: value * factor


same = times(1)


@dataclass(frozen=True)
class FeatureSpec:
    feature: str
    # Plausible range in training units. Anything outside is treated as a
    # misread value or unit and is not used.
    low: float
    high: float
    # Cleaned unit -> conversion to the unit the models were trained on
    units: dict[str, Convert] = field(default_factory=dict)
    # Used when the report shows no unit
    default: Convert = same


CHOLESTEROL = {"mg/dl": same, "mmol/l": times(38.67)}

SPECS = {
    "Hemoglobin": FeatureSpec("hemoglobin", 2, 25, {
        "g/dl": same, "g%": same, "g/l": times(0.1), "mmol/l": times(1.611)}),
    "RBC": FeatureSpec("rbc", 0.5, 10, {
        "10^6/ul": same, "10^12/l": same, "/ul": times(1e-6)}),
    "WBC": FeatureSpec("wbc", 0.1, 500, {
        "10^3/ul": same, "10^9/l": same, "/ul": times(1e-3)}),
    "Glucose": FeatureSpec("glucose", 20, 1500, {
        "mg/dl": same, "mmol/l": times(18.016)}),
    "Creatinine": FeatureSpec("creatinine", 0.1, 25, {
        "mg/dl": same, "umol/l": times(1 / 88.42)}),
    "BUN": FeatureSpec("bun", 1, 250, {
        "mg/dl": same, "mmol/l": times(2.801)}),
    # Urea is reported whole; BUN counts only its nitrogen
    "Urea": FeatureSpec("bun", 1, 250, {
        "mg/dl": times(1 / 2.14), "mmol/l": times(2.801)},
        default=times(1 / 2.14)),
    "Albumin": FeatureSpec("albumin", 0.5, 8, {
        "g/dl": same, "g%": same, "g/l": times(0.1)}),
    "HbA1c": FeatureSpec("hba1c", 3, 20, {
        "%": same, "mmol/mol": lambda value: value * 0.0915 + 2.15}),
    "HDL Cholesterol": FeatureSpec("hdl", 5, 200, CHOLESTEROL),
    "LDL Cholesterol": FeatureSpec("ldl", 5, 800, CHOLESTEROL),
    "Total Cholesterol": FeatureSpec("cholesterol", 40, 1200, CHOLESTEROL),
    "Triglycerides": FeatureSpec("triglycerides", 10, 6000, {
        "mg/dl": same, "mmol/l": times(88.57)}),
    "Apolipoprotein B": FeatureSpec("apob", 10, 400, {
        "mg/dl": same, "g/l": times(100)}),
    "Urine Albumin/Creatinine Ratio": FeatureSpec(
        "urine_albumin_creatinine_ratio", 0, 100000, {
            "mg/g": same, "ug/mg": same, "mg/mmol": times(8.84)}),
    "Urine Osmolality": FeatureSpec("urine_osmolality", 20, 1600, {
        "mosm/kg": same, "mosmol/kg": same, "mmol/kg": same}),
    # The training data is in nmol/L; most reports use ng/mL
    "Vitamin D": FeatureSpec("vitamin_d", 2, 1000, {
        "nmol/l": same, "ng/ml": times(2.496)}, default=times(2.496)),
}


def clean_unit(unit: str) -> str:
    """Give the many spellings of a unit one form: "Mill/cumm" -> "10^6/ul"."""
    text = re.sub(r"\s+", "", unit.lower())
    text = text.replace("µ", "u").replace("μ", "u").replace("mcg", "ug")
    text = text.replace("³", "^3").replace("⁶", "^6").replace("⁹", "^9")
    text = text.replace("¹²", "^12")
    text = re.sub(r"(cumm|cmm|mm\^?3|mcl)$", "ul", text)
    text = re.sub(r"(litre|liter|ltr)$", "l", text)
    text = re.sub(r"^gms?(?=[/%])", "g", text)
    text = re.sub(r"^g/100ml$", "g/dl", text)
    text = re.sub(r"^[x×*]?10[\^*e]*(\d+)", r"10^\1", text)
    text = re.sub(r"^(millions?|mill?|m)/ul$", "10^6/ul", text)
    text = re.sub(r"^(thousands?|thou|k)/ul$", "10^3/ul", text)
    text = re.sub(r"^cells?/ul$", "/ul", text)
    return re.sub(r"h2o$", "", text)


def to_feature(
        test_name: str | None,
        value: float,
        unit: str | None,
) -> tuple[str, float] | None:
    """Return (feature, value in training units), or None if it can't be used."""
    spec = SPECS.get(test_name)
    if spec is None:
        return None

    if unit and unit.strip():
        convert = spec.units.get(clean_unit(unit))
        if convert is None:
            return None
    else:
        convert = spec.default

    converted = convert(value)
    if not spec.low <= converted <= spec.high:
        return None

    return spec.feature, converted
