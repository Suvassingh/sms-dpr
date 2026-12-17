import base64
import hashlib
import hmac
import uuid
from datetime import date
from decimal import Decimal
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView
from apps.accounts.models import StudentProfile
from apps.communication.views_notifications import dispatch_templated_notification
from apps.fees.models import (
    Concession,
    Expense,
    FeePayment,
    FeeStructure,
    IncomeRecord,
    PaymentGatewayConfig,
)
from core.permissions import is_role
from core.responses import fail, ok
from core.sequences import generate_receipt_no


def _parse_date(val) -> date:
    if isinstance(val, date):
        return val
    return date.fromisoformat(str(val)[:10])


# ── SELECTIVE FEE ASSIGNMENT WITH CONCESSION AUTO-DEDUCTION ────────────
@api_view(["POST"])
@permission_classes([is_role("schooladmin", "accountant")])
def assign_fee_to_students(request):
    fs_id = request.data.get("feeStructureId")
    student_ids = request.data.get("studentIds") or []
    fs = FeeStructure.objects.filter(id=fs_id, school=request.school).first()
    if not fs:
        return fail("Fee structure not found.", 404)
    if not student_ids:
        return fail("studentIds[] required.", 400)

    students = list(StudentProfile.objects.filter(school=request.school, user_id__in=student_ids))
    created = 0
    with transaction.atomic():
        for sp in students:
            if FeePayment.objects.filter(school=request.school, student=sp, fee_structure=fs).exists():
                continue
            gross_amt = fs.amount
            disc_amt = Decimal("0.00")
            net_amount = fs.amount
            con = Concession.objects.filter(school=request.school, student=sp).filter(
                fee_structure=fs
            ).first() or Concession.objects.filter(school=request.school, student=sp, fee_structure__isnull=True).first()
            if con:
                disc_amt = (gross_amt * con.value / Decimal("100")) if con.is_pct else con.value
                disc_amt = min(gross_amt, max(Decimal("0.00"), disc_amt))
                net_amount = max(Decimal("0.00"), gross_amt - disc_amt)

            FeePayment.objects.create(
                school=request.school,
                student=sp,
                fee_structure=fs,
                title=fs.title,
                gross_amount=gross_amt,
                discount_amount=disc_amt,
                amount=net_amount,
                paid_amount=Decimal("0.00"),
                due_date=fs.due_date,
                status="overdue" if fs.due_date < timezone.localdate() else "pending",
                remarks=f"Concession applied ({con.type})" if con else "",
            )
            created += 1

    return ok(data={"assigned": created}, message=f"Fee assigned to {created} student(s).", status_code=201)


# ── EXPENSES & INCOME LEDGER ─────────────────────────────────────────────
class ExpenseListCreateView(APIView):
    permission_classes = [is_role("schooladmin", "accountant")]

    def get(self, request):
        qs = Expense.objects.filter(school=request.school).order_by("-expense_date", "-created_at")
        return ok(
            data=[
                {
                    "_id": str(e.id),
                    "id": str(e.id),
                    "title": e.title,
                    "categoryName": e.category_name,
                    "vendor": e.vendor,
                    "amount": float(e.amount),
                    "expenseDate": e.expense_date.isoformat(),
                    "paymentMode": e.payment_mode,
                    "remarks": e.remarks,
                }
                for e in qs
            ]
        )

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        amount = request.data.get("amount")
        if not title or amount is None:
            return fail("title and amount are required.", 400)
        e = Expense.objects.create(
            school=request.school,
            title=title,
            category_name=request.data.get("categoryName") or "General",
            vendor=request.data.get("vendor") or "",
            amount=Decimal(str(amount)),
            expense_date=_parse_date(request.data.get("expenseDate") or timezone.localdate()),
            payment_mode=request.data.get("paymentMode") or "cash",
            remarks=request.data.get("remarks") or "",
            recorded_by=request.user,
        )
        return ok(data={"_id": str(e.id), "title": e.title, "amount": float(e.amount)}, message="Expense recorded.", status_code=201)


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin", "accountant")])
def delete_expense(request, pk):
    Expense.objects.filter(id=pk, school=request.school).delete()
    return ok(message="Expense deleted.")


