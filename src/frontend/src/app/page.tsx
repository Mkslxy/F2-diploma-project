"use client";

import Link from "next/link";
import { Activity, Calendar, LockKeyhole, Shield, Sparkles, Stethoscope } from "lucide-react";
import { useAppSelector } from "@/store/hooks";

export default function HomePage() {
  const user = useAppSelector((s) => s.auth.user);

  const cards = [
    {
      title: "3-кроковий онлайн-запис (Hold Slot)",
      desc: "Атомарне утримання слота в Redis (TTL 420с) + транзакційне бронювання SELECT FOR UPDATE без Double-Booking.",
      href: "/booking",
      icon: Calendar,
    },
    {
      title: "Евристичне балансування навантаження",
      desc: "Інтелектуальний підбір слотів найменш завантажених лікарів та усунення порожніх часових вікон (FR-OPT).",
      href: "/booking",
      icon: Sparkles,
    },
    {
      title: "Робочий кабінет лікаря (FSM + AES-256)",
      desc: "Керування життєвим циклом прийому (SCHEDULED -> IN_PROGRESS -> COMPLETED / NO_SHOW) та шифрування нотаток.",
      href: "/doctor",
      icon: Stethoscope,
    },
    {
      title: "Аналітика, Heatmaps та Audit Logs",
      desc: "Асинхронно агрегована утилізація робочого часу в Celery, теплові карти клініки та звіт No-Show.",
      href: "/analytics",
      icon: Activity,
    },
  ];

  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-gradient-to-br from-medical-900 to-medical-700 p-6 text-white shadow-lg sm:p-10">
        <div className="max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-medium">
            <Shield className="h-3.5 w-3.5" />
            Спеціальність 121 / F2 • MedCenter Distributed MIS
          </div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-4xl">
            Розподілена інформаційно-аналітична система управління медичним центром
          </h1>
          <p className="text-sm text-sky-100 sm:text-base">
            Єдиний контур оперативного бронювання без колізій паралельного доступу, асинхронної
            аналітики Celery/Redis та рольового захисту медичних даних.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            {user ? (
              <Link
                href={user.role === "Doctor" ? "/doctor" : user.role === "ClinicManager" ? "/analytics" : "/booking"}
                className="rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-medical-900 shadow hover:bg-sky-50"
              >
                Перейти до робочої панелі ({user.role})
              </Link>
            ) : (
              <Link
                href="/login"
                className="inline-flex items-center gap-2 rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-medical-900 shadow hover:bg-sky-50"
              >
                <LockKeyhole className="h-4 w-4" />
                Увійти в систему
              </Link>
            )}
          </div>
        </div>
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        {cards.map((card) => {
          const Icon = card.icon;
          return (
            <Link
              key={card.title}
              href={card.href}
              className="group rounded-2xl border border-slate-200 bg-white p-6 shadow-sm transition hover:border-medical-600 hover:shadow-md"
            >
              <div className="mb-3 inline-flex rounded-xl bg-medical-50 p-2.5 text-medical-600 group-hover:bg-medical-600 group-hover:text-white">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="text-lg font-semibold text-slate-900">{card.title}</h2>
              <p className="mt-1.5 text-sm text-slate-600">{card.desc}</p>
            </Link>
          );
        })}
      </section>
    </div>
  );
}
