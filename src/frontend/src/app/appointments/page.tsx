"use client";

import { useState } from "react";
import Link from "next/link";
import { CalendarClock, XCircle } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useGetAppointmentsQuery,
  useGetScheduleSlotsQuery,
  useRescheduleAppointmentMutation,
  useUpdateAppointmentStatusMutation,
} from "@/store/medcenterApi";
import { AppointmentStatus, SlotStatus } from "@/types/enums";
import type { ErrorResponse } from "@/types/api";
import { APPOINTMENT_STATUS_META, formatDateTimeUk, formatTimeRangeUk } from "@/lib/enums";
import { AppointmentStatusBadge } from "@/components/StatusBadge";

export default function AppointmentsPage() {
  const user = useAppSelector((s) => s.auth.user);
  const [statusFilter, setStatusFilter] = useState<AppointmentStatus | "">("");

  const { data, isLoading } = useGetAppointmentsQuery(
    { status: statusFilter || undefined, limit: 50 },
    { skip: !user }
  );
  const today = new Date().toISOString().slice(0, 10);
  const nextWeek = new Date(Date.now() + 6 * 86400000).toISOString().slice(0, 10);
  const { data: freeSlots } = useGetScheduleSlotsQuery(
    { status: SlotStatus.FREE, start_date: today, end_date: nextWeek, limit: 30 },
    { skip: !user }
  );

  const [updateStatus, { isLoading: cancelling }] = useUpdateAppointmentStatusMutation();
  const [reschedule, { isLoading: rescheduling }] = useRescheduleAppointmentMutation();
  const [targetSlots, setTargetSlots] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
        <p className="text-slate-600">Увійдіть у систему для перегляду та керування візитами.</p>
        <Link
          href="/login"
          className="mt-4 inline-block rounded-xl bg-medical-600 px-5 py-2 text-sm font-semibold text-white"
        >
          Перейти до входу
        </Link>
      </div>
    );
  }

  const handleCancel = async (id: string) => {
    setFeedback(null);
    try {
      await updateStatus({
        appointment_id: id,
        new_status: AppointmentStatus.CANCELLED,
        cancellation_reason: "Скасовано користувачем у кабінеті",
      }).unwrap();
      setFeedback({ type: "ok", text: "Прийом скасовано, часовий слот повернено в розклад." });
    } catch (err: unknown) {
      setFeedback({
        type: "err",
        text: (err as { data?: ErrorResponse })?.data?.message || "Не вдалося скасувати запис.",
      });
    }
  };

  const handleReschedule = async (id: string) => {
    const target = targetSlots[id];
    if (!target) return;
    setFeedback(null);
    try {
      await reschedule({
        appointment_id: id,
        target_slot_id: target,
        reason: "Перенесення через портал",
      }).unwrap();
      setTargetSlots((prev) => {
        const next = { ...prev };
        delete next[id];
        return next;
      });
      setFeedback({ type: "ok", text: "Прийом успішно перенесено на обраний час." });
    } catch (err: unknown) {
      setFeedback({
        type: "err",
        text: (err as { data?: ErrorResponse })?.data?.message || "Не вдалося перенести запис.",
      });
    }
  };

  const items = data?.items || [];
  const busy = cancelling || rescheduling;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Управління візитами</h1>
          <p className="text-sm text-slate-600">
            Перегляд історії, перенесення або скасування запланованих прийомів
          </p>
        </div>

        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setStatusFilter("")}
            className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
              statusFilter === ""
                ? "bg-medical-600 text-white"
                : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
            }`}
          >
            Усі
          </button>
          {(Object.values(AppointmentStatus) as AppointmentStatus[]).map((statusKey) => (
            <button
              key={statusKey}
              type="button"
              onClick={() => setStatusFilter(statusKey)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                statusFilter === statusKey
                  ? "bg-medical-600 text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {APPOINTMENT_STATUS_META[statusKey].label}
            </button>
          ))}
        </div>
      </div>

      {feedback && (
        <div
          className={`rounded-xl border p-3.5 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          {feedback.text}
        </div>
      )}

      {isLoading ? (
        <p className="text-sm text-slate-500">Завантаження записів...</p>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          За обраним фільтром записів не знайдено.
        </div>
      ) : (
        <div className="space-y-3">
          {items.map((app) => {
            const selectedTarget = targetSlots[app.id] || "";
            return (
              <div
                key={app.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm lg:flex-row lg:items-center"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <AppointmentStatusBadge status={app.status} />
                    <span className="text-xs font-semibold text-slate-700 tabular-nums">
                      {app.slot_start_time
                        ? formatTimeRangeUk(app.slot_start_time, app.slot_end_time)
                        : formatDateTimeUk(app.created_at)}
                    </span>
                    {app.room_number && (
                      <span className="text-xs text-slate-500">• Каб. {app.room_number}</span>
                    )}
                  </div>

                  {app.doctor_name && (
                    <div className="text-sm font-bold text-slate-900">
                      {app.doctor_name}
                      {app.specialty ? (
                        <span className="font-normal text-slate-500"> — {app.specialty}</span>
                      ) : null}
                    </div>
                  )}

                  {!user.patient_id && app.patient_name && (
                    <div className="text-xs text-slate-600">Пацієнт: {app.patient_name}</div>
                  )}

                  <div className="text-sm text-slate-700">{app.visit_reason}</div>
                  {app.cancellation_reason && (
                    <div className="text-xs text-rose-600">Причина: {app.cancellation_reason}</div>
                  )}
                </div>

                {app.status === AppointmentStatus.SCHEDULED && (
                  <div className="flex flex-wrap items-center gap-2">
                    <select
                      value={selectedTarget}
                      onChange={(e) => setTargetSlots({ ...targetSlots, [app.id]: e.target.value })}
                      className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                    >
                      <option value="">Оберіть новий слот...</option>
                      {(freeSlots?.items || []).map((s) => (
                        <option key={s.id} value={s.id}>
                          {formatDateTimeUk(s.start_time)} — {s.doctor_name}
                        </option>
                      ))}
                    </select>
                    <button
                      type="button"
                      disabled={!selectedTarget || busy}
                      onClick={() => handleReschedule(app.id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-medical-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-medical-700 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      <CalendarClock className="h-3.5 w-3.5" />
                      Перенести
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleCancel(app.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100 disabled:opacity-50"
                    >
                      <XCircle className="h-3.5 w-3.5" />
                      Скасувати
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
