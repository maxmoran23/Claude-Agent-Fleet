# Pattern: Cross-Surface Reconciliation

Derived facts replicated onto surfaces the generator cannot reach — repository descriptions, sibling READMEs, profile pages — are registered explicitly and reconciled against the generated source on a fixed cycle.

---

## The Problem

[Generated Registry](generated-registry.md) establishes the rule that prose docs point rather than assert: a count lives in exactly one generated artifact, and every document that needs it links there. Inside a repository that rule holds, and CI can enforce it — a validator regenerates the inventory from disk, compares it to every registered claim, and fails the build on disagreement.

The rule stops holding at the repository boundary.

Some surfaces structurally cannot point at a generated value:

| Surface | Why it can't point |
|---|---|
| Repository description field | Plain-text metadata; no transclusion, no link rendering, no CI |
| A sibling repository's README | Different repo, different CI; the generator has no write path into it |
| A profile or landing page | Separate repo again; often hand-curated prose |
| Conference bio, package blurb, directory listing | Off-platform entirely |

Each of these holds a *copy* of a fact that a generator owns. Copies do not fail a build when they go stale — they simply sit there being wrong, and because they are the surfaces a reader encounters *first*, they are the version of the truth most people actually see.

The failure is not hypothetical, and it is not slow. One measured instance: an inventory of runnable engines stood at **18** on disk, correctly reported by the generated counts file and correctly cited everywhere inside its own repository. The three external surfaces read **13** (repository description), **14** (profile README), and **15** (sibling repository README). Three replicas, three *different* wrong numbers, none of them agreeing with each other or with the source — each frozen at whatever the count happened to be on the day someone last typed it.

Note what in-repo gating bought here: nothing. The repository with the strictest CI on the planet still had three lies about itself published outside it. A validator's authority ends at the files it can see.

---

## The Pattern

Treat every external copy as a **registered replica** of a generated fact, and put the reconciliation on the same cycle as the rest of fleet maintenance.

Three components:

**1. One generated source.** The fact has exactly one owner, computed from primary state, never hand-edited:

```bash
python3 _tooling/validate_index.py --emit    # walks disk, writes COUNTS.json
```

```json
{
  "_comment": "GENERATED. Do not hand-edit. External surfaces must cite these numbers.",
  "prompts": 87,
  "categories": 15,
  "frameworks": 18,
  "hubs": 15
}
```

**2. An explicit replica register.** The set of external surfaces is written down. This is the component teams skip, and skipping it is why drift is discovered by strangers: a replica nobody listed is a replica nobody checks. Each entry names the surface, how to read it, and how to write it.

**3. A reconciler on a cycle.** A scheduled maintenance agent walks the register every run, reads each replica's *live* value, compares against the generated source, and corrects mismatches:

```
read   COUNTS.json                                    -> 87 / 15 / 18 / 15
fetch  each replica repo                              -> refresh working copy first
read   repo description via API                       -> 87 / 15 / 18   OK
read   sibling README registered line                 -> 87 / 15 / 18   OK
read   profile README registered bullet               -> 87 / 15 / 18   OK
report every correction made, and every surface clean
```

Reconciliation is not a one-off audit. The 13/14/15-versus-18 incident above was found by an audit; audits are how you discover you need this pattern, not how you run it.

---

## Refresh Before Compare

The reconciler compares a *local copy* of each replica against the source. If that local copy is stale, the comparison measures the wrong thing — and the pattern's own correction machinery turns into a drift generator.

A measured instance, from the reconciler that motivated this section. The reconciler held long-lived working copies of two replica repositories and compared against them **without fetching first**. Both clones were five weeks behind. Result:

1. Both replicas read as stale (`78/14/15` and `70/13/14`) against a source reading `87/15/18`.
2. The reconciler dutifully "corrected" both and committed the fix locally.
3. The corrections could not be pushed: `! [rejected] main -> main (non-fast-forward)`.
4. On fetching, the upstream replicas had been correct — carrying the *same* `87/15/18` values — for five weeks. The drift was entirely in the unfetched clones.

