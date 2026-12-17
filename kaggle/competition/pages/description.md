# TABULA-0: Mealy Machine Induction

**TABULA-0** is a zero-pretrain capability ladder benchmark. This Community Competition is a fixed, public prediction edition of its **T1 induction** task: infer hidden finite-state machines from experiments and predict their exact outputs on held-out input sequences.

## The problem

Each machine in the data is a minimal deterministic **Mealy machine**:

- input alphabet `{0, 1}`: one input symbol is read per step;
- output alphabet `{0, 1}`: one output symbol is emitted per step;
- `n_states` internal states (from 3 to 8), with a fixed unknown initial state;
- for every state and input symbol, a hidden output symbol and next state.

Starting from its initial state, the machine reads an input string left to right. On each symbol it emits one output symbol and moves to the next state. Nothing is emitted before the first input symbol.

## What you are given

Rows are grouped by `machine_id`. For each machine, `observed_traces` is a JSON list of `[input, output]` experiments, all started from the machine's initial state. The `output` string is the exact sequence of output symbols emitted while reading `input`.

The experiments form a compact **W-method conformance suite** built from the hidden machine:

- a state cover `P`: one input string reaching each state from the initial state;
- a characterization set `W`: short input strings that distinguish every pair of states;
- all traces `P·W`, `P·{0,1}` and `P·{0,1}·W`, deduplicated and sorted by input length and value.

The states, transitions and outputs are not disclosed. Your job is to infer a machine consistent with the traces and use it to answer each row's `query`: predict `target`, the output string the machine emits on that held-out input string. Every query is a binary string of length `max(8, 2 * n_states)`, and no query is a prefix of an observed trace. An output string always has the same length as its query.

## Why this is a zero-pretrain test

The symbols carry no meaning, each machine is sampled independently, and the observed experiments are the only source of information about it. Memorized text cannot help: success depends on model-based induction and exact generalization from experiments. The full TABULA-0 benchmark evaluates interactive identification, construction, planning, open agency, memory and self-modeling; this competition isolates T1 in the standard CSV prediction format.

## Public resources

- Reference package and repository: https://github.com/alexsandro1234567/tabula-0
- Public dataset snapshot: https://www.kaggle.com/datasets/alexsandro135jg/tabula-0
- Interactive reference notebook: https://www.kaggle.com/code/alexsandro135jg/tabula-0

## Important notes

- This is a **zero-prize** community competition: no cash prizes, kudos, medals or other awards are offered. Leaderboards are for learning, benchmarking and recognition.
- This competition is a **fixed public edition** generated with its own seed, separate from the official TABULA-0 hidden evaluation seeds. Results here are not merged with the interactive benchmark ladder.
- The source code of the reference package is licensed under Apache-2.0; see the repository for details.
