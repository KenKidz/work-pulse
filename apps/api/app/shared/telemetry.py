from __future__ import annotations

import re
import threading
import time
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping
from contextlib import asynccontextmanager
from dataclasses import dataclass
from typing import Any

import structlog
from opentelemetry import context as otel_context
from opentelemetry import metrics as otel_metrics
from opentelemetry import trace as otel_trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.prometheus import PrometheusMetricReader
from opentelemetry.metrics import Counter, Histogram, Meter, UpDownCounter
from opentelemetry.propagate import extract
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, SpanExporter
from opentelemetry.trace import SpanKind, Status, StatusCode
from prometheus_client import CollectorRegistry, generate_latest, start_http_server
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response
from starlette.routing import Match, Route

from app.config import Settings, get_settings

HTTP_REQUEST_LABELS = ("method", "route", "status_code")
HTTP_IN_FLIGHT_LABELS = ("method",)
WORKER_EVENT_LABELS = ("worker", "event_type", "status")
WORKER_UNIT_LABELS = ("worker", "status")
CDC_CONNECTOR_LABELS = ("connector", "state")
CDC_SLOT_LABELS = ("slot",)
CDC_TOPIC_LABELS = ("topic",)
CIRCUIT_BREAKER_STATE_LABELS = ("dependency", "state")
CIRCUIT_BREAKER_DEPENDENCY_LABELS = ("dependency",)
CIRCUIT_BREAKER_STATES = ("closed", "half_open", "open")
RATE_LIMIT_LABELS = ("tier",)
RATE_LIMIT_TIERS = ("auth", "mutation")

FORBIDDEN_METRIC_LABELS = frozenset(
    {"tenant_id", "employee_id", "user_id", "request_id", "event_id"}
)

UNMATCHED_ROUTE = "UNMATCHED"

METRICS_PATH = "/metrics"

TRACE_ID_SCOPE_KEY = "workpulse.trace_id"
ROUTE_TEMPLATE_SCOPE_KEY = "workpulse.route_template"

HTTP_DURATION_BUCKETS = (
    0.005,
    0.01,
    0.025,
    0.05,
    0.1,
    0.25,
    0.3,
    0.5,
    1.0,
    2.5,
    5.0,
    10.0,
)

WORKER_DURATION_BUCKETS = (0.005, 0.01, 0.05, 0.1, 0.5, 1.0, 5.0, 10.0, 30.0)

_HTTP_REQUESTS = "workpulse_http_requests"
_HTTP_DURATION = "workpulse_http_request_duration_seconds"
_HTTP_IN_FLIGHT = "workpulse_http_requests_in_flight"
_WORKER_EVENTS = "workpulse_worker_events"
_WORKER_DURATION = "workpulse_worker_unit_duration_seconds"
_CDC_DROPPED_DELETES = "workpulse_cdc_dropped_deletes"
_CDC_SINK_ERRORS = "workpulse_cdc_sink_errors"
_CDC_REFERENCE_MISSES = "workpulse_cdc_reference_misses"
_CDC_CONNECTOR_STATE = "workpulse_cdc_connector_state"
_CDC_SLOT_LAG_BYTES = "workpulse_cdc_slot_lag_bytes"
_CDC_CONSUMER_LAG = "workpulse_cdc_consumer_lag"
_CIRCUIT_BREAKER_STATE = "workpulse_circuit_breaker_state"
_CIRCUIT_BREAKER_REJECTED = "workpulse_circuit_breaker_rejected"
_CIRCUIT_BREAKER_TRANSITIONS = "workpulse_circuit_breaker_transitions"
_RATE_LIMIT_THROTTLED = "workpulse_rate_limit_throttled"
_RATE_LIMIT_FAIL_OPEN = "workpulse_rate_limit_fail_open"


def trace_ids() -> tuple[str | None, str | None]:
    span_context = otel_trace.get_current_span().get_span_context()
    if not span_context.is_valid:
        return None, None
    return (
        format(span_context.trace_id, "032x"),
        format(span_context.span_id, "016x"),
    )


