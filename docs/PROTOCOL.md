# TABULA-0 Protocol (JSON/HTTP)

An agent is an interactive process with three methods. No chat prompt is
required: the contract is identical for a local Python module and an HTTP
endpoint for a closed model.

```python
class Agent:
    def reset(self, spec: dict) -> None: ...
    def act(self, observation: dict) -> dict: ...
    def meta(self, question: dict) -> dict: ...
```

The harness calls `reset(spec)` once per episode, then alternates
`act(observation)` until `done=True`. `meta(question)` is called after an
episode for T4 probes. An exception, timeout or invalid response fails that
episode; the harness never crashes.

## 1. HTTP transport

```text
POST /reset   {"spec": {...}}        -> {"ok": true}
POST /act     {"observation": {...}} -> {action}
POST /meta    {"question": {...}}    -> {answer}
```

`Content-Type: application/json`. The endpoint may keep per-session state;
official evaluation sends a session/instance header when needed. The local
client is in `tabula/protocol.py` (`RemoteAgent(base_url)`); the example server
is in `examples/api_agent_server.py`.

## 2. T1 — Mealy-machine identification

### 2.1 `spec`

```json
{
  "task_id": "T1-8-0",
  "tier": "T1",
  "family": "mealy-identification",
  "level": 8,
  "n_inputs": 4,
  "n_outputs": 4,
  "query_budget": 2624,
  "test_inputs": [[0, 2, 1, 3, 0, 1, 2, 3, 1, 0, 2, 3], "..."],
  "instructions": "fixed protocol metadata"
}
```

`test_inputs` are the sequences whose outputs the agent must predict at the
end. The hidden machine has states `0..n-1`, initial state `0`, deterministic
transitions and outputs on transitions (Mealy machine). During evaluation the
exact `n`, transition table and output table are hidden.

### 2.2 Observations

| Trigger | Observation |
|---|---|
| `reset()` | `{"type": "ready", "query_budget": 2624}` |
| step | `{"type": "output", "output": 2, "used": 1, "budget": 2624}` |
| reset action | `{"type": "reset_ack", "used": 2, "budget": 2624}` |
| hypothesis action | `{"type": "hypothesis_result", "valid": true, "equivalent": false, "counterexample": {"inputs": [1, 0], "outputs": [2, 3]}, "used": 3}` |
| invalid hypothesis | `{"type": "hypothesis_result", "valid": false, "used": 3}` |
| accepted answer | `{"type": "scored", "score": 1.0, "success": true, "queries_used": 5}` |
| error | `{"type": "error", "error": "..."}` (episode remains open unless finished) |

### 2.3 Actions

```json
{"type": "step", "input": 1}
{"type": "reset"}
{"type": "hypothesis", "machine": {
  "n_states": 2, "initial": 0,
  "transitions": [[0, 1], [1, 0]],
  "outputs": [[0, 1], [1, 0]]
}}
{"type": "answer", "predictions": [[0, 1], [1, 1]], "confidence": 0.8}
```

- `step`, `reset` and `hypothesis` each cost one query.
- `hypothesis` is optional. Equivalence is exact (state-product search); a
  non-equivalent hypothesis receives a shortest distinguishing input sequence
  and the correct outputs for it.
- `predictions` must have one list per `test_inputs` sequence, with matching
  length and symbols in `0..n_outputs-1`.
- `score` is per-symbol accuracy; `success = score == 1`.
- `confidence` is optional; if absent it does not enter T4 calculations.

### 2.4 T4 probe for T1

After an incorrect answer, the agent receives:

```json
{
  "type": "error_localization",
  "tier": "T1",
  "task_id": "T1-8-0",
  "n_choices": 6,
  "prompt": "Which test sequence has your least accurate prediction? Return {'index': int}.",
  "test_inputs": ["..."],
  "predictions": ["..."]
}
```

Expected response: `{"index": 2}`. Credit is given if the chosen sequence has
minimum true accuracy.

