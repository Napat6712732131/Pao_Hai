from django.shortcuts import render, redirect
from django.views.decorators.http import require_http_methods
from .models import Transaction, Category
from django.shortcuts import get_object_or_404
from django.http import HttpResponse
import csv
from django.db.models.functions import TruncMonth
from django.db.models import Sum


def transaction_list(request):
    transactions = Transaction.objects.select_related('category').all()

    # filters
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    tx_type = request.GET.get('type')
    category_id = request.GET.get('category')
    min_amount = request.GET.get('min_amount')
    max_amount = request.GET.get('max_amount')

    if date_from:
        transactions = transactions.filter(date__gte=date_from)
    if date_to:
        transactions = transactions.filter(date__lte=date_to)
    if tx_type in (Transaction.INCOME, Transaction.EXPENSE):
        transactions = transactions.filter(transaction_type=tx_type)
    if category_id:
        transactions = transactions.filter(category_id=category_id)
    if min_amount:
        transactions = transactions.filter(amount__gte=min_amount)
    if max_amount:
        transactions = transactions.filter(amount__lte=max_amount)
    total_income = sum(t.amount for t in transactions.filter(transaction_type=Transaction.INCOME))
    total_expense = sum(t.amount for t in transactions.filter(transaction_type=Transaction.EXPENSE))
    balance = total_income - total_expense
    categories = Category.objects.all()
    return render(request, 'ledger/transaction_list.html', {
        'transactions': transactions,
        'total_income': total_income,
        'total_expense': total_expense,
        'balance': balance,
        'categories': categories,
    })


def transaction_export_csv(request):
    # reuse list filters
    queryset = Transaction.objects.select_related('category').all()
    date_from = request.GET.get('date_from')
    date_to = request.GET.get('date_to')
    tx_type = request.GET.get('type')
    category_id = request.GET.get('category')
    min_amount = request.GET.get('min_amount')
    max_amount = request.GET.get('max_amount')

    if date_from:
        queryset = queryset.filter(date__gte=date_from)
    if date_to:
        queryset = queryset.filter(date__lte=date_to)
    if tx_type in (Transaction.INCOME, Transaction.EXPENSE):
        queryset = queryset.filter(transaction_type=tx_type)
    if category_id:
        queryset = queryset.filter(category_id=category_id)
    if min_amount:
        queryset = queryset.filter(amount__gte=min_amount)
    if max_amount:
        queryset = queryset.filter(amount__lte=max_amount)

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="transactions.csv"'
    writer = csv.writer(response)
    writer.writerow(['date', 'type', 'amount', 'category', 'note'])
    for t in queryset:
        writer.writerow([t.date, t.transaction_type, t.amount, t.category.name, t.note])
    return response


def monthly_summary(request):
    # Aggregate by month and type
    qs = (
        Transaction.objects
        .annotate(month=TruncMonth('date'))
        .values('month', 'transaction_type')
        .annotate(total=Sum('amount'))
        .order_by('month')
    )

    # Prepare data for simple chart (labels + series)
    labels = []
    income_series = []
    expense_series = []
    month_map = {}
    for row in qs:
        key = row['month'].strftime('%Y-%m') if row['month'] else 'N/A'
        if key not in month_map:
            month_map[key] = {'IN': 0, 'EX': 0}
        month_map[key][row['transaction_type']] = row['total']

    for key in sorted(month_map.keys()):
        labels.append(key)
        income_series.append(month_map[key]['IN'])
        expense_series.append(month_map[key]['EX'])

    # Budget utilization by category this month (expenses only)
    from datetime import date
    today = date.today()
    month_start = today.replace(day=1)
    month_end = today
    cat_qs = (
        Transaction.objects.filter(
            date__gte=month_start, date__lte=month_end,
            transaction_type=Transaction.EXPENSE,
        )
        .values('category__name', 'category__monthly_budget')
        .annotate(spent=Sum('amount'))
        .order_by('category__name')
    )

    # Compute remaining = budget - spent (handle None)
    from decimal import Decimal
    cat_rows = []
    for row in cat_qs:
        budget = row['category__monthly_budget']
        spent = row['spent'] or Decimal('0')
        remaining = None
        if budget is not None:
            remaining = Decimal(budget) - Decimal(spent)
        cat_rows.append({
            'name': row['category__name'],
            'budget': budget,
            'spent': spent,
            'remaining': remaining,
        })

    return render(request, 'ledger/monthly_summary.html', {
        'labels': labels,
        'income_series': income_series,
        'expense_series': expense_series,
        'cat_rows': cat_rows,
    })


@require_http_methods(["GET", "POST"])
def transaction_create(request):
    if request.method == 'POST':
        transaction_type = request.POST.get('transaction_type')
        amount = request.POST.get('amount')
        category_id = request.POST.get('category')
        note = request.POST.get('note', '')
        date = request.POST.get('date')

        if transaction_type and amount and category_id and date:
            Transaction.objects.create(
                transaction_type=transaction_type,
                amount=amount,
                category=get_object_or_404(Category, pk=category_id),
                note=note,
                date=date,
            )
            return redirect('transaction_list')

    categories = Category.objects.all()
    return render(request, 'ledger/transaction_form.html', { 'categories': categories })


@require_http_methods(["GET", "POST"])
def transaction_update(request, pk: int):
    transaction = get_object_or_404(Transaction, pk=pk)
    if request.method == 'POST':
        transaction.transaction_type = request.POST.get('transaction_type') or transaction.transaction_type
        transaction.amount = request.POST.get('amount') or transaction.amount
        category_id = request.POST.get('category')
        if category_id:
            transaction.category = get_object_or_404(Category, pk=category_id)
        transaction.note = request.POST.get('note', '')
        transaction.date = request.POST.get('date') or transaction.date
        transaction.save()
        return redirect('transaction_list')

    categories = Category.objects.all()
    return render(request, 'ledger/transaction_form.html', { 'transaction': transaction, 'categories': categories })


@require_http_methods(["GET", "POST"])
def transaction_delete(request, pk: int):
    transaction = get_object_or_404(Transaction, pk=pk)
    if request.method == 'POST':
        transaction.delete()
        return redirect('transaction_list')
    return render(request, 'ledger/transaction_confirm_delete.html', { 'transaction': transaction })

# Create your views here.
