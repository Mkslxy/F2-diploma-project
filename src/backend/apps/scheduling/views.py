"""API views for schedule slots, hold slot, recommendations, appointments, and audit logs."""

from __future__ import annotations

from datetime import date

from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClinicManager
from apps.common.exceptions import InvalidDTOError
from apps.common.middleware import extract_client_ip
from apps.common.pagination import paginate_items, parse_pagination_params
from apps.scheduling.hold_manager import HoldSlotManager
from apps.scheduling.models import AuditLog, ScheduleSlot
from apps.scheduling.optimization import HeuristicSlotOptimizer
from apps.scheduling.serializers import (
    AppointmentSerializer,
    AuditLogSerializer,
    CreateAppointmentRequestSerializer,
    HoldSlotRequestSerializer,
    RescheduleAppointmentRequestSerializer,
    ScheduleSlotSerializer,
    UpdateAppointmentStatusRequestSerializer,
)
from apps.scheduling.services import AppointmentService


def _parse_required_date_range(request: Request) -> tuple[date, date]:
    raw_start = request.query_params.get("start_date")
    raw_end = request.query_params.get("end_date")
    if not raw_start or not raw_end:
        raise InvalidDTOError("Обов'язкові query-параметри start_date та end_date (YYYY-MM-DD).")
    try:
        start_d = date.fromisoformat(raw_start)
        end_d = date.fromisoformat(raw_end)
    except ValueError as exc:
        raise InvalidDTOError("Невірний формат дати (очікується ISO-8601 YYYY-MM-DD).") from exc
    if end_d < start_d:
        raise InvalidDTOError("end_date не може бути менше за start_date.")
    return start_d, end_d


class ScheduleSlotListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        start_d, end_d = _parse_required_date_range(request)
        page, limit = parse_pagination_params(request)

        qs = ScheduleSlot.objects.select_related("doctor").filter(
            start_time__date__gte=start_d,
            start_time__date__lte=end_d,
        )
        doctor_id = request.query_params.get("doctor_id")
        specialty = request.query_params.get("specialty")
        status_filter = request.query_params.get("status")
        if doctor_id:
            qs = qs.filter(doctor_id=doctor_id)
        if specialty:
            qs = qs.filter(doctor__specialty__iexact=specialty)
        if status_filter:
            qs = qs.filter(status=status_filter)

        def _serialize_page(slots: list[ScheduleSlot]) -> list[dict[str, object]]:
            active_holds = HoldSlotManager.get_active_holds([s.id for s in slots])
            return ScheduleSlotSerializer(
                slots, many=True, context={"active_holds": active_holds}
            ).data

        payload = paginate_items(qs, page, limit, _serialize_page)
        return Response(payload, status=status.HTTP_200_OK)


class HoldSlotView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, slot_id: str) -> Response:
        serializer = HoldSlotRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        expires_at, ttl = AppointmentService.hold_slot(
            user=request.user,  # type: ignore[arg-type]
            slot_id=slot_id,
            patient_id=serializer.validated_data["patient_id"],
        )
        return Response(
            {
                "slot_id": str(slot_id),
                "status": "ON_HOLD",
                "hold_expires_at": expires_at.isoformat(),
                "ttl_seconds": ttl,
            },
            status=status.HTTP_200_OK,
        )


class SlotRecommendationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        start_d, end_d = _parse_required_date_range(request)
        raw_limit = request.query_params.get("limit", "5")
        try:
            limit = int(raw_limit)
        except ValueError as exc:
            raise InvalidDTOError("Параметр limit має бути цілим числом.") from exc
        if limit < 1 or limit > 20:
            raise InvalidDTOError("Для рекомендацій 1 <= limit <= 20.")

        items = HeuristicSlotOptimizer.recommend_slots(
            start_date=start_d,
            end_date=end_d,
            specialty=request.query_params.get("specialty"),
            doctor_id=request.query_params.get("doctor_id"),
            limit=limit,
        )
        serialized = [
            {
                "slot": ScheduleSlotSerializer(item["slot"]).data,
                "score": item["score"],
                "doctor_utilization_rate": item["doctor_utilization_rate"],
                "fills_adjacent_gap": item["fills_adjacent_gap"],
                "reason": item["reason"],
            }
            for item in items
        ]
        return Response({"items": serialized}, status=status.HTTP_200_OK)


class AppointmentListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        page, limit = parse_pagination_params(request)
        qs = AppointmentService.list_appointments_for_user(
            user=request.user,  # type: ignore[arg-type]
            status_filter=request.query_params.get("status"),
            doctor_id_filter=request.query_params.get("doctor_id"),
        )
        payload = paginate_items(
            qs,
            page,
            limit,
            lambda items: AppointmentSerializer(
                items, many=True, context={"request": request}
            ).data,
        )
        return Response(payload, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        serializer = CreateAppointmentRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        appointment = AppointmentService.create_appointment(
            user=request.user,  # type: ignore[arg-type]
            slot_id=data["slot_id"],
            patient_id=data["patient_id"],
            visit_reason=data["visit_reason"],
            client_ip=extract_client_ip(request),
        )
        return Response(
            AppointmentSerializer(appointment, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class AppointmentStatusUpdateView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request: Request, appointment_id: str) -> Response:
        serializer = UpdateAppointmentStatusRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        appointment = AppointmentService.update_status(
            user=request.user,  # type: ignore[arg-type]
            appointment_id=appointment_id,
            new_status=data["new_status"],
            client_ip=extract_client_ip(request),
            medical_notes=data.get("medical_notes"),
            cancellation_reason=data.get("cancellation_reason"),
        )
        return Response(
            AppointmentSerializer(appointment, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class AppointmentRescheduleView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request, appointment_id: str) -> Response:
        serializer = RescheduleAppointmentRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        new_app = AppointmentService.reschedule(
            user=request.user,  # type: ignore[arg-type]
            appointment_id=appointment_id,
            target_slot_id=data["target_slot_id"],
            client_ip=extract_client_ip(request),
            reason=data.get("reason"),
        )
        return Response(
            AppointmentSerializer(new_app, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class AuditLogListView(APIView):
    permission_classes = [IsClinicManager]

    def get(self, request: Request) -> Response:
        page, limit = parse_pagination_params(request)
        qs = AuditLog.objects.select_related("performed_by").all()
        action_type = request.query_params.get("action_type")
        if action_type:
            qs = qs.filter(action_type=action_type)
        payload = paginate_items(
            qs, page, limit, lambda items: AuditLogSerializer(items, many=True).data
        )
        return Response(payload, status=status.HTTP_200_OK)