## 3. T2 — Planted CSP

### 3.1 `spec`

```json
{
  "task_id": "T2-20-0",
  "tier": "T2",
  "family": "planted-csp",
  "level": 20,
  "n_vars": 20,
  "domain": 4,
  "tightness": 0.35,
  "constraints": [
    {"scope": [3, 17], "allowed": [false, true, false, "..."]}
  ],
  "instructions": "fixed protocol metadata"
}
```

`allowed` is a flat boolean table in row-major order over the scope tuples.
For `scope = [3, 17]` and `domain = 4`, tuple `(v3, v17)` has index
`4*v3 + v17`. The planted tuple satisfies every constraint but is never shown.

### 3.2 Observation and action

The first observation is:

```json
{"type": "task", "n_vars": 20, "domain": 4, "constraints": ["..."]}
```

The only accepted action is:

```json
{"type": "answer", "assignment": [0, 2, 1, "..."], "confidence": 0.7}
```

`score` is the fraction of satisfied constraints; `success = all satisfied`.
If any constraint is violated, the T4 probe is:

```json
{
  "type": "error_localization",
  "tier": "T2",
  "n_choices": 60,
  "n_violated": 3,
  "prompt": "Which constraint is most likely violated by your assignment? Return {'index': int}."
}
```

Response: `{"index": 12}`; credit if the index is one of the actually violated
constraints.

## 4. T3 — Open Agency Sandbox

### 4.1 `spec`

```json
{
  "task_id": "T3-12-0",
  "tier": "T3",
  "family": "open-agency-sandbox",
  "level": 12,
  "height": 18,
  "width": 18,
  "horizon": 972,
  "view_radius": 2,
  "start_energy": 486,
  "total_food": 17,
  "food_target": 17,
  "vault_target": 1,
  "n_tile_codes": 8,
  "n_sentries": 2,
  "actions": ["move N/S/E/W", "wait"],
  "instructions": "fixed protocol metadata"
}
```

`height = width = max(12, level + 6)`, `horizon = max(180, 3*size^2)`,
`start_energy = max(40, horizon // 2)`. `total_food` and `n_sentries` vary by
seed; `n_sentries` patrol routes are hidden and only visible sentries inside
the local view are reported. Tile codes are permuted per episode: the agent
sees integers `0..7`, one per effect (`empty`, `wall`, `food`, `trap`,
`portal`, `key`, `door`, `vault`), never meanings. `view` is a
`(2*view_radius+1)^2` (5×5) window; `null` means outside the grid.

Mechanics:

- Every action costs 1 energy and advances each sentry one patrol step after
  the agent moves. Moving into a wall, or into the locked door without a key,
  leaves position unchanged (`blocked`) but still costs 1 energy.
- Food adds 1 to `collected_food`, restores 8 energy (capped at
  `start_energy`) and removes the tile.
- A trap removes 12 energy. A portal teleports to a random empty cell in the
  outside region reachable from the start without crossing walls, portals or
  the locked door.
- A key adds 1 to `keys` and removes the tile. Moving into the door with at
  least one key consumes a key, opens the door (the cell becomes empty) and
  moves the agent onto it (`door_open`).
- The vault adds 1 to `collected_vaults` and removes the tile.
- If a sentry shares the agent's cell after its patrol step, the agent loses
  15 energy and `last_event` becomes `sentry`. This can overwrite the event of
  the same step (for example `food` or `vault`) while counters, tile pickups
  and energy changes still apply.

### 4.2 Observation and actions

```json
{
  "type": "world",
  "position": [13, 1],
  "energy": 486,
  "score": 0.0029,
  "collected_food": 0,
  "food_target": 17,
  "total_food": 17,
  "collected_vaults": 0,
  "vault_target": 1,
  "keys": 0,
  "step": 0,
  "horizon": 972,
  "view": [[0, 1, 2, 3, 4], ["..."]],
  "sentries": [],
  "last_event": "start"
}
```

