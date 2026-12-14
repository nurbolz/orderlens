from django.urls import path
from shop import views
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("products/", views.products, name="products"),
    path("products/<int:pk>/", views.products, name="product_edit"),
    path("sales/", views.sales, name="sales"),
    path("sales/<int:pk>/status/", views.set_status, name="set_status"),
    path("expenses/", views.expenses, name="expenses"),
    path("<str:kind>/<int:pk>/delete/", views.delete, name="delete"),
]
