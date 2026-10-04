# Pattern: Predicate Authority

Any decision that production code already computes has exactly one authoritative evaluator. Monitors, gates and probes read that computed answer; they never reconstruct it from its inputs.

---

## The Problem

A scheduler decides whether a task is due. A gate decides whether a cached artifact may be reused. A publisher decides whether a send is a duplicate. Each of these is a **predicate** — a boolean the production path computes from several inputs, and the only place the real answer exists.

Then something downstream needs the same answer. A liveness probe needs to know which slots were *expected* before it can say which were *missed*. A dashboard build needs to know whether its inputs changed. The natural move — and it is almost always the wrong one — is to compute it again:

```python
# the monitor, re-deriving what the scheduler already knows
expected = [t for t in manifest["tasks"] if t["enabled"]]
```

That line is not a read. It is a **second implementation of a production predicate**, and it will drift from the first one, because nothing anywhere declares that the two must agree.

The drift is not symmetric, which is what makes it hard to notice. A re-implementation built from a *subset* of the real inputs fails in **both directions at once**:

| Direction | Mechanism | What the operator sees |
|---|---|---|
| False positive | The reconstruction admits something production excludes | A phantom alarm — a "missed" slot that was never going to fire |
| False negative | The reconstruction cannot see something production includes | A blind spot — real work that is invisible to the denominator entirely |

One measured instance. A scheduler computed each task's effective `enabled` by ANDing **three** independent surfaces: a declared schedule manifest, a runtime roster, and a live throttle-override file. The monitoring probe that enumerated expected slots read only the first.

Both failures appeared in the same probe, in the same window:

- A task was `enabled: true` in the manifest with no active throttle, but **held in the roster** three weeks earlier pending an operator decision. The probe counted its slot as expected and reported a **phantom missed slot**.
- Two jobs existed only in the roster and were absent from the manifest entirely. Their slots were **structurally invisible** to a manifest-derived denominator — not under-counted, uncountable.

Manifest-derived denominator: 11. Scheduler's own: 12. Missed slots reported: 0 by both. No live loss occurred — because the two errors *nearly cancelled*. A control whose correctness depends on its false positives and false negatives being the same size is not a control; it is luck that has not run out yet.

Three further properties of this instance generalize:

**The written rule was the defect, not the data.** The probe's discipline — *enumerate expected slots before reading any outcome* — had been stated and claimed as satisfied for ten consecutive runs. It never named **which surface defines "enabled."** The ambiguity, not a bug, is what admitted two opposite errors.

**Correct behaviour was being re-derived ad hoc, run after run.** An earlier run had recorded an expected count that matched the *scheduler's* surface and not the manifest's. Individual runs kept getting it right by judgment while the written rule stayed silent — so the fleet had correctness without durability, and no way to tell the two apart.

**Reconstruction hides state the producer knows about.** The roster hold was a distinct, previously unnamed state: durable, operator-gated, and — unlike a throttle — carrying no expiry, so it never lapses on its own. A consumer that re-derives the predicate from two of three inputs does not merely get the answer wrong; it has no vocabulary for the state it is missing.

## The same shape, in two other disguises

**A gate conditioned on a subset of the artifact's inputs.** A rebuild step was allowed to skip when "no newer source export AND summary statistics unchanged." The dashboard it rebuilds reads a *second* input — an engine-written position file that drifts independently. The skip condition never mentioned it. Runs that fully complied with the written gate therefore shipped a dashboard frozen for roughly two months: a high-water mark understated by $592.14 and a maximum drawdown overstated by about 4x, re-approved by two later runs that were reading the very file the stale value came from. No run violated the rule. The rule covered one of two inputs.

**An instrument that can only see part of the set it reports on.** A run proved "all four aggregate files unchanged" with `git diff`. Three of the four were gitignored. The conclusion happened to be correct, and the evidence covered a quarter of the set it claimed. A verification whose coverage is narrower than its claim is indistinguishable from a passing verification.

---

## The Pattern

