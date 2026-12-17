from django.contrib import admin
from apps.platform.models import (
    PlatformAnnouncement,
    SchoolTemplate,
    SubscriptionPlan,
    SupportTicket,
    TenantCustomization,
    TenantSubscription,
)

admin.site.register(SubscriptionPlan)
admin.site.register(TenantSubscription)
admin.site.register(SchoolTemplate)
admin.site.register(TenantCustomization)
admin.site.register(PlatformAnnouncement)
admin.site.register(SupportTicket)
