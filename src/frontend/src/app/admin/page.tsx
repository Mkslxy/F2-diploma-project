"use client";

import { FormEvent, useState } from "react";
import { Building2, CalendarPlus, DoorOpen, ShieldAlert, Users } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useCreateDepartmentMutation,
  useCreateRoomMutation,
  useGenerateDoctorSlotsMutation,
  useGetAuditLogsQuery,
  useGetDepartmentsQuery,
  useGetDoctorsQuery,
  useGetRoomsQuery,
} from "@/store/medcenterApi";
import { AuditActionType, UserRole } from "@/types/enums";
import type { ErrorResponse } from "@/types/api";
import { AUDIT_ACTION_META, formatDateTimeUk, shortUuid } from "@/lib/enums";
import { AuditActionBadge, AuditTransitionCell, RoleBadge } from "@/components/StatusBadge";

export default function AdminStructureAndAuditPage() {
  const user = useAppSelector((s) => s.auth.user);
  const isManager = user?.role === UserRole.ClinicManager;

  const [actionFilter, setActionFilter] = useState<AuditActionType | "">("");

  const { data: departments } = useGetDepartmentsQuery({ limit: 50 }, { skip: !isManager });
  const { data: rooms } = useGetRoomsQuery(undefined, { skip: !isManager });
  const { data: doctors } = useGetDoctorsQuery({ limit: 50 }, { skip: !isManager });
  const { data: auditLogs, isFetching: logsFetching } = useGetAuditLogsQuery(
    { action_type: actionFilter || undefined, limit: 25 },
    { skip: !isManager }
  );

  const [createDepartment, { isLoading: creatingDept }] = useCreateDepartmentMutation();
  const [createRoom, { isLoading: creatingRoom }] = useCreateRoomMutation();
  const [generateSlots, { isLoading: generatingSlots }] = useGenerateDoctorSlotsMutation();

  const [deptName, setDeptName] = useState("");
  const [roomNumber, setRoomNumber] = useState("");
  const [roomDeptId, setRoomDeptId] = useState("");
  const [roomFloor, setRoomFloor] = useState(1);

  const [selectedDoctor, setSelectedDoctor] = useState("");
  const [startDate, setStartDate] = useState(new Date().toISOString().slice(0, 10));
  const [endDate, setEndDate] = useState(new Date(Date.now() + 4 * 86400000).toISOString().slice(0, 10));
  const [notice, setNotice] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  if (!isManager) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Панель клінічної структури та журналу аудиту доступна лише ролі «Керівник клініки».
      </div>
    );
  }

  const handleCreateDept = async (e: FormEvent) => {
    e.preventDefault();
    setNotice(null);
    try {
      await createDepartment({ name: deptName }).unwrap();
      setDeptName("");
      setNotice({ type: "ok", text: "Нове відділення успішно додано." });
    } catch (err: unknown) {
      setNotice({
        type: "err",
        text: (err as { data?: ErrorResponse })?.data?.message || "Не вдалося створити відділення.",
      });
    }
  };

  const handleCreateRoom = async (e: FormEvent) => {
    e.preventDefault();
    if (!roomDeptId) return;
    setNotice(null);
    try {
      await createRoom({ room_number: roomNumber, department_id: roomDeptId, floor: roomFloor }).unwrap();
      setRoomNumber("");
      setNotice({ type: "ok", text: "Кабінет успішно додано до відділення." });
    } catch (err: unknown) {
      setNotice({
        type: "err",
        text: (err as { data?: ErrorResponse })?.data?.message || "Не вдалося створити кабінет.",
      });
    }
  };

  const handleGenerate = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedDoctor) return;
    setNotice(null);
    try {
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
      setNotice({
        type: "ok",
        text: `Згенеровано слотів: ${res.created_count} (пропущено існуючих перетинів: ${res.skipped_count}).`,
      });
    } catch (err: unknown) {
      setNotice({
        type: "err",
        text: (err as { data?: ErrorResponse })?.data?.message || "Помилка генерації сітки розкладу.",
      });
    }
  };

  const auditItems = auditLogs?.items || [];

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Управління клінікою та журнал аудиту</h1>
        <p className="text-sm text-slate-600">
          Керування структурою медичного центру, розкладом лікарів та контроль операцій безпеки
        </p>
      </div>

      {notice && (
        <div
          className={`rounded-xl border p-3.5 text-sm ${
            notice.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          {notice.text}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleCreateDept} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-bold">
            <Building2 className="h-5 w-5 text-medical-600" />
            <h2>Відділення клініки</h2>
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
            <button
              disabled={creatingDept}
              className="rounded-lg bg-medical-600 px-4 py-2 text-sm font-semibold text-white hover:bg-medical-700 disabled:opacity-50"
            >
              Додати
            </button>
          </div>
          <ul className="mt-3 space-y-1.5 text-sm text-slate-700">
            {(departments?.items || []).map((d) => (
              <li key={d.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-1.5">
                <span className="font-medium">{d.name}</span>
                {d.description && <span className="truncate pl-3 text-xs text-slate-500">{d.description}</span>}
              </li>
            ))}
          </ul>
        </form>

        <form onSubmit={handleGenerate} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-bold">
            <CalendarPlus className="h-5 w-5 text-medical-600" />
            <h2>Генерація сітки розкладу змін</h2>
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
            <button
              disabled={generatingSlots}
              className="w-full rounded-lg bg-medical-600 py-2 text-sm font-semibold text-white hover:bg-medical-700 disabled:opacity-50"
            >
              {generatingSlots ? "Генерація..." : "Згенерувати зміни (30 хв + 5 хв буфер)"}
            </button>
          </div>
        </form>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form onSubmit={handleCreateRoom} className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-bold">
            <DoorOpen className="h-5 w-5 text-medical-600" />
            <h2>Кабінети клініки</h2>
          </div>
          <div className="grid gap-2 sm:grid-cols-3">
            <input
              type="text"
              required
              minLength={1}
              value={roomNumber}
              onChange={(e) => setRoomNumber(e.target.value)}
              placeholder="№ кабінету"
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <select
              required
              value={roomDeptId}
              onChange={(e) => setRoomDeptId(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">Відділення...</option>
              {(departments?.items || []).map((d) => (
                <option key={d.id} value={d.id}>
                  {d.name}
                </option>
              ))}
            </select>
            <div className="flex gap-2">
              <input
                type="number"
                min={-2}
                max={50}
                value={roomFloor}
                onChange={(e) => setRoomFloor(Number(e.target.value))}
                placeholder="Поверх"
                className="w-20 rounded-lg border border-slate-300 px-2.5 py-2 text-sm"
              />
              <button
                disabled={creatingRoom}
                className="flex-1 rounded-lg bg-medical-600 px-3 py-2 text-sm font-semibold text-white hover:bg-medical-700 disabled:opacity-50"
              >
                Додати
              </button>
            </div>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {(rooms?.items || []).map((r) => (
              <span
                key={r.id}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700"
              >
                <span>Каб. {r.room_number}</span>
                {r.department_name && <span className="text-slate-400">• {r.department_name}</span>}
                <span className="text-slate-400">({r.floor} пов.)</span>
              </span>
            ))}
          </div>
        </form>

        <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center gap-2 font-bold">
            <Users className="h-5 w-5 text-medical-600" />
            <h2>Активні спеціалісти</h2>
          </div>
          <div className="space-y-2 text-sm">
            {(doctors?.items || []).map((doc) => (
              <div
                key={doc.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-50 px-3 py-2"
              >
                <div>
                  <span className="font-semibold text-slate-900">{doc.full_name}</span>
                  <span className="ml-2 text-xs text-slate-500">{doc.specialty}</span>
                </div>
                <span className="text-xs text-slate-600">
                  Каб. {doc.room_number} • {doc.default_slot_minutes} хв (+{doc.buffer_minutes} хв)
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>

      {/* Immutable Audit Logs */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 font-bold text-slate-900">
            <ShieldAlert className="h-5 w-5 text-slate-700" />
            <h2>Незмінний журнал подій безпеки</h2>
          </div>

          <select
            aria-label="Фільтр подій аудиту"
            value={actionFilter}
            onChange={(e) => setActionFilter((e.target.value as AuditActionType) || "")}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-medium text-slate-700"
          >
            <option value="">Усі типи подій</option>
            {(Object.values(AuditActionType) as AuditActionType[]).map((actionKey) => (
              <option key={actionKey} value={actionKey}>
                {AUDIT_ACTION_META[actionKey].label}
              </option>
            ))}
          </select>
        </div>

        {logsFetching && auditItems.length === 0 ? (
          <p className="text-sm text-slate-500">Завантаження журналу...</p>
        ) : auditItems.length === 0 ? (
          <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
            Записів аудиту за обраним фільтром не знайдено.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 uppercase text-slate-500">
                  <th className="py-2 pr-3 whitespace-nowrap">Час</th>
                  <th className="py-2 pr-3 whitespace-nowrap">Подія</th>
                  <th className="py-2 pr-3 whitespace-nowrap">Перехід статусу</th>
                  <th className="py-2 pr-3 whitespace-nowrap">IP-адреса</th>
                  <th className="py-2 whitespace-nowrap">Ініціатор</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditItems.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/70">
                    <td className="py-2 pr-3 whitespace-nowrap tabular-nums text-[11px] text-slate-600">
                      {formatDateTimeUk(log.created_at)}
                    </td>
                    <td className="py-2 pr-3 whitespace-nowrap">
                      <AuditActionBadge action={log.action_type} size="sm" />
                    </td>
                    <td className="py-2 pr-3 whitespace-nowrap">
                      <AuditTransitionCell
                        oldStatus={log.old_status}
                        newStatus={log.new_status}
                        size="sm"
                      />
                    </td>
                    <td className="py-2 pr-3 whitespace-nowrap font-mono text-[11px] text-slate-600">
                      {log.ip_address}
                    </td>
                    <td className="py-2" title={log.performed_by}>
                      <div className="flex flex-col items-start gap-0.5">
                        <span className="max-w-[165px] truncate font-medium text-slate-700">
                          {log.performed_by_email || shortUuid(log.performed_by)}
                        </span>
                        {log.performed_by_role && <RoleBadge role={log.performed_by_role} size="sm" />}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
