from django.urls import path
from . import views


urlpatterns = [
    path('', views.transaction_list, name='transaction_list'),
    path('add/', views.transaction_create, name='transaction_create'),
    path('<int:pk>/edit/', views.transaction_update, name='transaction_update'),
    path('<int:pk>/delete/', views.transaction_delete, name='transaction_delete'),
    path('export/csv/', views.transaction_export_csv, name='transaction_export_csv'),
    path('summary/monthly/', views.monthly_summary, name='monthly_summary'),
]


