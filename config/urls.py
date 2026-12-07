from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("assistant/", include("chatbot.urls")),
    path("", include("blog.urls")),
]