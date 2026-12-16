from django.db import models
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
