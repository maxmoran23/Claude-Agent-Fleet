"""Tests for fleet_core.kernel.caveat_carry (docs/patterns/caveat-carry.md).

Fixtures are constructed lead/detail pairs shaped like real agent output: a short
headline block and the longer thread it summarizes. Some figures are adapted from
agent output over public on-chain and sanctions-list data.
"""

from __future__ import annotations

from fleet_core.kernel import check_carry, claim_numbers

DETAIL = (
    "Exit flow: $5.8M left through unlisted wallets (INFERENCE from 2 shared payers).\n"
    "The public list holds 64,558 addresses; 91.7% are third-party flags "
    "(PARTIAL: 2,000-row sample).\n"
    "Spot low $41,679 on Thursday (observed on two venues)."
)


def test_bare_repeats_of_caveated_numbers_are_flagged():
    lead = (
        "Sanctioned funds exit via unlisted wallets ($5.8M)\n"
        "List is 91.7% third-party flags\n"
        "Spot low $41,679"
    )
    result = check_carry(lead, DETAIL)
    assert not result["ok"]
    assert {d["number"] for d in result["dropped"]} == {"5.8m", "91.7%"}
    by_number = {d["number"]: d for d in result["dropped"]}
    assert by_number["5.8m"]["detail_caveat"] == "INFERENCE"
    assert by_number["91.7%"]["detail_caveat"] == "PARTIAL"


def test_observed_numbers_pass_bare():
    result = check_carry("Spot low $41,679", DETAIL)
    assert result["ok"]


def test_lead_line_that_keeps_the_caveat_passes():
    lead = (
        "Unlisted-wallet exits ($5.8M, INFERENCE)\n"
        "List ~91.7% third-party flags (PARTIAL)\n"
        "Spot low $41,679"
    )
    assert check_carry(lead, DETAIL)["ok"]


def test_numbers_only_in_detail_are_not_required_in_lead():
    result = check_carry("Unlisted-wallet exits ($5.8M, INFERENCE)", DETAIL)
    assert result["ok"]
    assert result["caveated_numbers"] >= 3


def test_comma_counts_normalize_and_years_are_ignored():
    dropped = check_carry("Sample of 2,000 rows", "2,000 rows checked (PARTIAL)")["dropped"]
    assert dropped[0]["number"] == "2000"
    assert check_carry("Due 2027", "2027 deadline, UNCONFIRMED")["ok"]


def test_small_integers_are_not_claims_but_small_percentages_are():
    assert claim_numbers("12 of 31 desks on day 9") == set()
    assert claim_numbers("down 7% to $9") == {"7%", "9"}


def test_unit_suffixes_normalize_across_layers():
    assert claim_numbers("$1.3bn") == claim_numbers("1.3b")
    result = check_carry("Outflow 1.3B", "Outflow of $1.3bn (ESTIMATED from 4 venues)")
    assert [d["number"] for d in result["dropped"]] == ["1.3b"]


def test_sample_size_caveat_is_recognized():
    result = check_carry("Hit rate 80%", "Hit rate 80% (n=5, too small to rank).")
    assert not result["ok"]
    assert result["dropped"][0]["detail_caveat"].lower().startswith("n=")


def test_empty_inputs_are_clean():
    assert check_carry("", "") == {"ok": True, "dropped": [], "caveated_numbers": 0}