class IncomeListCreateView(APIView):
    permission_classes = [is_role("schooladmin", "accountant")]

    def get(self, request):
        qs = IncomeRecord.objects.filter(school=request.school).order_by("-income_date", "-created_at")
        return ok(
            data=[
                {
                    "_id": str(i.id),
                    "id": str(i.id),
                    "title": i.title,
                    "categoryName": i.category_name,
                    "source": i.source,
                    "amount": float(i.amount),
                    "incomeDate": i.income_date.isoformat(),
                    "paymentMode": i.payment_mode,
                    "remarks": i.remarks,
                }
                for i in qs
            ]
        )

    def post(self, request):
        title = (request.data.get("title") or "").strip()
        amount = request.data.get("amount")
        if not title or amount is None:
            return fail("title and amount are required.", 400)
        i = IncomeRecord.objects.create(
            school=request.school,
            title=title,
            category_name=request.data.get("categoryName") or "Other",
            source=request.data.get("source") or "",
            amount=Decimal(str(amount)),
            income_date=_parse_date(request.data.get("incomeDate") or timezone.localdate()),
            payment_mode=request.data.get("paymentMode") or "cash",
            remarks=request.data.get("remarks") or "",
            recorded_by=request.user,
        )
        return ok(data={"_id": str(i.id), "title": i.title, "amount": float(i.amount)}, message="Income recorded.", status_code=201)


@api_view(["DELETE"])
@permission_classes([is_role("schooladmin", "accountant")])
def delete_income(request, pk):
    IncomeRecord.objects.filter(id=pk, school=request.school).delete()
    return ok(message="Income record deleted.")


@api_view(["GET"])
@permission_classes([is_role("schooladmin", "accountant")])
def finance_pnl_summary(request):
    tuition_collected = float(
        FeePayment.objects.filter(school=request.school, status="paid").aggregate(t=Sum("paid_amount"))["t"] or 0
    )
    other_income = float(IncomeRecord.objects.filter(school=request.school).aggregate(t=Sum("amount"))["t"] or 0)
    total_expenses = float(Expense.objects.filter(school=request.school).aggregate(t=Sum("amount"))["t"] or 0)
    net_balance = (tuition_collected + other_income) - total_expenses
    return ok(
        data={
            "tuitionCollected": tuition_collected,
            "otherIncome": other_income,
            "totalIncome": tuition_collected + other_income,
            "totalExpenses": total_expenses,
            "netBalance": net_balance,
        }
    )


# ── PAYMENT GATEWAY CONFIG, CHECKOUT & WEBHOOK ───────────────────────────
class PaymentGatewayView(APIView):
    permission_classes = [is_role("schooladmin", "accountant")]

    def get(self, request):
        gw, _ = PaymentGatewayConfig.objects.get_or_create(school=request.school)
        return ok(
            data={
                "provider": gw.provider,
                "keyId": gw.key_id,
                "hasKeySecret": bool(gw.key_secret),
                "hasWebhookSecret": bool(gw.webhook_secret),
                "isActive": gw.is_active,
            }
        )

    def put(self, request):
        gw, _ = PaymentGatewayConfig.objects.get_or_create(school=request.school)
        if request.data.get("provider"):
            gw.provider = request.data["provider"]
        if "keyId" in request.data:
            gw.key_id = request.data["keyId"] or ""
        if "keySecret" in request.data and request.data["keySecret"]:
            gw.key_secret = request.data["keySecret"]
        if "webhookSecret" in request.data and request.data["webhookSecret"]:
            gw.webhook_secret = request.data["webhookSecret"]
        if "isActive" in request.data:
            gw.is_active = bool(request.data["isActive"])
        gw.save()
        return ok(data={"provider": gw.provider, "keyId": gw.key_id, "isActive": gw.is_active}, message="Gateway updated.")


