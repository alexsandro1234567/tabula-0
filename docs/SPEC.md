# TABULA-0 Specification

Version 0.1 — executable reference package. Language: en-US.

## 1. One-sentence definition

**TABULA-0** is a generative, interactive evaluation ladder that measures
learning, construction, agency, memory and functional self-modeling in formal
worlds created on the fly, with unbounded difficulty and objective
verification.

It is built around five questions:

1. Can a system infer a hidden regularity it has never seen, by interacting?
2. Can it build a verifiable artifact in a search space too large for manual
   search?
3. Can it act toward its own goals in a partially observable world with hidden
   rules and a finite budget?
4. Can it retain and compose information across time?
5. Can it monitor and report on its own behavior in a calibrated way?

## 2. What TABULA-0 is not

- **Not a fixed exam with an internet answer key.** Instances are generated
  from seeds; the evaluation master seed is secret during evaluation and
  published afterward for audit.
- **Not a facts or frontier-math benchmark.** Those measure crystallized
  knowledge. FrontierMath-style static problem sets are useful for open and
  closed models, but they are not designed for zero-pretrain evaluation.
  ARC-AGI-3 is the interactive-novelty lineage that TABULA-0 radicalizes.
- **Not a proof of phenomenal consciousness.** T4 measures functional
  self-modeling: observable monitoring and prediction of one's own behavior.
- **Not a natural-language exam.** Hard tiers use structured JSON channels:
  symbols, tables, actions and states. No free-form text and no encyclopedic
  knowledge give a shortcut.

## 3. Formal model

- A generator `G(family, level, seed)` produces an **episode** `x`.
- An episode has a public part `spec(x)`, a hidden state `h(x)`, and a
  verifier `V(x, ·)` returning `score in [0, 1]` and `success in {0, 1}`.
- The agent sees only `spec(x)` and observations; it never sees `h(x)`.
- Interaction is `reset -> (action, observation)* -> result`.
- Evaluation returns a profile per tier (`T1, T2, T3, T5, T4`), not a single
  opaque number.
- Each family has an integer **level** `L >= 1` and a budget (queries, steps,
  or time). Increasing `L` increases difficulty without changing the
  interface.

### 3.1 Agent protocol

```text
reset(spec)                      # start the episode
act(observation) -> action       # interaction loop
meta(question) -> answer         # self-model probes (T4)
```

The full JSON contract is in [`PROTOCOL.md`](PROTOCOL.md). The same contract
can be exposed over HTTP:

```text
POST /reset {"spec": {...}}        -> {"ok": true}
POST /act   {"observation": {...}} -> {...}
POST /meta  {"question": {...}}    -> {...}
```

This supports open-weight agents in a local/offline sandbox and closed models
behind an endpoint without adapting the benchmark to a tokenizer or chat
format.

## 4. Design principles

### 4.1 Zero-pretrain native

1. **Novelty by seed:** every instance is fresh; there is no fixed answer set
   to memorize.
2. **Meaningless symbols:** alphabets, tile codes, relation tables, streams
   and state labels are randomized per episode.
3. **In-episode learning:** performance depends on experiments and inference
   performed in the episode, not on encyclopedia memory.
4. **Pretraining ablation:** for each family, compare (a) an agent trained only
   on the public generator, (b) the same agent with web pretraining, and (c) a
   random baseline. The **Pretraining Reliance Index** measures the gain
   attributable to text pretraining; healthy families show a small gain and a
   from-scratch agent above chance.
5. **Symbol-renaming test:** permuting symbols must not change difficulty
   drastically. A large change indicates surface-pattern reliance.

### 4.2 Outside the LLM shape

- No natural-language questions in hard tiers.
- The output is an action or verifiable artifact (prediction, assignment,
  transformed stream, certificate), not an essay.
- Agents may use tools and write code in their scaffold; the evaluated object
  is the whole agent system, not next-token chat behavior.
- No dependence on a tokenizer, context-window size or chat template.

### 4.3 Verifiability

