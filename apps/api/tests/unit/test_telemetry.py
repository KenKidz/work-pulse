import re
from collections.abc import Iterator
from pathlib import Path
from typing import cast
from uuid import UUID

import pytest
from fastapi import APIRouter, FastAPI
from fastapi.testclient import TestClient
from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)
from prometheus_client.parser import text_string_to_metric_families
from redis.asyncio import Redis

from app.config import Settings
from app.shared.logging import (
    RequestContextMiddleware,
    add_trace_context,
    resolve_request_id,
)
from app.shared.rate_limit import RateLimiter, RateLimitMiddleware
from app.shared.telemetry import (
    CIRCUIT_BREAKER_DEPENDENCY_LABELS,
    CIRCUIT_BREAKER_STATE_LABELS,
    FORBIDDEN_METRIC_LABELS,
    HTTP_IN_FLIGHT_LABELS,
    HTTP_REQUEST_LABELS,
    RATE_LIMIT_LABELS,
    ROUTE_TEMPLATE_SCOPE_KEY,
    UNMATCHED_ROUTE,
    WORKER_EVENT_LABELS,
    WORKER_UNIT_LABELS,
    Telemetry,
    TelemetryMiddleware,
    configure_telemetry,
    create_telemetry,
    match_route_template,
    resolve_route_template,
    trace_ids,
)
from tests.unit.telemetry_harness import TelemetryHarness

_ALL_ALLOWED_LABELS = (
    set(HTTP_REQUEST_LABELS)
    | set(HTTP_IN_FLIGHT_LABELS)
    | set(WORKER_EVENT_LABELS)
    | set(WORKER_UNIT_LABELS)
    | set(CIRCUIT_BREAKER_STATE_LABELS)
    | set(CIRCUIT_BREAKER_DEPENDENCY_LABELS)
    | set(RATE_LIMIT_LABELS)
)


def _settings(*, otlp_endpoint: str | None = None) -> Settings:
    return Settings(otel_exporter_otlp_endpoint=otlp_endpoint)


@pytest.fixture
def telemetry() -> Iterator[Telemetry]:
    stack = create_telemetry(_settings(), span_exporter=InMemorySpanExporter())
    try:
        yield stack
    finally:
        stack.tracer_provider.shutdown()
        stack.meter_provider.shutdown()


def _labels_in(text: str) -> set[str]:
    labels: set[str] = set()
    for family in text_string_to_metric_families(text):
        for sample in family.samples:
            labels.update(name for name in sample.labels if name != "le")
    return labels


def test_trace_ids_are_w3c_hex_inside_a_span() -> None:
    telemetry = create_telemetry(_settings(), span_exporter=InMemorySpanExporter())
    tracer = telemetry.tracer_provider.get_tracer("test")

    try:
        assert trace_ids() == (None, None)
        with tracer.start_as_current_span("unit"):
            trace_id, span_id = trace_ids()

        assert trace_id is not None
        assert span_id is not None
        assert re.fullmatch(r"[0-9a-f]{32}", trace_id)
        assert re.fullmatch(r"[0-9a-f]{16}", span_id)
    finally:
        telemetry.tracer_provider.shutdown()
        telemetry.meter_provider.shutdown()


class _MatchedRoute:
    path = "/api/v1/employees/{employee_id}"


def test_route_template_uses_the_matched_template_not_the_raw_path() -> None:
    scope = {
        "route": _MatchedRoute(),
        "path": "/api/v1/employees/0190a3de-6b1f-7c2a-9f00-5f0e7d1a2b3c",
        "raw_path": b"/api/v1/employees/0190a3de?token=secret",
    }

    assert resolve_route_template(scope) == "/api/v1/employees/{employee_id}"


