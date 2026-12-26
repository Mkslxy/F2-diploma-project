"""Analytics REST API endpoints (/analytics/workload, /heatmap, /no-show)."""

from __future__ import annotations

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.analytics.services import AnalyticsService
from apps.common.pagination import parse_pagination_params
from apps.scheduling.views import _parse_required_date_range


class WorkloadAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        start_d, end_d = _parse_required_date_range(request)
        page, limit = parse_pagination_params(request)
        payload = AnalyticsService.get_workload_metrics(
            user=request.user,  # type: ignore[arg-type]
            start_date=start_d,
            end_date=end_d,
            doctor_id=request.query_params.get("doctor_id"),
            page=page,
            limit=limit,
        )
        return Response(payload, status=status.HTTP_200_OK)


class WorkloadHeatmapView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        start_d, end_d = _parse_required_date_range(request)
        payload = AnalyticsService.get_heatmap(
            user=request.user,  # type: ignore[arg-type]
            start_date=start_d,
            end_date=end_d,
            department_id=request.query_params.get("department_id"),
        )
        return Response(payload, status=status.HTTP_200_OK)


class NoShowAnalyticsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        start_d, end_d = _parse_required_date_range(request)
        payload = AnalyticsService.get_no_show_stats(
            user=request.user,  # type: ignore[arg-type]
            start_date=start_d,
            end_date=end_d,
        )
        return Response(payload, status=status.HTTP_200_OK)
