from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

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
def transfers(request, pk=None):
    entry = get_object_or_404(Transfer, user=request.user, pk=pk) if pk is not None else None
    form = TransferForm(request.POST if request.method == 'POST' else None, instance=entry,
                        initial={'date': timezone.localdate()} if entry is None else None)
    if request.method == 'POST' and form.is_valid():
        record = form.save(commit=False)
        record.user = request.user
        record.save()
        messages.success(request, 'Transfer updated.' if entry else 'Transfer recorded. Your totals didn’t change.')
        return redirect('transfers')
    return render(request, 'tracker/transfers.html', {
        'form': form, 'editing': entry, 'transfers': Transfer.objects.filter(user=request.user)[:100],
    })


@login_required
@require_POST
def transfer_delete(request, pk):
    get_object_or_404(Transfer, user=request.user, pk=pk).delete()
    messages.success(request, 'Transfer removed.')
    return redirect('transfers')
