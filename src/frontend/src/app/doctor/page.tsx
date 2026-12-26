"use client";

import { useState } from "react";
import { Lock, Play, CheckCircle2, UserX } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import { useGetAppointmentsQuery, useUpdateAppointmentStatusMutation } from "@/store/medcenterApi";
import type { ErrorResponse } from "@/types/api";

export default function DoctorWorkspacePage() {
  const user = useAppSelector((s) => s.auth.user);
  const { data, isLoading } = useGetAppointmentsQuery({ limit: 50 }, { skip: !user });
  const [updateStatus] = useUpdateAppointmentStatusMutation();
  const [notes, setNotes] = useState<Record<string, string>>({});
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  if (!user || !["Doctor", "ClinicManager"].includes(user.role)) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Кабінет лікаря доступний лише для ролей Doctor або ClinicManager.
      </div>
    );
  }

  const handleTransition = async (
    appointmentId: string,
    newStatus: "IN_PROGRESS" | "COMPLETED" | "NO_SHOW"
  ) => {
    setStatusMessage(null);
    try {
      await updateStatus({
        appointment_id: appointmentId,
        new_status: newStatus,
        medical_notes: newStatus === "COMPLETED" ? notes[appointmentId] || "" : undefined,
      }).unwrap();
      setStatusMessage(`Статус оновлено на ${newStatus} (зашифровано AES-256-GCM + Audit Log).`);
    } catch (err: unknown) {
      setStatusMessage((err as { data?: ErrorResponse })?.data?.message || "Помилка переходу FSM.");
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Робочий кабінет лікаря</h1>
        <p className="text-sm text-slate-600">
          Керування життєвим циклом прийому (FSM) та захищеними клінічними нотатками (AES-256-GCM)
        </p>
      </div>

      {statusMessage && (
        <div className="rounded-xl border border-medical-200 bg-medical-50 p-3 text-sm text-medical-900">
          {statusMessage}
        </div>
      )}

      {isLoading ? (
        <p className="text-sm text-slate-500">Завантаження прийомів...</p>
      ) : (
        <div className="space-y-4">
          {(data?.items || []).map((app) => (
            <div key={app.id} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-full bg-sky-100 px-3 py-0.5 text-xs font-bold text-sky-900">
                  {app.status}
                </span>
                <span className="text-xs text-slate-500">ID: {app.id}</span>
              </div>
              <p className="mt-2 text-sm font-semibold text-slate-900">Причина: {app.visit_reason}</p>

              {app.medical_notes && (
                <div className="mt-2 flex items-start gap-2 rounded-lg bg-slate-50 p-2.5 text-xs text-slate-700">
                  <Lock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                  <span>{app.medical_notes}</span>
                </div>
              )}

              {(app.status === "SCHEDULED" || app.status === "IN_PROGRESS") && (
                <div className="mt-4 space-y-3 border-t border-slate-100 pt-3">
                  {app.status === "IN_PROGRESS" && (
                    <textarea
                      rows={2}
                      value={notes[app.id] ?? app.medical_notes ?? ""}
                      onChange={(e) => setNotes({ ...notes, [app.id]: e.target.value })}
                      placeholder="Клінічні нотатки прийому (шифруються AES-256-GCM перед записом у PostgreSQL)..."
                      className="w-full rounded-xl border border-slate-300 p-2.5 text-sm"
                    />
                  )}
                  <div className="flex flex-wrap gap-2">
                    {app.status === "SCHEDULED" && (
                      <button
                        type="button"
                        onClick={() => handleTransition(app.id, "IN_PROGRESS")}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-medical-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-medical-700"
                      >
                        <Play className="h-3.5 w-3.5" />
                        Почати прийом
                      </button>
                    )}
                    {app.status === "IN_PROGRESS" && (
                      <button
                        type="button"
                        onClick={() => handleTransition(app.id, "COMPLETED")}
                        className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        Завершити візит
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleTransition(app.id, "NO_SHOW")}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-amber-300 bg-amber-50 px-3.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                    >
                      <UserX className="h-3.5 w-3.5" />
                      Неявка (No-Show)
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
