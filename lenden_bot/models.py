import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Loan:
    name: str
    score: int
    amount: int
    rate: float
    tenure: int
    repayment: str
    available: int

    @property
    def risk(self) -> str:
        if self.score > 849:
            return "AAA"
        if self.score >= 750:
            return "AA"
        if self.score >= 700:
            return "A"
        return "below A"

    @property
    def key(self) -> tuple:
        """No loan ID is exposed on the cards, so identity = name + terms."""
        return (re.sub(r"\s+", " ", self.name).strip().lower(), self.score, self.amount, self.rate, self.tenure)


def parse_loans(text: str) -> list[Loan]:
    """Parse the visible text of a loan list page into Loan objects.

    Each card reads: <name> / LenDenClub Score: / <score> / Loan Approved / ₹x /
    Interest rate (p.a) / x% / Tenure / n Month(s) / Repayment / Monthly /
    Available to Fund : ₹x / Add
    """
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    loans, seen = [], set()
    for i, line in enumerate(lines):
        if line != "LenDenClub Score:" or i == 0:
            continue
        try:
            block = lines[i : i + 14]
            name = lines[i - 1]
            score = int(block[1])
            amount = _money(block[block.index("Loan Approved") + 1])
            rate = float(block[block.index("Interest rate (p.a)") + 1].rstrip("%"))
            tenure = int(block[block.index("Tenure") + 1].split()[0])
            repayment = block[block.index("Repayment") + 1]
            avail = next(_money(b) for b in block if b.startswith("Available to Fund"))
        except (ValueError, IndexError, StopIteration):
            continue
        loan = Loan(name, score, amount, rate, tenure, repayment, avail)
        if loan.key not in seen:
            seen.add(loan.key)
            loans.append(loan)
    return loans


def _money(s: str) -> int:
    return int(re.sub(r"[^\d]", "", s.split(":")[-1]))
