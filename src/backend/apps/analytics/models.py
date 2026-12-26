"""WorkloadMetric model matching WORKLOAD_METRICS in ERD."""

from __future__ import annotations

import uuid

from django.db import models
from django.db.models import Q

from apps.clinic.models import Doctor


class WorkloadMetric(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name="workload_metrics",
    )
    report_date = models.DateField()
    utilization_rate = models.DecimalField(max_digits=5, decimal_places=4)
    total_booked_minutes = models.IntegerField()
    total_available_minutes = models.IntegerField()
    idle_minutes = models.IntegerField()
    calculated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "workload_metrics"
        ordering = ["-report_date", "doctor__full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "report_date"], name="idx_workload_doctor_date"
            ),
            models.CheckConstraint(
                condition=Q(utilization_rate__gte=0) & Q(utilization_rate__lte=1),
                name="chk_workload_util_range",
            ),
            models.CheckConstraint(
                condition=Q(total_booked_minutes__gte=0)
                & Q(total_available_minutes__gte=0)
                & Q(idle_minutes__gte=0),
                name="chk_workload_minutes_nonneg",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.doctor.full_name} {self.report_date}: {self.utilization_rate}"
