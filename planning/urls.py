from django.urls import path
from . import views

app_name = "planning"
urlpatterns = [
    path("", views.transactions, name="transactions"),
    path("scenarios/", views.scenarios, name="scenarios"),
    path("etf-guide/", views.etf_guide, name="etf_guide"),
    path("sandbox-bank/link-token/", views.sandbox_link_token, name="sandbox_link_token"),
    path("sandbox-bank/exchange/", views.sandbox_exchange, name="sandbox_exchange"),
    path("sandbox-bank/sync/", views.sandbox_sync, name="sandbox_sync"),
    path("sandbox-bank/disconnect/", views.sandbox_disconnect, name="sandbox_disconnect"),
    path("transactions/export/", views.export_transactions, name="export_transactions"),
    path("transactions/clear-csv/", views.clear_csv_transactions, name="clear_csv_transactions"),
    path("transactions/<int:pk>/category/", views.update_category, name="update_category"),
    path("transactions/<int:pk>/delete/", views.delete_transaction, name="delete_transaction"),
]
