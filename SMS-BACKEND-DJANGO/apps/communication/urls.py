from django.urls import re_path
from apps.communication import views, views_chat, views_notifications

urlpatterns = [
    # Notices
    re_path(r"^notices/?$", views.NoticeListCreateView.as_view(), name="notices-list-create"),
    re_path(r"^notices/(?P<pk>[^/]+)/?$", views.NoticeDetailView.as_view(), name="notices-detail"),
    # Events
    re_path(r"^events/upcoming/?$", views.get_upcoming_events, name="events-upcoming"),
    re_path(r"^events/?$", views.EventListCreateView.as_view(), name="events-list-create"),
    re_path(r"^events/(?P<pk>[^/]+)/?$", views.delete_event, name="events-delete"),
    # Chat
    re_path(r"^chat/contacts/?$", views_chat.get_contacts, name="chat-contacts"),
    re_path(r"^chat/conversations/?$", views_chat.ConversationListCreateView.as_view(), name="chat-conversations"),
    re_path(
        r"^chat/conversations/(?P<conversation_id>[^/]+)/messages/?$",
        views_chat.ConversationMessagesView.as_view(),
        name="chat-messages",
    ),
    re_path(r"^chat/unread/?$", views_chat.get_unread_count, name="chat-unread"),
    re_path(r"^chat/messages/(?P<message_id>[^/]+)/?$", views_chat.delete_message, name="chat-message-delete"),
    # Notifications, Providers & Templates
    re_path(r"^notifications/send/?$", views_notifications.send_direct_notification_view, name="notifications-send"),
    re_path(r"^notifications/logs/?$", views_notifications.notification_logs_view, name="notifications-logs"),
    re_path(r"^notifications/broadcast/?$", views_notifications.broadcast_notification_view, name="notifications-broadcast"),
    re_path(r"^notifications/read-all/?$", views_notifications.notifications_read_all_view, name="notifications-read-all"),
    re_path(r"^notifications/(?P<pk>[^/]+)/read/?$", views_notifications.notification_read_view, name="notification-read"),
    re_path(r"^notifications/?$", views_notifications.notifications_view, name="notifications-list-create"),
    re_path(r"^notification-providers/test/?$", views_notifications.test_notification_provider_view, name="notification-providers-test"),
    re_path(r"^notification-providers/?$", views_notifications.notification_providers_view, name="notification-providers"),
    re_path(r"^notification-templates/(?P<pk>[^/]+)/?$", views_notifications.notification_template_detail_view, name="notification-template-detail"),
    re_path(r"^notification-templates/?$", views_notifications.notification_templates_view, name="notification-templates"),
]