def match_route_template(app: Any, scope: Mapping[str, Any]) -> str | None:
    routes = getattr(app, "routes", None)
    raw_path = scope.get("path")
    if routes is None or not isinstance(raw_path, str):
        return None

    candidates = [raw_path]
    normalized = raw_path.rstrip("/") or "/"
    if normalized != raw_path:
        candidates.append(normalized)

    scope_type = scope.get("type", "http")
    method = scope.get("method", "")
    root_path = scope.get("root_path", "")

    for candidate_path in candidates:
        probe = {
            "type": scope_type,
            "method": method,
            "path": candidate_path,
            "root_path": root_path,
        }
        for route in routes:
            contexts = getattr(route, "effective_route_contexts", None)
            if callable(contexts):
                resolved_contexts = contexts()
                if not isinstance(resolved_contexts, Iterable):
                    continue
                for ctx in resolved_contexts:
                    match, _ = ctx.matches(probe)
                    if match is Match.FULL:
                        path = getattr(ctx, "path", None)
                        if isinstance(path, str) and path:
                            return path
            elif isinstance(route, Route):
                match, _ = route.matches(probe)
                if match is Match.FULL and route.path:
                    return route.path
    return None


def resolve_route_template(scope: Mapping[str, Any]) -> str:
    fastapi_scope = scope.get("fastapi")
    if isinstance(fastapi_scope, Mapping):
        context = fastapi_scope.get("effective_route_context")
        path = getattr(context, "path", None)
        if isinstance(path, str) and path:
            return path

    route = scope.get("route")
    path = getattr(route, "path", None)
    if isinstance(path, str) and path:
        return path

    matched = scope.get(ROUTE_TEMPLATE_SCOPE_KEY)
    if isinstance(matched, str) and matched:
        return matched
    return UNMATCHED_ROUTE


_EVENT_TYPE_PATTERN = re.compile(r"[a-z][a-z0-9_]*(?:\.[a-z][a-z0-9_]*)+")


def event_type_label(value: object) -> str:
    if (
        isinstance(value, str)
        and len(value) <= 64
        and _EVENT_TYPE_PATTERN.fullmatch(value) is not None
    ):
        return value
    return "unknown"


@dataclass(frozen=True, slots=True)
class Telemetry:
    tracer_provider: TracerProvider
    meter_provider: MeterProvider
    registry: CollectorRegistry
    http_requests: Counter
    http_duration: Histogram
    http_in_flight: UpDownCounter
    worker_events: Counter
    worker_duration: Histogram
    cdc_dropped_deletes: Counter
    cdc_sink_errors: Counter
    cdc_reference_misses: Counter
    cdc_connector_state: Any
    cdc_slot_lag_bytes: Any
    cdc_consumer_lag: Any
    circuit_breaker_state: Any
    circuit_breaker_rejected: Counter
    circuit_breaker_transitions: Counter
    rate_limit_throttled: Counter
    rate_limit_fail_open: Counter
    otlp_export_enabled: bool

    def record_http_request(
        self,
        *,
        method: str,
        route: str,
        status_code: int,
        duration_seconds: float,
    ) -> None:
        attributes = {
            "method": method,
            "route": route,
            "status_code": str(status_code),
        }
        self.http_requests.add(1, attributes)
        self.http_duration.record(duration_seconds, attributes)

    def http_request_started(self, *, method: str) -> None:
        self.http_in_flight.add(1, {"method": method})

    def http_request_finished(self, *, method: str) -> None:
        self.http_in_flight.add(-1, {"method": method})

    def record_worker_unit(
        self,
        *,
        worker: str,
        event_type: str,
        status: str,
        duration_seconds: float,
    ) -> None:
        self.worker_events.add(
            1,
            {"worker": worker, "event_type": event_type, "status": status},
        )
        self.worker_duration.record(
            duration_seconds,
            {"worker": worker, "status": status},
        )

    def record_cdc_dropped_delete(self) -> None:
        self.cdc_dropped_deletes.add(1)

    def record_cdc_sink_error(self) -> None:
        self.cdc_sink_errors.add(1)

    def record_cdc_reference_miss(self) -> None:
        self.cdc_reference_misses.add(1)

    def set_cdc_connector_states(
        self, connector: str, states: Mapping[str, int]
    ) -> None:
        for state, value in states.items():
            self.cdc_connector_state.set(
                float(value), {"connector": connector, "state": state}
            )

    def record_cdc_slot_lag(self, slot: str, lag_bytes: int) -> None:
        self.cdc_slot_lag_bytes.set(float(lag_bytes), {"slot": slot})

    def record_cdc_consumer_lag(self, topic: str, lag: int) -> None:
        self.cdc_consumer_lag.set(float(lag), {"topic": topic})

    def set_circuit_breaker_state(self, dependency: str, state: str) -> None:
        for candidate in CIRCUIT_BREAKER_STATES:
            self.circuit_breaker_state.set(
                1.0 if candidate == state else 0.0,
                {"dependency": dependency, "state": candidate},
            )

    def record_circuit_breaker_rejected(self, dependency: str) -> None:
        self.circuit_breaker_rejected.add(1, {"dependency": dependency})

    def record_circuit_breaker_transition(self, dependency: str, state: str) -> None:
        self.circuit_breaker_transitions.add(
            1, {"dependency": dependency, "state": state}
        )

    def record_rate_limit_throttled(self, tier: str) -> None:
        self.rate_limit_throttled.add(1, {"tier": tier})

    def record_rate_limit_fail_open(self, tier: str) -> None:
        self.rate_limit_fail_open.add(1, {"tier": tier})

    def metrics_text(self) -> bytes:
        return generate_latest(self.registry)

    def flush(self, timeout_millis: int = 5000) -> None:
        self.tracer_provider.force_flush(timeout_millis=timeout_millis)
        self.meter_provider.force_flush(timeout_millis=timeout_millis)


