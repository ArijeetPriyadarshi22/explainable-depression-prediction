"""Explicit low-cardinality telemetry. No request or exception recording."""
import os
from contextlib import contextmanager
from time import perf_counter

from opentelemetry import metrics, trace
from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

OUTCOMES = {"ok", "rejected", "failed", "cancelled", "timed_out"}
OPERATIONS = {"http", "job"}


class Telemetry:
    def __init__(self, component, endpoint=None):
        self.trace_provider = self.meter_provider = None
        if endpoint:
            resource = Resource({"service.name": f"depression-xai-{component}"})
            self.trace_provider = TracerProvider(resource=resource, shutdown_on_exit=False)
            self.trace_provider.add_span_processor(BatchSpanProcessor(
                OTLPSpanExporter(endpoint=f"{endpoint.rstrip('/')}/v1/traces", timeout=3),
            ))
            reader = PeriodicExportingMetricReader(
                OTLPMetricExporter(endpoint=f"{endpoint.rstrip('/')}/v1/metrics", timeout=3),
                export_interval_millis=10000,
            )
            self.meter_provider = MeterProvider(resource=resource, metric_readers=[reader], shutdown_on_exit=False)
        self.tracer = self.trace_provider.get_tracer(__name__) if self.trace_provider else trace.NoOpTracer()
        meter = self.meter_provider.get_meter(__name__) if self.meter_provider else metrics.NoOpMeter(__name__)
        self.duration = meter.create_histogram("xai.operation.duration", unit="s")
        self.count = meter.create_counter("xai.operations", unit="{operation}")

    @classmethod
    def from_env(cls, component):
        return cls(component, os.getenv("XAI_OTLP_ENDPOINT"))

    @contextmanager
    def observe(self, operation):
        if operation not in OPERATIONS:
            raise ValueError("Invalid telemetry operation")
        outcome = ["failed"]
        start = perf_counter()
        with self.tracer.start_as_current_span(
            f"xai.{operation}", record_exception=False, set_status_on_exception=False,
        ) as span:
            try:
                yield outcome
            finally:
                attributes = {"operation": operation,
                              "outcome": outcome[0] if outcome[0] in OUTCOMES else "failed"}
                span.set_attributes(attributes)
                if attributes["outcome"] == "failed":
                    span.set_status(trace.StatusCode.ERROR)
                self.count.add(1, attributes)
                self.duration.record(perf_counter() - start, attributes)

    def shutdown(self):
        if self.trace_provider:
            self.trace_provider.shutdown()
        if self.meter_provider:
            self.meter_provider.shutdown()
