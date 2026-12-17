from django.urls import path
from . import views

urlpatterns = [
    path("hostel/hostels", views.hostels_view),
    path("hostel/rooms", views.rooms_view),
    path("hostel/allocations", views.allocations_view),
    path("hostel/allocations/<uuid:pk>", views.allocation_detail_view),
    path("hostel/sync-fees", views.sync_hostel_fees_view),
    path("hostel/reports", views.hostel_reports_view),
]
