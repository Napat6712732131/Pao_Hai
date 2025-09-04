from django.contrib import admin
from .models import Transaction, Category


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("date", "transaction_type", "amount", "category", "note")
    list_filter = ("transaction_type", "date", "category")
    search_fields = ("category__name", "note")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "monthly_budget", "color")
    search_fields = ("name",)

# Register your models here.
