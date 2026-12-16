from datetime import date
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Category, Expense


class DashboardTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user('owner')
        self.other = get_user_model().objects.create_user('other')
        self.food = Category.objects.create(name='Food', user=self.owner)
        self.private = Category.objects.create(name='Private category', user=self.other)
        self.salary = self.entry(self.owner, 'Salary', '100', 'INCOME')
        self.lunch = self.entry(self.owner, 'Lunch', '25', category=self.food)
        self.secret = self.entry(self.other, 'Private transaction', '999', category=self.private)
        self.client.force_login(self.owner)

    def entry(self, user, title, amount, kind='EXPENSE', category=None, when=date(2025, 5, 7)):
        return Expense.objects.create(user=user, title=title, amount=amount,
                                      transaction_type=kind, category=category, date=when)

    def test_search_only_filters_transactions(self):
        response = self.client.get(reverse('index'), {'month': '2025-05', 'search': 'Lunch'})
        self.assertEqual(response.context['income'], Decimal('100'))
        self.assertEqual(response.context['expense'], Decimal('25'))
        self.assertEqual(response.context['balance'], Decimal('75'))
        self.assertEqual(list(response.context['entries']), [self.lunch])
        self.assertEqual(response.context['chart']['categories'][0]['value'], '25')
        self.assertNotContains(response, 'Private category')

    def test_category_filter_only_filters_transactions(self):
        response = self.client.get(reverse('index'), {'month': '2025-05', 'category': self.food.pk})
        self.assertEqual(response.context['balance'], Decimal('75'))
        self.assertEqual(list(response.context['entries']), [self.lunch])

    def test_year_includes_other_months_and_excludes_other_years(self):
        self.entry(self.owner, 'June trip', '10', when=date(2025, 6, 1))
        self.entry(self.owner, 'Later', '900', when=date(2026, 5, 1))
        response = self.client.get(reverse('index'), {'month': '2025-05', 'scope': 'year'})
        self.assertEqual(response.context['expense'], Decimal('35'))
        self.assertEqual(len(response.context['chart']['trend']['labels']), 12)

    def test_invalid_month_and_category_are_handled(self):
        response = self.client.get(reverse('index'), {'month': 'invalid', 'category': 'invalid'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context['count'], 0)

    def test_foreign_category_and_nonpositive_amount_are_rejected(self):
        url = reverse('add_expense')
        data = {'title': 'Coffee', 'date': '2025-05-07', 'transaction_type': 'EXPENSE'}
        response = self.client.post(url, {**data, 'amount': '10', 'category': self.private.pk})
        self.assertIn('category', response.context['form'].errors)
        response = self.client.post(url, {**data, 'amount': '0', 'category': self.food.pk})
        self.assertContains(response, 'Enter an amount greater than zero.')
        self.assertFalse(Expense.objects.filter(title='Coffee').exists())

    def test_other_users_cannot_edit_or_delete_transactions(self):
        self.assertEqual(self.client.get(reverse('edit_expense', args=[self.secret.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('delete_expense', args=[self.secret.pk])).status_code, 404)

    def test_delete_requires_post_and_csrf(self):
        url = reverse('delete_expense', args=[self.lunch.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        strict.force_login(self.owner)
        self.assertEqual(strict.post(url).status_code, 403)
        self.assertTrue(Expense.objects.filter(pk=self.lunch.pk).exists())
        self.assertRedirects(self.client.post(url), reverse('index'))
        self.assertFalse(Expense.objects.filter(pk=self.lunch.pk).exists())

    def test_two_users_can_create_the_same_category_name(self):
        self.assertRedirects(self.client.post(reverse('add_category'), {'category_name': self.private.name}),
                             reverse('add_expense'))
        self.assertTrue(Category.objects.filter(name=self.private.name, user=self.owner).exists())

    def test_chart_data_is_safely_embedded(self):
        category = Category.objects.create(name='A & B', user=self.owner)
        self.entry(self.owner, 'Example', '9', category=category)
        response = self.client.get(reverse('index'), {'month': '2025-05'})
        self.assertContains(response, 'A \\u0026 B')

class CategoryMigrationTests(TestCase):
    def test_existing_shared_categories_are_copied_per_owner(self):
        from django.apps import apps
        from django.db import connection
        from types import SimpleNamespace
        from importlib import import_module

        user_model = get_user_model()
        first = user_model.objects.create_user('legacy-first')
        second = user_model.objects.create_user('legacy-second')
        original = Category.objects.create(name='Old groceries')
        for owner in (first, second):
            Expense.objects.create(user=owner, title='Existing entry', amount='50',
                                   category=original, date=date(2025, 5, 1))
        migration = import_module('tracker.migrations.0004_private_categories')
        migration.assign_categories(apps, SimpleNamespace(connection=connection))
        for owner in (first, second):
            entry = Expense.objects.select_related('category').get(user=owner)
            self.assertEqual(entry.category.user_id, owner.pk)
            self.assertEqual(entry.category.name, 'Old groceries')
