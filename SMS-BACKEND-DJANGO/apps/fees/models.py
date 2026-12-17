from django.db import models
from core.models import SchoolScopedModel


class FeeStructure(SchoolScopedModel):
    FREQ_CHOICES = [
        ("monthly", "monthly"),
        ("quarterly", "quarterly"),
        ("yearly", "yearly"),
        ("one-time", "one-time"),
    ]
    class_name = models.CharField(max_length=100)
    title = models.CharField(max_length=255)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    due_date = models.DateField()
    frequency = models.CharField(max_length=20, choices=FREQ_CHOICES, default="monthly")
    description = models.TextField(blank=True, default="")
    academic_year = models.CharField(max_length=40, blank=True, default="")
    student_category = models.ForeignKey(
        "accounts.StudentCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="fee_structures"
    )
    is_active = models.BooleanField(default=True)


class FeePayment(SchoolScopedModel):
    STATUS_CHOICES = [
        ("paid", "paid"),
        ("pending", "pending"),
        ("partial", "partial"),
        ("overdue", "overdue"),
    ]
    MODE_CHOICES = [
        ("cash", "cash"),
        ("online", "online"),
        ("cheque", "cheque"),
        ("dd", "dd"),
    ]
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="fee_payments")
    fee_structure = models.ForeignKey(
        FeeStructure, null=True, blank=True, on_delete=models.SET_NULL, related_name="payments"
    )
    title = models.CharField(max_length=255)
    gross_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    paid_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    due_date = models.DateField(null=True, blank=True)
    paid_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    payment_mode = models.CharField(max_length=20, choices=MODE_CHOICES, default="cash")
    receipt_no = models.CharField(max_length=80, unique=True, null=True, blank=True)
    remarks = models.TextField(blank=True, default="")
    collected_by = models.ForeignKey(
        "accounts.TeacherProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="collected_fees"
    )


class Concession(SchoolScopedModel):
    TYPE_CHOICES = [
        ("Sibling", "Sibling"),
        ("Merit", "Merit"),
        ("Scholarship", "Scholarship"),
        ("Referral", "Referral"),
        ("SC/ST", "SC/ST"),
        ("Staff Ward", "Staff Ward"),
        ("Custom", "Custom"),
    ]
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="concessions")
    fee_structure = models.ForeignKey(
        FeeStructure, null=True, blank=True, on_delete=models.SET_NULL, related_name="concessions"
    )
    type = models.CharField(max_length=40, choices=TYPE_CHOICES, default="Custom")
    value = models.DecimalField(max_digits=12, decimal_places=2)
    is_pct = models.BooleanField(default=True)
    referral_code = models.CharField(max_length=64, blank=True, default="")
    description = models.TextField(blank=True, default="")


class ExpenseCategory(SchoolScopedModel):
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="uniq_school_expense_cat")]


class Expense(SchoolScopedModel):
    category = models.ForeignKey(ExpenseCategory, null=True, blank=True, on_delete=models.SET_NULL)
    category_name = models.CharField(max_length=100, blank=True, default="General")
    title = models.CharField(max_length=255)
    vendor = models.CharField(max_length=255, blank=True, default="")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    expense_date = models.DateField()
    payment_mode = models.CharField(max_length=30, default="cash")
    remarks = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)


class IncomeCategory(SchoolScopedModel):
    name = models.CharField(max_length=100)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["school", "name"], name="uniq_school_income_cat")]


class IncomeRecord(SchoolScopedModel):
    category = models.ForeignKey(IncomeCategory, null=True, blank=True, on_delete=models.SET_NULL)
    category_name = models.CharField(max_length=100, blank=True, default="Other")
    title = models.CharField(max_length=255)
    source = models.CharField(max_length=255, blank=True, default="")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    income_date = models.DateField()
    payment_mode = models.CharField(max_length=30, default="cash")
    remarks = models.TextField(blank=True, default="")
    recorded_by = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.SET_NULL)


class PaymentGatewayConfig(SchoolScopedModel):
    provider = models.CharField(max_length=30, default="razorpay")  # razorpay, stripe
    key_id = models.CharField(max_length=255, blank=True, default="")
    key_secret = models.CharField(max_length=255, blank=True, default="")
    webhook_secret = models.CharField(max_length=255, blank=True, default="")
    is_active = models.BooleanField(default=False)