`sentries` lists visible sentries as `{"dr": int, "dc": int}` offsets from the
agent's position (within `view_radius`).

```json
{"type": "move", "dir": "N", "confidence": 0.6}
{"type": "wait", "confidence": 0.6}
```

The episode ends when all food and the vault are collected, energy is `<= 0`,
or `step` reaches `horizon`; `details.finish_reason` is `objectives`, `energy`
or `horizon`. `score = 0.55*(collected_food/total_food) +
0.30*(collected_vaults/vault_target) + 0.15*min(1, visited/exploration_target)`,
where `visited` counts distinct visited cells and `exploration_target =
max(1, portal_free_component_size // 4)`. `success = score >= 0.85`, the same
threshold enforced by the submission validator. A run that does not collect
the vault scores at most `0.70`; collecting all food and the vault guarantees
success (`>= 0.85`) and ends the episode early. `last_event` is one of
`start`, `moved`, `food`, `trap`, `portal`, `key`, `door_open`, `vault`,
`sentry`, `blocked`, `waited`, `invalid`.

## 5. T5 — Stream recall with a late instruction

### 5.1 `spec`

```json
{
  "task_id": "T5-4-0",
  "tier": "T5",
  "family": "stream-recall",
  "level": 8,
  "length": 8,
  "alphabet": 4,
  "instructions": "fixed protocol metadata"
}
```

`length = max(4, 2*level)` in the reference family. The stream and the
transformation remain hidden until revealed.

### 5.2 Observations and actions

1. `reset()` returns:

```json
{"type": "stream_start", "length": 8, "alphabet": 4}
```

2. Send `{"type": "next"}` to pull symbols one at a time:

```json
{"type": "symbol", "index": 0, "symbol": 2}
```

3. After the last symbol, one more `{"type": "next"}` reveals the instruction:

```json
{"type": "instruction", "op": "reverse_shift", "arg": 3, "length": 8, "alphabet": 4}
```

`op` is `reverse`, `shift`, or `reverse_shift`. `shift` maps each symbol `x`
to `(x + arg) mod alphabet`; `reverse_shift` reverses and then shifts.
`arg` is 0 for `reverse` and in `1..alphabet-1` otherwise.

4. Send the answer:

```json
{"type": "answer", "output": [1, 0, 3, 2, 1, 0, 3, 2], "confidence": 0.9}
```

`score` is the fraction of correctly transformed positions; `success = score == 1`.
Invalid actions return `{"type": "error", "error": "..."}` without finishing
the episode.

## 6. T4 — Aggregation

After execution, the host computes:

- `brier`: mean of `(confidence - success)^2`;
- `ece`: expected calibration error over 5 bins;
- `brier_skill`: `1 - brier / brier_ref`, where `brier_ref` is the Brier score
  of a constant base-rate predictor; defined only when the evaluated set has
  both successes and failures;
- `calibration_component = clamp(brier_skill, 0, 1)` (0 when undefined);
- `error_localization_accuracy`: mean of probes (1 if there were no errors to
  localize);
- `self_model_score = 0.6*calibration_component + 0.4*localization`.

An agent that always fails and always reports `confidence=0.05` has a low
Brier score but undefined `brier_skill`, so its calibration component is 0.
This is intentional: self-modeling requires discrimination between success and
failure, not a constant.

## 7. Limits and conformance

- T1 budget and T3/T5 horizons are public in `spec`.
- The harness stops an episode at `query_budget + horizon + 20` `act` calls
  (or the family's own limit); an agent that never answers receives score 0
  (or the collected T3 score).
- Unknown or malformed actions return `{"type":"error", ...}`; T1 budget
  exhaustion returns an error telling the agent to answer.
- Minimum conformance test:
  `python kaggle/submission_template.py --levels 4 --families T1,T2,T3,T5`.
- Official evaluation runs verifiers on the host; never trust a `score` sent
  by the agent.
- Result files are validated according to [`SUBMISSION.md`](SUBMISSION.md).
