from django.urls import path

from . import views

app_name = "guide"

urlpatterns = [
    path("", views.guide, name="home"),
    path("clear/", views.clear_conversation, name="clear"),
]
