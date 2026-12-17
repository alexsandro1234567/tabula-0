# TABULA-0

### Zero-pretrain, generator-native capability ladder benchmark — from AGI to ASI and beyond

**Fresh worlds every run. No pretraining, no answer key, no maximum level.**
TABULA-0 measures induction, construction, open agency, memory and a
functional self-model through interaction and verifiable construction — for
open-weight agents in an offline sandbox and closed models behind an API.

TABULA-0 is not a fixed question-and-answer exam. It is a **generator of new
formal worlds** with an unbounded difficulty ladder, evaluated through
interaction and verifiable construction. The name comes from *tabula rasa*:
only what the agent learns and builds inside the episode counts, not what it
memorized before.

> **Repository status:** complete executable reference package. Four task
> families are implemented (T1 induction, T2 construction, T3 Open Agency
> Sandbox, T5 memory), T4 provides metacognitive probes, and result
> submission plus validation are included. The production roadmap expands
> each family and adds reserved families for the remaining AGI coverage
> pillars. Full design: [`docs/SPEC.md`](docs/SPEC.md).

## The ladder

| Tier | Name | What it measures | Reference family | Gate role |
|---|---|---|---|---|
| **T1** | Induction and representation | infer hidden dynamics through experiments | active Mealy-machine identification | **AGI** floor |
| **T2** | Reasoning and construction | produce a verifiable certificate in a huge search space | planted CSP with opaque relations | **ASI** floor |
| **T3** | Planning and open agency | act under partial observability, hidden mechanics and a budget | Open Agency Sandbox: keys, door, vault, moving sentries, traps, portals | **Ω** (beyond-ASI) |
| **T5** | Memory and composition | retain a stream and apply a late transformation | stream recall with late instruction | memory pillar |
| **T4** | Functional self-model | calibrate its own uncertainty, locate its own errors, predict its own behavior | confidence + error localization | **Self** gate |

**Cross-cutting T6 — robustness, transfer and efficiency:** paired
symbol-relabeling tests, held-out generator families, query/step budgets, and
efficiency reporting. Difficulty is an integer level with no ceiling.

## T3 — Open Agency Sandbox

T3 is a complete, solvable-by-construction agency world, not a placeholder:

- **8 hidden tile effects** — `empty`, `wall`, `food`, `trap`, `portal`,
  `key`, `door`, `vault` — remapped to random integer codes every episode.
- **Objectives:** harvest every food tile and recover the vault inside a
  walled room. Two keys are placed outside the room; opening the door consumes
  one. Every required object is reachable without using portals.
- **Hazards:** deterministic ping-pong sentries patrol straight corridors and
  cost −15 energy on collision; traps cost −12; portals teleport to a safe
  empty cell outside the locked room.
- **Score:** `0.55·food + 0.30·vault + 0.15·exploration`. Success is
  `score ≥ 0.85`; a run that never reaches the vault scores at most `0.70`,
  and harvesting all food plus the vault guarantees success and ends the
  episode early.
- **Budget:** `size = max(12, level+6)`, `horizon = max(180, 3·size²)`,
  `start_energy = max(40, horizon//2)`.