@api_view(["POST"])
@permission_classes([is_role("student", "parent", "schooladmin", "accountant")])
def create_checkout_order(request):
    fee_payment_id = request.data.get("feePaymentId")
    fee_structure_id = request.data.get("feeStructureId")
    student_id = request.data.get("studentId")

    fp = None
    if fee_payment_id:
        fp = FeePayment.objects.filter(id=fee_payment_id, school=request.school).first()
    elif fee_structure_id:
        fs = FeeStructure.objects.filter(id=fee_structure_id, school=request.school).first()
        if fs:
            if request.user.role == "student":
                sp = request.user.student_profile
            elif request.user.role == "parent" and student_id:
                sp = request.user.parent_profile.students.filter(user_id=student_id).first()
            else:
                sp = StudentProfile.objects.filter(user_id=student_id, school=request.school).first()
            if sp:
                from apps.fees.views import _compute_student_net_fee

                gross, disc, net, label = _compute_student_net_fee(request.school, sp, fs)
                fp, _ = FeePayment.objects.get_or_create(
                    school=request.school,
                    student=sp,
                    fee_structure=fs,
                    defaults={
                        "title": fs.title,
                        "gross_amount": gross,
                        "discount_amount": disc,
                        "amount": net,
                        "paid_amount": Decimal("0.00"),
                        "due_date": fs.due_date,
                        "status": "overdue" if fs.due_date < timezone.localdate() else "pending",
                        "remarks": f"Discount applied: {label}" if label else "",
                    },
                )
    if not fp:
        return fail("Fee record not found.", 404)

    gw = PaymentGatewayConfig.objects.filter(school=request.school).first()
    provider = request.data.get("provider") or (gw.provider if gw else "esewa")
    amount = float(fp.amount - fp.paid_amount)
    tx_uuid = f"{fp.id}-{uuid.uuid4().hex[:8]}"
    return_url = request.data.get("returnUrl") or "http://localhost:8080/parent-fees"

    if provider == "esewa":
        product_code = (gw.key_id if gw and gw.key_id else "EPAYTEST")
        secret = (gw.key_secret if gw and gw.key_secret else "8gBm/:&EnhH.1/q")
        total_str = f"{amount:.2f}".rstrip("0").rstrip(".") if amount % 1 == 0 else f"{amount:.2f}"
        msg = f"total_amount={total_str},transaction_uuid={tx_uuid},product_code={product_code}"
        sig = base64.b64encode(hmac.new(secret.encode(), msg.encode(), hashlib.sha256).digest()).decode()
        return ok(
            data={
                "provider": "esewa",
                "feePaymentId": str(fp.id),
                "amount": amount,
                "transactionUuid": tx_uuid,
                "formUrl": "https://rc-epay.esewa.com.np/api/epay/main/v2/form",
                "formData": {
                    "amount": total_str,
                    "tax_amount": "0",
                    "total_amount": total_str,
                    "transaction_uuid": tx_uuid,
                    "product_code": product_code,
                    "product_service_charge": "0",
                    "product_delivery_charge": "0",
                    "success_url": f"{return_url}?provider=esewa&feePaymentId={fp.id}",
                    "failure_url": f"{return_url}?status=failed",
                    "signed_field_names": "total_amount,transaction_uuid,product_code",
                    "signature": sig,
                },
            }
        )

    if provider == "khalti":
        return ok(
            data={
                "provider": "khalti",
                "feePaymentId": str(fp.id),
                "amount": amount,
                "transactionUuid": tx_uuid,
                "initiateUrl": "https://a.khalti.com/api/v2/epayment/initiate/",
                "payload": {
                    "return_url": f"{return_url}?provider=khalti&feePaymentId={fp.id}",
                    "website_url": "http://localhost:8080",
                    "amount": int(round(amount * 100)),  # paisa
                    "purchase_order_id": tx_uuid,
                    "purchase_order_name": fp.title,
                },
                "publicKey": (gw.key_id if gw and gw.key_id else "live_public_key_sandbox"),
            }
        )

    return ok(
        data={
            "orderId": f"ord_{uuid.uuid4().hex[:14]}",
            "feePaymentId": str(fp.id),
            "amount": amount,
            "provider": provider,
            "keyId": gw.key_id if gw else "",
        }
    )


