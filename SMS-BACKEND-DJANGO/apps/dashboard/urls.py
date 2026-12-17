from django.urls import re_path
from apps.dashboard import views

urlpatterns = [
    re_path(r"^dashboard/admin/?$", views.admin_dashboard, name="dashboard-admin"),
    re_path(r"^dashboard/teacher/?$", views.teacher_dashboard, name="dashboard-teacher"),
    re_path(r"^dashboard/student/?$", views.student_dashboard, name="dashboard-student"),
    re_path(r"^dashboard/parent/?$", views.parent_dashboard, name="dashboard-parent"),
    re_path(r"^dashboard/tc/(?P<student_id>[^/]+)/?$", views.generate_tc, name="dashboard-tc"),
    re_path(r"^dashboard/id-card/(?P<student_id>[^/]+)/?$", views.generate_id_card, name="dashboard-id-card"),
    re_path(r"^documents/bonafide/(?P<student_id>[^/]+)/?$", views.generate_bonafide, name="documents-bonafide"),
    re_path(r"^progress/student/me/?$", views.get_student_progress, name="progress-student-me"),
    re_path(r"^progress/student/(?P<student_id>[^/]+)/?$", views.get_student_progress, name="progress-student"),
]
