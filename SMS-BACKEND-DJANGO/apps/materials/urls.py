from django.urls import re_path
from apps.materials import views

urlpatterns = [
    re_path(r"^study-materials/(?P<pk>[^/]+)/download/?$", views.increment_download, name="materials-download"),
    re_path(r"^study-materials/(?P<pk>[^/]+)/?$", views.delete_material, name="materials-delete"),
    re_path(r"^study-materials/?$", views.StudyMaterialListCreateView.as_view(), name="materials-list-create"),
]
