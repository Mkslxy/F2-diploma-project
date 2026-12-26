"use client";

import { FormEvent, useState } from "react";
import { useRouter } from "next/navigation";
import { KeyRound } from "lucide-react";
import { useAppDispatch } from "@/store/hooks";
import { setAccessToken, setUser } from "@/store/authSlice";
import { medcenterApi, useLazyGetCurrentUserQuery, useLoginMutation } from "@/store/medcenterApi";
import { UserRole, type ErrorResponse } from "@/types/api";

const DEMO_ACCOUNTS = [
  { label: "Пацієнт", email: "patient1@medcenter.local", role: UserRole.Patient },
  { label: "Реєстратор", email: "registrar@medcenter.local", role: UserRole.Registrar },
  { label: "Лікар", email: "doctor.cardio1@medcenter.local", role: UserRole.Doctor },
  { label: "Керівник", email: "manager@medcenter.local", role: UserRole.ClinicManager },
];

export default function LoginPage() {
  const router = useRouter();
  const dispatch = useAppDispatch();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [login, { isLoading }] = useLoginMutation();
  const [fetchMe] = useLazyGetCurrentUserQuery();

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    try {
      const tokenRes = await login({ email, password }).unwrap();
      dispatch(medcenterApi.util.resetApiState());
      dispatch(setAccessToken(tokenRes.access_token));
      const user = await fetchMe().unwrap();
      dispatch(setUser(user));

      if (user.role === UserRole.Doctor) router.push("/doctor");
      else if (user.role === UserRole.ClinicManager) router.push("/analytics");
      else router.push("/booking");
    } catch (err: unknown) {
      const apiErr = (err as { data?: ErrorResponse })?.data;
      setErrorMsg(apiErr?.message || "Не вдалося виконати вхід. Перевірте email і пароль.");
    }
  };

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8">
      <div className="mb-6 flex items-center gap-3">
        <div className="rounded-xl bg-medical-50 p-2.5 text-medical-600">
          <KeyRound className="h-6 w-6" />
        </div>
        <div>
          <h1 className="text-xl font-bold text-slate-900">Вхід у MedCenter</h1>
          <p className="text-xs text-slate-500">Захищена авторизація персоналу та пацієнтів</p>
        </div>
      </div>

      {errorMsg && (
        <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 p-3 text-sm text-rose-700">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit} className="space-y-4">
        <div>
          <label htmlFor="email" className="block text-sm font-medium text-slate-700">
            Email
          </label>
          <input
            id="email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="user@medcenter.local"
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-medical-600 focus:outline-none"
          />
        </div>

        <div>
          <label htmlFor="password" className="block text-sm font-medium text-slate-700">
            Пароль
          </label>
          <input
            id="password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="••••••••"
            className="mt-1 w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-medical-600 focus:outline-none"
          />
        </div>

        <button
          type="submit"
          disabled={isLoading}
          className="w-full rounded-xl bg-medical-600 py-2.5 text-sm font-semibold text-white hover:bg-medical-700 disabled:opacity-50"
        >
          {isLoading ? "Вхід..." : "Увійти"}
        </button>
      </form>

      <div className="mt-6 border-t border-slate-100 pt-4">
        <p className="mb-2 text-xs font-medium text-slate-500">Швидкий вхід (демо-акаунти):</p>
        <div className="grid grid-cols-2 gap-2">
          {DEMO_ACCOUNTS.map((acc) => (
            <button
              key={acc.email}
              type="button"
              onClick={() => {
                setEmail(acc.email);
                setPassword("MedCenter2026!");
              }}
              className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-left text-xs transition hover:border-medical-300 hover:bg-slate-50"
            >
              <div className="font-semibold text-slate-800">{acc.label}</div>
              <div className="truncate text-[11px] text-slate-500">{acc.email}</div>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