def test_included_router_uses_the_effective_prefixed_template() -> None:

    class _RouterRelativeRoute:
        path = "/employees/{id}"

    class _EffectiveRoute:
        path = "/api/v1/employees/{employee_id}"

    scope = {
        "fastapi": {"effective_route_context": _EffectiveRoute()},
        "route": _RouterRelativeRoute(),
        "path": "/api/v1/employees/0190a3de-6b1f-7c2a-9f00-5f0e7d1a2b3c",
    }

    assert resolve_route_template(scope) == "/api/v1/employees/{employee_id}"


def test_unmatched_routes_collapse_to_the_unmatched_label() -> None:
    assert resolve_route_template({}) == UNMATCHED_ROUTE
    assert (
        resolve_route_template(
            {"path": "/api/v1/does-not-exist/12345", "raw_path": b"/x?y=z"}
        )
        == UNMATCHED_ROUTE
    )


def test_http_metrics_use_contract_names_and_bounded_labels(
    telemetry: Telemetry,
) -> None:
    telemetry.http_request_started(method="GET")
    telemetry.record_http_request(
        method="GET",
        route="/api/v1/employees/{employee_id}",
        status_code=200,
        duration_seconds=0.12,
    )
    telemetry.http_request_finished(method="GET")

    text = telemetry.metrics_text().decode()

    assert (
        'workpulse_http_requests_total{method="GET",'
        'route="/api/v1/employees/{employee_id}",status_code="200"} 1.0' in text
    )
    assert "workpulse_http_request_duration_seconds_bucket" in text
    assert "workpulse_http_request_duration_seconds_count" in text
    assert 'workpulse_http_requests_in_flight{method="GET"} 0.0' in text

    labels = _labels_in(text)
    assert labels == set(HTTP_REQUEST_LABELS)
    assert labels.isdisjoint(FORBIDDEN_METRIC_LABELS)


def test_unmatched_paths_are_never_exposed_verbatim(telemetry: Telemetry) -> None:
    route = resolve_route_template({"path": "/api/v1/does-not-exist/12345"})
    telemetry.record_http_request(
        method="GET",
        route=route,
        status_code=404,
        duration_seconds=0.01,
    )

    text = telemetry.metrics_text().decode()

    assert 'route="UNMATCHED"' in text
    assert "/api/v1/does-not-exist/12345" not in text


def test_worker_metrics_use_bounded_labels(telemetry: Telemetry) -> None:
    telemetry.record_worker_unit(
        worker="relay",
        event_type="attendance.checked_in",
        status="succeeded",
        duration_seconds=0.2,
    )
    telemetry.record_worker_unit(
        worker="relay",
        event_type="attendance.checked_in",
        status="failed",
        duration_seconds=0.3,
    )

    text = telemetry.metrics_text().decode()

    assert (
        'workpulse_worker_events_total{event_type="attendance.checked_in",'
        'status="succeeded",worker="relay"} 1.0' in text
    )
    assert (
        'workpulse_worker_events_total{event_type="attendance.checked_in",'
        'status="failed",worker="relay"} 1.0' in text
    )
    assert 'workpulse_worker_unit_duration_seconds_count{status="failed"' in text

    labels = _labels_in(text)
    assert labels == set(WORKER_EVENT_LABELS)
    assert labels.isdisjoint(FORBIDDEN_METRIC_LABELS)


def test_circuit_breaker_metrics_use_bounded_labels(telemetry: Telemetry) -> None:
    telemetry.set_circuit_breaker_state("minio", "half_open")
    telemetry.record_circuit_breaker_rejected("minio")
    telemetry.record_circuit_breaker_transition("minio", "open")

    text = telemetry.metrics_text().decode()

    assert (
        'workpulse_circuit_breaker_state{dependency="minio",state="closed"} 0.0' in text
    )
    assert (
        'workpulse_circuit_breaker_state{dependency="minio",state="half_open"} 1.0'
        in text
    )
    assert (
        'workpulse_circuit_breaker_state{dependency="minio",state="open"} 0.0' in text
    )
    assert 'workpulse_circuit_breaker_rejected_total{dependency="minio"} 1.0' in text
    assert (
        'workpulse_circuit_breaker_transitions_total{dependency="minio",'
        'state="open"} 1.0' in text
    )

    labels = _labels_in(text)
    assert labels == set(CIRCUIT_BREAKER_STATE_LABELS)
    assert labels.isdisjoint(FORBIDDEN_METRIC_LABELS)


