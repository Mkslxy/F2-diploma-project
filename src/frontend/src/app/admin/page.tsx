"use client";

import { FormEvent, useState } from "react";
import { ShieldAlert, CalendarPlus, Building2 } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useCreateDepartmentMutation,
  useGenerateDoctorSlotsMutation,
  useGetAuditLogsQuery,
  useGetDepartmentsQuery,
  useGetDoctorsQuery,
} from "@/store/medcenterApi";

export default function AdminStructureAndAuditPage() {
  const user = useAppSelector((s) => s.auth.user);
  const isManager = user?.role === "ClinicManager";

  const { data: departments } = useGetDepartmentsQuery({ limit: 50 }, { skip: !isManager });
  const { data: doctors } = useGetDoctorsQuery({ limit: 50 }, { skip: !isManager });
  const { data: auditLogs } = useGetAuditLogsQuery({ limit: 25 }, { skip: !isManager });

  const [createDepartment] = useCreateDepartmentMutation();
  const [generateSlots] = useGenerateDoctorSlotsMutation();

  const [deptName, setDeptName] = useState("");
  const [selectedDoctor, setSelectedDoctor] = useState("");
  const [startDate, setStartDate] = useState(new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState(new Date(Date.now() + 4 * 86400000).toISOString().slice(0, 10));
  const [notice, setNotice] = useState<string | null>(null);

  if (!isManager) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Панель клінічної структури та журналу аудиту доступна лише ролі ClinicManager.
      </div>
    );
  }

  const handleCreateDept = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    await createDepartment({ name: deptName }).unwrap();
    setDeptName("");
    setNotice("Відділення створено.");
  };

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedDoctor) return;
    setNotice(null);
    const res = await generateSlots({
      doctor_id: selectedDoctor,
      start_date: startDate,
      end_date: endDate,
      work_start_hour: 9,
      work_end_hour: 17,
      break_start_hour: 13,
      break_end_hour: 14,
      slot_minutes: 30,
      buffer_minutes: 5,
      exclude_weekends: true,
    }).unwrap();
    setNotice(`Згенеровано слотів: ${res.created_count} (пропущено перетинів: ${res.skipped_count}).`);
  };

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Управління клінікою та Журнал аудиту</h1>

      {notice && (
        <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-800">
          {notice}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleCreateDept} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-bold">
            <Building2 className="h-5 w-5 text-medical-600" />
            <h2>Відділення клініки (FR-STR-01)</h2>
          </div>
          <div className="flex gap-2">
            <input
              type="text"
              required
              minLength={2}
              value={deptName}
              onChange={(e) => setDeptName(e.target.value)}
              placeholder="Назва відділення"
              className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <button className="rounded-lg bg-medical-600 px-4 py-2 text-sm font-semibold text-white">
              Додати
            </button>
          </div>
          <ul className="mt-3 space-y-1 text-sm text-slate-700">
            {(departments?.items || []).map((d) => (
              <li key={d.id} className="rounded bg-slate-50 px-3 py-1.5">{d.name}</li>
            ))}
          </ul>
        </form>

        <form onSubmit={handleGenerate} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-bold">
            <CalendarPlus className="h-5 w-5 text-medical-600" />
            <h2>Генерація сітки розкладу змін (FR-STR-03 / FR-STR-04)</h2>
          </div>
          <div className="space-y-3">
            <select
              required
              value={selectedDoctor}
              onChange={(e) => setSelectedDoctor(e.target.value)}
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Оберіть лікаря...</option>
              {(doctors?.items || []).map((doc) => (
                <option key={doc.id} value={doc.id}>
                  {doc.full_name} — {doc.specialty}
                </option>
              ))}
            </select>
            <div className="grid grid-cols-2 gap-2">
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <button className="w-full rounded-lg bg-medical-600 py-2 text-sm font-semibold text-white">
              Згенерувати зміни (30 хв + 5 хв буфер)
            </button>
          </div>
        </form>
      </div>

      {/* Immutable Audit Logs */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2 font-bold text-slate-900">
          <ShieldAlert className="h-5 w-5 text-slate-700" />
          <h2>Незмінний журнал безпеки (Append-Only AUDIT_LOGS, FR-SEC-03)</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 uppercase text-slate-500">
                <th className="py-2 pr-3">Час</th>
                <th className="py-2 pr-3">Подія</th>
                <th className="py-2 pr-3">Перехід</th>
                <th className="py-2 pr-3">IP-адреса</th>
                <th className="py-2">Ініціатор (UUID)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(auditLogs?.items || []).map((log) => (
                <tr key={log.id}>
                  <td className="py-2 pr-3">{new Date(log.created_at).toLocaleString("uk-UA")}</td>
                  <td className="py-2 pr-3 font-semibold">{log.action_type}</td>
                  <td className="py-2 pr-3">
                    {log.old_status || "—"} → {log.new_status || "—"}
                  </td>
                  <td className="py-2 pr-3 font-mono">{log.ip_address}</td>
                  <td className="py-2 font-mono text-slate-500">{log.performed_by}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
