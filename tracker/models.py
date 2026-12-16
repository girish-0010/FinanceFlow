from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.contrib.auth.models import User
# Create your models here.

class Category(models.Model): #payment kis category pe aata hai uske liye
    name = models.CharField(max_length=50)
    user = models.ForeignKey(User, on_delete=models.CASCADE, null=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['user', 'name'], name='unique_category_per_user')]
    
    def __str__(self):
        return self.name

class Expense(models.Model):
    TRANSACTION_TYPES=[
        ('EXPENSE' ,'Expense'),
        ('INCOME','Income'),
    ]
    ACCOUNTS = [('CASH', 'Cash'), ('BANK', 'Bank'), ('UNASSIGNED', 'Unassigned')]
    account = models.CharField(max_length=10, choices=ACCOUNTS, default='UNASSIGNED')
    user=models.ForeignKey(User , on_delete=models.CASCADE)
    title=models.CharField(max_length=100)
    amount=models.DecimalField(max_digits=10 , decimal_places=2)
    transaction_type=models.CharField(
        max_length=7,
        choices=TRANSACTION_TYPES,
        default='EXPENSE'
    )
    category=models.ForeignKey(Category ,on_delete=models.SET_NULL , null=True , blank=True )
    date=models.DateField()
    description=models.TextField(blank=True)

    def __str__(self):
        return f"{self.date} || {self.transaction_type} || {self.title} - {self.amount}"


class SavingsGoal(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='savings_goals')
    name = models.CharField(max_length=100)
    target = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('.01'))])
    deadline = models.DateField()
    started_on = models.DateField(default=timezone.localdate, editable=False)
    monthly_budget = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True,
                                        validators=[MinValueValidator(Decimal('.01'))])

    class Meta:
        ordering = ['deadline', 'pk']
        constraints = [
            models.CheckConstraint(condition=models.Q(target__gt=0), name='positive_savings_target'),
            models.CheckConstraint(condition=models.Q(monthly_budget__isnull=True) | models.Q(monthly_budget__gt=0),
                                   name='positive_savings_budget'),
        ]


class SavingsContribution(models.Model):
    goal = models.ForeignKey(SavingsGoal, on_delete=models.CASCADE, related_name='contributions')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    added_on = models.DateField()

    class Meta:
        ordering = ['-added_on', '-pk']
        constraints = [models.CheckConstraint(condition=models.Q(amount__gt=0), name='positive_savings_contribution')]


class Transfer(models.Model):
    DIRECTIONS = [
        ('CASH_TO_ONLINE', 'Cash → Online / Bank'),
        ('ONLINE_TO_CASH', 'Online / Bank → Cash'),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='finance_transfers')
    direction = models.CharField(max_length=14, choices=DIRECTIONS)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField()
    note = models.CharField(max_length=300, blank=True)

    class Meta:
        ordering = ['-date', '-pk']
        constraints = [
            models.CheckConstraint(condition=models.Q(amount__gt=0), name='positive_transfer_amount'),
            models.CheckConstraint(condition=models.Q(direction__in=['CASH_TO_ONLINE', 'ONLINE_TO_CASH']),
                                   name='valid_transfer_direction'),
        ]


class OpeningBalance(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='opening_balances')
    account = models.CharField(max_length=4, choices=[('CASH', 'Cash'), ('BANK', 'Bank')])
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    date = models.DateField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['user', 'account'], name='one_opening_balance_per_account'),
            models.CheckConstraint(condition=models.Q(amount__gte=0), name='nonnegative_opening_balance'),
            models.CheckConstraint(condition=models.Q(account__in=['CASH', 'BANK']), name='valid_opening_account'),
        ]
