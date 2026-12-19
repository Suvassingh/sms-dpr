import csv
import io
from datetime import date
from decimal import Decimal
from django.db import transaction
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework.views import APIView

from apps.accounts.models import User
from core.audit import log_audit
from core.permissions import is_role
from core.responses import fail, ok

from .models import AssetAllocation, InventoryCategory, InventoryItem, Supplier

ADMIN_ROLES = ("admin", "schooladmin", "school_admin", "platformadmin", "accountant")

STANDARD_DEPARTMENTS = [
    "Administration",
    "Science Lab",
    "Computer / IT Lab",
    "Library",
    "Sports Department",
    "Accounts Office",
    "Front Office",
    "Hostel",
    "Transport",
    "Staff Room",
]


def _school(request):
    return getattr(request, "school", None) or request.user.school


def _parse_date(val) -> date | None:
    if not val:
        return None
    if isinstance(val, date):
        return val
    try:
        return date.fromisoformat(str(val)[:10])
    except Exception:
        return None


def _serialize_supplier(s: Supplier, items_count: int = 0) -> dict:
    return {
        "_id": str(s.id),
        "id": str(s.id),
        "name": s.name,
        "contactPerson": s.contact_person,
        "phone": s.phone,
        "email": s.email,
        "address": s.address,
        "gstOrPan": s.gst_or_pan,
        "categorySupplied": s.category_supplied,
        "isActive": s.is_active,
        "itemsCount": items_count,
    }


def _serialize_item(i: InventoryItem) -> dict:
    unit_price = float(i.unit_price or 0)
    return {
        "_id": str(i.id),
        "id": str(i.id),
        "name": i.name,
        "sku": i.sku,
        "unit": i.unit,
        "location": i.location,
        "categoryId": str(i.category_id) if i.category_id else None,
        "categoryName": i.category.name if i.category else "",
        "supplierId": str(i.supplier_id) if i.supplier_id else None,
        "supplierName": i.supplier.name if i.supplier else "",
        "quantity": i.quantity,
        "minStockLevel": i.min_stock_level,
        "isLowStock": i.is_low_stock,
        "unitPrice": unit_price,
        "totalValue": round(i.quantity * unit_price, 2),
    }


def _serialize_allocation(a: AssetAllocation) -> dict:
    return {
        "_id": str(a.id),
        "id": str(a.id),
        "itemId": str(a.item_id),
        "itemName": a.item.name,
        "itemSku": a.item.sku,
        "itemUnit": a.item.unit,
        "assigneeType": a.assignee_type,
        "staffUserId": str(a.staff_user_id) if a.staff_user_id else None,
        "staffName": a.staff_user.name if (a.staff_user_id and a.staff_user) else "",
        "staffRole": a.staff_user.role if (a.staff_user_id and a.staff_user) else "",
        "department": a.department,
        "assignedTo": a.assigned_to,
        "quantity": a.quantity,
        "allocatedDate": a.allocated_date.isoformat() if a.allocated_date else (a.created_at.date().isoformat() if a.created_at else None),
        "returnDate": a.return_date.isoformat() if a.return_date else None,
        "status": a.status,
        "notes": a.notes,
        "createdAt": a.created_at.isoformat() if a.created_at else None,
    }


# ── CATEGORIES CRUD ──────────────────────────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def categories_view(request):
    school = _school(request)
    if request.method == "GET":
        return ok([{"_id": str(c.id), "id": str(c.id), "name": c.name} for c in InventoryCategory.objects.filter(school=school)])
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Category name is required", 400)
    c, created = InventoryCategory.objects.get_or_create(school=school, name=name)
    return ok({"_id": str(c.id), "id": str(c.id), "name": c.name}, status_code=201 if created else 200)