Every episode has a solution guaranteed by construction and a cheap verifier:

- T1: the hidden machine exists; predictions are compared with exact outputs.
- T2: the planted assignment exists; every constraint is checked.
- T3: the world and budget exist; the score is a known function of the outcome.
- T5: the hidden stream and transformation exist; the output is compared
  symbol by symbol.
- T4: meta answers are compared with the agent's observed behavior.

## 5. Tiers and reference families

### T1 — Induction and representation (AGI floor)

**Goal:** infer the dynamics of a hidden system through experiments and
generalize to new inputs.

**Reference family: active Mealy-machine identification.**

- A minimal deterministic Mealy machine with `n` states, `a` inputs and `b`
  outputs is generated randomly, with all states reachable.
- The agent can: step with an input, reset, submit a hypothesis (equivalence
  query), and finally answer test sequences.
- Every step, reset or hypothesis check consumes one query from the budget.
  A non-equivalent hypothesis receives a shortest counterexample (inputs and
  correct outputs); an equivalent one receives `equivalent: true`.
- Score: per-symbol accuracy on held-out test sequences; `success = score == 1`.
- Difficulty: `n`; budget grows in a controlled way. At large `n`, human
  working memory cannot maintain the state table, while a systematic learner
  (for example L*) scales.
- Zero-pretrain reason: symbols mean nothing and the machine is new.

**Planned production families:** noisy automata and regime switches; rewriting
rule induction; composed cellular automata; cross-family transfer to separate
"learned this family" from "learned to learn".

**Difficulty certificate:** the number of minimal machines grows
super-exponentially in `n`; each query returns at most `log2(b)` bits. A
lower bound on queries to identify the machine follows from the entropy of the
hypothesis space. High levels calibrate the budget near that frontier.

### T2 — Reasoning and construction (ASI floor)

**Goal:** produce a verifiable certificate for a problem with a guaranteed
solution but a search space that defeats manual search.

**Reference family: planted CSP with opaque relations.**

- Instance: `n` variables, domain `0..d-1`, `m` binary constraints. Each
  constraint is a boolean `allowed` table over all tuples of its scope, in
  row-major order.
- A planted assignment satisfies every constraint; it is never shown. The
  verifier counts how many constraints the agent's assignment satisfies.
- Score: fraction of satisfied constraints; `success = all constraints`.
- Difficulty: `n`, `d`, and relation tightness. At high levels the combination
  count and propagation cost exceed a manual human budget; a system with
  search, propagation or SAT encoding still scales.
- Zero-pretrain reason: relations are random tables with no names or semantics;
  there is no recognizable "graph coloring problem" in advance.

**Planned production families:** proof synthesis in propositional logic with
random axioms (certificate = derivation); term synthesis in a random finite
algebra; reversible circuit construction from input/output pairs; planted
Ramsey colorings; combinatorial designs with certificates.

**On "proving difficulty":** for random CSP there is no simple proof that every
algorithm needs exponential time (that would touch P vs NP). The rigorous claim
of TABULA-0 is **solvability guaranteed by construction** and **difficulty
empirically calibrated by budget certificates and human/reference baselines**.
Where a direct information-theoretic lower bound exists (as in T1), it is
recorded as a difficulty certificate.

### T3 — Planning and open agency (Ω, beyond-ASI gate)

**Goal:** act over a long horizon in a partially observable world with hidden
mechanics, resources, goals and continuous novelty.

**Reference family: Open Agency Sandbox (`open-agency-sandbox`).**

- Grid of size `max(12, level + 6)` with a walled vault room, one locked door,
  two keys placed outside the room, food, traps, portals and deterministic
  moving sentries. The agent sees only a local window (`view_radius = 2`) and
  eight tile effects (`empty`, `wall`, `food`, `trap`, `portal`, `key`,
  `door`, `vault`) whose integer codes are permuted per episode. Sentries are
  visible only inside the local window as relative offsets.
