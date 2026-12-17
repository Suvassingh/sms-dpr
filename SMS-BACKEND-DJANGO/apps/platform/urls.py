from django.urls import re_path
from apps.platform import views, views_enterprise

urlpatterns = [
    # Platform Super-Admin
    re_path(r"^platform/dashboard/?$", views.platform_dashboard, name="platform-dashboard"),
    re_path(r"^platform/tenants/(?P<pk>[^/]+)/status/?$", views.update_tenant_status, name="platform-tenant-status"),
    re_path(r"^platform/tenants/(?P<pk>[^/]+)/usage/?$", views.get_tenant_usage, name="platform-tenant-usage"),
    re_path(r"^platform/tenants/(?P<pk>[^/]+)/assign-plan/?$", views.assign_plan_to_tenant, name="platform-tenant-assign-plan"),
    re_path(r"^platform/tenants/(?P<pk>[^/]+)/?$", views.TenantDetailView.as_view(), name="platform-tenant-detail"),
    re_path(r"^platform/tenants/?$", views.TenantListCreateView.as_view(), name="platform-tenants"),
    re_path(r"^platform/registration-requests/?$", views.list_registration_requests, name="platform-registrations"),
    re_path(r"^platform/registration-requests/(?P<pk>[^/]+)/approve/?$", views.approve_registration, name="platform-registration-approve"),
    re_path(r"^platform/registration-requests/(?P<pk>[^/]+)/reject/?$", views.reject_registration, name="platform-registration-reject"),
    re_path(r"^platform/plans/(?P<pk>[^/]+)/?$", views.PlanDetailView.as_view(), name="platform-plan-detail"),
    re_path(r"^platform/plans/?$", views.PlanListCreateView.as_view(), name="platform-plans"),
    re_path(r"^platform/templates/?$", views.TemplateListCreateView.as_view(), name="platform-templates"),
    re_path(r"^platform/announcements/?$", views.AnnouncementListCreateView.as_view(), name="platform-announcements"),
    re_path(r"^platform/tickets/(?P<pk>[^/]+)/?$", views.platform_tickets, name="platform-ticket-detail"),
    re_path(r"^platform/tickets/?$", views.platform_tickets, name="platform-tickets"),
    # Public & School-facing
    re_path(r"^public/templates/?$", views.public_templates, name="public-templates"),
    re_path(r"^public/tenant-by-domain/?$", views.public_tenant_by_domain, name="public-tenant-by-domain"),
    re_path(r"^tenants/apply-template/?$", views.apply_template_to_my_school, name="tenant-apply-template"),
    re_path(r"^platform-announcements/?$", views.school_platform_announcements, name="school-platform-announcements"),
    re_path(r"^support-tickets/?$", views.SchoolSupportTicketView.as_view(), name="school-support-tickets"),
    # Phase 6: Branches, API Keys, Alumni, Data Export
    re_path(r"^admin/branches/(?P<pk>[^/]+)/?$", views_enterprise.branch_detail_view),
    re_path(r"^admin/branches/?$", views_enterprise.branches_view),
    re_path(r"^admin/api-keys/(?P<pk>[^/]+)/?$", views_enterprise.api_key_detail_view),
    re_path(r"^admin/api-keys/?$", views_enterprise.api_keys_view),
    re_path(r"^admin/alumni/?$", views_enterprise.alumni_list_view),
    re_path(r"^admin/export-data/?$", views_enterprise.export_data_zip_view),
    re_path(r"^admin/backup/restore/?$", views_enterprise.tenant_backup_restore_view),
    re_path(r"^admin/backup/?$", views_enterprise.tenant_backup_download_view),
    re_path(r"^reports/export-xlsx/?$", views_enterprise.export_report_xlsx_view),
    re_path(r"^docs/?$", views_enterprise.swagger_docs_view),
]
