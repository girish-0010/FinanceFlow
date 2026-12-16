from decimal import Decimal

from django import forms
from . models import Expense , Category

class ExpenseForm(forms.ModelForm):
    class Meta:
        model=Expense
        fields=['title', 'amount','transaction_type', 'account', 'category' , 'date' , 'description']

        widgets={    
            'date':forms.DateInput(attrs={'type':'date' , 'class':'form-control bg-dark text-white border-secondary'}),
            'title': forms.TextInput(attrs={'class':'form-control bg-dark text-white border-secondary','placeholder': 'eg:Insta_mart'}),
            'amount':forms.NumberInput(attrs={'type':'number', 'class':'form-control bg-dark text-white border-secondary'}),
            'transaction_type':forms.Select(attrs={'class':'form-control bg-dark text-white'}),
            'account': forms.Select(attrs={'class':'form-select'}),
            'category':forms.Select(attrs={'class': 'form-select bg-dark text-white border-secondary'}),
            'description': forms.Textarea(attrs={'class': 'form-control bg-dark text-white border-secondary', 'rows': 3}),
        }
    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['account'].choices = [('', 'Choose Cash or Bank'), ('CASH', 'Cash'), ('BANK', 'Bank')]
        if self.instance.pk and self.instance.account == 'UNASSIGNED':
            self.fields['account'].choices += [('UNASSIGNED', 'Unassigned (existing entry)')]
        self.fields['category'].empty_label = 'Uncategorized'
        self.fields['category'].queryset = Category.objects.filter(user=user).order_by('name')
        self.fields['amount'].widget.attrs.update(min='0.01', step='0.01')
        self.fields['date'].widget.format = '%Y-%m-%d'

    def clean_amount(self):
        amount = self.cleaned_data['amount']
        if amount < Decimal('0.01'):
            raise forms.ValidationError('Enter an amount greater than zero.')
        return amount
