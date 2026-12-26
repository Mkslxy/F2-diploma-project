import http from 'k6/http';
import { check } from 'k6';
import { Counter } from 'k6/metrics';

const BASE_URL = __ENV.API_BASE_URL || 'http://127.0.0.1:8000/api/v1';
const PATIENT_EMAIL = __ENV.K6_PATIENT_EMAIL || 'patient1@medcenter.local';
const PATIENT_PASSWORD = __ENV.K6_PATIENT_PASSWORD || 'MedCenter2026!';

const holdSuccess = new Counter('hold_success');
const holdConflict = new Counter('hold_conflict');
const bookingSuccess = new Counter('booking_success');

export const options = {
  scenarios: {
    concurrent_slot_race: {
      executor: 'shared-iterations',
      vus: 100,
      iterations: 100,
      maxDuration: '30s',
    },
  },
  thresholds: {
    checks: ['rate==1'],
    http_req_duration: ['p(95)<=250'],
    hold_success: ['count==1'],
    hold_conflict: ['count==99'],
    booking_success: ['count==1'],
  },
};

export function setup() {
  const patLogin = http.post(
    `${BASE_URL}/auth/token`,
    JSON.stringify({ email: PATIENT_EMAIL, password: PATIENT_PASSWORD }),
    { headers: { 'Content-Type': 'application/json' } }
  );
  check(patLogin, { 'patient login 200': (r) => r.status === 200 });
  const token = patLogin.json('access_token');

  const meRes = http.get(`${BASE_URL}/auth/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  const patientId = meRes.json('patient_id');

  const today = new Date().toISOString().slice(0, 10);
  const end = new Date(Date.now() + 6 * 86400000).toISOString().slice(0, 10);
  const slotsRes = http.get(
    `${BASE_URL}/schedule/slots?status=FREE&start_date=${today}&end_date=${end}&limit=10`,
    { headers: { Authorization: `Bearer ${token}` } }
  );
  const items = slotsRes.json('items') || [];
  if (items.length === 0) {
    throw new Error('No FREE slots available for concurrent stress test. Run seed_demo first.');
  }

  return { token, patientId, slotId: items[0].id };
}

export default function (data) {
  const headers = {
    'Content-Type': 'application/json',
    Authorization: `Bearer ${data.token}`,
  };

  const holdRes = http.post(
    `${BASE_URL}/schedule/slots/${data.slotId}/hold`,
    JSON.stringify({ patient_id: data.patientId }),
    { headers }
  );

  if (holdRes.status === 200) {
    holdSuccess.add(1);
    const bookRes = http.post(
      `${BASE_URL}/appointments`,
      JSON.stringify({
        slot_id: data.slotId,
        patient_id: data.patientId,
        visit_reason: 'k6 concurrent stress booking verification',
      }),
      { headers }
    );
    if (bookRes.status === 201) {
      bookingSuccess.add(1);
    }
    check(bookRes, { 'winner booked 201': (r) => r.status === 201 });
  } else {
    if (holdRes.status === 409) {
      holdConflict.add(1);
    }
    check(holdRes, { 'loser rejected 409': (r) => r.status === 409 });
  }
}
