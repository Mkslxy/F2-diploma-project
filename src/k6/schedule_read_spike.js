import http from 'k6/http';
import { check } from 'k6';

const BASE_URL = __ENV.API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
const USER_EMAIL = __ENV.K6_EMAIL || 'patient1@medcenter.local';
const USER_PASSWORD = __ENV.K6_PASSWORD || 'MedCenter2026!';

export const options = {
  scenarios: {
    schedule_read_300rps: {
      executor: 'constant-arrival-rate',
      rate: 300,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 60,
      maxVUs: 250,
    },
  },
  thresholds: {
    http_req_duration: ['p(95)<=120'],
    http_req_failed: ['rate<0.01'],
  },
};

export function setup() {
  const loginRes = http.post(
    `${BASE_URL}/auth/token`,
    JSON.stringify({ email: USER_EMAIL, password: USER_PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }
  );
  check(loginRes, { 'setup login ok': (r) => r.status === 200 });
  const token = loginRes.json('access_token');

  const today = new Date().toISOString().slice(0, 10);
  const end = new Date(Date.now() + 6 * 86400000).toISOString().slice(0, 10);
  return { token, today, end };
}

export default function (data) {
  const res = http.get(
    `${BASE_URL}/schedule/slots?start_date=${data.today}&end_date=${data.end}&page=1&limit=20`,
    {
      headers: { Authorization: `Bearer ${data.token}` },
    }
  );
  check(res, {
    'status is 200': (r) => r.status === 200,
    'has paginated items': (r) => r.status === 200 && Array.isArray(r.json('items')),
  });
}