@api_view(["DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def category_detail_view(request, pk):
    c = InventoryCategory.objects.filter(id=pk, school=_school(request)).first()
    if not c:
        return fail("Category not found", 404)
    c.delete()
    return ok(message="Category deleted.")


# ── IM-02: SUPPLIER MANAGEMENT ───────────────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def suppliers_view(request):
    school = _school(request)
    if request.method == "GET":
        counts = {
            str(r["supplier_id"]): r["total"]
            for r in InventoryItem.objects.filter(school=school, supplier__isnull=False)
            .values("supplier_id")
            .annotate(total=Count("id"))
        }
        return ok([_serialize_supplier(s, counts.get(str(s.id), 0)) for s in Supplier.objects.filter(school=school)])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin or accountant can add suppliers.", 403)
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Supplier name is required.", 400)
    if Supplier.objects.filter(school=school, name__iexact=name).exists():
        return fail(f"Supplier '{name}' already exists.", 400)

    s = Supplier.objects.create(
        school=school,
        name=name,
        contact_person=(request.data.get("contactPerson") or "").strip(),
        phone=(request.data.get("phone") or "").strip(),
        email=(request.data.get("email") or "").strip().lower(),
        address=(request.data.get("address") or "").strip(),
        gst_or_pan=(request.data.get("gstOrPan") or "").strip(),
        category_supplied=(request.data.get("categorySupplied") or "").strip(),
        is_active=bool(request.data.get("isActive", True)),
    )
    log_audit(request, "inventory.supplier_created", "Supplier", str(s.id), {"name": s.name})
    return ok(_serialize_supplier(s, 0), message="Supplier added.", status_code=201)


@api_view(["GET", "PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def supplier_detail_view(request, pk):
    school = _school(request)
    s = Supplier.objects.filter(id=pk, school=school).first()
    if not s:
        return fail("Supplier not found.", 404)
    if request.method == "GET":
        cnt = InventoryItem.objects.filter(school=school, supplier=s).count()
        return ok(_serialize_supplier(s, cnt))
    if request.method == "DELETE":
        name = s.name
        s.delete()
        log_audit(request, "inventory.supplier_deleted", "Supplier", str(pk), {"name": name})
        return ok(message="Supplier deleted.")

    if "name" in request.data:
        new_name = (request.data.get("name") or "").strip()
        if not new_name:
            return fail("Supplier name cannot be empty.", 400)
        if Supplier.objects.filter(school=school, name__iexact=new_name).exclude(id=s.id).exists():
            return fail(f"Supplier '{new_name}' already exists.", 400)
        s.name = new_name

    for key, attr in [
        ("contactPerson", "contact_person"),
        ("phone", "phone"),
        ("email", "email"),
        ("address", "address"),
        ("gstOrPan", "gst_or_pan"),
        ("categorySupplied", "category_supplied"),
    ]:
        if key in request.data and request.data[key] is not None:
            val = str(request.data[key]).strip()
            if attr == "email":
                val = val.lower()
            setattr(s, attr, val)
    if "isActive" in request.data:
        s.is_active = bool(request.data["isActive"])
    s.save()
    log_audit(request, "inventory.supplier_updated", "Supplier", str(s.id), {"name": s.name})
    cnt = InventoryItem.objects.filter(school=school, supplier=s).count()
    return ok(_serialize_supplier(s, cnt), message="Supplier updated.")


# ── INVENTORY ITEMS CRUD ─────────────────────────────────────────────────
@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def items_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = InventoryItem.objects.filter(school=school).select_related("category", "supplier")
        if request.query_params.get("supplierId"):
            qs = qs.filter(supplier_id=request.query_params["supplierId"])
        if request.query_params.get("categoryId"):
            qs = qs.filter(category_id=request.query_params["categoryId"])
        return ok([_serialize_item(i) for i in qs])

    if request.user.role not in ADMIN_ROLES:
        return fail("Only admin or accountant can add inventory items.", 403)
    name = (request.data.get("name") or "").strip()
    if not name:
        return fail("Item name is required", 400)

    cat_id = request.data.get("categoryId") or None
    sup_id = request.data.get("supplierId") or None
    cat = InventoryCategory.objects.filter(id=cat_id, school=school).first() if cat_id else None
    sup = Supplier.objects.filter(id=sup_id, school=school).first() if sup_id else None

    i = InventoryItem.objects.create(
        school=school,
        name=name,
        sku=(request.data.get("sku") or "").strip(),
        unit=(request.data.get("unit") or "pcs").strip(),
        location=(request.data.get("location") or "").strip(),
        category=cat,
        supplier=sup,
        quantity=max(0, int(request.data.get("quantity") or 0)),
        min_stock_level=max(0, int(request.data.get("minStockLevel") or 5)),
        unit_price=Decimal(str(request.data.get("unitPrice") or 0)),
    )
    log_audit(request, "inventory.item_created", "InventoryItem", str(i.id), {"name": i.name, "quantity": i.quantity})
    return ok(_serialize_item(i), status_code=201)


@api_view(["PUT", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def item_detail_view(request, pk):
    school = _school(request)
    i = InventoryItem.objects.select_related("category", "supplier").filter(id=pk, school=school).first()
    if not i:
        return fail("Inventory item not found.", 404)
    if request.method == "DELETE":
        name = i.name
        i.delete()
        log_audit(request, "inventory.item_deleted", "InventoryItem", str(pk), {"name": name})
        return ok(message="Inventory item deleted.")

    for key, attr in [("name", "name"), ("sku", "sku"), ("unit", "unit"), ("location", "location")]:
        if key in request.data and request.data[key] is not None:
            setattr(i, attr, str(request.data[key]).strip())
    if "quantity" in request.data and request.data["quantity"] is not None:
        i.quantity = max(0, int(request.data["quantity"]))
    if "restockBy" in request.data and request.data["restockBy"] is not None:
        i.quantity = max(0, i.quantity + int(request.data["restockBy"]))
    if "minStockLevel" in request.data and request.data["minStockLevel"] is not None:
        i.min_stock_level = max(0, int(request.data["minStockLevel"]))
    if "unitPrice" in request.data and request.data["unitPrice"] is not None:
        i.unit_price = Decimal(str(request.data["unitPrice"]))
    if "categoryId" in request.data:
        cid = request.data.get("categoryId")
        i.category = InventoryCategory.objects.filter(id=cid, school=school).first() if cid else None
    if "supplierId" in request.data:
        sid = request.data.get("supplierId")
        i.supplier = Supplier.objects.filter(id=sid, school=school).first() if sid else None
    i.save()
    log_audit(request, "inventory.item_updated", "InventoryItem", str(i.id), {"name": i.name, "quantity": i.quantity})
    return ok(_serialize_item(i), message="Inventory item updated.")


# ── IM-04: ASSET / ITEM ALLOCATION TO STAFF & DEPARTMENTS ────────────────
@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def assignees_directory_view(request):
    school = _school(request)
    staff_users = (
        User.objects.filter(
            school=school,
            is_active=True,
            role__in=["schooladmin", "teacher", "accountant", "receptionist", "librarian"],
        )
        .select_related("teacher_profile")
        .order_by("name")
    )
    staff = [
        {
            "_id": str(u.id),
            "id": str(u.id),
            "name": u.name,
            "role": u.role,
            "email": u.email or "",
            "code": u.teacher_profile.teacher_id if hasattr(u, "teacher_profile") else f"STF-{str(u.id)[:6].upper()}",
        }
        for u in staff_users
    ]
    return ok({"staff": staff, "departments": STANDARD_DEPARTMENTS})


@api_view(["GET", "POST"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def allocations_view(request):
    school = _school(request)
    if request.method == "GET":
        qs = AssetAllocation.objects.filter(school=school).select_related("item", "staff_user")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        if request.query_params.get("assigneeType"):
            qs = qs.filter(assignee_type=request.query_params["assigneeType"])
        return ok([_serialize_allocation(a) for a in qs])

    item_id = request.data.get("itemId")
    assignee_type = (request.data.get("assigneeType") or "staff").strip().lower()
    if assignee_type not in ("staff", "department", "classroom"):
        assignee_type = "staff"
    staff_user_id = request.data.get("staffUserId")
    department = (request.data.get("department") or "").strip()
    assigned_to = (request.data.get("assignedTo") or "").strip()

    try:
        qty = int(request.data.get("quantity") or 1)
    except Exception:
        return fail("Quantity must be a valid positive number.", 400)
    if qty < 1:
        return fail("Quantity must be at least 1.", 400)

    staff_user = None
    if staff_user_id:
        staff_user = User.objects.filter(id=staff_user_id, school=school).first()
        if not staff_user:
            return fail("Selected staff member not found.", 404)
        if not assigned_to:
            assigned_to = f"{staff_user.name} ({staff_user.role.capitalize()})"

    if assignee_type == "department" and department and not assigned_to:
        assigned_to = department

    if not item_id or not assigned_to:
        return fail("itemId and recipient (staff member or department) are required.", 400)

    with transaction.atomic():
        item = InventoryItem.objects.select_for_update().filter(id=item_id, school=school).first()
        if not item:
            return fail("Item not found", 404)
        if item.quantity < qty:
            return fail(f"Insufficient stock. Only {item.quantity} {item.unit} available.", 400)
        item.quantity -= qty
        item.save(update_fields=["quantity"])

        a = AssetAllocation.objects.create(
            school=school,
            item=item,
            assignee_type=assignee_type,
            staff_user=staff_user,
            department=department,
            assigned_to=assigned_to,
            quantity=qty,
            allocated_date=_parse_date(request.data.get("allocatedDate")) or timezone.localdate(),
            status="allocated",
            notes=(request.data.get("notes") or "").strip(),
        )

    log_audit(
        request,
        "inventory.item_allocated",
        "AssetAllocation",
        str(a.id),
        {"item": item.name, "assignedTo": assigned_to, "quantity": qty},
    )
    payload = _serialize_allocation(a)
    payload["remainingStock"] = item.quantity
    payload["isLowStock"] = item.is_low_stock
    return ok(payload, message="Asset allocated.", status_code=201)


@api_view(["POST", "PATCH", "DELETE"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES)])
def allocation_return_view(request, pk):
    school = _school(request)
    with transaction.atomic():
        a = AssetAllocation.objects.select_for_update().filter(id=pk, school=school).first()
        if not a:
            return fail("Allocation not found.", 404)
        item = InventoryItem.objects.select_for_update().get(pk=a.item_id)
        if a.status == "allocated":
            item.quantity += a.quantity
            item.save(update_fields=["quantity"])
            a.status = "returned"
            a.return_date = timezone.localdate()
            a.save(update_fields=["status", "return_date"])

    a = AssetAllocation.objects.select_related("item", "staff_user").get(pk=a.pk)
    log_audit(request, "inventory.item_returned", "AssetAllocation", str(a.id), {"item": item.name, "restoredQty": a.quantity})
    payload = _serialize_allocation(a)
    payload["remainingStock"] = item.quantity
    return ok(payload, message="Item returned to inventory stock.")


# ── IM-05: INVENTORY & ASSET REPORTS (WITH DOWNLOADABLE CSV / XLSX) ──────
def _build_inventory_report(school) -> dict:
    items = list(InventoryItem.objects.filter(school=school).select_related("category", "supplier"))
    allocs = list(AssetAllocation.objects.filter(school=school).select_related("item", "staff_user"))
    suppliers_count = Supplier.objects.filter(school=school, is_active=True).count()

    low_stock = [i for i in items if i.quantity <= i.min_stock_level]
    total_qty = sum(i.quantity for i in items)
    total_val = round(sum(i.quantity * float(i.unit_price or 0) for i in items), 2)

    active_allocs = [a for a in allocs if a.status == "allocated"]
    allocated_units = sum(a.quantity for a in active_allocs)

    by_cat: dict[str, dict] = {}
    for i in items:
        cname = i.category.name if i.category else "Uncategorized"
        entry = by_cat.setdefault(cname, {"category": cname, "items": 0, "quantity": 0, "value": 0.0})
        entry["items"] += 1
        entry["quantity"] += i.quantity
        entry["value"] = round(entry["value"] + i.quantity * float(i.unit_price or 0), 2)

    by_dept: dict[str, int] = {}
    for a in active_allocs:
        key = a.department or a.assigned_to
        by_dept[key] = by_dept.get(key, 0) + a.quantity

    return {
        "totalItems": len(items),
        "totalQuantity": total_qty,
        "totalStockValue": total_val,
        "lowStockCount": len(low_stock),
        "suppliersCount": suppliers_count,
        "activeAllocationsCount": len(active_allocs),
        "allocatedUnits": allocated_units,
        "lowStockItems": [_serialize_item(i) for i in low_stock],
        "byCategory": list(by_cat.values()),
        "byDepartment": [{"recipient": k, "units": v} for k, v in sorted(by_dept.items(), key=lambda x: -x[1])],
        "items": [_serialize_item(i) for i in items],
        "allocations": [_serialize_allocation(a) for a in allocs],
    }


@api_view(["GET"])
@permission_classes([IsAuthenticated, is_role(*ADMIN_ROLES, "teacher")])
def inventory_reports_view(request):
    school = _school(request)
    return ok(_build_inventory_report(school))


class InventoryReportsExportView(APIView):
    permission_classes = [IsAuthenticated, is_role(*ADMIN_ROLES)]

    def perform_content_negotiation(self, request, force=False):
        return (JSONRenderer(), "application/json")

    def get(self, request):
        school = _school(request)
        report_kind = (request.GET.get("report") or "stock").strip().lower()
        fmt = (
            request.GET.get("exportFormat")
            or request.GET.get("format")
            or "csv"
        ).strip().lower()
        report = _build_inventory_report(school)

        if report_kind == "allocations":
            headers = ["Item", "SKU", "Assignee Type", "Assigned To", "Department", "Quantity", "Status", "Allocated Date", "Return Date", "Notes"]
            rows = [
                [
                    a["itemName"],
                    a["itemSku"],
                    a["assigneeType"],
                    a["assignedTo"],
                    a["department"],
                    a["quantity"],
                    a["status"],
                    a["allocatedDate"] or "",
                    a["returnDate"] or "",
                    a["notes"],
                ]
                for a in report["allocations"]
            ]
            base_filename = "inventory_asset_allocations"
        elif report_kind == "suppliers":
            suppliers = Supplier.objects.filter(school=school)
            headers = ["Supplier Name", "Contact Person", "Phone", "Email", "GST / PAN", "Category Supplied", "Address", "Status"]
            rows = [
                [
                    s.name,
                    s.contact_person,
                    s.phone,
                    s.email,
                    s.gst_or_pan,
                    s.category_supplied,
                    s.address,
                    "Active" if s.is_active else "Inactive",
                ]
                for s in suppliers
            ]
            base_filename = "inventory_suppliers"
        else:
            headers = ["Item Name", "SKU", "Category", "Supplier", "Location", "Quantity", "Unit", "Min Stock", "Unit Price", "Total Value", "Stock Status"]
            rows = [
                [
                    i["name"],
                    i["sku"],
                    i["categoryName"],
                    i["supplierName"],
                    i["location"],
                    i["quantity"],
                    i["unit"],
                    i["minStockLevel"],
                    i["unitPrice"],
                    i["totalValue"],
                    "LOW STOCK" if i["isLowStock"] else "OK",
                ]
                for i in report["items"]
            ]
            base_filename = "inventory_stock_report"

        if fmt == "xlsx":
            try:
                import openpyxl

                wb = openpyxl.Workbook()
                ws = wb.active
                ws.title = report_kind.capitalize()[:31]
                ws.append(headers)
                for r in rows:
                    ws.append(r)

                out = io.BytesIO()
                wb.save(out)
                out.seek(0)
                resp = HttpResponse(
                    out.getvalue(),
                    content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                )
                resp["Content-Disposition"] = f'attachment; filename="{base_filename}.xlsx"'
                return resp
            except ImportError:
                pass

        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(headers)
        writer.writerows(rows)
        resp = HttpResponse(out.getvalue(), content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{base_filename}.csv"'
        return resp


inventory_reports_export_view = InventoryReportsExportView.as_view()
