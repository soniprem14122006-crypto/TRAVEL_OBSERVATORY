
import os
import sqlite3
import time
import uuid

from flask import Flask, jsonify, request, g, Response
from dotenv import load_dotenv
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from werkzeug.exceptions import HTTPException

from app.logger import logger
from app.metrics import (
    HTTP_REQUESTS,
    HTTP_REQUEST_DURATION,
    BOOKING_ATTEMPTS,
    HEALTH_CHECKS
)
from app.database import (
    initialize_database,
    create_booking,
    get_all_bookings
)
from app.i18n import translate, SUPPORTED_LANGUAGES


# Load environment configuration
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(BASE_DIR, ".env"))


def get_language():
    """Choose the requested supported language."""

    language = request.args.get("lang", "").lower().strip()

    if not language:
        accepted_language = request.headers.get(
            "Accept-Language", "en"
        )
        language = accepted_language.split(",")[0].split("-")[0].lower()

    if language not in SUPPORTED_LANGUAGES:
        language = "en"

    return language


def create_app():
    app = Flask(__name__)

    # Create database table if it does not exist
    initialize_database()

    @app.before_request
    def start_request():
        incoming_id = request.headers.get("X-Request-ID", "").strip()

        if (
            incoming_id
            and len(incoming_id) <= 128
            and all(character.isprintable() for character in incoming_id)
        ):
            g.request_id = incoming_id
        else:
            g.request_id = str(uuid.uuid4())

        g.start_time = time.perf_counter()

    @app.after_request
    def finish_request(response):
        duration = time.perf_counter() - getattr(
            g, "start_time", time.perf_counter()
        )

        endpoint = request.endpoint or "unknown"
        method = request.method
        status = str(response.status_code)

        HTTP_REQUESTS.labels(
            method=method,
            endpoint=endpoint,
            status=status
        ).inc()

        HTTP_REQUEST_DURATION.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)

        logger.info(
            "HTTP request completed",
            extra={
                "request_id": getattr(g, "request_id", "unknown"),
                "method": method,
                "path": request.path,
                "status_code": response.status_code,
                "duration_ms": round(duration * 1000, 2)
            }
        )

        response.headers["X-Request-ID"] = getattr(
            g, "request_id", "unknown"
        )

        return response

    @app.route("/", methods=["GET"])
    def home():
        return jsonify({
            "message": translate("welcome", get_language()),
            "service": "Travel Observability API",
            "request_id": g.request_id
        })

    @app.route("/health", methods=["GET"])
    def health():
        HEALTH_CHECKS.inc()

        return jsonify({
            "status": "healthy",
            "message": translate("health_ok", get_language()),
            "request_id": g.request_id
        })

    @app.route("/metrics", methods=["GET"])
    def metrics():
        return Response(
            generate_latest(),
            content_type=CONTENT_TYPE_LATEST
        )

    @app.route("/bookings", methods=["POST"])
    def add_booking():
        language = get_language()
        data = request.get_json(silent=True)

        if not isinstance(data, dict):
            BOOKING_ATTEMPTS.labels(result="failure").inc()
            return jsonify({
                "message": translate("missing_fields", language),
                "request_id": g.request_id
            }), 400

        customer_name = data.get("customer_name")
        destination = data.get("destination")
        group_size_value = data.get("group_size")

        if (
            not isinstance(customer_name, str)
            or not customer_name.strip()
            or not isinstance(destination, str)
            or not destination.strip()
        ):
            BOOKING_ATTEMPTS.labels(result="failure").inc()
            return jsonify({
                "message": translate("missing_fields", language),
                "request_id": g.request_id
            }), 400

        if isinstance(group_size_value, bool):
            group_size = 0
        else:
            try:
                group_size = int(group_size_value)
                if isinstance(group_size_value, float) and not group_size_value.is_integer():
                    group_size = 0
            except (TypeError, ValueError):
                group_size = 0

        if group_size < 1 or group_size > 50:
            BOOKING_ATTEMPTS.labels(result="failure").inc()
            return jsonify({
                "message": translate("invalid_group_size", language),
                "request_id": g.request_id
            }), 400

        try:
            booking_id = create_booking(
                customer_name.strip(),
                destination.strip(),
                group_size
            )

            BOOKING_ATTEMPTS.labels(result="success").inc()

            return jsonify({
                "message": translate("booking_success", language),
                "booking_id": booking_id,
                "request_id": g.request_id
            }), 201

        except sqlite3.Error:
            BOOKING_ATTEMPTS.labels(result="failure").inc()

            logger.exception(
                "Database error while creating booking",
                extra={"request_id": g.request_id}
            )

            return jsonify({
                "message": translate("server_error", language),
                "request_id": g.request_id
            }), 500

    @app.route("/bookings", methods=["GET"])
    def list_bookings():
        bookings = get_all_bookings()

        return jsonify({
            "total": len(bookings),
            "bookings": bookings,
            "request_id": g.request_id
        })

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        language = get_language()
        key = "not_found" if error.code == 404 else "server_error"

        return jsonify({
            "message": translate(key, language),
            "request_id": getattr(g, "request_id", "unknown")
        }), error.code

    @app.errorhandler(Exception)
    def handle_unexpected_error(error):
        logger.exception(
            "Unexpected application error",
            extra={
                "request_id": getattr(g, "request_id", "unknown")
            }
        )

        return jsonify({
            "message": translate("server_error", get_language()),
            "request_id": getattr(g, "request_id", "unknown")
        }), 500

    return app


app = create_app()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))

    app.run(
        host="127.0.0.1",
        port=port,
        debug=False
    )
