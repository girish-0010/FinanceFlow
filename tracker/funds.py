from decimal import Decimal

from django.db.models import Sum

from .models import Expense, OpeningBalance, Transfer


def tracked_funds(user, through, excluding_transfer=None, excluding_expense=None):
    """Balance of assigned entries and recorded transfers through the selected date."""
    net = {'CASH': Decimal('0'), 'BANK': Decimal('0')}
    for opening in OpeningBalance.objects.filter(user=user, date__lte=through):
        net[opening.account] += opening.amount
    entries = Expense.objects.filter(user=user, date__lte=through, account__in=net)
    if excluding_expense is not None:
        entries = entries.exclude(pk=excluding_expense)
    for row in entries.values('account', 'transaction_type').annotate(total=Sum('amount')):
        sign = 1 if row['transaction_type'] == 'INCOME' else -1
        net[row['account']] += row['total'] * sign
    moves = Transfer.objects.filter(user=user, date__lte=through)
    if excluding_transfer is not None:
        moves = moves.exclude(pk=excluding_transfer)
    for row in moves.values('direction').annotate(total=Sum('amount')):
        source, destination = ('CASH', 'BANK') if row['direction'] == 'CASH_TO_ONLINE' else ('BANK', 'CASH')
        net[source] -= row['total']
        net[destination] += row['total']
    return net
