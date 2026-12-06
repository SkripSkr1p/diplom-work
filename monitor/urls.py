from django.contrib import admin
from django.urls import path
from catalog.views import analytics, digest

admin.site.site_header = "Редактор музыкального мониторинга"
urlpatterns = [path("", digest, name="digest"), path("analytics/", analytics, name="analytics"), path("admin/", admin.site.urls)]

