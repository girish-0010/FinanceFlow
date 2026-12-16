from django.urls import path
from . import account_views, savings_views, transfers, undo, views

urlpatterns=[
    path('accounts/', account_views.accounts, name='accounts'),
    path('undo-delete/', undo.undo_delete, name='undo_delete'),
    path('transfers/', transfers.transfers, name='transfers'),
    path('transfers/<int:pk>/edit/', transfers.transfers, name='transfer_edit'),
    path('transfers/<int:pk>/delete/', transfers.transfer_delete, name='transfer_delete'),

    path('savings/', savings_views.savings, name='savings'),
    path('savings/<int:pk>/edit/', savings_views.savings, name='savings_edit'),
    path('savings/<int:pk>/contribute/', savings_views.contribute, name='savings_contribute'),
    path('savings/contributions/<int:pk>/remove/', savings_views.remove_contribution, name='savings_remove'),

    path('' , views.index , name="index"),
    path('add_expense', views.add_expense , name="add_expense"),
    path('delete/<int:pk>/', views.delete_expense , name="delete_expense"),
    path('edit/<int:pk>/' , views.edit_expense , name="edit_expense"),
    path('add-category/' , views.add_category , name="add_category"),

]