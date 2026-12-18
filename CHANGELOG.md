# Changelog

All notable changes to this framework are documented in this file.

The format is loosely based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project aims to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added — Slack environment layer

- `schemas/slack-workspace-architecture.md` — authoritative channel taxonomy and setup guide for the fleet's Slack workspace: the `intel-*` / `#alerts` / `#fleet-ops` / `#digest` / `#ask-fleet` / `#lab` channel groups, naming conventions, the agent→channel routing matrix, threading discipline (`one-thread-per-run` vs `one-thread-per-entity`), per-channel furniture (pinned canvas, four-bookmark bar, Watchdog-rewritten health-line topic), a notification strategy that keeps `intel-*` muted so `#alerts` means something, a setup checklist, and anti-patterns.
- `schemas/slack-block-kit-templates.md` — the visual component library for everything agents post: a fixed Block Kit block-order grammar (header → context → section/fields → image card → divider → actions → footer), copy-paste-ready payloads for Intel Report / Alert Card / Daily Digest / Fleet Status / Quality Scorecard, a fleet-wide severity color+emoji convention, interactive-element conventions (button styles, overflow menus, `action_id` patterns), and accessibility rules (alt text, never color-alone).
- `showcase/slack-workspace/index.html` — interactive, dependency-free mockup of the whole workspace: channel sidebar with the taxonomy, realistically-styled agent posts rendering the Block Kit components, critical alert cards, a consolidated digest, interactive Q&A, and pinned state canvases in the right pane. Click between channels; dark/light toggle. Wired into the showcase landing page and README.

### Enhanced — Slack workspace mockup

- `showcase/slack-workspace/index.html` — added a **Fleet Home overview** as the default landing surface: KPI strip (agents, open escalations, weekly budget, average quality), a 12-agent health-tile grid, a "needs attention" list, and a digest preview — the single-glance "is anything on fire?" view, with every tile and item click-through to its channel. Made the **composer functional** (type to post a local demo message into the feed). Plus **expandable threads** (click any thread to reveal in-thread cross-references and operator notes), **keyboard navigation** (`↑`/`↓` or `j`/`k` between channels, `t` to toggle theme), and **sidebar unread markers** that reinforce the muted-by-default notification strategy.
- `showcase/images/slack-workspace.svg` + `showcase/index.html` — hand-crafted SVG thumbnail for the mockup so the showcase landing grid is visually consistent with the image-topped dashboards.
- `docs/RESTORE-POINTS.md` — durable revert anchors tracked by commit SHA (the remote rejects tag pushes), starting with the Slack environment layer's initial shipped form (`fb8abd4`).

Framework continues to evolve. See commit history for in-progress changes.

### Added

- `docs/patterns/caveat-carry.md` — eighteenth core pattern. Every agent post has two layers: a short lead that operators and other agents read, and a detail layer (thread, appendix) that carries the evidence. When the detail marks a figure INFERENCE, PARTIAL, SIMULATED, PROJECTED or UNVERIFIED, the lead must repeat the mark on the same line as the figure. Grounded in a production adversarial review of one week's three highest-conviction calls: all three headlines dropped a caveat their own thread stated, and one inferred on-chain attribution figure was copied by two other agents as fact before it was corrected. The check is deterministic and runs before posting; consumers that quote another agent's lead re-read its detail first.
- `fleet_core/kernel/caveat_carry.py` — stdlib reference implementation (`check_carry`, `claim_numbers`); `tests/test_caveat_carry.py` covers flagged drops, observed figures, unit and comma normalization, year and small-integer exclusion, and sample-size caveats.
- `docs/patterns/calibration-board.md` — seventeenth core pattern. Agents that make dated, probability-tagged predictions are scored on outcomes by one read-only board: per-agent Brier score, overconfidence gap (mean confidence minus hit rate), overdue count (pending past resolution date) and ledger hygiene (distinct outcome labels, unusable or rescaled confidences). Scoring conventions are classified before aggregation so continuous per-call scores are never averaged with hit rates, and only agents above a `min_n` floor are ranked. Grounded in the first full read of a 931-row production ledger: 15 outcome labels in one agent, three agents on a continuous convention, 65 of 185 pending predictions overdue, and a best-ranked agent that was right 91% of the time at 69% stated confidence (underconfidence reported as miscalibration).
- `fleet_core/kernel/calibration.py` — stdlib reference implementation (`build_board`, `board_from_db`, `normalize_confidence`) over the shipped `predictions` schema; `tests/test_calibration.py` exercises it against a real SQLite file built from `schemas/data-layer.sql`.
- `docs/patterns/admission-gate.md` — sixteenth core pattern. Every scheduled run's first instruction is one gate call that prints `RUN` or `SKIP <reason>`, checking host (fail closed), cadence file and budget (both fail open) in that order. Moves throttling from schedule mutation to run time after three production failures in one month: an executor that refused all eleven schedule edits from an unattended watchdog; a run-count budget that looked healthy while the provider's all-lanes usage limit tripped and refused 50 sessions; and two hosts sharing a synced folder that both fired the same routines into one database. Budget is a projected end-of-week ratio against the measured meter. Documents the inverse failure the pattern must watch for — silent over-shedding from stale per-level plans, which kept 30 of 67 routines dark for two weeks while one week closed at 12% of the limit with the gate at its most restrictive level — and the rule that follows: a governor that can refuse work must report how much it refused.
- `docs/patterns/predicate-authority.md` — fifteenth core pattern (shipped 2026-10-04; changelog entry backfilled). A decision production code computes has one authoritative evaluator; monitors and gates read the computed answer instead of re-deriving it from a subset of its inputs.
- `tests/test_docs.py` — README pattern-count gate (prose numeral, Core Patterns table links, disk). Extended in this release to the two replicas it previously missed: the `ARCHITECTURE.md` deep-dive list, which had silently fallen two patterns behind, and the repository-layout tree comment, which still read "13 deep-dive pattern docs" against 15 on disk.

