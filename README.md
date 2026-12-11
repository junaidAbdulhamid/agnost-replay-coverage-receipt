# Replay Coverage Receipt

An independent portfolio prototype inspired by [Agnost AI's self-maintaining evals](https://agnost.ai/evals/). Agnost already generates continuing eval coverage from traces, checks changes, and can propose a fix as a PR. This small local checker illustrates a complementary review question: **did both runs actually evaluate the exact cases and revisions the reviewer expected?** It does not generate evals, replay conversations, score outputs, connect to Agnost, or assert anything about Agnost's internal implementation.

## Run the museum demo

Requires Python 3.9+ and no packages or internet connection.

```sh
python3 check.py demo.json
python3 -m unittest -v
```

The candidate fixes the clay gallery hours and preserves the family pass answer. It breaks the large-print map answer, supplies a stale quiet-hour revision, and omits the sketching-policy case. Expected result: `HOLD` (exit 1), **3/5 matched**, **1 fixed, 1 preserved, 1 regression, 2 absent evidence**. An old passing score is not treated as a result for the frozen case revision. Both runs must contain exactly the manifest IDs; unexpected cases are listed and also hold the gate. No metrics are claimed for real agents or real museums.

## Input and decisions

Provide a JSON object containing `manifest`, `baseline` and `candidate` lists. Every row has a case `id` and immutable `revision`; IDs must be unique within each list. Manifest rows have `intent` of `must_keep` (baseline passed) or `must_fix` (baseline failed). Run rows have `result` of `PASS` or `FAIL`. Treat a revision as the identity of the entire case, including the input and scoring rules; revision values are supplied by the producer, not cryptographically verified here. Create the manifest before launching a comparison.

- `READY` (exit 0): exact coverage; all fixes pass and nothing required regresses.
- `HOLD` (exit 1): coverage mismatch, missing/stale evidence, contradictory baseline, regression, or unfixed case. A baseline contradiction prevents making a misleading improvement claim.
- Invalid input (exit 2): malformed JSON, unsupported schema, empty manifest, duplicate rows or field names, unreadable input.

Output is deterministic when the input arrays are reordered. Do not interpret `READY` as proof of real-world quality: it validates only supplied metadata and scores.
