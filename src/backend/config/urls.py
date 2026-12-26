"""Root URL routing for MedCenter API v1 and Prometheus metrics."""

from django.urls import include, path

from apps.common.views import health_check

urlpatterns = [
    path("", include("django_prometheus.urls")),
    path("api/v1/health", health_check, name="health-check"),
    path("api/v1/", include("apps.accounts.urls")),
    path("api/v1/", include("apps.clinic.urls")),
    path("api/v1/", include("apps.scheduling.urls")),
    path("api/v1/", include("apps.analytics.urls")),
]
