from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .funds import tracked_funds
from .ledger import worsening_shortfall
from .undo import remember
from .models import Transfer


class TransferForm(forms.ModelForm):
    amount = forms.DecimalField(min_value=Decimal('.01'), max_digits=10, decimal_places=2,
                                widget=forms.NumberInput(attrs={'class': 'form-control', 'step': '.01', 'min': '.01'}))

    class Meta:
        model = Transfer
        fields = ('direction', 'amount', 'date', 'note')
        widgets = {
            'direction': forms.Select(attrs={'class': 'form-select'}),
            'date': forms.DateInput(format='%Y-%m-%d', attrs={'class': 'form-control', 'type': 'date'}),
            'note': forms.Textarea(attrs={'class': 'form-control', 'rows': 2, 'maxlength': 300}),
        }


@login_required
@transaction.atomic
def transfers(request, pk=None):
    if request.method == "POST":
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
    entry = get_object_or_404(Transfer, user=request.user, pk=pk) if pk is not None else None
    form = TransferForm(request.POST if request.method == 'POST' else None, instance=entry,
                        initial={'date': timezone.localdate()} if entry is None else None)
    if request.method == 'POST' and form.is_valid():
        record = form.save(commit=False)
        source = 'CASH' if record.direction == 'CASH_TO_ONLINE' else 'BANK'
        source_label = source.title()
        funds = tracked_funds(request.user, record.date, excluding_transfer=record.pk)
        if record.date > timezone.localdate():
            form.add_error('date', 'Choose today or an earlier transfer date.')
        elif record.amount > funds[source]:
            form.add_error('amount', f'This transfer exceeds the tracked {source_label} balance (₹{funds[source]:,.2f} on that date).')
        else:
            record.user = request.user
            if warning := worsening_shortfall(request.user, entry, record):
                form.add_error(None, warning)
            else:
                record.save()
                messages.success(request, 'Transfer updated.' if entry else 'Transfer recorded. Your totals didn’t change.')
                return redirect('transfers')
    return render(request, 'tracker/transfers.html', {
        'form': form, 'editing': entry, 'funds': tracked_funds(request.user, timezone.localdate()), 'transfers': Transfer.objects.filter(user=request.user)[:100],
    })


@login_required
@require_POST
@transaction.atomic
def transfer_delete(request, pk):
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    entry = get_object_or_404(Transfer, user=request.user, pk=pk)
    if warning := worsening_shortfall(request.user, previous=entry):
        messages.error(request, warning)
    else:
        remember(request, entry)
        entry.delete()
        messages.success(request, 'Transfer removed. You can undo the last deletion.')
    return redirect('transfers')
