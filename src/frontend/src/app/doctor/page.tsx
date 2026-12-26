"use client";

import { useState } from "react";
import { CheckCircle2, Lock, Play, UserX } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import { useGetAppointmentsQuery, useUpdateAppointmentStatusMutation } from "@/store/medcenterApi";
import { AppointmentStatus, UserRole } from "@/types/enums";
import type { ErrorResponse } from "@/types/api";
import { formatTimeRangeUk, getAppointmentStatusMeta } from "@/lib/enums";
import { AppointmentStatusBadge } from "@/components/StatusBadge";

type WorkspaceFilter = "active" | "all" | "archive";

export default function DoctorWorkspacePage() {
  const user = useAppSelector((s) => s.auth.user);
  const { data, isLoading } = useGetAppointmentsQuery({ limit: 50 }, { skip: !user });
  const [updateStatus, { isLoading: updating }] = useUpdateAppointmentStatusMutation();
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);
  const [tab, setTab] = useState<WorkspaceFilter>("all");

  if (!user || ![UserRole.Doctor, UserRole.ClinicManager].includes(user.role)) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Кабінет лікаря доступний лише для ролей «Лікар» або «Керівник клініки».
      </div>
    );
  }

  const handleTransition = async (
    appointmentId: string,
    newStatus: AppointmentStatus.IN_PROGRESS | AppointmentStatus.COMPLETED | AppointmentStatus.NO_SHOW
  ) => {
    setFeedback(null);
    try {
      await updateStatus({
        appointment_id: appointmentId,
        new_status: newStatus,
        medical_notes: newStatus === AppointmentStatus.COMPLETED ? notes[appointmentId] || "" : undefined,
      }).unwrap();
      const label = getAppointmentStatusMeta(newStatus).label;
      setFeedback({
        type: "ok",
        text: `Статус прийому оновлено на «${label}». Медичні записи надійно зашифровано та зафіксовано в аудиті.`,
      });
    } catch (err: unknown) {
      setFeedback({
        type: "err",
        text: (err as { data?: ErrorResponse })?.data?.message || "Не вдалося оновити статус візиту.",
      });
    }
  };

  const allItems = data?.items || [];
  const filteredItems = allItems.filter((app) => {
    const isActive =
      app.status === AppointmentStatus.SCHEDULED || app.status === AppointmentStatus.IN_PROGRESS;
    if (tab === "active") return isActive;
    if (tab === "archive") return !isActive;
    return true;
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Робочий кабінет лікаря</h1>
          <p className="text-sm text-slate-600">
            Проведення клінічних прийомів та внесення захищених нотаток пацієнтів
          </p>
        </div>

        <div className="flex gap-1.5">
          {[
            { id: "all" as const, label: "Усі візити" },
            { id: "active" as const, label: "Активні" },
            { id: "archive" as const, label: "Завершені / Інші" },
          ].map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                tab === item.id
                  ? "bg-medical-600 text-white"
                  : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
            >
              {item.label}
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
        <p className="text-sm text-slate-500">Завантаження прийомів...</p>
      ) : filteredItems.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
          У вибраній категорії прийомів поки немає.
        </div>
      ) : (
        <div className="space-y-4">
          {filteredItems.map((app) => (
            <div key={app.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <AppointmentStatusBadge status={app.status} />
                  {app.slot_start_time && (
                    <span className="text-xs font-semibold text-slate-700 tabular-nums">
                      {formatTimeRangeUk(app.slot_start_time, app.slot_end_time)}
                    </span>
                  )}
                  {app.room_number && (
                    <span className="text-xs text-slate-500">• Каб. {app.room_number}</span>
                  )}
                </div>
                {app.doctor_name && user.role === UserRole.ClinicManager && (
                  <span className="text-xs text-slate-500">Лікар: {app.doctor_name}</span>
                )}
              </div>

              {app.patient_name && (
                <div className="mt-2 text-base font-bold text-slate-900">{app.patient_name}</div>
              )}
              <p className="mt-1 text-sm text-slate-700">
                <span className="font-medium text-slate-500">Причина звернення: </span>
                {app.visit_reason}
              </p>

              {app.medical_notes && (
                <div className="mt-2 flex items-start gap-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-700">
                  <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                  <span>{app.medical_notes}</span>
                </div>
              )}

              {(app.status === AppointmentStatus.SCHEDULED ||
                app.status === AppointmentStatus.IN_PROGRESS) && (
                <div className="mt-4 space-y-3 border-t border-slate-100 pt-3">
                  {app.status === AppointmentStatus.IN_PROGRESS && (
                    <textarea
                      rows={2}
                      value={notes[app.id] ?? app.medical_notes ?? ""}
                      onChange={(e) => setNotes({ ...notes, [app.id]: e.target.value })}
                      placeholder="Клінічні нотатки прийому (шифруються перед збереженням у захищеному сховищі)..."
                      className="w-full rounded-xl border border-slate-300 p-2.5 text-sm"
                    />
                  )}
                  <div className="flex flex-wrap gap-2">
                    {app.status === AppointmentStatus.SCHEDULED && (
                      <button
                        type="button"
                        disabled={updating}
                        onClick={() => handleTransition(app.id, AppointmentStatus.IN_PROGRESS)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-medical-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-medical-700 disabled:opacity-50"
                      >
                        <Play className="h-3.5 w-3.5" />
                        Почати прийом
                      </button>
                    )}
                    {app.status === AppointmentStatus.IN_PROGRESS && (
                      <button
                        type="button"
                        disabled={updating}
                        onClick={() => handleTransition(app.id, AppointmentStatus.COMPLETED)}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Завершити візит
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={updating}
                      onClick={() => handleTransition(app.id, AppointmentStatus.NO_SHOW)}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                    >
                      <UserX className="h-3.5 w-3.5" />
                      Неявка
                    </button>
                  </div>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
