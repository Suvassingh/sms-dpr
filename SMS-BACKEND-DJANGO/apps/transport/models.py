from django.db import models
from core.models import BaseModel, SchoolScopedModel


class Vehicle(SchoolScopedModel):
    plate_number = models.CharField(max_length=50)
    vehicle_type = models.CharField(max_length=40, default="bus")
    model = models.CharField(max_length=120, blank=True, default="")
    capacity = models.PositiveIntegerField(default=40)
    fuel_type = models.CharField(max_length=30, blank=True, default="diesel")
    insurance_expiry = models.DateField(null=True, blank=True)
    fitness_expiry = models.DateField(null=True, blank=True)
    gps_device_id = models.CharField(max_length=80, blank=True, default="")
    notes = models.TextField(blank=True, default="")
    status = models.CharField(max_length=30, default="active")

    class Meta:
        unique_together = ("school", "plate_number")
        ordering = ["plate_number"]

    def __str__(self):
        return self.plate_number


class Driver(SchoolScopedModel):
    ROLE_TYPE_CHOICES = [
        ("driver", "Driver"),
        ("attendant", "Attendant"),
    ]
    name = models.CharField(max_length=150)
    role_type = models.CharField(max_length=30, choices=ROLE_TYPE_CHOICES, default="driver")
    phone = models.CharField(max_length=40, blank=True, default="")
    license_number = models.CharField(max_length=80, blank=True, default="")
    license_expiry = models.DateField(null=True, blank=True)
    attendant_name = models.CharField(max_length=150, blank=True, default="")
    attendant_phone = models.CharField(max_length=40, blank=True, default="")
    emergency_contact = models.CharField(max_length=50, blank=True, default="")
    address = models.TextField(blank=True, default="")
    status = models.CharField(max_length=30, default="active")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="drivers")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.role_type})"


class BusRoute(SchoolScopedModel):
    route_name = models.CharField(max_length=255)
    route_number = models.CharField(max_length=50)
    start_point = models.CharField(max_length=150, blank=True, default="")
    end_point = models.CharField(max_length=150, blank=True, default="")
    morning_departure = models.CharField(max_length=30, blank=True, default="")
    afternoon_departure = models.CharField(max_length=30, blank=True, default="")
    monthly_fare = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="routes")
    driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True, related_name="routes")
    driver_name = models.CharField(max_length=150, blank=True, default="")
    driver_phone = models.CharField(max_length=50, blank=True, default="")
    vehicle_no = models.CharField(max_length=50, blank=True, default="")
    students = models.ManyToManyField("accounts.StudentProfile", blank=True, related_name="bus_routes")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.route_name} ({self.route_number})"


class BusStop(BaseModel):
    route = models.ForeignKey(BusRoute, on_delete=models.CASCADE, related_name="stops")
    stop_name = models.CharField(max_length=255)
    timing = models.CharField(max_length=50, blank=True, default="")
    fare = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order", "created_at"]


class TransportAssignment(SchoolScopedModel):
    student = models.ForeignKey(
        "accounts.StudentProfile", on_delete=models.CASCADE, related_name="transport_assignments"
    )
    route = models.ForeignKey(BusRoute, on_delete=models.CASCADE, related_name="assignments")
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.SET_NULL, null=True, blank=True, related_name="assignments"
    )
    pickup_stop = models.CharField(max_length=255, blank=True, default="")
    drop_stop = models.CharField(max_length=255, blank=True, default="")
    monthly_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]


class BusTrip(SchoolScopedModel):
    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("in_progress", "In Progress"),
        ("completed", "Completed"),
    ]
    TRIP_TYPE_CHOICES = [
        ("morning_pickup", "Morning Pickup"),
        ("afternoon_drop", "Afternoon Drop"),
        ("special", "Special Trip"),
    ]
    route = models.ForeignKey(BusRoute, on_delete=models.CASCADE, related_name="trips")
    vehicle = models.ForeignKey(Vehicle, on_delete=models.SET_NULL, null=True, blank=True)
    driver = models.ForeignKey(Driver, on_delete=models.SET_NULL, null=True, blank=True)
    trip_type = models.CharField(max_length=30, choices=TRIP_TYPE_CHOICES, default="morning_pickup")
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="scheduled")
    current_stop = models.CharField(max_length=150, blank=True, default="")
    attendant_name = models.CharField(max_length=150, blank=True, default="")
    eta_minutes = models.PositiveIntegerField(null=True, blank=True)
    speed_kmh = models.DecimalField(max_digits=5, decimal_places=1, null=True, blank=True)
    delay_note = models.CharField(max_length=255, blank=True, default="")
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
