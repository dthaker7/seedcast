from django.contrib import admin
from django.contrib.auth import views as auth_views
from money.auth_security import ThrottledLoginView
from django.urls import include, path

from money import views as money_views


urlpatterns = [
    path("admin/", admin.site.urls),
    path("oauth/", include("allauth.urls")),
    path("", money_views.landing, name="landing"),
    path("accounts/signup/", money_views.signup, name="signup"),
    path("accounts/delete/", money_views.delete_account, name="account_delete"),
    path("privacy/", money_views.privacy_notice, name="privacy_notice"),
    path(
        "accounts/login/",
        ThrottledLoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("money/", include("money.urls")),
    path("markets/", include("markets.urls")),
    path("goals/", include("goals.urls")),
    path("guide/", include("guide.urls")),
    path("planning/", include("planning.urls")),
]