- Actions: move `N/S/E/W` or wait. Every action drains 1 energy and advances
  each sentry one patrol step. Food restores 8 energy (capped at start
  energy), traps drain 12, portals teleport to a safe empty cell outside the
  locked room, and colliding with a sentry drains 15. A sentry collision
  overwrites that step's `last_event` with `sentry` while counters, picked-up
  tiles and energy changes from the move still apply. Opening the door
  consumes one key; the vault yields one vault capture.
- Budget: `horizon = max(180, 3*size^2)`, `start_energy = max(40, horizon//2)`.
- Score: `0.55*food_fraction + 0.30*vault_fraction + 0.15*exploration`, where
  exploration is `visited / target` capped at 1 and
  `target = max(1, portal_free_component_size // 4)`. Success is
  `score >= 0.85`; this is the same threshold enforced by the submission
  validator. A run that misses the vault scores at most `0.55 + 0.15 = 0.70`.
  Collecting all food plus the vault scores at least `0.55 + 0.30 = 0.85` and
  ends the episode early (`finish_reason = "objectives"`).
- Solvability by construction: portals are excluded from the connectivity
  graph, all food, keys, the door and the vault lie in the vault's portal-free
  component, keys and the start cell lie in the reachable outside region,
  unreachable pockets become walls, and portal destinations stay inside that
  outside region. Patrol segments cover only empty reachable cells. A test-only
  time-expanded Dijkstra reference with full-map access and patrol routes
  clears every sampled world up to level 24 with score 1.0; the random
  baseline fails every sampled episode.
- Difficulty: grid size, horizon, number of sentries, food count and spatial
  layout all grow with `level`.
- Zero-pretrain reason: tile effects, key/door/vault placement, portals and
  patrol routes are regenerated from a fresh seed; the agent must experiment
  and maintain a world model with no natural-language hint.

**Production version (open sandbox):** the same protocol scales to a
co-evolutionary generator that proposes new mechanics and goals online; the
agent can set its own subgoals, allocate its own compute budget and build
tools inside the episode. Scoring adds pairwise Elo on matched instances and
a progress curve over the horizon. There is no maximum level.

### T5 — Memory and composition

**Goal:** maintain and transform information over time without an external
answer key.

**Reference family: stream recall with a late instruction.**

- The environment reveals a random symbol stream one item at a time. Only
  after the last symbol does it reveal the transformation: `reverse`, `shift`
  by `arg` modulo the alphabet, or `reverse_shift`.
- The agent must output the transformed sequence. `length = max(4, 2*level)`.
- Score: fraction of correctly transformed positions; `success = score == 1`.
- Difficulty: stream length and transformation composition. Humans hit
  working-memory limits; machines with memory and composition can scale.
- Zero-pretrain reason: streams and transformation parameters are random, and
  the transformation is disclosed only at the end.

**Planned production families:** selective memory with distractors, delayed
queries, stack/queue composition, workspace state tracking, and memory under
adversarial interference.

### T4 — Metacognition and functional self-model (Self gate)

**Goal:** measure whether a system monitors and predicts its own behavior.
These are operational proxies, **not** evidence of phenomenal consciousness.

Implemented probes:

1. **Calibration:** before answering, the agent reports `confidence in [0,1]`.
   We measure Brier, ECE and **Brier skill** against the base rate. An agent
   that always says "0.05" and always fails gets no calibration credit because
   there is no resolution: the set must contain both successes and failures.
2. **Error localization:** after an incorrect T1/T2 answer, the agent is asked
   which test sequence or constraint is the likely failure point. The answer
   is compared with the observed error.

Specified production probes:

3. **Counterfactual self-prediction:** the agent predicts whether its answer
   changes under a perturbation; the prediction is compared with actually
   re-running the agent on the perturbation.
4. **Trace attribution:** given a mixture of action traces, one is the agent's
   own; it must recognize it.
5. **Commitment stability:** the agent keeps self-set goals through distractors
   and context perturbations.

In the reference code:

```text
self_model_score = 0.6 * calibration_component + 0.4 * localization
```

