from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .goal_insights import goal_insight
from .models import Expense, SavingsContribution, SavingsGoal
from .savings import savings_plan


class GoalForm(forms.ModelForm):
    class Meta:
        model = SavingsGoal
        fields = ['name', 'target', 'deadline', 'monthly_budget']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control'}),
            'target': forms.NumberInput(attrs={'class': 'form-control', 'step': '.01', 'min': '.01'}),
            'deadline': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'monthly_budget': forms.NumberInput(attrs={'class': 'form-control', 'step': '.01', 'min': '.01'}),
        }

    def clean_deadline(self):
        deadline = self.cleaned_data['deadline']
        if deadline < timezone.localdate():
            raise forms.ValidationError('Choose today or a future date.')
        return deadline


class ContributionForm(forms.Form):
    amount = forms.DecimalField(min_value=Decimal('.01'), max_digits=10, decimal_places=2)


@login_required
def savings(request, pk=None):
    owner = request.user
    editing = get_object_or_404(SavingsGoal, pk=pk, user=owner) if pk is not None else None
    form = GoalForm(request.POST if request.method == 'POST' else None, instance=editing)
    if request.method == 'POST' and form.is_valid():
        goal = form.save(commit=False)
        goal.user = owner
        goal.save()
        messages.success(request, 'Savings goal updated.' if editing else 'Savings goal created.')
        return redirect('savings')
    today = timezone.localdate()
    month = Expense.objects.filter(user=owner, transaction_type='EXPENSE', date__year=today.year,
                                   date__month=today.month, date__lte=today)
    spent = month.aggregate(total=Sum('amount'))['total'] or Decimal('0')
    categories = month.values('category_id', 'category__name').annotate(total=Sum('amount')).order_by('-total', 'category_id')[:3]
    goals = []
    for goal in SavingsGoal.objects.filter(user=owner).prefetch_related('contributions'):
        entries = list(goal.contributions.all())
        saved = sum((entry.amount for entry in entries), Decimal('0'))
        saved_month = sum((entry.amount for entry in entries
                           if (entry.added_on.year, entry.added_on.month) == (today.year, today.month)), Decimal('0'))
        plan = savings_plan(today=today, deadline=goal.deadline, target=goal.target, saved=saved,
                            saved_this_month=saved_month, budget=goal.monthly_budget, spent=spent)
        pace = goal_insight(start=goal.started_on, deadline=goal.deadline, today=today, target=goal.target, saved=saved)
        goals.append(dict(goal=goal, saved=saved, recent=entries[:5], plan=plan, pace=pace))
    return render(request, 'tracker/savings.html', dict(form=form, editing=editing, goals=goals,
                  today=today, spent=spent, categories=categories))


@login_required
@require_POST
def contribute(request, pk):
    goal = get_object_or_404(SavingsGoal, pk=pk, user=request.user)
    form = ContributionForm(request.POST)
    if form.is_valid():
        SavingsContribution.objects.create(goal=goal, amount=form.cleaned_data['amount'], added_on=timezone.localdate())
        messages.success(request, 'Contribution recorded. No money was moved.')
    else:
        messages.error(request, 'Enter a positive contribution with at most two decimal places.')
    return redirect('savings')


@login_required
@require_POST
def remove_contribution(request, pk):
    get_object_or_404(SavingsContribution, pk=pk, goal__user=request.user).delete()
    messages.success(request, 'Contribution removed.')
    return redirect('savings')
