"""Deterministic claim checking against a plain-text reference."""

from dataclasses import dataclass
from decimal import Decimal
import re
from typing import Literal, TypedDict

from utils import SCOPE, statements, tokens


Verdict = Literal["SUPPORTED", "PARTIALLY_SUPPORTED", "CONTRADICTED", "UNSUPPORTED"]


class Result(TypedDict):
    claim: str
    verdict: Verdict
    evidence: str | None
    reason: str


@dataclass(frozen=True)
class Statement:
    text: str
    words: tuple[str, ...]
    vocabulary: frozenset[str]


def index(text: str) -> list[Statement]:
    return [Statement(piece, words, frozenset(words))
            for piece in statements(text) if (words := tokens(piece))]


# Compare quantities only in matching policy frames with an explicit role.
QUANTITY = re.compile(
    r"\b(within|up to|at least|exactly|no more than|no later than) "
    r"(\d+(?:\.\d+)?) (day|week|hour|item)\b"
)
MODAL = re.compile(r"\b(may|must|is) (not )?(?=\w)")
REQUIREMENT = re.compile(r"\b(?:must|required|mandatory)\b", re.IGNORECASE)
OPTIONAL = re.compile(r"\b(?:is|are) (?:not required|not mandatory|optional)\b")


def contradiction(claim: Statement, source: Statement) -> str | None:
    left, right = " ".join(claim.words), " ".join(source.words)
    obligation, option = (right, left) if OPTIONAL.search(left) else (left, right)
    if OPTIONAL.search(option) and OPTIONAL.sub("is required", option) == obligation:
        return "The reference and answer disagree on whether this is required."

    left_modal, right_modal = MODAL.search(left), MODAL.search(right)
    if left_modal and right_modal:
        if (
            left_modal[1] != "must"
            and bool(left_modal[2]) != bool(right_modal[2])
            and MODAL.sub(r"\1 ", left, count=1) == MODAL.sub(r"\1 ", right, count=1)
            and not SCOPE.search(left)
            and not SCOPE.search(right)
            and "not" not in MODAL.sub(r"\1 ", left, count=1).split()
        ):
            return "The reference gives the opposite permission or states the opposite fact."

    left_values, right_values = QUANTITY.findall(left), QUANTITY.findall(right)
    if (
        len(left_values) == len(right_values) == 1
        and QUANTITY.sub(r"\1 <value> \3", left) == QUANTITY.sub(r"\1 <value> \3", right)
        and "not" not in claim.words
        and not SCOPE.search(left)
    ):
        operator, claimed, _ = left_values[0]
        claimed = Decimal(claimed)
        documented = Decimal(right_values[0][1])
        if (
            (operator == "exactly" and claimed != documented)
            or (operator == "at least" and claimed < documented)
            or (operator in {"within", "up to", "no more than", "no later than"}
                and claimed > documented)
        ):
            return "The claim exceeds or conflicts with the documented limit for the same rule."
    return None


def check(reference: str, answer: str) -> list[Result]:
    """Return claim verdicts and evidence excerpts in answer order."""
    sources = index(reference)
    results = []
    for claim in index(answer):
        candidates = [source for source in sources if claim.vocabulary & source.vocabulary]
        candidates.sort(key=lambda source: len(claim.vocabulary & source.vocabulary)
                        / len(claim.vocabulary | source.vocabulary), reverse=True)
        match = next((source for source in candidates if claim.words == source.words), None)
        conflict = next(((source, reason) for source in candidates
                         if (reason := contradiction(claim, source))), None)
        if match and conflict:
            verdict, evidence, reason = (
                "UNSUPPORTED", None, "The reference contains conflicting rules for this claim."
            )
        elif match:
            verdict, evidence, reason = "SUPPORTED", match.text, "The reference states the same rule."
        elif conflict:
            source, reason = conflict
            verdict, evidence = "CONTRADICTED", source.text
        else:
            core = re.split(r"\s+(?:via|with|using|by)\s+", claim.text,
                            maxsplit=1, flags=re.IGNORECASE)
            partial = next((source for source in candidates
                            if len(core) == 2 and tokens(core[0]) == source.words
                            and not SCOPE.search(claim.text)
                            and not re.search(r"\bnot\b", core[1], re.IGNORECASE)), None)
            if partial:
                verdict, evidence, reason = (
                    "PARTIALLY_SUPPORTED", partial.text,
                    "The reference states the main rule. The added detail has insufficient evidence."
                )
            else:
                verdict, evidence, reason = (
                    "UNSUPPORTED", None, "No reference statement verifies the claim under the same conditions."
                )
        results.append(Result(claim=claim.text, verdict=verdict, evidence=evidence, reason=reason))
    return results


def find_missing_required_facts(reference: str, answer: str) -> list[str]:
    """Return explicit reference requirements whose wording is absent from the answer."""
    answer_words = [piece.words for piece in index(answer)]
    return list(dict.fromkeys(
        piece.text for piece in index(reference)
        if REQUIREMENT.search(piece.text) and not OPTIONAL.search(" ".join(piece.words))
        and piece.words not in answer_words
    ))
