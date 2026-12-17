from django.contrib import admin
from apps.accounts.models import (
    AcademicSession,
    AuditLog,
    ParentProfile,
    School,
    SchoolClass,
    SchoolSettings,
    StudentProfile,
    TeacherPermission,
    TeacherProfile,
    User,
)

admin.site.register(School)
admin.site.register(User)
admin.site.register(SchoolClass)
admin.site.register(TeacherProfile)
admin.site.register(TeacherPermission)
admin.site.register(StudentProfile)
admin.site.register(ParentProfile)
admin.site.register(AcademicSession)
admin.site.register(SchoolSettings)
admin.site.register(AuditLog)
