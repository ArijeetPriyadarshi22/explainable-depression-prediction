"""Send synthetic success and failure events to a local OTLP HTTP receiver."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import patch

from fastapi.testclient import TestClient
from opentelemetry.proto.collector.metrics.v1.metrics_service_pb2 import ExportMetricsServiceRequest
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest

from service.api import create_app
from service.config import Settings
from service.store import Store
from service.telemetry import Telemetry

MARKER = "XAI_TELEMETRY_PAYLOAD_9fc645"
ERROR = "XAI_TELEMETRY_ERROR_18f35f"


def run():
    trace_batches = []
    metric_batches = []
    leaks = []

    class Receiver(BaseHTTPRequestHandler):
        def do_POST(self):
            data = self.rfile.read(int(self.headers["Content-Length"]))
            leaks.extend(marker for marker in (MARKER, ERROR) if marker.encode() in data)
            if self.path == "/v1/traces":
                trace_batches.append(ExportTraceServiceRequest.FromString(data))
            elif self.path == "/v1/metrics":
                metric_batches.append(ExportMetricsServiceRequest.FromString(data))
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.end_headers()

        def log_message(self, fmt, *args):
            pass

    async def failed_submit(self, owner, key, payload, deadline):
        assert MARKER in payload["text"]
        raise RuntimeError(ERROR)

    with ThreadingHTTPServer(("127.0.0.1", 0), Receiver) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        endpoint = f"http://127.0.0.1:{server.server_port}"
        try:
            with patch.dict("os.environ", {"XAI_OTLP_ENDPOINT": endpoint}), patch.object(Store, "submit", failed_submit):
                settings = Settings("unused", {"fixture-secret": "owner"})
                with TestClient(create_app(settings), raise_server_exceptions=False) as client:
                    assert client.get("/healthz").status_code == 200
                    response = client.post("/jobs", json={"text": MARKER, "question": "Which words?"},
                                           headers={"Authorization": "Bearer fixture-secret",
                                                    "Idempotency-Key": MARKER})
                    assert response.status_code == 500
            worker = Telemetry("worker", endpoint)
            with worker.observe("job") as outcome:
                outcome[0] = "ok"
            try:
                with worker.observe("job"):
                    raise RuntimeError(ERROR)
            except RuntimeError:
                pass
            worker.shutdown()
        finally:
            server.shutdown()
            thread.join()

    spans = [span for batch in trace_batches for resource in batch.resource_spans
             for scope in resource.scope_spans for span in scope.spans]
    points = []
    for batch in metric_batches:
        for resource in batch.resource_metrics:
            for scope in resource.scope_metrics:
                for metric in scope.metrics:
                    points.extend(getattr(metric, metric.WhichOneof("data")).data_points)
    assert len(spans) == 4 and len(points) == 8
    for span in spans:
        assert not span.events and not span.status.message
    for entry in spans + points:
        assert {attribute.key for attribute in entry.attributes} == {"operation", "outcome"}
    assert not leaks
    return dict(mode="local OTLP HTTP/protobuf", spans=len(spans), metric_points=len(points),
                signal_events=len(spans) + len(points), failed_spans=sum(span.status.code == 2 for span in spans),
                markers=2, marker_leaks=len(leaks))


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
