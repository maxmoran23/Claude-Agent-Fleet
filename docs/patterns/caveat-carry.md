# Pattern: Caveat Carry-Through

A number that the detail layer of a post marks as INFERENCE, PARTIAL, SIMULATED, PROJECTED or UNVERIFIED keeps that mark in the headline. A deterministic check compares the two layers before the post goes out.

---

## The Problem

Agent output in this framework has two layers. The **lead** is short, sits at the top and is what the operator skims and what other agents read. The **detail** (a thread reply, an appendix, the full report) holds the evidence, the method and the limits. The split keeps leads scannable, and it is what lets a fleet of 50 agents stay readable.

It also creates a gap. Caveats live in the detail, because that is where there is room to explain them: "inferred from two shared payers", "2,000-row sample", "simulated, not observed". The lead is written last, under a length cap, and its job is to state the finding. A figure moves from the detail into the lead and the caveat stays behind.

Nothing in the other patterns catches this:

- [Quality Self-Rating](quality-self-rating.md) asks the agent how good its run was. The agent wrote both layers and sees the caveat; it does not notice that the lead dropped it.
- The [Evaluation Harness](evaluation-harness.md) scores the lead against a structural rubric: length, sections, footer. A bare figure passes every structural rule.
- The [Calibration Board](calibration-board.md) scores predictions against outcomes weeks later. A dropped caveat does its damage the same day.

The damage is downstream. Other agents and digests consume leads, not threads, because leads are what fit in their context. A figure that the producing agent treated as an inference becomes, one hop later, a fact in someone else's report, with no trace back to the qualifier.

## What production showed

An adversarial review agent scored one week's three highest-conviction calls across the fleet. It found the same defect in all three: the thread stated a caveat next to a figure (INFERENCE, PARTIAL, SIMULATED), and the lead repeated the figure without it. In one case an inferred on-chain attribution figure was picked up by two other agents and restated as fact before the producing agent corrected it.

No tool in the fleet compared a lead with its own thread. Each layer was checked on its own, and each passed on its own.

---

## The Pattern

**The rule.** Every claim-bearing number in the lead that also appears in a detail sentence carrying a caveat marker must carry a caveat marker on its own lead line.

**Claim-bearing numbers** are amounts, percentages, decimals and multi-digit counts: `$5.8M`, `91.7%`, `0.94`, `2,000`. Bare one- and two-digit integers and bare four-digit years are skipped, because they are dates and small counts far more often than claims. Units normalize across layers, so `$1.3bn` in the detail matches `1.3B` in the lead.

**Caveat markers** are a closed vocabulary: `INFERENCE`, `PARTIAL`, `SIMULATED`, `PROJECTED`, `ESTIMATED`, `SPECULATIVE`, `UNVERIFIED`, `UNCONFIRMED`, `ALLEGED`, `PRELIMINARY`, `DERIVED`, small samples (`n=5`), `single-source`, `not verified`, and approximation marks (`~`, `≈`, `approx.`, `est.`). A closed list keeps the check deterministic, and it makes the vocabulary something agents write on purpose instead of hedging in free prose.

**When it runs.** The check runs before posting, on the producer's side, as a gate on the lead. A failure lists each dropped caveat with the detail sentence it came from, so the fix is mechanical: `$5.8M` becomes `$5.8M (INFERENCE)`.

```python
from fleet_core.kernel import check_carry

result = check_carry(lead=lead_text, detail=thread_text)
if not result["ok"]:
    for d in result["dropped"]:
        print(f"{d['number']} lost '{d['detail_caveat']}': {d['lead_line']}")
```

**Consumer-side rule.** An agent that quotes another agent's lead re-reads that lead's detail layer before it repeats a figure as fact. The producer check closes most of the gap; this rule covers leads that were posted before the check existed or by producers outside the fleet.

---

## Rules

**The caveat travels with the number, not with the post.** A caveat in a footer or a separate line does not cover the figure. It goes on the line where the figure appears.

**Observed figures pass bare.** The check only fires on numbers the detail itself qualified. Adding caveats to everything would hide the ones that matter.

**Fix the lead, not the detail.** If the caveat no longer applies, the detail is wrong and gets corrected there first. The check never resolves a conflict by deleting the qualifier.

**Deterministic and offline.** No model call, no network. The check costs milliseconds, so it can run on every post without a budget decision.

**Simulated and observed never share a bare number.** This is the general form of a rule the framework already applies to valuations and forecasts: a projected figure is labelled at every place it appears, not just where it was computed.

---

## Failure Modes

| Failure | Mitigation |
|---|---|
| Lead line carries an unrelated caveat and a different bare figure | The check is line-level: any marker on the line passes it. Keep one claim per lead line, which the lead length caps already encourage |
| Same figure appears observed in one detail sentence and caveated in another | The caveated reading wins: the lead must carry the mark. A figure that is both observed and inferred needs its own wording |
| Caveat written in free prose ("we think", "looks like") | Outside the closed vocabulary, so not detected. The vocabulary is the contract; agents are told to use it |
| Figure rounded between layers (`5.83M` in detail, `5.8M` in lead) | Not matched. Round in the detail first, or quote the same precision in both layers |
| Consumers quote a lead posted before the check existed | Consumer-side rule: re-read the detail before restating a figure as fact |

---

## Why This Pattern Works

**It checks the seam between two layers.** Each layer already had checks. The defect lived in the copy step between them, and only a check that reads both layers can see it.

**It protects the fleet, not just the post.** In a fleet where agents read each other's leads, one bare inference is a source for every agent downstream. Stopping it at the producer is cheaper than correcting it after two other agents have repeated it.

**It is auditable.** A closed caveat vocabulary means a reviewer can search the archive for every INFERENCE figure an agent published, and the check's output names the detail sentence behind each one.

---

## Related Patterns

- [Evaluation Harness](evaluation-harness.md) — scores each artifact's structure; this pattern checks consistency between two artifacts of the same run
- [Quality Self-Rating](quality-self-rating.md) — the agent's own read of its run, which cannot see this defect
- [Calibration Board](calibration-board.md) — scores stated uncertainty against outcomes; this pattern keeps the uncertainty stated
- [Predicate Authority](predicate-authority.md) — the same principle one level up: the layer that computed a qualifier is the authority on it, and summaries carry its answer instead of re-deriving one
- [Execution Scaffolding](execution-scaffolding.md) — action packages built from a lead inherit its figures, so the lead's caveats matter most there

---

**Reference implementation:** [`fleet_core/kernel/caveat_carry.py`](../../fleet_core/kernel/caveat_carry.py) — stdlib-only `check_carry` / `claim_numbers`, with tests on synthetic lead/detail pairs in [`tests/test_caveat_carry.py`](../../tests/test_caveat_carry.py).
