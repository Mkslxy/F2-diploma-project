import { render, screen, fireEvent } from "@testing-library/react";
import { Provider } from "react-redux";
import { makeStore } from "@/store/store";
import { clearSession, setAccessToken, setUser } from "@/store/authSlice";
import { HoldTimerBadge } from "@/components/HoldTimerBadge";
import { AppShell } from "@/components/AppShell";
import LoginPage from "@/app/login/page";
import BookingPage from "@/app/booking/page";
import AnalyticsDashboardPage from "@/app/analytics/page";

jest.mock("next/navigation", () => ({
  useRouter: () => ({ push: jest.fn() }),
  usePathname: () => "/booking",
}));

describe("MedCenter Frontend Core", () => {
  it("manages auth slice state in memory without persisting tokens", () => {
    const store = makeStore();
    store.dispatch(setAccessToken("rs256.jwt.token"));
    store.dispatch(
      setUser({
        id: "u1",
        email: "patient@medcenter.local",
        role: "Patient",
        patient_id: "p1",
        doctor_id: null,
        full_name: "Test Patient",
      })
    );

    expect(store.getState().auth.accessToken).toBe("rs256.jwt.token");
    expect(store.getState().auth.user?.role).toBe("Patient");

    store.dispatch(clearSession());
    expect(store.getState().auth.accessToken).toBeNull();
    expect(store.getState().auth.user).toBeNull();
  });

  it("renders HoldTimerBadge countdown for 7-minute Redis soft lock", () => {
    const futureIso = new Date(Date.now() + 420 * 1000).toISOString();
    render(<HoldTimerBadge expiresAtIso={futureIso} />);
    const timer = screen.getByTestId("hold-timer");
    expect(timer).toHaveTextContent(/Резерв слота: 0[67]:/);
  });

  it("fills demo account credentials on login page", () => {
    const store = makeStore();
    render(
      <Provider store={store}>
        <LoginPage />
      </Provider>
    );

    fireEvent.click(screen.getByText("Керівник"));
    expect(screen.getByLabelText("Email")).toHaveValue("manager@medcenter.local");
    expect(screen.getByLabelText("Пароль")).toHaveValue("MedCenter2026!");
  });

  it("enforces RBAC links in AppShell and guards Booking/Analytics routes", () => {
    const store = makeStore();
    store.dispatch(
      setUser({
        id: "u2",
        email: "patient@medcenter.local",
        role: "Patient",
        patient_id: "p2",
        doctor_id: null,
        full_name: "Patient Two",
      })
    );

    render(
      <Provider store={store}>
        <AppShell>
          <AnalyticsDashboardPage />
        </AppShell>
      </Provider>
    );

    expect(screen.getByText("Онлайн-запис")).toBeInTheDocument();
    expect(screen.queryByText("Структура & Аудит")).not.toBeInTheDocument();
    expect(
      screen.getByText("Аналітика завантаженості доступна ролям Doctor та ClinicManager.")
    ).toBeInTheDocument();

    const anonStore = makeStore();
    render(
      <Provider store={anonStore}>
        <BookingPage />
      </Provider>
    );
    expect(
      screen.getByText("Для перегляду розкладу та бронювання необхідно увійти в систему.")
    ).toBeInTheDocument();
  });
});
