LAB_COLUMNS = [
    "SEQN",

    # CBC
    "LBXHGB",
    "LBXRBCSI",
    "LBXWBCSI",

    # Biochemistry
    "LBXSGL",
    "LBXSCR",
    "LBXSBU",
    "LBXSAL",

    # Diabetes
    "LBXGH",

    # Lipids (core only)
    "LBDHDD",
    "LBXTC",
]

LAB_RENAME_MAP = {
    # CBC
    "LBXHGB": "hemoglobin",
    "LBXRBCSI": "rbc",
    "LBXWBCSI": "wbc",

    # Biochemistry
    "LBXSGL": "glucose",
    "LBXSCR": "creatinine",
    "LBXSBU": "bun",
    "LBXSAL": "albumin",

    # Diabetes
    "LBXGH": "hba1c",

    # Lipids (core only)
    "LBDHDD": "hdl",
    "LBXTC": "cholesterol",
}

CLINICAL_RENAME_MAP = {
    "URDACT": "urine_albumin_creatinine_ratio",
    "URXOAV": "urine_osmolality",
    "LBXTR": "triglycerides",
    "LBDLDL": "ldl",
    "LBXAPB": "apob",
    "LBXVIDMS": "vitamin_d",
}

# The models only use what a report or the patient can provide.
# Each group is usually present or missing together on a report.
FEATURE_GROUPS = {
    "demographics": ["age", "gender"],
    "blood_pressure": ["avg_sys_bp", "avg_dia_bp"],
    "blood_count": ["hemoglobin", "rbc", "wbc"],
    "glucose": ["glucose"],
    "hba1c": ["hba1c"],
    "kidney": ["creatinine", "bun"],
    "albumin": ["albumin"],
    "cholesterol": ["hdl", "cholesterol"],
    "ldl_triglycerides": ["triglycerides", "ldl"],
    "apob": ["apob"],
    "urine_albumin": ["urine_albumin_creatinine_ratio"],
    "vitamin_d": ["vitamin_d"],
}

FEATURES = [
    feature
    for group in FEATURE_GROUPS.values()
    for feature in group
]