**One evaluator, exported.** The production path computes the predicate once and publishes the computed result on a machine-readable surface:

```bash
scheduler status --json     # emits each task's effective `enabled`, already ANDed
```

**Consumers read the computed field.** Never the inputs, never a subset of them:

```python
status = json.loads(run("scheduler", "status", "--json"))
expected = [t for t in status["tasks"] if t["enabled"]]   # read, not re-derive
```

**The rule names the surface.** "Enumerate expected slots before reading outcomes" is incomplete. "Enumerate expected slots from the `enabled` field of `status --json`, before reading outcomes" is a rule two implementations cannot satisfy differently.

**Coverage is declared alongside the claim.** A verification states the set it inspected, not only its verdict — four files claimed, four files readable by this instrument. When those two numbers differ, the gap is the finding.

**A contradiction check backs the probe.** Independent denominators computed from different surfaces are compared, and disagreement is a defect report rather than a tie broken by preference. This is what surfaced the 11-vs-12 above; the probe itself was content.

---

## Rules

**Never re-implement a predicate the producer computes.** If the answer is not exported, the fix is to export it, not to approximate it. An approximation silently omits terms, and the omitted term is the one nobody remembers.

**A proxy observable is not the observable.** Scoring a falsifiable test against something *correlated* with the subject tests the correlation. State the proxy explicitly when one is unavoidable, and never let it inherit the subject's confidence.

**Name every state the predicate can be in.** Enumerate the full set — enabled, throttled-with-expiry, operator-held-indefinitely, absent — because a consumer cannot report a state the model does not contain.

**Nearly-cancelling errors are not a passing result.** Agreement between two wrong numbers is reported as a defect at full severity. A net-zero outcome says nothing about whether either input is sound.

**Written rules are inputs to verification, not conclusions.** When a run repeatedly reaches the right answer by judgment, that is evidence the rule is under-specified, not that the rule works.

---

## Failure Modes

| Failure | Mitigation |
|---|---|
| Predicate re-implemented in a monitor | The producer exports the computed field; the consumer's rule cites that field by name |
| Production predicate gains a fourth input | Only the producer changes; consumers that read the computed field inherit it with no edit |
| Gate conditioned on a subset of an artifact's inputs | Enumerate every input the artifact reads; where the rebuild is deterministic, local and cheap, delete the skip rather than widen it |
| Verification instrument blind to part of its claimed set | Coverage is reported with the claim; untracked or excluded members are proved by a direct comparison, not by the convenient tool |
| Two surfaces disagree and one is silently preferred | Disagreement between independent denominators is a finding, never a judgment call |
| Operator hold with no expiry mistaken for a lapsed throttle | Hold states are distinct and named; only expiry-bearing states are described as temporary |

---

## Why This Pattern Works

**It converts a correctness question into an ownership question.** "Is the monitor's enabled-logic still right?" has no cheap answer and must be re-answered on every change. "Who owns this predicate?" has exactly one.

**It makes new inputs free.** The scheduler gaining a fourth gating surface breaks every re-implementation and no reader. Change cost scales with producers, not consumers.

**It removes the cancellation blind spot.** Independent denominators plus a contradiction check mean the errors have to agree to hide, and two reconstructions of different surfaces rarely do.

**It makes ad-hoc correctness durable.** Judgment that has to be re-exercised every run is indistinguishable from a rule — right up until the run that does not exercise it.

---

## Related Patterns

- [Generated Registry](generated-registry.md) — the same single-owner rule for *inventory*; this pattern extends it from counts to decisions
- [Cross-Surface Reconciliation](cross-surface-reconciliation.md) — replicated *values* drifting across surfaces; this is replicated *logic*
- [Self-Repair](self-repair.md) — the consumer this pattern most often protects: a drift detector whose own predicate has drifted reports confidently about nothing
- [Idempotency Outbox](idempotency-outbox.md) — a worked instance: "already sent?" is owned by the outbox, and no caller re-derives it from message contents
