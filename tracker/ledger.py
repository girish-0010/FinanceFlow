from collections import defaultdict
from decimal import Decimal

from .models import Expense, OpeningBalance, Transfer

ACCOUNTS = ('CASH', 'BANK')
ZERO = Decimal('0')


def _events(user, previous=None, replacement=None):
    days = defaultdict(lambda: {account: ZERO for account in ACCOUNTS})
    for model in (OpeningBalance, Expense, Transfer):
        rows = model.objects.filter(user=user)
        if previous is not None and isinstance(previous, model) and previous.pk is not None:
            rows = rows.exclude(pk=previous.pk)
        for item in rows.iterator():
            _apply(days, item)
    if replacement is not None:
        _apply(days, replacement)
    return days


def _apply(days, row):
    amount = Decimal(row.amount)
    if isinstance(row, Transfer):
        source, destination = ('CASH', 'BANK') if row.direction == 'CASH_TO_ONLINE' else ('BANK', 'CASH')
        days[row.date][source] -= amount
        days[row.date][destination] += amount
    elif row.account in ACCOUNTS:
        sign = -1 if isinstance(row, Expense) and row.transaction_type == 'EXPENSE' else 1
        days[row.date][row.account] += sign * amount


def worsening_shortfall(user, previous=None, replacement=None):
    """Do not introduce or worsen an end-of-day shortfall on any affected date."""
    before = _events(user)
    after = _events(user, previous, replacement)
    running_before = {account: ZERO for account in ACCOUNTS}
    running_after = running_before.copy()
    for day in sorted(before.keys() | after.keys()):
        for account in ACCOUNTS:
            running_before[account] += before[day][account]
            running_after[account] += after[day][account]
            if running_after[account] < min(ZERO, running_before[account]):
                return f'This change would leave {account.title()} short on {day:%d %b %Y}. Check the later expenses and transfers first.'
    return None
