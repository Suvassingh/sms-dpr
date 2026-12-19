import calendar
from datetime import date
from decimal import Decimal
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile
from apps.fees.models import Concession, FeePayment, FeeStructure
from core.branch_access import can_access_record_branch, filter_queryset_by_branch
from core.permissions import has_teacher_perm, is_role
from core.responses import fail, ok
from core.sequences import generate_receipt_no


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


def _compute_student_net_fee(school, student: StudentProfile, fs: FeeStructure):
    gross = fs.amount
    con = (
        Concession.objects.filter(school=school, student=student, fee_structure=fs).first()
        or Concession.objects.filter(school=school, student=student, fee_structure__isnull=True).first()
    )
    if not con:
        return gross, Decimal("0.00"), gross, ""
    discount = (gross * con.value / Decimal("100")) if con.is_pct else con.value
    discount = min(gross, max(Decimal("0.00"), discount))
    net = max(Decimal("0.00"), gross - discount)
    label = f"{con.type}" + (f" [Ref: {con.referral_code}]" if con.referral_code else "")
    return gross, discount, net, label


def _recalculate_unpaid_fees_for_student(school, student: StudentProfile):
    unpaid = FeePayment.objects.filter(
        school=school, student=student, status__in=["pending", "overdue"], paid_amount=0, fee_structure__isnull=False
    ).select_related("fee_structure")
    for fp in unpaid:
        gross, disc, net, label = _compute_student_net_fee(school, student, fp.fee_structure)
        fp.gross_amount = gross
        fp.discount_amount = disc
        fp.amount = net
        if label:
            fp.remarks = f"Discount applied: {label}"
        fp.save(update_fields=["gross_amount", "discount_amount", "amount", "remarks"])


def _serialize_structure(fs: FeeStructure) -> dict:
    return {
        "_id": str(fs.id),
        "id": str(fs.id),
        "school": str(fs.school_id),
        "class": fs.class_name,
        "title": fs.title,
        "amount": float(fs.amount),
        "dueDate": fs.due_date.isoformat(),
        "frequency": fs.frequency,
        "description": fs.description,
        "academicYear": fs.academic_year,
        "studentCategoryId": str(fs.student_category_id) if fs.student_category_id else None,
        "isActive": fs.is_active,
        "createdAt": fs.created_at.isoformat() if fs.created_at else None,
        "updatedAt": fs.updated_at.isoformat() if fs.updated_at else None,
    }


def _serialize_payment(fp: FeePayment) -> dict:
    student_val = None
    if fp.student:
        student_val = {
            "_id": str(fp.student.user_id),
            "id": str(fp.student.user_id),
            "name": fp.student.user.name,
            "studentId": fp.student.student_id,
            "class": fp.student.class_name,
            "section": fp.student.section,
            "rollNumber": fp.student.roll_number,
        }
    fs_val = None
    if fp.fee_structure:
        fs_val = {
            "_id": str(fp.fee_structure.id),
            "id": str(fp.fee_structure.id),
            "title": fp.fee_structure.title,
            "class": fp.fee_structure.class_name,
            "amount": float(fp.fee_structure.amount),
            "frequency": fp.fee_structure.frequency,
        }
    cb_val = None
    if fp.collected_by:
        cb_val = {
            "_id": str(fp.collected_by.user_id),
            "name": fp.collected_by.user.name,
            "teacherId": fp.collected_by.teacher_id,
        }
    return {
        "_id": str(fp.id),
        "id": str(fp.id),
        "school": str(fp.school_id),
        "student": student_val,
        "feeStructure": fs_val,
        "title": fp.title,
        "grossAmount": float(fp.gross_amount or fp.amount),
        "discountAmount": float(fp.discount_amount or 0),
        "amount": float(fp.amount),
        "paidAmount": float(fp.paid_amount),
        "dueDate": fp.due_date.isoformat() if fp.due_date else None,
        "paidDate": fp.paid_date.isoformat() if fp.paid_date else None,
        "status": fp.status,
        "paymentMode": fp.payment_mode,
        "receiptNo": fp.receipt_no,
        "remarks": fp.remarks,
        "collectedBy": cb_val,
        "createdAt": fp.created_at.isoformat() if fp.created_at else None,
        "updatedAt": fp.updated_at.isoformat() if fp.updated_at else None,
    }


