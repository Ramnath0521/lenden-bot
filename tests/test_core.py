from lenden_bot.matcher import decide
from lenden_bot.models import parse_loans
from lenden_bot.sinks import ExcelSink

SAMPLE = """Repeat Loans
Asha Verma

LenDenClub Score:

786

Loan Approved

₹5,000

Interest rate (p.a)

44.52%

Tenure

2 Month(s)

Repayment

Monthly

Available to Fund : ₹250

Add

Ravi Kumar

LenDenClub Score:

719

Loan Approved

₹4,500

Interest rate (p.a)

47.88%

Tenure

2 Month(s)

Repayment

Monthly

Available to Fund : ₹500

Add
"""
CFG = {"tenures": [2, 3], "risks": ["AAA", "AA"], "amount_per_loan": 250, "max_total_per_run": 250, "repeat_top_n": 5, "max_invest_count": 4}


def test_parse():
    a, b = parse_loans(SAMPLE)
    assert (a.name, a.score, a.amount, a.rate, a.tenure, a.available, a.risk) == \
        ("Asha Verma", 786, 5000, 44.52, 2, 250, "AA")
    assert b.risk == "A"


def test_decide_filters_and_budget():
    loans = parse_loans(SAMPLE)
    d = decide(loans, loans, CFG)
    assert len(d) == 1 and d[0].action == "WOULD_INVEST" and d[0].amount == 250  # Ravi is risk A: excluded
    assert decide(loans, [], CFG)[0].reason == "not in Filling Fast"


def test_excel_log_appends_latest_replaces(tmp_path):
    from openpyxl import load_workbook
    loans = parse_loans(SAMPLE)
    sink = ExcelSink(str(tmp_path / "x.xlsx"))
    sink.write(decide(loans, loans, CFG), "dry-run")
    sink.write(decide(loans, loans, CFG), "dry-run")
    wb = load_workbook(tmp_path / "x.xlsx")
    assert wb.sheetnames == ["Log", "Latest"]
    assert wb["Log"].max_row == 3  # header + 1 row per run, two runs
    assert wb["Latest"].max_row == 2  # header + latest run only


class _FakeTab:
    def __init__(self):
        self.values = []

    def get_all_values(self):
        return self.values

    def insert_row(self, row, index):
        self.values.insert(index - 1, list(row))

    def clear(self):
        self.values = []

    def update(self, values, range_name, value_input_option=None):
        start = int(range_name[1:]) - 1  # only "A<row>" ranges are used
        self.values[start:start + len(values)] = [list(r) for r in values]

    def freeze(self, rows=0):
        pass


class _FakeBook:
    def __init__(self):
        self.tabs = {}

    def worksheet(self, name):
        if name not in self.tabs:
            raise KeyError(name)
        return self.tabs[name]

    def add_worksheet(self, title, rows, cols):
        self.tabs[title] = _FakeTab()
        return self.tabs[title]


class _FakeClient:
    def __init__(self, book):
        self.book = book

    def open_by_key(self, key):
        return self.book


def test_google_sheets_sink_log_appends_latest_replaces():
    from lenden_bot.sinks import GoogleSheetsSink, HEADERS
    loans = parse_loans(SAMPLE)
    book = _FakeBook()
    sink = GoogleSheetsSink("unused.json", "sheet-id", client=_FakeClient(book))
    sink.write(decide(loans, loans, CFG), "dry-run")
    sink.write(decide(loans, loans, CFG), "dry-run")
    assert book.tabs["Log"].values[0] == HEADERS and len(book.tabs["Log"].values) == 3
    assert len(book.tabs["Latest"].values) == 2


def test_google_sheets_sink_repairs_missing_header():
    from lenden_bot.sinks import GoogleSheetsSink, HEADERS
    loans = parse_loans(SAMPLE)
    book = _FakeBook()
    book.add_worksheet("Log", 10, 13).values = [["old", "row"]]  # data where the header should be
    GoogleSheetsSink("unused.json", "id", client=_FakeClient(book)).write(decide(loans, loans, CFG), "dry-run")
    log = book.tabs["Log"].values
    assert log[0] == HEADERS and log[1] == ["old", "row"] and len(log) == 3


def test_make_sink_selection():
    import pytest
    from lenden_bot.sinks import ExcelSink, make_sink
    assert isinstance(make_sink({"sink": "excel", "excel_path": "x.xlsx"}), ExcelSink)
    with pytest.raises(ValueError):
        make_sink({"sink": "nope"})
