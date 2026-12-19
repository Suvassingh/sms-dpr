from django.conf import settings
from django.contrib import admin
from django.http import JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve
from rest_framework.permissions import AllowAny
from rest_framework.schemas import get_schema_view


def health_check(_request):
    return JsonResponse({"success": True, "message": "School Management API Running"})


def serve_media(request, path):
    return serve(request, path, document_root=settings.MEDIA_ROOT)


def route_not_found(_request, *_args, **_kwargs):
    return JsonResponse({"success": False, "message": "Route not found"}, status=404)


urlpatterns = [
    path("", health_check, name="health-check"),
    path("django-admin/", admin.site.urls),
    path("api/", include("apps.accounts.urls")),
    path("api/", include("apps.academics.urls")),
    path("api/", include("apps.attendance.urls")),
    path("api/", include("apps.fees.urls")),
    path("api/", include("apps.exams.urls")),
    path("api/", include("apps.homework.urls")),
    path("api/", include("apps.communication.urls")),
    path("api/", include("apps.library.urls")),
    path("api/", include("apps.transport.urls")),
    path("api/", include("apps.materials.urls")),
    path("api/", include("apps.gamification.urls")),
    path("api/", include("apps.dashboard.urls")),
    path("api/", include("apps.ai.urls")),
    path("api/", include("apps.platform.urls")),
    path("api/", include("apps.hr.urls")),
    path("api/", include("apps.frontoffice.urls")),
    path("api/", include("apps.hostel.urls")),
    path("api/", include("apps.inventory.urls")),
    path("api/schema/", get_schema_view(title="SMS API", version="1.0.0", permission_classes=[AllowAny]), name="openapi-schema"),
]

urlpatterns += [
    re_path(r"^uploads/(?P<path>.*)$", serve_media),
    re_path(r"^.*$", route_not_found),
]
