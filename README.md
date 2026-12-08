# lenden-bot

A personal helper that builds a daily **shortlist** of loans on [LenDenClub](https://www.lendenclub.com/) and writes it to Excel or Google Sheets.

It does what you would do by hand: take the top Repeat Loans (filtered by tenure and risk grade) and check which of them also appear in Filling Fast. The matches are logged as `WOULD_INVEST`. **It never invests or clicks Add; you fund the loans yourself.**

> Unofficial and not affiliated with LenDenClub. It drives the website through a browser, which may be against their terms of service and can break whenever the site changes. Use at your own risk. Not financial advice.

## How it works
1. Playwright opens a persistent browser profile (`.profile/`). You log in once by hand (phone + OTP); the bot never sees credentials.
2. Repeat Loans: apply the filters, read the top N cards.
3. Filling Fast: apply the same filters, scroll until all N are found.
4. Match on name + score + amount + rate + tenure (the cards show no loan ID).
5. Write rows to a `Log` tab (every run) and a `Latest` tab (replaced each run).

## Setup
```bash
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\python -m playwright install chromium
copy config.example.json config.json
```
Edit `config.json` (filters, counts, sink). Then:
```bash
.venv\Scripts\python -m lenden_bot.main
```
On the first run (or when LenDenClub drops the session) a browser window opens: log in there and **leave it open**; the run continues by itself.

### Google Sheets (optional)
Set `"sink": "google_sheets"`. Create a Google Cloud service account, enable the Sheets and Drive APIs, save its JSON key under `secrets/`, and share your sheet with the account's email as **Editor**. Put the key path and sheet ID in `config.json`. Keep the key and `config.json` out of git (already in `.gitignore`).

### Daily schedule (Windows)
`run_daily.bat` wraps a run and logs to `output/run.log`; point a Task Scheduler job at it.

## Tests
```bash
.venv\Scripts\python -m pytest -q
```
See `RECON.md` for notes on how the site is structured.
