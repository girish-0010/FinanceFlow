# Changelog

## V2.0.0 — 16 December 2026 (UTC)

[Open the public demo](https://financeflow-portfolio.sunsetpeanut257.chatgpt.site). Published 16 December 2026 (UTC). It is an interactive browser demo with fictional data; no login, backend connection, or installation is needed. Refreshing resets demo changes.

| Area | V1 | V2 |
| --- | --- | --- |
| Dashboard | Basic dark dashboard and category chart | Responsive workspace, light/dark modes, month/year views, interactive charts, and search filters that leave headline totals intact |
| Transactions | Signed-in users could log, edit, delete, search, and categorize income and expenses | Private per-user categories, Cash/Bank accounts, opening balances, notes, account-aware validation, and undo for the last deletion |
| Transfers | No dedicated record type | Cash-to-Bank and Bank-to-Cash history, source-funds checks, and no double-counting in income or spending |
| Savings | Basic balance and daily-limit view | Goal targets, deadlines, contributions, available-to-spend totals after savings, budget-based guidance, and goal-pace insights |
| Insights | Spending-by-category visualization | Matched-date spending comparisons that report higher, lower, or steady spending and link to the relevant records |
| Testing and setup | Early Django project | 31 automated tests, fictional local demo data, documented setup, and a public browser demo |

The [V1 branch](https://github.com/girish-0010/FinanceFlow/tree/v1) preserves the original source. The Python/Django application is in this repository; the public demo demonstrates the interface without hosting personal accounts.
