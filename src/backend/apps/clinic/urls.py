"""Clinic structure URL routes."""

from django.urls import path

from apps.clinic.views import (
    DepartmentListCreateView,
    DoctorListCreateView,
    GenerateDoctorSlotsView,
    PatientListView,
    RoomListCreateView,
)

urlpatterns = [
    path("departments", DepartmentListCreateView.as_view(), name="departments-list-create"),
    path("rooms", RoomListCreateView.as_view(), name="rooms-list-create"),
    path("doctors", DoctorListCreateView.as_view(), name="doctors-list-create"),
    path("patients", PatientListView.as_view(), name="patients-list"),
    path(
        "doctors/<uuid:doctor_id>/slots/generate",
        GenerateDoctorSlotsView.as_view(),
        name="doctors-generate-slots",
    ),
]
