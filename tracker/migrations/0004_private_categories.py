from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


def assign_categories(apps, schema_editor):
    Category = apps.get_model('tracker', 'Category')
    Expense = apps.get_model('tracker', 'Expense')
    db = schema_editor.connection.alias
    for category in Category.objects.using(db).filter(user__isnull=True):
        entries = Expense.objects.using(db).filter(category_id=category.pk)
        owners = list(entries.order_by().values_list('user_id', flat=True).distinct())
        for owner in owners:
            private, _ = Category.objects.using(db).get_or_create(user_id=owner, name=category.name)
            entries.filter(user_id=owner).update(category_id=private.pk)


class Migration(migrations.Migration):
    dependencies = [('tracker', '0003_alter_expense_category'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AlterField(model_name='category', name='name', field=models.CharField(max_length=50)),
        migrations.AddField(model_name='category', name='user',
                            field=models.ForeignKey(null=True, on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        migrations.AddConstraint(model_name='category',
                                 constraint=models.UniqueConstraint(fields=('user', 'name'), name='unique_category_per_user')),
        migrations.RunPython(assign_categories),
    ]
