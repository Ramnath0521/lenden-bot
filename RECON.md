# LenDenClub recon (2026-10-01, read-only; nothing added or invested)

## Pages
- App: https://app.lendenclub.com (dashboard, Orders, Live Loans, Portfolio, Account)
- Dashboard > "Trending category" tiles: Repeat Loans, Filling Fast, Earn Daily, Earn Monthly
- All tiles open the same URL /manual-lending; the category is in-page state (title changes), not in the URL.
- Live Loans tab = the same /manual-lending page, uncategorised.

## Card fields (per loan)
name, LenDenClub Score, Loan Approved, Interest rate (p.a), Tenure, Repayment, Available to Fund, "Add" button.
No loan ID visible in the text -> matching Repeat <-> Filling Fast must use name + score + loan amount + rate + tenure.

## Filter & Sort modal (Filter tab + Sort tab)
- Loan Tenure: 2,3,4,5,6, 12 (Monthly), 12 (Daily) months
- Risk Category: A (High) 700-749 | AA (Medium) 750-849 | AAA (Low) 850+  -> risk is a score range
- Also: Repayment type, Interest rate bands, Borrower type, Monthly income, Loan amount, Remaining loan amount, Borrower age
- Buttons: Clear All, Apply

## Data source
Page fetches https://investor-api.lendenclub.com/api/ims/retail-investor/v5/web/available-loans (JSON). Not called directly yet.

## Observations
- Wallet balance is Rs 0, so the invest flow could not be inspected (and was not attempted).
- Cards appear sorted by "Available to Fund" ascending; the same borrowers appear in Repeat Loans and Filling Fast.
- List loads ~10 cards at a time; "Select all" and "up to 300 loans in one go" -> multi-add then one invest step.
- Repeat Loans tile carries a "Premium" badge.
