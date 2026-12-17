from django.urls import path
from . import views

urlpatterns = [
    path("inventory/categories", views.categories_view),
    path("inventory/suppliers", views.suppliers_view),
    path("inventory/items", views.items_view),
    path("inventory/allocations", views.allocations_view),
    path("inventory/reports", views.inventory_reports_view),
]