def _resolve_otlp_endpoint(raw: str | None) -> str | None:
    if raw is None:
        return None
    value = raw.strip()
    if not value:
        return None
    if value.endswith("/v1/traces"):
        return value
    return f"{value.rstrip('/')}/v1/traces"


def create_telemetry(
    settings: Settings,
    *,
    span_exporter: SpanExporter | None = None,
    registry: CollectorRegistry | None = None,
) -> Telemetry:
    resource = Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": settings.version,
        }
    )

    tracer_provider = TracerProvider(resource=resource)
    endpoint = _resolve_otlp_endpoint(settings.otel_exporter_otlp_endpoint)
    otlp_export_enabled = endpoint is not None
    exporter = span_exporter
    if exporter is None and endpoint is not None:
        exporter = OTLPSpanExporter(endpoint=endpoint, timeout=10)
    if exporter is not None:
        tracer_provider.add_span_processor(BatchSpanProcessor(exporter))

    collector_registry = registry if registry is not None else CollectorRegistry()
    metric_reader = PrometheusMetricReader(
        registry=collector_registry,
        disable_target_info=True,
        scope_info_enabled=False,
    )
    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[metric_reader],
    )
    meter: Meter = meter_provider.get_meter("workpulse")

    http_requests = meter.create_counter(
        _HTTP_REQUESTS,
        unit="1",
        description="Total completed HTTP requests.",
    )
    http_duration = meter.create_histogram(
        _HTTP_DURATION,
        unit="s",
        description="HTTP request latency in seconds.",
        explicit_bucket_boundaries_advisory=HTTP_DURATION_BUCKETS,
    )
    http_in_flight = meter.create_up_down_counter(
        _HTTP_IN_FLIGHT,
        unit="1",
        description="Currently executing HTTP requests.",
    )
    worker_events = meter.create_counter(
        _WORKER_EVENTS,
        unit="1",
        description="Worker units processed, by outcome.",
    )
    worker_duration = meter.create_histogram(
        _WORKER_DURATION,
        unit="s",
        description="Duration of one worker batch/message/job in seconds.",
        explicit_bucket_boundaries_advisory=WORKER_DURATION_BUCKETS,
    )
    cdc_dropped_deletes = meter.create_counter(
        _CDC_DROPPED_DELETES,
        unit="1",
        description="CDC delete/truncate changes dropped without deleting a row.",
    )
    cdc_sink_errors = meter.create_counter(
        _CDC_SINK_ERRORS,
        unit="1",
        description="Transient CDC sink failures retried in place.",
    )
    cdc_reference_misses = meter.create_counter(
        _CDC_REFERENCE_MISSES,
        unit="1",
        description="CDC leave-type reference misses resolved to unknown.",
    )
    cdc_connector_state = meter.create_gauge(
        _CDC_CONNECTOR_STATE,
        unit="1",
        description="CDC connector state (one-hot by bounded state label).",
    )
    cdc_slot_lag_bytes = meter.create_gauge(
        _CDC_SLOT_LAG_BYTES,
        unit="By",
        description="WAL bytes retained by the CDC replication slot.",
    )
    cdc_consumer_lag = meter.create_gauge(
        _CDC_CONSUMER_LAG,
        unit="1",
        description="Uncommitted Kafka offset lag per captured table topic.",
    )
    circuit_breaker_state = meter.create_gauge(
        _CIRCUIT_BREAKER_STATE,
        unit="1",
        description="Circuit breaker state (one-hot by dependency and state).",
    )
    circuit_breaker_rejected = meter.create_counter(
        _CIRCUIT_BREAKER_REJECTED,
        unit="1",
        description="Outbound calls rejected fast by an open breaker.",
    )
    circuit_breaker_transitions = meter.create_counter(
        _CIRCUIT_BREAKER_TRANSITIONS,
        unit="1",
        description="Circuit breaker state transitions.",
    )
    rate_limit_throttled = meter.create_counter(
        _RATE_LIMIT_THROTTLED,
        unit="1",
        description="Requests rejected by an exhausted rate-limit tier.",
    )
    rate_limit_fail_open = meter.create_counter(
        _RATE_LIMIT_FAIL_OPEN,
        unit="1",
        description="Rate-limit checks bypassed because Redis was unavailable.",
    )

    return Telemetry(
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        registry=collector_registry,
        http_requests=http_requests,
        http_duration=http_duration,
        http_in_flight=http_in_flight,
        worker_events=worker_events,
        worker_duration=worker_duration,
        cdc_dropped_deletes=cdc_dropped_deletes,
        cdc_sink_errors=cdc_sink_errors,
        cdc_reference_misses=cdc_reference_misses,
        cdc_connector_state=cdc_connector_state,
        cdc_slot_lag_bytes=cdc_slot_lag_bytes,
        cdc_consumer_lag=cdc_consumer_lag,
        circuit_breaker_state=circuit_breaker_state,
        circuit_breaker_rejected=circuit_breaker_rejected,
        circuit_breaker_transitions=circuit_breaker_transitions,
        rate_limit_throttled=rate_limit_throttled,
        rate_limit_fail_open=rate_limit_fail_open,
        otlp_export_enabled=otlp_export_enabled,
    )


