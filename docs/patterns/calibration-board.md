# Pattern: Calibration Board

Agents that make dated, probability-tagged predictions are scored on whether their confident calls come true. The board is read-only over the prediction ledger, and its output is per-agent Brier scores, overconfidence gaps and overdue counts.

---

## The Problem

Two patterns in this framework already score agents. [Quality Self-Rating](quality-self-rating.md) asks the agent how good its run was. The [Evaluation Harness](evaluation-harness.md) checks the published artifact against a structural rubric. Neither one can see the property that matters most for an agent whose output is a forecast: **whether the forecast was right, and whether the confidence attached to it meant anything.**

An agent can score 9/10 on itself and 95/100 on the rubric while being wrong at 70% confidence twice as often as it should be. The output is well formed, well sourced and on time, and the number the operator is supposed to act on is still noise. Format quality and forecast quality are different axes, and only one of them was being measured.

The fleet already wrote predictions down. A `predictions` table had held agent forecasts with a confidence, a resolution date and an outcome for seven months. What it lacked was a consumer. The ledger was filled but never scored, and an unscored ledger has three properties that only show up when someone finally reads it:

**Conventions diverge silently.** Each agent wrote its own outcome labels and its own idea of a score. When the ledger was first read, one agent had **15 distinct outcome labels**. Three agents stored a *continuous* per-call score (a per-forecast Brier or a value derived from returns) in the same column where the other agents stored 0 or 1 for a hit. Averaging that column across agents compares a loss with a hit rate, and the result looks like a ranking.

**Unresolved predictions cannot be wrong.** A forecast whose resolution date has passed and that nobody has graded is a forecast that never counts against its author. Of 185 pending predictions, **65 were past their resolution date**, spread across 11 agents. Without an overdue count, an agent's track record improves whenever it stops grading itself.

**Small samples rank loudly.** Seven agents had made predictions with nothing scorable yet, and several others had only a handful of resolved calls. A ranking that includes an agent with four resolved calls is mostly measuring luck.

## What the first read showed

The first full read covered 931 predictions from 19 agents: 649 resolved, 185 pending (65 of them overdue) and 97 void or superseded.

| Agent class | Count |
|---|---|
| Hit-scored (every resolved score in {0, 0.5, 1}) | 9 |
| Continuous-scored (not comparable with the ranking) | 3 |
| Nothing scorable yet (pending or void only) | 7 |
| Cleared the `min_n = 10` ranking floor | 5 |

Among the five ranked agents:

- The best Brier score, **0.124**, belonged to an agent that was right **91%** of the time at a mean stated confidence of **69%**. That is a gap of **−0.22**: a well-calibrated forecaster would have said 0.9. Underconfidence is still miscalibration. Probabilities that consistently understate the hit rate cannot be used for sizing a decision, even when the calls are good.
- The most overconfident agent stated **59%** on average and was right **41%** of the time (gap **+0.18**, Brier 0.233, slightly better than a coin-flip at 50%, which scores 0.25).
- The weakest ranked agent scored a Brier of **0.297**, worse than always answering 50%.

None of these numbers can be computed from a self-rating or a rubric score, because neither one checks a forecast against its outcome.

---

## The Pattern

**Every forecast is a ledger row.** The row holds the agent, the prediction text, a confidence on a 0-1 scale, a resolution date and an outcome. The agent writes it when it makes the call. Grading happens later, against the world, and updates only the outcome.

**One read-only board scores the ledger.** It never writes or grades a prediction, and it never infers an outcome. It reads what the ledger holds and reports, per agent:

| Field | Meaning |
|---|---|
| `resolved` / `pending` / `void` / `unrecognized` | Coverage. Void labels (`ambiguous`, `superseded`, `unresolvable`) are excluded from scoring by rule, not by judgment |
| `overdue` | Pending rows past their resolution date: the agent's grading debt |
| `outcome_labels`, `bad_confidence`, `rescaled_confidence` | Ledger hygiene. Confidences in (1, 100] are rescaled /100; anything else is counted as unusable and left out of calibration |
| `hit_rate`, `mean_confidence` | The two numbers calibration compares |
| `overconfidence` | `mean_confidence − hit_rate`. Positive means the agent claims more than it delivers; negative means it understates |
| `brier` | `mean((confidence − hit)²)`. 0 is perfect; 0.25 is always saying 50% |

