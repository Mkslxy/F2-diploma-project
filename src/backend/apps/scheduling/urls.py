"""Scheduling, optimization, booking, and audit URL routes."""

from django.urls import path

from apps.scheduling.views import (
    AppointmentListCreateView,
    AppointmentRescheduleView,
    AppointmentStatusUpdateView,
    AuditLogListView,
    HoldSlotView,
    ScheduleSlotListView,
    SlotRecommendationsView,
)

urlpatterns = [
    path("schedule/slots", ScheduleSlotListView.as_view(), name="schedule-slots"),
    path("schedule/slots/<uuid:slot_id>/hold", HoldSlotView.as_view(), name="schedule-slot-hold"),
    path(
        "schedule/recommendations",
        SlotRecommendationsView.as_view(),
        name="schedule-recommendations",
    ),
    path("appointments", AppointmentListCreateView.as_view(), name="appointments-list-create"),
    path(
        "appointments/<uuid:appointment_id>/status",
        AppointmentStatusUpdateView.as_view(),
        name="appointments-update-status",
    ),
    path(
        "appointments/<uuid:appointment_id>/reschedule",
        AppointmentRescheduleView.as_view(),
        name="appointments-reschedule",
    ),
    path("audit-logs", AuditLogListView.as_view(), name="audit-logs"),
]