Nothing was published wrongly, but a full cycle was spent authoring duplicate commits against a phantom, and the run reported a drift correction that had never been needed. Had the reconciler been willing to force-push to resolve the rejection, it would have *reverted* five weeks of correct upstream history to fix an imaginary problem.

Two rules follow:

- **Fetch before you compare.** A replica's value is whatever is live on the surface, never whatever is in a working copy of unknown age. `git fetch` (or an API read) precedes every comparison.
- **A non-fast-forward rejection is evidence, not an obstacle.** It means the surface moved and the reconciler's picture of it was wrong. The response is to fetch and re-derive, never to force the local view over the remote one.

---

## Rules

**Register the replica or delete the claim.** A count on an unregistered external surface has no owner and no check. Either it goes in the register and gets reconciled, or the prose is rewritten to not assert a number. "We'll remember to update it" is how three surfaces reach three different wrong values.

**Never hand-edit the generated source to match a replica.** The arrow points one way: source → replica. If the generated file disagrees with disk, the generator or the disk is wrong; if a replica disagrees with the generated file, the replica is wrong. A replica is never evidence about the source.

**Report every correction, with its age.** A silently-fixed surface hides how long it was wrong, which is the only number that tells you whether the cycle is frequent enough. The maintenance post names the surface, the old value, the new value, and when it last agreed.

**Report clean runs too.** "All four surfaces agree" is a real result and cheap to state. Without it, a reconciler that has silently stopped running looks exactly like a reconciler finding nothing.

**No force-push, ever, in service of reconciliation.** Correcting a replica is a fast-forward commit on top of its current state or it is not a correction.

---

## Failure Modes

| Failure | Mitigation |
|---|---|
| Replica exists but was never registered | The register is reviewed when any new public surface is created; the reconciler reports its register size so an implausibly small one is visible |
| Reconciler compares against a stale working copy | Fetch (or live API read) is the first step of every comparison, before any diff is computed — see *Refresh Before Compare* |
| Two reconcilers, or a human and a reconciler, both fix the same surface | Fetch-first makes the second one a no-op instead of a conflicting duplicate commit |
| Non-fast-forward rejection treated as a push problem | Rejection is classified as *stale local picture*, resolved by fetch and re-derivation; force-push is prohibited outright |
| Surface has no API and no write path (off-platform bio, third-party listing) | Registered as read-only: the reconciler reports the mismatch to the operator rather than silently carrying a permanent deficit |
| Generated source itself drifts from disk | In-repo CI regenerates and compares on every change, so the source fails first and loudly — the replica chain is only as good as its root |

---

## Why This Pattern Works

**It names the trust boundary.** In-repo validation and external replicas are different problems with different enforcement available. Conflating them produces a repository with immaculate CI and three published falsehoods about itself.

**Drift becomes a scheduled computation.** The same shift [Generated Registry](generated-registry.md) makes for internal inventory, extended past the repo boundary: the audit becomes a cycle, and worst-case staleness is bounded by the cycle length rather than by when someone notices.

**It makes the first thing a reader sees as reliable as the last.** A repository description is read far more often than the inventory file it summarizes. Reconciliation puts the most-read surfaces under the same discipline as the least-read ones.

**Fetch-first turns a whole class of false positives into no-ops.** Most "drift" between long-lived replicas is a stale local view. Refreshing before comparing removes it without judgment calls, and leaves genuine drift as the only thing the reconciler reports.

---

## Related Patterns

- [Generated Registry](generated-registry.md) — establishes the generated-source rule this pattern extends across the repository boundary
- [Self-Repair](self-repair.md) — the same detect/classify/correct/report loop, applied to configuration rather than published prose
- [Idempotency Outbox](idempotency-outbox.md) — the duplicate-work problem in the delivery direction; fetch-before-compare is its read-side analogue
