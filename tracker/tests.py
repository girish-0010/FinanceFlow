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
        data = {'title': 'Coffee', 'date': '2025-05-07', 'transaction_type': 'EXPENSE', 'account': 'BANK'}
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


class SavingsTests(TestCase):
    def setUp(self):
        from .models import SavingsGoal
        from django.utils import timezone
        self.user = get_user_model().objects.create_user('saver')
        self.other = get_user_model().objects.create_user('another-saver')
        self.client.force_login(self.user)
        self.today = timezone.localdate()
        self.goal = SavingsGoal.objects.create(user=self.user, name='Emergency fund', target='3000',
                                               deadline=self.today, monthly_budget='10000')

    def test_daily_guide_uses_already_saved_amount_without_double_counting(self):
        from .savings import savings_plan
        plan = savings_plan(today=date(2025, 1, 22), deadline=date(2025, 1, 31),
                            target=Decimal('3000'), saved=Decimal('1000'), saved_this_month=Decimal('1000'),
                            budget=Decimal('10000'), spent=Decimal('3400'))
        self.assertEqual(plan['reserve'], Decimal('2000'))
        self.assertEqual(plan['guide'], Decimal('360'))
        self.assertEqual(plan['daily'], Decimal('200'))

    def test_goal_and_contribution_do_not_create_an_expense(self):
        from .models import SavingsGoal
        self.assertRedirects(self.client.post(reverse('savings'), {'name': 'Trip', 'target': '900',
                             'deadline': self.today.isoformat()}), reverse('savings'))
        self.assertTrue(SavingsGoal.objects.filter(user=self.user, name='Trip').exists())
        self.assertRedirects(self.client.post(reverse('savings_contribute', args=[self.goal.pk]),
                                              {'amount': '200'}), reverse('savings'))
        self.assertFalse(Expense.objects.filter(user=self.user).exists())
        self.assertContains(self.client.get(reverse('savings')), 'Emergency fund')

    def test_another_user_cannot_view_or_modify_savings(self):
        from .models import SavingsContribution
        contribution = SavingsContribution.objects.create(goal=self.goal, amount=Decimal('25'), added_on=self.today)
        self.client.force_login(self.other)
        self.assertNotContains(self.client.get(reverse('savings')), 'Emergency fund')
        self.assertEqual(self.client.get(reverse('savings_edit', args=[self.goal.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse('savings_contribute', args=[self.goal.pk]),
                                         {'amount': '100'}).status_code, 404)
        self.assertEqual(self.client.post(reverse('savings_remove', args=[contribution.pk])).status_code, 404)

    def test_shortfall_does_not_show_negative_spending_limit(self):
        from .savings import savings_plan
        plan = savings_plan(today=date(2025, 1, 31), deadline=date(2025, 1, 31),
                            target=Decimal('10'), saved=Decimal('0'), saved_this_month=Decimal('0'),
                            budget=Decimal('5'), spent=Decimal('4'))
        self.assertEqual(plan['guide'], Decimal('0'))
        self.assertEqual(plan['shortfall'], Decimal('9'))



class DashboardSavingsTests(TestCase):
    def test_available_subtracts_only_selected_period_and_current_user_savings(self):
        from .models import SavingsContribution, SavingsGoal
        owner = get_user_model().objects.create_user('available-owner')
        other = get_user_model().objects.create_user('available-other')
        for title, kind, amount in [('Pay', 'INCOME', '5000'), ('Lunch', 'EXPENSE', '2000')]:
            Expense.objects.create(user=owner, title=title, transaction_type=kind, amount=amount, date=date(2025, 5, 7))
        goal = SavingsGoal.objects.create(user=owner, name='My goal', target='2000', deadline=date(2025, 12, 31))
        foreign = SavingsGoal.objects.create(user=other, name='Other goal', target='5000', deadline=date(2025, 12, 31))
        for entry, amount, day in [(goal, '500', date(2025, 5, 8)), (goal, '250', date(2025, 6, 8)),
                                   (foreign, '999', date(2025, 5, 8))]:
            SavingsContribution.objects.create(goal=entry, amount=amount, added_on=day)
        self.client.force_login(owner)
        month = self.client.get(reverse('index'), {'month': '2025-05', 'search': 'Lunch'})
        self.assertEqual(month.context['balance'], Decimal('3000'))
        self.assertEqual(month.context['expense'], Decimal('2000'))
        self.assertEqual(month.context['available'], Decimal('2500'))
        self.assertContains(month, 'Available to spend')
        year = self.client.get(reverse('index'), {'month': '2025-05', 'scope': 'year'})
        self.assertEqual(year.context['available'], Decimal('2250'))


class TransferTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user('transfer-owner')
        self.other = get_user_model().objects.create_user('transfer-other')
        self.client.force_login(self.owner)

    def test_transfer_is_visible_but_does_not_change_totals(self):
        from .models import Transfer
        Expense.objects.create(user=self.owner, title='Pay', transaction_type='INCOME', amount='5000', account='CASH', date=date(2025, 5, 7))
        self.assertRedirects(self.client.post(reverse('transfers'), {
            'direction': 'CASH_TO_ONLINE', 'amount': '1500', 'date': '2025-05-08', 'note': 'Cash deposit',
        }), reverse('transfers'))
        self.assertTrue(Transfer.objects.filter(user=self.owner, amount=Decimal('1500')).exists())
        response = self.client.get(reverse('index'), {'month': '2025-05'})
        self.assertContains(response, 'Cash deposit')
        self.assertEqual(response.context['income'], Decimal('5000'))
        self.assertEqual(response.context['expense'], Decimal('0'))
        self.assertEqual(response.context['available'], Decimal('5000'))

    def test_reverse_transfer_and_invalid_amount(self):
        from .models import Transfer
        Expense.objects.create(user=self.owner, title='Deposit', transaction_type='INCOME', amount='1000', account='BANK', date=date(2025, 5, 6))
        data = {'direction': 'ONLINE_TO_CASH', 'amount': '0', 'date': '2025-05-07'}
        self.assertEqual(self.client.post(reverse('transfers'), data).status_code, 200)
        self.assertFalse(Transfer.objects.exists())
        self.assertRedirects(self.client.post(reverse('transfers'), {**data, 'amount': '200'}), reverse('transfers'))
        self.assertContains(self.client.get(reverse('transfers')), 'Online / Bank → Cash')

    def test_transfer_records_are_private_and_deletion_requires_post(self):
        from .models import Transfer
        entry = Transfer.objects.create(user=self.other, direction='CASH_TO_ONLINE',
                                       amount='200', date=date(2025, 5, 7), note='Other owner')
        self.assertNotContains(self.client.get(reverse('transfers')), 'Other owner')
        self.assertEqual(self.client.get(reverse('transfer_edit', args=[entry.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('transfer_delete', args=[entry.pk])).status_code, 405)
        self.assertEqual(self.client.post(reverse('transfer_delete', args=[entry.pk])).status_code, 404)


class TransferFundsTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user('funds-owner')
        self.client.force_login(self.owner)
        Expense.objects.create(user=self.owner, title='Pay', transaction_type='INCOME', amount='42000',
                               account='BANK', date=date(2025, 5, 7))

    def test_overdraw_is_rejected_and_full_balance_can_be_moved(self):
        from .models import Transfer
        from .funds import tracked_funds
        data = {'direction': 'ONLINE_TO_CASH', 'date': '2025-05-08'}
        denied = self.client.post(reverse('transfers'), {**data, 'amount': '100000'})
        self.assertContains(denied, 'This transfer exceeds the tracked Bank balance')
        self.assertFalse(Transfer.objects.filter(user=self.owner).exists())
        self.assertRedirects(self.client.post(reverse('transfers'), {**data, 'amount': '42000'}), reverse('transfers'))
        self.assertEqual(tracked_funds(self.owner, date(2025, 5, 8)), {'CASH': Decimal('42000'), 'BANK': Decimal('0')})

    def test_funds_from_another_user_or_later_day_do_not_count(self):
        from .models import Transfer
        other = get_user_model().objects.create_user('funds-other')
        Expense.objects.create(user=other, title='Other income', transaction_type='INCOME', amount='100000',
                               account='BANK', date=date(2025, 5, 6))
        response = self.client.post(reverse('transfers'), {'direction': 'ONLINE_TO_CASH',
                                    'date': '2025-05-06', 'amount': '10'})
        self.assertContains(response, 'This transfer exceeds the tracked Bank balance')
        self.assertFalse(Transfer.objects.exists())

    def test_income_breakdown_and_transfer_do_not_double_count(self):
        Expense.objects.create(user=self.owner, title='Cash gift', transaction_type='INCOME', amount='500',
                               account='CASH', date=date(2025, 5, 7))
        self.client.post(reverse('transfers'), {'direction': 'CASH_TO_ONLINE', 'date': '2025-05-08', 'amount': '400'})
        response = self.client.get(reverse('index'), {'month': '2025-05'})
        self.assertEqual(response.context['income'], Decimal('42500'))
        self.assertEqual(response.context['income_accounts']['CASH'], Decimal('500'))
        self.assertEqual(response.context['income_accounts']['BANK'], Decimal('42000'))
        self.assertEqual(response.context['available'], Decimal('42500'))


class ExpenseFundsTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user('expense-owner')
        self.client.force_login(self.owner)
        self.income = Expense.objects.create(user=self.owner, title='Bank income', transaction_type='INCOME',
                                            amount='42000', account='BANK', date=date(2025, 5, 5))
        Expense.objects.create(user=self.owner, title='Cash income', transaction_type='INCOME',
                               amount='4000', account='CASH', date=date(2025, 5, 5))

    def entry(self, amount, account='BANK'):
        return dict(title='Test expense', transaction_type='EXPENSE', amount=amount,
                    account=account, date='2025-05-07')

    def test_bank_expense_cannot_exceed_bank_funds(self):
        rejected = self.client.post(reverse('add_expense'), self.entry('42001'))
        self.assertContains(rejected, 'This expense exceeds the tracked Bank balance')
        self.assertFalse(Expense.objects.filter(transaction_type='EXPENSE').exists())
        self.assertRedirects(self.client.post(reverse('add_expense'), self.entry('42000')), reverse('index'))

    def test_cash_check_does_not_borrow_from_bank(self):
        rejected = self.client.post(reverse('add_expense'), self.entry('7000', 'CASH'))
        self.assertContains(rejected, 'This expense exceeds the tracked Cash balance')
        self.assertFalse(Expense.objects.filter(transaction_type='EXPENSE').exists())

    def test_edit_does_not_count_existing_expense_twice(self):
        expense = Expense.objects.create(user=self.owner, title='Rent', transaction_type='EXPENSE',
                                         amount='40000', account='BANK', date=date(2025, 5, 7))
        url = reverse('edit_expense', args=[expense.pk])
        self.assertRedirects(self.client.post(url, self.entry('42000')), reverse('index'))
        expense.refresh_from_db()
        self.assertEqual(expense.amount, Decimal('42000'))
        self.assertContains(self.client.post(url, self.entry('42001')), 'This expense exceeds the tracked Bank balance')

    def test_income_addition_is_not_limited_by_account_balance(self):
        data = {**self.entry('100000'), 'transaction_type': 'INCOME'}
        self.assertRedirects(self.client.post(reverse('add_expense'), data), reverse('index'))


class ReleasePolishTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user('release-owner')
        self.client.force_login(self.user)

    def test_opening_balance_does_not_change_income(self):
        from .funds import tracked_funds
        self.assertRedirects(self.client.post(reverse('accounts'), {
            'account': 'BANK', 'amount': '42000', 'date': '2025-05-01',
        }), reverse('accounts'))
        self.assertEqual(tracked_funds(self.user, date(2025, 5, 9))['BANK'], Decimal('42000'))
        view = self.client.get(reverse('index'), {'month': '2025-05'})
        self.assertEqual(view.context['income'], Decimal('0'))

    def test_cannot_delete_or_reduce_deposit_that_funded_transfer(self):
        from .models import Transfer
        deposit = Expense.objects.create(user=self.user, title='Deposit', amount='200', account='BANK',
                                          transaction_type='INCOME', date=date(2025, 5, 1))
        Transfer.objects.create(user=self.user, direction='ONLINE_TO_CASH', amount='180', date=date(2025, 5, 3))
        denied = self.client.post(reverse('delete_expense', args=[deposit.pk]), follow=True)
        self.assertContains(denied, 'would leave Bank short')
        denied = self.client.post(reverse('edit_expense', args=[deposit.pk]), {
            'title': 'Deposit', 'account': 'BANK', 'amount': '100', 'date': '2025-05-01',
            'transaction_type': 'INCOME',
        })
        self.assertContains(denied, 'would leave Bank short')
        deposit.refresh_from_db()
        self.assertEqual(deposit.amount, Decimal('200'))

    def test_can_undo_last_delete_once(self):
        item = Expense.objects.create(user=self.user, title='Extra income', amount='30', account='CASH',
                                       transaction_type='INCOME', date=date(2025, 5, 1))
        self.client.post(reverse('delete_expense', args=[item.pk]))
        self.assertFalse(Expense.objects.filter(user=self.user).exists())
        self.assertEqual(self.client.get(reverse('undo_delete')).status_code, 405)
        self.client.post(reverse('undo_delete'))
        self.client.post(reverse('undo_delete'))
        self.assertEqual(Expense.objects.filter(user=self.user, title='Extra income').count(), 1)

    def test_lower_steady_and_higher_insights_compare_same_days(self):
        from .insights import spending_insight
        food = Category.objects.create(name='Food', user=self.user)
        for when, amt in [(date(2025, 4, 2), '100'), (date(2025, 4, 29), '9900'), (date(2025, 5, 2), '80')]:
            Expense.objects.create(user=self.user, title='Lunch', amount=amt, category=food, date=when)
        month, today = date(2025, 5, 1), date(2025, 5, 10)
        result = spending_insight(self.user, month, today)
        self.assertEqual(result['tone'], 'lower')
        self.assertEqual(result['change'], Decimal('20'))
        self.assertEqual(result['driver']['previous_total'], Decimal('100'))
        record = Expense.objects.get(user=self.user, date=date(2025, 5, 2))
        for amount, tone in [('100', 'steady'), ('130', 'higher')]:
            record.amount = amount
            record.save()
            self.assertEqual(spending_insight(self.user, month, today)['tone'], tone)


class GoalInsightsTests(TestCase):
    def test_pace_uses_actual_contributions_and_handles_a_deadline(self):
        from .goal_insights import goal_insight
        args = dict(start=date(2025, 1, 1), deadline=date(2025, 1, 11),
                    today=date(2025, 1, 6), target=Decimal('100'))
        self.assertEqual(goal_insight(**args, saved=Decimal('0'))['status'], 'behind')
        self.assertEqual(goal_insight(**args, saved=Decimal('50'))['status'], 'on_track')
        close = goal_insight(**args, saved=Decimal('85'))
        self.assertTrue(close['close'])
        self.assertEqual(close['remaining'], Decimal('15'))
        self.assertEqual(goal_insight(**args, saved=Decimal('100'))['status'], 'complete')
        args['today'] = date(2025, 1, 12)
        self.assertEqual(goal_insight(**args, saved=Decimal('80'))['status'], 'overdue')

    def test_dashboard_reports_own_goal_contributions_only(self):
        from .models import SavingsContribution, SavingsGoal
        from django.utils import timezone
        user = get_user_model().objects.create_user('goal-insight-owner')
        other = get_user_model().objects.create_user('goal-insight-other')
        today = timezone.localdate()
        self.client.force_login(user)
        first = SavingsGoal.objects.create(user=user, name='New phone', target='500',
                                            deadline=today, started_on=today)
        SavingsGoal.objects.create(user=other, name='Private other goal', target='300',
                                   deadline=today, started_on=today)
        SavingsContribution.objects.create(goal=first, amount=Decimal('500'), added_on=today)
        page = self.client.get(reverse('index'))
        self.assertContains(page, 'Well done, you reached your goal.')
        self.assertContains(page, 'New phone')
        self.assertNotContains(page, 'Private other goal')
