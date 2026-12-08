"""Text boundaries and conservative normalization for English policy text."""

from decimal import Decimal
import re


BULLET = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+")
BOUNDARY = re.compile(r"(?<=[!?])\s+|(?<!\b[A-Z]\.)(?<=\.)\s+|\n+")
COMPOUND = re.compile(
    r";\s+|,?\s+and\s+(?=(?:the\s+)?[\w-]+\s+(?:can|may|must|is|are)\b)",
    re.IGNORECASE,
)
SCOPE = re.compile(r"\b(?:if|unless|when|except|only|provided|for)\b", re.IGNORECASE)
STOPWORDS = {"a", "an", "the"}
ALIASES = {
    "days": "day", "hours": "hour", "weeks": "week", "items": "item",
    "returns": "return", "exchanges": "exchange", "refunds": "refund",
    "customers": "customer", "members": "member", "guests": "guest",
    "receipts": "receipt", "replacements": "replacement",
}
NUMBER_WORDS = {
    word: str(value) for value, word in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve "
        "thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
    )
}
NUMBER_WORDS["thirty"] = "30"
TIME_AMOUNT = re.compile(r"\b(\w+(?:\.\d+)?) (day|week|hour)\b")
ACTIVE_PERMISSION = re.compile(
    r"^customer may (not )?(return|exchange) (item|any item|all item)(?=$| )"
)
ITEM_ELIGIBILITY = re.compile(
    r"^(.+? item) is (not )?eligible for (return|exchange|refund|replacement)$"
)
PASSIVE_PERMISSION = re.compile(
    r"^(.*?\bitem) may (not )?be (returned|exchanged)(?=$| )"
)
PASSIVE_ACTIONS = {"returned": "return", "exchanged": "exchange"}


def statements(text):
    """Split plain-text policy or answer prose into statements."""
    for part in BOUNDARY.split(BULLET.sub("", text.strip())):
        part = part.strip()
        if not part:
            continue
        # Keep possible shared conditions attached to compound statements.
        pieces = [part] if SCOPE.search(part) else COMPOUND.split(part)
        yield from (piece.strip() for piece in pieces if piece.strip())


def tokens(text):
    text = text.casefold().replace("’", "'")
    text = re.sub(r"\b(?:cannot|can't)\b", "may not", text)
    text = re.sub(r"\b(?:isn't|aren't)\b", "is not", text)
    text = re.sub(r"\b(?:can|is allowed to|are allowed to)\b", "may", text)
    text = re.sub(r"\b(?:is|are) (not )?(?:accepted|allowed|permitted)\b",
                  lambda match: "is " + (match[1] or "") + "permitted", text)
    text = re.sub(r"\b(?:is|are)\b", "is", text)
    words = re.findall(r"\d+(?:\.\d+)?|[^\W\d_]+|[%$€£<>/=+,\-]", text)
    normalized = " ".join(ALIASES.get(word, word) for word in words if word not in STOPWORDS)
    normalized = TIME_AMOUNT.sub(_time_amount, normalized)
    eligibility = ITEM_ELIGIBILITY.fullmatch(normalized)
    if eligibility:
        item, negation, action = eligibility.groups()
        normalized = f"{action} is {negation or ''}permitted for {item}"
    active = ACTIVE_PERMISSION.match(normalized)
    if active:
        negation, action, item = active.groups()
        scope = f" for {item}" if item != "item" else ""
        normalized = f"{action} is {negation or ''}permitted{normalized[active.end():]}{scope}"
    passive = PASSIVE_PERMISSION.match(normalized)
    if passive:
        item, negation, verb = passive.groups()
        action = PASSIVE_ACTIONS[verb]
        scope = f" for {item}" if item != "item" else ""
        normalized = f"{action} is {negation or ''}permitted{normalized[passive.end():]}{scope}"
    return tuple(normalized.split())


def _time_amount(match):
    amount, unit = match.groups()
    prefix = match.string[:match.start()].split()
    # Leave compound spelled-out numbers intact rather than converting a suffix.
    if prefix and prefix[-1] in {"and", "-"}:
        prefix = prefix[:-1]
    if prefix and (prefix[-1] in NUMBER_WORDS or prefix[-1] in {"hundred", "thousand"}):
        return match[0]
    amount = NUMBER_WORDS.get(amount, amount)
    if not re.fullmatch(r"\d+(?:\.\d+)?", amount):
        return match[0]
    value = Decimal(amount)
    if unit == "week":
        value *= 7
        unit = "day"
    number = format(value, "f")
    if "." in number:
        number = number.rstrip("0").rstrip(".")
    return f"{number} {unit}"