### Changed

- `README.md` — Core Patterns table extended from fifteen to sixteen; repository-layout tree comment corrected to the disk count.
- `ARCHITECTURE.md` — pattern deep-dive list brought level with disk (Cross-Surface Reconciliation, Predicate Authority, Admission Gate).
- `docs/patterns/jit-budget-management.md` — links Admission Gate as the run-time enforcement point for its shedding policy.

### Added (earlier in this cycle)

- `docs/patterns/cross-surface-reconciliation.md` — fourteenth core pattern. Generated inventory solves drift *inside* a repository, where CI can regenerate a count and fail the build on any claim that disagrees. It does nothing for the copies of that count living on surfaces the validator cannot reach: the repository description field, a sibling repository's README, a profile page. Those replicas are registered explicitly and reconciled against the generated source on a maintenance cycle. Documents two measured failures — three external surfaces holding three *different* wrong counts (13 / 14 / 15) against a disk value of 18, and a reconciler that compared against five-week-stale working copies, reported drift that did not exist, and authored duplicate commits that upstream correctly rejected as non-fast-forward. Hence the rule that fetching precedes comparison, and that a non-fast-forward rejection is evidence of a stale local picture rather than an obstacle to force past.

### Changed (earlier in this cycle)

- `README.md` — Core Patterns table extended from thirteen to fourteen.

---

## [1.6.0] — 2026-07-09

