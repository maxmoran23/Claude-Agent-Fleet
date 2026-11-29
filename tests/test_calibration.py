"""Tests for fleet_core.kernel.calibration (docs/patterns/calibration-board.md).

The database tests build a real SQLite file from schemas/data-layer.sql, so the
board is exercised against the shipped schema rather than a stand-in.
"""

from __future__ import annotations

import sqlite3
from datetime import date
from pathlib import Path

import pytest

from fleet_core.kernel import board_from_db, build_board, normalize_confidence

SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "data-layer.sql"
TODAY = date(2026, 11, 29)


def _row(agent, outcome, confidence, resolution_date="2026-11-01", **extra):
    return {
        "agent_name": agent,
        "outcome": outcome,
        "confidence": confidence,
        "resolution_date": resolution_date,
        **extra,
    }


def test_normalize_confidence_scales():
    assert normalize_confidence(0.7) == 0.7
    assert normalize_confidence(70) == pytest.approx(0.7)
    assert normalize_confidence("0.25") == 0.25
    assert normalize_confidence(250) is None
    assert normalize_confidence(-0.1) is None
    assert normalize_confidence("high") is None
    assert normalize_confidence(None) is None
    assert normalize_confidence(True) is None


def test_brier_and_overconfidence_math():
    rows = [
        _row("a", "correct", 0.9),
        _row("a", "incorrect", 0.9),
        _row("a", "correct", 0.6),
        _row("a", "incorrect", 0.6),
    ]
    rec = build_board(rows, today=TODAY, min_n=1)["agents"]["a"]
    assert rec["scoring"] == "hit"
    assert rec["hit_rate"] == 0.5
    assert rec["mean_confidence"] == 0.75
    assert rec["overconfidence"] == 0.25
    # ((0.1^2) + (0.9^2) + (0.4^2) + (0.6^2)) / 4 = 0.335
    assert rec["brier"] == pytest.approx(0.335)


def test_underconfidence_is_reported_as_a_negative_gap():
    rows = [_row("u", "correct", 0.6) for _ in range(9)] + [_row("u", "incorrect", 0.6)]
    rec = build_board(rows, today=TODAY, min_n=1)["agents"]["u"]
    assert rec["hit_rate"] == 0.9
    assert rec["overconfidence"] == pytest.approx(-0.3)


def test_pending_past_resolution_date_is_overdue():
    rows = [
        _row("p", "pending", 0.5, "2026-11-01"),
        _row("p", "pending", 0.5, "2027-01-01"),
        _row("p", None, 0.5, "2026-10-01"),
    ]
    rec = build_board(rows, today=TODAY)["agents"]["p"]
    assert rec["pending"] == 3
    assert rec["overdue"] == 2
    assert rec["scoring"] == "none"
    assert rec["ranked"] is False


def test_void_and_unrecognized_labels_are_never_scored():
    rows = [
        _row("v", "ambiguous", 0.9),
        _row("v", "superseded by v2", 0.9),
        _row("v", "mostly right?", 0.9),
        _row("v", "correct", 0.9),
    ]
    rec = build_board(rows, today=TODAY, min_n=1)["agents"]["v"]
    assert rec["void"] == 2
    assert rec["unrecognized"] == 1
    assert rec["resolved"] == 1
    assert rec["outcome_labels"] == 4


def test_continuous_scores_are_never_blended_into_the_ranking():
    rows = [_row("h", "correct", 0.8) for _ in range(10)]
    rows += [_row("c", "resolved", 0.8, outcome_score=0.18) for _ in range(10)]
    board = build_board(rows, today=TODAY, min_n=10)
    assert board["agents"]["c"]["scoring"] == "continuous"
    assert board["agents"]["c"]["mean_outcome_score"] == 0.18
    assert "brier" not in board["agents"]["c"]
    assert board["ranking_by_brier"] == ["h"]


def test_min_n_gates_the_ranking_and_unusable_confidence_is_counted():
    rows = [_row("small", "correct", 0.7) for _ in range(4)]
    rows += [_row("big", "correct", 70) for _ in range(12)]
    rows.append(_row("big", "incorrect", "certain"))
    board = build_board(rows, today=TODAY, min_n=10)
    assert board["ranking_by_brier"] == ["big"]
    big = board["agents"]["big"]
    assert big["rescaled_confidence"] == 12
    assert big["bad_confidence"] == 1
    assert big["resolved"] == 13
    assert big["calibrated_n"] == 12  # the unusable confidence is scored for hits, not calibration
    assert big["hit_rate"] == pytest.approx(12 / 13, abs=1e-3)


def test_ranking_orders_by_brier_ascending():
    sharp = [_row("sharp", "correct", 0.9) for _ in range(9)] + [_row("sharp", "incorrect", 0.1)]
    dull = [_row("dull", "correct", 0.5) for _ in range(5)] + [
        _row("dull", "incorrect", 0.5) for _ in range(5)
    ]
    board = build_board(sharp + dull, today=TODAY, min_n=10)
    assert board["ranking_by_brier"] == ["sharp", "dull"]
    assert board["agents"]["dull"]["brier"] == 0.25


def test_board_from_db_reads_the_shipped_schema(tmp_path):
    db = tmp_path / "fleet.db"
    con = sqlite3.connect(db)
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    con.executemany(
        "INSERT INTO predictions (agent_name, prediction_timestamp, topic, prediction_text,"
        " confidence, resolution_date, outcome) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [
            (
                "reg",
                "2026-10-01",
                "rule",
                f"call {i}",
                0.8,
                "2026-11-01",
                "correct" if i < 8 else "incorrect",
            )
            for i in range(10)
        ]
        + [("reg", "2026-10-01", "rule", "open call", 0.6, "2026-11-15", "pending")],
    )
    con.commit()
    con.close()

    board = board_from_db(str(db), today=TODAY, min_n=10)
    rec = board["agents"]["reg"]
    assert board["ranking_by_brier"] == ["reg"]
    assert rec["hit_rate"] == 0.8
    assert rec["overdue"] == 1
    assert rec["brier"] == pytest.approx((8 * 0.04 + 2 * 0.64) / 10)
    assert board["totals"]["n"] == 11
