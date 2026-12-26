"""Analytics URL routes."""

from django.urls import path

from apps.analytics.views import NoShowAnalyticsView, WorkloadAnalyticsView, WorkloadHeatmapView

urlpatterns = [
    path("analytics/workload", WorkloadAnalyticsView.as_view(), name="analytics-workload"),
    path("analytics/heatmap", WorkloadHeatmapView.as_view(), name="analytics-heatmap"),
    path("analytics/no-show", NoShowAnalyticsView.as_view(), name="analytics-no-show"),
]
