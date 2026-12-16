# FinanceFlow V2

A Django finance tracker with private transactions and categories, monthly and yearly dashboards, and interactive spending charts. Search and category filters change the transaction list, not the dashboard totals.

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
