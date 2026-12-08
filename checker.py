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

    @property
    def normalized(self) -> str:
        return " ".join(self.words)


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
PERMISSION = re.compile(
    r"^(return|exchange|refund|replacement) is (not )?permitted(?: (.+))?$"
)
QUALIFIER = re.compile(r"\b(only for|only if|except for|for|if|unless|when|provided) (.+)$")
RESTRICTION = re.compile(r"this (?:rule|policy|window) applies only to (.+)")
DISJOINT_SCOPES = {
    "opened item": "unopened item", "unopened item": "opened item",
    "member": "nonmember", "nonmember": "member",
}
ITEM_CONDITIONS = {"item is unopened": "opened item", "item is opened": "unopened item"}
UNIVERSAL_SCOPES = {"all item", "any item"}


@dataclass(frozen=True)
class Permission:
    action: str
    denied: bool
    detail: str
    qualifier: str
    scope: str


def permission(statement: Statement) -> Permission | None:
    match = PERMISSION.fullmatch(statement.normalized)
    if not match:
        return None
    action, negation, remainder = match.groups()
    detail = remainder or ""
    qualifier = QUALIFIER.search(detail)
    if qualifier:
        return Permission(action, bool(negation), detail[:qualifier.start()].rstrip(" ,"),
                          qualifier[1], qualifier[2])
    return Permission(action, bool(negation), detail, "", "")


def reference_index(reference: str) -> list[Statement]:
    """Attach explicit follow-up restrictions to the immediately preceding rule."""
    sources = []
    for paragraph in re.split(r"\r?\n[^\S\r\n]*\r?\n", reference):
        previous = None
        for current in index(paragraph):
            restriction = RESTRICTION.fullmatch(current.normalized)
            prior_rule = permission(previous) if previous else None
            if restriction and prior_rule and not prior_rule.denied and not prior_rule.qualifier:
                excerpt = re.search(
                    re.escape(previous.text) + r"\s+" + re.escape(current.text), paragraph
                )
                if excerpt:
                    words = previous.words + ("only", "for") + tuple(restriction[1].split())
                    sources[-1] = Statement(excerpt[0], words, frozenset(words))
            sources.append(current)
            previous = current
    return sources


def excluded_scope(claim: Permission, source: Permission) -> bool:
    """Detect a stated exclusion that applies to the claim's population."""
    if claim.denied or claim.action != source.action or claim.qualifier != "for":
        return False
    if source.denied and source.qualifier == "for" and not source.detail:
        excluded = source.scope
    elif not source.denied and source.qualifier == "except for" and (
        not source.detail or claim.detail == source.detail
    ):
        excluded = source.scope
    elif not source.denied and source.qualifier == "only for" and (
        not source.detail or claim.detail == source.detail
    ):
        excluded = DISJOINT_SCOPES.get(source.scope)
    elif not source.denied and source.qualifier == "only if" and (
        not source.detail or claim.detail == source.detail
    ):
        excluded = ITEM_CONDITIONS.get(source.scope)
    else:
        return False
    # Universal eligibility conflicts with an explicit population exclusion.
    return claim.scope == excluded or (
        claim.scope in UNIVERSAL_SCOPES
        and excluded is not None and excluded.endswith(" item")
    )


def contradiction(claim: Statement, source: Statement) -> str | None:
    left, right = claim.normalized, source.normalized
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

    claimed_rule, documented_rule = permission(claim), permission(source)
    if claimed_rule and documented_rule:
        if excluded_scope(claimed_rule, documented_rule):
            return "The reference explicitly excludes the population named in the claim."
        same_scope = (
            claimed_rule.qualifier in {"for", "only for"}
            and documented_rule.qualifier in {"for", "only for"}
            and claimed_rule.scope == documented_rule.scope
        )
        if same_scope and claimed_rule.action == documented_rule.action:
            if claimed_rule.detail == documented_rule.detail and (
                claimed_rule.denied != documented_rule.denied
            ) and claimed_rule.qualifier == documented_rule.qualifier == "for":
                return "The reference gives the opposite permission for the same population."
            if not claimed_rule.denied and not documented_rule.denied:
                return limit_conflict(claimed_rule.detail, documented_rule.detail)
    if not SCOPE.search(left) and not SCOPE.search(right):
        return limit_conflict(left, right)
    return None


def limit_conflict(left: str, right: str) -> str | None:
    left_values, right_values = QUANTITY.findall(left), QUANTITY.findall(right)
    if (
        len(left_values) == len(right_values) == 1
        and QUANTITY.sub(r"\1 <value> \3", left) == QUANTITY.sub(r"\1 <value> \3", right)
        and not {"not", "-", "+"}.intersection(left.split())
        and not {"-", "+"}.intersection(right.split())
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


def matches(claim: Statement, source: Statement) -> bool:
    if claim.words == source.words:
        return True
    left, right = permission(claim), permission(source)
    return bool(
        left and right and not left.denied and not right.denied
        and left.action == right.action and left.detail == right.detail
        and left.qualifier == "for" and right.qualifier == "only for" and left.scope == right.scope
    )


def omitted_restriction(claim: Statement, source: Statement, has_base_evidence: bool) -> bool:
    left, right = permission(claim), permission(source)
    return bool(
        left and right and not left.denied and not left.qualifier and left.action == right.action
        and (
            (has_base_evidence and right.denied and right.qualifier == "for" and not right.detail)
            or (not right.denied and right.qualifier in {"only for", "except for"}
                and left.detail == right.detail)
        )
    )


def check(reference: str, answer: str) -> list[Result]:
    """Return claim verdicts and evidence excerpts in answer order."""
    sources = reference_index(reference)
    results = []
    for claim in index(answer):
        candidates = [source for source in sources if claim.vocabulary & source.vocabulary]
        candidates.sort(key=lambda source: len(claim.vocabulary & source.vocabulary)
                        / len(claim.vocabulary | source.vocabulary), reverse=True)
        match = next((source for source in candidates if matches(claim, source)), None)
        conflict = next(((source, reason) for source in candidates
                         if (reason := contradiction(claim, source))), None)
        restriction = next((source for source in candidates
                            if omitted_restriction(claim, source, match is not None)), None)
        if match and conflict:
            verdict, evidence, reason = (
                "UNSUPPORTED", None, "The reference contains conflicting rules for this claim."
            )
        elif conflict:
            source, reason = conflict
            verdict, evidence = "CONTRADICTED", source.text
        elif restriction:
            verdict, evidence, reason = (
                "PARTIALLY_SUPPORTED", restriction.text,
                "The reference allows the main action with a restriction that the claim omits."
            )
        elif match:
            verdict, evidence, reason = "SUPPORTED", match.text, "The reference states the same rule."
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
