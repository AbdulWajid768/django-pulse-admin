from django.contrib import admin
from django.urls import path

from tests.testapp.admin import plain_site

urlpatterns = [
    path("admin/", admin.site.urls),
    path("plain/", plain_site.urls),
]
