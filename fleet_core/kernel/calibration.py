"""Calibration board: do an agent's confident calls come true?

Reference implementation of docs/patterns/calibration-board.md. Read-only
over the ``predictions`` table in schemas/data-layer.sql (or any iterable of
row dicts with the same keys). Nothing here writes a prediction or resolves
one; the board only scores what the ledger already holds.

Per agent it reports:

- coverage    -- resolved / pending / overdue (resolution_date passed, still
                 pending) / void / unrecognized outcome labels
- hygiene     -- distinct outcome labels, confidences outside 0-1 (values in
                 (1, 100] are rescaled /100; anything else is unusable)
- calibration -- only for agents scored by hits (every resolved score in
                 {0, 0.5, 1}): hit rate, mean confidence, overconfidence gap
                 (mean confidence - hit rate) and Brier score
                 ``mean((confidence - hit) ** 2)``

An agent whose resolved rows carry a continuous ``outcome_score`` (for
example a per-call Brier or a P&L-derived score) is reported as
``scoring="continuous"`` with its own mean and is never placed in the
hit-scored ranking: a loss and a hit rate are not on the same axis.

Only agents with at least ``min_n`` calibrated rows are ranked. Stdlib only.
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from collections.abc import Iterable, Mapping
from datetime import date

HIT_LABELS = {"correct": 1.0, "hit": 1.0, "partial": 0.5, "incorrect": 0.0, "miss": 0.0}
VOID_RX = re.compile(r"^(void|superseded|unresolvable|inconclusive|ambiguous)", re.IGNORECASE)
PENDING_LABELS = {"", "pending"}
HIT_VALUES = {0.0, 0.5, 1.0}


def normalize_confidence(raw: object) -> float | None:
    """Return a 0-1 probability, or None when the stored value is not one."""
    if raw is None or isinstance(raw, bool):
        return None
    try:
        value = float(raw)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None
    if 0.0 <= value <= 1.0:
        return value
    if 1.0 < value <= 100.0:
        return value / 100.0
    return None


def _score_for(row: Mapping[str, object], label: str) -> float | None:
    explicit = row.get("outcome_score")
    if explicit is not None:
        try:
            return float(explicit)  # type: ignore[arg-type]
        except (TypeError, ValueError):
            return None
    return HIT_LABELS.get(label)


def build_board(
    rows: Iterable[Mapping[str, object]],
    *,
    today: date | None = None,
    min_n: int = 10,
) -> dict:
    """Score prediction rows into a per-agent calibration board."""
    as_of = (today or date.today()).isoformat()
    agents: dict[str, dict] = defaultdict(
        lambda: {
            "n": 0,
            "pending": 0,
            "overdue": 0,
            "void": 0,
            "unrecognized": 0,
            "labels": set(),
            "bad_confidence": 0,
            "rescaled_confidence": 0,
            "scored": [],
        }
    )
    for row in rows:
        a = agents[str(row.get("agent_name"))]
        a["n"] += 1
        label = str(row.get("outcome") or "").strip().lower()
        a["labels"].add(label or "null")

        raw_conf = row.get("confidence")
        conf = normalize_confidence(raw_conf)
        if raw_conf is not None and conf is None:
            a["bad_confidence"] += 1
        elif conf is not None and float(raw_conf) > 1.0:  # type: ignore[arg-type]
            a["rescaled_confidence"] += 1

        if label in PENDING_LABELS:
            a["pending"] += 1
            due = str(row.get("resolution_date") or "")[:10]
            if due and due < as_of:
                a["overdue"] += 1
            continue
        if VOID_RX.match(label):
            a["void"] += 1
            continue
        score = _score_for(row, label)
        if score is None:
            a["unrecognized"] += 1
            continue
        a["scored"].append((score, conf))

    board: dict[str, dict] = {}
    for name, a in agents.items():
        scored = a["scored"]
        rec = {
            "n": a["n"],
            "resolved": len(scored),
            "pending": a["pending"],
            "overdue": a["overdue"],
            "void": a["void"],
            "unrecognized": a["unrecognized"],
            "outcome_labels": len(a["labels"]),
            "bad_confidence": a["bad_confidence"],
            "rescaled_confidence": a["rescaled_confidence"],
            "scoring": "none",
        }
        if scored and all(round(s, 6) in HIT_VALUES for s, _ in scored):
            rec["scoring"] = "hit"
            rec["hit_rate"] = round(sum(s for s, _ in scored) / len(scored), 3)
            pairs = [(s, c) for s, c in scored if c is not None]
            rec["calibrated_n"] = len(pairs)
            if pairs:
                mean_conf = sum(c for _, c in pairs) / len(pairs)
                hit_rate = sum(s for s, _ in pairs) / len(pairs)
                rec["mean_confidence"] = round(mean_conf, 3)
                rec["overconfidence"] = round(mean_conf - hit_rate, 3)
                rec["brier"] = round(sum((c - s) ** 2 for s, c in pairs) / len(pairs), 3)
        elif scored:
            rec["scoring"] = "continuous"
            rec["mean_outcome_score"] = round(sum(s for s, _ in scored) / len(scored), 3)
        rec["ranked"] = (
            rec["scoring"] == "hit" and rec.get("calibrated_n", 0) >= min_n and "brier" in rec
        )
        board[name] = rec

    ranking = sorted((k for k, v in board.items() if v["ranked"]), key=lambda k: board[k]["brier"])
    totals = {
        k: sum(v[k] for v in board.values())
        for k in ("n", "resolved", "pending", "overdue", "void")
    }
    return {
        "as_of": as_of,
        "min_n": min_n,
        "totals": totals,
        "ranking_by_brier": ranking,
        "agents": board,
    }


def board_from_db(db_path: str, *, today: date | None = None, min_n: int = 10) -> dict:
    """Build the board from a data-layer SQLite file, opened read-only."""
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    try:
        rows = [
            dict(r)
            for r in con.execute(
                "SELECT agent_name, confidence, resolution_date, outcome FROM predictions"
            )
        ]
    finally:
        con.close()
    return build_board(rows, today=today, min_n=min_n)
