from django.urls import path

from . import views

app_name = "chatbot"

urlpatterns = [
    path("", views.assistant_home, name="assistant_home"),
    path("general/", views.general_chat, name="general_chat"),
    path("general/send/", views.general_send, name="general_send"),
    path("placement/", views.placement_chat, name="placement_chat"),
    path("placement/send/", views.placement_send, name="placement_send"),
]
