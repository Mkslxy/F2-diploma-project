import {
  BaseQueryFn,
  FetchArgs,
  FetchBaseQueryError,
  createApi,
  fetchBaseQuery,
} from "@reduxjs/toolkit/query/react";
import type { RootState } from "./store";
import { clearSession, setAccessToken } from "./authSlice";
import type {
  Appointment,
  AppointmentStatus,
  AuditActionType,
  AuditLogEntry,
  CurrentUserResponse,
  Department,
  Doctor,
  HeatmapResponse,
  HoldSlotResponse,
  NoShowAnalyticsResponse,
  PaginatedResponse,
  Patient,
  RecommendedSlot,
  Room,
  ScheduleSlot,
  SlotStatus,
  TokenObtainRequest,
  TokenObtainResponse,
  WorkloadMetric,
} from "@/types/api";

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost/api/v1";

const rawBaseQuery = fetchBaseQuery({
  baseUrl: API_BASE_URL,
  credentials: "include",
  prepareHeaders: (headers, { getState }) => {
    const token = (getState() as RootState).auth.accessToken;
    if (token) {
      headers.set("Authorization", `Bearer ${token}`);
    }
    return headers;
  },
});

const baseQueryWithReauth: BaseQueryFn<string | FetchArgs, unknown, FetchBaseQueryError> = async (
  args,
  api,
  extraOptions
) => {
  let result = await rawBaseQuery(args, api, extraOptions);

  if (result.error && result.error.status === 401) {
    const refreshResult = await rawBaseQuery(
      { url: "/auth/refresh", method: "POST" },
      api,
      extraOptions
    );
    if (refreshResult.data) {
      const tokenData = refreshResult.data as TokenObtainResponse;
      api.dispatch(setAccessToken(tokenData.access_token));
      result = await rawBaseQuery(args, api, extraOptions);
    } else {
      api.dispatch(clearSession());
    }
  }
  return result;
};

