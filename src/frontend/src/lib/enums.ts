import { AppointmentStatus, AuditActionType, SlotStatus, UserRole } from "@/types/enums";

export interface EnumBadgeMeta {
  label: string;
  badgeClasses: string;
}

export const USER_ROLE_META: Record<UserRole, EnumBadgeMeta> = {
  [UserRole.Patient]: {
    label: "Пацієнт",
    badgeClasses: "border-emerald-200 bg-emerald-50 text-emerald-800",
  },
  [UserRole.Doctor]: {
    label: "Лікар",
    badgeClasses: "border-sky-200 bg-sky-50 text-sky-800",
  },
  [UserRole.Registrar]: {
    label: "Реєстратор",
    badgeClasses: "border-violet-200 bg-violet-50 text-violet-800",
  },
  [UserRole.ClinicManager]: {
    label: "Керівник клініки",
    badgeClasses: "border-slate-300 bg-slate-100 text-slate-800",
  },
};

export interface SlotStatusMeta extends EnumBadgeMeta {
  cardClasses: string;
}

export const SLOT_STATUS_META: Record<SlotStatus, SlotStatusMeta> = {
  [SlotStatus.FREE]: {
    label: "Вільний",
    badgeClasses: "border-emerald-200 bg-emerald-50 text-emerald-800",
    cardClasses: "border-emerald-200 bg-emerald-50 text-emerald-800 hover:bg-emerald-100",
  },
  [SlotStatus.ON_HOLD]: {
    label: "Утримується",
    badgeClasses: "border-amber-200 bg-amber-50 text-amber-800",
    cardClasses: "border-amber-200 bg-amber-50 text-amber-800 opacity-85",
  },
  [SlotStatus.BOOKED]: {
    label: "Зайнятий",
    badgeClasses: "border-sky-200 bg-sky-50 text-sky-800",
    cardClasses: "border-sky-200 bg-sky-50 text-sky-800 opacity-75",
  },
  [SlotStatus.CANCELLED]: {
    label: "Скасований",
    badgeClasses: "border-rose-200 bg-rose-50 text-rose-800",
    cardClasses: "border-rose-200 bg-rose-50 text-rose-800 opacity-65",
  },
};

export const APPOINTMENT_STATUS_META: Record<AppointmentStatus, EnumBadgeMeta> = {
  [AppointmentStatus.SCHEDULED]: {
    label: "Заплановано",
    badgeClasses: "border-sky-200 bg-sky-50 text-sky-800",
  },
  [AppointmentStatus.IN_PROGRESS]: {
    label: "Триває прийом",
    badgeClasses: "border-indigo-200 bg-indigo-50 text-indigo-800",
  },
  [AppointmentStatus.COMPLETED]: {
    label: "Завершено",
    badgeClasses: "border-emerald-200 bg-emerald-50 text-emerald-800",
  },
  [AppointmentStatus.CANCELLED]: {
    label: "Скасовано",
    badgeClasses: "border-rose-200 bg-rose-50 text-rose-800",
  },
  [AppointmentStatus.NO_SHOW]: {
    label: "Неявка",
    badgeClasses: "border-amber-200 bg-amber-50 text-amber-800",
  },
};

export const AUDIT_ACTION_META: Record<AuditActionType, EnumBadgeMeta> = {
  [AuditActionType.APPOINTMENT_CREATED]: {
    label: "Створення запису",
    badgeClasses: "border-emerald-200 bg-emerald-50 text-emerald-800",
  },
  [AuditActionType.STATUS_CHANGED]: {
    label: "Зміна статусу",
    badgeClasses: "border-sky-200 bg-sky-50 text-sky-800",
  },
  [AuditActionType.APPOINTMENT_RESCHEDULED]: {
    label: "Перенесення запису",
    badgeClasses: "border-violet-200 bg-violet-50 text-violet-800",
  },
  [AuditActionType.DB_TIMEOUT_ROLLBACK]: {
    label: "Відкат при збої БД",
    badgeClasses: "border-rose-200 bg-rose-50 text-rose-800",
  },
  [AuditActionType.SYSTEM_CHECK]: {
    label: "Системна перевірка",
    badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
  },
};

export function getRoleMeta(role: UserRole | string): EnumBadgeMeta {
  return (
    USER_ROLE_META[role as UserRole] ?? {
      label: role,
      badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
    }
  );
}

export function getSlotStatusMeta(status: SlotStatus | string): SlotStatusMeta {
  return (
    SLOT_STATUS_META[status as SlotStatus] ?? {
      label: status,
      badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
      cardClasses: "border-slate-200 bg-slate-50 text-slate-700",
    }
  );
}

export function getAppointmentStatusMeta(status: AppointmentStatus | string): EnumBadgeMeta {
  return (
    APPOINTMENT_STATUS_META[status as AppointmentStatus] ?? {
      label: status,
      badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
    }
  );
}

export function getAuditActionMeta(action: AuditActionType | string): EnumBadgeMeta {
  return (
    AUDIT_ACTION_META[action as AuditActionType] ?? {
      label: action,
      badgeClasses: "border-slate-200 bg-slate-100 text-slate-700",
    }
  );
}

export function formatDateTimeUk(isoString: string): string {
  return new Date(isoString).toLocaleString("uk-UA", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatTimeRangeUk(startIso: string, endIso?: string): string {
  const start = new Date(startIso);
  const datePart = start.toLocaleDateString("uk-UA", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
  const startTime = start.toLocaleTimeString("uk-UA", {
    hour: "2-digit",
    minute: "2-digit",
  });
  if (!endIso) {
    return `${datePart}, ${startTime}`;
  }
  const endTime = new Date(endIso).toLocaleTimeString("uk-UA", {
    hour: "2-digit",
    minute: "2-digit",
  });
  return `${datePart}, ${startTime}–${endTime}`;
}

export function shortUuid(value: string): string {
  return value.length > 10 ? `${value.slice(0, 8)}…` : value;
}
