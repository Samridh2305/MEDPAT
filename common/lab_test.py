# Standard test name -> other names seen on reports.
# Matching ignores case and punctuation (see extraction/normalizer.py).
# Tests that are easy to confuse with another one get their own entry, so that
# e.g. "Glycated Hemoglobin" can never be read as "Hemoglobin".
LAB_TEST_ALIASES = {
    # Blood count
    "Hemoglobin": ["Haemoglobin", "Hb", "Hgb"],
    "RBC": ["RBC Count", "Red Blood Cells", "Red Blood Cell Count",
            "Total RBC Count", "Erythrocyte Count", "Erythrocytes"],
    "WBC": ["WBC Count", "White Blood Cells", "White Blood Cell Count",
            "Total WBC Count", "Total Leucocyte Count", "Total Leukocyte Count",
            "Leucocyte Count", "Leukocyte Count", "Leukocytes", "TLC"],
    "Platelets": ["Platelet Count", "PLT", "Thrombocytes"],
    "MCV": ["Mean Corpuscular Volume"],
    "MCH": ["Mean Corpuscular Hemoglobin", "Mean Corpuscular Haemoglobin"],
    "MCHC": ["Mean Corpuscular Hemoglobin Concentration",
             "Mean Corpuscular Haemoglobin Concentration"],

    # Sugar
    "HbA1c": ["A1c", "Hb A1c", "Hemoglobin A1c", "Haemoglobin A1c",
              "Glycated Hemoglobin", "Glycated Haemoglobin",
              "Glycosylated Hemoglobin", "Glycosylated Haemoglobin",
              "Glycohemoglobin"],
    "Glucose": ["Blood Glucose", "Blood Sugar", "Fasting Glucose",
                "Glucose Fasting", "Fasting Blood Glucose",
                "Fasting Blood Sugar", "Blood Sugar Fasting",
                "Blood Glucose Fasting", "Fasting Plasma Glucose",
                "FBS", "FBG", "FPG", "Random Glucose", "Glucose Random",
                "Random Blood Sugar", "Random Blood Glucose", "RBS"],
    "Postprandial Glucose": ["PPBS", "Glucose PP", "Post Prandial Glucose",
                             "Postprandial Blood Sugar",
                             "Post Prandial Blood Sugar"],

    # Kidney
    "Creatinine": ["Blood Creatinine", "Creat"],
    "BUN": ["Blood Urea Nitrogen", "Urea Nitrogen"],
    "Urea": ["Blood Urea"],
    "Albumin": ["Alb"],
    "Urine Albumin/Creatinine Ratio": [
        "Albumin Creatinine Ratio", "Urine Albumin Creatinine Ratio",
        "Urinary Albumin Creatinine Ratio", "Microalbumin Creatinine Ratio",
        "Urine Microalbumin Creatinine Ratio", "ACR", "UACR"],
    "Urine Osmolality": ["Osmolality Urine", "Urinary Osmolality"],

    # Lipids
    "Total Cholesterol": ["Cholesterol", "Cholesterol Total"],
    "HDL Cholesterol": ["HDL", "HDL C", "Cholesterol HDL"],
    "LDL Cholesterol": ["LDL", "LDL C", "Cholesterol LDL",
                        "LDL Cholesterol Calculated", "LDL Cholesterol Direct"],
    "VLDL Cholesterol": ["VLDL", "VLDL C", "Cholesterol VLDL"],
    "Non-HDL Cholesterol": ["Non HDL", "Non HDL C"],
    "Triglycerides": ["Triglyceride", "TG", "Trigs"],
    "Apolipoprotein B": ["Apo B", "ApoB", "Apolipoprotein B100"],

    # Vitamins, iron, thyroid
    "Vitamin D": ["25 OH Vitamin D", "25 Hydroxy Vitamin D",
                  "25 Hydroxyvitamin D", "Vitamin D 25 Hydroxy",
                  "Vitamin D 25 OH", "Vitamin D Total",
                  "Vitamin D3 25 Hydroxy", "Total 25 Hydroxy Vitamin D"],
    "Vitamin B12": ["B12", "Cyanocobalamin"],
    "Ferritin": [],
    "TSH": ["Thyroid Stimulating Hormone"],
}

LAB_TESTS = list(LAB_TEST_ALIASES)

KNOWN_UNITS = {
    "g/dL",
    "mg/dL",
    "ng/mL",
    "%",
    "IU/L",
}
