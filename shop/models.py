from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone

def money(label):
    return models.DecimalField(label, max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])

COUNTED = ("confirmed", "delivered")  # статусы, которые идут в прибыль

class Product(models.Model):
    name = models.CharField("Название", max_length=100)
    price = money("Цена продажи")
    cost = money("Себестоимость")
    def __str__(self):
        return self.name

class Sale(models.Model):
    STATUSES = [("new", "Новый"), ("confirmed", "Подтверждён"), ("delivered", "Доставлен"), ("canceled", "Отменён")]
    product = models.ForeignKey(Product, models.PROTECT, verbose_name="Товар")
    quantity = models.PositiveIntegerField("Количество", default=1, validators=[MinValueValidator(1)])
    date = models.DateField("Дата", default=timezone.localdate)
    status = models.CharField("Статус", max_length=10, choices=STATUSES, default="confirmed")
    customer_name = models.CharField("Покупатель", max_length=100, blank=True)
    phone = models.CharField("Телефон", max_length=30, blank=True)
    source = models.CharField("Источник", max_length=10, default="site")
    chat_id = models.BigIntegerField(null=True, blank=True)
    # цена и себестоимость фиксируются в момент продажи
    price = money("Цена")
    cost = money("Себестоимость")
    @property
    def total(self):
        return self.price * self.quantity

class Expense(models.Model):
    CATEGORIES = [(c, c) for c in ("Реклама", "Доставка", "Упаковка", "Прочее")]
    category = models.CharField("Категория", max_length=20, choices=CATEGORIES)
    amount = money("Сумма")
    date = models.DateField("Дата", default=timezone.localdate)
