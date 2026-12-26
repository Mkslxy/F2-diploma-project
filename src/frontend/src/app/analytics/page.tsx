"use client";

import { useMemo, useState } from "react";
import { BarChart3, Flame, UserMinus } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useGetNoShowAnalyticsQuery,
  useGetWorkloadAnalyticsQuery,
  useGetWorkloadHeatmapQuery,
} from "@/store/medcenterApi";
import { UserRole } from "@/types/enums";

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"];
const DEFAULT_HOURS = [9, 10, 11, 12, 13, 14, 15, 16];

function todayIso(offset = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
}

export default function AnalyticsDashboardPage() {
  const user = useAppSelector((s) => s.auth.user);
  const [startDate, setStartDate] = useState(todayIso(0));
  const [endDate, setEndDate] = useState(todayIso(6));

  const isManager = user?.role === UserRole.ClinicManager;
  const canViewWorkload = user?.role === UserRole.Doctor || isManager;

  const { data: workload, isLoading: workloadLoading } = useGetWorkloadAnalyticsQuery(
    { start_date: startDate, end_date: endDate, limit: 50 },
    { skip: !canViewWorkload }
  );
  const { data: heatmap } = useGetWorkloadHeatmapQuery(
    { start_date: startDate, end_date: endDate },
    { skip: !isManager }
  );
  const { data: noShow } = useGetNoShowAnalyticsQuery(
    { start_date: startDate, end_date: endDate },
    { skip: !isManager }
  );

  const { cellsMap, hours } = useMemo(() => {
    const map = new Map<string, { rate: number; booked: number; total: number }>();
    const hourSet = new Set<number>(DEFAULT_HOURS);
    (heatmap?.cells || []).forEach((c) => {
      map.set(`${c.weekday}-${c.hour}`, {
        rate: c.utilization_rate,
        booked: c.booked_slots,
        total: c.total_slots,
      });
      hourSet.add(c.hour);
    });
    return {
      cellsMap: map,
      hours: Array.from(hourSet).sort((a, b) => a - b),
    };
  }, [heatmap]);

  if (!canViewWorkload) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Аналітика завантаженості доступна лише для ролей «Лікар» та «Керівник клініки».
      </div>
    );
  }

  const workloadItems = workload?.items || [];
  const noShowItems = noShow?.items || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Аналітика завантаженості спеціалістів</h1>
          <p className="text-sm text-slate-600">
            Оперативна статистика використання робочого часу, пікового попиту та дисципліни візитів
          </p>
        </div>
        <div className="flex gap-2">
          <input
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          />
          <input
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-sm"
          />
        </div>
      </div>

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2 font-bold text-slate-900">
          <BarChart3 className="h-5 w-5 text-medical-600" />
          <h2>Утилізація робочого часу лікарів</h2>
        </div>
        {workloadLoading ? (
          <p className="text-sm text-slate-500">Завантаження показників...</p>
        ) : workloadItems.length === 0 ? (
          <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
            За обраний період дані щодо навантаження лікарів відсутні.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs sm:text-sm">
              <thead>
                <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                  <th className="py-2 pr-3 whitespace-nowrap">Лікар</th>
                  <th className="py-2 pr-3 whitespace-nowrap">Дата</th>
                  <th className="py-2 pr-3 whitespace-nowrap">Зайнято / Фонд</th>
                  <th className="py-2 pr-3 whitespace-nowrap">Простій</th>
                  <th className="py-2 whitespace-nowrap">Утилізація</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {workloadItems.map((row) => {
                  const pct = Math.round(row.utilization_rate * 100);
                  return (
                    <tr key={row.id}>
                      <td className="py-2.5 pr-3">
                        <div className="font-medium text-slate-900">{row.doctor_name || row.doctor_id}</div>
                        {row.specialty && (
                          <div className="text-xs text-slate-500">{row.specialty}</div>
                        )}
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap tabular-nums text-slate-700">
                        {row.report_date}
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap tabular-nums text-slate-700">
                        {row.total_booked_minutes} / {row.total_available_minutes} хв
                      </td>
                      <td className="py-2.5 pr-3 whitespace-nowrap tabular-nums text-slate-600">
                        {row.idle_minutes} хв
                      </td>
                      <td className="py-2.5 whitespace-nowrap">
                        <div className="flex items-center gap-2">
                          <div className="h-2.5 w-20 overflow-hidden rounded-full bg-slate-100">
                            <div className="h-full bg-medical-600" style={{ width: `${pct}%` }} />
                          </div>
                          <span className="text-xs font-semibold tabular-nums">{pct}%</span>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {isManager && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 font-bold text-slate-900">
                <Flame className="h-5 w-5 text-amber-500" />
                <h2>Теплова карта пікових годин</h2>
              </div>
              <div className="flex items-center gap-2 text-[11px] text-slate-500">
                <span className="inline-flex items-center gap-1">
                  <span className="h-2.5 w-2.5 rounded bg-emerald-200" /> Низьке
                </span>
                <span className="inline-flex items-center gap-1">
                  <span className="h-2.5 w-2.5 rounded bg-amber-400" /> Середнє
                </span>
                <span className="inline-flex items-center gap-1">
                  <span className="h-2.5 w-2.5 rounded bg-rose-500" /> Пік (&ge;75%)
                </span>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-center text-xs">
                <thead>
                  <tr>
                    <th className="py-1 text-left text-slate-500">Година</th>
                    {WEEKDAYS.map((d) => (
                      <th key={d} className="py-1 font-semibold text-slate-600">{d}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {hours.map((hour) => (
                    <tr key={hour}>
                      <td className="py-1 text-left font-medium text-slate-600 whitespace-nowrap tabular-nums">
                        {String(hour).padStart(2, "0")}:00
                      </td>
                      {WEEKDAYS.map((_, idx) => {
                        const cell = cellsMap.get(`${idx + 1}-${hour}`);
                        const rate = cell?.rate ?? 0;
                        const bg =
                          rate >= 0.75
                            ? "bg-rose-500 text-white"
                            : rate >= 0.4
                            ? "bg-amber-400 text-slate-900"
                            : rate > 0
                            ? "bg-emerald-200 text-emerald-950"
                            : "bg-slate-100 text-slate-400";
                        return (
                          <td key={idx} className="p-0.5">
                            <div
                              title={
                                cell
                                  ? `Зайнято ${cell.booked} з ${cell.total} слотів`
                                  : "Немає активних слотів"
                              }
                              className={`rounded py-1 font-semibold tabular-nums ${bg}`}
                            >
                              {Math.round(rate * 100)}%
                            </div>
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center gap-2 font-bold text-slate-900">
              <UserMinus className="h-5 w-5 text-rose-500" />
              <h2>Статистика неявок та скасувань</h2>
            </div>
            {noShowItems.length === 0 ? (
              <p className="rounded-xl bg-slate-50 p-4 text-sm text-slate-500">
                За обраний період немає записів для аналізу неявок.
              </p>
            ) : (
              <div className="space-y-3">
                {noShowItems.map((item) => (
                  <div key={item.specialty} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                    <div className="flex items-center justify-between text-sm font-semibold">
                      <span>{item.specialty}</span>
                      <span className="rounded-full border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700">
                        Неявки: {Math.round(item.no_show_rate * 100)}%
                      </span>
                    </div>
                    <div className="mt-1.5 text-xs text-slate-600">
                      Усього візитів: {item.total_appointments} • Неявки: {item.no_show_count} • Скасовано: {item.cancelled_count}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
