# TABULA-0 on Kaggle

This document describes the public TABULA-0 resources on Kaggle, the static
Community Prediction Competition (a fixed, zero-prize, one-year public edition
of the T1 Mealy-machine induction task), and how to turn the reference package
into a Kaggle code competition (open track), a hosted endpoint track
(Frontier), and an offline result-submission track. Kaggle features change over
time; the steps below use the usual *Datasets*, *Notebooks*, *Community
Competition* and *Code Competition* models. Where a feature is not available,
the equivalent hosted operation is noted.

## 0. Public resources

TABULA-0 uses the repository name on Kaggle under owner
[`alexsandro135jg`](https://www.kaggle.com/alexsandro135jg):

| Resource | Kaggle ID | URL |
|---|---|---|
| Dataset | `alexsandro135jg/tabula-0` | https://www.kaggle.com/datasets/alexsandro135jg/tabula-0 |
| Notebook | `alexsandro135jg/tabula-0` | https://www.kaggle.com/code/alexsandro135jg/tabula-0 |
| Competition | `tabula-0` | https://www.kaggle.com/competitions/tabula-0 |

The public dataset is a snapshot of this repository (`README.md`, `LICENSE`,
`tabula/`, `docs/`, `examples/`, `kaggle/`, `tests/`) plus
`data/dev_seed_public.txt`. It uses the **Apache-2.0** license and the public
development seed `0`; official evaluation seeds remain hidden.

The public notebook attaches the dataset, runs `run_selfcheck(seed=0)`,
compares the T3 reference planner with the random baseline, and evaluates the
random baseline on the reference ladder. Internet access is not required.

The public competition is a fixed T1 Mealy-machine prediction edition generated
with a separate secret seed. Its generated CSVs and `solution.csv` are **not**
stored in this repository; only the generator and page templates are shipped.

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

### 0.3 Community Prediction Competition (zero prize, one year)

TABULA-0 also has a public **Community Prediction Competition** at
`https://www.kaggle.com/competitions/tabula-0` (slug `tabula-0`). It is a
fixed, static prediction edition of the T1 Mealy-machine induction task and is
separate from the three official ladder tracks below.

**Kaggle platform limits (checked at preparation time):**

- Community Competitions are no-cost and self-service; anybody with a Kaggle
  account is eligible to host or enter one.
- Offering prizes is optional (up to $25,000 in value). This competition offers
  **zero prize**: prizes are disabled, so no `reward` is configured and
  `numPrizes` is 0. Prize configuration locks after launch.
- Kaggle has no "forever" or indefinite End Date for Community Competitions:
  the UI requires an End Date within one year of launch ("Pick a date within
  one year") and locks the date after launch for non-admin hosts. Kaggle's
  "Ongoing" Getting Started competitions are curated by Kaggle, and Kaggle
  Benchmarks are continuous leaderboards but not competitions. This edition
  therefore runs for one year.

**Competition data (`train.csv`, `test.csv`, `sample_submission.csv`,
`solution.csv`):**

- Each row is one held-out query sequence for a hidden minimal deterministic
  Mealy machine with 2 binary inputs, 2 binary outputs, `n_states` states (3-8)
  and an unknown initial state. The target is the exact output bit string.
- `observed_traces` is a JSON list of `[input, output]` pairs from reset: the
  full W-method suite `P·(I ∪ {ε})·W` plus transition traces `P·I`, built from
  a state cover `P` and greedy characterization set `W`.
- `train.csv`: 20 machines at states 3-6 (5 per size), 6 queries per machine =
  120 labeled rows. `test.csv`: 48 machines at states 3-8 (8 per size), 6
  queries per machine = 288 feature-only rows.
- Query length is `max(8, 2 * n_states)`; queries are distinct and none is a
  prefix of an observed trace. `solution.csv` marks 24 machines (4 per size)
  and 144 rows `Public`, and 24 machines / 144 rows `Private`.
- Scoring uses Kaggle's built-in **Accuracy** metric: a row is correct only if
  the whole predicted bit string exactly matches the hidden target.
  `sample_submission.csv` contains all-zero placeholder strings.

**Reproducible generator (seed supplied only via CLI):**

```powershell
python -B kaggle/competition/generate_competition.py --seed "<secret>" --out <dir>
```

The generator writes the four CSVs to `<dir>`; page templates live in
`kaggle/competition/pages/`. Generate into a private local folder outside the
repository (for example `D:\Nova pasta\tabula0-kaggle\competition`). The
secret competition seed, generated CSVs and `solution.csv` must never be
committed or uploaded as participant data. All generated machines and queries
can be replayed with an internal state-merging solver; that solver is not
shipped in this repository.

**Manual publication flow (host):**

1. Open `https://www.kaggle.com/competitions/new`, choose **Community
   Competition → Prediction / Machine Learning Competition**.
2. Title `TABULA-0`, slug `tabula-0`, visibility **Public**, join policy
   **Anyone**; leave **prizes disabled** (zero prize).
3. Upload `train.csv` and `test.csv` to the **Data** tab. Never upload
   `solution.csv` there.
4. Configure the built-in **Accuracy** metric with `solution.csv`
   (`id,target,Usage`) and `sample_submission.csv` (`id,target`).
5. Paste `description.md`, `rules.md`, `evaluation.md` and
   `data-description.md` from `kaggle/competition/pages/` into the
   corresponding pages.
6. Set the End Date to the latest date accepted within one year (for example,
   `2027-12-17` when launching on `2026-12-17`), test with the sample and
   perfect submissions, verify the launch checklist, and launch.

## 1. Three tracks

The public Community Prediction Competition in Section 0.3 is a companion
practice edition; the official capability ladder uses the three tracks below.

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
- [ ] Competition prizes stay disabled (zero prize) and the End Date stayed
      within Kaggle's one-year limit before launch.
- [ ] The competition seed, `solution.csv` and perfect test submission are
      never committed to the repository or uploaded as participant data.
