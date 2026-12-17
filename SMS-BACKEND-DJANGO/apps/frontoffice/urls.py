from django.urls import path

from . import views

urlpatterns = [
    path("frontoffice/visitors", views.visitors_view),
    path("frontoffice/visitors/<uuid:pk>/checkout", views.visitor_checkout_view),
    path("frontoffice/enquiries", views.enquiries_view),
    path("frontoffice/enquiries/<uuid:pk>", views.enquiry_detail_view),
    path("frontoffice/enquiries/<uuid:pk>/convert", views.enquiry_convert_view),
]
