import time
import sqlite3
import uuid
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = BASE_DIR / "travel.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                customer_name TEXT NOT NULL,
                destination TEXT NOT NULL,
                group_size INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS booking_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id TEXT NOT NULL,
                result TEXT NOT NULL,
                reason TEXT,
                duration_ms REAL DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

    finally:
        connection.close()


def record_booking_event(
    request_id,
    result,
    reason=None,
    duration_ms=0
):
    connection = get_connection()

    try:
        connection.execute("""
            INSERT INTO booking_events (
                request_id,
                result,
                reason,
                duration_ms
            )
            VALUES (?, ?, ?, ?)
        """, (
            request_id,
            result,
            reason,
            duration_ms
        ))

        connection.commit()

    finally:
        connection.close()


def create_booking(
    customer_name,
    destination,
    group_size,
    request_id=None,
    duration_ms=0
):
    request_id = request_id or str(uuid.uuid4())

    connection = get_connection()

    try:
        cursor = connection.execute("""
            INSERT INTO bookings (
                customer_name,
                destination,
                group_size
            )
            VALUES (?, ?, ?)
        """, (
            customer_name,
            destination,
            group_size
        ))

        booking_id = cursor.lastrowid

        connection.execute("""
            INSERT INTO booking_events (
                request_id,
                result,
                reason,
                duration_ms
            )
            VALUES (?, ?, ?, ?)
        """, (
            request_id,
            "success",
            None,
            duration_ms
        ))

        connection.commit()

        return booking_id

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_all_bookings():
    connection = get_connection()

    try:
        rows = connection.execute("""
            SELECT *
            FROM bookings
            ORDER BY id DESC
        """).fetchall()

        return [dict(row) for row in rows]

    finally:
        connection.close()


def get_dashboard_stats():
    connection = get_connection()

    try:
        stats = connection.execute("""
            SELECT
                COUNT(*) AS total_attempts,
                SUM(CASE WHEN result = 'success' THEN 1 ELSE 0 END)
                    AS successful_attempts,
                SUM(CASE WHEN result = 'failure' THEN 1 ELSE 0 END)
                    AS failed_attempts,
                AVG(duration_ms) AS average_duration
            FROM booking_events
        """).fetchone()

        recent = connection.execute("""
            SELECT
                COUNT(*) AS attempts,
                SUM(CASE WHEN result = 'failure' THEN 1 ELSE 0 END)
                    AS failures,
                AVG(duration_ms) AS average_duration
            FROM booking_events
            WHERE created_at >= datetime('now', '-5 minutes')
        """).fetchone()

        seats = connection.execute("""
            SELECT COALESCE(SUM(group_size), 0)
            FROM bookings
        """).fetchone()[0]

        return {
            "total_attempts": stats["total_attempts"] or 0,
            "successful_attempts": stats["successful_attempts"] or 0,
            "failed_attempts": stats["failed_attempts"] or 0,
            "average_duration": stats["average_duration"] or 0,
            "recent_attempts": recent["attempts"] or 0,
            "recent_failures": recent["failures"] or 0,
            "recent_average_duration": recent["average_duration"] or 0,
            "total_seats": seats
        }

    finally:
        connection.close()
