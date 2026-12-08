# Grounded or Not

Grounded or Not checks an AI-generated support answer against a plain-text policy. It returns one verdict per extracted claim with a reason and, where available, an excerpt from the policy.

[Open the live demo](https://suruchii-22.github.io/grounded-or-not/) to try the same Python checker in the browser. The reference and answer are processed in the browser.

## Run it

Use Python 3.10 or newer. The CLI uses only the Python standard library. From the repository root, run the mixed example with one command.

```sh
python grounded.py examples/mixed/reference.txt examples/mixed/answer.txt --missing
```

Use your own UTF-8 text files by passing their paths in reference-then-answer order. The default output is a JSON array of claim objects. With `--missing`, the CLI returns an object containing that array and a `missing_required_facts` array.

```json
{
  "claim": "Exchanges are accepted within 30 days.",
  "verdict": "CONTRADICTED",
  "evidence": "Exchanges are accepted within 14 days.",
  "reason": "The claim exceeds or conflicts with the documented limit for the same rule."
}
```

In Python, call `checker.check(reference, answer)` with two strings. The optional omission check is also available as `checker.find_missing_required_facts(reference, answer)`.

## Examples

| Folder | Expected claim verdicts |
| --- | --- |
| `examples/supported` | Both claims are supported. |
| `examples/unsupported` | The gift-wrapping claim is unsupported. |
| `examples/mixed` | The return window is supported, the refund claim is partially supported, and the exchange window is contradicted. The omission check also flags two missing requirements. |

## How it works

The checker uses deterministic rules so the same inputs produce reproducible verdicts, each decision has a readable reason, and tests can assert exact outcomes. It makes no network calls or API requests.

The claim extractor splits sentences, bullets, and a small set of compounds, keeping possible shared conditions attached. Reference statements and claims go through the same normalization, including tokenization, article removal, and a small map for policy plurals. The checker ranks candidate reference statements by token overlap, then applies these rules.

| Verdict | Rule |
| --- | --- |
| `SUPPORTED` | The normalized claim matches the normalized reference statement. |
| `PARTIALLY_SUPPORTED` | The main statement matches and an added method, means, or accompaniment has no verifying evidence. |
| `CONTRADICTED` | The same rule has opposite polarity, explicitly disagrees on whether something is required, or contains an incompatible numeric limit. For instance, a 30-day exchange window exceeds a 14-day window. Topic and scope must match for numeric comparison. |
| `UNSUPPORTED` | The checker found insufficient evidence for the claim. Conflicting matching evidence can also produce this verdict, with a reason that identifies the conflict. |

The omission check scans the entire reference for explicit requirements such as `must` or `required` and looks for their normalized wording in the answer. Use it when the answer is expected to cover the supplied reference's requirements.

## Tests

```sh
python -m pip install -r requirements.txt
python -m pytest
```

The tests exercise all three examples, the CLI's JSON output, and edge cases involving negation, scope, limits, and optional requirements.

## Known limitations

- Paraphrases, equivalent units, and facts spread across sentences can be missed. Sentence splitting is approximate, especially with abbreviations and line-wrapped prose.
- The checker can miss contradictions involving exceptions, qualifiers, and mutually exclusive conditions. It keeps scope words and uses conservative rules when a condition might change the meaning.
- The partial-support rule uses a small set of cue words. It may treat a material condition as added detail. Optional requirements and contradictions expressed through broader paraphrases may also be missed.
- The omission report may include irrelevant requirements if the reference spans multiple topics. It can flag a requirement already covered in different words.

The first change I'd make is to build a hand-labeled set of scoped policies and use it to improve how the checker matches conditions and exceptions.
