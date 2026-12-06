"""Caveat carry-through: does a summary keep the caveats its own detail puts on a number?

Reference implementation of docs/patterns/caveat-carry.md. An agent publishes a
short lead (the headline other agents and the operator read) and a longer
detail layer (thread, appendix, full report). When the detail says a figure is
INFERENCE, PARTIAL, SIMULATED, PROJECTED, UNVERIFIED or similar, and the lead
repeats the figure without that mark, the lead now states as fact what the
agent itself only inferred. Downstream consumers quote the lead.

Rule checked here: every claim-bearing number in the lead that also appears in
a detail sentence carrying a caveat marker must carry a caveat marker on its
own lead line. Deterministic, stdlib only, no network, no model call.

Claim-bearing numbers are amounts, percentages, decimals and multi-digit
counts (``$5.8M``, ``91.7%``, ``0.94``, ``2,000``). Bare one- and two-digit
integers and bare four-digit years are ignored: they are dates and small
counts far more often than claims.
"""

from __future__ import annotations

import re

CAVEAT_TERMS = (
    r"INFERENCE|INFERRED|PARTIAL|SIMULATED|PROJECTED|ESTIMATED|SPECULATIVE|UNVERIFIED|"
    r"UNCONFIRMED|CLAIMED|ALLEGED|PRELIMINARY|DERIVED|n\s?=\s?[1-9]\b|single[- ]source|"
    r"not (yet )?verified|approx(imately)?\.?|~|≈|est\.|rumou?r"
)
CAVEAT_RE = re.compile(CAVEAT_TERMS, re.IGNORECASE)
NUM_RE = re.compile(r"\$?\d[\d,]*(?:\.\d+)?\s?(?:%|[kKmMbB]n?\b|bp\b)?")
YEAR_RE = re.compile(r"20\d\d")
SENTENCE_SPLIT = re.compile(r"(?<=[.;!?])\s+|\n+")


def _norm(token: str) -> str:
    t = token.replace(",", "").replace(" ", "").lower().lstrip("$")
    return t[:-1] if t.endswith(("mn", "bn", "kn")) else t


def claim_numbers(text: str) -> set[str]:
    """Return the normalized claim-bearing numbers in ``text``.

    ``$5.8M`` and ``5.8m`` normalize to ``5.8m``; ``2,000`` to ``2000``.
    """
    out: set[str] = set()
    for match in NUM_RE.finditer(text):
        token = match.group(0).strip()
        digits = re.sub(r"[^\d.]", "", token)
        if not digits:
            continue
        small_int = digits.isdigit() and len(digits) <= 2
        if small_int and not token.endswith("%") and "$" not in token:
            continue
        if YEAR_RE.fullmatch(token):
            continue
        out.add(_norm(token))
    return out


def _sentences(text: str) -> list[str]:
    return [s.strip() for s in SENTENCE_SPLIT.split(text) if s.strip()]


def check_carry(lead: str, detail: str) -> dict:
    """Compare a lead against its detail layer.

    Returns ``{"ok": bool, "dropped": [...], "caveated_numbers": int}``. Each
    dropped entry names the number, the caveat the detail attached, the lead
    line that repeated it bare, and the detail sentence it came from.
    """
    caveated: dict[str, tuple[str, str]] = {}
    for sentence in _sentences(detail):
        marker = CAVEAT_RE.search(sentence)
        if not marker:
            continue
        for number in claim_numbers(sentence):
            caveated.setdefault(number, (marker.group(0), sentence[:220]))

    dropped = []
    for line in (ln.strip() for ln in lead.splitlines()):
        if not line or CAVEAT_RE.search(line):
            continue
        for number in sorted(claim_numbers(line)):
            if number in caveated:
                caveat, source = caveated[number]
                dropped.append(
                    {
                        "number": number,
                        "detail_caveat": caveat,
                        "lead_line": line[:220],
                        "detail_sentence": source,
                    }
                )
    return {"ok": not dropped, "dropped": dropped, "caveated_numbers": len(caveated)}
