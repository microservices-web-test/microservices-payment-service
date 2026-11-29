# Payment microservice.
# A deliberately different stack from auth-service (Python/Flask instead of
# Node) to show that microservices are independently built and deployed. It
# talks to its OWN dedicated PostgreSQL database (payment-db).

import os
import time

import psycopg2
from flask import Flask, Response, g, jsonify, request
from prometheus_client import CONTENT_TYPE_LATEST, Histogram, generate_latest

app = Flask(__name__)
# Same metric name/labels as auth-service so one Grafana query covers both.
HTTP_DURATION = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds",
    ["method", "route", "status_code"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5],
)
@app.before_request
def _start_timer():
    g.start = time.perf_counter()
@app.after_request
def _record_metrics(response):
    start = getattr(g, "start", None)
    if start is not None:
        # Route pattern (not raw URL) keeps label cardinality low.
        route = request.url_rule.rule if request.url_rule else "unmatched"
        HTTP_DURATION.labels(request.method, route, str(response.status_code)).observe(
            time.perf_counter() - start
        )
    return response


def get_conn():
    # Connection details from environment variables (12-factor config).
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "payment-db"),
        port=os.environ.get("DB_PORT", "5432"),
        user=os.environ.get("DB_USER", "payment"),
        password=os.environ.get("DB_PASSWORD", "paymentpass"),
        dbname=os.environ.get("DB_NAME", "paymentdb"),
    )


@app.get("/")
def root():
    # Prove end-to-end connectivity by querying the database, then return success.
    try:
        conn = get_conn()
        cur = conn.cursor()
        cur.execute("SELECT count(*) FROM transactions")
        count = cur.fetchone()[0]
        cur.close()
        conn.close()
        return jsonify(
            service="payment",
            status="success",
            message="Payment API is Live",
            db="connected",
            transactions=count,
        )
    except Exception as exc:  # noqa: BLE001 - surface any DB error to the caller
        return (
            jsonify(service="payment", status="error", db="unreachable", error=str(exc)),
            500,
        )


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.get("/metrics")
def metrics():
    return Response(generate_latest(), mimetype=CONTENT_TYPE_LATEST)
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
