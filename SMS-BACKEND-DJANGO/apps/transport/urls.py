from django.urls import re_path
from apps.transport import views, views_tracking

urlpatterns = [
    re_path(r"^transport/fees/(?P<pk>[^/]+)/collect/?$", views_tracking.collect_transport_fee_view),
    re_path(r"^transport/fees/?$", views_tracking.transport_fees_view),
    re_path(r"^transport/sync-fees/?$", views_tracking.sync_transport_fees_view),
    re_path(r"^transport/assignments/(?P<pk>[^/]+)/?$", views_tracking.transport_assignment_detail_view),
    re_path(r"^transport/assignments/?$", views_tracking.transport_assignments_view),
    re_path(r"^transport/vehicles/(?P<pk>[^/]+)/?$", views_tracking.vehicle_detail_view),
    re_path(r"^transport/vehicles/?$", views_tracking.vehicles_view),
    re_path(r"^transport/drivers/(?P<pk>[^/]+)/?$", views_tracking.driver_detail_view),
    re_path(r"^transport/drivers/?$", views_tracking.drivers_view),
    re_path(r"^transport/trips/(?P<pk>[^/]+)/location/?$", views_tracking.trip_location_view),
    re_path(r"^transport/trips/(?P<pk>[^/]+)/?$", views_tracking.trip_detail_view),
    re_path(r"^transport/trips/?$", views_tracking.trips_view),
    re_path(r"^transport/routes/(?P<pk>[^/]+)/?$", views_tracking.route_delete_view),
    re_path(r"^transport/routes/?$", views.TransportListCreateView.as_view()),
    re_path(r"^transport/?$", views.TransportListCreateView.as_view(), name="transport-list-create"),
    re_path(r"^transport/(?P<pk>[^/]+)/assign/?$", views.assign_student_to_route, name="transport-assign"),
    re_path(r"^transport/(?P<pk>[^/]+)/?$", views.update_route, name="transport-update"),
]