def _serialize_concession(con: Concession) -> dict:
    return {
        "_id": str(con.id),
        "id": str(con.id),
        "school": str(con.school_id),
        "student": {
            "_id": str(con.student.user_id),
            "name": con.student.user.name,
            "studentId": con.student.student_id,
            "class": con.student.class_name,
            "section": con.student.section,
            "rollNumber": con.student.roll_number,
        },
        "feeStructure": (
            {
                "_id": str(con.fee_structure.id),
                "title": con.fee_structure.title,
                "class": con.fee_structure.class_name,
                "amount": float(con.fee_structure.amount),
            }
            if con.fee_structure
            else None
        ),
        "type": con.type,
        "value": float(con.value),
        "isPct": con.is_pct,
        "referralCode": con.referral_code,
        "description": con.description,
        "createdAt": con.created_at.isoformat() if con.created_at else None,
    }


# ── FEE STRUCTURES ───────────────────────────────────────────────────────
class FeeStructureListCreateView(APIView):
    def get_permissions(self):
        if self.request.method == "GET":
            return [is_role("schooladmin", "accountant", "teacher")()]
        return [is_role("schooladmin", "accountant")()]

    def get(self, request):
        qs = FeeStructure.objects.filter(school=request.school, is_active=True).order_by("class_name", "-created_at")
        cls = request.query_params.get("class")
        if cls:
            qs = qs.filter(class_name=cls)
        return ok(data=[_serialize_structure(fs) for fs in qs])

    def post(self, request):
        cls = (request.data.get("class") or "").strip()
        title = (request.data.get("title") or "").strip()
        amount = request.data.get("amount")
        if not cls or not title or amount is None:
            return fail("Class, title and amount are required.", 400)

        raw_due = request.data.get("dueDate")
        if raw_due:
            due_date = _parse_date(raw_due)
        else:
            today = timezone.localdate()
            last_day = calendar.monthrange(today.year, today.month)[1]
            due_date = date(today.year, today.month, last_day)

        cat_id = request.data.get("studentCategoryId") or None
        with transaction.atomic():
            fs = FeeStructure.objects.create(
                school=request.school,
                class_name=cls,
                title=title,
                amount=Decimal(str(amount)),
                due_date=due_date,
                frequency=request.data.get("frequency") or "monthly",
                description=request.data.get("description") or "",
                academic_year=request.data.get("academicYear") or "",
                student_category_id=cat_id,
            )
            stu_qs = StudentProfile.objects.filter(school=request.school, class_name=cls, user__is_active=True)
            if cat_id:
                stu_qs = stu_qs.filter(category_id=cat_id)
            students = list(stu_qs)
            status_val = "overdue" if due_date < timezone.localdate() else "pending"
            to_create = []
            for s in students:
                gross, disc, net, label = _compute_student_net_fee(request.school, s, fs)
                to_create.append(
                    FeePayment(
                        school=request.school,
                        student=s,
                        fee_structure=fs,
                        title=title,
                        gross_amount=gross,
                        discount_amount=disc,
                        amount=net,
                        paid_amount=Decimal("0"),
                        due_date=due_date,
                        status=status_val,
                        payment_mode="cash",
                        remarks=f"Discount applied: {label}" if label else "",
                    )
                )
            FeePayment.objects.bulk_create(to_create)
        return ok(
            data=_serialize_structure(fs),
            message=f"Fee structure created and assigned to {len(students)} student(s).",
            status_code=201,
        )


class FeeStructureDetailView(APIView):
    permission_classes = [is_role("schooladmin", "accountant")]

    def put(self, request, pk):
        fs = FeeStructure.objects.filter(id=pk, school=request.school).first()
        if not fs:
            return fail("Fee structure not found.", 404)
        for body_key, field in [
            ("title", "title"),
            ("frequency", "frequency"),
            ("description", "description"),
            ("academicYear", "academic_year"),
            ("isActive", "is_active"),
        ]:
            if body_key in request.data and request.data[body_key] is not None:
                setattr(fs, field, request.data[body_key])
        if "amount" in request.data and request.data["amount"] is not None:
            fs.amount = Decimal(str(request.data["amount"]))
        if "dueDate" in request.data and request.data["dueDate"] is not None:
            fs.due_date = _parse_date(request.data["dueDate"])
        fs.save()
        return ok(data=_serialize_structure(fs), message="Fee structure updated.")

    def delete(self, request, pk):
        fs = FeeStructure.objects.filter(id=pk, school=request.school).first()
        if not fs:
            return fail("Fee structure not found.", 404)
        fs.delete()
        return ok(message="Fee structure deleted.")


