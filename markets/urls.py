from django.urls import path

from . import views


app_name = "markets"

urlpatterns = [
    path("", views.explorer, name="explorer"),
    path("paper-portfolio/", views.paper_portfolio, name="paper_portfolio"),
    path("api/assets/", views.api_assets, name="api_assets"),
    path("api/quotes/<str:ticker>/", views.api_live_quote, name="api_live_quote"),
    path("api/forecasts/<str:ticker>/", views.api_forecast, name="api_forecast"),
    path("<str:ticker>/", views.asset_detail, name="asset_detail"),
]
