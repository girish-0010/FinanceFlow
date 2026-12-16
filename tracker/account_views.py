from decimal import Decimal

from django import forms
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils import timezone

from .funds import tracked_funds
from .ledger import worsening_shortfall
from .models import OpeningBalance


class OpeningForm(forms.ModelForm):
    amount = forms.DecimalField(min_value=Decimal('0'), max_digits=10, decimal_places=2,
                                widget=forms.NumberInput(attrs={'class': 'form-control', 'min': '0', 'step': '.01'}))

    class Meta:
        model = OpeningBalance
        fields = ('account', 'amount', 'date')
        widgets = {'account': forms.Select(attrs={'class': 'form-select'}),
                   'date': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date', 'class': 'form-control'})}

    def clean_date(self):
        date = self.cleaned_data['date']
        if date > timezone.localdate():
            raise forms.ValidationError('Choose today or an earlier starting date.')
        return date


@login_required
@transaction.atomic
def accounts(request):
    if request.method == 'POST':
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
    form = OpeningForm(request.POST if request.method == 'POST' else None, initial={'date': timezone.localdate()})
    if request.method == 'POST' and form.is_valid():
        entry = form.save(commit=False)
        entry.user = request.user
        previous = OpeningBalance.objects.filter(user=request.user, account=entry.account).first()
        error = worsening_shortfall(request.user, previous, entry)
        if error:
            form.add_error(None, error)
        else:
            if previous is not None:
                entry.pk = previous.pk
            entry.save()
            messages.success(request, 'Opening balance updated. Income totals didn’t change.')
            return redirect('accounts')
    return render(request, 'tracker/accounts.html', {
        'form': form, 'openings': OpeningBalance.objects.filter(user=request.user).order_by('account'),
        'funds': tracked_funds(request.user, timezone.localdate()),
    })
