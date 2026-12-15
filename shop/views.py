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

def pct(cur, prev):
    return round((float(cur) - float(prev)) / abs(float(prev)) * 100) if prev else None

def daily_profit(sales, expenses, start, end):
    p = {}
    for r in sales.values("date").annotate(v=Sum((F("price") - F("cost")) * F("quantity"))):
        p[r["date"]] = p.get(r["date"], 0) + r["v"]
    for r in expenses.values("date").annotate(v=Sum("amount")):
        p[r["date"]] = p.get(r["date"], 0) - r["v"]
    days = [start + timedelta(i) for i in range((end - start).days + 1)] if start else sorted(p)
    return [{"d": d.strftime("%d.%m"), "v": float(p.get(d, 0))} for d in days]

def dashboard(request):
    days = request.GET.get("days", "30")
    today = timezone.localdate()
    all_sales, all_exp = Sale.objects.filter(status__in=COUNTED), Expense.objects.all()
    start, prev = None, None
    sales, expenses = all_sales, all_exp
    if days in ("7", "30"):
        n = int(days)
        start = today - timedelta(days=n - 1)
        sales, expenses = all_sales.filter(date__range=(start, today)), all_exp.filter(date__range=(start, today))
        pr = (start - timedelta(days=n), start - timedelta(days=1))
        ps, pe = all_sales.filter(date__range=pr), all_exp.filter(date__range=pr)
        if ps.exists() or pe.exists():
            prev = totals(ps, pe)
    else:
        days = "all"
    cur = totals(sales, expenses)
    top = list(sales.values("product__name").annotate(
        qty=Sum("quantity"), revenue=Sum(F("price") * F("quantity")),
        profit=Sum((F("price") - F("cost")) * F("quantity"))).order_by("-profit")[:5])
    best = top[0]["profit"] if top else 0
    for t in top:
        t["w"] = int(t["profit"] / best * 100) if best > 0 and t["profit"] > 0 else 0
    return render(request, "dashboard.html", {**cur, "days": days, "orders": sales.count(), "top": top,
        "series": daily_profit(sales, expenses, start, today),
        "ch_profit": pct(cur["profit"], prev["profit"]) if prev else None,
        "ch_revenue": pct(cur["revenue"], prev["revenue"]) if prev else None})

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