_LOCK = threading.Lock()
_TELEMETRY: Telemetry | None = None


def configure_telemetry(settings: Settings | None = None) -> Telemetry:
    global _TELEMETRY

    with _LOCK:
        if _TELEMETRY is None:
            resolved = settings if settings is not None else get_settings()
            telemetry = create_telemetry(resolved)
            otel_trace.set_tracer_provider(telemetry.tracer_provider)
            otel_metrics.set_meter_provider(telemetry.meter_provider)
            _TELEMETRY = telemetry
        return _TELEMETRY


def get_telemetry() -> Telemetry | None:
    return _TELEMETRY


def flush_worker_telemetry() -> None:
    telemetry = get_telemetry()
    if telemetry is None:
        return
    try:
        telemetry.flush()
    except Exception as exc:
        structlog.get_logger("workpulse.telemetry").warning(
            "telemetry_flush_failed",
            error=type(exc).__name__,
        )


def record_cdc_dropped_delete() -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_cdc_dropped_delete()


def record_cdc_sink_error() -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_cdc_sink_error()


def record_cdc_reference_miss() -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_cdc_reference_miss()


def record_cdc_connector_state(connector: str, states: Mapping[str, int]) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.set_cdc_connector_states(connector, states)


def record_cdc_slot_lag(slot: str, lag_bytes: int) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_cdc_slot_lag(slot, lag_bytes)


def record_cdc_consumer_lag(topic: str, lag: int) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_cdc_consumer_lag(topic, lag)


def record_circuit_breaker_state(dependency: str, state: str) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.set_circuit_breaker_state(dependency, state)


def record_circuit_breaker_rejected(dependency: str) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_circuit_breaker_rejected(dependency)


