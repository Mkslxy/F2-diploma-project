import { createSlice, PayloadAction } from "@reduxjs/toolkit";
import type { CurrentUserResponse } from "@/types/api";

export interface AuthState {
  accessToken: string | null;
  user: CurrentUserResponse | null;
  initialized: boolean;
}

const initialState: AuthState = {
  accessToken: null,
  user: null,
  initialized: false,
};

const authSlice = createSlice({
  name: "auth",
  initialState,
  reducers: {
    setAccessToken(state, action: PayloadAction<string | null>) {
      state.accessToken = action.payload;
    },
    setUser(state, action: PayloadAction<CurrentUserResponse | null>) {
      state.user = action.payload;
      state.initialized = true;
    },
    setInitialized(state, action: PayloadAction<boolean>) {
      state.initialized = action.payload;
    },
    clearSession(state) {
      state.accessToken = null;
      state.user = null;
      state.initialized = true;
    },
  },
});

export const { setAccessToken, setUser, setInitialized, clearSession } = authSlice.actions;
export default authSlice.reducer;
