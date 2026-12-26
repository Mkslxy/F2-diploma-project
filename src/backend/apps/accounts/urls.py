"""Auth URL routes."""

from django.urls import path

from apps.accounts.views import CurrentUserView, LogoutView, TokenObtainView, TokenRefreshView

urlpatterns = [
    path("auth/token", TokenObtainView.as_view(), name="auth-token"),
    path("auth/refresh", TokenRefreshView.as_view(), name="auth-refresh"),
    path("auth/logout", LogoutView.as_view(), name="auth-logout"),
    path("auth/me", CurrentUserView.as_view(), name="auth-me"),
]
