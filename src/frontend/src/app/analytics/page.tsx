"use client";

import { useState } from "react";
import { BarChart3, Flame, UserMinus } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import {
  useGetNoShowAnalyticsQuery,
  useGetWorkloadAnalyticsQuery,
  useGetWorkloadHeatmapQuery,
} from "@/store/medcenterApi";

const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Нд"];

function todayIso(offset = 0): string {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
}

export default function AnalyticsDashboardPage() {
  const user = useAppSelector((s) => s.auth.user);
  const [startDate, setStartDate] = useState(todayIso(0));
  const [endDate, setEndDate] = useState(todayIso(6));

  const isManager = user?.role === "ClinicManager";
  const canViewWorkload = user?.role === "Doctor" || isManager;

  const { data: workload } = useGetWorkloadAnalyticsQuery(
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

  if (!canViewWorkload) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-6 text-sm text-slate-600">
        Аналітика завантаженості доступна ролям Doctor та ClinicManager.
      </div>
    );
  }

  const cellsMap = new Map<string, number>();
  (heatmap?.cells || []).forEach((c) => {
    cellsMap.set(`${c.weekday}-${c.hour}`, c.utilization_rate);
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Аналітика завантаженості спеціалістів</h1>
          <p className="text-sm text-slate-600">
            Дані агрегуються фоновими воркерами Celery та кешуються у Redis (TTL 1800 с)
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

      {/* Workload Metrics Table */}
      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
        <div className="mb-4 flex items-center gap-2 font-bold text-slate-900">
          <BarChart3 className="h-5 w-5 text-medical-600" />
          <h2>Коефіцієнт утилізації робочого часу лікарів (FR-ANL-01)</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 text-xs uppercase text-slate-500">
                <th className="py-2 pr-4">Лікар</th>
                <th className="py-2 pr-4">Спеціальність</th>
                <th className="py-2 pr-4">Дата</th>
                <th className="py-2 pr-4">Зайнято / Фонд (хв)</th>
                <th className="py-2 pr-4">Простій (хв)</th>
                <th className="py-2">Утилізація</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {(workload?.items || []).map((row) => {
                const pct = Math.round(row.utilization_rate * 100);
                return (
                  <tr key={row.id}>
                    <td className="py-2.5 pr-4 font-medium">{row.doctor_name || row.doctor_id}</td>
                    <td className="py-2.5 pr-4 text-slate-600">{row.specialty || "—"}</td>
                    <td className="py-2.5 pr-4">{row.report_date}</td>
                    <td className="py-2.5 pr-4">
                      {row.total_booked_minutes} / {row.total_available_minutes}
                    </td>
                    <td className="py-2.5 pr-4 text-slate-600">{row.idle_minutes}</td>
                    <td className="py-2.5">
                      <div className="flex items-center gap-2">
                        <div className="h-2.5 w-28 overflow-hidden rounded-full bg-slate-100">
                          <div className="h-full bg-medical-600" style={{ width: `${pct}%` }} />
                        </div>
                        <span className="text-xs font-semibold">{pct}%</span>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>

      {isManager && (
        <div className="grid gap-6 lg:grid-cols-2">
          {/* Heatmap (FR-ANL-02) */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center gap-2 font-bold text-slate-900">
              <Flame className="h-5 w-5 text-amber-500" />
              <h2>Теплова карта пікових годин (FR-ANL-02)</h2>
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
                  {[9, 10, 11, 12, 14, 15, 16].map((hour) => (
                    <tr key={hour}>
                      <td className="py-1 text-left font-medium text-slate-600">{hour}:00</td>
                      {WEEKDAYS.map((_, idx) => {
                        const rate = cellsMap.get(`${idx + 1}-${hour}`) ?? 0;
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
                            <div className={`rounded py-1 font-semibold ${bg}`}>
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

          {/* No-Show Stats (FR-ANL-03) */}
          <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
            <div className="mb-4 flex items-center gap-2 font-bold text-slate-900">
              <UserMinus className="h-5 w-5 text-rose-500" />
              <h2>Аналітика неявок (No-Show) та скасувань (FR-ANL-03)</h2>
            </div>
            <div className="space-y-3">
              {(noShow?.items || []).map((item) => (
                <div key={item.specialty} className="rounded-xl border border-slate-100 bg-slate-50 p-3">
                  <div className="flex items-center justify-between text-sm font-semibold">
                    <span>{item.specialty}</span>
                    <span className="text-rose-700">No-Show: {Math.round(item.no_show_rate * 100)}%</span>
                  </div>
                  <div className="mt-1 text-xs text-slate-600">
                    Усього візитів: {item.total_appointments} • Неявки: {item.no_show_count} • Скасовано: {item.cancelled_count}
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>
      )}
    </div>
  );
}
