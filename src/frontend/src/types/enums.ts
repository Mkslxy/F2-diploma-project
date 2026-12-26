export enum UserRole {
  Patient = "Patient",
  Doctor = "Doctor",
  Registrar = "Registrar",
  ClinicManager = "ClinicManager",
}

export enum SlotStatus {
  FREE = "FREE",
  ON_HOLD = "ON_HOLD",
  BOOKED = "BOOKED",
  CANCELLED = "CANCELLED",
}

export enum AppointmentStatus {
  SCHEDULED = "SCHEDULED",
  IN_PROGRESS = "IN_PROGRESS",
  COMPLETED = "COMPLETED",
  CANCELLED = "CANCELLED",
  NO_SHOW = "NO_SHOW",
}

export enum AuditActionType {
  APPOINTMENT_CREATED = "APPOINTMENT_CREATED",
  STATUS_CHANGED = "STATUS_CHANGED",
  APPOINTMENT_RESCHEDULED = "APPOINTMENT_RESCHEDULED",
  DB_TIMEOUT_ROLLBACK = "DB_TIMEOUT_ROLLBACK",
  SYSTEM_CHECK = "SYSTEM_CHECK",
}