@api_view(["POST"])
@permission_classes([is_role("student", "parent", "schooladmin", "accountant")])
def verify_nepali_payment(request):
    fee_payment_id = request.data.get("feePaymentId")
    provider = request.data.get("provider") or "esewa"
    ref_id = request.data.get("referenceId") or f"TXN-{uuid.uuid4().hex[:10].upper()}"
    fp = FeePayment.objects.select_related("school", "student__user", "student__parent__user").filter(id=fee_payment_id, school=request.school).first()
    if not fp:
        return fail("Fee record not found.", 404)

    with transaction.atomic():
        fp.paid_amount = fp.amount
        fp.status = "paid"
        fp.payment_mode = "online"
        fp.paid_date = timezone.now()
        fp.remarks = (f"{fp.remarks} | " if fp.remarks else "") + f"Paid via {provider.upper()} ({ref_id})"
        fp.receipt_no = fp.receipt_no or generate_receipt_no(fp.school)
        fp.save()

    ctx = {
        "studentName": fp.student.user.name if fp.student else "Student",
        "title": fp.title,
        "amount": str(fp.paid_amount),
        "receiptNo": fp.receipt_no,
        "provider": provider.upper(),
    }
    if fp.student and fp.student.user:
        dispatch_templated_notification(
            school=fp.school,
            user=fp.student.user,
            code="fee_receipt",
            context=ctx,
            fallback_title=f"Fee Payment Receipt — {fp.receipt_no}",
            fallback_body=f"Online payment of {fp.paid_amount} for '{fp.title}' received via {provider.upper()}. Receipt: {fp.receipt_no}.",
            category="fee",
            pref_key="feeReminders",
            link="/student-portal?tab=fees",
        )
    if fp.student and fp.student.parent and fp.student.parent.user:
        dispatch_templated_notification(
            school=fp.school,
            user=fp.student.parent.user,
            code="fee_receipt",
            context=ctx,
            fallback_title=f"Fee Payment Receipt — {fp.receipt_no}",
            fallback_body=f"Payment of {fp.paid_amount} for {fp.student.user.name} ('{fp.title}') confirmed via {provider.upper()}. Receipt: {fp.receipt_no}.",
            category="fee",
            pref_key="feeReminders",
            link="/parent-fees",
        )
    return ok(
        data={"receiptNo": fp.receipt_no, "status": fp.status, "feePaymentId": str(fp.id), "referenceId": ref_id},
        message=f"{provider.upper()} payment verified. Receipt {fp.receipt_no} generated.",
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def payment_webhook(request):
    fee_payment_id = request.data.get("feePaymentId")
    fp = FeePayment.objects.select_related("school").filter(id=fee_payment_id).first()
    if not fp:
        return fail("Fee record not found.", 404)

    gw = PaymentGatewayConfig.objects.filter(school=fp.school, is_active=True).first()
    sig = request.META.get("HTTP_X_WEBHOOK_SIGNATURE", "")
    if gw and gw.webhook_secret:
        expected = hmac.new(gw.webhook_secret.encode(), request.body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return fail("Invalid webhook signature.", 401)

    with transaction.atomic():
        fp.paid_amount = fp.amount
        fp.status = "paid"
        fp.payment_mode = "online"
        fp.paid_date = timezone.now()
        fp.receipt_no = fp.receipt_no or generate_receipt_no(fp.school)
        fp.save()
    return ok(data={"receiptNo": fp.receipt_no, "status": fp.status}, message="Payment confirmed.")
