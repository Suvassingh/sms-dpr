from django.db import models
from core.models import SchoolScopedModel


class Hostel(SchoolScopedModel):
    TYPE_CHOICES = [("boys", "Boys"), ("girls", "Girls"), ("coed", "Co-Ed")]
    name = models.CharField(max_length=120)
    hostel_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default="coed")
    warden_name = models.CharField(max_length=120, blank=True, default="")
    address = models.TextField(blank=True, default="")

    class Meta:
        unique_together = ("school", "name")
        ordering = ["name"]


class HostelRoom(SchoolScopedModel):
    hostel = models.ForeignKey(Hostel, on_delete=models.CASCADE, related_name="rooms")
    room_number = models.CharField(max_length=30)
    capacity = models.PositiveIntegerField(default=2)
    monthly_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    class Meta:
        unique_together = ("hostel", "room_number")
        ordering = ["room_number"]


class RoomAllocation(SchoolScopedModel):
    room = models.ForeignKey(HostelRoom, on_delete=models.CASCADE, related_name="allocations")
    student = models.ForeignKey("accounts.StudentProfile", on_delete=models.CASCADE, related_name="hostel_allocations")
    bed_number = models.CharField(max_length=20, blank=True, default="")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
