from django.urls import re_path
from . import views

urlpatterns = [
    re_path(r"^hostel/hostels/(?P<pk>[^/]+)/?$", views.hostel_detail_view),
    re_path(r"^hostel/hostels/?$", views.hostels_view),
    re_path(r"^hostel/rooms/(?P<pk>[^/]+)/?$", views.room_detail_view),
    re_path(r"^hostel/rooms/?$", views.rooms_view),
    re_path(r"^hostel/eligible-students/?$", views.eligible_students_view),
    re_path(r"^hostel/allocations/(?P<pk>[^/]+)/?$", views.allocation_detail_view),
    re_path(r"^hostel/allocations/?$", views.allocations_view),
    re_path(r"^hostel/fees/(?P<pk>[^/]+)/collect/?$", views.collect_hostel_fee_view),
    re_path(r"^hostel/fees/?$", views.hostel_fees_view),
    re_path(r"^hostel/sync-fees/?$", views.sync_hostel_fees_view),
    re_path(r"^hostel/reports/export/?$", views.hostel_reports_export_view),
    re_path(r"^hostel/reports/?$", views.hostel_reports_view),
]
