import { check, fail } from "k6";
import exec from "k6/execution";
import http from "k6/http";

const BASE_URL = __ENV.LOAD_BASE_URL || "http://127.0.0.1:8010";
const USER_COUNT = Number(__ENV.LOAD_USER_COUNT || 50);
const CHECK_IN_RATE = Number(__ENV.LOAD_CHECK_IN_RATE || 25);
const DURATION = __ENV.LOAD_DURATION || "60s";
const BOARD_READ_EVERY = Math.max(1, Math.round(CHECK_IN_RATE));

const JSON_HEADERS = { "Content-Type": "application/json" };
const CHECK_IN_EXPECTED = http.expectedStatuses(201, 409);

const SESSION_FILE = __ENV.LOAD_SESSIONS_FILE;
if (!SESSION_FILE) {
  throw new Error("LOAD_SESSIONS_FILE is required; run the gate through `make check-load`.");
}
const FIXTURE_SESSIONS = JSON.parse(open(SESSION_FILE)).sessions;

export const options = {
  scenarios: {
    smoke: {
      executor: "constant-arrival-rate",
      rate: CHECK_IN_RATE,
      timeUnit: "1s",
      duration: DURATION,
      preAllocatedVUs: USER_COUNT,
      maxVUs: USER_COUNT,
      tags: { scenario: "smoke" },
    },
  },
  thresholds: {
    checks: ["rate==1"],
    "http_req_failed{scenario:smoke}": ["rate==0"],
    "http_req_duration{scenario:smoke}": ["p(95)<300"],
    dropped_iterations: ["count==0"],
  },
};

export function setup() {
  if (!Array.isArray(FIXTURE_SESSIONS) || FIXTURE_SESSIONS.length !== USER_COUNT) {
    fail(
      `LOAD_SESSIONS_FILE has ${FIXTURE_SESSIONS?.length ?? 0} sessions, ` +
        `expected ${USER_COUNT}; re-run the fixture provisioning.`,
    );
  }
  const sessions = FIXTURE_SESSIONS.map(({ email, token }) => ({
    email,
    cookie: token,
  }));
  return { sessions, manager: sessions[0] };
}

function authHeaders(session) {
  return {
    ...JSON_HEADERS,
    Cookie: `wp_session=${session.cookie}`,
  };
}

function closeOpenRecords(session) {
  const headers = authHeaders(session);
  const list = http.get(`${BASE_URL}/api/v1/attendance/records?page_size=10`, {
    headers,
    tags: { request: "recovery_list" },
  });
  if (list.status !== 200) return;
  const items = list.json().items || [];
  for (const item of items) {
    if (item.checked_out_at === null) {
      http.post(
        `${BASE_URL}/api/v1/attendance/records/${item.id}/check-out`,
        "{}",
        { headers, tags: { request: "recovery_check_out" } },
      );
    }
  }
}

function checkIn(session) {
  const headers = authHeaders(session);
  let response = http.post(
    `${BASE_URL}/api/v1/attendance/check-ins`,
    JSON.stringify({ work_mode: "onsite" }),
    {
      headers,
      tags: { request: "check_in" },
      responseCallback: CHECK_IN_EXPECTED,
    },
  );

  if (response.status === 409) {
    closeOpenRecords(session);
    response = http.post(
      `${BASE_URL}/api/v1/attendance/check-ins`,
      JSON.stringify({ work_mode: "onsite" }),
      {
        headers,
        tags: { request: "check_in" },
        responseCallback: CHECK_IN_EXPECTED,
      },
    );
  }

  check(response, {
    "check-in returns 201": (result) => result.status === 201,
  });
  return response.status === 201 ? response.json() : null;
}

export default function (data) {
  const session = data.sessions[exec.scenario.iterationInTest % data.sessions.length];
  const record = checkIn(session);

  if (record !== null) {
    const response = http.post(
      `${BASE_URL}/api/v1/attendance/records/${record.id}/check-out`,
      "{}",
      { headers: authHeaders(session), tags: { request: "check_out" } },
    );
    if (response.status !== 200) {
      console.error(
        `check-out ${response.status} user=${session.email} record=${record.id} ` +
          `record_employee=${record.employee_id}: ${response.body}`,
      );
    }
    check(response, {
      "check-out returns 200": (result) => result.status === 200,
    });
  }

  if (exec.scenario.iterationInTest % BOARD_READ_EVERY === 0) {
    const response = http.get(`${BASE_URL}/api/v1/attendance/board`, {
      headers: authHeaders(data.manager),
      tags: { request: "board" },
    });
    check(response, {
      "board returns 200": (result) => result.status === 200,
    });
  }
}
