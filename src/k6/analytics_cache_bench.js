import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.API_BASE_URL || 'http://localhost:8000/api/v1';
const MANAGER_EMAIL = __ENV.K6_MANAGER_EMAIL || 'manager@medcenter.local';
const MANAGER_PASSWORD = __ENV.K6_MANAGER_PASSWORD || 'MedCenter2026!';

export const options = {
  vus: 20,
  duration: '15s',
  thresholds: {
    http_req_duration: ['p(95)<=50'],
    http_req_failed: ['rate<0.01'],
  },
};

export function setup() {
  const loginRes = http.post(
    `${BASE_URL}/auth/token`,
    JSON.stringify({ email: MANAGER_EMAIL, password: MANAGER_PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }
  );
  check(loginRes, { 'manager login ok': (r) => r.status === 200 });
  const token = loginRes.json('access_token');
  const today = new Date().toISOString().slice(0, 10);
  const end = new Date(Date.now() + 6 * 86400000).toISOString().slice(0, 10);

  // Warm Redis analytics cache before timing p95
  http.get(`${BASE_URL}/analytics/workload?start_date=${today}&end_date=${end}&limit=20`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return { token, today, end };
}

export default function (data) {
  const res = http.get(
    `${BASE_URL}/analytics/workload?start_date=${data.today}&end_date=${data.end}&limit=20`,
    { headers: { Authorization: `Bearer ${data.token}` } }
  );
  check(res, { 'status is 200': (r) => r.status === 200 });
}
