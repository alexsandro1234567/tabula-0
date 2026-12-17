# TABULA-0 on Kaggle

This document describes how to turn the reference package into a Kaggle code
competition (open track), a hosted endpoint track (Frontier), and an offline
result-submission track. Kaggle features change over time; the steps below use
the usual *Datasets*, *Notebooks* and *Code Competitions* model. Where a
feature is not available, the equivalent hosted operation is noted.

## 0. Public resources

TABULA-0 uses the repository name on Kaggle under owner
[`alexsandro135jg`](https://www.kaggle.com/alexsandro135jg):

| Resource | Kaggle ID | URL |
|---|---|---|
| Dataset | `alexsandro135jg/tabula-0` | https://www.kaggle.com/datasets/alexsandro135jg/tabula-0 |
| Notebook | `alexsandro135jg/tabula-0` | https://www.kaggle.com/code/alexsandro135jg/tabula-0 |

The public dataset is a snapshot of this repository (`README.md`, `LICENSE`,
`tabula/`, `docs/`, `examples/`, `kaggle/`, `tests/`) plus
`data/dev_seed_public.txt`. It uses the **Apache-2.0** license and the public
development seed `0`; official evaluation seeds remain hidden.

The public notebook attaches the dataset, runs `run_selfcheck(seed=0)`,
compares the T3 reference planner with the random baseline, and evaluates the
random baseline on the reference ladder. Internet access is not required.

### 0.1 Publishing or updating the dataset

Web upload (no CLI needed):

1. Create a zip archive whose **root** contains `README.md`, `LICENSE`,
   `tabula/`, `docs/`, `examples/`, `kaggle/`, `tests/` and `data/` (exclude
   `dataset-metadata.json`).
2. On Kaggle open **Create → New Dataset** (or
   <https://www.kaggle.com/datasets/create>), upload the zip, set the title to
   `TABULA-0` (slug `tabula-0`), add the subtitle
   `Zero-pretrain generator-native benchmark from AGI to ASI and beyond`, and
   select the **Apache 2.0** license.
3. Publish the dataset publicly.

With the Kaggle CLI and API credentials configured (`~/.kaggle/kaggle.json` or
`KAGGLE_USERNAME` + `KAGGLE_KEY`), keep `dataset-metadata.json` next to the
files and run:

```powershell
kaggle datasets create -p upload\dataset
kaggle datasets version -p upload\dataset -m "Update TABULA-0 package"
```

### 0.2 Publishing or updating the notebook

Import `tabula-0.ipynb` from the Kaggle notebook editor (or push it with the
CLI using `kernel-metadata.json` next to the notebook):

```powershell
kaggle kernels push -p upload\notebook
```

Attach the `alexsandro135jg/tabula-0` dataset as input, keep internet disabled,
and run the notebook. Its URL is
`https://www.kaggle.com/code/alexsandro135jg/tabula-0`.

## 1. Three tracks

| Track | Who participates | How it runs | Pros | Cons |
|---|---|---|---|---|
| **Open** | open weights, scaffolds, local agents | submitted notebook; trusted harness in the dataset; no internet | reproducible, auditable, cheap | excludes closed models |
| **Frontier** | any model via `POST /reset,/act,/meta` | hosted evaluation by organizers; logs published | accepts closed models; same protocol | requires terms and audit |
| **Result submission** | offline runs, local agents, research submissions | participant sends a validated `submission.json` | simple; works without Kaggle rerun | host must verify provenance and hidden seeds |

The Open and Frontier tracks are the official capability ladder. The result
submission format is the portable payload used by the validator, leaderboard
ingestion and offline review.

## 2. Open track (Code Competition)

### 2.1 Public dataset

Publish a Dataset `alexsandro135jg/tabula-0` (see Section 0) containing:

```text
tabula/                  # this package (trusted harness)
kaggle/submission_template.py
docs/PROTOCOL.md
docs/SUBMISSION.md
data/dev_seed_public.txt # public development seed
```

- The public seed generates only the **dev set**. It is never used for
  official evaluation.
- The dev set lets participants test the protocol and see their frontier on
  public levels. It contains no hidden answer keys.
- The harness and verifiers live in the dataset; the participant may read the
  generator but **cannot read the hidden evaluation seed** (it is not mounted
  in the submission sandbox; official evaluation is handled by the rerun host).

### 2.2 Submission notebook

The participant copies `kaggle/submission_template.py` and implements:

```python
class SubmittedAgent:
    def reset(self, spec): ...
    def act(self, observation): ...
    def meta(self, question): ...
```

The rest of the file is a local smoke test. In official evaluation only the
class is executed by the host against instances generated from the hidden seed
with budgets fixed in the rules.

### 2.3 Leaderboard

Primary metric vector:

```text
(FL_T1, FL_T2, FL_T3, FL_T5, self_model_score)
```

with tie-breaks by `overall_score` and query efficiency. The evaluation
notebook uses `tabula.scoring.summarize(report)` and publishes bootstrap
intervals. Publish a per-tier leaderboard in addition to the overall table so a
T1 specialist cannot hide T2/T3/T5 failures.

### 2.4 Operational steps

1. Create Dataset `alexsandro135jg/tabula-0` with the package and template.
2. Create a Code Competition; attach the Dataset; disable internet in the
   sandbox.
3. On the rerun host (outside the sandbox), draw the hidden seed, run
   `evaluate` per tier/level, and apply `gate_status` for seals.
4. Publish the FL vector and aggregate logs (without exposing seeds before the
   deadline).
5. After the deadline, publish seeds and per-instance results for audit.

## 3. Frontier track (API)

The participant registers a base URL and an access key (if required). The
contract is [`PROTOCOL.md`](PROTOCOL.md):

```text
POST {base}/reset  {"spec": ...}        -> {"ok": true}
POST {base}/act    {"observation": ...} -> {...}
POST {base}/meta   {"question": ...}    -> {...}
```

The hosted evaluator:

- generates instances with hidden seeds;
- calls the endpoint with timeout, rate and payload limits;
- records every request/response and can **replay** the sequence to confirm
  determinism or admitted nondeterminism;
- applies the same verifiers and publishes the same FL vector.

### 3.1 Threat model

- **Task leakage:** the endpoint sees tasks but not the master seed or other
  instances; seeds rotate. Terms forbid storing or training on evaluation
  instances.
- **Human/third-party answering:** rules define allowed resources; the track
  measures the endpoint system as a whole (including declared tools). Audit may
  require an architecture declaration.
- **Hardcoding:** fresh instances and reserved families reduce risk; canaries
  and anomalous-accuracy review catch the rest.
- **Denial of service/limits:** per-action timeout, call limits and
  token/payload budgets are fixed before evaluation.

## 4. Result submission track

A team can run the public or hidden harness locally and submit a JSON file
matching [`SUBMISSION.md`](SUBMISSION.md). The leaderboard ingestion service:

```powershell
python -m tabula.cli validate --file submission.json
```

validates schema, score ranges, hidden-key leakage, duplicate task IDs,
success/score consistency and recomputed summary statistics. For official
ranking, the host still owns the hidden seeds and verifiers; the submitted file
is evidence for audit/review, not a replacement for host verification.

## 5. Kaggle Benchmarks

For fast LLM comparison, T1/T2/T3/T5 can be exposed as benchmark tasks using
the same generator and verifier. Limitations: LLM benchmark evaluation is
usually non-interactive and limited to models available on the platform; the
full version needs interaction, budgets and closed models behind endpoints.
Use Kaggle Benchmarks as a storefront and the Frontier track as the official
closed-model measurement.

## 6. Integrity checklist

- [ ] Secret master seed and a public dev seed that is different.
- [ ] No official-level answer keys in the dev dataset.
- [ ] Verifiers run on the host, not in participant code.
- [ ] `meta()` runs on the host; never trust self-reported confidence without
      comparing it with the observed result.
- [ ] Per-episode time and memory limits are documented.
- [ ] API-track terms cover storage and training on instances.
- [ ] API logs support replay.
- [ ] Gate thresholds are frozen before submissions open.
- [ ] Result submissions are validated with `validate_submission` before
      ingestion.
