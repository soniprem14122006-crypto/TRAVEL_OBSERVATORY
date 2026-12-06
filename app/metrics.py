
from prometheus_client import Counter, Histogram


# Total number of HTTP requests
HTTP_REQUESTS = Counter(
    "travel_http_requests_total",
    "Total HTTP requests received by the travel API",
    ["method", "endpoint", "status"]
)


# HTTP request processing time
HTTP_REQUEST_DURATION = Histogram(
    "travel_http_request_duration_seconds",
    "Time taken to process HTTP requests",
    ["method", "endpoint"]
)


# Total booking attempts
BOOKING_ATTEMPTS = Counter(
    "travel_booking_attempts_total",
    "Total number of travel booking attempts",
    ["result"]
)


# Application health check counter
HEALTH_CHECKS = Counter(
    "travel_health_checks_total",
    "Total number of application health checks"
)
