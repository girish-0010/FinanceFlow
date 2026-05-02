from django import forms
from . models import Expense , Category

class ExpenseForm(forms.ModelForm):
    class Meta:
        model=Expense
        fields=['title', 'amount','transaction_type', 'category' , 'date' , 'description']

        widgets={    
            'date':forms.DateInput(attrs={'type':'date' , 'class':'form-control bg-dark text-white border-secondary'}),
            'title': forms.TextInput(attrs={'class':'form-control bg-dark text-white border-secondary','placeholder': 'eg:Insta_mart'}),
            'amount':forms.NumberInput(attrs={'type':'number', 'class':'form-control bg-dark text-white border-secondary'}),
            'transaction_type':forms.Select(attrs={'class':'form-control bg-dark text-white'}),
            'category':forms.Select(attrs={'class': 'form-select bg-dark text-white border-secondary'}),
            'description': forms.Textarea(attrs={'class': 'form-control bg-dark text-white border-secondary', 'rows': 3}),
        }
    def __init__(self , *args , **kwargs):
        super().__init__(*args , **kwargs)
        self.fields['category'].empty_label="Select Category"