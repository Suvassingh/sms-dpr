from decimal import Decimal
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated

from core.permissions import is_role
from core.responses import fail, ok

from .models import AssetAllocation, InventoryCategory, InventoryItem, Supplier

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin", "accountant")


def _school(request):
    return getattr(request, "school", None) or request.user.school


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def categories_view(request):
    school = _school(request)
    if request.method == "GET":
        return ok([{"_id": str(c.id), "name": c.name} for c in InventoryCategory.objects.filter(school=school)])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Category name is required")
    c, created = InventoryCategory.objects.get_or_create(school=school, name=name)
    return ok({"_id": str(c.id), "name": c.name}, status_code=201 if created else 200)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def suppliers_view(request):
    school = _school(request)
    if request.method == "GET":
        return ok([{"_id": str(s.id), "name": s.name, "phone": s.phone, "email": s.email} for s in Supplier.objects.filter(school=school)])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Supplier name is required")
    s, created = Supplier.objects.get_or_create(
        school=school, name=name, defaults={"phone": request.data.get("phone") or "", "email": request.data.get("email") or ""}
    )
    return ok({"_id": str(s.id), "name": s.name, "phone": s.phone, "email": s.email}, status_code=201 if created else 200)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def items_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = InventoryItem.objects.filter(school=school).select_related("category", "supplier")
        return ok([
            {
                "_id": str(i.id),
                "name": i.name,
                "sku": i.sku,
                "categoryName": i.category.name if i.category else "",
                "supplierName": i.supplier.name if i.supplier else "",
                "quantity": i.quantity,
                "minStockLevel": i.min_stock_level,
                "isLowStock": i.is_low_stock,
                "unitPrice": float(i.unit_price),
            }
            for i in qs
        ])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Item name is required")
    i = InventoryItem.objects.create(
        school=school,
        name=name,
        sku=request.data.get("sku") or "",
        category_id=request.data.get("categoryId") or None,
        supplier_id=request.data.get("supplierId") or None,
        quantity=int(request.data.get("quantity") or 0),
        min_stock_level=int(request.data.get("minStockLevel") or 5),
        unit_price=Decimal(str(request.data.get("unitPrice") or 0)),
    )
    return ok({"_id": str(i.id), "name": i.name, "quantity": i.quantity, "isLowStock": i.is_low_stock}, status_code=201)


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def allocations_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = AssetAllocation.objects.filter(school=school).select_related("item")
        return ok([
            {"_id": str(a.id), "itemName": a.item.name, "assignedTo": a.assigned_to, "quantity": a.quantity, "notes": a.notes}
            for a in qs
        ])
    item_id = request.data.get("itemId")
    assigned_to = (request.data.get("assignedTo") or "").strip()
    qty = int(request.data.get("quantity") or 1)
    if not item_id or not assigned_to:
        return fail("itemId and assignedTo are required")
    item = InventoryItem.objects.filter(id=item_id, school=school).first()
    if not item:
        return fail("Item not found", 404)
    if item.quantity < qty:
        return fail("Insufficient stock")
    item.quantity -= qty
    item.save()
    a = AssetAllocation.objects.create(
        school=school, item=item, assigned_to=assigned_to, quantity=qty, notes=request.data.get("notes") or ""
    )
    return ok({"_id": str(a.id), "itemName": item.name, "remainingStock": item.quantity, "isLowStock": item.is_low_stock}, status_code=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role("admin", "schooladmin", "school_admin", "accountant")])
def inventory_reports_view(request):
    school = getattr(request, "school", None) or request.user.school
    items = list(InventoryItem.objects.filter(school=school))
    low_stock = [i for i in items if i.quantity <= i.min_stock_level]
    return ok({
        "totalItems": len(items),
        "totalQuantity": sum(i.quantity for i in items),
        "lowStockCount": len(low_stock),
        "lowStockItems": [{"name": i.name, "quantity": i.quantity, "minStockLevel": i.min_stock_level} for i in low_stock],
    })
