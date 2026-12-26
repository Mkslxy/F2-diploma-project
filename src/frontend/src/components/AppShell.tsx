"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { Activity, Calendar, ClipboardList, LogOut, ShieldCheck, Stethoscope, Building2 } from "lucide-react";
import { useAppDispatch, useAppSelector } from "@/store/hooks";
import { clearSession } from "@/store/authSlice";
import { medcenterApi, useLogoutMutation } from "@/store/medcenterApi";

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
    { href: "/booking", label: "Онлайн-запис", icon: Calendar, roles: ["Patient", "Registrar", "ClinicManager"] },
    { href: "/appointments", label: "Візити", icon: ClipboardList, roles: ["Patient", "Registrar", "ClinicManager"] },
    { href: "/doctor", label: "Кабінет лікаря", icon: Stethoscope, roles: ["Doctor", "ClinicManager"] },
    { href: "/analytics", label: "Аналітика & Heatmaps", icon: Activity, roles: ["Doctor", "ClinicManager"] },
    { href: "/admin", label: "Структура & Аудит", icon: Building2, roles: ["ClinicManager"] },
  ].filter((item) => !user || item.roles.includes(user.role));

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <header className="sticky top-0 z-20 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6 lg:px-8">
          <Link href="/" className="flex items-center gap-2 font-bold text-medical-900">
            <ShieldCheck className="h-6 w-6 text-medical-600" />
            <span>MedCenter</span>
            <span className="hidden rounded bg-medical-50 px-2 py-0.5 text-xs font-medium text-medical-700 sm:inline">
              F2 Distributed MIS
            </span>
          </Link>

          <nav className="flex flex-wrap items-center gap-1 sm:gap-2">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = pathname === item.href;
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
                    active
                      ? "bg-medical-600 text-white"
                      : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                  }`}
                >
                  <Icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </Link>
              );
            })}
          </nav>

          <div className="flex items-center gap-3">
            {user ? (
              <>
                <div className="hidden text-right text-xs md:block">
                  <div className="font-semibold text-slate-800">{user.full_name || user.email}</div>
                  <div className="text-slate-500">Роль: {user.role}</div>
                </div>
                <button
                  onClick={handleLogout}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  Вийти
                </button>
              </>
            ) : (
              <Link
                href="/login"
                className="rounded-lg bg-medical-600 px-3.5 py-1.5 text-sm font-semibold text-white hover:bg-medical-700"
              >
                Увійти
              </Link>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8">{children}</main>
    </div>
  );
}
