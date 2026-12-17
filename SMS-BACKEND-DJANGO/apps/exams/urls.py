from django.urls import re_path
from apps.exams import views_exams, views_phase3, views_scheduled, views_tests

urlpatterns = [
    re_path(r"^exams/types/?$", views_phase3.ExamTypeListCreateView.as_view(), name="exams-types"),
    re_path(r"^exams/grading-scales/?$", views_phase3.GradingScaleListCreateView.as_view(), name="exams-grading-scales"),
    # Exams
    re_path(r"^exams/upcoming/?$", views_exams.get_upcoming_exams, name="exams-upcoming"),
    re_path(r"^exams/marks/?$", views_exams.enter_marks, name="exams-marks"),
    re_path(r"^exams/results/me/?$", views_exams.get_student_results, name="exams-results-me"),
    re_path(r"^exams/results/student/(?P<student_id>[^/]+)/?$", views_exams.get_student_results, name="exams-results-student"),
    re_path(r"^exams/results/class/(?P<exam_id>[^/]+)/?$", views_exams.get_class_results, name="exams-results-class"),
    re_path(r"^exams/report-card/me/?$", views_exams.get_report_card, name="exams-report-card-me"),
    re_path(r"^exams/report-card/(?P<student_id>[^/]+)/?$", views_exams.get_report_card, name="exams-report-card"),
    re_path(r"^exams/class/(?P<class_id>[^/]+)/entry-data/?$", views_exams.get_class_students_for_entry, name="exams-entry-data"),
    re_path(r"^exams/bulk-results/?$", views_exams.save_bulk_results, name="exams-bulk-results"),
    re_path(r"^exams/publish-results/?$", views_exams.publish_results, name="exams-publish-results"),
    re_path(r"^exams/?$", views_exams.ExamListCreateView.as_view(), name="exams-list-create"),
    # Tests
    re_path(r"^tests/?$", views_tests.TestListCreateView.as_view(), name="tests-list-create"),
    re_path(r"^tests/(?P<pk>[^/]+)/?$", views_tests.TestDetailView.as_view(), name="tests-detail"),
    # Scheduled Exams
    re_path(r"^school-exams/(?P<pk>[^/]+)/subjects/?$", views_scheduled.get_exam_subjects, name="school-exams-subjects"),
    re_path(r"^school-exams/?$", views_scheduled.ScheduledExamListCreateView.as_view(), name="school-exams-list-create"),
    re_path(r"^school-exams/(?P<pk>[^/]+)/?$", views_scheduled.ScheduledExamDetailView.as_view(), name="school-exams-detail"),
]
