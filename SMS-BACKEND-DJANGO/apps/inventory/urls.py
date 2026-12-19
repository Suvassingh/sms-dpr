from django.urls import re_path
from . import views

urlpatterns = [
    re_path(r"^inventory/categories/(?P<pk>[^/]+)/?$", views.category_detail_view),
    re_path(r"^inventory/categories/?$", views.categories_view),
    re_path(r"^inventory/suppliers/(?P<pk>[^/]+)/?$", views.supplier_detail_view),
    re_path(r"^inventory/suppliers/?$", views.suppliers_view),
    re_path(r"^inventory/items/(?P<pk>[^/]+)/?$", views.item_detail_view),
    re_path(r"^inventory/items/?$", views.items_view),
    re_path(r"^inventory/assignees/?$", views.assignees_directory_view),
    re_path(r"^inventory/allocations/(?P<pk>[^/]+)/return/?$", views.allocation_return_view),
    re_path(r"^inventory/allocations/(?P<pk>[^/]+)/?$", views.allocation_return_view),
    re_path(r"^inventory/allocations/?$", views.allocations_view),
    re_path(r"^inventory/reports/export/?$", views.inventory_reports_export_view),
    re_path(r"^inventory/reports/?$", views.inventory_reports_view),
]