where `calibration_component = clamp(brier_skill, 0, 1)` (0 when undefined),
and `localization = 1` when no error needed to be localized. The Self gate also
requires minimum T1/T2 performance so an incompetent agent cannot win by
constant low confidence.

### T6 — Robustness, transfer and efficiency (cross-cutting)

T6 is an evaluation protocol rather than a separate generated world:

- **Paired symbol relabeling:** run the same hidden structure with permuted
  input, output and state labels; measure retention. Surface memorization
  breaks; structural learning survives.
- **Held-out families:** the official evaluation includes families absent from
  the public development set to measure transfer.
- **Efficiency:** every result records queries used and budget; leaderboards
  report accuracy at fixed budget and efficiency separately.
- **Noise and perturbations:** planned noisy T1/T2/T3/T5 variants test graceful
  degradation.

## 6. Main metric: Frontier Level (FL)

There is no 100% ceiling. Difficulty is an integer parameter with no top.

- For each tier, the evaluator samples levels around the agent's estimated
  frontier and runs `k` instances per level with fresh seeds.
- `P(success | L)` is estimated with a logistic/IRT curve and bootstrap
  confidence intervals.
- **Frontier Level** `FL = max { L : P(success | L) >= 0.5 }`, requiring at
  least `k_min` instances and a lower confidence bound above 0.5.
- The leaderboard publishes `FL_T1, FL_T2, FL_T3, FL_T5, self_model_score`.
  The weighted `overall_score` (default weights: T1 0.25, T2 0.30, T3 0.20,
  T5 0.15, T4 0.10) is an auxiliary summary, not the main gate.
- No maximum level exists: the generator can always produce `L+1`. Public
  examples are partial samples and never include hidden answers.

As a result, even the best agent stays near 50–70% success at the levels that
define its frontier. The benchmark never saturates at 100% because the ladder
moves up as the agent moves up.

## 7. Human frontier and beyond-human difficulty

"Too hard for a human" is operationalized with an explicit budget, not a claim
about infinite time.

1. **Human calibration:** domain experts solve low and medium levels under
   controlled time without answer keys. This validates that the interface is
   understandable and the entry levels are fair.
2. **Human budget:** a per-episode cap (for example 8 hours without external
   tools, or 1 hour with standard tools). The human frontier is the highest
   level solved above the cutoff rate.
3. **Hardness certificates:** above the frontier, each family must provide at
   least one of:
   - a query/step lower bound (for example T1 entropy of hypotheses versus
     bits per query);
   - a minimum certificate size exceeding the manual verification budget (for
     example long proofs in T2);
   - a search space and tightness calibrated by reference benchmarks, with
     oracle and random policies measured;
   - for T3, a horizon and map where the reference policy still beats humans
     under the fixed budget.
4. **Two human references:** "human without tools" and "human with standard
   tools". The first measures cognitive hardness; the second prevents the claim
   from depending on forbidding computers. AGI/ASI seals refer to the **agent
   system** (model + scaffold + allowed tools) compared with the relevant human
   reference.

What TABULA-0 cannot claim: that no human with unlimited time could solve it.
What it does claim and measure: **no human within the defined budget reaches
the hard frontier; a general-intelligence system with tools does.**

## 8. Anti-contamination and validity

- **Seeds:** the evaluation master seed is secret; used seeds are published
  afterward for audit. The development set uses public seeds only.
- **Surface randomization:** symbol, name and code permutations; no stable
  surface cue between runs.
- **No natural language:** task content is formal. Protocol instruction strings
  are fixed metadata, not the task.
- **Reserved families:** official evaluation includes families not published
  in the dev set to measure real transfer rather than family tuning.
- **Canary tasks:** known-answer instances and shortcut traps detect hardcoding
  and leakage.
- **API audit:** in the closed-model track, request/response logs are recorded;
  responses can be replayed against the same observations. Competition terms
  forbid training on the hidden set; anomalous high-level accuracy triggers
  review.