**Scoring conventions are classified, never blended.** An agent whose resolved scores all fall in {0, 0.5, 1} is hit-scored and can be ranked. An agent with any other resolved score is `continuous`. It is reported with its own mean and kept out of the ranking.

**A ranking floor.** Only agents with at least `min_n` calibrated rows are ranked. Everyone else is reported with their coverage and no rank.

```python
from fleet_core.kernel import board_from_db

board = board_from_db("data/fleet.db", min_n=10)
for name in board["ranking_by_brier"]:
    a = board["agents"][name]
    print(f"{a['brier']:.3f}  hit {a['hit_rate']:.2f}  conf {a['mean_confidence']:.2f}  "
          f"gap {a['overconfidence']:+.2f}  n={a['calibrated_n']}  {name}")
```

---

## Rules

**Score the forecast, not the forecaster's opinion of it.** Self-ratings and rubric scores stay. They answer different questions, and none of them stands in for checking the forecast against what happened.

**Never average across scoring conventions.** If two agents put different kinds of number in one column, the fix is to classify them, not to normalize them into a single scale nobody defined.

**Overdue is reported next to the score.** A strong Brier with a large overdue count is a strong Brier on the calls the agent chose to grade. Show the operator both numbers.

**Underconfidence gets reported with the same weight as overconfidence.** A negative gap is not a safe miss. It means the probabilities cannot be used to decide how much to act on a call.

**The board is read-only.** It reports and does not resolve. An outcome inferred by the scorer is a second implementation of the grading decision (see [Predicate Authority](predicate-authority.md)).

**Rank only above a floor.** A sample size below `min_n` is reported as coverage, never as a position in the ranking.

---

## Failure Modes

| Failure | Mitigation |
|---|---|
| Continuous scores averaged with hit rates | Each agent is classified `hit` / `continuous` / `none` before any aggregate is computed; only `hit` is ranked |
| Confidence stored as 70 by one agent and 0.7 by another | Values in (1, 100] are rescaled and counted; values outside are counted as unusable and excluded |
| Free-text outcome labels drift | Distinct labels are counted per agent; anything not a known hit, partial, miss, pending or void label is `unrecognized` and unscored |
| Agent stops grading its own misses | `overdue` is reported beside the score; grading debt grows visibly instead of improving the hit rate |
| Four lucky calls top the ranking | `min_n` floor; below it the agent appears with coverage and no rank |
| Scorer starts resolving outcomes to fill gaps | The board opens the ledger read-only; resolution belongs to the agent or the operator |

---

## Why This Pattern Works

**It measures the property forecasts exist for.** The other scoring patterns grade presentation and process. This one grades truth, which is what the operator acts on.

**It turns an unread ledger into a control.** The predictions were already being written. Adding one read-only consumer exposed label drift, convention mixing and grading debt that had built up out of sight.

**It makes confidence numbers meaningful.** Once every stated probability is scored, an agent's 0.7 can be read as what 0.7 has historically meant for that agent, which is the only reading that supports sizing a decision.

**It costs nothing at run time.** The board reads one table and runs on whatever schedule the operator chooses. Agents do not change behaviour to be scored; they only have to write the row they were already writing.

---

## Related Patterns

- [Quality Self-Rating](quality-self-rating.md) — the inside-the-run signal; calibration is the outside-the-run check on forecasts specifically
- [Evaluation Harness](evaluation-harness.md) — scores the artifact's structure; this pattern scores the artifact's claims against outcomes
- [Predicate Authority](predicate-authority.md) — why the board never infers an outcome itself
- [Fleet Evolution](fleet-evolution.md) — Brier and overconfidence trends are upgrade evidence for forecasting agents
- [State Management](state-management.md) — the data layer hosting `predictions`
- [Caveat Carry-Through](caveat-carry.md) — keeps a forecast's stated uncertainty attached to it when the headline is written

---

**Reference implementation:** [`fleet_core/kernel/calibration.py`](../../fleet_core/kernel/calibration.py) — stdlib-only `build_board` / `board_from_db` over the shipped `predictions` schema, with tests against a real SQLite file in [`tests/test_calibration.py`](../../tests/test_calibration.py).
