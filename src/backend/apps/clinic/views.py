"""Clinic structure views matching OpenAPI /departments, /rooms, /doctors contracts."""

from __future__ import annotations

from typing import Any

from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.permissions import IsClinicManager, IsClinicStaff
from apps.clinic.models import Department, Doctor, Patient, Room
from apps.clinic.serializers import (
    CreateDepartmentSerializer,
    CreateDoctorSerializer,
    CreateRoomSerializer,
    DepartmentSerializer,
    DoctorSerializer,
    GenerateSlotsRequestSerializer,
    PatientSerializer,
    RoomSerializer,
)
from apps.clinic.services import ClinicStructureService, SlotGeneratorService
from apps.common.pagination import paginate_items, parse_pagination_params


class DepartmentListCreateView(APIView):
    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsClinicManager()]
        return [IsAuthenticated()]

    def get(self, request: Request) -> Response:
        page, limit = parse_pagination_params(request)
        qs = Department.objects.filter(is_active=True)
        payload = paginate_items(
            qs, page, limit, lambda items: DepartmentSerializer(items, many=True).data
        )
        return Response(payload, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        serializer = CreateDepartmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        dept = ClinicStructureService.create_department(
            name=serializer.validated_data["name"],
            description=serializer.validated_data.get("description", ""),
        )
        return Response(DepartmentSerializer(dept).data, status=status.HTTP_201_CREATED)


class RoomListCreateView(APIView):
    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsClinicManager()]
        return [IsAuthenticated()]

    def get(self, request: Request) -> Response:
        page, limit = parse_pagination_params(request)
        qs = Room.objects.filter(is_active=True).select_related("department")
        department_id = request.query_params.get("department_id")
        if department_id:
            qs = qs.filter(department_id=department_id)
        payload = paginate_items(
            qs, page, limit, lambda items: RoomSerializer(items, many=True).data
        )
        return Response(payload, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        serializer = CreateRoomSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        room = ClinicStructureService.create_room(
            room_number=serializer.validated_data["room_number"],
            department_id=serializer.validated_data["department_id"],
            floor=serializer.validated_data["floor"],
        )
        return Response(RoomSerializer(room).data, status=status.HTTP_201_CREATED)


class DoctorListCreateView(APIView):
    def get_permissions(self) -> list[Any]:
        if self.request.method == "POST":
            return [IsClinicManager()]
        return [IsAuthenticated()]

    def get(self, request: Request) -> Response:
        page, limit = parse_pagination_params(request)
        qs = Doctor.objects.filter(is_active=True).select_related("department", "room")
        specialty = request.query_params.get("specialty")
        department_id = request.query_params.get("department_id")
        if specialty:
            qs = qs.filter(specialty__iexact=specialty)
        if department_id:
            qs = qs.filter(department_id=department_id)
        payload = paginate_items(
            qs, page, limit, lambda items: DoctorSerializer(items, many=True).data
        )
        return Response(payload, status=status.HTTP_200_OK)

    def post(self, request: Request) -> Response:
        serializer = CreateDoctorSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        doctor = ClinicStructureService.create_doctor(serializer.validated_data)
        return Response(DoctorSerializer(doctor).data, status=status.HTTP_201_CREATED)


class GenerateDoctorSlotsView(APIView):
    permission_classes = [IsClinicManager]

    def post(self, request: Request, doctor_id: str) -> Response:
        serializer = GenerateSlotsRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        result = SlotGeneratorService.generate_slots(
            doctor_id=doctor_id,
            start_date=data["start_date"],
            end_date=data["end_date"],
            work_start_hour=data["work_start_hour"],
            work_end_hour=data["work_end_hour"],
            break_start_hour=data.get("break_start_hour"),
            break_end_hour=data.get("break_end_hour"),
            slot_minutes=data["slot_minutes"],
            buffer_minutes=data["buffer_minutes"],
            exclude_weekends=data["exclude_weekends"],
        )
        return Response(result, status=status.HTTP_201_CREATED)


class PatientListView(APIView):
    permission_classes = [IsClinicStaff]

    def get(self, request: Request) -> Response:
        page, limit = parse_pagination_params(request)
        qs = Patient.objects.all()
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(
                Q(full_name__icontains=search)
                | Q(phone__icontains=search)
                | Q(email__icontains=search)
            )
        payload = paginate_items(
            qs, page, limit, lambda items: PatientSerializer(items, many=True).data
        )
        return Response(payload, status=status.HTTP_200_OK)
