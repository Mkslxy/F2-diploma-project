import "@testing-library/jest-dom";

if (typeof globalThis.fetch === "undefined") {
  globalThis.fetch = jest.fn(() =>
    Promise.resolve({
      ok: false,
      status: 401,
      json: async () => ({}),
    } as Response)
  );
}