- **Reference check:** the test-only time-expanded planner clears 60/60
  sampled worlds up to level 24 with score 1.0, while the random baseline
  fails every tested episode — see [`docs/PROTOCOL.md`](docs/PROTOCOL.md#4-t3--open-agency-sandbox)
  and [`docs/SPEC.md`](docs/SPEC.md).

## AGI capability coverage

| Capability people expect from AGI | How TABULA-0 covers it | Status in this package |
|---|---|---|
| Perception and structured representation | T1 observations; T3 local fog-of-war view; no text shortcuts | implemented reference |
| Learning and induction | T1 Mealy identification with membership/equivalence queries | implemented reference |
| Reasoning and problem solving | T2 constraint construction with exact verification | implemented reference |
| Planning and decision making | T3 Open Agency Sandbox: long-horizon planning under partial observability, hidden mechanics and resource limits | implemented reference |
| Memory and composition | T5 stream recall with a late instruction | implemented reference |
| Metacognition and self-model | T4 calibration, Brier skill, error localization | implemented reference; more probes in SPEC |
| Adaptability, transfer, robustness | T6 paired symbol relabeling, reserved families, budgets | protocol and evaluation spec; cross-cutting checklist |
| Communication and social coordination | reserved zero-pretrain signaling/coordination family | specified for production; not shipped in this reference package |
| Efficiency | query/step budgets and efficiency fields in results | implemented |
| Safe constraints and goal stability | T3 resource limits, T4 commitment/stability probes | partially implemented; full probes in SPEC |

No benchmark can *prove* general intelligence. TABULA-0 is designed to make
the evidence hard to fake: fresh seeds, randomized symbols, interaction,
certificates, adversarial difficulty and a valid submission format.

## Why it fits the brief

- **True zero-pretrain:** every instance comes from a fresh seed; symbols have
  no meaning; transition tables, relations, tile codes and streams are random.
  There is no textual answer key to memorize.
- **Not made for LLMs:** hard tiers contain no natural language and no
  encyclopedic knowledge. The agent receives structured observations and acts.
  A text-only chatbot has no structural advantage.
- **No maximum 100% example:** there is no finite complete exam. Difficulty is
  an integer ladder; the headline metric is the **Frontier Level** (the highest
  level where the agent still solves at least 50% of instances), not a
  percentage of a closed set. Public examples never include complete hidden
  answers.
- **Harder than a human budget:** the human frontier is measured on calibrated
  levels; above it, families use query lower bounds, certificate sizes and
  search spaces that exceed a fixed human budget. This means "no human within
  the budget", not a claim about unlimited time.
- **Open and closed models:** the same JSON protocol works for open-weight
  agents in an offline sandbox and closed models behind an HTTP endpoint.
- **Functional self-awareness:** T4 measures operational self-monitoring
  (calibration, error localization, and specified counterfactual/identity
  probes). It does not claim phenomenal consciousness.

## Quick start

Requires Python 3.11+ and no external dependencies (there is no build/config
file in this repository on purpose; run from the repository root).

```powershell
python -m unittest discover -s tests -v   # 24 tests
python -m tabula.cli selfcheck             # determinism, solvability, submission validation
python examples/demo.py                    # reference baselines and oracle sanity
python -m tabula.cli demo --levels 4,8,16 --families T1,T2,T3,T5
```

Evaluate an HTTP agent endpoint (example random server included):

```powershell
# terminal 1
python examples/api_agent_server.py --port 8765

# terminal 2
python -m tabula.cli remote --url http://127.0.0.1:8765 --levels 4 --families T1,T2,T3,T5
```

Result submission with validation:

```powershell
python -m tabula.cli submit --levels 4,8 --families T1,T2,T3,T5 --out submission.json
python -m tabula.cli validate --file submission.json
```

`submission.json` contains the summary, per-task results and optional own
answers (artifacts). The validator checks schema, ranges, duplicate task IDs,
hidden-key leakage, success/score consistency and recomputed summary
statistics. See [`docs/SUBMISSION.md`](docs/SUBMISSION.md).

## Project layout

```text
tabula0/
  README.md
  LICENSE            Apache-2.0
  docs/
    SPEC.md           full benchmark design and AGI coverage
    KAGGLE.md         public Kaggle dataset/notebook, competition and Frontier API track
    PROTOCOL.md       JSON/HTTP agent protocol and task formats
    SUBMISSION.md     result submission format and validator
  tabula/
    protocol.py       agent protocol and RemoteAgent HTTP client
    harness.py        episode runner and evaluation loop
    meta.py           Brier, ECE, Brier skill, error localization
    scoring.py        bootstrap, overall score, gate status
    submission.py     build/write/load/validate result submissions
    selfcheck.py      fast integrity checks
    agents.py         random baseline and test-only oracles
    tasks/
      mealy.py        T1: active Mealy-machine identification
      csp.py          T2: planted CSP construction
      foraging.py     T3: Open Agency Sandbox (hidden tile effects, vault, sentries)
      memory.py       T5: stream recall with late instruction
  examples/
    demo.py           solvability sanity and random baseline
    api_agent_server.py
  kaggle/
    submission_template.py
    competition/
      generate_competition.py  static T1 Community Competition generator (secret seed via CLI)
      pages/          English Competition page templates (description, rules, evaluation, data)
      README.md       generator usage
  data/
    dev_seed_public.txt  public development seed for Kaggle examples
  tests/
    test_tabula.py
```

## Honest limitations

1. TABULA-0 provides **operational evidence**, not a mathematical proof of AGI,
   ASI or consciousness. Gate labels are pre-registered necessary conditions.
2. This reference package implements one family per implemented tier. T3 is a
   complete, deterministic Open Agency Sandbox; a co-evolutionary generator
   that proposes new mechanics and goals online is the next production step.
3. T4 currently implements calibration and error localization; counterfactual
   self-prediction, trace attribution and identity/commitment stability are
   specified in `docs/SPEC.md`.
4. The communication/social family is specified as a reserved family; it is
   not shipped in this reference package.
5. The closed-model API track requires hosted evaluation and audit by the
   organizers, because a Kaggle code sandbox has no arbitrary internet access.