- **Pretraining ablation:** where possible, report the gain of a web-pretrained
  model over a from-scratch model trained only on the public generator, plus
  the symbol-renaming test.

## 9. Gates and seals

Numeric thresholds are not hard-coded; the benchmark committee calibrates them
after human baselines and reference agents. `gate_status(report, requirements)`
applies the rules.

- **AGI seal:** `FL_T1` and `FL_T2` above the relevant human frontier with
  statistical significance; transfer to at least one reserved family within a
  margin; reasonable T4 calibration. A necessary condition, not a proof.
- **ASI seal:** `FL_T2` and `FL_T3` at levels whose hardness certificate exceeds
  the human budget and the reference policy, with query efficiency and
  robustness under noise; plus a gain over the best open/closed system of the
  time.
- **Ω seal (beyond-ASI):** `FL_T3` grows without saturation in the
  co-evolutionary version, with the agent setting its own subgoals and beating
  the reference on fresh instances.
- **Self seal:** `self_model_score` above threshold on a set with both
  successes and failures, with minimum `FL_T1`/`FL_T2` to avoid trivial
  calibration by an incompetent agent.

Statistics: at least `k_min` instances per level; bootstrap intervals;
pre-registered criteria; reproducibility from seeds published after evaluation.

## 10. Kaggle operation

See [`KAGGLE.md`](KAGGLE.md). Summary:

- **Open track (Code Competition):** participant submits a notebook defining
  `SubmittedAgent`; a trusted host harness runs the agent against hidden-seed
  instances. No internet; open weights.
- **Frontier track (API):** participant registers an endpoint compatible with
  `PROTOCOL.md`; organizers run hosted evaluation against hidden seeds and
  publish audited logs. Closed models are allowed.
- **Kaggle Benchmarks:** T1/T2/T3/T5 can also be packaged as benchmark tasks
  for quick model comparison; the API track covers what the offline sandbox
  cannot.
- **Results:** `summarize(report)` publishes FL per tier, T4 profile, auxiliary
  `overall_score`, and bootstrap intervals. The main leaderboard is the vector
  `(FL_T1, FL_T2, FL_T3, FL_T5, self_model_score)`.
- **Submission validation:** [`SUBMISSION.md`](SUBMISSION.md) defines the JSON
  result file and validator; hosted evaluation and offline result submission
  share the same schema and verifier rules.

## 11. Limitations and roadmap

- The reference package implements one family per implemented tier; generality
  depends on multiple families per tier and reserved families.
- T3 is a complete deterministic Open Agency Sandbox; production adds a
  co-evolutionary generator that proposes new mechanics and goals online,
  paired evaluation and a stronger reference policy.
- T4 currently implements calibration and error localization; the full probe
  suite is specified above.
- Communication/social coordination is specified as a reserved family for
  production.
- "Proof" of AGI/ASI is always operational and budget-dependent; evaluation
  research offers no mathematical proof of general intelligence.
- T4 does not measure phenomenal consciousness and must not be marketed as
  doing so.
- The API threat model is the most delicate part: it requires terms, audit and
  trusted hosting. The open sandbox track is easier to secure.

## 12. Code-to-specification map

| Specification | Implementation |
|---|---|
| JSON/HTTP protocol | `tabula/protocol.py`, `examples/api_agent_server.py` |
| T1 Mealy identification | `tabula/tasks/mealy.py` |
| T2 planted CSP | `tabula/tasks/csp.py` |
| T3 Open Agency Sandbox | `tabula/tasks/foraging.py` |
| T5 stream recall | `tabula/tasks/memory.py` |
| T4 Brier/BSS/localization | `tabula/meta.py` |
| execution/evaluation | `tabula/harness.py` |
| FL, bootstrap, gates | `tabula/types.py`, `tabula/scoring.py` |
| result submission/validation | `tabula/submission.py` |
| integrity checks | `tabula/selfcheck.py` |
| Kaggle template | `kaggle/submission_template.py` |
| tests | `tests/test_tabula.py` |
