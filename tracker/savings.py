from calendar import monthrange
from decimal import Decimal, ROUND_CEILING, ROUND_DOWN

PAISE = Decimal('0.01')
ZERO = Decimal('0.00')


def savings_plan(*, today, deadline, target, saved, saved_this_month, budget, spent):
    remaining = max(ZERO, target - saved)
    overdue = deadline < today and remaining > 0
    daily = None if overdue else (remaining / max(1, (deadline - today).days + 1)).quantize(
        PAISE, rounding=ROUND_CEILING)
    guide = reserve = shortfall = None
    if budget is not None and daily is not None:
        days = monthrange(today.year, today.month)[1] - today.day + 1
        reserve = min(remaining, daily * days)
        available = budget - spent - saved_this_month - reserve
        shortfall = max(ZERO, -available)
        guide = (max(ZERO, available) / days).quantize(PAISE, rounding=ROUND_DOWN)
    return dict(remaining=remaining, overdue=overdue, daily=daily, guide=guide, reserve=reserve,
                shortfall=shortfall, percent=min(100, int(100 * saved / target)))
