# Pattern: Admission Gate

Every scheduled run asks one gate for permission before it does any work. Host, cadence and budget decisions are made at run time from files the fleet can edit, not by mutating the schedule, and the gate measures its own refusals because a skipped run is the one failure nobody reports.

---

## The Problem

[JIT Budget Management](jit-budget-management.md) describes *what* to shed under pressure: luxury agents first, core agents last, frequency before fidelity. It assumes the throttle is applied by editing the schedule. In production that assumption failed three ways in the same month.

**The scheduler would not take orders from an unattended agent.** The watchdog decided to throttle and issued eleven schedule-update calls. All eleven were refused: the executor does not let a headless run edit the schedule it was launched from. That is a reasonable security boundary, and it means a throttle that works by schedule mutation only works while a human is at the keyboard.

**The counted budget was not the enforced budget.** The fleet budgeted in *runs*. The provider enforced a weekly limit in *usage*, counted across every lane on the account: scheduled routines, the operator's interactive sessions and SDK scripts. A model and effort upgrade raised the cost per run without changing the run count, so the run-based projection looked healthy while the real meter ran out. The limit tripped mid-morning on a weekday and refused 50 sessions over the next seven hours, 9 of them core agents. The pre-cut schedule turned out to project at about 3x the measured limit.

**Two hosts fired the same schedule.** The fleet's working folder synced between an always-on host and a laptop. Both machines registered the routines, both executors fired, and the laptop's runs overwrote the shared database. Nothing in the schedule could prevent that, because both schedules were correct.

All three are answered by moving the decision from the schedule to the run.

---

## The Pattern

Each routine's first instruction is a single call:

```bash
gate <task-id>        # prints exactly one line: RUN  or  SKIP <reason>
```

On `SKIP` the run replies with that line and stops: no post, no database row, no state write. On `RUN` it continues normally. The schedule still says *when a run may start*; the gate decides *whether it does*.

The gate evaluates three checks in a fixed order, each with a declared failure posture:

| Order | Check | Reads | On error |
|---|---|---|---|
| 1 | **Host** | allowed-host list | **fail closed**: an unknown machine never runs the fleet |
| 2 | **Cadence** | per-task `skip_until` / `every_nth` file | fail open |
| 3 | **Budget** | measured usage meter + per-level shed lists | fail open |

The asymmetry is deliberate. A wrong host can corrupt shared state, so ambiguity there means no. A broken budget estimate should not black out the fleet, so ambiguity there means yes, and the hard provider limit remains the backstop.

### Control through files, not schedule edits

Unattended agents tune cadence by writing the cadence file: "skip this task until Thursday", "run every second dispatch". Any agent can edit a file; no agent needs scheduler privileges. The schedule becomes a stable outer envelope that only the operator changes, and every throttle an agent applies is visible as a diff in version control.

### Budget against the real meter

The budget check compares a **projected end-of-week ratio** to bands:

```
pace = (usage since weekly reset, all lanes  +  planned usage for the rest of the week) / weekly limit
pace > 1.00 -> level 1    pace > 1.15 -> level 2    pace > 1.35 -> level 3
```

Three details carry the weight:

- **All lanes, measured.** Usage comes from the provider's meter (or from transcripts that reproduce it), including the operator's own sessions, because that is what the limit counts. A reserve for the operator's interactive work is subtracted up front.
- **Projected, not elapsed.** Comparing usage-so-far to time-so-far over-sheds early in the week, when a single heavy morning looks like a runaway trend.
- **Levels shed cumulatively.** Level 2 sheds the level-2 list *and* the level-1 list. A `never_shed` list, owned by the operator, holds the agents the fleet cannot run without.

### Every decision is logged and is a heartbeat

The gate appends each decision to a log (`task, decision, reason, level, pace`). After the host check passes, every decision also pings an external liveness check. A gate that is deciding at all proves the execution lane is alive; when the host is off or the app has quit, the pings stop and the alarm fires from outside the fleet, where a dead fleet cannot suppress it.

---

## The Failure This Pattern Must Watch For: Silent Over-Shedding

Under-shedding is loud. The provider refuses sessions, core agents miss slots, and the morning brief does not arrive.

Over-shedding is silent. A skipped run produces no output, no error and no row. The agents that would have complained are among those not running.

