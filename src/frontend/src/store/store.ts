import { configureStore } from "@reduxjs/toolkit";
import authReducer from "./authSlice";
import { medcenterApi } from "./medcenterApi";

export function makeStore() {
  return configureStore({
    reducer: {
      auth: authReducer,
      [medcenterApi.reducerPath]: medcenterApi.reducer,
    },
    middleware: (getDefaultMiddleware) =>
      getDefaultMiddleware().concat(medcenterApi.middleware),
  });
}

export type AppStore = ReturnType<typeof makeStore>;
export type RootState = ReturnType<AppStore["getState"]>;
export type AppDispatch = AppStore["dispatch"];
