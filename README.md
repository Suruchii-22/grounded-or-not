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
| `examples/scoped` | An equivalent return window is supported by two sentences, a claim that omits the unopened-item restriction is partially supported, and the claim that all items can be exchanged is contradicted by the clearance exception. |

## How it works

The checker uses deterministic rules so the same inputs produce reproducible verdicts, each decision has a readable reason, and tests can assert exact outcomes. It makes no network calls or API requests.

The claim extractor splits sentences, bullets, and a small set of compounds, keeping possible shared conditions attached. Normalization handles common permission phrasing, policy plurals, and equivalent intervals such as “two weeks” and “14 days”. For return, exchange, refund, and replacement permissions, the checker also reads explicit eligible populations and exclusions. It can link “This rule applies only to …” to the preceding permission in the same paragraph and quote both sentences. Token overlap ranks candidates, and the verdict rules determine whether the policy supports the claim.

| Verdict | Rule |
| --- | --- |
| `SUPPORTED` | The normalized rule and relevant qualifications match. |
| `PARTIALLY_SUPPORTED` | The policy supports the main action, but the answer adds an unverified detail or omits an explicit restriction. |
| `CONTRADICTED` | The policy excludes the claimed population, gives the opposite permission or requirement, or imposes an incompatible numeric limit. Numeric comparisons require the same topic and scope. |
| `UNSUPPORTED` | The checker found insufficient evidence for the claim. Conflicting matching evidence can also produce this verdict, with a reason that identifies the conflict. |

The omission check scans the entire reference for explicit requirements such as `must` or `required` and looks for their normalized wording in the answer. Use it when the answer is expected to cover the supplied reference's requirements.

## Tests

```sh
python -m pip install -r requirements.txt
python -m pytest
```

The tests exercise the examples and the CLI's JSON output. They also check that an exclusion stays with its own policy, that an explicitly excluded item contradicts a claim about all items, and that calendar and business days remain distinct.

## Known limitations

- Unfamiliar paraphrases, compound number words, and more complex time conversions can be missed. Sentence splitting is approximate, especially with abbreviations and line-wrapped prose.
- Scope rules cover explicit wording and a small set of known opposites. The checker may miss implicit exceptions, cross-paragraph references, or eligibility that depends on multiple conditions.
- The partial-support rule uses a small set of cue words. It can mistake a material condition for an added detail. The checker also leaves a shorter stated window unsupported because it may be presented as the complete policy.
- The omission report may include irrelevant requirements if the reference spans multiple topics. It can flag a requirement already covered in different words.

With more time, I'd measure verdict precision and recall on hand-labeled examples from policies outside returns and exchanges. That would show which rules generalize and where broader coverage would introduce errors.
