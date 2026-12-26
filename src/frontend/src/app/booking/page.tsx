"use client";

import { FormEvent, useMemo, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Sparkles } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useCreateAppointmentMutation,
  useGetDoctorsQuery,
  useGetPatientsQuery,
  useGetScheduleSlotsQuery,
  useGetSlotRecommendationsQuery,
  useHoldScheduleSlotMutation,
} from "@/store/medcenterApi";
import { HoldTimerBadge } from "@/components/HoldTimerBadge";
import { SlotStatus, UserRole } from "@/types/enums";
import type { ErrorResponse, HoldSlotResponse, ScheduleSlot } from "@/types/api";
import {
  SLOT_STATUS_META,
  formatDateTimeUk,
  formatTimeRangeUk,
  getSlotStatusMeta,
} from "@/lib/enums";

function todayIso(offsetDays = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offsetDays);
  return d.toISOString().slice(0, 10);
}

export default function BookingPage() {
  const user = useAppSelector((s) => s.auth.user);
  const [specialty, setSpecialty] = useState("");
  const [doctorId, setDoctorId] = useState("");
  const [startDate, setStartDate] = useState(todayIso(0));
  const [endDate, setEndDate] = useState(todayIso(6));
  const [overridePatientId, setOverridePatientId] = useState("");

  const [heldSlot, setHeldSlot] = useState<{ slot: ScheduleSlot; hold: HoldSlotResponse } | null>(null);
  const [visitReason, setVisitReason] = useState("");
  const [feedback, setFeedback] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const isStaffWithoutPatientProfile =
    Boolean(user && !user.patient_id && [UserRole.Registrar, UserRole.ClinicManager].includes(user.role));

  const { data: doctorsData } = useGetDoctorsQuery({ limit: 50 }, { skip: !user });
  const { data: patientsData } = useGetPatientsQuery(
    { limit: 100 },
    { skip: !isStaffWithoutPatientProfile }
  );
  const { data: slotsData, isFetching: slotsLoading } = useGetScheduleSlotsQuery(
    {
      doctor_id: doctorId || undefined,
      specialty: specialty || undefined,
      start_date: startDate,
      end_date: endDate,
      limit: 50,
    },
    { skip: !user }
  );
  const { data: recsData } = useGetSlotRecommendationsQuery(
    {
      specialty: specialty || undefined,
      doctor_id: doctorId || undefined,
      start_date: startDate,
      end_date: endDate,
      limit: 4,
    },
    { skip: !user }
  );

  const [holdSlot, { isLoading: holding }] = useHoldScheduleSlotMutation();
  const [createAppointment, { isLoading: booking }] = useCreateAppointmentMutation();

  const specialties = useMemo(() => {
    const items = doctorsData?.items || [];
    return Array.from(new Set(items.map((d) => d.specialty)));
  }, [doctorsData]);

  const effectivePatientId = user?.patient_id || overridePatientId;

  if (!user) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center">
        <p className="text-slate-600">Для перегляду розкладу та бронювання необхідно увійти в систему.</p>
        <Link
          href="/login"
          className="mt-4 inline-block rounded-xl bg-medical-600 px-5 py-2 text-sm font-semibold text-white"
        >
          Перейти до входу
        </Link>
      </div>
    );
  }

  const handleSelectAndHold = async (slot: ScheduleSlot) => {
    setFeedback(null);
    if (!effectivePatientId) {
      setFeedback({ type: "err", text: "Оберіть пацієнта зі списку перед бронюванням слота." });
      return;
    }
    try {
      const hold = await holdSlot({ slot_id: slot.id, patient_id: effectivePatientId }).unwrap();
      setHeldSlot({ slot, hold });
    } catch (err: unknown) {
      const apiErr = (err as { data?: ErrorResponse })?.data;
      setFeedback({
        type: "err",
        text: apiErr?.message || "Не вдалося зарезервувати слот. Оберіть інший час.",
      });
    }
  };

  const handleConfirmBooking = async (e: FormEvent) => {
    e.preventDefault();
    if (!heldSlot || !effectivePatientId) return;
    setFeedback(null);
    try {
      await createAppointment({
        slot_id: heldSlot.slot.id,
        patient_id: effectivePatientId,
        visit_reason: visitReason,
      }).unwrap();
      setFeedback({
        type: "ok",
        text: "Запис успішно підтверджено! Переглянути або змінити візит можна в розділі «Візити».",
      });
      setHeldSlot(null);
      setVisitReason("");
    } catch (err: unknown) {
      const apiErr = (err as { data?: ErrorResponse })?.data;
      setFeedback({ type: "err", text: apiErr?.message || "Помилка підтвердження запису." });
    }
  };

  const slotItems = slotsData?.items || [];
  const patientOptions = patientsData?.items || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Бронювання прийому (3 кроки)</h1>
          <p className="text-sm text-slate-600">
            Крок 1: Оберіть спеціаліста • Крок 2: Утримайте слот (7 хв) • Крок 3: Підтвердіть запис
          </p>
        </div>
        {heldSlot && (
          <HoldTimerBadge
            expiresAtIso={heldSlot.hold.hold_expires_at}
            onExpire={() => setHeldSlot(null)}
          />
        )}
      </div>

      {feedback && (
        <div
          className={`flex items-center gap-2 rounded-xl border p-3.5 text-sm ${
            feedback.type === "ok"
              ? "border-emerald-200 bg-emerald-50 text-emerald-800"
              : "border-rose-200 bg-rose-50 text-rose-800"
          }`}
        >
          {feedback.type === "ok" ? (
            <CheckCircle2 className="h-4 w-4 shrink-0" />
          ) : (
            <AlertTriangle className="h-4 w-4 shrink-0" />
          )}
          <span>{feedback.text}</span>
        </div>
      )}

      {/* Step 1: Filters */}
      <section className="grid gap-3 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label className="block text-xs font-semibold text-slate-600">Спеціальність</label>
          <select
            value={specialty}
            onChange={(e) => {
              setSpecialty(e.target.value);
              setDoctorId("");
            }}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">Усі спеціальності</option>
            {specialties.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600">Лікар</label>
          <select
            value={doctorId}
            onChange={(e) => setDoctorId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">Усі лікарі</option>
            {(doctorsData?.items || []).map((doc) => (
              <option key={doc.id} value={doc.id}>
                {doc.full_name} ({doc.specialty})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600">Дата з</label>
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-semibold text-slate-600">Дата по</label>
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        {!user.patient_id && (
          <div className="sm:col-span-2 lg:col-span-4">
            <label className="block text-xs font-semibold text-slate-600">
              Пацієнт (для оформлення запису співробітником клініки)
            </label>
            {patientOptions.length > 0 ? (
              <select
                value={overridePatientId}
                onChange={(e) => setOverridePatientId(e.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="">Оберіть пацієнта зі списку...</option>
                {patientOptions.map((pat) => (
                  <option key={pat.id} value={pat.id}>
                    {pat.full_name} ({pat.phone})
                  </option>
                ))}
              </select>
            ) : (
              <input
                type="text"
                value={overridePatientId}
                onChange={(e) => setOverridePatientId(e.target.value)}
                placeholder="Введіть ідентифікатор профілю пацієнта"
                className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
            )}
          </div>
        )}
      </section>

      {/* Heuristic Recommendations */}
      {recsData && recsData.items.length > 0 && (
        <section className="rounded-2xl border border-medical-100 bg-medical-50/60 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-sm font-bold text-medical-900">
              <Sparkles className="h-4 w-4 text-medical-600" />
              Рекомендовані оптимальні слоти
            </div>
            <span className="text-xs text-medical-700">
              Автоматичний підбір часу з урахуванням завантаженості лікарів
            </span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {recsData.items.map((rec) => (
              <button
                key={rec.slot.id}
                type="button"
                disabled={holding}
                onClick={() => handleSelectAndHold(rec.slot)}
                className="rounded-xl border border-medical-200 bg-white p-3 text-left shadow-sm transition hover:border-medical-600"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-medical-700">
                    {formatDateTimeUk(rec.slot.start_time)}
                  </span>
                  <span className="rounded-full bg-medical-50 px-2 py-0.5 text-[11px] font-semibold text-medical-800">
                    {Math.round(rec.score * 100)}% підбір
                  </span>
                </div>
                <div className="mt-1 text-sm font-semibold text-slate-900">{rec.slot.doctor_name}</div>
                <div className="text-xs text-slate-500">
                  {rec.slot.specialty} • Каб. {rec.slot.room_number}
                </div>
                <div className="mt-1.5 text-[11px] text-emerald-700">{rec.reason}</div>
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Step 3: Confirmation Panel */}
      {heldSlot && (
        <form
          onSubmit={handleConfirmBooking}
          className="rounded-2xl border-2 border-amber-300 bg-amber-50/70 p-5 shadow-sm"
        >
          <h2 className="text-lg font-bold text-slate-900">
            Крок 3: Підтвердження прийому — {heldSlot.slot.doctor_name}
          </h2>
          <p className="text-xs text-slate-600">
            Час візиту: {formatTimeRangeUk(heldSlot.slot.start_time, heldSlot.slot.end_time)} • Кабінет{" "}
            {heldSlot.slot.room_number}
          </p>
          <div className="mt-3">
            <label htmlFor="visitReason" className="block text-sm font-medium text-slate-700">
              Причина звернення (5–500 символів)
            </label>
            <input
              id="visitReason"
              type="text"
              required
              minLength={5}
              maxLength={500}
              value={visitReason}
              onChange={(e) => setVisitReason(e.target.value)}
              placeholder="Наприклад: Планова консультація та ЕКГ"
              className="mt-1 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-sm"
            />
          </div>
          <div className="mt-4 flex gap-3">
            <button
              type="submit"
              disabled={booking}
              className="rounded-xl bg-medical-600 px-5 py-2 text-sm font-semibold text-white hover:bg-medical-700 disabled:opacity-50"
            >
              {booking ? "Підтвердження запису..." : "Підтвердити запис"}
            </button>
            <button
              type="button"
              onClick={() => setHeldSlot(null)}
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700"
            >
              Скасувати вибір
            </button>
          </div>
        </form>
      )}

      {/* Step 2: Slot Grid */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-base font-bold text-slate-900">Сітка слотів розкладу</h2>
          <div className="flex flex-wrap gap-2 text-[11px] font-medium">
            {(Object.values(SlotStatus) as SlotStatus[]).map((statusKey) => {
              const meta = SLOT_STATUS_META[statusKey];
              return (
                <span key={statusKey} className={`rounded-full border px-2.5 py-0.5 ${meta.badgeClasses}`}>
                  {meta.label}
                </span>
              );
            })}
          </div>
        </div>

        {slotsLoading ? (
          <p className="text-sm text-slate-500">Завантаження розкладу...</p>
        ) : slotItems.length === 0 ? (
          <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
            На обрані дати та фільтри слоти відсутні. Спробуйте розширити діапазон дат або обрати іншого лікаря.
          </p>
        ) : (
          <div className="grid gap-2.5 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4">
            {slotItems.map((slot) => {
              const meta = getSlotStatusMeta(slot.status);
              const isFree = slot.status === SlotStatus.FREE;
              return (
                <button
                  key={slot.id}
                  type="button"
                  disabled={!isFree || holding}
                  onClick={() => handleSelectAndHold(slot)}
                  className={`rounded-xl border p-3 text-left transition ${meta.cardClasses} disabled:cursor-not-allowed`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs font-bold">
                    <span className="tabular-nums">{formatTimeRangeUk(slot.start_time, slot.end_time)}</span>
                    <span className="whitespace-nowrap">{meta.label}</span>
                  </div>
                  <div className="mt-1 text-sm font-semibold">{slot.doctor_name}</div>
                  <div className="text-xs opacity-80">
                    {slot.specialty} • Каб. {slot.room_number}
                  </div>
                </button>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
