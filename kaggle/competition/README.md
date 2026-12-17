# TABULA-0 competition generator

This directory contains the standalone generator for the static TABULA-0
Community Prediction Competition (the public T1 Mealy-machine induction
edition). It requires Python 3.11+ and only uses the standard library plus the
repository's `tabula` package.

## Generate the competition CSVs

Run from the repository root with a secret seed that is **not** stored in the
repository:

```powershell
python -B kaggle/competition/generate_competition.py --seed "<secret>" --out <dir>
```

The generator writes four files to `<dir>`:

| File | Purpose |
|---|---|
| `train.csv` | 20 labeled machines (5 each at 3-6 states), 6 queries each = 120 rows |
| `test.csv` | 48 feature-only machines (8 each at 3-8 states), 6 queries each = 288 rows |
| `sample_submission.csv` | `id,target` placeholder with all-zero strings |
| `solution.csv` | `id,target,Usage`; 144 `Public` + 144 `Private` rows |

`solution.csv` is the private answer key for Kaggle scoring. Never commit it,
publish it, or upload it as participant data.

The same seed reproduces identical files; a different seed produces different
machines, traces, queries and targets. The generator does not print or store
the seed in the output files.

## Pages

`pages/` contains the English competition page text to paste into Kaggle:
`description.md`, `rules.md`, `evaluation.md` and `data-description.md`.
