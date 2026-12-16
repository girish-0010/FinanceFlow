from datetime import timedelta
from secrets import token_urlsafe

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from tracker.models import Category, Expense


class Command(BaseCommand):
    help = 'Create an isolated local demo account with fictional transactions.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Demo accounts can only be created with local DEBUG enabled.')
        username = f'demo_{token_urlsafe(6)}'
        password = token_urlsafe(16)
        user = get_user_model().objects.create_user(username=username, password=password)
        categories = {name: Category.objects.create(user=user, name=name)
                      for name in ('Salary', 'Groceries', 'Transport', 'Subscriptions')}
        month = timezone.localdate().replace(day=1)
        for _ in range(6):
            for title, kind, category, value in [
                ('Salary', 'INCOME', 'Salary', '42000.00'),
                ('Grocery shop', 'EXPENSE', 'Groceries', f'{2600 + month.month * 135}.00'),
                ('Commute', 'EXPENSE', 'Transport', '1800.00'),
                ('Streaming', 'EXPENSE', 'Subscriptions', '499.00'),
            ]:
                Expense.objects.create(user=user, title=title, transaction_type=kind,
                                       category=categories[category], amount=value, date=month, account="BANK")
            month = (month - timedelta(days=1)).replace(day=1)
        self.stdout.write(f'Local demo username: {username}\nLocal demo password: {password}')
