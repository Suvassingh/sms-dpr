from django.urls import re_path
from apps.attendance import views, views_phase3

urlpatterns = [
    re_path(r"^attendance/staff/?$", views_phase3.staff_attendance, name="attendance-staff"),
    re_path(r"^attendance/mark/?$", views.mark_attendance, name="attendance-mark"),
    re_path(r"^attendance/monthly/?$", views.get_monthly_report, name="attendance-monthly"),
    re_path(r"^attendance/today-absentees/?$", views.get_today_absentees, name="attendance-today-absentees"),
    re_path(r"^attendance/student/me/?$", views.get_student_attendance, name="attendance-student-me"),
    re_path(r"^attendance/student/(?P<student_id>[^/]+)/?$", views.get_student_attendance, name="attendance-student"),
    re_path(r"^attendance/bulk/?$", views.bulk_attendance, name="attendance-bulk"),
    re_path(r"^attendance/single/?$", views.single_attendance, name="attendance-single"),
    re_path(r"^attendance/class/(?P<class_id>[^/]+)/?$", views.get_class_attendance, name="attendance-class"),
    re_path(r"^attendance/history/(?P<student_id>[^/]+)/?$", views.get_student_history, name="attendance-history"),
    re_path(r"^attendance/?$", views.get_attendance_by_date, name="attendance-by-date"),
]
