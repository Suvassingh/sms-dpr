from django.db import models
from core.models import SchoolScopedModel


class InventoryCategory(SchoolScopedModel):
    name = models.CharField(max_length=120)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class Supplier(SchoolScopedModel):
    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=150, blank=True, default="")
    phone = models.CharField(max_length=40, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    address = models.TextField(blank=True, default="")
    gst_or_pan = models.CharField(max_length=60, blank=True, default="")
    category_supplied = models.CharField(max_length=120, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class InventoryItem(SchoolScopedModel):
    name = models.CharField(max_length=150)
    sku = models.CharField(max_length=60, blank=True, default="")
    category = models.ForeignKey(InventoryCategory, on_delete=models.SET_NULL, null=True, blank=True)
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True)
    unit = models.CharField(max_length=30, default="pcs")
    location = models.CharField(max_length=120, blank=True, default="")
    quantity = models.IntegerField(default=0)
    min_stock_level = models.IntegerField(default=5)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        ordering = ["name"]

    @property
    def is_low_stock(self):
        return self.quantity <= self.min_stock_level


class AssetAllocation(SchoolScopedModel):
    ASSIGNEE_TYPES = [
        ("staff", "Staff"),
        ("department", "Department"),
        ("classroom", "Classroom / Facility"),
    ]
    STATUS_CHOICES = [
        ("allocated", "Allocated"),
        ("returned", "Returned"),
        ("consumed", "Consumed"),
    ]
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name="allocations")
    assignee_type = models.CharField(max_length=30, choices=ASSIGNEE_TYPES, default="staff")
    staff_user = models.ForeignKey(
        "accounts.User", null=True, blank=True, on_delete=models.SET_NULL, related_name="asset_allocations"
    )
    department = models.CharField(max_length=120, blank=True, default="")
    assigned_to = models.CharField(max_length=150)
    quantity = models.PositiveIntegerField(default=1)
    allocated_date = models.DateField(null=True, blank=True)
    return_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="allocated")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
