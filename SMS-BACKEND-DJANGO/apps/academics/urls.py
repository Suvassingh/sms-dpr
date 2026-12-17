from django.urls import re_path
from apps.academics import views, views_phase3

urlpatterns = [
    # Subjects (fixed paths before /<pk>)
    re_path(r"^subjects/my-class/?$", views.get_my_class_subjects, name="subjects-my-class"),
    re_path(r"^subjects/class/(?P<class_id>[^/]+)/?$", views.get_subjects_by_class, name="subjects-by-class"),
    re_path(r"^subjects/assignments/?$", views.get_subject_assignments, name="subjects-assignments"),
    re_path(r"^subjects/assign/?$", views.assign_to_class, name="subjects-assign"),
    re_path(r"^subjects/bulk-assign/?$", views.bulk_assign_subjects, name="subjects-bulk-assign"),
    re_path(r"^subjects/unassign/?$", views.unassign_from_class, name="subjects-unassign"),
    re_path(r"^subjects/?$", views.SubjectListCreateView.as_view(), name="subjects-list-create"),
    re_path(r"^subjects/(?P<pk>[^/]+)/?$", views.SubjectDetailView.as_view(), name="subjects-detail"),
    # Periods
    re_path(r"^periods/?$", views.PeriodListCreateView.as_view(), name="periods-list-create"),
    re_path(r"^periods/(?P<pk>[^/]+)/?$", views.PeriodDetailView.as_view(), name="periods-detail"),
    # Timetable (fixed paths before /<pk>)
    re_path(r"^timetable/class/(?P<class_id>[^/]+)/?$", views.get_class_timetable, name="timetable-class"),
    re_path(r"^timetable/teacher/(?P<teacher_id>[^/]+)/?$", views.get_teacher_timetable, name="timetable-teacher"),
    re_path(r"^timetable/student/(?P<student_id>[^/]+)/?$", views.get_student_timetable, name="timetable-student"),
    re_path(r"^timetable/?$", views.upsert_timetable_entry, name="timetable-upsert"),
    re_path(r"^timetable/(?P<pk>[^/]+)/?$", views.delete_timetable_entry, name="timetable-delete"),
    re_path(r"^classrooms/?$", views_phase3.ClassroomListCreateView.as_view(), name="classrooms-list-create"),
    re_path(r"^lesson-plans/?$", views_phase3.LessonPlanListCreateView.as_view(), name="lesson-plans-list-create"),
    re_path(r"^syllabus/?$", views_phase3.SyllabusListCreateView.as_view(), name="syllabus-list-create"),
]
