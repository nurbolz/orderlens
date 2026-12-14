from django.test import TestCase
from .models import Product, Sale, Expense
from .views import totals

class ProfitTest(TestCase):
    def test_example_from_coursework(self):
        p = Product.objects.create(name="Тест", price=50000, cost=25000)
        Sale.objects.create(product=p, quantity=1, price=p.price, cost=p.cost)
        Expense.objects.create(category="Реклама", amount=8000)
        self.assertEqual(totals(Sale.objects.all(), Expense.objects.all())["profit"], 17000)