# ── FEE COLLECTION & QUERIES ─────────────────────────────────────────────
@api_view(["POST"])
@permission_classes([is_role("schooladmin", "accountant", "teacher"), has_teacher_perm("canManageFees")])
def collect_fee(request):
    student_id = request.data.get("student")
    title = (request.data.get("title") or "").strip()
    amount = request.data.get("amount")
    if not student_id or not title or amount is None:
        return fail("student, title and amount are required.", 400)

    sp = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
    if not sp:
        return fail("Student not found.", 404)
    if not can_access_record_branch(request, sp.branch_id):
        return fail("Access denied: Student belongs to another branch.", 403)

    paid = Decimal(str(request.data.get("paidAmount") or 0))
    total = Decimal(str(amount))
    status_val = "paid" if paid >= total else ("partial" if paid > 0 else "pending")
    due_date = _parse_date(request.data["dueDate"]) if request.data.get("dueDate") else timezone.localdate()

    with transaction.atomic():
        fp = FeePayment.objects.create(
            school=request.school,
            student=sp,
            fee_structure_id=request.data.get("feeStructure") or None,
            title=title,
            amount=total,
            paid_amount=paid,
            due_date=due_date,
            status=status_val,
            payment_mode=request.data.get("paymentMode") or "cash",
            remarks=request.data.get("remarks") or "",
            paid_date=timezone.now() if status_val == "paid" else None,
            receipt_no=generate_receipt_no(request.school) if status_val == "paid" else None,
            collected_by=request.user.teacher_profile if request.user.role == "teacher" else None,
        )
        if status_val == "paid":
            StudentProfile.objects.filter(pk=sp.pk).update(points=F("points") + 5)

    fp = FeePayment.objects.select_related("student__user", "fee_structure", "collected_by__user").get(pk=fp.pk)
    return ok(data=_serialize_payment(fp), message="Fee recorded.", status_code=201)


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "accountant", "teacher", "parent", "student")])
def get_student_fees(request, student_id=None):
    target_id = student_id or str(request.user.id)
    stu = StudentProfile.objects.filter(user_id=target_id).select_related("school").first()
    if not stu:
        return fail("Student not found.", 404)
    if request.user.role in ("accountant", "teacher", "receptionist"):
        if not can_access_record_branch(request, stu.branch_id):
            return fail("Access denied: Student belongs to another branch.", 403)

    payments = list(
        FeePayment.objects.filter(student=stu)
        .select_related("student__user", "fee_structure", "collected_by__user")
        .order_by("-created_at")
    )
    all_fees = [_serialize_payment(p) for p in payments]

    linked_fs_ids = {str(p.fee_structure_id) for p in payments if p.fee_structure_id}
    structures = FeeStructure.objects.filter(school=stu.school, class_name=stu.class_name, is_active=True)
    today = timezone.localdate()
    for fs in structures:
        if str(fs.id) in linked_fs_ids:
            continue
        all_fees.append(
            {
                "_id": str(fs.id),
                "id": str(fs.id),
                "student": str(stu.user_id),
                "feeStructure": _serialize_structure(fs),
                "title": fs.title,
                "amount": float(fs.amount),
                "paidAmount": 0,
                "dueDate": fs.due_date.isoformat(),
                "status": "overdue" if fs.due_date < today else "pending",
                "paymentMode": "cash",
                "receiptNo": None,
                "remarks": "",
                "collectedBy": None,
                "isVirtual": True,
            }
        )

    paid = sum(f["paidAmount"] for f in all_fees if f["status"] == "paid")
    pending = sum(f["amount"] - f["paidAmount"] for f in all_fees if f["status"] != "paid")
    return ok(data={"fees": all_fees, "summary": {"paid": paid, "pending": pending, "total": paid + pending}})


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "accountant", "teacher")])
def get_all_fees(request):
    qs = (
        FeePayment.objects.filter(school=request.school)
        .select_related("student__user", "fee_structure", "collected_by__user")
        .order_by("-created_at")
    )
    qs = filter_queryset_by_branch(qs, request, "student__branch_id")
    status_q = request.query_params.get("status")
    cls_q = request.query_params.get("class")
    student_q = request.query_params.get("studentId")
    if status_q:
        qs = qs.filter(status=status_q)
    if student_q:
        qs = qs.filter(student__user_id=student_q)
    if cls_q:
        qs = qs.filter(student__class_name=cls_q)

    items = [_serialize_payment(f) for f in qs]
    total_collected = sum(f["paidAmount"] for f in items if f["status"] == "paid")
    total_pending = sum(f["amount"] - f["paidAmount"] for f in items if f["status"] != "paid")
    return ok(data=items, summary={"totalCollected": total_collected, "totalPending": total_pending})


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "accountant", "teacher")])
def get_pending_fees(request):
    qs = (
        FeePayment.objects.filter(school=request.school, status__in=["pending", "partial", "overdue"])
        .select_related("student__user", "fee_structure", "collected_by__user")
        .order_by("due_date")
    )
    qs = filter_queryset_by_branch(qs, request, "student__branch_id")
    items = [_serialize_payment(f) for f in qs]
    return ok(data=items, count=len(items))


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "accountant")])
def get_fee_analytics(request):
    year = int(request.query_params.get("year") or timezone.localdate().year)
    fees = FeePayment.objects.filter(school=request.school, created_at__year=year)
    fees = filter_queryset_by_branch(fees, request, "student__branch_id")
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    data = [{"month": m, "collected": 0.0, "pending": 0.0} for m in months]
    total_collected = 0.0
    total_pending = 0.0

    for f in fees:
        idx = f.created_at.month - 1
        if f.status == "paid":
            val = float(f.paid_amount)
            data[idx]["collected"] += val
            total_collected += val
        else:
            val = float(f.amount - f.paid_amount)
            data[idx]["pending"] += val
            total_pending += val

    return ok(data=data, summary={"totalCollected": total_collected, "totalPending": total_pending, "year": year})


