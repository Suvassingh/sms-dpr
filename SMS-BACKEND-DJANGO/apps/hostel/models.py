from django.db import models
from core.models import SchoolScopedModel


class Hostel(SchoolScopedModel):
    TYPE_CHOICES = [("boys", "Boys"), ("girls", "Girls"), ("coed", "Co-Ed")]
    name = models.CharField(max_length=120)
    hostel_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="coed")
    warden_name = models.CharField(max_length=120, blank=True, default="")
    warden_phone = models.CharField(max_length=40, blank=True, default="")
    address = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]

    def __str__(self):
        return self.name


class HostelRoom(SchoolScopedModel):
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE, related_name="rooms")
    room_number = models.CharField(max_length=30)
    floor = models.CharField(max_length=30, blank=True, default="Ground")
    room_type = models.CharField(max_length=30, default="standard")
    capacity = models.PositiveIntegerField(default=2)
    monthly_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=20, default="available")

    class Meta:
        unique_together = ("hostel", "room_number")
        ordering = ["room_number"]

    def __str__(self):
        return f"{self.hostel.name} - {self.room_number}"


class RoomAllocation(SchoolScopedModel):
    room = models.ForeignKey(HostelRoom, on_delete=models.CASCADE, related_name="allocations")
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="hostel_allocations")
    bed_number = models.CharField(max_length=20, blank=True, default="")
    allocated_date = models.DateField(null=True, blank=True)
    vacated_date = models.DateField(null=True, blank=True)
    monthly_fee_override = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    notes = models.TextField(blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