def record_circuit_breaker_transition(dependency: str, state: str) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_circuit_breaker_transition(dependency, state)


def record_rate_limit_throttled(tier: str) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_rate_limit_throttled(tier)


def record_rate_limit_fail_open(tier: str) -> None:
    telemetry = get_telemetry()
    if telemetry is not None:
        telemetry.record_rate_limit_fail_open(tier)


@dataclass(slots=True)
class WorkerUnit:
    worker: str
    event_type: str
    status: str = "succeeded"
    span: otel_trace.Span | None = None

    def mark_skipped(self) -> None:
        if self.status == "succeeded":
            self.status = "skipped"

    def mark_failed(self, error_type: str) -> None:
        self.status = "failed"
        if self.span is not None:
            self.span.set_attribute("error.type", error_type)
            self.span.set_status(Status(StatusCode.ERROR))


@asynccontextmanager
async def worker_unit(worker: str, event_type: str) -> AsyncIterator[WorkerUnit]:
    telemetry = get_telemetry()
    unit = WorkerUnit(worker=worker, event_type=event_type)
    if telemetry is None:
        yield unit
        return

    tracer = telemetry.tracer_provider.get_tracer("workpulse.worker")
    span = tracer.start_span(
        f"{worker} {event_type}",
        context=otel_context.Context(),
        kind=SpanKind.CONSUMER,
    )
    span.set_attribute("workpulse.worker", worker)
    span.set_attribute("workpulse.event_type", event_type)
    unit.span = span
    token = otel_context.attach(otel_trace.set_span_in_context(span))
    started = time.perf_counter()
    try:
        yield unit
    except BaseException as exc:
        unit.mark_failed(type(exc).__name__)
        raise
    finally:
        span.set_attribute("workpulse.status", unit.status)
        telemetry.record_worker_unit(
            worker=worker,
            event_type=event_type,
            status=unit.status,
            duration_seconds=time.perf_counter() - started,
        )
        otel_context.detach(token)
        span.end()


@dataclass(frozen=True, slots=True)
class WorkerMetricsServer:
    server: Any
    thread: threading.Thread

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def start_worker_metrics_server(port: int) -> WorkerMetricsServer | None:
    if port <= 0:
        return None
    telemetry = get_telemetry()
    if telemetry is None:
        return None

    try:
        server, thread = start_http_server(
            port,
            addr="127.0.0.1",
            registry=telemetry.registry,
        )
    except OSError as exc:
        structlog.get_logger("workpulse.telemetry").warning(
            "worker_metrics_server_failed",
            port=port,
            error=type(exc).__name__,
        )
        return None
    return WorkerMetricsServer(server=server, thread=thread)


class TelemetryMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        telemetry = get_telemetry()
        if telemetry is None:
            return await call_next(request)

        parent_context = extract(carrier=dict(request.headers))
        tracer = telemetry.tracer_provider.get_tracer("workpulse.http")
        span = tracer.start_span(
            request.method,
            context=parent_context,
            kind=SpanKind.SERVER,
        )
        span.set_attribute("http.request.method", request.method)
        trace_id = format(span.get_span_context().trace_id, "032x")
        token = otel_context.attach(
            otel_trace.set_span_in_context(span, parent_context)
        )

        method = request.method
        is_scrape = request.url.path == METRICS_PATH
        started = time.perf_counter()
        status_code = 500
        in_flight_started = False

        try:
            if not is_scrape:
                telemetry.http_request_started(method=method)
                in_flight_started = True
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Trace-Id"] = trace_id
            return response
        except Exception as exc:
            span.set_attribute("error.type", type(exc).__name__)
            raise
        finally:
            route = resolve_route_template(request.scope)
            span.update_name(f"{method} {route}")
            span.set_attribute("http.route", route)
            span.set_attribute("http.response.status_code", status_code)
            if status_code >= 500:
                span.set_status(Status(StatusCode.ERROR))

            request.scope[TRACE_ID_SCOPE_KEY] = trace_id

            if not is_scrape:
                telemetry.record_http_request(
                    method=method,
                    route=route,
                    status_code=status_code,
                    duration_seconds=time.perf_counter() - started,
                )
                if in_flight_started:
                    telemetry.http_request_finished(method=method)
            otel_context.detach(token)
            span.end()