class FeePaymentDetailView(APIView):
    def get_permissions(self):
        if self.request.method == "DELETE":
            return [is_role("schooladmin", "accountant")()]
        return [is_role("schooladmin", "accountant", "teacher")()]

    def put(self, request, pk):
        fp = FeePayment.objects.filter(id=pk, school=request.school).first()
        if not fp:
            return fail("Fee record not found.", 404)
        status_val = request.data.get("status")
        if status_val:
            fp.status = status_val
            fp.paid_date = timezone.now() if status_val == "paid" else None
            if status_val == "paid" and not fp.receipt_no:
                fp.receipt_no = generate_receipt_no(request.school)
        if "paidAmount" in request.data and request.data["paidAmount"] is not None:
            fp.paid_amount = Decimal(str(request.data["paidAmount"]))
        if "paymentMode" in request.data and request.data["paymentMode"] is not None:
            fp.payment_mode = request.data["paymentMode"]
        if "remarks" in request.data and request.data["remarks"] is not None:
            fp.remarks = request.data["remarks"]
        fp.save()
        if fp.status == "paid":
            StudentProfile.objects.filter(pk=fp.student_id).update(points=F("points") + 5)
        fp = FeePayment.objects.select_related("student__user", "fee_structure", "collected_by__user").get(pk=fp.pk)
        return ok(data=_serialize_payment(fp), message="Fee updated.")

    def delete(self, request, pk):
        fp = FeePayment.objects.filter(id=pk, school=request.school).first()
        if not fp:
            return fail("Fee record not found.", 404)
        fp.delete()
        return ok(message="Payment record deleted.")


def _handle_self_or_parent_pay(request, student_profile: StudentProfile):
    paid_raw = request.data.get("paidAmount")
    if not paid_raw or Decimal(str(paid_raw)) <= 0:
        return fail("Valid payment amount is required.", 400)

    paid = Decimal(str(paid_raw))
    fee_payment_id = request.data.get("feePaymentId")
    fee_structure_id = request.data.get("feeStructureId")
    payment_mode = request.data.get("paymentMode") or "online"
    tx_id = request.data.get("transactionId")
    remarks_extra = request.data.get("remarks")
    combined_remarks = " | ".join([x for x in [tx_id, remarks_extra] if x])

    with transaction.atomic():
        if fee_payment_id:
            fp = FeePayment.objects.filter(id=fee_payment_id, student=student_profile).first()
            if not fp:
                return fail("Fee record not found.", 404)
            new_paid = min(fp.paid_amount + paid, fp.amount)
            new_status = "paid" if new_paid >= fp.amount else "partial"
            fp.paid_amount = new_paid
            fp.status = new_status
            fp.payment_mode = payment_mode
            if combined_remarks:
                fp.remarks = combined_remarks
            if new_status == "paid":
                fp.paid_date = timezone.now()
                fp.receipt_no = fp.receipt_no or generate_receipt_no(student_profile.school)
            fp.save()
        elif fee_structure_id:
            fs = FeeStructure.objects.filter(id=fee_structure_id, school=student_profile.school).first()
            if not fs:
                return fail("Fee structure not found.", 404)
            total = fs.amount
            new_status = "paid" if paid >= total else ("partial" if paid > 0 else "pending")
            fp = FeePayment.objects.create(
                school=student_profile.school,
                student=student_profile,
                fee_structure=fs,
                title=fs.title,
                amount=total,
                paid_amount=min(paid, total),
                due_date=fs.due_date,
                status=new_status,
                payment_mode=payment_mode,
                remarks=combined_remarks,
                receipt_no=generate_receipt_no(student_profile.school) if new_status == "paid" else None,
                paid_date=timezone.now() if new_status == "paid" else None,
            )
        else:
            return fail("Either feePaymentId or feeStructureId is required.", 400)

        if fp.status == "paid":
            StudentProfile.objects.filter(pk=student_profile.pk).update(points=F("points") + 5)

    fp = FeePayment.objects.select_related("student__user", "fee_structure", "collected_by__user").get(pk=fp.pk)
    return ok(data=_serialize_payment(fp), message="Payment submitted successfully.")


