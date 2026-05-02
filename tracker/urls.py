from django.urls import path
from . import views

urlpatterns=[
    path('' , views.index , name="index"),
    path('add_expense', views.add_expense , name="add_expense"),
    path('delete/<int:pk>/', views.delete_expense , name="delete_expense"),
    path('edit/<int:pk>/' , views.edit_expense , name='edit_expense'),
    path('add-category/' , views.add_category , name='add_category'),

]