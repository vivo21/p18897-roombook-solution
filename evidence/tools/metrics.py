"""Collect explicit acceptance metrics for a roombook checkout.

Usage:
    ROOMBOOK_REPO=<checkout> ROOMBOOK_DB_NAME=<prepared+seeded db> python metrics.py

The database must already be migrated and seeded (verifier/run.sh does this).
Prints one JSON document; does not modify persistent data (cleanup in finally).
"""
import json
import os
import platform
import re
import sys
import threading
from datetime import datetime, timezone as dt_timezone
from pathlib import Path

REPO = Path(os.environ["ROOMBOOK_REPO"]).resolve()
DB = os.environ.get("ROOMBOOK_DB_NAME", "roombook_verify")
sys.path.insert(0, str(REPO))
os.environ["DJANGO_SETTINGS_MODULE"] = "roombook.settings"
os.environ["ROOMBOOK_DB_NAME"] = DB

import django  # noqa: E402

django.setup()

import psycopg  # noqa: E402
from django.db import connection, connections  # noqa: E402
from django.test import Client  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402

PG = dict(dbname=DB, host="127.0.0.1", port=5433, user="postgres", password="clawhunt123")
LOCAL = __import__("zoneinfo").ZoneInfo("Asia/Shanghai")


def one(sql, params=()):
    with psycopg.connect(**PG, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()


def allrows(sql, params=()):
    with psycopg.connect(**PG, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()


def exec_sql(sql, params=()):
    with psycopg.connect(**PG, autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)


def attrs(html, name):
    return re.findall(r'%s="([^"]*)"' % re.escape(name), html)


def main():
    result = {}
    result["python"] = platform.python_version()
    result["django"] = django.get_version()
    try:
        import psycopg as _p
        result["psycopg"] = _p.__version__
    except Exception:  # noqa: BLE001
        result["psycopg"] = None
    result["postgres_server"] = one("SELECT version()")[0].split(" on ")[0]
    result["seed"] = {
        "floors": one("SELECT COUNT(*) FROM booking_floor")[0],
        "rooms": one("SELECT COUNT(*) FROM booking_room")[0],
        "employees": one("SELECT COUNT(*) FROM booking_employee")[0],
        "bookings_total": one("SELECT COUNT(*) FROM booking_booking")[0],
        "status_counts": dict(allrows(
            "SELECT status, COUNT(*) FROM booking_booking GROUP BY status ORDER BY status"
        )),
    }

    client = Client()
    with CaptureQueriesContext(connection) as captured:
        response = client.get("/bookings")
    result["list"] = {
        "status": response.status_code,
        "sql_queries": len(captured),
        "budget_max": 4,
        "pass": response.status_code == 200 and len(captured) <= 4,
    }

    booking_id = one("SELECT id FROM booking_booking WHERE title = %s", ("预约-100",))[0]
    with CaptureQueriesContext(connection) as captured:
        response = client.get("/bookings/%d" % booking_id)
    result["detail"] = {
        "status": response.status_code,
        "sql_queries": len(captured),
        "budget_max": 2,
        "pass": response.status_code == 200 and len(captured) <= 2,
    }

    with CaptureQueriesContext(connection) as captured:
        response = client.get("/reports", {"month": "2026-12"})
    report_sql = captured.captured_queries[0]["sql"] if captured else ""
    result["report"] = {
        "status": response.status_code,
        "sql_queries": len(captured),
        "has_group_by": "GROUP BY" in report_sql.upper(),
        "budget_exact": 1,
        "pass": response.status_code == 200 and len(captured) == 1
        and "GROUP BY" in report_sql.upper(),
    }

    start = datetime(2026, 12, 1, tzinfo=LOCAL)
    end = datetime(2027, 1, 1, tzinfo=LOCAL)
    expected = {}
    for floor_id, code in allrows("SELECT id, code FROM booking_floor ORDER BY id"):
        row = one(
            "SELECT COUNT(*) FILTER (WHERE b.status = 'active'), "
            "COALESCE(SUM(CASE WHEN b.status='active' THEN EXTRACT(EPOCH FROM (b.end_at-b.start_at))/60.0 ELSE 0 END),0) "
            "FROM booking_room r LEFT JOIN booking_booking b ON b.room_id=r.id "
            "AND b.start_at >= %s AND b.start_at < %s WHERE r.floor_id = %s",
            (start, end, floor_id),
        )
        expected[code] = (int(row[0] or 0), int(round(float(row[1] or 0))))
    html = client.get("/reports", {"month": "2026-12"}).content.decode("utf-8")
    reported = {}
    for fragment in re.findall(r"<tr ([^>]*data-floor-code=[^>]*)>", html):
        code = re.search(r'data-floor-code="([^"]+)"', fragment).group(1)
        reported[code] = (
            int(re.search(r'data-bookings="(\d+)"', fragment).group(1)),
            int(re.search(r'data-minutes="(\d+)"', fragment).group(1)),
        )
    result["report_floor_vs_active_only_sql"] = {
        "expected": expected,
        "reported": reported,
        "pass": expected == reported,
    }

    # Cancel one active booking, verify floor minutes drop by its duration, restore.
    row = one(
        "SELECT b.id, b.room_id, b.start_at, b.end_at, f.code FROM booking_booking b "
        "JOIN booking_room r ON r.id=b.room_id JOIN booking_floor f ON f.id=r.floor_id "
        "WHERE b.title=%s", ("预约-200",),
    )
    bid, room_id, bstart, bend, floor_code = row
    minutes = int(round((bend - bstart).total_seconds() / 60.0))

    def floor_minutes(code):
        page = client.get("/reports", {"month": "2026-12"}).content.decode("utf-8")
        for fragment in re.findall(r"<tr ([^>]*data-floor-code=[^>]*)>", page):
            if 'data-floor-code="%s"' % code in fragment:
                return int(re.search(r'data-minutes="(\d+)"', fragment).group(1))
        return None

    before = floor_minutes(floor_code)
    try:
        cancel_resp = client.post("/bookings/%d/cancel" % bid)
        after = floor_minutes(floor_code)
    finally:
        exec_sql("UPDATE booking_booking SET status='active' WHERE id=%s", (bid,))
    result["cancel_occupancy"] = {
        "booking_minutes": minutes,
        "floor_code": floor_code,
        "before_minutes": before,
        "after_minutes": after,
        "cancel_status": cancel_resp.status_code,
        "pass": cancel_resp.status_code == 302 and after == before - minutes,
    }

    # Eight concurrent HTTP create requests for the same room and slot.
    prefix = "指标并发-"
    exec_sql("DELETE FROM booking_booking WHERE title LIKE %s", (prefix + "%",))
    barrier = threading.Barrier(8)
    statuses = []
    errors = []
    lock = threading.Lock()

    def worker(index):
        try:
            barrier.wait(timeout=15)
            resp = Client().post("/bookings/create", {
                "title": prefix + str(index), "room": "1", "employee": str(index),
                "start_at": "2027-08-01T10:00", "end_at": "2027-08-01T11:00",
            })
            with lock:
                statuses.append(resp.status_code)
        except Exception as exc:  # noqa: BLE001
            with lock:
                errors.append(repr(exc))
        finally:
            connections.close_all()

    try:
        threads = [threading.Thread(target=worker, args=(i,)) for i in range(1, 9)]
        for item in threads:
            item.start()
        for item in threads:
            item.join(30)
        persisted = one(
            "SELECT COUNT(*) FROM booking_booking WHERE title LIKE %s", (prefix + "%",)
        )[0]
        result["concurrency"] = {
            "http_statuses": sorted(statuses),
            "success_302": statuses.count(302),
            "conflict_409": statuses.count(409),
            "persisted_rows": persisted,
            "errors": errors,
            "pass": sorted(statuses) == [302] + [409] * 7 and persisted == 1 and not errors,
        }
    finally:
        exec_sql("DELETE FROM booking_booking WHERE title LIKE %s", (prefix + "%",))

    result["all_pass"] = all(
        result[key].get("pass", False)
        for key in ("list", "detail", "report", "report_floor_vs_active_only_sql",
                    "cancel_occupancy", "concurrency")
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
