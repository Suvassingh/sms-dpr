from django.conf import settings
from django.db import models

from core.models import SchoolScopedModel


class Department(SchoolScopedModel):
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=32, blank=True, default="")
    description = models.TextField(blank=True, default="")

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class Designation(SchoolScopedModel):
    name = models.CharField(max_length=120)
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="designations"
    )

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class StaffProfile(SchoolScopedModel):
    STAFF_TYPE_CHOICES = [
        ("teaching", "Teaching"),
        ("non_teaching", "Non-Teaching"),
        ("admin", "Administration"),
    ]
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="staff_profile"
    )
    employee_code = models.CharField(max_length=50)
    full_name = models.CharField(max_length=150)
    email = models.EmailField(blank=True, default="")
    phone = models.CharField(max_length=30, blank=True, default="")
    staff_type = models.CharField(max_length=20, choices=STAFF_TYPE_CHOICES, default="teaching")
    department = models.ForeignKey(
        Department, on_delete=models.SET_NULL, null=True, blank=True, related_name="staff_members"
    )
    designation = models.ForeignKey(
        Designation, on_delete=models.SET_NULL, null=True, blank=True, related_name="staff_members"
    )
    joining_date = models.DateField(null=True, blank=True)
    qualification = models.CharField(max_length=200, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school", "employee_code")
        ordering = ["full_name"]

    def __str__(self):
        return f"{self.employee_code} - {self.full_name}"


class StaffDocument(SchoolScopedModel):
    staff = models.ForeignKey(StaffProfile, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=150)
    document_type = models.CharField(max_length=60, default="certificate")
    file = models.FileField(upload_to="staff-docs/", null=True, blank=True)
    file_url = models.CharField(max_length=500, blank=True, default="")
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]


class LeaveType(SchoolScopedModel):
    name = models.CharField(max_length=80)
    annual_quota = models.PositiveIntegerField(default=12)
    is_paid = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class LeaveBalance(SchoolScopedModel):
    staff = models.ForeignKey(StaffProfile, on_delete=models.CASCADE, related_name="leave_balances")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE, related_name="balances")
    year = models.PositiveIntegerField()
    total_days = models.DecimalField(max_digits=5, decimal_places=1, default=12)
    used_days = models.DecimalField(max_digits=5, decimal_places=1, default=0)

    class Meta:
        unique_together = ("staff", "leave_type", "year")


class LeaveRequest(SchoolScopedModel):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]
    staff = models.ForeignKey(StaffProfile, on_delete=models.CASCADE, related_name="leave_requests")
    leave_type = models.ForeignKey(LeaveType, on_delete=models.CASCADE, related_name="requests")
    start_date = models.DateField()
    end_date = models.DateField()
    days = models.DecimalField(max_digits=5, decimal_places=1, default=1)
    reason = models.TextField(blank=True, default="")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="reviewed_leaves"
    )
    review_note = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]


class SalaryStructure(SchoolScopedModel):
    staff = models.OneToOneField(StaffProfile, on_delete=models.CASCADE, related_name="salary_structure")
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    allowances = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    bank_name = models.CharField(max_length=120, blank=True, default="")
    bank_account = models.CharField(max_length=80, blank=True, default="")

    @property
    def net_salary(self):
        return (self.basic_salary or 0) + (self.allowances or 0) - (self.deductions or 0)


class PayrollRun(SchoolScopedModel):
    STATUS_CHOICES = [
        ("draft", "Draft"),
        ("finalized", "Finalized"),
        ("paid", "Paid"),
    ]
    month = models.PositiveIntegerField()
    year = models.PositiveIntegerField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="draft")
    total_net = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    processed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="payroll_runs"
    )

    class Meta:
        unique_together = ("school", "month", "year")
        ordering = ["-year", "-month"]


class Payslip(SchoolScopedModel):
    STATUS_CHOICES = [
        ("generated", "Generated"),
        ("paid", "Paid"),
    ]
    payroll_run = models.ForeignKey(PayrollRun, on_delete=models.CASCADE, related_name="payslips")
    staff = models.ForeignKey(StaffProfile, on_delete=models.CASCADE, related_name="payslips")
    basic_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    allowances = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deductions = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    net_salary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="generated")

    class Meta:
        unique_together = ("payroll_run", "staff")
        ordering = ["staff__full_name"]
