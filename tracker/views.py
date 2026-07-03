from django.shortcuts import render , redirect
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.contrib import messages
from collections import defaultdict

import json

from .forms import ExpenseForm
from . import models
from . models import Category
import datetime
import calendar

# Create your views here.
@login_required  #ensures that only login user can see the page
def index(request):
    all_expenses = models.Expense.objects.filter(user=request.user).order_by('-date')  
    #user=req.user basially make sure that only user can see his data and no one else
    #-date ensures it shows data in descendng order
    # Filters
    search_query = request.GET.get('search') #looks at url for parameters 
    if search_query:
        all_expenses = all_expenses.filter(title__icontains=search_query)
    
    category_id = request.GET.get('category')
    if category_id:
        all_expenses = all_expenses.filter(category_id=category_id)

    # Grouping + Monthly Totals
    # We will store: { "May 2026": {"items": [...], "monthly_total": 500} }
    grouped_data = {}
    total_income = 0
    total_expense = 0

    for exp in all_expenses:
        month_key = exp.date.strftime("%B %Y")
        
        if month_key not in grouped_data:
            grouped_data[month_key] = {'items': [], 'monthly_spent': 0}
        
        grouped_data[month_key]['items'].append(exp)
        
        if exp.transaction_type == 'INCOME':
            total_income += exp.amount
        else:
            total_expense += exp.amount
            # Add to that specific month's spending total
            grouped_data[month_key]['monthly_spent'] += exp.amount

    net_balance = total_income - total_expense

    # Survival Limit Calculation (Global)
    today = datetime.date.today()
    days_in_month = calendar.monthrange(today.year, today.month)[1]
    days_left = (days_in_month - today.day) + 1
    
    # Calculate limit based on current global balance
    daily_limit = net_balance / days_left if net_balance > 0 else 0

    context = {
        "grouped_expenses": grouped_data, 
        "income": total_income,
        "expense": total_expense,
        "balance": net_balance,
        "daily_limit": round(daily_limit, 2), # Ensure this matches your template variable
        "categories": models.Category.objects.all(),
    }
    category_data = {}
    for exp in all_expenses:
        if exp.transaction_type == 'EXPENSE':
            cat_name = exp.category.name if exp.category else "Misc"
            category_data[cat_name] = category_data.get(cat_name, 0) + float(exp.amount)

    # Convert Python data to JSON so JavaScript can read it
    chart_labels = list(category_data.keys())
    chart_values = list(category_data.values())

    context.update({
    "chart_labels": json.dumps(chart_labels),
    "chart_values": json.dumps(chart_values),
    })
    return render(request, 'tracker/index.html', context)
@login_required
def add_expense(request):  #this is when we want to add a new expense
    if request.method == "POST":
        form = ExpenseForm(request.POST)
        if form.is_valid():
            # WAIT! If we just hit 'form.save()', it will crash. 
            # Why? Because our Model REQUIRES a 'user', 
            # but our form doesn't have a 'user' field.
            
            expense = form.save(commit=False) # Tell Django 'Wait, don't save yet!'
            expense.user = request.user       # Manually attach the logged-in user
            expense.save()                    # NOW save it
            messages.success(request, "Paisa bachaya ya udaya? Added successfully! ✅")
            return redirect('index')          # Go back to the homepage
    else:
        form = ExpenseForm()
    
    return render(request, 'tracker/add_expense.html', {'form': form})

@login_required
def delete_expense(request,pk):
    expense=get_object_or_404(models.Expense , pk=pk, user=request.user)
    expense.delete()
    messages.warning(request, "Entry deleted. It's gone forever! 🗑️")
    return redirect('index')


@login_required
def edit_expense(request,pk):
    expense=get_object_or_404(models.Expense , pk=pk , user=request.user)

    if request.method=="POST":
        form=ExpenseForm(request.POST , instance=expense)
        if form.is_valid():
            form.save()
            messages.info(request, "Entry updated! Hope everything looks correct now. 📝")
            return redirect('index')
    else:
        form=ExpenseForm(instance=expense)
    return render(request , 'tracker/add_expense.html', {'form':form , 'edit_mode':True})

@login_required
def add_category(request):
    if request.method== "POST":
        name=request.POST.get('category_name')
        if name:
            Category.objects.get_or_create(name=name)
    return redirect(request.META.get('HTTP_REFERER', 'index'))