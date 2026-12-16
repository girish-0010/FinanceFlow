from datetime import date
from decimal import Decimal

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from .ledger import worsening_shortfall
from .models import Category, Expense, Transfer

UNDO_KEY = 'financeflow_undo'


def remember(request, item):
    if isinstance(item, Transfer):
        data = {'kind': 'transfer', 'direction': item.direction, 'note': item.note}
    else:
        data = {'kind': 'expense', 'title': item.title, 'transaction_type': item.transaction_type,
                'account': item.account, 'category_id': item.category_id, 'description': item.description}
    request.session[UNDO_KEY] = {
        **data, 'owner': request.user.pk, 'date': item.date.isoformat(), 'amount': str(item.amount)
    }


@login_required
@require_POST
@transaction.atomic
def undo_delete(request):
    get_user_model().objects.select_for_update().get(pk=request.user.pk)
    data = request.session.get(UNDO_KEY, {})
    if data.get('owner') != request.user.pk:
        messages.info(request, 'There’s no recent deletion to undo.')
        return redirect('index')
    public = dict(user=request.user, date=date.fromisoformat(data['date']), amount=Decimal(data['amount']))
    is_transfer = data['kind'] == 'transfer'
    if is_transfer:
        record = Transfer(**public, direction=data['direction'], note=data['note'])
    else:
        category = Category.objects.filter(user=request.user, pk=data.get('category_id')).first()
        record = Expense(**public, category=category, title=data['title'], account=data['account'],
                         transaction_type=data['transaction_type'], description=data['description'])
    if error := worsening_shortfall(request.user, replacement=record):
        messages.error(request, error)
    else:
        record.save()
        request.session.pop(UNDO_KEY, None)
        messages.success(request, 'Transfer restored.' if is_transfer else 'Transaction restored.')
    return redirect('transfers' if is_transfer else 'index')
