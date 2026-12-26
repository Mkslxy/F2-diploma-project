"use client";

import { useEffect, useRef } from "react";
import { Provider } from "react-redux";
import { AppStore, makeStore } from "@/store/store";
import { clearSession, setAccessToken, setUser } from "@/store/authSlice";
import { useAppDispatch, useAppSelector } from "@/store/hooks";
import type { CurrentUserResponse, TokenObtainResponse } from "@/types/api";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost/api/v1";

function AuthBootstrap({ children }: { children: React.ReactNode }) {
  const dispatch = useAppDispatch();
  const initialized = useAppSelector((s) => s.auth.initialized);

  useEffect(() => {
    if (initialized) return;
    let active = true;

    async function trySilentRestore() {
      try {
        const refreshRes = await fetch(`${API_BASE_URL}/auth/refresh`, {
          method: "POST",
          credentials: "include",
        });
        if (!refreshRes.ok) {
          if (active) dispatch(clearSession());
          return;
        }
        const tokenData = (await refreshRes.json()) as TokenObtainResponse;
        if (!active) return;
        dispatch(setAccessToken(tokenData.access_token));

        const meRes = await fetch(`${API_BASE_URL}/auth/me`, {
          headers: { Authorization: `Bearer ${tokenData.access_token}` },
          credentials: "include",
        });
        if (meRes.ok && active) {
          const userData = (await meRes.json()) as CurrentUserResponse;
          dispatch(setUser(userData));
        } else if (active) {
          dispatch(clearSession());
        }
      } catch {
        if (active) dispatch(clearSession());
      }
    }

    trySilentRestore();
    return () => {
      active = false;
    };
  }, [dispatch, initialized]);

  return <>{children}</>;
}

export function Providers({ children }: { children: React.ReactNode }) {
  const storeRef = useRef<AppStore>();
  if (!storeRef.current) {
    storeRef.current = makeStore();
  }
  return (
    <Provider store={storeRef.current}>
      <AuthBootstrap>{children}</AuthBootstrap>
    </Provider>
  );
}
