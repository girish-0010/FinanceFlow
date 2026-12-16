from calendar import monthrange
from datetime import timedelta
from decimal import Decimal

from django.db.models import Sum

from .models import Expense


def spending_insight(user, selected, today):
    if selected > today:
        return None
    previous = (selected - timedelta(days=1)).replace(day=1)
    last = today.day if (selected.year, selected.month) == (today.year, today.month) else monthrange(selected.year, selected.month)[1]
    through = min(last, monthrange(previous.year, previous.month)[1])

    def grouped(month):
        query = Expense.objects.filter(user=user, transaction_type='EXPENSE', date__year=month.year,
                                       date__month=month.month, date__day__lte=through)
        return {row['category_id']: (row['category__name'] or 'Uncategorized', row['total'])
                for row in query.values('category_id', 'category__name').annotate(total=Sum('amount'))}

    current, prior = grouped(selected), grouped(previous)
    if not current or not prior:
        return None
    zero = Decimal('0')
    now_total = sum((value[1] for value in current.values()), zero)
    then_total = sum((value[1] for value in prior.values()), zero)
    change = now_total - then_total
    tone = 'lower' if change < 0 else 'higher' if change > 0 else 'steady'
    ranked = []
    for key in current.keys() | prior.keys():
        label = (current.get(key) or prior[key])[0]
        now = current.get(key, ('', zero))[1]
        old = prior.get(key, ('', zero))[1]
        delta = now - old
        if change and delta * change > 0:
            ranked.append((abs(delta), label, key, now, old))
    driver = max(ranked, key=lambda row: (row[0], row[1], str(row[2])), default=None)
    return {'tone': tone, 'change': abs(change), 'through': through, 'month': selected, 'previous': previous,
            'driver': {'magnitude': driver[0], 'label': driver[1], 'category': driver[2] or 'uncategorized',
                       'current': driver[3], 'previous_total': driver[4]} if driver else None}
