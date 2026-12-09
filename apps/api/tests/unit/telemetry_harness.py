from dataclasses import dataclass
from typing import Any

from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
    InMemorySpanExporter,
)

from app.config import Settings
from app.shared.telemetry import Telemetry, create_telemetry


@dataclass
class TelemetryHarness:
    telemetry: Telemetry
    spans: InMemorySpanExporter

    def metrics(self) -> str:
        return self.telemetry.metrics_text().decode()

    def finished(self) -> list[Any]:
        self.telemetry.tracer_provider.force_flush()
        return list(self.spans.get_finished_spans())


def create_harness() -> TelemetryHarness:
    exporter = InMemorySpanExporter()
    stack = create_telemetry(
        Settings(otel_exporter_otlp_endpoint=None),
        span_exporter=exporter,
    )
    return TelemetryHarness(telemetry=stack, spans=exporter)