def test_rate_limit_metrics_use_bounded_labels(telemetry: Telemetry) -> None:
    telemetry.record_rate_limit_throttled("auth")
    telemetry.record_rate_limit_fail_open("mutation")

    text = telemetry.metrics_text().decode()

    assert 'workpulse_rate_limit_throttled_total{tier="auth"} 1.0' in text
    assert 'workpulse_rate_limit_fail_open_total{tier="mutation"} 1.0' in text

    labels = _labels_in(text)
    assert labels == set(RATE_LIMIT_LABELS)
    assert labels.isdisjoint(FORBIDDEN_METRIC_LABELS)


def test_metric_labels_never_include_identifiers_or_pii(
    telemetry: Telemetry,
) -> None:
    telemetry.record_http_request(
        method="POST",
        route="/api/v1/attendance/check-in",
        status_code=201,
        duration_seconds=0.05,
    )
    telemetry.record_worker_unit(
        worker="notifications",
        event_type="leave.approved",
        status="skipped",
        duration_seconds=0.01,
    )

    labels = _labels_in(telemetry.metrics_text().decode())

    assert labels <= _ALL_ALLOWED_LABELS
    assert labels.isdisjoint(FORBIDDEN_METRIC_LABELS)
    assert "tenant_id" not in labels
    assert "request_id" not in labels
    assert "trace_id" not in labels


def test_trace_context_processor_binds_ids_inside_a_span(telemetry: Telemetry) -> None:
    tracer = telemetry.tracer_provider.get_tracer("test")

    with tracer.start_as_current_span("unit"):
        expected_trace_id, expected_span_id = trace_ids()
        event = add_trace_context(None, "info", {"event": "worked"})

    assert event["trace_id"] == expected_trace_id
    assert event["span_id"] == expected_span_id


def test_trace_context_processor_is_a_noop_outside_a_span() -> None:
    original = {"event": "no span"}
    assert add_trace_context(None, "info", dict(original)) == original


def test_domains_do_not_import_telemetry_libraries() -> None:
    domains = Path(__file__).resolve().parents[2] / "app" / "domains"
    forbidden = ("opentelemetry", "prometheus_client")
    offenders = [
        str(path.relative_to(domains))
        for path in domains.rglob("*.py")
        if any(
            f"import {library}" in path.read_text()
            or f"from {library}" in path.read_text()
            for library in forbidden
        )
    ]

    assert offenders == []


def test_configure_telemetry_is_idempotent() -> None:
    first = configure_telemetry(_settings())
    second = configure_telemetry(_settings())

    assert first is second
    assert first.otlp_export_enabled is False


def test_otlp_export_is_opt_in() -> None:
    disabled = create_telemetry(_settings())
    enabled = create_telemetry(_settings(otlp_endpoint="http://127.0.0.1:4318"))

    try:
        assert disabled.otlp_export_enabled is False
        assert enabled.otlp_export_enabled is True
    finally:
        disabled.tracer_provider.shutdown()
        disabled.meter_provider.shutdown()
        enabled.tracer_provider.shutdown()
        enabled.meter_provider.shutdown()


@pytest.mark.parametrize(
    "valid",
    [
        "observability-test-request",
        "0190a3de-6b1f-7c2a-9f00-5f0e7d1a2b3c",
        "req_1.2-3",
        "a" * 64,
    ],
)
def test_resolve_request_id_echoes_valid_values(valid: str) -> None:
    assert resolve_request_id(valid) == valid


