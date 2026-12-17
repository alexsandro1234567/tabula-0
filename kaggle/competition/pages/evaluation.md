# Evaluation

Submissions are evaluated with Kaggle's built-in **Accuracy** metric. No custom metric code is used.

## Definition

For each test row, the prediction is **correct** if and only if the submitted `target` string exactly equals the hidden ground-truth output string for that row:

- same length as the row's `query`;
- same symbols in every position.

The score is the fraction of test rows that are exactly correct (higher is better):

```text
Accuracy = (# test rows with exact full-string match) / 288
```

A row whose predicted string differs in even one bit receives zero credit for that row. The score ranges from `0.0` to `1.0`.

## Public and private leaderboards

The hidden solution rows are split into:

- **Public**: 144 rows (24 machines, 4 machines at each state count 3-8);
- **Private**: 144 rows (24 machines, 4 machines at each state count 3-8).

The public leaderboard shows accuracy on the Public rows during the competition. The private leaderboard uses the Private rows and determines the final ranking.

## Submission format

Upload a CSV with exact header:

```text
id,target
```

- `id`: the test row ID from `test.csv`; include every test ID exactly once.
- `target`: a binary string of the same length as that row's `query` (for example `01011010`).
- `sample_submission.csv` contains placeholder all-zero strings of the correct lengths. It is only a format example and scores close to zero.

The competition closes one year after launch; the exact end date appears on the competition page.
