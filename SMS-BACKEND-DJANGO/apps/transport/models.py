from django.db import models
from core.models import BaseModel, SchoolScopedModel


class BusRoute(SchoolScopedModel):
    route_name = models.CharField(max_length=255)
    route_number = models.CharField(max_length=50)
    driver_name = models.CharField(max_length=150, blank=True, default="")
    driver_phone = models.CharField(max_length=50, blank=True, default="")
    vehicle_no = models.CharField(max_length=50, blank=True, default="")
    students = models.ManyToManyField("accounts.StudentProfile", blank=True, related_name="bus_routes")
    is_active = models.BooleanField(default=True)


class BusStop(BaseModel):
    route = models.ForeignKey(BusRoute, on_delete=models.CASCADE, related_name="stops")
    stop_name = models.CharField(max_length=255)
    timing = models.CharField(max_length=50, blank=True, default="")
    fare = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "created_at"]


class Vehicle(SchoolScopedModel):
    plate_number = models.CharField(max_length=50)
    model = models.CharField(max_length=120, blank=True, default="")
    capacity = models.PositiveIntegerField(default=40)
    status = models.CharField(max_length=30, default="active")

    class Meta:
        unique_together = ("school", "plate_number")
        ordering = ["plate_number"]


class Driver(SchoolScopedModel):
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=40, blank=True, default="")
    license_number = models.CharField(max_length=80)
    license_expiry = models.DateField(null=True, blank=True)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="drivers")

    class Meta:
        ordering = ["name"]


class BusTrip(SchoolScopedModel):
    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
    ]
    route = models.ForeignKey(BusRoute, on_delete=models.CASCADE, related_name="trips")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True)
    driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="scheduled")
    current_stop = models.CharField(max_length=150, blank=True, default="")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
