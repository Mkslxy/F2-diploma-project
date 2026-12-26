"use client";

import Link from "next/link";
import { Activity, Calendar, LockKeyhole, Shield, Sparkles, Stethoscope } from "lucide-react";
import { useAppSelector } from "@/store/hooks";
import { UserRole } from "@/types/enums";
import { getRoleMeta } from "@/lib/enums";

export default function HomePage() {
  const user = useAppSelector((s) => s.auth.user);

  const cards = [
    {
      title: "Швидкий онлайн-запис у 3 кроки",
      desc: "Атомарне тимчасове бронювання слота на 7 хвилин із гарантованим захистом від подвійного запису.",
      href: "/booking",
      icon: Calendar,
    },
    {
      title: "Розумний підбір часу візиту",
      desc: "Автоматичні рекомендації вільних слотів із балансуванням навантаження між лікарями та мінімізацією пауз.",
      href: "/booking",
      icon: Sparkles,
    },
    {
      title: "Робочий кабінет лікаря",
      desc: "Контрольоване ведення статусів прийому (Заплановано → Триває прийом → Завершено / Неявка) із захистом нотаток.",
      href: "/doctor",
      icon: Stethoscope,
    },
    {
      title: "Аналітика, теплові карти та аудит",
      desc: "Агрегована завантаженість спеціалістів, карта пікових годин, статистика неявок та прозорий журнал подій.",
      href: "/analytics",
      icon: Activity,
    },
  ];

  const workspaceHref =
    user?.role === UserRole.Doctor
      ? "/doctor"
      : user?.role === UserRole.ClinicManager
      ? "/analytics"
      : "/booking";

  return (
    <div className="space-y-8">
      <section className="rounded-2xl bg-gradient-to-br from-medical-900 to-medical-700 p-6 text-white shadow-lg sm:p-10">
        <div className="max-w-3xl space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full bg-white/15 px-3 py-1 text-xs font-medium">
            <Shield className="h-3.5 w-3.5" />
            Медична інформаційна система • MedCenter
          </div>
          <h1 className="text-2xl font-bold tracking-tight sm:text-4xl">
            Розподілена інформаційно-аналітична система управління медичним центром
          </h1>
          <p className="text-sm text-sky-100 sm:text-base">
            Єдиний простір для точного планування візитів без накладок, управління клінічними
            прийомами, аналітики навантаження та захисту персональних даних.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            {user ? (
              <Link
                href={workspaceHref}
                className="rounded-xl bg-white px-5 py-2.5 text-sm font-semibold text-medical-900 shadow hover:bg-sky-50"
              >
                Перейти до робочої панелі ({getRoleMeta(user.role).label})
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
