import os
import logging
from functools import wraps
from datetime import datetime

try:
    from src.calculator import calculate
except ModuleNotFoundError:
    import sys

    sys.path.append(".")
    from src.calculator import calculate

from flask import Flask, request, render_template_string
from prometheus_client import Counter, Histogram, Gauge, generate_latest, CONTENT_TYPE_LATEST

# OpenTelemetry imports
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.requests import RequestsInstrumentor

# Initialize Flask app
app = Flask(__name__)

# === Prometheus Metrics ===
# HTTP metrics
http_requests_total = Counter(
    'http_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=(0.01, 0.025, 0.05, 0.075, 0.1, 0.25,
             0.5, 0.75, 1.0, 2.5, 5.0, 7.5, 10.0)
)

# Business metrics
calculations_total = Counter(
    'calculations_total',
    'Total number of calculations',
    ['status']  # success, error
)

calculation_errors_total = Counter(
    'calculation_errors_total',
    'Total calculation errors by type',
    ['error_type']
)

active_calculations = Gauge(
    'active_calculations',
    'Number of active calculation requests'
)


def setup_tracing():
    """Setup OpenTelemetry tracing with OTLP exporter"""
    otlp_endpoint = os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT', '')

    if not otlp_endpoint:
        logging.info('OTEL_EXPORTER_OTLP_ENDPOINT not set, tracing disabled')
        return

    try:
        # Create OTLP span exporter
        otlp_exporter = OTLPSpanExporter(
            endpoint=otlp_endpoint,
            insecure=True,
        )

        # Create and set tracer provider
        tracer_provider = TracerProvider()
        tracer_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        trace.set_tracer_provider(tracer_provider)

        # Instrument Flask
        FlaskInstrumentor().instrument_app(app)
        RequestsInstrumentor().instrument()

        logging.info(f'Tracing setup complete, exporting to {otlp_endpoint}')
    except Exception as e:
        logging.error(f'Failed to setup tracing: {e}')


def setup_metrics():
    """Setup OpenTelemetry metrics with OTLP exporter"""
    otlp_endpoint = os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT', '')

    if not otlp_endpoint:
        return

    try:
        otlp_metric_exporter = OTLPMetricExporter(
            endpoint=otlp_endpoint,
            insecure=True,
        )

        metric_reader = PeriodicExportingMetricReader(otlp_metric_exporter)
        metrics.set_meter_provider(
            MeterProvider(metric_readers=[metric_reader]))

        logging.info('OpenTelemetry metrics setup complete')
    except Exception as e:
        logging.error(f'Failed to setup metrics: {e}')


# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Initialize tracing and metrics (optional based on config)
setup_tracing()
setup_metrics()


def track_metrics(f):
    """Decorator to track HTTP metrics"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = datetime.now()
        endpoint = request.endpoint or 'unknown'

        try:
            result = f(*args, **kwargs)
            status = 200
            return result
        except Exception as e:
            status = 500
            raise
        finally:
            duration = (datetime.now() - start_time).total_seconds()
            http_requests_total.labels(
                method=request.method,
                endpoint=endpoint,
                status=status
            ).inc()
            http_request_duration_seconds.labels(
                method=request.method,
                endpoint=endpoint
            ).observe(duration)

    return decorated_function


# @app.route("/", methods=["GET", "POST"])
# @track_metrics
@app.route("/", methods=["GET", "POST"])
@track_metrics
def index():
    greeting = os.getenv("GREETING_MSG", "Welcome to Python Calculator!")
    debug = os.getenv("APP_DEBUG", "false").lower() == "true"
    secret_token = os.getenv("SECRET_TOKEN", "")

    app.debug = debug

    if secret_token:
        print(f"Secret token loaded: {secret_token}")

    result = None
    error = None

    if request.method == "POST":
        expression = request.form.get("expression", "").strip()
        if expression:
            active_calculations.inc()
            try:
                result = calculate(expression)
                calculations_total.labels(status='success').inc()
            except (ValueError, ZeroDivisionError, TypeError) as e:
                error = str(e)
                error_type = type(e).__name__
                calculations_total.labels(status='error').inc()
                calculation_errors_total.labels(error_type=error_type).inc()
            finally:
                active_calculations.dec()

    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Calculator</title>
    </head>
    <body>
        <h1>{greeting}</h1>
        <form method="post">
            <label for="expression">Enter expression:</label>
            <input type="text" id="expression" name="expression" required>
            <button type="submit">Calculate</button>
        </form>
        {"<p>Result: " + str(result) + "</p>" if result is not None else ""}
        {'<p style="color: red;">Error: ' + error + "</p>" if error else ""}
    </body>
    </html>
    """
    return render_template_string(html)


@app.route("/metrics", methods=["GET"])
def metrics():
    """Prometheus metrics endpoint"""
    return generate_latest(), 200, {
        'Content-Type': CONTENT_TYPE_LATEST,
        'Content-Length': str(len(generate_latest()))
    }


@app.route("/health", methods=["GET"])
def health():
    """Health check endpoint"""
    return {"status": "healthy"}, 200


if __name__ == "__main__":
    import os

    port = int(os.getenv("PORT", "8080"))
    app.run(host="0.0.0.0", port=port)