@pytest.mark.parametrize(
    "invalid",
    [
        None,
        "",
        "a" * 65,
        "bad id with spaces",
        "bad/slash",
        "bad\r\nheader",
        "bad;injection",
    ],
)
def test_resolve_request_id_replaces_invalid_values_with_uuid(
    invalid: str | None,
) -> None:
    resolved = resolve_request_id(invalid)
    assert resolved != invalid
    parsed = UUID(resolved)
    assert parsed.version == 4


def test_request_context_middleware_validates_incoming_request_id() -> None:
    mini = FastAPI()
    mini.add_middleware(RequestContextMiddleware)

    @mini.get("/ping")
    def ping() -> dict[str, str]:
        return {"ok": "true"}

    client = TestClient(mini)

    echoed = client.get("/ping", headers={"X-Request-Id": "valid-req.1_2"})
    assert echoed.headers["X-Request-Id"] == "valid-req.1_2"

    oversized = "x" * 80
    replaced = client.get("/ping", headers={"X-Request-Id": oversized})
    assert replaced.headers["X-Request-Id"] != oversized
    assert UUID(replaced.headers["X-Request-Id"]).version == 4


def test_rate_limited_requests_record_route_templates_without_raw_ids(
    telemetry_harness: TelemetryHarness,
) -> None:
    class _AlwaysThrottleRedis:
        async def eval(self, *_args: object, **_kwargs: object) -> list[int]:
            return [0, 15]

    mini = FastAPI()
    api = APIRouter()

    @api.post("/auth/login")
    def login() -> dict[str, str]:
        return {"ok": "true"}

    @api.put("/auth/password")
    def change_password() -> dict[str, str]:
        return {"ok": "true"}

    @api.patch("/departments/{id}")
    def patch_department(id: str) -> dict[str, str]:
        return {"id": id}

    mini.include_router(api, prefix="/api/v1")
    mini.state.rate_limiter = RateLimiter(
        redis=cast(Redis, _AlwaysThrottleRedis()),
        settings=Settings(rate_limit_enabled=True),
    )
    mini.add_middleware(RateLimitMiddleware)
    mini.add_middleware(TelemetryMiddleware)

    dept_id = "0190a3de-6b1f-7c2a-9f00-5f0e7d1a2b3c"
    unknown_slug = "unknown-slug-0190a3de"

    assert (
        match_route_template(
            mini,
            {
                "type": "http",
                "method": "PATCH",
                "path": f"/api/v1/departments/{dept_id}",
            },
        )
        == "/api/v1/departments/{id}"
    )
    assert (
        resolve_route_template({ROUTE_TEMPLATE_SCOPE_KEY: "/api/v1/auth/login"})
        == "/api/v1/auth/login"
    )

    client = TestClient(mini)
    assert client.post("/api/v1/auth/login").status_code == 429
    assert client.put("/api/v1/auth/password").status_code == 429
    assert client.patch(f"/api/v1/departments/{dept_id}").status_code == 429
    assert client.post(f"/api/v1/{unknown_slug}").status_code == 429

    metrics = telemetry_harness.metrics()
    assert (
        'workpulse_http_requests_total{method="POST",route="/api/v1/auth/login",'
        'status_code="429"} 1.0' in metrics
    )
    assert (
        'workpulse_http_requests_total{method="PUT",route="/api/v1/auth/password",'
        'status_code="429"} 1.0' in metrics
    )
    assert (
        'workpulse_http_requests_total{method="PATCH",'
        'route="/api/v1/departments/{id}",status_code="429"} 1.0' in metrics
    )
    assert (
        'workpulse_http_requests_total{method="POST",route="UNMATCHED",'
        'status_code="429"} 1.0' in metrics
    )
    assert dept_id not in metrics
    assert unknown_slug not in metrics

    span_routes = {
        (span.attributes or {}).get("http.route")
        for span in telemetry_harness.finished()
    }
    assert {
        "/api/v1/auth/login",
        "/api/v1/auth/password",
        "/api/v1/departments/{id}",
        UNMATCHED_ROUTE,
    } <= span_routes
