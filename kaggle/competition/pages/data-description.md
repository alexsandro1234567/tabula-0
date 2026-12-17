# Data Description

## Files

| File | Rows | Machines | Description |
|---|---|---|---|
| `train.csv` | 120 | 20 | Labeled practice data: 5 machines at each `n_states` in {3, 4, 5, 6}, 6 queries per machine. Includes `target`. |
| `test.csv` | 288 | 48 | Feature-only evaluation data: 8 machines at each `n_states` in {3, 4, 5, 6, 7, 8}, 6 queries per machine. No `target` column. |
| `sample_submission.csv` | 288 | - | `id,target` template with all-zero placeholder strings matching each query length. |

Host-only scoring files (not visible to participants):

- `solution.csv`: `id,target,Usage`, where `Usage` is `Public` or `Private`.
- Public/Private split: 24 Public machines and 24 Private machines (4 of each per state count), giving 144 Public rows and 144 Private rows.

The train and test machines are disjoint.

## Columns

| Column | Description |
|---|---|
| `id` | Sequential row ID (`train_0001`... or `test_0001`...). Opaque; row order is shuffled. |
| `machine_id` | Machine key (`train_m01`... or `test_m01`...). Rows with the same `machine_id` share one hidden machine and the same `observed_traces`. |
| `n_states` | Number of states of the hidden minimal Mealy machine. |
| `n_inputs` | Number of input symbols, always `2`. |
| `n_outputs` | Number of output symbols, always `2`. |
| `observed_traces` | JSON list `[[input, output], ...]` of experiments from the initial state. Inputs and outputs are binary strings of equal length. Sorted by `(len(input), input)`. |
| `query` | Held-out binary input string of length `max(8, 2 * n_states)`. |
| `target` | Ground-truth output string for `query`, same length as `query`. Present only in `train.csv` (and in the hidden solution for test rows). |

## Traces

For each machine, `observed_traces` is a complete W-method conformance suite:

1. `P` is a state cover: for every state, one shortest input string reaching it from the initial state.
2. `W` is a characterization set: a small collection of input strings that distinguishes every pair of states by their output behavior.
3. Trace inputs are all distinct non-empty strings in `{p+w, p+x, p+x+w : p in P, x in {0,1}, w in W}` (with duplicate inputs removed and the empty input omitted).

Every trace starts from reset (the initial state). Nothing is emitted before the first input symbol. The hidden state tables are not provided.

## Queries

For each machine, 6 distinct query strings are sampled uniformly from `{0,1}^L`, where `L = max(8, 2 * n_states)`. A sampled string is rejected if it is a prefix of any observed trace input, so no query is fully answered by a single trace. For `n_states = 3, 4` the query length is 8; for `n_states = 5, 6, 7, 8` it is 10, 12, 14, 16 respectively.

## Generation

Each machine is sampled independently with a deterministic seed as a minimal deterministic Mealy machine with 2 inputs, 2 outputs and binary transition/output symbols. The query and split assignments are also derived deterministically from the competition seed. The competition seed is separate from the official TABULA-0 hidden evaluation seeds.

## Missing values and external data

There are no missing values. No external data is required; all information needed for the hidden targets is contained in the observed traces of the corresponding machine.
