from django.contrib import admin
from django.urls import include, path

from tests.testapp.admin import plain_site

urlpatterns = [
    path("admin/", admin.site.urls),
    path("plain/", plain_site.urls),
    path("i18n/", include("django.conf.urls.i18n")),
]
