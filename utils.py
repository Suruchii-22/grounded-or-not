"""Text boundaries and conservative normalization for English policy text."""

import re


BULLET = re.compile(r"(?m)^\s*(?:[-*•]|\d+[.)])\s+")
BOUNDARY = re.compile(r"(?<=[!?])\s+|(?<!\b[A-Z]\.)(?<=\.)\s+|\n+")
COMPOUND = re.compile(
    r";\s+|,?\s+and\s+(?=(?:the\s+)?[\w-]+\s+(?:can|may|must|is|are)\b)",
    re.IGNORECASE,
)
SCOPE = re.compile(r"\b(?:if|unless|when|except|only|provided|for)\b", re.IGNORECASE)
STOPWORDS = {"a", "an", "the"}
ALIASES = {"days": "day", "hours": "hour", "weeks": "week", "items": "item",
           "returns": "return", "exchanges": "exchange", "refunds": "refund",
           "customers": "customer"}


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
    text = re.sub(r"\b(?:can|is allowed to|are allowed to)\b", "may", text)
    text = re.sub(r"\b(?:is|are) (not )?(?:accepted|allowed|permitted)\b",
                  lambda match: "is " + (match[1] or "") + "permitted", text)
    text = re.sub(r"\b(?:is|are)\b", "is", text)
    words = re.findall(r"\d+(?:\.\d+)?|[^\W\d_]+|[%$€£<>/=+,\-]", text)
    return tuple(ALIASES.get(word, word) for word in words if word not in STOPWORDS)