@api_view(["POST"])
@permission_classes([is_role("student")])
def student_self_pay(request):
    return _handle_self_or_parent_pay(request, request.user.student_profile)


@api_view(["POST"])
@permission_classes([is_role("parent")])
def parent_pay_fee(request, student_id):
    parent = request.user.parent_profile
    sp = parent.students.select_related("school").filter(user_id=student_id).first()
    if not sp:
        return fail("This student is not linked to your account.", 403)
    return _handle_self_or_parent_pay(request, sp)


# ── CONCESSIONS ──────────────────────────────────────────────────────────
class ConcessionListCreateView(APIView):
    permission_classes = [is_role("schooladmin", "accountant")]

    def get(self, request):
        qs = (
            Concession.objects.filter(school=request.school)
            .select_related("student__user", "fee_structure")
            .order_by("-created_at")
        )
        return ok(data=[_serialize_concession(c) for c in qs])

    def post(self, request):
        student_id = request.data.get("student")
        value = request.data.get("value")
        if not student_id or value is None:
            return fail("student and value are required.", 400)
        sp = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
        if not sp:
            return fail("Student not found.", 404)
        con = Concession.objects.create(
            school=request.school,
            student=sp,
            fee_structure_id=request.data.get("feeStructure") or None,
            type=request.data.get("type") or "Custom",
            value=Decimal(str(value)),
            is_pct=request.data.get("isPct", True) is not False,
            referral_code=(request.data.get("referralCode") or "").strip(),
            description=request.data.get("description") or "",
        )
        _recalculate_unpaid_fees_for_student(request.school, sp)
        con = Concession.objects.select_related("student__user", "fee_structure").get(pk=con.pk)
        return ok(data=_serialize_concession(con), message="Concession added and applied to unpaid fees.", status_code=201)


class ConcessionDetailView(APIView):
    permission_classes = [is_role("schooladmin", "accountant")]

    def put(self, request, pk):
        con = Concession.objects.filter(id=pk, school=request.school).first()
        if not con:
            return fail("Concession not found.", 404)
        if "type" in request.data and request.data["type"] is not None:
            con.type = request.data["type"]
        if "value" in request.data and request.data["value"] is not None:
            con.value = Decimal(str(request.data["value"]))
        if "isPct" in request.data and request.data["isPct"] is not None:
            con.is_pct = bool(request.data["isPct"])
        if "referralCode" in request.data and request.data["referralCode"] is not None:
            con.referral_code = str(request.data["referralCode"]).strip()
        if "description" in request.data and request.data["description"] is not None:
            con.description = request.data["description"]
        if "feeStructure" in request.data:
            con.fee_structure_id = request.data["feeStructure"] or None
        con.save()
        _recalculate_unpaid_fees_for_student(request.school, con.student)
        con = Concession.objects.select_related("student__user", "fee_structure").get(pk=con.pk)
        return ok(data=_serialize_concession(con), message="Concession updated.")

    def delete(self, request, pk):
        con = Concession.objects.select_related("student").filter(id=pk, school=request.school).first()
        if not con:
            return fail("Concession not found.", 404)
        stu = con.student
        con.delete()
        _recalculate_unpaid_fees_for_student(request.school, stu)
        return ok(message="Concession deleted.")
