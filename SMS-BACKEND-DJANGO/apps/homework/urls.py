from django.urls import re_path
from apps.homework import views

urlpatterns = [
    re_path(r"^homework/pending/me/?$", views.get_pending_homework, name="homework-pending-me"),
    re_path(r"^homework/(?P<pk>[^/]+)/submissions/?$", views.list_homework_submissions, name="homework-submissions"),
    re_path(r"^homework/(?P<pk>[^/]+)/submit/?$", views.submit_homework, name="homework-submit"),
    re_path(r"^homework/(?P<pk>[^/]+)/grade/?$", views.grade_homework, name="homework-grade"),
    re_path(r"^homework/(?P<pk>[^/]+)/?$", views.delete_homework, name="homework-delete"),
    re_path(r"^homework/?$", views.HomeworkListCreateView.as_view(), name="homework-list-create"),
]
