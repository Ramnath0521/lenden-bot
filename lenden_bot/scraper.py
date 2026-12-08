"""Read-only scraping of LenDenClub's Repeat Loans / Filling Fast lists.

Uses a persistent browser profile so you log in once by hand (phone + OTP);
the bot never sees credentials. Nothing here clicks Add or Invest.

Every step saves a screenshot + page text to output/debug/ so failures can be diagnosed.
"""
import re
from pathlib import Path

from playwright.sync_api import Page, sync_playwright
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from urllib.parse import urlparse

from .matcher import top_candidates
from .models import Loan, parse_loans

DASHBOARD = "https://app.lendenclub.com/dashboard"
PROFILE_DIR = Path(".profile")
DEBUG_DIR = Path("output/debug")
EMPTY_OR_CARDS = re.compile(r"LenDenClub Score:|All loans are funded|No loans match your filters")
RISK_LABEL = {"AAA": r"^AAA \(Low\)", "AA": r"^AA \(Medium\)", "A": r"^A \(High\)"}


def _debug(page: Page, name: str) -> None:
    DEBUG_DIR.mkdir(parents=True, exist_ok=True)
    try:
        page.screenshot(path=str(DEBUG_DIR / f"{name}.png"))
        (DEBUG_DIR / f"{name}.txt").write_text(page.inner_text("body"), encoding="utf-8")
    except Exception as e:  # debug output must never break a run
        print(f"  (debug dump '{name}' failed: {e})")


def _ensure_logged_in(page: Page) -> None:
    # Not "networkidle": the app polls analytics endpoints forever.
    tile = page.get_by_text("Repeat Loans", exact=True)
    page.goto(DASHBOARD, wait_until="domcontentloaded")
    try:
        tile.wait_for(timeout=15000)
    except PlaywrightTimeoutError:
        print("Not logged in: log in (phone + OTP) in the opened browser window. "
              "Do NOT close the window; the bot continues by itself. Waiting up to 5 minutes...", flush=True)
        page.goto("https://app.lendenclub.com/", wait_until="domcontentloaded")
        try:
            # The login page lives at "/"; once login succeeds the app moves to another path.
            for _ in range(150):
                page.wait_for_timeout(2000)
                if urlparse(page.url).path.strip("/") or tile.count():
                    break
            else:
                raise RuntimeError("Login not completed within 5 minutes")
            print("Login detected, continuing. Leave the window open.", flush=True)
            page.goto(DASHBOARD, wait_until="domcontentloaded")
            tile.wait_for(timeout=30000)
        except PlaywrightError as e:
            if "closed" in str(e).lower():
                raise RuntimeError("The browser window was closed before the run finished. "
                                   "Leave it open after logging in.") from None
            raise


def _open_category(page: Page, tile: str) -> bool:
    """Open a category page. Returns False if it shows an empty state instead of loans."""
    page.goto(DASHBOARD, wait_until="domcontentloaded")
    label = page.get_by_text(tile, exact=True).first
    label.wait_for(timeout=30000)
    label.scroll_into_view_if_needed()
    # Clicking the label text alone does nothing on this page; the tappable area is the icon above it.
    box = label.bounding_box()
    page.mouse.click(box["x"] + box["width"] / 2, box["y"] - 35)
    try:
        page.wait_for_url("**/manual-lending", timeout=8000)
    except PlaywrightTimeoutError:
        label.click()  # fallback
        page.wait_for_url("**/manual-lending", timeout=15000)
    page.get_by_text(EMPTY_OR_CARDS).first.wait_for(timeout=30000)
    return page.get_by_text("LenDenClub Score:").count() > 0


def _tick(page: Page, pattern: re.Pattern) -> None:
    # The label text is not clickable; the MUI checkbox sits next to it inside the same pill.
    pill = page.get_by_text(pattern).locator("xpath=ancestor::label[1]/..")
    pill.locator("input[type=checkbox]").check(force=True)


def _apply_filters(page: Page, cfg: dict, tag: str) -> None:
    page.get_by_text("Filter & Sort").first.click()
    page.get_by_text("Loan Tenure").wait_for()
    # Not "Clear All": it applies and closes the panel. check() only ticks boxes that are not already ticked.
    for t in cfg["tenures"]:
        _tick(page, re.compile(rf"^{t} Months$"))
    for r in cfg["risks"]:
        _tick(page, re.compile(RISK_LABEL[r]))
    _debug(page, f"{tag}_2_filter_selected")
    page.get_by_text("Apply", exact=True).click()
    page.get_by_text("Loan Tenure").wait_for(state="hidden", timeout=15000)  # modal closed
    _wait_for_filtered_list(page, cfg)


def _wait_for_filtered_list(page: Page, cfg: dict, timeout_s: int = 20) -> None:
    """After Apply the list can keep showing the old, unfiltered cards for a few seconds."""
    from .matcher import passes_filters
    for _ in range(timeout_s):
        page.wait_for_timeout(1000)
        cards = parse_loans(page.inner_text("body"))
        if not cards or all(passes_filters(l, cfg) for l in cards):
            return
    print("    warning: list still shows loans outside the filters; relying on client-side filtering", flush=True)


def _scroll_all(page: Page, max_loans: int, targets: set | None = None) -> str:
    """Scroll the list until all targets are found, the cap is hit, or no new cards load."""
    stable, last = 0, -1
    cards = page.get_by_text("LenDenClub Score:")
    while stable < 5:
        n = cards.count()
        print(f"    cards loaded: {n}", flush=True)
        if n >= max_loans:
            break
        if targets and targets <= {l.key for l in parse_loans(page.inner_text("body"))}:
            print("    all targets found, stopping scroll", flush=True)
            break
        stable = stable + 1 if n == last else 0
        last = n
        cards.last.scroll_into_view_if_needed()  # lazy-load triggers on reaching the end of the list
        page.mouse.move(400, 450)
        page.mouse.wheel(0, 3000)
        page.wait_for_timeout(2000)
    return page.inner_text("body")


def scrape_category(page: Page, tile: str, cfg: dict, max_loans: int, targets: set | None = None) -> list[Loan]:
    tag = tile.lower().replace(" ", "_")
    print(f"[{tile}] opening", flush=True)
    has_loans = _open_category(page, tile)
    _debug(page, f"{tag}_1_opened")
    if not has_loans:
        print(f"[{tile}] page shows no loans right now, nothing to scan", flush=True)
        return []
    print(f"[{tile}] applying filters", flush=True)
    _apply_filters(page, cfg, tag)
    _debug(page, f"{tag}_3_filtered")
    if page.get_by_text("LenDenClub Score:").count() == 0:
        print(f"[{tile}] no loans match the filters", flush=True)
        return []
    loans = parse_loans(_scroll_all(page, max_loans, targets))
    _debug(page, f"{tag}_4_scrolled")
    print(f"[{tile}] parsed {len(loans)} loans", flush=True)
    return loans


def scrape_both(cfg: dict) -> tuple[list[Loan], list[Loan]]:
    with sync_playwright() as p:
        ctx = p.chromium.launch_persistent_context(str(PROFILE_DIR), headless=False,
                                                   viewport={"width": 800, "height": 900})
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        try:
            _ensure_logged_in(page)
            repeat = scrape_category(page, "Repeat Loans", cfg, max_loans=cfg["repeat_top_n"])
            targets = {l.key for l in top_candidates(repeat, cfg)}
            filling = scrape_category(page, "Filling Fast", cfg, cfg["max_loans_scanned"], targets)
        except Exception:
            _debug(page, "error_state")
            raise
        finally:
            ctx.close()
    return repeat, filling
