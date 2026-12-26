import re

from rapidfuzz import fuzz

from common.lab_test import LAB_TEST_ALIASES

# Words that say how a test was done, not which test it is
NOISE_WORDS = {
    "serum", "plasma", "level", "levels", "value", "test", "edta",
    "whole", "s", "p",
}

# Results from these are not comparable with blood results
OTHER_SPECIMENS = {
    "urine", "urinary", "csf", "fluid", "stool", "sputum", "saliva",
}

MIN_FUZZY_SCORE = 90


def _key(name: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", name.lower()))


_NAMES = {
    _key(alias): test
    for test, aliases in LAB_TEST_ALIASES.items()
    for alias in [test, *aliases]
}


def _exact(key: str) -> str | None:
    if key in _NAMES:
        return _NAMES[key]

    words = [word for word in key.split() if word not in NOISE_WORDS]
    return _NAMES.get(" ".join(words))


def _without_brackets(raw_name: str) -> str | None:
    """Handle "Hemoglobin (Hb)": both parts must agree on the test."""
    inner = " ".join(re.findall(r"\(([^)]*)\)", raw_name))
    if not inner:
        return None

    test = _exact(_key(re.sub(r"\([^)]*\)", " ", raw_name)))
    inner_key = _key(inner)

    if set(inner_key.split()) <= NOISE_WORDS or _exact(inner_key) == test:
        return test
    return None


def _similar(key: str) -> tuple[str | None, float]:
    """Allow small typos in long words; short words and numbers must be equal."""
    words = key.split()
    best, best_score = None, 0.0

    for alias, test in _NAMES.items():
        alias_words = alias.split()
        if len(alias_words) != len(words):
            continue

        scores = [
            100.0 if word == other
            else fuzz.ratio(word, other)
            if min(len(word), len(other)) >= 7
            else 0.0
            for word, other in zip(words, alias_words)
        ]
        if scores and min(scores) > best_score:
            best, best_score = test, min(scores)

    return best, best_score


def normalize_test_name(
    raw_name: str,
) -> tuple[str | None, float]:

    key = _key(raw_name)

    test = _exact(key) or _without_brackets(raw_name)
    if test:
        return test, 1.0

    if OTHER_SPECIMENS & set(key.split()):
        return None, 0.0

    test, score = _similar(key)
    if score < MIN_FUZZY_SCORE:
        return None, score / 100

    return test, score / 100


def parse_reference_range(
    reference_range: str | None,
) -> tuple[float | None, float | None]:

    if not reference_range:
        return None, None

    match = re.search(
        r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)",
        reference_range,
    )

    if not match:
        return None, None

    return (
        float(match.group(1)),
        float(match.group(2)),
    )
