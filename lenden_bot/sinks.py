"""Output sinks. main.py talks to the Sink interface only, so a Google Sheets
sink can replace ExcelSink later without touching scraping or matching."""
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook

from .matcher import Decision

HEADERS = ["Run time", "Mode", "Name", "Score", "Risk", "Tenure (m)", "Rate %", "Loan amount",
           "Available to fund", "In Filling Fast", "Action", "Amount", "Reason"]


class Sink(ABC):
    @abstractmethod
    def write(self, decisions: list[Decision], mode: str) -> None: ...


def build_rows(decisions: list[Decision], mode: str) -> list[list]:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    return [[now, mode, d.loan.name, d.loan.score, d.loan.risk, d.loan.tenure, d.loan.rate, d.loan.amount,
             d.loan.available, "Yes" if d.in_filling_fast else "No", d.action, d.amount, d.reason]
            for d in decisions]


def make_sink(cfg: dict) -> Sink:
    kind = cfg.get("sink", "excel")
    if kind == "excel":
        return ExcelSink(cfg["excel_path"])
    if kind == "google_sheets":
        return GoogleSheetsSink(**cfg["google_sheets"])
    raise ValueError(f"Unknown sink '{kind}' (use 'excel' or 'google_sheets')")


class GoogleSheetsSink(Sink):
    """Same two tabs as ExcelSink: 'Log' (appended) and 'Latest' (replaced each run).

    Auth is a Google service account: create one, download its JSON key to the path in
    `credentials_file`, and share the spreadsheet with the service account's email as Editor.
    """

    def __init__(self, credentials_file: str, spreadsheet_id: str, client=None):
        if client is None:
            import gspread  # imported lazily so Excel-only users need no Google setup
            client = gspread.service_account(filename=credentials_file)
        self.book = client.open_by_key(spreadsheet_id)

    def _tab(self, name: str):
        try:
            return self.book.worksheet(name)
        except Exception:  # gspread.WorksheetNotFound; kept generic so tests can use fakes
            return self.book.add_worksheet(title=name, rows=200, cols=len(HEADERS))

    def write(self, decisions: list[Decision], mode: str) -> None:
        rows = build_rows(decisions, mode)
        log, latest = self._tab("Log"), self._tab("Latest")
        values = log.get_all_values()
        if not values:
            log.update(values=[HEADERS], range_name="A1")
            log.freeze(rows=1)
            values = [HEADERS]
        elif values[0] != HEADERS:  # header missing: insert it above whatever is there
            log.insert_row(HEADERS, 1)
            log.freeze(rows=1)
            values = [HEADERS] + values
        if rows:  # explicit position instead of append_*, which guesses where the "table" ends
            log.update(values=rows, range_name=f"A{len(values) + 1}", value_input_option="USER_ENTERED")
        latest.clear()
        latest.update(values=[HEADERS] + rows, range_name="A1", value_input_option="USER_ENTERED")
        latest.freeze(rows=1)


class ExcelSink(Sink):
    """'Log' tab: every run appended. 'Latest' tab: replaced on each run."""

    def __init__(self, path: str):
        self.path = Path(path)

    def write(self, decisions: list[Decision], mode: str) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        wb = load_workbook(self.path) if self.path.exists() else Workbook()
        log = self._sheet(wb, "Log", fresh=False)
        latest = self._sheet(wb, "Latest", fresh=True)
        for row in build_rows(decisions, mode):
            log.append(row)
            latest.append(row)
        for ws in (log, latest):
            for col in ws.columns:
                ws.column_dimensions[col[0].column_letter].width = min(40, max(len(str(c.value or "")) for c in col) + 2)
        wb.active = wb.sheetnames.index("Latest")
        wb.save(self.path)  # fails if the file is open in Excel; close it first

    @staticmethod
    def _sheet(wb: Workbook, name: str, fresh: bool):
        if name in wb.sheetnames and not fresh:
            return wb[name]
        if name in wb.sheetnames:
            del wb[name]
        if wb.sheetnames == ["Sheet"]:  # brand-new workbook: rename the default sheet instead of keeping it
            ws = wb["Sheet"]
            ws.title = name
        else:
            ws = wb.create_sheet(name)
        ws.append(HEADERS)
        ws.freeze_panes = "A2"
        return ws
