import { fireEvent, render, screen } from "@testing-library/react";
import { Provider } from "react-redux";
import { makeStore } from "@/store/store";
import { clearSession, setAccessToken, setUser } from "@/store/authSlice";
import { HoldTimerBadge } from "@/components/HoldTimerBadge";
import { AppShell } from "@/components/AppShell";
import {
  AuditActionBadge,
  AuditTransitionCell,
  RoleBadge,
} from "@/components/StatusBadge";
import LoginPage from "@/app/login/page";
import BookingPage from "@/app/booking/page";
import AnalyticsDashboardPage from "@/app/analytics/page";
import { AppointmentStatus, AuditActionType, UserRole } from "@/types/enums";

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
        role: UserRole.Patient,
        patient_id: "p1",
        doctor_id: null,
        full_name: "Test Patient",
      })
    );

    expect(store.getState().auth.accessToken).toBe("rs256.jwt.token");
    expect(store.getState().auth.user?.role).toBe(UserRole.Patient);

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
        role: UserRole.Patient,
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
      screen.getByText(
        "Аналітика завантаженості доступна лише для ролей «Лікар» та «Керівник клініки»."
      )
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

  it("renders localized enum badges and clean audit transitions without raw codes", () => {
    render(
      <div>
        <RoleBadge role={UserRole.ClinicManager} />
        <AuditActionBadge action={AuditActionType.STATUS_CHANGED} />
        <AuditTransitionCell
          oldStatus={AppointmentStatus.IN_PROGRESS}
          newStatus={AppointmentStatus.COMPLETED}
        />
        <AuditTransitionCell oldStatus={null} newStatus={AppointmentStatus.SCHEDULED} />
      </div>
    );

    expect(screen.getByText("Керівник клініки")).toBeInTheDocument();
    expect(screen.getByText("Зміна статусу")).toBeInTheDocument();
    expect(screen.getByText("Триває прийом")).toBeInTheDocument();
    expect(screen.getByText("Завершено")).toBeInTheDocument();
    expect(screen.getByText("Заплановано")).toBeInTheDocument();
    expect(screen.queryByText("STATUS_CHANGED")).not.toBeInTheDocument();
    expect(screen.queryByText("— → SCHEDULED")).not.toBeInTheDocument();
  });
});
