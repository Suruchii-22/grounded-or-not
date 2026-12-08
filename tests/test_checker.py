from pathlib import Path

import pytest

from checker import check, find_missing_required_facts


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


@pytest.mark.parametrize("folder, expected", [
    ("supported", ["SUPPORTED", "SUPPORTED"]),
    ("unsupported", ["UNSUPPORTED"]),
    ("mixed", ["SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED"]),
    ("scoped", ["SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED"]),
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
    ("Returns are permitted within 14 days.", "Customers may return items within two weeks.", "SUPPORTED"),
    ("Returns are permitted within twenty-one weeks.", "Returns are permitted within twenty seven days.", "UNSUPPORTED"),
    ("Returns are permitted within 14 business days.", "Returns are permitted within two weeks.", "UNSUPPORTED"),
    ("Returns are accepted within 14 days for members.",
     "Returns are accepted within 30 days for members.", "CONTRADICTED"),
    ("Refunds are permitted for members.", "Refunds are not allowed for members.", "CONTRADICTED"),
    ("Opened items aren't eligible for returns.", "Opened items may be returned within two weeks.", "CONTRADICTED"),
    ("Opened items are not eligible for returns.", "Returns are accepted.", "UNSUPPORTED"),
    ("Returns are accepted. Opened items are not eligible for returns.", "Returns are accepted.", "PARTIALLY_SUPPORTED"),
    ("Returns are accepted except for opened items.", "Opened items may be returned.", "CONTRADICTED"),
    ("Returns are accepted only for unopened items.", "Opened items may be returned.", "CONTRADICTED"),
    ("Returns are accepted only for gifts.", "Returns are accepted for unopened items.", "UNSUPPORTED"),
    ("Returns are accepted only if items are unopened.", "Unopened items may be returned.", "UNSUPPORTED"),
    ("Returns are accepted only if items are unopened.", "Opened items may be returned.", "CONTRADICTED"),
    ("Returns are accepted only for members.", "All items may be returned.", "UNSUPPORTED"),
    ("Returns are accepted for opened items. Opened items are not eligible for returns.",
     "Opened items may be returned.", "UNSUPPORTED"),
    ("Returns are accepted within 14 days. This rule applies only to unopened items.",
     "Returns are accepted within 30 days for unopened items.", "CONTRADICTED"),
    ("Returns are accepted within 14 days.\n\nThis rule applies only to unopened items.",
     "Returns are accepted within 14 days.", "SUPPORTED"),
    ("Returns are accepted. Exchanges are accepted. This rule applies only to unopened items.",
     "Returns are accepted.", "SUPPORTED"),
])
def test_scope_negation_and_limits(reference, answer, expected):
    assert [item["verdict"] for item in check(reference, answer)] == [expected]


def test_missing_requirements():
    reference = "Items must be unopened. A receipt is required. An account is not required."
    assert find_missing_required_facts(reference, "Items must be unopened.") == [
        "A receipt is required."
    ]


def test_scoped_example_quotes_both_sentences_for_the_supported_claim():
    reference = (
        "Returns are accepted within 14 days.\n"
        "This rule applies only to unopened items."
    )
    result, = check(reference, "Unopened items may be returned within two weeks.")
    assert result["verdict"] == "SUPPORTED"
    assert result["evidence"] == reference


def test_extracts_bullets_and_independent_clauses():
    reference = "Returns are accepted. Exchanges are accepted. Gift wrapping is free."
    answer = "- Returns are accepted and exchanges are accepted.\n- Gift wrapping is free."
    assert [item["verdict"] for item in check(reference, answer)] == ["SUPPORTED"] * 3
