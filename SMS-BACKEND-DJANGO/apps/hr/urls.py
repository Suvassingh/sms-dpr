from django.urls import path

from . import views, views_teacher_portal

urlpatterns = [
    path("hr/me", views_teacher_portal.teacher_hr_me_view),
    path("hr/me/leave", views_teacher_portal.teacher_apply_leave_view),
    path("hr/me/classes", views_teacher_portal.teacher_my_classes_view),
    path("hr/departments", views.departments_view),
    path("hr/departments/<uuid:pk>", views.department_detail_view),
    path("hr/designations", views.designations_view),
    path("hr/designations/<uuid:pk>", views.designation_detail_view),
    path("hr/staff", views.staff_list_view),
    path("hr/staff/<uuid:pk>", views.staff_detail_view),
    path("hr/documents", views.staff_documents_view),
    path("hr/documents/<uuid:pk>", views.staff_document_detail_view),
    path("hr/leave-types", views.leave_types_view),
    path("hr/leave-types/<uuid:pk>", views.leave_type_detail_view),
    path("hr/leaves", views.leave_requests_view),
    path("hr/leaves/<uuid:pk>/approve", views.leave_approve_view),
    path("hr/leaves/<uuid:pk>/reject", views.leave_reject_view),
    path("hr/salaries", views.salary_structures_view),
    path("hr/payroll", views.payroll_runs_view),
    path("hr/payroll/<uuid:pk>/pay", views.payroll_mark_paid_view),
    path("hr/payslips", views.payslips_view),
]
