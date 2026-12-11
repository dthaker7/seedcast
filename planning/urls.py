from django.urls import path
from . import views

app_name = "planning"
urlpatterns = [
    path("", views.transactions, name="transactions"),
    path("scenarios/", views.scenarios, name="scenarios"),
    path("etf-guide/", views.etf_guide, name="etf_guide"),
    path("transactions/<int:pk>/category/", views.update_category, name="update_category"),
    path("transactions/<int:pk>/delete/", views.delete_transaction, name="delete_transaction"),
]
