from dataclasses import dataclass

from .models import Loan


@dataclass
class Decision:
    loan: Loan
    in_filling_fast: bool
    action: str  # WOULD_INVEST | SKIPPED
    amount: int
    reason: str


def passes_filters(loan: Loan, cfg: dict) -> bool:
    return loan.tenure in cfg["tenures"] and loan.risk in cfg["risks"]


def top_candidates(repeat: list[Loan], cfg: dict) -> list[Loan]:
    """The first N Repeat Loans (after filters) that we look for in Filling Fast."""
    return [l for l in repeat if passes_filters(l, cfg)][: cfg["repeat_top_n"]]


def decide(repeat: list[Loan], filling: list[Loan], cfg: dict) -> list[Decision]:
    """Walk the top Repeat Loans; invest (up to max_invest_count) where also in Filling Fast."""
    ff_keys = {l.key for l in filling}
    budget = cfg["max_total_per_run"]
    slots = cfg["max_invest_count"]
    decisions = []
    for loan in top_candidates(repeat, cfg):
        found = loan.key in ff_keys
        if not found:
            decisions.append(Decision(loan, False, "SKIPPED", 0, "not in Filling Fast"))
            continue
        amt = min(cfg["amount_per_loan"], loan.available, budget)
        if slots <= 0 or amt <= 0:
            reason = ("loan count limit reached" if slots <= 0
                      else "run budget exhausted" if budget <= 0 else "nothing available to fund")
            decisions.append(Decision(loan, True, "SKIPPED", 0, reason))
            continue
        budget -= amt
        slots -= 1
        decisions.append(Decision(loan, True, "WOULD_INVEST", amt, "matched in Filling Fast"))
    return decisions
