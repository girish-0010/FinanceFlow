from collections import defaultdict
from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ExpenseForm
from .funds import tracked_funds
from .goal_insights import goal_insight
from .insights import spending_insight
from .ledger import worsening_shortfall
from .undo import remember
from .models import Category, Expense, SavingsContribution, SavingsGoal, Transfer


@login_required
def index(request):
    today = timezone.localdate()
    scope = 'year' if request.GET.get('scope') == 'year' else 'month'
    try:
        raw = request.GET.get('month', today.strftime('%Y-%m'))
        selected = date.fromisoformat(raw + '-01')
    except ValueError:
        selected = today.replace(day=1)
    categories = Category.objects.filter(user=request.user)
    period = Expense.objects.filter(user=request.user, date__year=selected.year)
    if scope == 'month':
        period = period.filter(date__month=selected.month)
    saved_period = SavingsContribution.objects.filter(goal__user=request.user, added_on__year=selected.year)
    if scope == 'month':
        saved_period = saved_period.filter(added_on__month=selected.month)
    saved = saved_period.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    income_accounts = {row['account']:row['total'] for row in period.filter(transaction_type='INCOME').values('account').annotate(total=Sum('amount'))}
    totals = {row['transaction_type']: row['total'] for row in period.values('transaction_type').annotate(total=Sum('amount'))}
    income = totals.get('INCOME', Decimal('0'))
    spending = totals.get('EXPENSE', Decimal('0'))
    search = request.GET.get('search', '').strip()[:200]
    entries = period.select_related('category').order_by('-date', '-pk')
    through = request.GET.get('through', '')
    if scope == 'month' and through.isascii() and through.isdecimal() and len(through) <= 2 and 1 <= int(through) <= 31:
        entries = entries.filter(date__day__lte=int(through))
    else:
        through = ''
    expense_only = request.GET.get('kind') == 'expense'
    if expense_only:
        entries = entries.filter(transaction_type='EXPENSE')
    if search:
        entries = entries.filter(title__icontains=search)
    category = request.GET.get('category', '')
    if category == 'uncategorized':
        entries = entries.filter(category__isnull=True)
    elif category:
        match = next((item for item in categories if str(item.pk) == category), None)
        entries = entries.filter(category=match) if match else entries.none()

    breakdown = list(period.filter(transaction_type='EXPENSE').values('category_id', 'category__name').annotate(total=Sum('amount')).order_by('-total', 'category_id'))
    for row in breakdown:
        row['label'] = row['category__name'] or 'Uncategorized'
        row['key'] = str(row['category_id'] or 'uncategorized')
    # Aggregate before deriving chart values; keep currency calculations in Decimal.
    buckets = defaultdict(lambda: {'INCOME': Decimal('0'), 'EXPENSE': Decimal('0')})
    for item in period.values('date', 'transaction_type', 'amount').iterator():
        key = item['date'].replace(day=1) if scope == 'year' else item['date']
        buckets[key][item['transaction_type']] += item['amount']
    keys = [date(selected.year, month, 1) for month in range(1, 13)] if scope == 'year' else sorted(buckets)
    chart = {
        'trend': {'labels': [day.strftime('%b' if scope == 'year' else '%d %b') for day in keys],
                  'income': [str(buckets[day]['INCOME']) for day in keys],
                  'expenses': [str(buckets[day]['EXPENSE']) for day in keys]},
        'categories': [{'label': row['label'], 'value': str(row['total']), 'key': row['key']} for row in breakdown],
    }
    transfers = Transfer.objects.filter(user=request.user, date__year=selected.year)
    if scope == 'month':
        transfers = transfers.filter(date__month=selected.month)
    if search:
        directions = [value for value, label in Transfer.DIRECTIONS if search.casefold() in label.casefold()]
        transfers = transfers.filter(Q(note__icontains=search) | Q(direction__in=directions))
    goal_tiles = []
    goals = SavingsGoal.objects.filter(user=request.user).annotate(saved_total=Sum(
        'contributions__amount', filter=Q(contributions__added_on__lte=today)
    )).order_by('-deadline', '-pk')[:3]
    for goal in goals:
        saved_total = goal.saved_total or Decimal('0')
        pace = goal_insight(start=goal.started_on, deadline=goal.deadline, today=today,
                            target=goal.target, saved=saved_total)
        goal_tiles.append({'goal': goal, 'saved': saved_total, 'pace': pace})
    return render(request, 'tracker/index.html', {
        'goal_tiles': goal_tiles,
        'transfers': transfers[:10], 'through': through, 'expense_only': expense_only,
        'insight': spending_insight(request.user, selected, today) if scope == 'month' else None,
        'entries': entries[:100], 'count': entries.count(), 'income': income, 'income_accounts': income_accounts, 'expense': spending,
        'balance': income - spending, 'available': income - spending - saved, 'saved': saved, 'categories': categories, 'breakdown': breakdown, 'chart': chart,
        'selected': selected, 'scope': scope, 'search': search, 'category': category,
    })


@login_required
def add_expense(request):
    return transaction_form(request)


@login_required
def edit_expense(request, pk):
    return transaction_form(request, get_object_or_404(Expense, pk=pk, user=request.user))


@transaction.atomic
def transaction_form(request, entry=None):
    if request.method == 'POST':
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
    form = ExpenseForm(request.POST if request.method == 'POST' else None, instance=entry,
                       user=request.user, initial={'date': timezone.localdate()} if entry is None else None)
    if request.method == 'POST' and form.is_valid():
        transaction = form.save(commit=False)
        transaction.user = request.user
        if transaction.transaction_type == 'EXPENSE':
            if transaction.account not in ('CASH', 'BANK'):
                form.add_error('account', 'Choose Cash or Bank so FinanceFlow can check available funds.')
            else:
                funds = tracked_funds(request.user, transaction.date, excluding_expense=transaction.pk)
                available = max(Decimal('0'), funds[transaction.account])
                if transaction.amount > available:
                    label = transaction.get_account_display()
                    form.add_error('amount', f'This expense exceeds the tracked {label} balance (₹{available:,.2f} available on that date).')
        if not form.errors and (warning := worsening_shortfall(request.user, entry, transaction)):
            form.add_error(None, warning)
        if not form.errors:
            transaction.save()
            messages.success(request, 'Transaction updated.' if entry else 'Transaction added.')
            return redirect('index')
    return render(request, 'tracker/add_expense.html', {'form': form, 'edit_mode': entry is not None,
                  'funds': tracked_funds(request.user, timezone.localdate(), excluding_expense=entry.pk if entry else None)})


@login_required
@require_POST
@transaction.atomic
def delete_expense(request, pk):
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    entry = get_object_or_404(Expense, pk=pk, user=request.user)
    if warning := worsening_shortfall(request.user, previous=entry):
        messages.error(request, warning)
    else:
        remember(request, entry)
        entry.delete()
        messages.success(request, 'Transaction deleted. You can undo the last deletion.')
    return redirect('index')


@login_required
@require_POST
def add_category(request):
    name = request.POST.get('category_name', '').strip()
    if not 1 <= len(name) <= 50:
        messages.error(request, 'Enter a category name of 1 to 50 characters.')
    else:
        _, created = Category.objects.get_or_create(user=request.user, name=name)
        messages.success(request, 'Category added.' if created else 'That category already exists.')
    return redirect('add_expense')
