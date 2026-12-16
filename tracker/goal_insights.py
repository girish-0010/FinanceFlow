from decimal import Decimal, ROUND_CEILING, ROUND_DOWN


def goal_insight(*, start, deadline, today, target, saved):
    remaining = max(Decimal('0'), target - saved)
    percent = min(100, int(saved * 100 / target))
    duration = max(1, (deadline - start).days)
    elapsed = min(duration, max(0, (today - start).days))
    expected = (target * Decimal(elapsed) / duration).quantize(Decimal('.01'), rounding=ROUND_DOWN)
    remaining_days = (deadline - today).days + 1
    if remaining == 0:
        status = 'complete'
    elif remaining_days < 1:
        status = 'overdue'
    elif not saved and not elapsed:
        status = 'new'
    elif saved < expected:
        status = 'behind'
    else:
        status = 'on_track'
    daily = (remaining / remaining_days).quantize(Decimal('.01'), rounding=ROUND_CEILING) if remaining_days > 0 else None
    return dict(status=status, expected=expected, remaining=remaining, percent=percent,
                close=remaining > 0 and percent >= 80, daily=daily)
