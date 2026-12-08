import json
import sys

from .matcher import decide
from .scraper import scrape_both
from .sinks import make_sink


def main() -> None:
    cfg = json.load(open("config.json"))
    if cfg["mode"] != "dry-run":
        sys.exit("Only dry-run is implemented. Live investing is intentionally not built yet.")
    repeat, filling = scrape_both(cfg)
    decisions = decide(repeat, filling, cfg)
    make_sink(cfg).write(decisions, cfg["mode"])
    hits = [d for d in decisions if d.action == "WOULD_INVEST"]
    print(f"Repeat (filtered): {len(repeat)} | Filling Fast (filtered): {len(filling)} | matches: {len(hits)}")
    for d in hits:
        print(f"  would invest Rs {d.amount} in {d.loan.name} ({d.loan.risk}, {d.loan.tenure}m)")
    print(f"Logged {len(decisions)} rows to {cfg.get('sink', 'excel')}")


if __name__ == "__main__":
    main()