export const medcenterApi = createApi({
  reducerPath: "medcenterApi",
  baseQuery: baseQueryWithReauth,
  tagTypes: ["Slots", "Recommendations", "Appointments", "Analytics", "Structure", "AuditLogs"],
  endpoints: (builder) => ({
    login: builder.mutation<TokenObtainResponse, TokenObtainRequest>({
      query: (body) => ({ url: "/auth/token", method: "POST", body }),
    }),
    logout: builder.mutation<void, void>({
      query: () => ({ url: "/auth/logout", method: "POST" }),
    }),
    getCurrentUser: builder.query<CurrentUserResponse, void>({
      query: () => "/auth/me",
    }),

    getDepartments: builder.query<PaginatedResponse<Department>, { page?: number; limit?: number } | void>({
      query: (params) => ({ url: "/departments", params: params || {} }),
      providesTags: ["Structure"],
    }),
    createDepartment: builder.mutation<Department, { name: string; description?: string }>({
      query: (body) => ({ url: "/departments", method: "POST", body }),
      invalidatesTags: ["Structure"],
    }),
    getRooms: builder.query<PaginatedResponse<Room>, { department_id?: string; limit?: number } | void>({
      query: (params) => ({ url: "/rooms", params: params || {} }),
      providesTags: ["Structure"],
    }),
    createRoom: builder.mutation<Room, { room_number: string; department_id: string; floor: number }>({
      query: (body) => ({ url: "/rooms", method: "POST", body }),
      invalidatesTags: ["Structure"],
    }),
    getDoctors: builder.query<PaginatedResponse<Doctor>, { specialty?: string; limit?: number } | void>({
      query: (params) => ({ url: "/doctors", params: params || {} }),
      providesTags: ["Structure"],
    }),
    getPatients: builder.query<
      PaginatedResponse<Patient>,
      { search?: string; page?: number; limit?: number } | void
    >({
      query: (params) => ({ url: "/patients", params: params || {} }),
      providesTags: ["Structure"],
    }),
    createDoctor: builder.mutation<
      Doctor,
      {
        email: string;
        password: string;
        full_name: string;
        specialty: string;
        room_number: string;
        department_id?: string;
        room_id?: string;
        default_slot_minutes?: number;
        buffer_minutes?: number;
      }
    >({
      query: (body) => ({ url: "/doctors", method: "POST", body }),
      invalidatesTags: ["Structure"],
    }),
    generateDoctorSlots: builder.mutation<
      { doctor_id: string; created_count: number; skipped_count: number },
      {
        doctor_id: string;
        start_date: string;
        end_date: string;
        work_start_hour: number;
        work_end_hour: number;
        break_start_hour?: number | null;
        break_end_hour?: number | null;
        slot_minutes: number;
        buffer_minutes: number;
        exclude_weekends: boolean;
      }
    >({
      query: ({ doctor_id, ...body }) => ({
        url: `/doctors/${doctor_id}/slots/generate`,
        method: "POST",
        body,
      }),
      invalidatesTags: ["Slots", "Recommendations"],
    }),

    getScheduleSlots: builder.query<
      PaginatedResponse<ScheduleSlot>,
      {
        doctor_id?: string;
        specialty?: string;
        status?: SlotStatus;
        start_date: string;
        end_date: string;
        page?: number;
        limit?: number;
      }
    >({
      query: (params) => ({ url: "/schedule/slots", params }),
      providesTags: ["Slots"],
    }),
    getSlotRecommendations: builder.query<
      { items: RecommendedSlot[] },
      { specialty?: string; doctor_id?: string; start_date: string; end_date: string; limit?: number }
    >({
      query: (params) => ({ url: "/schedule/recommendations", params }),
      providesTags: ["Recommendations"],
    }),
    holdScheduleSlot: builder.mutation<HoldSlotResponse, { slot_id: string; patient_id: string }>({
      query: ({ slot_id, patient_id }) => ({
        url: `/schedule/slots/${slot_id}/hold`,
        method: "POST",
        body: { patient_id },
      }),
      invalidatesTags: ["Slots", "Recommendations"],
    }),

    getAppointments: builder.query<
      PaginatedResponse<Appointment>,
      { status?: AppointmentStatus; doctor_id?: string; page?: number; limit?: number } | void
    >({
      query: (params) => ({ url: "/appointments", params: params || {} }),
      providesTags: ["Appointments"],
    }),
    createAppointment: builder.mutation<
      Appointment,
      { slot_id: string; patient_id: string; visit_reason: string }
    >({
      query: (body) => ({ url: "/appointments", method: "POST", body }),
      invalidatesTags: ["Slots", "Recommendations", "Appointments", "Analytics", "AuditLogs"],
    }),
    updateAppointmentStatus: builder.mutation<
      Appointment,
      {
        appointment_id: string;
        new_status: AppointmentStatus;
        medical_notes?: string;
        cancellation_reason?: string;
      }
    >({
      query: ({ appointment_id, ...body }) => ({
        url: `/appointments/${appointment_id}/status`,
        method: "PATCH",
        body,
      }),
      invalidatesTags: ["Slots", "Recommendations", "Appointments", "Analytics", "AuditLogs"],
    }),
    rescheduleAppointment: builder.mutation<
      Appointment,
      { appointment_id: string; target_slot_id: string; reason?: string }
    >({
      query: ({ appointment_id, ...body }) => ({
        url: `/appointments/${appointment_id}/reschedule`,
        method: "POST",
        body,
      }),
      invalidatesTags: ["Slots", "Recommendations", "Appointments", "Analytics", "AuditLogs"],
    }),

    getWorkloadAnalytics: builder.query<
      PaginatedResponse<WorkloadMetric>,
      { doctor_id?: string; start_date: string; end_date: string; page?: number; limit?: number }
    >({
      query: (params) => ({ url: "/analytics/workload", params }),
      providesTags: ["Analytics"],
    }),
    getWorkloadHeatmap: builder.query<
      HeatmapResponse,
      { department_id?: string; start_date: string; end_date: string }
    >({
      query: (params) => ({ url: "/analytics/heatmap", params }),
      providesTags: ["Analytics"],
    }),
    getNoShowAnalytics: builder.query<
      NoShowAnalyticsResponse,
      { start_date: string; end_date: string }
    >({
      query: (params) => ({ url: "/analytics/no-show", params }),
      providesTags: ["Analytics"],
    }),
    getAuditLogs: builder.query<
      PaginatedResponse<AuditLogEntry>,
      { action_type?: AuditActionType; limit?: number } | void
    >({
      query: (params) => ({ url: "/audit-logs", params: params || {} }),
      providesTags: ["AuditLogs"],
    }),
  }),
});

export const {
  useLoginMutation,
  useLogoutMutation,
  useLazyGetCurrentUserQuery,
  useGetCurrentUserQuery,
  useGetDepartmentsQuery,
  useCreateDepartmentMutation,
  useGetRoomsQuery,
  useCreateRoomMutation,
  useGetDoctorsQuery,
  useGetPatientsQuery,
  useCreateDoctorMutation,
  useGenerateDoctorSlotsMutation,
  useGetScheduleSlotsQuery,
  useGetSlotRecommendationsQuery,
  useHoldScheduleSlotMutation,
  useGetAppointmentsQuery,
  useCreateAppointmentMutation,
  useUpdateAppointmentStatusMutation,
  useRescheduleAppointmentMutation,
  useGetWorkloadAnalyticsQuery,
  useGetWorkloadHeatmapQuery,
  useGetNoShowAnalyticsQuery,
  useGetAuditLogsQuery,
} = medcenterApi;
