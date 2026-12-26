"use client";

import { ArrowRight } from "lucide-react";
import {
  AppointmentStatus,
  AuditActionType,
  SlotStatus,
  UserRole,
} from "@/types/enums";
import {
  getAppointmentStatusMeta,
  getAuditActionMeta,
  getRoleMeta,
  getSlotStatusMeta,
} from "@/lib/enums";

type BadgeSize = "sm" | "md";

const SIZE_CLASSES: Record<BadgeSize, string> = {
  sm: "px-2 py-0.5 text-[11px]",
  md: "px-2.5 py-0.5 text-xs",
};

const PILL_BASE = "inline-flex items-center rounded-full border font-semibold whitespace-nowrap";

export function RoleBadge({ role, size = "md" }: { role: UserRole | string; size?: BadgeSize }) {
  const meta = getRoleMeta(role);
  return <span className={`${PILL_BASE} ${SIZE_CLASSES[size]} ${meta.badgeClasses}`}>{meta.label}</span>;
}

export function SlotStatusBadge({ status, size = "md" }: { status: SlotStatus | string; size?: BadgeSize }) {
  const meta = getSlotStatusMeta(status);
  return <span className={`${PILL_BASE} ${SIZE_CLASSES[size]} ${meta.badgeClasses}`}>{meta.label}</span>;
}

export function AppointmentStatusBadge({
  status,
  size = "md",
}: {
  status: AppointmentStatus | string;
  size?: BadgeSize;
}) {
  const meta = getAppointmentStatusMeta(status);
  return <span className={`${PILL_BASE} ${SIZE_CLASSES[size]} ${meta.badgeClasses}`}>{meta.label}</span>;
}

export function AuditActionBadge({
  action,
  size = "md",
}: {
  action: AuditActionType | string;
  size?: BadgeSize;
}) {
  const meta = getAuditActionMeta(action);
  return <span className={`${PILL_BASE} ${SIZE_CLASSES[size]} ${meta.badgeClasses}`}>{meta.label}</span>;
}

export function AuditTransitionCell({
  oldStatus,
  newStatus,
  size = "md",
}: {
  oldStatus: AppointmentStatus | string | null;
  newStatus: AppointmentStatus | string | null;
  size?: BadgeSize;
}) {
  if (oldStatus && newStatus) {
    return (
      <div className="inline-flex items-center gap-1 whitespace-nowrap">
        <AppointmentStatusBadge status={oldStatus} size={size} />
        <ArrowRight className="h-3 w-3 shrink-0 text-slate-400" aria-hidden="true" />
        <AppointmentStatusBadge status={newStatus} size={size} />
      </div>
    );
  }
  if (newStatus) {
    return (
      <div className="inline-flex items-center whitespace-nowrap">
        <AppointmentStatusBadge status={newStatus} size={size} />
      </div>
    );
  }
  if (oldStatus) {
    return (
      <div className="inline-flex items-center whitespace-nowrap">
        <AppointmentStatusBadge status={oldStatus} size={size} />
      </div>
    );
  }
  return (
    <span
      className={`${PILL_BASE} ${SIZE_CLASSES[size]} border-slate-200 bg-slate-50 font-medium text-slate-500`}
    >
      Без зміни статусу
    </span>
  );
}
