"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Activity, Building2, Calendar, ClipboardList, LogOut, ShieldCheck, Stethoscope } from "lucide-react";
import { useAppDispatch, useAppSelector } from "@/store/hooks";
import { clearSession } from "@/store/authSlice";
import { medcenterApi, useLogoutMutation } from "@/store/medcenterApi";
import { UserRole } from "@/types/enums";
import { RoleBadge } from "@/components/StatusBadge";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const dispatch = useAppDispatch();
  const user = useAppSelector((s) => s.auth.user);
  const [logout] = useLogoutMutation();

  const handleLogout = async () => {
    try {
      await logout().unwrap();
    } catch {
      // ignore network error on logout
    }
    dispatch(clearSession());
    dispatch(medcenterApi.util.resetApiState());
    router.push("/login");
  };

  const navItems = [
    {
      href: "/booking",
      label: "Онлайн-запис",
      icon: Calendar,
      roles: [UserRole.Patient, UserRole.Registrar, UserRole.ClinicManager],
    },
    {
      href: "/appointments",
      label: "Візити",
      icon: ClipboardList,
      roles: [UserRole.Patient, UserRole.Registrar, UserRole.ClinicManager],
    },
    {
      href: "/doctor",
      label: "Кабінет лікаря",
      icon: Stethoscope,
      roles: [UserRole.Doctor, UserRole.ClinicManager],
    },
    {
      href: "/analytics",
      label: "Аналітика",
      icon: Activity,
      roles: [UserRole.Doctor, UserRole.ClinicManager],
    },
    {
      href: "/admin",
      label: "Структура & Аудит",
      icon: Building2,
      roles: [UserRole.ClinicManager],
    },
  ].filter((item) => !user || item.roles.includes(user.role));

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2 px-4 py-2.5 sm:px-6 lg:px-8">
          <Link href="/" className="flex shrink-0 items-center gap-2 font-bold text-medical-900">
            <ShieldCheck className="h-5 w-5 text-medical-600" />
            <span>MedCenter</span>
            <span className="hidden rounded bg-medical-50 px-2 py-0.5 text-[11px] font-medium text-medical-700 xl:inline">
              МІС Клініки
            </span>
          </Link>

          <div className="flex shrink-0 items-center gap-2 lg:order-3">
            {user ? (
              <>
                <div className="flex items-center gap-2">
                  <span className="hidden max-w-[160px] truncate text-xs font-semibold text-slate-800 sm:inline">
                    {user.full_name || user.email}
                  </span>
                  <RoleBadge role={user.role} size="sm" />
                </div>
                <button
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Вийти</span>
                </button>
              </>
            ) : (
              <Link
                href="/login"
                className="rounded-lg bg-medical-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-medical-700 sm:text-sm"
              >
                Увійти
              </Link>
            )}
          </div>

          <nav className="order-3 flex w-full flex-wrap items-center gap-1 border-t border-slate-100 pt-2 lg:order-2 lg:w-auto lg:border-t-0 lg:pt-0">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium whitespace-nowrap transition sm:text-sm ${
                    active
                      ? "bg-medical-600 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5 shrink-0 sm:h-4 sm:w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</main>
    </div>
  );
}
