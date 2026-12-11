from django.urls import path

from . import views

app_name = "guide"

urlpatterns = [
    path("", views.guide, name="home"),
    path("glossary/", views.glossary, name="glossary"),
    path("clear/", views.clear_conversation, name="clear"),
]
