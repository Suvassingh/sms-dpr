from django.db import models
from core.models import SchoolScopedModel


class InventoryCategory(SchoolScopedModel):
    name = models.CharField(max_length=120)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]


class Supplier(SchoolScopedModel):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=40, blank=True, default="")
    email = models.EmailField(blank=True, default="")

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]


class InventoryItem(SchoolScopedModel):
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=60, blank=True, default="")
    category = models.ForeignKey(InventoryCategory, on_delete=models.SET_NULL, null=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True)
    quantity = models.IntegerField(default=0)
    min_stock_level = models.IntegerField(default=5)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["name"]

    @property
    def is_low_stock(self):
        return self.quantity <= self.min_stock_level


class AssetAllocation(SchoolScopedModel):
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name="allocations")
    assigned_to = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField(default=1)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