One measured instance. The per-level plans (expected weekly usage at each shed level) were calibrated during the heaviest week the fleet had run, under a premium model at its highest effort. When the load fell, nobody recalibrated them. For the next two weeks:

- 30 of 67 enabled routines never passed the gate once, including the self-repair agents.
- One week **closed at 12% of the weekly limit while the gate sat at level 3**, its most restrictive setting.
- The stored plan for full cadence was about 418 units per week. Measured sessions put it near 240, and the following close-week came in at roughly 160, a factor of 2.6.
- A hysteresis rule meant to stop the level flapping kept a task at level 2 on a day the projected pace was 0.95, below the first band.

No limit was ever approached, so nothing alarmed. The watchdog, which was on the `never_shed` list, found it by counting gate-dark routines, not by reading any error. The fix went to the operator as a single decision: recalibrate the plans from measured sessions, with a backup, or keep the current shedding. Until it is taken, the dark count is the only signal the cost is being paid.

The rule that follows: **a governor that can refuse work must report how much work it refused.**

---

## Rules

**The gate is the first line of every routine.** Anything executed before it, a state read or a channel post, runs on the wrong host and under the wrong budget.

**Fail closed only where a wrong yes corrupts shared state.** Host identity is the clear case. Budget and cadence fail open, because the provider's hard limit already exists to catch a wrong yes.

**Throttle by editable file, never by agent-side schedule mutation.** If an unattended agent needs to change cadence, the cadence file is the interface; the schedule is the operator's.

**Budget in the unit that is enforced, across the lanes that are counted.** A run-count budget is a proxy, and it drifts the moment cost per run changes (see [Predicate Authority](predicate-authority.md): a proxy observable is not the observable).

**Plans are measurements with an age.** Per-level usage plans carry the date and window they were measured over, and are recalibrated from recent sessions on a cycle, not when someone notices.

**Measure the dark.** Report per-task days-since-last-RUN and consecutive SKIPs alongside the level. When a shed task has been dark longer than its tier allows while pace sits under 1.0, that is a defect, not a quiet week.

**Never shed the agents that audit the gate.** At minimum the watchdog that counts gate-dark routines stays on `never_shed`; otherwise the first casualty of over-shedding is the detector for it.

---

## Failure Modes

| Failure | Mitigation |
|---|---|
| Headless agent cannot edit the schedule | Throttles live in a cadence file every run reads; the schedule changes only by operator action |
| Run-count budget passes while the usage limit trips | Budget against the provider's meter, all lanes, with a reserve for interactive work |
| Early-week spike triggers deep shedding | Projected end-of-week ratio, not elapsed-fraction comparison |
| Second host fires the same routines into shared state | Host allow-list checked first, fail closed |
| Stale plans keep the gate shedding at low real load | Plans dated and recalibrated from measured sessions; dark-routine count reported every watchdog run |
| Hysteresis holds a level after pace falls | Relax-down threshold sits below the band; dwell time is bounded |
| Execution lane dies and nothing runs to notice | Every gate decision pings an external liveness check |
| Gate error blacks out the fleet | Budget and cadence errors resolve to `RUN`; only host ambiguity resolves to `SKIP` |

---

## Why This Pattern Works

**It puts the decision where the facts are.** At run time the gate can read the live meter, the cadence file and the host name. The schedule was written days earlier, by someone who knew none of them.

**It keeps privilege where it belongs.** Agents can throttle themselves without being able to rewrite the scheduler, and every throttle is a reviewable diff.

**It makes both failure directions observable.** The provider limit makes under-shedding loud. The gate log, the dark-routine count and the external heartbeat make over-shedding, and a dead lane, visible as well.

**It is cheap.** One local process, a few file reads and a log append per run. Even a skipped run costs a fraction of what it would have cost to run.

---

## Related Patterns

- [JIT Budget Management](jit-budget-management.md): the shedding *policy* (tiers, levels, never-reduce-quality); this pattern is its run-time enforcement point
- [Generated Registry](generated-registry.md): deadman liveness from outside the fleet; the gate heartbeat is the lane-level version
- [Predicate Authority](predicate-authority.md): "is this task allowed to run?" has one evaluator, the gate, and monitors read its log rather than re-deriving it from the schedule
- [Self-Repair](self-repair.md): the agents most at risk from over-shedding, and the reason the gate's auditor is never shed
