
import time
import uuid

import streamlit as st
from prometheus_client import generate_latest

from app.database import (
    initialize_database,
    create_booking,
    get_all_bookings,
    get_dashboard_stats,
    record_booking_event
)
from app.logger import logger
from app.metrics import (
    BOOKING_ATTEMPTS,
    HTTP_REQUESTS,
    HTTP_REQUEST_DURATION
)
from app.i18n import get_messages, SUPPORTED_LANGUAGES


st.set_page_config(
    page_title="Travel Observability",
    page_icon="✈️",
    layout="wide"
)

initialize_database()


def text(key, language):
    return get_messages(language).get(key, key)


# Select application language
language_names = {
    "en": "language_en",
    "hi": "language_hi",
    "gu": "language_gu"
}

language = st.sidebar.selectbox(
    text("language", "en"),
    SUPPORTED_LANGUAGES,
    format_func=lambda code: text(language_names[code], code)
)

t = lambda key: text(key, language)


# Application navigation
st.sidebar.title(t("app_title"))
st.sidebar.caption(t("app_subtitle"))

page = st.sidebar.radio(
    t("navigation"),
    [
        t("nav_dashboard"),
        t("nav_booking"),
        t("nav_bookings"),
        t("nav_runbook")
    ]
)

st.title(t("app_title"))
st.caption(t("app_subtitle"))


# ---------------- DASHBOARD ----------------

if page == t("nav_dashboard"):

    st.header(t("dashboard_title"))

    if st.button(t("refresh")):
        st.rerun()

    stats = get_dashboard_stats()

    total = stats["total_attempts"]
    successful = stats["successful_attempts"]
    failed = stats["failed_attempts"]

    success_rate = (
        successful / total * 100 if total else 0
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric(t("total_attempts"), total)
    col2.metric(t("successful"), successful)
    col3.metric(t("failed"), failed)
    col4.metric(t("success_rate"), f"{success_rate:.1f}%")

    st.divider()

    st.subheader(t("booking_chart"))

    st.bar_chart({
        t("successful"): [successful],
        t("failed"): [failed]
    })

    st.subheader(t("performance"))

    col1, col2 = st.columns(2)

    col1.metric(
        t("average_duration"),
        f'{stats["average_duration"]:.2f} ms'
    )

    col2.metric(
        t("total_seats"),
        stats["total_seats"]
    )

    st.divider()

    st.subheader(t("alerts_title"))

    recent_attempts = stats["recent_attempts"]
    recent_failures = stats["recent_failures"]
    recent_average = stats["recent_average_duration"]

    failure_rate = (
        recent_failures / recent_attempts * 100
        if recent_attempts else 0
    )

    # Alert 1: Booking failure rate above 20%
    if recent_attempts >= 5 and failure_rate > 20:
        st.error(t("failure_alert"))
        st.write(t("failure_action"))
    else:
        st.success(t("failure_ok"))

    # Alert 2: Average processing time above 1000 ms
    if recent_attempts >= 5 and recent_average > 1000:
        st.error(t("slow_alert"))
        st.write(t("slow_action"))
    else:
        st.success(t("slow_ok"))

    st.caption(t("alert_window"))


# ---------------- BOOKING FORM ----------------

elif page == t("nav_booking"):

    st.header(t("booking_title"))
    st.write(t("booking_description"))

    with st.form("travel_booking_form"):

        customer_name = st.text_input(
            t("customer_name")
        )

        destination = st.text_input(
            t("destination")
        )

        group_size = st.number_input(
            t("group_size"),
            min_value=1,
            max_value=50,
            value=4
        )

        submitted = st.form_submit_button(
            t("submit_booking"),
            type="primary"
        )

    if submitted:

        request_id = str(uuid.uuid4())
        started = time.perf_counter()

        try:
            if not customer_name.strip() or not destination.strip():

                duration = (
                    time.perf_counter() - started
                ) * 1000

                record_booking_event(
                    request_id,
                    "failure",
                    "Missing customer name or destination",
                    duration
                )

                BOOKING_ATTEMPTS.labels(
                    result="failure"
                ).inc()

                HTTP_REQUESTS.labels(
                    method="STREAMLIT",
                    endpoint="create_booking",
                    status="400"
                ).inc()

                logger.warning(
                    "Booking validation failed",
                    extra={
                        "request_id": request_id,
                        "status_code": 400,
                        "duration_ms": round(duration, 2)
                    }
                )

                st.error(t("missing_fields"))

            else:

                booking_id = create_booking(
                    customer_name.strip(),
                    destination.strip(),
                    int(group_size),
                    request_id=request_id,
                    duration_ms=0
                )

                duration = (
                    time.perf_counter() - started
                ) * 1000

                BOOKING_ATTEMPTS.labels(
                    result="success"
                ).inc()

                HTTP_REQUESTS.labels(
                    method="STREAMLIT",
                    endpoint="create_booking",
                    status="201"
                ).inc()

                HTTP_REQUEST_DURATION.labels(
                    method="STREAMLIT",
                    endpoint="create_booking"
                ).observe(duration / 1000)

                logger.info(
                    "Travel booking created",
                    extra={
                        "request_id": request_id,
                        "status_code": 201,
                        "duration_ms": round(duration, 2)
                    }
                )

                st.success(
                    f'{t("booking_success")} '
                    f'#{booking_id}'
                )

        except Exception:

            duration = (
                time.perf_counter() - started
            ) * 1000

            try:
                record_booking_event(
                    request_id,
                    "failure",
                    "Database or application error",
                    duration
                )
            except Exception:
                pass

            BOOKING_ATTEMPTS.labels(
                result="failure"
            ).inc()

            logger.exception(
                "Booking creation failed",
                extra={
                    "request_id": request_id,
                    "status_code": 500,
                    "duration_ms": round(duration, 2)
                }
            )

            st.error(t("server_error"))

        st.caption(f'{t("request_id")}: {request_id}')


# ---------------- BOOKING HISTORY ----------------

elif page == t("nav_bookings"):

    st.header(t("booking_history"))

    bookings = get_all_bookings()

    if bookings:
        st.dataframe(
            bookings,
            hide_index=True,
            use_container_width=True
        )
    else:
        st.info(t("no_bookings"))


# ---------------- ALERT RUNBOOK ----------------

elif page == t("nav_runbook"):

    st.header(t("runbook_title"))

    st.subheader(t("failure_alert"))
    st.write(t("failure_action"))

    st.markdown("---")

    st.subheader(t("slow_alert"))
    st.write(t("slow_action"))

    st.markdown("---")

    st.subheader(t("rollback_title"))
    st.write(t("rollback_description"))

    st.subheader(t("monitoring_metrics"))
    st.download_button(
        label=t("download_metrics"),
        data=generate_latest(),
        file_name="travel_metrics.prom",
        mime="text/plain"
    )
