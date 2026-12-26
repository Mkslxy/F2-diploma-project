"use client";

import { useState } from "react";
import { CalendarClock, XCircle } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useGetAppointmentsQuery,
  useGetScheduleSlotsQuery,
  useRescheduleAppointmentMutation,
  useUpdateAppointmentStatusMutation,
} from "@/store/medcenterApi";
import type { ErrorResponse } from "@/types/api";

export default function AppointmentsPage() {
  const user = useAppSelector((s) => s.auth.user);
  const { data, isLoading } = useGetAppointmentsQuery({ limit: 50 }, { skip: !user });
  const today = new Date().toISOString().slice(0, 10);
  const nextWeek = new Date(Date.now() + 6 * 86400000).toISOString().slice(0, 10);
  const { data: freeSlots } = useGetScheduleSlotsQuery(
    { status: "FREE", start_date: today, end_date: nextWeek, limit: 30 },
    { skip: !user }
  );

  const [updateStatus] = useUpdateAppointmentStatusMutation();
  const [reschedule] = useRescheduleAppointmentMutation();
  const [targetSlots, setTargetSlots] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);

  if (!user) {
    return <p className="text-sm text-slate-600">Увійдіть у систему для перегляду візитів.</p>;
  }

  const handleCancel = async (id: string) => {
    setMsg(null);
    try {
      await updateStatus({
        appointment_id: id,
        new_status: "CANCELLED",
        cancellation_reason: "Скасовано користувачем у кабінеті",
      }).unwrap();
      setMsg("Прийом скасовано, слот повернено в пул.");
    } catch (err: unknown) {
      setMsg((err as { data?: ErrorResponse })?.data?.message || "Помилка скасування.");
    }
  };

  const handleReschedule = async (id: string) => {
    const target = targetSlots[id];
    if (!target) return;
    setMsg(null);
    try {
      await reschedule({
        appointment_id: id,
        target_slot_id: target,
        reason: "Перенесення через портал",
      }).unwrap();
      setMsg("Прийом успішно перенесено.");
    } catch (err: unknown) {
      setMsg((err as { data?: ErrorResponse })?.data?.message || "Помилка перенесення.");
    }
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Управління прийомами</h1>
      {msg && (
        <div className="rounded-xl border border-sky-200 bg-sky-50 p-3 text-sm text-sky-900">
          {msg}
        </div>
      )}

      {isLoading ? (
        <p className="text-sm text-slate-500">Завантаження записів...</p>
      ) : (
        <div className="space-y-3">
          {(data?.items || []).map((app) => (
            <div
              key={app.id}
              className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm lg:flex-row lg:items-center"
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-bold text-slate-800">
                    {app.status}
                  </span>
                  <span className="text-xs text-slate-500">
                    {new Date(app.created_at).toLocaleString("uk-UA")}
                  </span>
                </div>
                <div className="mt-1.5 text-sm font-semibold text-slate-900">{app.visit_reason}</div>
                {app.cancellation_reason && (
                  <div className="mt-1 text-xs text-rose-600">Причина: {app.cancellation_reason}</div>
                )}
              </div>

              {app.status === "SCHEDULED" && (
                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={targetSlots[app.id] || ""}
                    onChange={(e) => setTargetSlots({ ...targetSlots, [app.id]: e.target.value })}
                    className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  >
                    <option value="">Оберіть новий слот...</option>
                    {(freeSlots?.items || []).map((s) => (
                      <option key={s.id} value={s.id}>
                        {new Date(s.start_time).toLocaleString("uk-UA", {
                          day: "2-digit",
                          month: "2-digit",
                          hour: "2-digit",
                          minute: "2-digit",
                        })}{" "}
                        — {s.doctor_name}
                      </option>
                    ))}
                  </select>
                  <button
                    type="button"
                    onClick={() => handleReschedule(app.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-medical-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-medical-700"
                  >
                    <CalendarClock className="h-3.5 w-3.5" />
                    Перенести
                  </button>
                  <button
                    type="button"
                    onClick={() => handleCancel(app.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
                  >
                    <XCircle className="h-3.5 w-3.5" />
                    Скасувати
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
