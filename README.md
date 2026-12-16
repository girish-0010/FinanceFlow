# FinanceFlow

A personal finance tracker built with Python and Django. Track Cash and Bank balances, record transfers without counting them as expenses, set savings goals, and see what changed in your spending.

**[Try the interactive demo](https://financeflow-portfolio.sunsetpeanut257.chatgpt.site)** · Published 16 December 2026 (UTC). No installation or FinanceFlow account. It uses fictional data and resets on refresh.

1. Try a sample expense and see which totals change.
2. Move fictional money between Cash and Bank and see why income and expenses stay the same.
3. Open Savings, log a contribution, and see whether you’re on pace for a goal.

## V2.0.0

[What changed from V1 to V2](CHANGELOG.md) · [Original V1 source](https://github.com/girish-0010/FinanceFlow/tree/v1)

## What’s in V2

Django handles sign-in, user-owned transactions, Cash and Bank balance validation, opening balances, transfer history, and undo for the last deletion. The dashboard compares recorded spending over matched periods. Savings insights use a target, a deadline, and logged contributions to show progress and pace.

The public demo is browser-only. To try real Django sign-in and persistence on your own computer, follow the setup below.

## Run locally

Create and activate a virtual environment, then install dependencies with `python -m pip install -r requirements.txt`.

Set `DJANGO_DEBUG=1` for local development (`export DJANGO_DEBUG=1` in Bash; `$env:DJANGO_DEBUG = '1'` in PowerShell). Then run:

```sh
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

The demo command creates an isolated local account with fictional transactions and prints its generated password. Open http://127.0.0.1:8000 and sign in. For your own account, use `python manage.py createsuperuser`.

## Tests

Run `python manage.py test` with the same local environment. Back up any V1 database before upgrading: the V2 migration copies categories referenced by existing transactions into each account.

For deployment, leave debug off, set a strong `DJANGO_SECRET_KEY` and set `DJANGO_ALLOWED_HOSTS`. Rotate any deployment key previously committed to source control.

## Savings goals

Set a target and deadline, log contributions, and optionally enter a monthly budget to see a daily spending guide. This guide covers the selected goal, counts recorded expenses, and excludes future bills. The app does not move money.

## Opening balances and safe edits

Use **Accounts** to record starting Cash and Bank balances without counting them as income. FinanceFlow blocks an edit or deletion if it introduces or worsens a shortfall later in either account. The last successful transaction or transfer deletion can be undone in the current session.

Monthly insights compare recorded expenses through the same day in both months and link back to the matching expenses. They report higher, lower, or unchanged spending, not whether a long-term plan is on track.

## Roadmap

Monthly budgets and reports, recurring bills with separate planned and paid states, and explainable spending insights.
