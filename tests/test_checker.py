from pathlib import Path

import pytest

from checker import check, find_missing_required_facts


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("folder, expected", [
    ("supported", ["SUPPORTED", "SUPPORTED"]),
    ("unsupported", ["UNSUPPORTED"]),
    ("mixed", ["SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED"]),
])
def test_examples(folder, expected):
    reference = (EXAMPLES / folder / "reference.txt").read_text(encoding="utf-8")
    answer = (EXAMPLES / folder / "answer.txt").read_text(encoding="utf-8")
    results = check(reference, answer)
    assert [item["verdict"] for item in results] == expected
    for item in results:
        assert item["claim"] in answer
        assert item["reason"]
        if item["verdict"] == "UNSUPPORTED":
            assert item["evidence"] is None
        else:
            assert item["evidence"] in reference


@pytest.mark.parametrize("reference, answer, expected", [
    ("Returns are accepted within 14 days.", "Returns are accepted within 7 days.", "UNSUPPORTED"),
    ("Exchanges are accepted within 14 days.", "Returns are accepted within 30 days.", "UNSUPPORTED"),
    ("Returns are accepted within 14 days for members.",
     "Returns are accepted within 30 days for guests.", "UNSUPPORTED"),
    ("Returns are not accepted.", "Returns are accepted.", "CONTRADICTED"),
    ("Customers cannot exchange items.", "Customers can exchange items.", "CONTRADICTED"),
    ("A receipt is required.", "A receipt is optional.", "CONTRADICTED"),
    ("Returns are accepted only if items are unopened.", "Returns are accepted.", "UNSUPPORTED"),
    ("A balance of -5 is permitted.", "A balance of 5 is permitted.", "UNSUPPORTED"),
])
def test_scope_negation_and_limits(reference, answer, expected):
    assert [item["verdict"] for item in check(reference, answer)] == [expected]


def test_missing_requirements():
    reference = "Items must be unopened. A receipt is required. An account is not required."
    assert find_missing_required_facts(reference, "Items must be unopened.") == [
        "A receipt is required."
    ]


def test_extracts_bullets_and_independent_clauses():
    reference = "Returns are accepted. Exchanges are accepted. Gift wrapping is free."
    answer = "- Returns are accepted and exchanges are accepted.\n- Gift wrapping is free."
    assert [item["verdict"] for item in check(reference, answer)] == ["SUPPORTED"] * 3
