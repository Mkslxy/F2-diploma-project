import { AppointmentStatus, AuditActionType, SlotStatus, UserRole } from "./enums";

export { AppointmentStatus, AuditActionType, SlotStatus, UserRole };

export interface ErrorResponse {
  error_code: string;
  message: string;
  details?: Record<string, unknown>;
}

export interface TokenObtainRequest {
  email: string;
  password: string;
}

export interface TokenObtainResponse {
  access_token: string;
  token_type: "Bearer";
  expires_in: number;
}

export interface CurrentUserResponse {
  id: string;
  email: string;
  role: UserRole;
  patient_id: string | null;
  doctor_id: string | null;
  full_name: string | null;
}

export interface PaginatedResponse<T> {
  items: T[];
  total: number;
  page: number;
  limit: number;
}

export interface Department {
  id: string;
  name: string;
  description: string | null;
  is_active: boolean;
}

export interface Room {
  id: string;
  room_number: string;
  department_id: string;
  department_name?: string;
  floor: number;
  is_active: boolean;
}

export interface Patient {
  id: string;
  full_name: string;
  phone: string;
  email: string | null;
}

export interface Doctor {
  id: string;
  user_id: string;
  department_id: string | null;
  room_id: string | null;
  full_name: string;
  specialty: string;
  room_number: string;
  default_slot_minutes: 15 | 30 | 45 | 60;
  buffer_minutes: number;
  is_active: boolean;
}

export interface ScheduleSlot {
  id: string;
  doctor_id: string;
  doctor_name?: string;
  specialty?: string;
  room_number?: string;
  start_time: string;
  end_time: string;
  status: SlotStatus;
  hold_expires_at: string | null;
  created_at: string;
}

export interface HoldSlotResponse {
  slot_id: string;
  status: SlotStatus;
  hold_expires_at: string;
  ttl_seconds: number;
}

export interface RecommendedSlot {
  slot: ScheduleSlot;
  score: number;
  doctor_utilization_rate: number;
  fills_adjacent_gap: boolean;
  reason: string;
}

export interface Appointment {
  id: string;
  slot_id: string;
  patient_id: string;
  doctor_id: string;
  doctor_name?: string;
  specialty?: string;
  room_number?: string;
  patient_name?: string;
  slot_start_time?: string;
  slot_end_time?: string;
  status: AppointmentStatus;
  visit_reason: string;
  medical_notes: string | null;
  cancellation_reason: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkloadMetric {
  id: string;
  doctor_id: string;
  doctor_name?: string;
  specialty?: string;
  report_date: string;
  utilization_rate: number;
  total_booked_minutes: number;
  total_available_minutes: number;
  idle_minutes: number;
  calculated_at: string;
}

export interface HeatmapCell {
  weekday: number;
  hour: number;
  booked_slots: number;
  total_slots: number;
  utilization_rate: number;
}

export interface HeatmapResponse {
  start_date: string;
  end_date: string;
  cells: HeatmapCell[];
}

export interface NoShowStatItem {
  specialty: string;
  total_appointments: number;
  no_show_count: number;
  cancelled_count: number;
  no_show_rate: number;
}

export interface NoShowAnalyticsResponse {
  start_date: string;
  end_date: string;
  items: NoShowStatItem[];
}

export interface AuditLogEntry {
  id: string;
  appointment_id: string | null;
  performed_by: string;
  performed_by_email?: string;
  performed_by_role?: UserRole | string;
  action_type: AuditActionType | string;
  old_status: AppointmentStatus | null;
  new_status: AppointmentStatus | null;
  ip_address: string;
  details: Record<string, unknown> | null;
  created_at: string;
}
