from datetime import timedelta
from django import forms
from django.db.models import F, Sum, ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from .models import Product, Sale, Expense, COUNTED

DATE = {"date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
ProductForm = forms.modelform_factory(Product, fields=["name", "price", "cost"])
SaleForm = forms.modelform_factory(Sale, fields=["product", "quantity", "date"], widgets=DATE)
ExpenseForm = forms.modelform_factory(Expense, fields=["category", "amount", "date"], widgets=DATE)
MODELS = {"products": Product, "sales": Sale, "expenses": Expense}

def totals(sales, expenses):
    s = sales.aggregate(revenue=Sum(F("price") * F("quantity")), cogs=Sum(F("cost") * F("quantity")))
    revenue, cogs = s["revenue"] or 0, s["cogs"] or 0
    extra = expenses.aggregate(t=Sum("amount"))["t"] or 0
    return {"revenue": revenue, "cogs": cogs, "extra": extra, "profit": revenue - cogs - extra}

def dashboard(request):
    days = request.GET.get("days", "30")
    sales, expenses = Sale.objects.filter(status__in=COUNTED), Expense.objects.all()
    if days in ("7", "30"):
        today = timezone.localdate()
        period = (today - timedelta(days=int(days) - 1), today)
        sales, expenses = sales.filter(date__range=period), expenses.filter(date__range=period)
    top = (sales.values("product__name")
           .annotate(profit=Sum((F("price") - F("cost")) * F("quantity")))
           .order_by("-profit")[:5])
    return render(request, "dashboard.html", {**totals(sales, expenses), "days": days,
                  "orders": sales.count(), "top": top})

def save_page(request, form, title, rows, kind):
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if kind == "sales":
            obj.price, obj.cost = obj.product.price, obj.product.cost
        obj.save()
        return redirect(kind)
    return render(request, "list.html", {"form": form, "title": title, "rows": rows, "kind": kind})

def products(request, pk=None):
    item = get_object_or_404(Product, pk=pk) if pk else None
    return save_page(request, ProductForm(request.POST or None, instance=item),
                     "Товары", Product.objects.order_by("name"), "products")

def sales(request):
    return save_page(request, SaleForm(request.POST or None), "Продажи",
                     Sale.objects.select_related("product").order_by("-date", "-id"), "sales")

def expenses(request):
    return save_page(request, ExpenseForm(request.POST or None), "Расходы",
                     Expense.objects.order_by("-date", "-id"), "expenses")

@require_POST
def delete(request, kind, pk):
    if kind in MODELS:
        try:
            get_object_or_404(MODELS[kind], pk=pk).delete()
        except ProtectedError:
            pass  # товар с продажами не удаляется, чтобы не потерять историю
    return redirect(kind if kind in MODELS else "dashboard")

@require_POST
def set_status(request, pk):
    sale = get_object_or_404(Sale, pk=pk)
    if request.POST.get("status") in dict(Sale.STATUSES):
        sale.status = request.POST["status"]
        sale.save()
    return redirect("sales")
