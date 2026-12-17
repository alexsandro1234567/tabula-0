# TABULA-0 Result Submission Format

Schema version: `tabula0-submission-1`.

A result submission is a JSON object produced by `tabula.build_submission` or
by a compatible offline runner. It is used by the validator, by leaderboard
ingestion and by offline review. It is not a replacement for host-side
verification against hidden seeds.

## 1. Build and validate locally

```powershell
python -m tabula.cli submit --levels 4,8 --families T1,T2,T3,T5 --out submission.json
python -m tabula.cli validate --file submission.json
```

`submit` runs the random baseline unless `--url` points to an HTTP agent
endpoint. `--include-artifacts` exports the agent's own answers (T1
predictions, T2 assignment, T5 output).

Programmatic use:

```python
from tabula import build_submission, validate_submission

payload = build_submission(report, agent_name="my-agent", include_artifacts=True)
verdict = validate_submission(payload)
assert verdict["valid"], verdict["errors"]
```

## 2. Schema

```json
{
  "schema_version": "tabula0-submission-1",
  "benchmark": "TABULA-0",
  "agent": {
    "name": "my-agent",
    "metadata": {"families": ["T1", "T2"], "levels": [4, 8]}
  },
  "summary": {
    "n": 2,
    "tiers": {
      "T1": {"score": 1.0, "success": 1.0, "frontier": 4, "n": 1}
    },
    "meta": {},
    "overall": 0.6
  },
  "results": [
    {
      "task_id": "T1-4-0",
      "tier": "T1",
      "family": "mealy-identification",
      "level": 4,
      "score": 1.0,
      "success": true,
      "confidence": 1.0,
      "error": null,
      "artifact": [["..."]]
    }
  ]
}
```

Required result fields: `task_id`, `tier`, `family`, `level`, `score`,
`success`, `confidence`, `error`. `artifact` is optional. Allowed tiers are
`T1`, `T2`, `T3`, `T5` (T4 is an aggregate over results, not a result row).
Confidence is `null` or a number in `[0, 1]`.

## 3. Validation rules

`validate_submission(payload)` returns:

```json
{"valid": true, "errors": [], "warnings": [], "stats": {"n_results": 2, "tiers": ["T1"]}}
```

Checks:

1. Root is an object; `schema_version` and `benchmark` match; `agent.name` is
   a non-empty string.
2. No forbidden hidden keys anywhere in the payload: `planted`, `hidden`,
   `truth`, `sequence`, `machine`.
3. `results` is a non-empty list; every `task_id` is unique.
4. `tier` is known; `family` is a non-empty string; `level` is a non-negative
   integer.
5. `score` is a number in `[0, 1]`; `success` is boolean; `confidence` is
   `null` or in `[0, 1]`; `error` is `null` or a string.
6. Success/score consistency: `T1`, `T2`, `T5` succeed exactly at
   `score >= 1.0 - 1e-9`; `T3` succeeds at `score >= 0.85 - 1e-9`. For T3,
   missing the vault caps the score at `0.70`, while harvesting all food plus
   the vault guarantees at least `0.85` and ends the episode early.
7. Summary recomputation: `summary.n == len(results)`; every tier entry in
   `summary.tiers` must match the recomputed mean score, mean success, count
   and frontier (highest level with success rate at least 0.5); `overall`, if
   present, must be in `[0, 1]`.

The CLI exits with status 1 when validation fails.

## 4. Canonical summary computation

The validator recomputes tier statistics from rows and rounds score/success to
four decimals, matching `tabula.types.Report.summary()`. `summary.tiers` must
equal the recomputed dictionary exactly. Do not hand-edit `summary`; rebuild it
with `build_submission` or `summarize`.

## 5. Artifacts

Optional `artifact` contents are the agent's own answers:

- T1: `predictions`, one list of output symbols per test sequence;
- T2: `assignment`, one value per variable;
- T5: `output`, transformed stream.

Artifacts are useful for replay and audit. They must not contain hidden
instance data such as the planted assignment, hidden machine or source stream;
the validator rejects forbidden keys recursively.