Hard-gate release: three compliance-operations example specs that each demonstrate an invariant no score can override, and an explicit companion-repo relationship with [analyst-toolkit](https://github.com/maxmoran23/analyst-toolkit). Examples grow from 22 to 25; the test suite from 264 to 291.

### Added

- `examples/pep-screening-monitor/` — works a politically-exposed-person alert queue on two independent axes (is this the listed person; does the entry still carry material risk), clearing only on a provable named cause. Invariants: a currently-serving official, a senior former official, and any corroborated identity are never auto-cleared, and a clear without a written basis is routed to analyst review rather than recorded.
- `examples/data-quality-sentinel/` — gates inbound customer extracts before any screening agent reads them: named rules across five quality dimensions, a critical-data-element scorecard, and a feed verdict (`FEED_PASS` / `INVESTIGATE` / `BLOCK_FEED_TO_SCREENING`). The screening-critical ceiling is a structural gate, not a weight, and the agent never drops, imputes, or repairs a record — `records_repaired` is emitted as `0` on every run so a non-zero value reads as a defect.
- `examples/case-qa-reviewer/` — second-line structural QA of completed investigation case files: named critical checks applied before any weighted scoring, a reproducible sampling basis recorded per run, and a `PASS` / `REMEDIATE` / `REWORK` disposition. A single failed critical check forces `REWORK` regardless of composite score; the error taxonomy reports by deficiency type, never as a per-investigator ranking.

### Changed

- `README.md` — example count 22 to 25, compliance-operations tier gains the three specs above, repository tree and test count refreshed. New companion-repo callout under **What This Is**: this repo is the runtime, [analyst-toolkit](https://github.com/maxmoran23/analyst-toolkit) is the content (68 prompt templates across 13 categories, 13 runnable scoring engines with reproducible validation evidence, 15 team hubs). Several compliance-operations specs are the scheduled-agent form of an engine documented there.

### Notes

The three new specs are prompt-only references and pass the `tests/test_examples.py` structural lint unchanged — no lint rules were relaxed to accommodate them. Each is a triage or gating function: none clears, blocks, files, or closes anything on its own authority.

---

## [1.5.0] — 2026-06-10

Runnable-proof release: a sixth runnable reference agent, runnable implementations of the kernel patterns, structural CI enforcement for example specs, and live GitHub Pages demos for the showcase dashboards.

### Added

- `agents/sanctions_list_monitor/` — sixth runnable Python reference agent: downloads the public OFAC SDN list daily, diffs against the prior snapshot (pure, unit-tested delta functions), classifies additions/removals/modifications by program and severity via the Messages API, publishes to Slack, and persists the snapshot (GitHub Actions cache carries state between CI runs). Cheap-day path: no API call when the list is unchanged.
- `fleet_core/kernel/` — stdlib-only reference implementations of the v1.3.0 pattern docs: `state.py` (Step 0/7 atomic load/persist, corruption quarantine, 30-run history ring), `outbox.py` (claim/confirm/fail idempotency protocol), `eval_runner.py` (0–100 weighted rubric scoring with example rubrics). Each pattern doc now links to its reference implementation.
- `tests/test_examples.py` — structural lint for all 22 example specs: frontmatter, required step headings, section ordering, no emoji, no banned terminology, no real workspace identifiers. Test suite grows from 23 to 264.
- `.github/workflows/pages.yml` + `showcase/index.html` — showcase dashboards deployed to GitHub Pages with a landing page; live demos linked from the README.

---

## [1.4.0] — 2026-06-10

Compliance-operations expansion: a dedicated tier of example agent specs covering the second-line and assurance side of a compliance program at a financial institution, plus a professional-naming pass on two existing examples. Examples grow from 15 to 22.

### Added

- `examples/sanctions-list-monitor/` — daily sanctions-list delta agent: diffs current OFAC SDN / consolidated list publications against the prior stored snapshot, classifies additions/removals/modifications by program, escalates same-day designations.
- `examples/control-testing/` — independent control-testing agent: executes test procedures against sampled evidence, produces workpaper-style results with exceptions by severity, tracks remediation re-tests across runs.
- `examples/risk-register-keeper/` — maintains a living compliance risk register: re-scores inherent/residual ratings as findings arrive, flags appetite breaches, produces period delta reports.
- `examples/model-governance-monitor/` — monitors models, rule sets, and AI-assisted tools in production processes: inventory, validation calendar, performance-drift and override-rate signals, human-in-the-loop control health.
- `examples/committee-pack-assembler/` — assembles governance committee reporting packs from sibling-agent state: KPI/KRI metrics, escalations, prior-action status, decisions-sought vs items for noting.
- `examples/exam-response-coordinator/` — on-demand examination/information-request coordinator: request register with owners and due dates, evidence mapping, open-item tracking, pre-submission completeness QC.
- `examples/compliance-intelligence-hub/` — aggregator across regulatory, sanctions, and on-chain monitoring agents: composite Compliance Pressure Index (0–100), jurisdiction tiering, consolidated dashboard-style report.

### Changed

- `examples/alpha-lab/` renamed to `examples/defi-protocol-monitor/` and `examples/headline-flash/` renamed to `examples/breaking-news-monitor/` — descriptive, institution-appropriate names; all repository references updated.
- `README.md` — new "Compliance operations" tier in the example catalog; counts and directory tree updated.

---

## [1.3.0] — 2026-06-09

Architecture refresh reflecting a full production re-foundation: state authority inversion, a shared agent kernel, gated self-modification, generated inventory, and independent quality measurement. Five new pattern docs; the state-management pattern rewritten.

### Added

- `docs/patterns/agent-kernel.md` — versioned kernel contract + shared CLI helpers (state load/persist, health footer, idempotency guard, fleet-wide FTS5 recall) replacing per-agent boilerplate. Pattern improvements become one-file edits; quality-scale validation gets a single choke point.
- `docs/patterns/idempotency-outbox.md` — claim/confirm/fail dedup protocol for non-idempotent external actions (email, posts, trades), motivated by a production triple-send incident where only the send *confirmation* was lost, never the send.
- `docs/patterns/propose-and-gate.md` — human-gated self-modification: complete proposal packages (proposed file + rationale + diff) on a dedicated branch, reaction-vote approval, isolated one-commit applications with one-commit rollback, 14-day expiry, and post-apply experiment measurement.
- `docs/patterns/evaluation-harness.md` — independent measured-quality scoring (0–100) of published output via weighted structural rubrics; complements (never replaces) per-run self-rating; supplies before/after evidence for upgrade experiments.
- `docs/patterns/generated-registry.md` — fleet inventory generated from six primary sources with an auto-computed drift section (model drift, schedule drift, instrumentation drift, kernel-adoption lag); includes the 4-tier model-policy intent design and the out-of-band deadman liveness check.

### Changed

- `docs/patterns/state-management.md` — rewritten as "State Authority and Projections": local per-agent state files are the single source of truth (atomic writes, 30-day history, explicit corruption handling); Slack canvases demoted to non-fatal display mirrors; SQLite remains the append-only ledger. Motivated by production canvas write-saturation that silently broke persistence under the old canvases-as-truth design.
- `ARCHITECTURE.md` — state-management section rewritten around the authority/projection split; pattern index extended to 13 docs; agent-coupling section explains how the kernel shares mechanical helpers without coupling domain logic; JIT section updated for declared model-policy tiers.
- `FLEET-OPS.md` — production cycle updated (Step 0/Step 7 now local-file-first via kernel helpers); observability layer extended with deadman liveness, measured-quality evals, and the generated registry; self-repair section split into autonomous fixes vs declared-intent drift flags; JIT section gains the 4-tier model policy with per-tier run weighting; fleet scaling checklist updated (manifest declaration, eval rubric, kernel adoption).
- `README.md` — Core Patterns table extended from eight to thirteen; Key Design Decisions extended with inventory, external-send, observability, and gated-change rows; production pattern diagram updated for local-state authority.
- `QUICKSTART.md` — Steps 0/7 updated for local-state authority.
- `schemas/slack-canvas-structure.md` — retitled to display-canvas conventions with an authority note pointing at the new state-management pattern.

---

## [1.2.0] — 2026-05-13

Two new runnable reference agents, companion analytical dashboards, and the Fleet Evolution pattern.

### Added

- `agents/regulatory_oracle/` — fourth runnable reference agent. Daily digital-asset and AML/CFT regulatory briefing covering FinCEN, OFAC, OCC, SEC, CFTC, Federal Reserve, plus material international developments (MiCA, FCA, FATF, BIS). Severity-rated findings (CRITICAL / HIGH / MEDIUM), upcoming-deadlines section, watchlist. Stateless one-shot variant of the longer-form `examples/regulatory-oracle/AGENT.md`.
- `.github/workflows/regulatory-oracle.yml` — daily 12:00 UTC cron
- `agents/synthesis_engine/` — fifth runnable reference agent. Daily meta-analysis over the rest of the fleet's output — four analytical passes (cross-cutting themes, contradictions, coverage gaps, novel connections). Reads sibling agents' GitHub Actions run history via `gh` CLI as a minimal stateless proxy for fleet output. Capstone agent — only earns its keep with multiple sibling agents producing daily intelligence.
- `.github/workflows/synthesis-engine.yml` — daily 01:00 UTC cron (21:00 ET, after sibling agents have run)
- `tests/test_agents.py` — five additional tests covering the two new agents (prompt existence, no-token degradation, end-to-end mock run). Test count: 18 → 23.
- `docs/patterns/fleet-evolution.md` — new pattern doc covering the five-level maturity framework (L1 SCOUT → L5 MASTER), one-upgrade-per-cycle discipline, experiment tracking, and rollback protocol. Eighth core pattern.
- `showcase/` — companion analytical dashboards:
  - `crypto-aml-typology-engine/` — 15-typology reference library (sanctions evasion, money laundering, fraud, market manipulation) with detection rules and regulatory citations
  - `regulatory-intelligence-tracker/` — filterable view of the active digital-asset regulatory landscape
  - `images/` — screenshots embedded in the main README
- README "Showcase — Companion Analytical Surfaces" section with embedded screenshot and links to the visual half of the output stack

### Changed

- README runnable-agents table extended from three to five agents
- README Core Patterns table extended from seven to eight patterns (added Fleet Evolution)
- README repository-structure tree updated to reflect new agent directories and the `showcase/` tree, and the five-workflow count
- `FLEET-OPS.md` Fleet Evolution Engine section expanded with link to the new pattern doc and detail on the one-upgrade-per-cycle constraint
- `agents/fleet_watchdog/agent.py` `TRACKED_WORKFLOWS` extended to include the two new agent workflows so the watchdog reports across the full runnable fleet
- `tests/test_agents.py` lint cleanup — redundant `MagicMock` imports consolidated to the module-level import; updated `test_collect_workflow_health_parses_gh_output` expected-length to match the extended `TRACKED_WORKFLOWS`

---

## [1.1.0] — 2026-04-20

Runnable Python reference implementations and full engineering scaffolding.

### Added

- `fleet_core/` shared library — config loader, Anthropic runner, Slack publisher
- Three runnable reference agents with prompts and per-agent READMEs:
  - `agents/research_digest/` — daily AI/ML research synthesis
  - `agents/market_monitor/` — crypto market snapshot and narrative
  - `agents/fleet_watchdog/` — fleet health report via GitHub Actions run history
- GitHub Actions workflows:
  - `ci.yml` — runs `pytest` on every push and PR
  - `research-digest.yml` — daily 11:00 UTC cron
  - `market-monitor.yml` — every 8h cron
  - `fleet-watchdog.yml` — every 6h cron (offset)
- Test suite — 18 unit and integration tests covering config, runner, publisher, and all three agents
- `pyproject.toml` with `setuptools` build backend and `ruff` + `pytest` configuration
- Pre-commit hooks (`ruff` format and lint, trailing whitespace, YAML/TOML validation)
- Dependabot configuration for `pip` and `github-actions` (weekly)
- Issue templates (bug, feature) and pull request template
- `CODEOWNERS`
- README badges: CI status, Python version, license

### Changed

- README reframed from "zero traditional code" to include runnable Python reference implementations alongside the prompt-only agent specs in `examples/`

---

## [1.0.0] — 2026-04-19

First publicly-documented release of the framework as a reference architecture.

### Added

- Twelve new example agents covering entry-level through advanced complexity tiers:
  - `breaking-news-monitor` — real-time intelligence drops
  - `market-pulse` — lightweight market snapshot
  - `regulatory-oracle` — regulatory landscape monitoring
  - `calendar-alerts` — time-sensitive deadline routing
  - `daily-intelligence-brief` — multi-agent consolidation
  - `meeting-prep` — calendar-aware context aggregation
  - `onchain-watchlist` — address monitoring with sanctions screening
  - `synthesis-engine` — meta-analyst across the fleet
  - `defi-protocol-monitor` — DeFi protocol risk monitoring
  - `execution-scaffold` — threshold-triggered action packages
  - `fleet-auto-repair` — autonomous configuration self-healing
  - `fleet-query` — conversational interface over the fleet

- Seven pattern documents in `docs/patterns/`:
  - `state-management.md`
  - `fallback-chains.md`
  - `quality-self-rating.md`
  - `execution-scaffolding.md`
  - `jit-budget-management.md`
  - `self-repair.md`
  - `visual-cards.md`

- Four end-to-end case studies in `docs/case-studies/`:
  - `regulatory-enforcement-response.md`
  - `onchain-sanctions-hit.md`
  - `daily-intelligence-digest.md`
  - `agent-self-repair.md`

- Four schema documents in `schemas/`:
  - `data-layer.sql` — full SQLite DDL for the historical archive
  - `slack-canvas-structure.md` — canvas state-store conventions
  - `notion-intelligence-feed.md` — archive database schema
  - `agent-skill-frontmatter.md` — AGENT.md frontmatter specification

- MIT License
- CONTRIBUTING.md with contribution guidelines and genericization requirements

### Changed

- README.md rewritten as a reference framework presentation rather than a description of a specific private deployment
- ARCHITECTURE.md and FLEET-OPS.md updated to remove deployment-specific metrics (agent counts, weekly run budgets, build-timeline details)

### Removed

- Deployment-specific content that referenced a single private production fleet
- Weekly run budget metrics (now presented as configurable targets)
- Agent-count specifics (now presented as categorical capacity)

---

## [0.x] — Pre-public history

Earlier iterations of this framework were developed as an internal production system and refined through continuous operation before being restructured as a publicly-documented reference architecture. The patterns, schemas, and example agents in this repository reflect lessons learned during that development period.

Pre-public history is not versioned in this changelog.
